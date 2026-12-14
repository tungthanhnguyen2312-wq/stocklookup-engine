"""Research-only cross-sectional axes over retained quarterly feature proxies."""
from __future__ import annotations
from pathlib import Path

from stocklookup_core.financial.fundamental_percentiles import AXES, build_artifact
from stocklookup_core.financial.fundamental_research_cohort_selection import resolve_current_fundamental_cohort

__all__ = ["AXES", "build_artifact", "execute"]

ROOT = Path(__file__).resolve().parents[2]


def execute(*, root: Path = ROOT, cohort_selector: str | None = None):
    """Resolve the versioned current cohort; legacy use requires an explicit selector."""
    return resolve_current_fundamental_cohort(root, selector=cohort_selector)["artifact"]
