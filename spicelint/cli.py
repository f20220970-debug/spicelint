"""spicelint [--json] [--disable SL002,...] FILE...

Exit code 0 when clean, 1 when any error is found, so it can gate CI or
a pre-commit hook. Warnings alone do not fail unless --strict is set.
"""
import argparse
import json
import sys
from pathlib import Path

from .model import parse
from .rules import lint


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="spicelint")
    ap.add_argument("files", nargs="+")
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    ap.add_argument("--disable", default="", help="comma-separated rule codes to skip")
    ap.add_argument("--strict", action="store_true", help="fail on warnings too")
    args = ap.parse_args(argv)
    disabled = {c.strip().upper() for c in args.disable.split(",") if c.strip()}

    report, failed = [], False
    for f in args.files:
        path = Path(f)
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError as e:
            print(f"{f}: cannot read: {e}", file=sys.stderr)
            failed = True
            continue
        for finding in lint(parse(text, f), disabled):
            report.append({"file": f, **finding.__dict__})
            if finding.severity == "error" or args.strict:
                failed = True
            if not args.json:
                print(finding.format(f))
    if args.json:
        print(json.dumps(report, indent=2))
    elif not report:
        print(f"{len(args.files)} file(s) clean")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
