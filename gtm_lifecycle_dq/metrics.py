"""Naive CRM dashboard metrics -- the readouts defects distort.

These are the formulas a typical lifecycle dashboard applies when it
trusts the stream as stored:

* total accounts   = distinct account ids appearing in ANY event
                     (stage or touch) -- touch-only ids count.
* current stage    = stage of an account's stage event with the
                     greatest timestamp; if a touch is timestamped
                     after that event, the account has no current
                     stage (the touch is the latest activity).
* conversion rate  = accounts whose current stage is Closed-Won
                     / total accounts.
* mean cycle days  = mean, over converted accounts, of
                     (Closed-Won day - Lead day).

Cleaning (see detect.clean_events) removes / repairs exactly the
defect events, so the same formulas on the cleaned stream return the
true readouts.
"""
from __future__ import annotations

from .model import Event


def compute_metrics(events: list[Event]) -> dict:
    accounts: dict[str, list[Event]] = {}
    for ev in events:
        accounts.setdefault(ev.account_id, []).append(ev)

    converted = 0
    cycles: list[int] = []
    for _acct, evs in accounts.items():
        stage_evs = [e for e in evs if e.kind == "stage"]
        if not stage_evs:
            continue  # touch-only id: in the denominator, never converts
        latest = max(evs, key=lambda e: (e.day, e.seq))
        if latest.kind != "stage" or latest.stage != "Closed-Won":
            continue
        lead = min((e for e in stage_evs if e.stage == "Lead"),
                   key=lambda e: e.day, default=None)
        if lead is None:
            continue
        converted += 1
        cycles.append(latest.day - lead.day)

    total = len(accounts)
    return {
        "accounts": total,
        "converted": converted,
        "conversion_rate": round(converted / total, 6) if total else 0.0,
        "mean_cycle_days": round(sum(cycles) / len(cycles), 6) if cycles else 0.0,
    }


def impact_row(defect_class: str, dirty_events, clean_reference_events) -> dict:
    """WITH-defects vs CLEANED readouts for one defect class.

    ``clean_reference_events`` is the stream after cleaning the dirty
    stream, which the evals prove equals the original clean stream's
    metrics exactly.
    """
    from .detect import clean_events

    with_defects = compute_metrics(dirty_events)
    cleaned = compute_metrics(clean_events(dirty_events))
    assert clean_reference_events is None or cleaned == compute_metrics(clean_reference_events)
    return {
        "defect_class": defect_class,
        "conversion_with_defects": with_defects["conversion_rate"],
        "conversion_cleaned": cleaned["conversion_rate"],
        "conversion_distortion_pp": round(
            (with_defects["conversion_rate"] - cleaned["conversion_rate"]) * 100, 4),
        "mean_cycle_with_defects": with_defects["mean_cycle_days"],
        "mean_cycle_cleaned": cleaned["mean_cycle_days"],
        "mean_cycle_distortion_days": round(
            with_defects["mean_cycle_days"] - cleaned["mean_cycle_days"], 4),
    }


def impact_table(seed: int = 42, n_accounts: int = 200) -> list[dict]:
    """One row per defect class (injected alone) plus a combined row."""
    from .generator import INJECTORS, generate_clean, generate_dirty

    clean = generate_clean(seed, n_accounts)
    rows = []
    for cls, injector in INJECTORS.items():
        dirty, _planted = injector(clean)
        rows.append(impact_row(cls, dirty, clean))
    dirty_all, _ = generate_dirty(seed, n_accounts)
    rows.append(impact_row("all-four-combined", dirty_all, clean))
    return rows
