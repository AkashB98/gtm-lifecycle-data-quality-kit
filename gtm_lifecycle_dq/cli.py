"""CLI: print the KPI impact table, findings summary, or metrics."""
from __future__ import annotations

import argparse
import json
import sys

from .detect import find_defects
from .generator import generate_clean, generate_dirty
from .metrics import compute_metrics, impact_table


def _print_table(rows) -> None:
    print(f"{'defect class':<20} {'conv WITH':>10} {'conv CLEAN':>11} "
          f"{'distort pp':>11} {'cycle WITH':>11} {'cycle CLEAN':>12} {'distort d':>10}")
    for r in rows:
        print(f"{r['defect_class']:<20} {r['conversion_with_defects']:>10.4f} "
              f"{r['conversion_cleaned']:>11.4f} {r['conversion_distortion_pp']:>11.2f} "
              f"{r['mean_cycle_with_defects']:>11.2f} "
              f"{r['mean_cycle_cleaned']:>12.2f} {r['mean_cycle_distortion_days']:>10.2f}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="gtm-lifecycle-dq")
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("table", help="KPI impact table (defects vs cleaned)")
    t.add_argument("--seed", type=int, default=42)
    t.add_argument("--accounts", type=int, default=200)
    t.add_argument("--format", choices=["text", "json"], default="text")
    f = sub.add_parser("findings", help="finding counts on the combined dirty stream")
    f.add_argument("--seed", type=int, default=42)
    f.add_argument("--accounts", type=int, default=200)
    m = sub.add_parser("metrics", help="clean-stream headline metrics")
    m.add_argument("--seed", type=int, default=42)
    m.add_argument("--accounts", type=int, default=200)
    args = ap.parse_args(argv)

    if args.cmd == "table":
        rows = impact_table(args.seed, args.accounts)
        if args.format == "json":
            print(json.dumps(rows, indent=2, sort_keys=True))
        else:
            _print_table(rows)
        return 0
    if args.cmd == "findings":
        dirty, _ = generate_dirty(args.seed, args.accounts)
        counts: dict[str, int] = {}
        for finding in find_defects(dirty):
            counts[finding["defect_class"]] = counts.get(finding["defect_class"], 0) + 1
        print(json.dumps(counts, indent=2, sort_keys=True))
        return 0
    if args.cmd == "metrics":
        print(json.dumps(compute_metrics(generate_clean(args.seed, args.accounts)),
                         indent=2, sort_keys=True))
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
