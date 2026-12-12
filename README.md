# spicelint

Static checks for SPICE netlists. It catches the mistakes that make a simulator stop with "singular matrix" or "timestep too small", and points at the line that caused them, before anything is simulated.

```
$ spicelint tests/fixtures/floating_cap.cir tests/fixtures/subckt.cir
tests/fixtures/floating_cap.cir:4: SL003 error: node 'b' has no DC path to ground (only capacitors or current sources reach it)
tests/fixtures/floating_cap.cir:5: SL003 error: node 'c' has no DC path to ground (only capacitors or current sources reach it)
tests/fixtures/subckt.cir:8: SL007 error: X2 connects 3 nodes but inv has 4 ports
tests/fixtures/subckt.cir:9: SL006 error: X3 uses unknown subcircuit 'nand2'
```

## Rules

| Code | Severity | Catches |
|---|---|---|
| SL001 | error | nothing connects to ground |
| SL002 | warning | a node that touches only one terminal |
| SL003 | error | a node with no DC path to ground, reached only through capacitors or current sources |
| SL004 | error | a loop made only of voltage sources and inductors, including a source shorted to itself |
| SL005 | error | two elements with the same name, compared case-insensitively as SPICE does |
| SL006 | error | an `X` instance of a subcircuit that does not exist |
| SL007 | error | an `X` instance with the wrong number of ports |
| SL008 | error | an R, C or L with a zero, negative or missing value |
| SL009 | error | a line the parser could not read |

Each subcircuit is checked on its own, with its ports treated as connected from outside.

## How the connectivity checks work

Both graph rules use one union-find pass over the elements, with path halving and union by size:

- **SL003.** Union the terminals of every element that conducts at DC: R, L, V, D, the channel of a MOSFET, and the collector-emitter and base-emitter paths of a BJT. Capacitors and current sources are left out. Any node that does not end up in ground's set would make the DC matrix singular.
- **SL004.** Union across voltage sources and inductors only, which are zero-impedance at DC. If an edge joins two nodes that are already in the same set, that edge closes a loop, and the loop forces two ideal sources to fight over one voltage.

Linting is close to linear in netlist size. `bench_large.py` lints an RC ladder of 20,002 elements in 0.46 s and of 200,002 elements in 4.6 s.

## Usage

```bash
pip install -e ".[dev]"
spicelint design.cir                      # exit 1 on errors
spicelint *.cir --strict                  # warnings fail too
spicelint design.cir --json               # machine-readable
spicelint design.cir --disable SL002
```

As a pre-commit hook:

```yaml
repos:
  - repo: https://github.com/f20220970-debug/spicelint
    rev: main
    hooks:
      - id: spicelint
```

## Tests

`tests/fixtures/` holds one broken netlist per rule and two clean ones, including a MOSFET subcircuit. Each test checks that exactly the expected codes fire.

```bash
pytest -q
```
