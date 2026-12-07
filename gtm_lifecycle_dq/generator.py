"""Deterministic synthetic CRM lifecycle stream + defect injectors.

The clean generator builds accounts that walk the single funnel with
seeded probabilities and seeded stage durations. It emits stage events
only -- no touches -- in chronological (== arrival) order.

Each injector adds exactly one defect class and returns the planting
record in the same units the detector reports findings, so evals can
assert exact recovery:

* stage-regression   -- 1 finding per regressed stage event
* stage-skip          -- 1 finding per skipping stage event
* orphan-touch        -- 1 finding per orphan touch event
* timestamp-disorder  -- 1 finding per affected account

Target selection is deliberate, and documented in the README: the
regression injector hits the longest-cycle won accounts and the
disorder injector the shortest-cycle ones, so the *direction* of the
KPI distortion is a property of the design, not luck.
"""
from __future__ import annotations

import random

from .model import Event

BASE_SEED = 42
DEFAULT_ACCOUNTS = 200


def generate_clean(seed: int = BASE_SEED, n_accounts: int = DEFAULT_ACCOUNTS) -> list[Event]:
    rng = random.Random(seed)
    events: list[Event] = []
    seq = 0
    for i in range(1, n_accounts + 1):
        acct = f"ACCT-{i:04d}"
        day = rng.randint(0, 30)

        def emit(stage: str, d: int) -> None:
            nonlocal seq
            events.append(Event(seq=seq, account_id=acct, kind="stage", stage=stage, day=d))
            seq += 1

        emit("Lead", day)
        if rng.random() >= 0.85:
            continue
        day += rng.randint(2, 9)
        emit("MQL", day)
        if rng.random() >= 0.70:
            continue
        day += rng.randint(2, 9)
        emit("SQL", day)
        if rng.random() >= 0.65:
            continue
        day += rng.randint(2, 9)
        emit("Opportunity", day)
        if rng.random() >= 0.80:
            continue
        day += rng.randint(2, 9)
        emit("Closed-Won" if rng.random() < 0.60 else "Closed-Lost", day)
    return events


# ---------------------------------------------------------------- helpers

def _won_cycles(events: list[Event]) -> list[tuple[int, str, int, int]]:
    """(cycle_days, account_id, lead_day, won_day) for Closed-Won accounts."""
    by_acct: dict[str, list[Event]] = {}
    for ev in events:
        if ev.kind == "stage":
            by_acct.setdefault(ev.account_id, []).append(ev)
    out = []
    for acct, evs in by_acct.items():
        won = [e for e in evs if e.stage == "Closed-Won"]
        lead = [e for e in evs if e.stage == "Lead"]
        if won and lead:
            out.append((won[0].day - lead[0].day, acct, lead[0].day, won[0].day))
    return out


def _next_seq(events: list[Event]) -> int:
    return max((e.seq for e in events), default=-1) + 1


# -------------------------------------------------------------- injectors

def inject_stage_regression(events, seed=101, count=8, exclude=frozenset()):
    """Append a backwards stage event (MQL) after close on the
    longest-cycle won accounts: they fall out of the Closed-Won
    current-stage bucket, so conversion and mean cycle both read low."""
    rng = random.Random(seed)
    cands = sorted(_won_cycles(events), reverse=True)  # longest cycle first
    picked = [c for c in cands if c[1] not in exclude][:count]
    out = list(events)
    seq = _next_seq(out)
    planted = []
    for _cycle, acct, _lead, won_day in picked:
        ev = Event(seq=seq, account_id=acct, kind="stage", stage="MQL",
                   day=won_day + rng.randint(2, 5))
        seq += 1
        out.append(ev)
        planted.append({"defect_class": "stage-regression",
                        "account_id": acct, "seq": ev.seq})
    return out, planted


def inject_stage_skip(events, seed=102, count=10, exclude=frozenset()):
    """Append Closed-Won directly after MQL (no SQL / Opportunity) on
    accounts that stalled at MQL: conversion reads high, and the
    instant 'close' drags mean cycle down."""
    rng = random.Random(seed)
    by_acct: dict[str, list[Event]] = {}
    for ev in events:
        if ev.kind == "stage":
            by_acct.setdefault(ev.account_id, []).append(ev)
    picked = []
    for acct in sorted(by_acct):
        evs = sorted(by_acct[acct], key=lambda e: e.day)
        if evs[-1].stage == "MQL" and acct not in exclude:
            picked.append((acct, evs[-1].day))
    picked = picked[:count]
    out = list(events)
    seq = _next_seq(out)
    planted = []
    for acct, last_day in picked:
        ev = Event(seq=seq, account_id=acct, kind="stage", stage="Closed-Won",
                   day=last_day + rng.randint(1, 3))
        seq += 1
        out.append(ev)
        planted.append({"defect_class": "stage-skip",
                        "account_id": acct, "seq": ev.seq})
    return out, planted


def inject_orphan_touch(events, seed=103, count_unknown=12, count_postclose=6,
                        exclude=frozenset()):
    """Two orphan shapes: touches for account ids that have no
    lifecycle record at all (they inflate the account denominator),
    and touches timestamped after an account has closed (on the
    shortest-cycle won accounts, knocking fast closers out of the
    current-stage Won bucket, so mean cycle reads high)."""
    rng = random.Random(seed)
    out = list(events)
    seq = _next_seq(out)
    planted = []
    for i in range(1, count_unknown + 1):
        acct = f"ORPH-{i:03d}"
        for _ in range(rng.randint(1, 2)):
            ev = Event(seq=seq, account_id=acct, kind="touch", stage=None,
                       day=rng.randint(0, 60))
            seq += 1
            out.append(ev)
            planted.append({"defect_class": "orphan-touch",
                            "account_id": acct, "seq": ev.seq})
    cands = sorted(_won_cycles(events))  # shortest cycle first
    picked = [c for c in cands if c[1] not in exclude][:count_postclose]
    for _cycle, acct, _lead, won_day in picked:
        ev = Event(seq=seq, account_id=acct, kind="touch", stage=None,
                   day=won_day + rng.randint(1, 6))
        seq += 1
        out.append(ev)
        planted.append({"defect_class": "orphan-touch",
                        "account_id": acct, "seq": ev.seq})
    return out, planted


def inject_timestamp_disorder(events, seed=104, count=8, exclude=frozenset()):
    """Swap the timestamps of the Lead and Closed-Won events on the
    shortest-cycle won accounts: the close is now timestamped before
    the lead existed. Sorted by timestamp, the account's latest event
    is its Lead, so it drops out of the Won bucket (conversion reads
    low) and the surviving won mean cycle reads high."""
    cands = sorted(_won_cycles(events))  # shortest cycle first
    picked = [c[1] for c in cands if c[1] not in exclude][:count]
    picked_set = set(picked)
    lead_day, won_day = {}, {}
    for ev in events:
        if ev.account_id in picked_set:
            if ev.stage == "Lead":
                lead_day[ev.account_id] = ev.day
            elif ev.stage == "Closed-Won":
                won_day[ev.account_id] = ev.day
    out = []
    planted = []
    for ev in events:
        if ev.account_id in picked_set and ev.stage == "Lead":
            out.append(Event(ev.seq, ev.account_id, ev.kind, ev.stage,
                             won_day[ev.account_id]))
        elif ev.account_id in picked_set and ev.stage == "Closed-Won":
            out.append(Event(ev.seq, ev.account_id, ev.kind, ev.stage,
                             lead_day[ev.account_id]))
        else:
            out.append(ev)
    for acct in picked:
        planted.append({"defect_class": "timestamp-disorder",
                        "account_id": acct, "seq": None})
    return out, planted


INJECTORS = {
    "stage-regression": inject_stage_regression,
    "stage-skip": inject_stage_skip,
    "orphan-touch": inject_orphan_touch,
    "timestamp-disorder": inject_timestamp_disorder,
}


def generate_dirty(seed: int = BASE_SEED, n_accounts: int = DEFAULT_ACCOUNTS):
    """Clean stream + all four defect classes, on disjoint accounts
    (orphan post-close and disorder share the short-cycle won pool,
    so they are sequenced with an exclusion set)."""
    events = generate_clean(seed, n_accounts)
    planted: list[dict] = []
    used: set[str] = set()

    events, p = inject_stage_regression(events)
    planted += p
    used |= {x["account_id"] for x in p}

    events, p = inject_stage_skip(events)
    planted += p
    used |= {x["account_id"] for x in p}

    events, p = inject_timestamp_disorder(events, exclude=frozenset(used))
    planted += p
    used |= {x["account_id"] for x in p}

    events, p = inject_orphan_touch(events, exclude=frozenset(used))
    planted += p
    used |= {x["account_id"] for x in p}
    return events, planted
