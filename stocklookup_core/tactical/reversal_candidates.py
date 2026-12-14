"""T0-only rules shared by prospective shadow collection and offline replay."""
from __future__ import annotations

from typing import Any, Mapping

R8_RULE_ID = "R8_SELLING_PRESSURE_EASING"
R6_RULE_ID = "R6_EARLY_REVERSAL_CANDIDATE"
CONFIRMATION_RULE_IDS = ("R6_EARLY_REVERSAL_CANDIDATE", "R3_UPTREND_CONFIRMED_DEFAULT", "R2_BREAKOUT_READY_CONFIRMED")
BREAKDOWN_RULE_IDS = ("R5_BREAKDOWN_RISK", "R9_DOWNTREND_DEFAULT")
UPPER_HALF_MOMENTUM = frozenset({"UPPER_QUARTILE", "UPPER_MIDDLE"})

class TacticalReversalProbePolicyEvaluationError(ValueError):
    """A cohort, evidence, or temporal contract required by this evaluation was not met."""


# --------------------------------------------------------------------------------------
# Shadow candidate policies.  Each evaluator reads only the current row's own
# classifier-produced rule_id/signals plus, where declared, the immediately adjacent
# prior row's rule_id for the same ticker.  None ever reads a later session.
# --------------------------------------------------------------------------------------

def _is_r8(record: Mapping[str, Any]) -> bool:
    return record.get("rule_id") == R8_RULE_ID


def candidate_r8_momentum_bucket_subset(row: Mapping[str, Any]) -> dict[str, Any]:
    """Strict subset of R8: only the market-relative-momentum-upper-half confirmation arm.

    Drops R8's weaker "today's return positive" arm entirely.  Since R8 only fires when
    momentum_20d is not yet positive, this is by construction a pre-momentum-positive
    signal -- the milestone's required strict-subset-of-R8 candidate.
    """
    record = row["record"]
    if not _is_r8(record):
        return {"eligible": False, "reason_codes": ["NOT_R8_SELLING_PRESSURE_EASING"]}
    bucket = (record.get("signals") or {}).get("momentum_bucket")
    if bucket is None:
        return {"eligible": None, "reason_codes": ["MOMENTUM_BUCKET_UNAVAILABLE"]}
    if bucket in UPPER_HALF_MOMENTUM:
        return {"eligible": True, "reason_codes": ["R8_WITH_MARKET_RELATIVE_MOMENTUM_UPPER_HALF"]}
    return {"eligible": False, "reason_codes": ["R8_MOMENTUM_BUCKET_NOT_UPPER_HALF"]}


def candidate_r8_two_session_persistence(row: Mapping[str, Any]) -> dict[str, Any]:
    """R8 required on two consecutive reconstructed sessions before PROBE_ELIGIBLE.

    A single-day easing blip (the PAN 2026-09-09 pattern) never qualifies.  If the
    immediately adjacent prior session is unavailable (no candidate row, or a genuine
    calendar gap), persistence cannot be confirmed and the row is explicitly marked
    unevaluable -- never defaulted to eligible or ineligible.
    """
    record = row["record"]
    if not _is_r8(record):
        return {"eligible": False, "reason_codes": ["NOT_R8_SELLING_PRESSURE_EASING"]}
    prior_row = row.get("prior_row")
    if prior_row is None:
        reason = "PRIOR_SESSION_GAP" if row.get("prior_row_gap") else "NO_PRIOR_SESSION_EVIDENCE"
        return {"eligible": None, "reason_codes": [reason, "PERSISTENCE_UNEVALUABLE"]}
    if _is_r8(prior_row["record"]):
        return {"eligible": True, "reason_codes": ["TWO_CONSECUTIVE_SESSION_R8_PERSISTENCE"]}
    return {"eligible": False, "reason_codes": ["PRIOR_SESSION_NOT_R8_NO_PERSISTENCE"]}


def candidate_r8_volume_return_no_breakdown_quartile(row: Mapping[str, Any]) -> dict[str, Any]:
    """R8 plus elevated relative volume and a positive same-day return.

    Excludes the bottom-quartile market-relative momentum cohort (an existing breakdown
    exclusion signal) rather than inventing a new threshold.
    """
    record = row["record"]
    if not _is_r8(record):
        return {"eligible": False, "reason_codes": ["NOT_R8_SELLING_PRESSURE_EASING"]}
    signals = record.get("signals") or {}
    elevated = signals.get("elevated_volume_vs_cohort_median")
    today_return = signals.get("return_1d")
    bucket = signals.get("momentum_bucket")
    if elevated is None or not isinstance(today_return, (int, float)) or bucket is None:
        return {"eligible": None, "reason_codes": ["REQUIRED_SIGNAL_DIMENSION_UNAVAILABLE"]}
    if bucket == "LOWER_QUARTILE":
        return {"eligible": False, "reason_codes": ["BREAKDOWN_QUARTILE_EXCLUSION"]}
    if elevated is True and today_return > 0:
        return {"eligible": True, "reason_codes": ["ELEVATED_RELATIVE_VOLUME_AND_POSITIVE_RETURN_NO_BREAKDOWN_QUARTILE"]}
    return {"eligible": False, "reason_codes": ["VOLUME_OR_RETURN_CONDITION_NOT_MET"]}


CANDIDATE_POLICIES: dict[str, dict[str, Any]] = {
    "CANDIDATE_A_R8_MOMENTUM_BUCKET_SUBSET": {
        "evaluator": candidate_r8_momentum_bucket_subset,
        "description": (
            "Strict subset of R8: requires only the market-relative-momentum-upper-half "
            "confirmation arm, dropping R8's weaker today-positive-only arm. Fires before "
            "momentum_20d turns positive, since R8 itself already requires momentum_20d<=0."
        ),
        "fields_used": ["rule_id", "signals.momentum_bucket"],
    },
    "CANDIDATE_B_R8_TWO_SESSION_PERSISTENCE": {
        "evaluator": candidate_r8_two_session_persistence,
        "description": (
            "R8 required on two consecutive reconstructed sessions for the same ticker "
            "before PROBE_ELIGIBLE; a single-day easing blip never qualifies."
        ),
        "fields_used": ["rule_id", "prior_session.rule_id"],
    },
    "CANDIDATE_C_R8_VOLUME_RETURN_NO_BREAKDOWN_QUARTILE": {
        "evaluator": candidate_r8_volume_return_no_breakdown_quartile,
        "description": (
            "R8 plus elevated provider-relative volume and a positive same-day return, "
            "excluding the bottom-quartile market-relative momentum breakdown cohort."
        ),
        "fields_used": ["rule_id", "signals.elevated_volume_vs_cohort_median", "signals.return_1d", "signals.momentum_bucket"],
    },
}


def evaluate_candidate(name: str, row: Mapping[str, Any]) -> dict[str, Any]:
    policy = CANDIDATE_POLICIES.get(name)
    if policy is None:
        raise TacticalReversalProbePolicyEvaluationError(f"UNKNOWN_CANDIDATE_POLICY:{name}")
    return policy["evaluator"](row)
