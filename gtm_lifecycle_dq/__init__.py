"""gtm-lifecycle-data-quality-kit: lifecycle funnel data quality.

Synthetic CRM lifecycle events over one funnel, four defect classes,
and the KPI impact of each defect on conversion and cycle time.
Stdlib only, deterministic, no network.
"""
from .model import DEFECT_CLASSES, STAGES
from .generator import generate_clean, generate_dirty
from .detect import find_defects, clean_events
from .metrics import compute_metrics, impact_table

__all__ = [
    "DEFECT_CLASSES",
    "STAGES",
    "generate_clean",
    "generate_dirty",
    "find_defects",
    "clean_events",
    "compute_metrics",
    "impact_table",
]
