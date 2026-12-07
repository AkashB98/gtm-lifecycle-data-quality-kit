#!/usr/bin/env python3
"""End-to-end demo: clean stream -> inject 4 defect classes ->
detect -> clean -> prove the KPI readouts are restored exactly."""
import sys

from gtm_lifecycle_dq.cli import _print_table
from gtm_lifecycle_dq.detect import clean_events, find_defects
from gtm_lifecycle_dq.generator import generate_clean, generate_dirty
from gtm_lifecycle_dq.metrics import compute_metrics, impact_table


def main() -> int:
    clean = generate_clean()
    dirty, planted = generate_dirty()
    print(f"Clean stream: {len(clean)} stage events, "
          f"{compute_metrics(clean)['accounts']} accounts")
    print(f"Dirty stream: {len(dirty)} events ({len(planted)} planted defects)")

    findings = find_defects(dirty)
    counts: dict[str, int] = {}
    for f in findings:
        counts[f["defect_class"]] = counts.get(f["defect_class"], 0) + 1
    print(f"Findings by class: {counts}")
    assert len(findings) == len(planted), "detector must recover every planted defect"

    restored = compute_metrics(clean_events(dirty))
    truth = compute_metrics(clean)
    assert restored == truth, f"cleaning must restore metrics: {restored} != {truth}"
    print(f"Cleaned metrics restore the truth exactly: {truth}")

    print("\nKPI impact table (each class injected alone, then combined):")
    _print_table(impact_table())
    print("\nDemo OK: every planted defect found, every readout restored.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
