"""Core model: one funnel, stage ordering, and the event record.

Funnel (the only funnel in this kit):

    Lead -> MQL -> SQL -> Opportunity -> Closed-Won / Closed-Lost

Closed-Won and Closed-Lost are both terminal and share order 4.
An event is either a lifecycle ``stage`` transition or a marketing
``touch`` (no stage). Time is an integer day offset from 2026-01-01,
so every timestamp is exact integer arithmetic -- no floats, no
wall clock, no timezone surprises.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

STAGES = ["Lead", "MQL", "SQL", "Opportunity", "Closed-Won", "Closed-Lost"]
STAGE_ORDER = {
    "Lead": 0,
    "MQL": 1,
    "SQL": 2,
    "Opportunity": 3,
    "Closed-Won": 4,
    "Closed-Lost": 4,
}
TERMINAL = {"Closed-Won", "Closed-Lost"}

# The exactly-four defect classes this kit detects. Duplicate-record
# and routing-rule checks are deliberately NOT here: a separate,
# already-shipped kit owns those (see README).
DEFECT_CLASSES = [
    "stage-regression",
    "stage-skip",
    "orphan-touch",
    "timestamp-disorder",
]


@dataclass(frozen=True)
class Event:
    seq: int          # arrival / ingestion order in the stream
    account_id: str
    kind: str         # "stage" or "touch"
    stage: str | None  # None for touches
    day: int          # days since 2026-01-01

    def to_dict(self) -> dict:
        return {
            "seq": self.seq,
            "account_id": self.account_id,
            "kind": self.kind,
            "stage": self.stage,
            "day": self.day,
        }

    @staticmethod
    def from_dict(d: dict) -> "Event":
        return Event(
            seq=int(d["seq"]),
            account_id=str(d["account_id"]),
            kind=str(d["kind"]),
            stage=d["stage"],
            day=int(d["day"]),
        )


def with_day(ev: Event, day: int) -> Event:
    return replace(ev, day=day)
