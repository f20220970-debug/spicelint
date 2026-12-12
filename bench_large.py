"""Times spicelint on a generated RC ladder with N sections.

    python bench_large.py 10000 100000
"""
import sys
import time

from spicelint.model import parse
from spicelint.rules import lint


def ladder(n: int) -> str:
    lines = ["rc ladder", "V1 n0 0 1"]
    for i in range(n):
        lines += [f"R{i} n{i} n{i + 1} 1k", f"C{i} n{i + 1} 0 1p"]
    lines.append(f"Rload n{n} 0 1meg")
    return "\n".join(lines + [".end"])


if __name__ == "__main__":
    for n in [int(a) for a in sys.argv[1:]] or [10_000, 100_000]:
        text = ladder(n)
        t = time.perf_counter()
        f = lint(parse(text))
        print(f"{2 * n + 2:>8} elements: {1000 * (time.perf_counter() - t):8.1f} ms, {len(f)} findings")
