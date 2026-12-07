"""Detection and cleaning for exactly four defect classes.

Rules (per account, stage events considered in timestamp order):

* timestamp-disorder -- the Lead event is timestamped AFTER the
  terminal event: the funnel start post-dates its own close, which
  is the signature of swapped / mis-entered timestamps. Repair rule
  for this pattern: swap the Lead and terminal timestamps back.
  (A Lead can never be a stage regression -- it has no prior stage --
  so this signature is disjoint from regression.)
* stage-regression -- a stage event whose stage order is below the
  maximum stage order already reached at an earlier timestamp
  (excluding the Lead-after-close disorder signature above).
* stage-skip -- a stage event that jumps more than one step forward
  from the previous stage event (e.g. MQL -> Closed-Won).
* orphan-touch -- a touch event for an account with no stage events
  at all, or timestamped after the account's terminal stage event.

Cleaning drops the flagged regression / skip / orphan events and
repairs disorder by swapping the two timestamps back. On this kit's
synthetic streams, cleaning restores the clean metrics exactly --
the evals prove it per class and combined.

NOT checked, by design: duplicate records and routing rules. A
separate already-shipped kit owns those; see README.
"""
from __future__ import annotations

from dataclasses import replace

from .model import STAGE_ORDER, TERMINAL, Event


def _by_account(events):
    out: dict[str, list[Event]] = {}
    for ev in events:
        out.setdefault(ev.account_id, []).append(ev)
    return out


def find_defects(events: list[Event]) -> list[dict]:
    findings: list[dict] = []
    for acct in sorted(_by_account(events)):
        evs = _by_account(events)[acct]
        stage_evs = sorted((e for e in evs if e.kind == "stage"),
                           key=lambda e: (e.day, e.seq))
        touches = [e for e in evs if e.kind == "touch"]
        terminal = next((e for e in stage_evs if e.stage in TERMINAL), None)
        lead = next((e for e in stage_evs if e.stage == "Lead"), None)

        disordered = (
            lead is not None and terminal is not None and lead.day > terminal.day
        )
        if disordered:
            findings.append({
                "defect_class": "timestamp-disorder",
                "account_id": acct,
                "seq": lead.seq,
                "detail": f"Lead day {lead.day} after {terminal.stage} day {terminal.day}",
            })

        # Regression / skip walk in timestamp order. On a disordered
        # account the walk uses the repaired (swapped-back) days.
        def eff_day(e: Event) -> int:
            if disordered and e.seq == lead.seq:
                return terminal.day
            if disordered and e.seq == terminal.seq:
                return lead.day
            return e.day

        walk = sorted(stage_evs, key=lambda e: (eff_day(e), e.seq))
        max_order = -1
        prev_order = None
        for e in walk:
            order = STAGE_ORDER[e.stage]
            if prev_order is not None and order - prev_order > 1:
                findings.append({
                    "defect_class": "stage-skip",
                    "account_id": acct,
                    "seq": e.seq,
                    "detail": f"jump of {order - prev_order} stages into {e.stage}",
                })
            elif order < max_order:
                findings.append({
                    "defect_class": "stage-regression",
                    "account_id": acct,
                    "seq": e.seq,
                    "detail": f"{e.stage} after max stage order {max_order} reached",
                })
            max_order = max(max_order, order)
            prev_order = order

        for t in touches:
            if not stage_evs:
                findings.append({
                    "defect_class": "orphan-touch",
                    "account_id": acct,
                    "seq": t.seq,
                    "detail": "touch for account with no lifecycle record",
                })
            elif terminal is not None and t.day > terminal.day and not disordered:
                findings.append({
                    "defect_class": "orphan-touch",
                    "account_id": acct,
                    "seq": t.seq,
                    "detail": f"touch on day {t.day} after close on day {terminal.day}",
                })
            elif terminal is not None and disordered and t.day > lead.day:
                # terminal's repaired day is the (larger) original Lead day
                findings.append({
                    "defect_class": "orphan-touch",
                    "account_id": acct,
                    "seq": t.seq,
                    "detail": f"touch on day {t.day} after close on day {lead.day}",
                })

    findings.sort(key=lambda f: (f["defect_class"], f["account_id"], f["seq"]))
    return findings


def clean_events(events: list[Event]) -> list[Event]:
    findings = find_defects(events)
    drop_seqs = {f["seq"] for f in findings
                 if f["defect_class"] in ("stage-regression", "stage-skip",
                                          "orphan-touch")}
    # Disorder repair: swap Lead / terminal days back per account.
    by_acct = _by_account(events)
    swaps: dict[int, int] = {}  # seq -> repaired day
    for f in findings:
        if f["defect_class"] != "timestamp-disorder":
            continue
        evs = by_acct[f["account_id"]]
        lead = next(e for e in evs if e.stage == "Lead")
        terminal = next(e for e in evs if e.kind == "stage" and e.stage in TERMINAL)
        swaps[lead.seq] = terminal.day
        swaps[terminal.seq] = lead.day

    out = []
    for ev in events:
        if ev.seq in drop_seqs:
            continue
        if ev.seq in swaps:
            ev = replace(ev, day=swaps[ev.seq])
        out.append(ev)
    return out
