"""Netlist model with source positions, so every finding can point at a line.

Terminal counts per element letter follow SPICE: two-terminal R C L V I D,
three for Q (C B E), four for M (D G S B), and X takes every token up to
the subcircuit name.
"""
from dataclasses import dataclass, field

TERMINALS = {"R": 2, "C": 2, "L": 2, "V": 2, "I": 2, "D": 2, "Q": 3, "M": 4, "E": 4, "G": 4, "F": 2, "H": 2}
GROUND = {"0", "gnd", "gnd!"}


@dataclass
class Element:
    name: str
    kind: str
    nodes: list[str]
    args: list[str]
    line: int

    @property
    def key(self) -> str:
        return self.name.lower()


@dataclass
class Subckt:
    name: str
    ports: list[str]
    elements: list[Element]
    line: int


@dataclass
class Netlist:
    path: str
    elements: list[Element] = field(default_factory=list)
    subckts: dict[str, Subckt] = field(default_factory=dict)
    lines: list[str] = field(default_factory=list)
    errors: list[tuple[int, str]] = field(default_factory=list)


def norm_node(n: str) -> str:
    n = n.lower()
    return "0" if n in GROUND else n


def _logical(text: str):
    out = []
    for i, raw in enumerate(text.splitlines(), 1):
        line = raw.split(";")[0].split("$ ")[0].rstrip()
        if line.lstrip().startswith("+") and out:
            out[-1] = (out[-1][0], out[-1][1] + " " + line.lstrip()[1:].strip())
        else:
            out.append((i, line))
    return out


def parse(text: str, path: str = "<netlist>") -> Netlist:
    net = Netlist(path, lines=text.splitlines())
    current: Subckt | None = None
    for line_no, line in _logical(text)[1:]:   # first line is the title
        s = line.strip()
        if not s or s.startswith("*"):
            continue
        tokens = s.replace("(", " ").replace(")", " ").split()
        head = tokens[0].lower()
        if head == ".subckt":
            if len(tokens) < 2:
                net.errors.append((line_no, ".subckt without a name"))
                continue
            current = Subckt(tokens[1].lower(), [norm_node(t) for t in tokens[2:] if "=" not in t], [], line_no)
            net.subckts[current.name] = current
            continue
        if head == ".ends":
            current = None
            continue
        if head.startswith(".end"):
            break
        if head.startswith("."):
            continue
        kind = tokens[0][0].upper()
        if kind == "X":
            pos = [t for t in tokens[1:] if "=" not in t]
            if not pos:
                net.errors.append((line_no, f"{tokens[0]} has no subcircuit name"))
                continue
            el = Element(tokens[0], "X", [norm_node(t) for t in pos[:-1]], [pos[-1].lower()], line_no)
        elif kind in TERMINALS:
            n = TERMINALS[kind]
            if len(tokens) < n + 1:
                net.errors.append((line_no, f"{tokens[0]} needs {n} nodes"))
                continue
            el = Element(tokens[0], kind, [norm_node(t) for t in tokens[1:n + 1]], tokens[n + 1:], line_no)
        else:
            net.errors.append((line_no, f"unknown element type '{tokens[0]}'"))
            continue
        (current.elements if current else net.elements).append(el)
    return net
