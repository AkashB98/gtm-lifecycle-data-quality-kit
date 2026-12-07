#!/usr/bin/env python3
"""Golden evals -> eval_report.json (byte-stable: sorted keys, no
timestamps, no randomness beyond the fixed seeds).

E1 determinism          clean stream identical across two generations
E2 exact recovery       per class: detector findings == planted record
E3 cleaning restores    per class + combined: cleaned metrics == clean
E4 distortion direction each class moves conversion / cycle as designed
E5 combined totals      combined findings == combined planted, by class
E6 scope guard          DEFECT_CLASSES is exactly the four classes
E7 hand-checked metrics a 3-account fixture computed by hand
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from gtm_lifecycle_dq.detect import clean_events, find_defects
from gtm_lifecycle_dq.generator import INJECTORS, generate_clean, generate_dirty
from gtm_lifecycle_dq.metrics import compute_metrics, impact_table
from gtm_lifecycle_dq.model import DEFECT_CLASSES, Event


def _counts(items, key="defect_class"):
    out: dict[str, int] = {}
    for it in items:
        out[it[key]] = out.get(it[key], 0) + 1
    return out


def main() -> int:
    evals = []

    def record(eid, name, passed, detail):
        evals.append({"id": eid, "name": name, "passed": bool(passed), "detail": detail})

    clean = generate_clean()

    # E1
    again = generate_clean()
    record("E1", "determinism", clean == again,
           f"clean stream {len(clean)} events identical across generations")

    # E2 + E3 per class
    e2_ok, e3_ok, e2_detail, e3_detail = True, True, {}, {}
    for cls, injector in INJECTORS.items():
        dirty, planted = injector(clean)
        found = [f for f in find_defects(dirty) if f["defect_class"] == cls]
        e2_detail[cls] = {"planted": len(planted), "found": len(found)}
        e2_ok &= len(found) == len(planted)
        restored = compute_metrics(clean_events(dirty)) == compute_metrics(clean)
        e3_detail[cls] = {"restored": restored}
        e3_ok &= restored
    record("E2", "exact planted recovery per class", e2_ok, e2_detail)
    record("E3", "cleaning restores clean metrics per class", e3_ok, e3_detail)

    # E4 distortion directions as designed (see README):
    # regression: conv down, cycle down | skip: conv up, cycle down
    # orphan: conv down, cycle up       | disorder: conv down, cycle up
    rows = {r["defect_class"]: r for r in impact_table()}
    expected = {
        "stage-regression": (-1, -1),
        "stage-skip": (+1, -1),
        "orphan-touch": (-1, +1),
        "timestamp-disorder": (-1, +1),
    }
    e4_detail, e4_ok = {}, True
    for cls, (cs, ys) in expected.items():
        r = rows[cls]
        cd = r["conversion_distortion_pp"]
        yd = r["mean_cycle_distortion_days"]
        ok = (cd != 0 and (cd > 0) == (cs > 0)) and (yd != 0 and (yd > 0) == (ys > 0))
        e4_detail[cls] = {"conversion_distortion_pp": cd,
                          "mean_cycle_distortion_days": yd, "as_designed": ok}
        e4_ok &= ok
    record("E4", "distortion direction per class", e4_ok, e4_detail)

    # E5 combined
    dirty_all, planted_all = generate_dirty()
    found_all = find_defects(dirty_all)
    e5_ok = _counts(found_all) == _counts(planted_all) and \
        compute_metrics(clean_events(dirty_all)) == compute_metrics(clean)
    record("E5", "combined stream exact recovery + restoration", e5_ok,
           {"planted_by_class": _counts(planted_all),
            "found_by_class": _counts(found_all)})

    # E6
    record("E6", "scope: exactly four defect classes",
           DEFECT_CLASSES == ["stage-regression", "stage-skip",
                              "orphan-touch", "timestamp-disorder"],
           {"defect_classes": DEFECT_CLASSES})

    # E7 hand fixture: A wins in 20d, B stalls at MQL, C loses in 10d.
    fixture = [
        Event(0, "A", "stage", "Lead", 0), Event(1, "A", "stage", "MQL", 5),
        Event(2, "A", "stage", "SQL", 10), Event(3, "A", "stage", "Opportunity", 15),
        Event(4, "A", "stage", "Closed-Won", 20),
        Event(5, "B", "stage", "Lead", 0), Event(6, "B", "stage", "MQL", 3),
        Event(7, "C", "stage", "Lead", 0), Event(8, "C", "stage", "MQL", 2),
        Event(9, "C", "stage", "SQL", 4), Event(10, "C", "stage", "Opportunity", 6),
        Event(11, "C", "stage", "Closed-Lost", 10),
    ]
    m = compute_metrics(fixture)
    e7_ok = m == {"accounts": 3, "converted": 1,
                  "conversion_rate": round(1 / 3, 6), "mean_cycle_days": 20.0}
    record("E7", "hand-checked metrics fixture", e7_ok, {"metrics": m})

    passed = sum(1 for e in evals if e["passed"])
    report = {
        "kit": "gtm-lifecycle-data-quality-kit",
        "seed": 42,
        "accounts": 200,
        "evals": evals,
        "passed": passed,
        "total": len(evals),
        "impact_table": impact_table(),
        "clean_metrics": compute_metrics(clean),
    }
    out = Path(__file__).parent / "eval_report.json"
    out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(f"{passed}/{len(evals)} evals passed -> {out}")
    return 0 if passed == len(evals) else 1


if __name__ == "__main__":
    sys.exit(main())
