"""Lint rules. Each one finds a netlist mistake that makes a simulator fail
or silently give wrong answers, and reports it with a line number.

SL001 no ground            nothing connects to node 0
SL002 dangling node        node touches only one terminal
SL003 no DC path to ground node reachable only through capacitors or current sources
SL004 voltage loop         loop made only of voltage sources and inductors
SL005 duplicate name       two elements share a name (SPICE names are case-insensitive)
SL006 unknown subcircuit   X instance refers to a .subckt that does not exist
SL007 port mismatch        X instance has a different number of nodes than its .subckt
SL008 bad value            R, C or L with a zero, negative or missing value
SL009 parse error          line the parser could not read
"""
import re
from collections import defaultdict
from dataclasses import dataclass

from .model import Element, Netlist
from .unionfind import UnionFind

SUFFIX = {"t": 1e12, "g": 1e9, "meg": 1e6, "k": 1e3, "m": 1e-3, "u": 1e-6, "n": 1e-9, "p": 1e-12, "f": 1e-15}
NUM = re.compile(r"^([-+]?\d*\.?\d+(?:e[-+]?\d+)?)(meg|[tgkmunpf])?[a-z]*$", re.I)

# Terminal pairs that conduct at DC, per element kind.
DC_PAIRS = {"R": [(0, 1)], "L": [(0, 1)], "V": [(0, 1)], "D": [(0, 1)], "Q": [(0, 2), (1, 2)],
            "M": [(0, 2), (2, 3)], "E": [(0, 1)], "H": [(0, 1)], "F": [], "G": [], "C": [], "I": []}


@dataclass
class Finding:
    code: str
    severity: str     # error or warning
    line: int
    message: str

    def format(self, path: str) -> str:
        return f"{path}:{self.line}: {self.code} {self.severity}: {self.message}"


def _value(tok: str):
    m = NUM.match(tok)
    return float(m.group(1)) * SUFFIX.get((m.group(2) or "").lower(), 1.0) if m else None


def _first_line(elements: list[Element], node: str) -> int:
    return min(e.line for e in elements if node in e.nodes)


def check_scope(elements: list[Element], ports: list[str], subckts: dict, scope: str) -> list[Finding]:
    out: list[Finding] = []
    where = f" in subckt {scope}" if scope else ""
    is_top = not scope

    # SL005 duplicate names
    seen: dict[str, Element] = {}
    for e in elements:
        if e.key in seen:
            out.append(Finding("SL005", "error", e.line, f"{e.name} is already defined on line {seen[e.key].line}{where}"))
        else:
            seen[e.key] = e

    # SL008 values
    for e in elements:
        if e.kind in "RCL":
            v = _value(e.args[0]) if e.args else None
            if v is None:
                out.append(Finding("SL008", "error", e.line, f"{e.name} has no numeric value"))
            elif v <= 0:
                out.append(Finding("SL008", "error", e.line, f"{e.name} = {e.args[0]} must be positive"))

    # SL006 / SL007 subcircuit references
    for e in elements:
        if e.kind == "X":
            sub = subckts.get(e.args[0])
            if sub is None:
                out.append(Finding("SL006", "error", e.line, f"{e.name} uses unknown subcircuit '{e.args[0]}'"))
            elif len(sub.ports) != len(e.nodes):
                out.append(Finding("SL007", "error", e.line,
                                   f"{e.name} connects {len(e.nodes)} nodes but {sub.name} has {len(sub.ports)} ports"))

    degree: dict[str, int] = defaultdict(int)
    for e in elements:
        for n in e.nodes:
            degree[n] += 1

    # SL001 ground
    if is_top and "0" not in degree and elements:
        out.append(Finding("SL001", "error", elements[0].line, "no element connects to ground (node 0)"))

    # SL002 dangling nodes; subckt ports are connected from outside.
    for n, d in degree.items():
        if d == 1 and n != "0" and n not in ports:
            out.append(Finding("SL002", "warning", _first_line(elements, n), f"node '{n}' connects to only one terminal{where}"))

    # SL003 DC path to ground. X instances are treated as connecting all their
    # ports, which can hide a problem inside the subcircuit but never invents one.
    dc = UnionFind()
    anchors = ["0"] + list(ports)
    for a in anchors:
        dc.add(a)
    for i in range(1, len(anchors)):
        dc.union(anchors[0], anchors[i])
    for e in elements:
        for n in e.nodes:
            dc.add(n)
        pairs = [(0, k) for k in range(1, len(e.nodes))] if e.kind == "X" else DC_PAIRS.get(e.kind, [])
        for a, b in pairs:
            if b < len(e.nodes):
                dc.union(e.nodes[a], e.nodes[b])
    no_ground = is_top and "0" not in degree
    for n in degree:
        if not no_ground and n != "0" and not dc.connected(n, "0"):
            out.append(Finding("SL003", "error", _first_line(elements, n),
                               f"node '{n}' has no DC path to ground{where} (only capacitors or current sources reach it)"))

    # SL004 loops of ideal voltage sources and inductors
    vl = UnionFind()
    for e in elements:
        if e.kind in "VL" and len(e.nodes) == 2:
            a, b = e.nodes
            if a == b:
                out.append(Finding("SL004", "error", e.line, f"{e.name} has both terminals on node '{a}'"))
            elif not vl.union(a, b):
                out.append(Finding("SL004", "error", e.line,
                                   f"{e.name} closes a loop of voltage sources and inductors between '{a}' and '{b}'"))
    return out


def lint(net: Netlist, disabled: set[str] = frozenset()) -> list[Finding]:
    findings = [Finding("SL009", "error", ln, msg) for ln, msg in net.errors]
    findings += check_scope(net.elements, [], net.subckts, "")
    for sub in net.subckts.values():
        findings += check_scope(sub.elements, sub.ports, net.subckts, sub.name)
    return sorted((f for f in findings if f.code not in disabled), key=lambda f: (f.line, f.code))
