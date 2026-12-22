"""LOCAL-only V-OWNER research screener joining L1 valuation and L4 fundamental trends (L5).

Joins the already-built in-memory L1 valuation index and L4 fundamental trends payloads
inside the existing private Owner surface build—never recomputing valuation or trend
metrics and never re-reading the V-OWNER snapshot or valuation context from disk.

Filters only: no score, no composite rank, no buy/sell or trade instruction. Missing or
observe-only (not ``screen_eligible``) values never pass and are never treated as 0.
Criteria whose L4 metric is ``NOT_APPLICABLE_ENTITY_CLASS`` yield ``NOT_APPLICABLE`` for
that preset (never ``FAIL``). ``NON_RECURRING_RESEARCH_LEAD`` is informational, not a
value-trap warning. PUBLIC surfaces never receive numeric values.
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
from pathlib import Path
from typing import Any, Mapping, Sequence

from stocklookup_core.acquisition.artifact_io import atomic_write_file
from stocklookup_core.acquisition.vietstock_policy import OWNER_GRANT, unavailable_source
from stocklookup_core.valuation.provider_research_valuation import (
    check_owner_surface_rights as _check_surface_rights,
    PUBLIC_SURFACE,
    load_rights,
)

CONTRACT_VERSION = "vowner_research_screen/v1"
CONFIG_RELATIVE_PATH = "config/vowner_research_screen_presets.json"
PRESETS_SCHEMA = "vowner_research_screen_presets/v1"

TIER = "PROVIDER_RESEARCH"
SOURCE_CLASS = "V-OWNER"
ATTRIBUTION = "Vietstock Finance (Owner personal account)"
KNOWLEDGE_CLOCK = "VENDOR_DATES_ONLY_NOT_PIT"
AUTHORITY = "DISPLAY_ONLY_NO_SCORE_NO_RANK_NO_TRADE_INSTRUCTION"
SURFACE = "LOCAL"
DISTRIBUTION_BOUNDARY = "LOCAL_PRIVATE_ONLY_NO_GIT_NO_PUBLIC_PUBLISH"

OUTCOME_PASS = "PASS"
OUTCOME_FAIL = "FAIL"
OUTCOME_INSUFFICIENT_DATA = "INSUFFICIENT_DATA"
OUTCOME_NOT_APPLICABLE = "NOT_APPLICABLE"
OUTCOMES: tuple[str, ...] = (
    OUTCOME_PASS,
    OUTCOME_FAIL,
    OUTCOME_INSUFFICIENT_DATA,
    OUTCOME_NOT_APPLICABLE,
)

VALUATION_USABLE = "RESEARCH_USABLE"
NOT_APPLICABLE_ENTITY_CLASS = "NOT_APPLICABLE_ENTITY_CLASS"
INSUFFICIENT_HISTORY = "INSUFFICIENT_HISTORY"
INFORMATIONAL_WARNING_CODES = frozenset({"NON_RECURRING_RESEARCH_LEAD"})
EARNINGS_QUALITY_PREFIX = "EARNINGS_QUALITY:"
ALLOWED_OPS = frozenset({">", ">=", "<", "<=", "=="})

VALUATION_COLUMNS: tuple[str, ...] = (
    "pe_ttm",
    "pb",
    "eps_ttm",
    "bvps",
    "roe_ttm",
    "roa_ttm",
    "ev_sales",
)
TREND_COLUMNS: tuple[str, ...] = (
    "revenue_ttm_yoy",
    "parent_pat_ttm_yoy",
    "revenue_fy_yoy",
    "parent_pat_fy_yoy",
    "revenue_latest_q_yoy",
    "parent_pat_latest_q_yoy",
    "ocf_to_parent_pat_ttm",
    "debt_yoy",
    "ocf_ttm_yoy",
    "receivables_yoy",
    "receivables_vs_revenue_spread",
    "inventory_yoy",
    "inventory_vs_revenue_spread",
    "share_count_change_yoy",
    "cash_dividends_paid_to_ocf_ttm",
    "roe_ttm",
)

_ALLOWED_METRICS = frozenset(
    {f"valuation.{k}" for k in VALUATION_COLUMNS}
    | {f"trends.{k}" for k in TREND_COLUMNS}
)


def _repo_root(repo_root: Path | None = None) -> Path:
    return Path(repo_root) if repo_root is not None else Path(__file__).resolve().parents[2]


def _is_finite_number(val: Any) -> bool:
    return isinstance(val, (int, float)) and not isinstance(val, bool) and math.isfinite(val)


def _validate_criterion(raw: Any, *, preset_id: str, idx: int) -> dict[str, Any]:
    if not isinstance(raw, Mapping):
        raise ValueError(f"VOWNER_SCREEN_PRESET_CRITERION_INVALID:{preset_id}:{idx}")
    metric = str(raw.get("metric") or "").strip()
    if metric not in _ALLOWED_METRICS:
        raise ValueError(f"VOWNER_SCREEN_PRESET_METRIC_INVALID:{preset_id}:{metric}")
    op = str(raw.get("op") or "").strip()
    if op not in ALLOWED_OPS:
        raise ValueError(f"VOWNER_SCREEN_PRESET_OP_INVALID:{preset_id}:{op}")
    threshold = raw.get("threshold")
    if not _is_finite_number(threshold):
        raise ValueError(f"VOWNER_SCREEN_PRESET_THRESHOLD_INVALID:{preset_id}:{metric}")
    is_valuation = metric.startswith("valuation.")
    req_elig = raw.get("require_screen_eligible")
    if req_elig is not None and not isinstance(req_elig, bool):
        raise ValueError(f"VOWNER_SCREEN_PRESET_ELIG_FLAG_INVALID:{preset_id}:{metric}")
    req_pos = raw.get("require_positive", False)
    if not isinstance(req_pos, bool):
        raise ValueError(f"VOWNER_SCREEN_PRESET_POSITIVE_FLAG_INVALID:{preset_id}:{metric}")
    allow_eq = raw.get("allow_earnings_quality_observe_only", False)
    if not isinstance(allow_eq, bool) or (allow_eq and not is_valuation):
        raise ValueError(f"VOWNER_SCREEN_PRESET_EQ_FLAG_INVALID:{preset_id}:{metric}")
    return {
        "metric": metric,
        "op": op,
        "threshold": float(threshold),
        # Valuation columns ALWAYS require screen_eligible=True (observe-only never passes).
        "require_screen_eligible": True if is_valuation else bool(req_elig or False),
        "require_positive": req_pos,
        # L7: a value-trap review preset may still read a value that is observe-only ONLY because of
        # the L1 earnings-quality gate (EARNINGS_QUALITY:*), so flagged names stay on the review list.
        "allow_earnings_quality_observe_only": allow_eq,
    }


def load_presets_config(
    repo_root: Path | None = None,
    *,
    config_path: Path | None = None,
) -> dict[str, Any]:
    """Load and validate Owner-editable research screener presets from JSON."""
    if config_path is not None:
        path = Path(config_path)
    else:
        candidate = _repo_root(repo_root) / CONFIG_RELATIVE_PATH
        path = candidate if candidate.is_file() else Path(__file__).resolve().parents[2] / CONFIG_RELATIVE_PATH
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, Mapping) or data.get("schema") != PRESETS_SCHEMA:
        raise ValueError("VOWNER_SCREEN_PRESETS_SCHEMA_INVALID")

    raw_info = data.get("informational_warning_codes")
    if raw_info is None:
        info_codes = sorted(INFORMATIONAL_WARNING_CODES)
    elif isinstance(raw_info, list) and all(isinstance(c, str) and c.strip() for c in raw_info):
        info_codes = sorted({c.strip() for c in raw_info})
    else:
        raise ValueError("VOWNER_SCREEN_PRESETS_INFO_CODES_INVALID")

    raw_presets = data.get("presets")
    if not isinstance(raw_presets, list) or not raw_presets:
        raise ValueError("VOWNER_SCREEN_PRESETS_EMPTY")

    presets: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for p_idx, item in enumerate(raw_presets):
        if not isinstance(item, Mapping):
            raise ValueError(f"VOWNER_SCREEN_PRESET_INVALID:{p_idx}")
        pid = str(item.get("id") or "").strip()
        if not pid or pid in seen_ids:
            raise ValueError(f"VOWNER_SCREEN_PRESET_ID_INVALID:{pid or p_idx}")
        seen_ids.add(pid)
        label = str(item.get("label") or pid).strip()
        description = str(item.get("description") or "").strip()

        raw_criteria = item.get("criteria")
        if raw_criteria is None:
            raw_criteria = []
        if not isinstance(raw_criteria, list):
            raise ValueError(f"VOWNER_SCREEN_PRESET_CRITERIA_INVALID:{pid}")
        criteria = [_validate_criterion(c, preset_id=pid, idx=i) for i, c in enumerate(raw_criteria)]

        raw_any = item.get("any_of_criteria")
        if raw_any is None:
            raw_any = []
        if not isinstance(raw_any, list):
            raise ValueError(f"VOWNER_SCREEN_PRESET_ANY_OF_INVALID:{pid}")
        any_of_criteria = [_validate_criterion(c, preset_id=pid, idx=i) for i, c in enumerate(raw_any)]

        req_no_warn = item.get("require_no_warnings", False)
        if not isinstance(req_no_warn, bool):
            raise ValueError(f"VOWNER_SCREEN_PRESET_REQ_NO_WARNINGS_INVALID:{pid}")
        excl = item.get("exclude_warnings")
        if excl is None:
            excl = []
        if not isinstance(excl, list) or not all(isinstance(c, str) and c.strip() for c in excl):
            raise ValueError(f"VOWNER_SCREEN_PRESET_EXCLUDE_WARNINGS_INVALID:{pid}")
        exclude_warnings = [c.strip() for c in excl]

        min_warn = item.get("min_value_trap_warnings")
        if min_warn is not None:
            if not isinstance(min_warn, int) or isinstance(min_warn, bool) or min_warn < 1:
                raise ValueError(f"VOWNER_SCREEN_PRESET_MIN_WARNINGS_INVALID:{pid}")

        if not criteria and not any_of_criteria and not req_no_warn and not exclude_warnings and min_warn is None:
            raise ValueError(f"VOWNER_SCREEN_PRESET_HAS_NO_RULES:{pid}")

        presets.append({
            "id": pid,
            "label": label,
            "description": description,
            "criteria": criteria,
            "any_of_criteria": any_of_criteria,
            "require_no_warnings": req_no_warn,
            "exclude_warnings": exclude_warnings,
            "min_value_trap_warnings": min_warn,
        })

    return {
        "schema": PRESETS_SCHEMA,
        "authority": AUTHORITY,
        "tier": TIER,
        "source_class": SOURCE_CLASS,
        "attribution": ATTRIBUTION,
        "knowledge_clock": KNOWLEDGE_CLOCK,
        "notes": str(data.get("notes") or "").strip(),
        "informational_warning_codes": info_codes,
        "presets": presets,
    }


def _empty_preset_summary(presets: Sequence[Mapping[str, Any]] = ()) -> dict[str, dict[str, int]]:
    return {
        str(p["id"]): {outcome: 0 for outcome in OUTCOMES}
        for p in presets
    }


def _unavailable_payload(
    *,
    session: str,
    reason: str,
    surface: str = SURFACE,
    status: str = "UNAVAILABLE",
    snapshot_meta: Mapping[str, Any] | None = None,
    presets_config: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    presets = list((presets_config or {}).get("presets") or ())
    payload: dict[str, Any] = {
        "contract_version": CONTRACT_VERSION,
        "publication_surface": surface,
        "distribution_surface": surface,
        "distribution_boundary": DISTRIBUTION_BOUNDARY,
        "distribution_status": "DENY" if status == "DENY" else "STATUS_ONLY",
        "session": session,
        "status": status,
        "reason": reason,
        "tier": TIER,
        "source_class": SOURCE_CLASS,
        "attribution": ATTRIBUTION,
        "knowledge_clock": KNOWLEDGE_CLOCK,
        "authority": AUTHORITY,
        "rights_grant_ids": [OWNER_GRANT],
        "source": {
            **({"vietstock_owner_snapshot": dict(snapshot_meta)} if isinstance(snapshot_meta, Mapping) else {}),
        },
        "presets_schema": (presets_config or {}).get("schema") or PRESETS_SCHEMA,
        "informational_warning_codes": list(
            (presets_config or {}).get("informational_warning_codes") or sorted(INFORMATIONAL_WARNING_CODES)
        ),
        "presets": presets,
        "ticker_count": 0,
        "valuation_matched_count": 0,
        "preset_summary": _empty_preset_summary(presets),
        "rows": [],
    }
    digest = hashlib.sha256(
        json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    payload["artifact_identity"] = f"{CONTRACT_VERSION}:{digest}"
    return payload


def project_screen_surface(
    payload: Mapping[str, Any],
    *,
    surface: str = PUBLIC_SURFACE,
    rights: Mapping[str, Any] | None = None,
    repo_root: Path | None = None,
) -> dict[str, Any]:
    """Fail-closed surface projection for V-OWNER research screener. PUBLIC_DASHBOARD gets zero values."""
    if surface == PUBLIC_SURFACE:
        return {
            **unavailable_source(),
            "contract_version": CONTRACT_VERSION,
            "publication_surface": PUBLIC_SURFACE,
            "distribution_surface": PUBLIC_SURFACE,
            "distribution_status": "DENY",
            "session": payload.get("session"),
            "status": "DENY",
            "reason": "PUBLIC_V_OWNER_VALUES_DENIED",
            "tier": TIER,
            "source_class": SOURCE_CLASS,
            "authority": AUTHORITY,
            "ticker_count": 0,
            "preset_summary": {},
            "rows": [],
        }
    root = _repo_root(repo_root)
    rights_obj = load_rights() if rights is None else rights
    allowed, reason = _check_surface_rights(rights_obj, surface=surface, repo_root=root)
    if not allowed:
        return _unavailable_payload(
            session=str(payload.get("session") or ""),
            reason=reason or "V_OWNER_RIGHTS_UNAUTHORIZED",
            surface=surface,
            status="DENY",
        )
    projected = copy.deepcopy(dict(payload))
    projected["publication_surface"] = surface
    projected["distribution_surface"] = surface
    projected["distribution_status"] = "ALLOWED"
    return projected


def _extract_snapshot_meta(payload: Mapping[str, Any]) -> Mapping[str, Any] | None:
    source = payload.get("source")
    if not isinstance(source, Mapping):
        return None
    snap = source.get("vietstock_owner_snapshot")
    return snap if isinstance(snap, Mapping) else None


def _compare(value: float, op: str, threshold: float) -> bool:
    if op == ">":
        return value > threshold
    if op == ">=":
        return value >= threshold
    if op == "<":
        return value < threshold
    if op == "<=":
        return value <= threshold
    if op == "==":
        return value == threshold
    raise ValueError(f"UNSUPPORTED_OP:{op}")


def _normalize_valuation_cell(raw_cell: Any) -> dict[str, Any]:
    if not isinstance(raw_cell, Mapping):
        return {
            "value": None,
            "status": "MISSING_IN_VALUATION_INDEX",
            "method": None,
            "tier": None,
            "provider": None,
            "label": None,
            "calculation_basis": None,
            "period_end": None,
            "reporting_period": None,
            "period_basis": None,
            "share_basis_date": None,
            "warnings": [],
            "screen_eligible": False,
            "observe_only": False,
            "screen_ineligible_reasons": ["MISSING_IN_VALUATION_INDEX"],
        }
    raw_val = raw_cell.get("value")
    has_val = _is_finite_number(raw_val)
    val = float(raw_val) if has_val else None
    status = raw_cell.get("status")
    screen_eligible = bool(has_val and status == VALUATION_USABLE and raw_cell.get("screen_eligible") is True)
    observe_only = bool(has_val and not screen_eligible)
    raw_reasons = raw_cell.get("screen_ineligible_reasons")
    reasons = [str(r) for r in raw_reasons if isinstance(r, str) and r] if isinstance(raw_reasons, list) else []
    if observe_only and not reasons:
        reasons = ["NOT_SCREEN_ELIGIBLE"]
    elif not has_val and not reasons:
        blockers = raw_cell.get("blocker_reason_codes")
        if isinstance(blockers, list) and blockers:
            reasons = [str(b) for b in blockers if isinstance(b, str) and b]
        elif raw_cell.get("distribution_reason"):
            reasons = [str(raw_cell["distribution_reason"])]
        else:
            reasons = [str(status or "MISSING_VALUE")]
    cell: dict[str, Any] = {
        "value": val,
        "status": status,
        "method": raw_cell.get("method"),
        "tier": raw_cell.get("tier"),
        "provider": raw_cell.get("provider"),
        "label": raw_cell.get("label"),
        "calculation_basis": raw_cell.get("calculation_basis"),
        "period_end": raw_cell.get("period_end"),
        "reporting_period": raw_cell.get("reporting_period"),
        "period_basis": raw_cell.get("period_basis"),
        "share_basis_date": raw_cell.get("share_basis_date"),
        "warnings": list(raw_cell.get("warnings") or ()),
        "screen_eligible": screen_eligible,
        "observe_only": observe_only,
        "screen_ineligible_reasons": reasons,
    }
    if raw_cell.get("consistency_status") is not None:
        cell["consistency_status"] = raw_cell.get("consistency_status")
        cell["consistency_reasons"] = list(raw_cell.get("consistency_reasons") or ())
    if raw_cell.get("blocker_reason_codes"):
        cell["blocker_reason_codes"] = list(raw_cell.get("blocker_reason_codes") or ())
    if raw_cell.get("distribution_reason"):
        cell["distribution_reason"] = raw_cell.get("distribution_reason")
    return cell


def _normalize_trend_cell(raw_cell: Any) -> dict[str, Any]:
    if not isinstance(raw_cell, Mapping):
        return {
            "value": None,
            "status": INSUFFICIENT_HISTORY,
            "reason": INSUFFICIENT_HISTORY,
            "period_label": None,
            "observation_ids": [],
        }
    raw_val = raw_cell.get("value")
    val = float(raw_val) if _is_finite_number(raw_val) else None
    cell: dict[str, Any] = {
        "value": val,
        "status": raw_cell.get("status"),
        "reason": raw_cell.get("reason"),
        "period_label": raw_cell.get("period_label"),
        "observation_ids": list(raw_cell.get("observation_ids") or ()),
    }
    if "equity_definition" in raw_cell:
        cell["equity_definition"] = raw_cell.get("equity_definition")
    if "method" in raw_cell:
        cell["method"] = raw_cell.get("method")
    if "cash_dividends_paid_outflow_ttm" in raw_cell:
        cell["cash_dividends_paid_outflow_ttm"] = raw_cell.get("cash_dividends_paid_outflow_ttm")
    return cell


def _join_row(
    trend_row: Mapping[str, Any],
    val_row: Mapping[str, Any] | None,
    *,
    informational_codes: frozenset[str],
) -> dict[str, Any]:
    ticker = str(trend_row.get("ticker") or "").strip().upper()
    val_metrics = val_row.get("metrics") if isinstance(val_row, Mapping) and isinstance(val_row.get("metrics"), Mapping) else {}
    trend_metrics = trend_row.get("metrics") if isinstance(trend_row.get("metrics"), Mapping) else {}

    valuation = {col: _normalize_valuation_cell(val_metrics.get(col)) for col in VALUATION_COLUMNS}
    trends = {col: _normalize_trend_cell(trend_metrics.get(col)) for col in TREND_COLUMNS}

    all_warnings = [str(w) for w in (trend_row.get("warnings") or ()) if isinstance(w, str) and w]
    value_trap_warnings = [w for w in all_warnings if w not in informational_codes]
    informational_warnings = [w for w in all_warnings if w in informational_codes]

    raw_checks = trend_row.get("warning_checks") if isinstance(trend_row.get("warning_checks"), Mapping) else {}
    warning_checks = {str(k): copy.deepcopy(dict(v)) for k, v in raw_checks.items() if isinstance(v, Mapping)}

    return {
        "ticker": ticker,
        "entity_class": str(trend_row.get("entity_class") or "unknown"),
        "statement_family": trend_row.get("statement_family"),
        "statement_scope": trend_row.get("statement_scope"),
        "latest_period": trend_row.get("latest_period"),
        "prior_yoy_period": trend_row.get("prior_yoy_period"),
        "latest_ttm_window": trend_row.get("latest_ttm_window"),
        "valuation_matched": val_row is not None,
        "valuation_share_status": val_row.get("share_status") if isinstance(val_row, Mapping) else None,
        "valuation_row_warnings": list(val_row.get("row_warnings") or ()) if isinstance(val_row, Mapping) else [],
        "valuation_review_hold": val_row.get("review_hold") if isinstance(val_row, Mapping) else None,
        "valuation_price_basis_review": val_row.get("price_basis_review") if isinstance(val_row, Mapping) else None,
        "valuation": valuation,
        "trends": trends,
        "warnings": all_warnings,
        "value_trap_warnings": value_trap_warnings,
        "value_trap_warning_count": len(value_trap_warnings),
        "informational_warnings": informational_warnings,
        "non_recurring_leads": copy.deepcopy(list(trend_row.get("non_recurring_leads") or ())),
        "warning_checks": warning_checks,
        **({"warning_coverage": copy.deepcopy(dict(trend_row["warning_coverage"]))}
           if isinstance(trend_row.get("warning_coverage"), Mapping) else {}),
        "presets": {},
    }


def _evaluate_metric_criterion(row: Mapping[str, Any], criterion: Mapping[str, Any]) -> dict[str, Any]:
    metric = str(criterion["metric"])
    op = str(criterion["op"])
    threshold = float(criterion["threshold"])
    req_pos = bool(criterion.get("require_positive", False))
    namespace, _, key = metric.partition(".")

    if namespace == "valuation":
        cell = (row.get("valuation") or {}).get(key) or {}
        val = cell.get("value")
        status = cell.get("status")
        if not _is_finite_number(val):
            if status == "NOT_APPLICABLE":
                return {
                    "metric": metric,
                    "op": op,
                    "threshold": threshold,
                    "value": None,
                    "outcome": OUTCOME_NOT_APPLICABLE,
                    "reason": ",".join(cell.get("screen_ineligible_reasons") or ()) or "VALUATION_NOT_APPLICABLE",
                }
            return {
                "metric": metric,
                "op": op,
                "threshold": threshold,
                "value": None,
                "outcome": OUTCOME_INSUFFICIENT_DATA,
                "reason": ",".join(cell.get("screen_ineligible_reasons") or ()) or str(status or "MISSING_VALUE"),
            }
        # Observe-only (not screen_eligible) values NEVER pass and are never treated as 0, except
        # values gated only by EARNINGS_QUALITY:* in a preset that explicitly opts in (trap review).
        eq_only = bool(
            criterion.get("allow_earnings_quality_observe_only")
            and cell.get("status") == VALUATION_USABLE
            and cell.get("screen_ineligible_reasons")
            and all(str(r).startswith(EARNINGS_QUALITY_PREFIX) for r in cell.get("screen_ineligible_reasons") or ())
        )
        if cell.get("screen_eligible") is not True and not eq_only:
            reasons = ",".join(cell.get("screen_ineligible_reasons") or ()) or "NOT_SCREEN_ELIGIBLE"
            return {
                "metric": metric,
                "op": op,
                "threshold": threshold,
                "value": float(val),
                "outcome": OUTCOME_INSUFFICIENT_DATA,
                "reason": f"OBSERVE_ONLY_NOT_SCREEN_ELIGIBLE:{reasons}",
            }
        fval = float(val)
        if req_pos and fval <= 0.0:
            return {
                "metric": metric,
                "op": op,
                "threshold": threshold,
                "value": fval,
                "outcome": OUTCOME_FAIL,
                "reason": "NONPOSITIVE_MULTIPLE",
            }
        passed = _compare(fval, op, threshold)
        return {
            "metric": metric,
            "op": op,
            "threshold": threshold,
            "value": fval,
            "outcome": OUTCOME_PASS if passed else OUTCOME_FAIL,
            "reason": None if passed else f"THRESHOLD_NOT_MET:{op}:{threshold}",
        }

    if namespace == "trends":
        cell = (row.get("trends") or {}).get(key) or {}
        status = cell.get("status")
        if status == NOT_APPLICABLE_ENTITY_CLASS:
            return {
                "metric": metric,
                "op": op,
                "threshold": threshold,
                "value": None,
                "outcome": OUTCOME_NOT_APPLICABLE,
                "reason": cell.get("reason") or f"{NOT_APPLICABLE_ENTITY_CLASS}:{row.get('entity_class')}",
            }
        val = cell.get("value")
        if status != "AVAILABLE" or not _is_finite_number(val):
            return {
                "metric": metric,
                "op": op,
                "threshold": threshold,
                "value": None,
                "outcome": OUTCOME_INSUFFICIENT_DATA,
                "reason": cell.get("reason") or str(status or INSUFFICIENT_HISTORY),
            }
        fval = float(val)
        if req_pos and fval <= 0.0:
            return {
                "metric": metric,
                "op": op,
                "threshold": threshold,
                "value": fval,
                "outcome": OUTCOME_FAIL,
                "reason": "NONPOSITIVE_VALUE",
            }
        passed = _compare(fval, op, threshold)
        return {
            "metric": metric,
            "op": op,
            "threshold": threshold,
            "value": fval,
            "outcome": OUTCOME_PASS if passed else OUTCOME_FAIL,
            "reason": None if passed else f"THRESHOLD_NOT_MET:{op}:{threshold}",
        }

    raise ValueError(f"UNKNOWN_METRIC_NAMESPACE:{metric}")


def _combine_any_of(results: Sequence[Mapping[str, Any]]) -> tuple[str, str | None]:
    """Three-valued OR with N/A handling: PASS > INSUFFICIENT_DATA > FAIL > NOT_APPLICABLE."""
    outcomes = [str(r["outcome"]) for r in results]
    if OUTCOME_PASS in outcomes:
        return OUTCOME_PASS, None
    if all(o == OUTCOME_NOT_APPLICABLE for o in outcomes):
        reasons = [str(r.get("reason") or "") for r in results if r.get("reason")]
        return OUTCOME_NOT_APPLICABLE, "; ".join(reasons) or NOT_APPLICABLE_ENTITY_CLASS
    if OUTCOME_INSUFFICIENT_DATA in outcomes:
        reasons = [f"{r['metric']}:{r.get('reason')}" for r in results if r["outcome"] == OUTCOME_INSUFFICIENT_DATA]
        return OUTCOME_INSUFFICIENT_DATA, "; ".join(reasons)
    reasons = [f"{r['metric']}:{r.get('reason')}" for r in results if r.get("reason")]
    return OUTCOME_FAIL, "; ".join(reasons) or "NO_ANY_OF_CRITERION_MET"


def _evaluate_preset(row: Mapping[str, Any], preset: Mapping[str, Any]) -> dict[str, Any]:
    """Evaluate one preset on one joined row.

    Top-level AND precedence: NOT_APPLICABLE > FAIL > INSUFFICIENT_DATA > PASS.
    This guarantees entity-class N/A metrics always yield NOT_APPLICABLE (never FAIL),
    missing/observe-only inputs never pass, and proven failures are reported honestly.
    """
    criteria_results: list[dict[str, Any]] = []
    top_outcomes: list[tuple[str, str | None]] = []

    for crit in preset.get("criteria") or ():
        res = _evaluate_metric_criterion(row, crit)
        criteria_results.append(res)
        top_outcomes.append((res["outcome"], f"{res['metric']}:{res['reason']}" if res.get("reason") else None))

    any_of = preset.get("any_of_criteria") or ()
    if any_of:
        branch_results = []
        for crit in any_of:
            res = _evaluate_metric_criterion(row, crit)
            res_with_group = {**res, "group": "ANY_OF"}
            branch_results.append(res_with_group)
            criteria_results.append(res_with_group)
        any_outcome, any_reason = _combine_any_of(branch_results)
        top_outcomes.append((any_outcome, any_reason))

    vt_warnings: list[str] = list(row.get("value_trap_warnings") or ())
    all_warnings: list[str] = list(row.get("warnings") or ())

    if preset.get("require_no_warnings"):
        passed = len(vt_warnings) == 0
        w_res = {
            "metric": "warnings.value_trap_count",
            "op": "==",
            "threshold": 0,
            "value": len(vt_warnings),
            "outcome": OUTCOME_PASS if passed else OUTCOME_FAIL,
            "reason": None if passed else "VALUE_TRAP_WARNINGS:" + ",".join(vt_warnings),
        }
        criteria_results.append(w_res)
        top_outcomes.append((w_res["outcome"], w_res["reason"]))

    excluded = list(preset.get("exclude_warnings") or ())
    if excluded:
        hit = [code for code in excluded if code in all_warnings]
        passed = len(hit) == 0
        ex_res = {
            "metric": "warnings.exclude",
            "op": "not_in",
            "threshold": excluded,
            "value": hit,
            "outcome": OUTCOME_PASS if passed else OUTCOME_FAIL,
            "reason": None if passed else "EXCLUDED_WARNINGS:" + ",".join(hit),
        }
        criteria_results.append(ex_res)
        top_outcomes.append((ex_res["outcome"], ex_res["reason"]))

    min_warn = preset.get("min_value_trap_warnings")
    if min_warn is not None:
        passed = len(vt_warnings) >= int(min_warn)
        mw_res = {
            "metric": "warnings.value_trap_count",
            "op": ">=",
            "threshold": int(min_warn),
            "value": len(vt_warnings),
            "outcome": OUTCOME_PASS if passed else OUTCOME_FAIL,
            "reason": None if passed else f"VALUE_TRAP_WARNINGS_BELOW_MIN:{len(vt_warnings)}<{min_warn}",
        }
        criteria_results.append(mw_res)
        top_outcomes.append((mw_res["outcome"], mw_res["reason"]))

    # Precedence: NOT_APPLICABLE > FAIL > INSUFFICIENT_DATA > PASS
    na_reasons = [r for o, r in top_outcomes if o == OUTCOME_NOT_APPLICABLE]
    if na_reasons:
        overall = OUTCOME_NOT_APPLICABLE
        reason = "; ".join(r for r in na_reasons if r) or f"{NOT_APPLICABLE_ENTITY_CLASS}:{row.get('entity_class')}"
    else:
        fail_reasons = [r for o, r in top_outcomes if o == OUTCOME_FAIL]
        if fail_reasons:
            overall = OUTCOME_FAIL
            reason = "; ".join(r for r in fail_reasons if r) or "CRITERIA_NOT_MET"
        else:
            insuff_reasons = [r for o, r in top_outcomes if o == OUTCOME_INSUFFICIENT_DATA]
            if insuff_reasons:
                overall = OUTCOME_INSUFFICIENT_DATA
                reason = "; ".join(r for r in insuff_reasons if r) or "INSUFFICIENT_DATA"
            else:
                overall = OUTCOME_PASS
                reason = None

    return {
        "preset_id": str(preset["id"]),
        "outcome": overall,
        "reason": reason,
        "criteria_results": criteria_results,
    }


def build_vowner_research_screen(
    local_valuation: Mapping[str, Any] | None,
    vowner_trends: Mapping[str, Any] | None,
    *,
    session: str | None = None,
    repo_root: Path | None = None,
    rights: Mapping[str, Any] | None = None,
    config_path: Path | None = None,
    surface: str = SURFACE,
) -> dict[str, Any]:
    """Join in-memory L1 valuation and L4 trends payloads into the LOCAL research screener.

    Requires both payloads AVAILABLE, same session, and same V-OWNER snapshot identity.
    Never recomputes L1 or L4 metrics and never re-reads the snapshot from disk.
    """
    root = _repo_root(repo_root)
    presets_config = load_presets_config(root, config_path=config_path)
    session_label = str(
        session
        or (vowner_trends.get("session") if isinstance(vowner_trends, Mapping) else "")
        or (local_valuation.get("session") if isinstance(local_valuation, Mapping) else "")
        or ""
    ).strip()

    rights_obj = load_rights() if rights is None else rights
    allowed, deny_reason = _check_surface_rights(rights_obj, surface=surface, repo_root=root)
    if not allowed:
        return _unavailable_payload(
            session=session_label,
            reason=deny_reason or "V_OWNER_RIGHTS_UNAUTHORIZED",
            surface=surface,
            status="DENY",
            presets_config=presets_config,
        )

    if not isinstance(local_valuation, Mapping) or local_valuation.get("status") != "AVAILABLE":
        lv_status = local_valuation.get("status") if isinstance(local_valuation, Mapping) else "NONE"
        lv_reason = local_valuation.get("reason") if isinstance(local_valuation, Mapping) else "MISSING"
        return _unavailable_payload(
            session=session_label,
            reason=f"LOCAL_VALUATION_INDEX_UNAVAILABLE:{lv_status}:{lv_reason}",
            surface=surface,
            presets_config=presets_config,
        )

    if not isinstance(vowner_trends, Mapping) or vowner_trends.get("status") != "AVAILABLE":
        vt_status = vowner_trends.get("status") if isinstance(vowner_trends, Mapping) else "NONE"
        vt_reason = vowner_trends.get("reason") if isinstance(vowner_trends, Mapping) else "MISSING"
        return _unavailable_payload(
            session=session_label,
            reason=f"VOWNER_TRENDS_UNAVAILABLE:{vt_status}:{vt_reason}",
            surface=surface,
            presets_config=presets_config,
        )

    if local_valuation.get("publication_surface") == PUBLIC_SURFACE or vowner_trends.get("publication_surface") == PUBLIC_SURFACE:
        return _unavailable_payload(
            session=session_label,
            reason="PUBLIC_SURFACE_INPUT_REFUSED",
            surface=surface,
            status="DENY",
            presets_config=presets_config,
        )

    val_session = str(local_valuation.get("session") or "").strip()
    trends_session = str(vowner_trends.get("session") or "").strip()
    if not val_session or not trends_session or val_session != trends_session:
        return _unavailable_payload(
            session=session_label or trends_session or val_session,
            reason=f"SESSION_MISMATCH:valuation={val_session or 'NONE'}:trends={trends_session or 'NONE'}",
            surface=surface,
            presets_config=presets_config,
        )
    if session and val_session != session:
        return _unavailable_payload(
            session=session,
            reason=f"SESSION_MISMATCH:expected={session}:payload={val_session}",
            surface=surface,
            presets_config=presets_config,
        )
    active_session = val_session

    val_snap = _extract_snapshot_meta(local_valuation)
    trends_snap = _extract_snapshot_meta(vowner_trends)
    val_id = str((val_snap or {}).get("snapshot_identity") or "").strip()
    trends_id = str((trends_snap or {}).get("snapshot_identity") or "").strip()
    if not val_id or not trends_id:
        return _unavailable_payload(
            session=active_session,
            reason=f"VOWNER_SNAPSHOT_IDENTITY_MISSING:valuation={bool(val_id)}:trends={bool(trends_id)}",
            surface=surface,
            snapshot_meta=trends_snap or val_snap,
            presets_config=presets_config,
        )
    if val_id != trends_id:
        return _unavailable_payload(
            session=active_session,
            reason=f"VOWNER_SNAPSHOT_IDENTITY_MISMATCH:valuation={val_id}:trends={trends_id}",
            surface=surface,
            snapshot_meta=trends_snap,
            presets_config=presets_config,
        )
    for field in ("rows_sha256", "facts_sha256"):
        v_digest = str((val_snap or {}).get(field) or "").strip()
        t_digest = str((trends_snap or {}).get(field) or "").strip()
        if v_digest and t_digest and v_digest != t_digest:
            return _unavailable_payload(
                session=active_session,
                reason=f"VOWNER_SNAPSHOT_{field.upper()}_MISMATCH",
                surface=surface,
                snapshot_meta=trends_snap,
                presets_config=presets_config,
            )

    trend_rows = vowner_trends.get("rows")
    if not isinstance(trend_rows, list) or not trend_rows:
        return _unavailable_payload(
            session=active_session,
            reason="NO_VOWNER_TREND_ROWS",
            surface=surface,
            snapshot_meta=trends_snap,
            presets_config=presets_config,
        )

    val_by_ticker: dict[str, Mapping[str, Any]] = {}
    for item in local_valuation.get("rows") or ():
        if isinstance(item, Mapping):
            t = str(item.get("ticker") or "").strip().upper()
            if t:
                val_by_ticker[t] = item

    info_codes = frozenset(presets_config["informational_warning_codes"])
    presets = presets_config["presets"]
    preset_summary = _empty_preset_summary(presets)
    preset_pass_tickers: dict[str, list[str]] = {str(p["id"]): [] for p in presets}

    joined_rows: list[dict[str, Any]] = []
    entity_class_counts: dict[str, int] = {}
    for trend_row in sorted(
        (r for r in trend_rows if isinstance(r, Mapping) and str(r.get("ticker") or "").strip()),
        key=lambda r: str(r["ticker"]).strip().upper(),
    ):
        ticker = str(trend_row["ticker"]).strip().upper()
        joined = _join_row(trend_row, val_by_ticker.get(ticker), informational_codes=info_codes)
        ec = joined["entity_class"]
        entity_class_counts[ec] = entity_class_counts.get(ec, 0) + 1
        for preset in presets:
            pid = str(preset["id"])
            evaluation = _evaluate_preset(joined, preset)
            joined["presets"][pid] = evaluation
            preset_summary[pid][evaluation["outcome"]] += 1
            if evaluation["outcome"] == OUTCOME_PASS:
                preset_pass_tickers[pid].append(ticker)
        joined_rows.append(joined)

    payload: dict[str, Any] = {
        "contract_version": CONTRACT_VERSION,
        "publication_surface": surface,
        "distribution_surface": surface,
        "distribution_status": "ALLOWED",
        "distribution_boundary": DISTRIBUTION_BOUNDARY,
        "session": active_session,
        "status": "AVAILABLE" if joined_rows else "UNAVAILABLE",
        "reason": None if joined_rows else "NO_VOWNER_TREND_ROWS",
        "tier": TIER,
        "source_class": SOURCE_CLASS,
        "attribution": ATTRIBUTION,
        "knowledge_clock": KNOWLEDGE_CLOCK,
        "authority": AUTHORITY,
        "rights_grant_ids": [OWNER_GRANT],
        "source": {
            "local_valuation_index_identity": local_valuation.get("artifact_identity"),
            "l4_fundamental_trends_identity": vowner_trends.get("artifact_identity"),
            "vietstock_owner_snapshot": dict(trends_snap or {}),
        },
        "presets_schema": presets_config["schema"],
        "presets_notes": presets_config["notes"],
        "informational_warning_codes": list(presets_config["informational_warning_codes"]),
        "presets": presets,
        "ticker_count": len(joined_rows),
        "valuation_matched_count": sum(1 for r in joined_rows if r["valuation_matched"]),
        "entity_class_counts": dict(sorted(entity_class_counts.items())),
        "preset_summary": preset_summary,
        "preset_pass_tickers": preset_pass_tickers,
        "rows": joined_rows,
    }
    digest = hashlib.sha256(
        json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    payload["artifact_identity"] = f"{CONTRACT_VERSION}:{digest}"
    return payload


def js_fallback(payload: Mapping[str, Any]) -> str:
    return (
        "window.VOWNER_RESEARCH_SCREEN = "
        + json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        + ";\n"
    )


# --- Private Explore View LOCAL-only screener mount (Scope 4) ---

MOUNT_MARKER = "<!-- L5_VOWNER_RESEARCH_SCREEN_MOUNT -->"
MOUNT_PAGE = "investment-workspace.html"
L4_SECTION_ANCHOR = '<section class="cockpit-section card mb-4" id="vowner-trends-section"'
L1_SECTION_ANCHOR = '<section class="cockpit-section card mb-4" id="local-valuation-section"'
EXPLORE_ANCHOR = '<div id="ws-view-explore" data-ws-view role="tabpanel" aria-labelledby="ws-tab-explore" hidden>'

SECTION_HTML = (
    f"\n      {MOUNT_MARKER}\n"
    '      <section class="cockpit-section card mb-4" id="vowner-screen-section" aria-labelledby="vowner-screen-heading" hidden>'
    '<div class="card-header d-flex justify-content-between align-items-center flex-wrap gap-2">'
    '<h5 class="mb-0" id="vowner-screen-heading">Bộ lọc nghiên cứu V-OWNER (Định giá L1 + Xu hướng L4 · LOCAL)</h5>'
    '<span id="vowner-screen-badge" class="badge-soft bs-blue">Đang tải…</span></div><div class="card-body">\n'
    '        <p class="cockpit-note" id="vowner-screen-meta"></p>\n'
    '        <div class="d-flex flex-wrap gap-2 mb-2" id="vowner-screen-presets" aria-label="Bộ lọc mẫu V-OWNER"></div>\n'
    '        <div class="d-flex flex-wrap gap-2 mb-2" id="vowner-screen-toolbar" aria-label="Lọc tự do trên cột kết hợp"></div>\n'
    '        <div class="table-responsive ws-list-scroll"><table class="cockpit-table ws-compact-table" id="tblVownerScreen">'
    '<thead></thead><tbody></tbody></table></div>\n'
    '        <p class="cockpit-note mt-2">Nguồn: Vietstock Finance (Owner personal account) · PROVIDER_RESEARCH · V-OWNER · '
    'VENDOR_DATES_ONLY_NOT_PIT · DISPLAY_ONLY_NO_SCORE_NO_RANK_NO_TRADE_INSTRUCTION (chỉ lọc, không chấm điểm, không xếp hạng, '
    'không khuyến nghị mua/bán). Giá trị thiếu (“—”) hoặc chỉ quan sát (không đạt screen_eligible) không bao giờ đạt bộ lọc và '
    'không bao giờ bị coi là 0; “N/A” = không áp dụng cho nhóm ngành tài chính; NON_RECURRING_RESEARCH_LEAD là thông tin tham khảo, '
    'không phải cảnh báo bẫy giá trị. Rê chuột lên nhãn bộ lọc hoặc ô số để xem chi tiết từng tiêu chí.</p>\n'
    '      </div></section>\n'
)

SCRIPTS_HTML = (
    f"{MOUNT_MARKER}\n"
    '<script src="assets/js/private-vowner-research-screen.js" defer></script>\n'
)

VOWNER_SCREEN_JS = r"""/* LOCAL-only V-OWNER research screener joining L1 valuation + L4 trends (L5).
 * Renders ONLY when build_info.publication_surface === "LOCAL". Filters only:
 * no score, no composite rank, no buy/sell instruction. Missing or observe-only
 * (not screen_eligible) values never pass filters and always sort last.
 */
(function () {
  "use strict";
  var COLS = [
    { key: "valuation.pe_ttm", group: "valuation", field: "pe_ttm", label: "P/E TTM", digits: 2, pct: false },
    { key: "valuation.pb", group: "valuation", field: "pb", label: "P/B", digits: 2, pct: false },
    { key: "trends.parent_pat_ttm_yoy", group: "trends", field: "parent_pat_ttm_yoy", label: "LNST mẹ TTM YoY %", digits: 1, pct: true },
    { key: "trends.revenue_ttm_yoy", group: "trends", field: "revenue_ttm_yoy", label: "DT TTM YoY %", digits: 1, pct: true },
    { key: "trends.ocf_to_parent_pat_ttm", group: "trends", field: "ocf_to_parent_pat_ttm", label: "OCF/LNST TTM", digits: 2, pct: false },
    { key: "trends.cash_dividends_paid_to_ocf_ttm", group: "trends", field: "cash_dividends_paid_to_ocf_ttm", label: "Cổ tức/OCF", digits: 2, pct: false },
    { key: "trends.roe_ttm", group: "trends", field: "roe_ttm", label: "ROE TTM % (vốn CSH BQ)", digits: 1, pct: true },
    { key: "trends.debt_yoy", group: "trends", field: "debt_yoy", label: "Nợ vay YoY %", digits: 1, pct: true }
  ];

  function esc(v) {
    return String(v == null ? "" : v).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function isLocalSurface() {
    if (window.VSSessionCoherence && typeof window.VSSessionCoherence.isLocalSurface === "function") {
      return window.VSSessionCoherence.isLocalSurface();
    }
    var info = window.BUILD_INFO || window.STOCK_LOOKUP_BUILD_INFO;
    return Boolean(info && String(info.publication_surface || "").trim().toUpperCase() === "LOCAL");
  }
  function getCell(row, col) {
    return (row[col.group] && row[col.group][col.field]) || null;
  }
  function numericDisplay(col, cell) {
    if (!cell || typeof cell.value !== "number" || !isFinite(cell.value)) return null;
    return col.pct ? cell.value * 100 : cell.value;
  }
  function filterableValue(col, cell) {
    var v = numericDisplay(col, cell);
    if (v == null) return null;
    if (col.group === "valuation" && cell.screen_eligible !== true) return null;
    if (col.group === "trends" && cell.status !== "AVAILABLE") return null;
    return v;
  }
  function fmtCriterionVal(metric, val) {
    if (val == null) return "—";
    if (typeof val !== "number" || !isFinite(val)) return String(val);
    var isPct = metric.indexOf("_yoy") !== -1 || metric.indexOf("_spread") !== -1 || metric.indexOf("roe_ttm") !== -1;
    if (isPct) return (val * 100).toFixed(1) + "%";
    return val.toFixed(2);
  }
  function fmtThreshold(metric, thr) {
    if (Array.isArray(thr)) return "[" + thr.join(", ") + "]";
    if (typeof thr !== "number" || !isFinite(thr)) return String(thr);
    var isPct = metric.indexOf("_yoy") !== -1 || metric.indexOf("_spread") !== -1 || metric.indexOf("roe_ttm") !== -1;
    if (isPct) return (thr * 100).toFixed(1) + "%";
    return String(thr);
  }
  function presetTooltip(ev) {
    if (!ev) return "Chưa đánh giá";
    var lines = [ev.preset_id + ": " + ev.outcome];
    if (ev.reason) lines.push("Lý do: " + ev.reason);
    (ev.criteria_results || []).forEach(function (c) {
      var prefix = c.group === "ANY_OF" ? "[OR] " : "";
      lines.push(prefix + c.metric + " " + c.op + " " + fmtThreshold(c.metric, c.threshold)
        + " | giá trị: " + fmtCriterionVal(c.metric, c.value)
        + " -> " + c.outcome + (c.reason ? " (" + c.reason + ")" : ""));
    });
    return lines.join("\n");
  }
  var PRESET_TEXT = {
    CASH_BACKED_GROWTH: ["Tăng trưởng có tiền thật", "Lợi nhuận 4 quý tăng, dòng tiền kinh doanh từ 80% lợi nhuận trở lên, không có cảnh báo bẫy giá trị."],
    DIVIDEND_COVERED: ["Cổ tức có tiền trả", "Cổ tức tiền không quá 70% dòng tiền kinh doanh 4 quý, dòng tiền từ 80% lợi nhuận trở lên. Không chứng minh khả năng duy trì cổ tức nhiều năm."],
    QUALITY_AT_REASONABLE_PRICE: ["Chất lượng, giá hợp lý", "P/E từ 15 trở xuống, ROE từ 15% trở lên, không có cảnh báo bẫy giá trị."],
    CHEAP_BUT_FLAGGED: ["Rẻ nhưng có cảnh báo", "P/E từ 10 trở xuống hoặc P/B từ 1 trở xuống, nhưng có ít nhất một cảnh báo bẫy giá trị. Đây là danh sách cần kiểm tra, không phải điểm tốt."]
  };
  var OUTCOME_TEXT = { PASS: "Đạt", FAIL: "Không đạt", INSUFFICIENT_DATA: "Thiếu dữ liệu", NOT_APPLICABLE: "Không áp dụng" };
  var ENTITY_TEXT = { corporate: "Doanh nghiệp", bank: "Ngân hàng", securities: "Chứng khoán", insurance: "Bảo hiểm" };
  var WARNING_TEXT = {
    PROFIT_DECLINE_TTM: "Lợi nhuận 4 quý giảm",
    EARNINGS_NOT_BACKED_BY_CASH: "Lợi nhuận chưa có tiền",
    RECEIVABLES_OUTGROW_REVENUE: "Phải thu tăng nhanh hơn doanh thu",
    INVENTORY_OUTGROW_REVENUE: "Tồn kho tăng nhanh hơn doanh thu",
    DEBT_UP_WHILE_OCF_DOWN: "Nợ tăng khi dòng tiền giảm",
    DILUTION: "Pha loãng cổ phần",
    DIVIDEND_NOT_COVERED_BY_OCF: "Cổ tức vượt dòng tiền",
    NON_RECURRING_RESEARCH_LEAD: "Có thể có lợi nhuận bất thường"
  };
  function say(map, code) {
    return Object.prototype.hasOwnProperty.call(map, code) ? map[code] : code;
  }
  function presetName(p) { return PRESET_TEXT[p.id] ? PRESET_TEXT[p.id][0] : (p.label || p.id); }
  function outcomeBadgeClass(outcome, presetId) {
    if (presetId === "CHEAP_BUT_FLAGGED") return outcome === "PASS" ? "bs-amber" : "bs-blue";  // a review list, never a good mark
    if (outcome === "PASS") return "bs-green";
    if (outcome === "FAIL") return "bs-amber";
    return "bs-blue";
  }
  function cellTooltip(col, cell) {
    if (!cell) return "Thiếu dữ liệu";
    var parts = [];
    if (col.group === "valuation") {
      parts.push("Phương pháp: " + (cell.method || "—"));
      parts.push("Trạng thái: " + (cell.status || "MISSING"));
      if (cell.provider || cell.tier) parts.push("Nguồn: " + (cell.provider || "?") + " / " + (cell.tier || "?"));
      if (cell.reporting_period || cell.period_end) parts.push("Kỳ: " + (cell.reporting_period || "?") + " (" + (cell.period_end || "?") + ")");
      if (cell.calculation_basis) parts.push("Cơ sở: " + cell.calculation_basis);
      if (cell.share_basis_date) parts.push("Số CP tại: " + cell.share_basis_date);
      if (cell.observe_only) parts.push("CHỈ QUAN SÁT (không đủ điều kiện lọc): " + (cell.screen_ineligible_reasons || []).join(", "));
      else if (cell.value == null && cell.screen_ineligible_reasons && cell.screen_ineligible_reasons.length) {
        parts.push("Lý do: " + cell.screen_ineligible_reasons.join(", "));
      }
    } else {
      parts.push("Trạng thái: " + (cell.status || "INSUFFICIENT_HISTORY"));
      if (cell.period_label) parts.push("Kỳ: " + cell.period_label);
      if (cell.reason) parts.push("Lý do: " + cell.reason);
      if (cell.equity_definition) parts.push("Vốn CSH: " + cell.equity_definition);
      if (cell.method) parts.push("Phương pháp: " + cell.method + " (khác ROE vốn CSH cuối kỳ ở bảng định giá L1)");
      if (cell.observation_ids && cell.observation_ids.length) parts.push("Nguồn obs: " + cell.observation_ids.length + " ô");
    }
    return parts.join("\n");
  }
  function cellHtml(col, cell) {
    var v = numericDisplay(col, cell);
    if (v == null) {
      var na = cell && (cell.status === "NOT_APPLICABLE_ENTITY_CLASS" || cell.status === "NOT_APPLICABLE");
      return '<td class="text-end text-muted" title="' + esc(cellTooltip(col, cell)) + '">' + (na ? "N/A" : "—") + "</td>";
    }
    var formatted = v.toLocaleString("vi-VN", { minimumFractionDigits: col.digits, maximumFractionDigits: col.digits });
    var observe = col.group === "valuation" && cell.screen_eligible !== true;
    var text = observe
      ? '<span class="text-muted" style="text-decoration:underline dotted">' + esc(formatted) + '</span> <span class="badge-soft bs-amber">quan sát</span>'
      : esc(formatted);
    var sub = "";
    if (col.group === "valuation" && (cell.provider || cell.reporting_period)) {
      sub = '<div class="text-muted" style="font-size:0.7rem">' + esc((cell.provider || "") + " " + (cell.reporting_period || "")) + "</div>";
    }
    return '<td class="text-end" title="' + esc(cellTooltip(col, cell)) + '">' + text + sub + "</td>";
  }
  function warnBadges(row) {
    var vt = row.value_trap_warnings || [];
    var info = row.informational_warnings || [];
    var html = [];
    var cov = row.warning_coverage || null;
    if (!vt.length && !info.length) {
      if (!cov) return '<span class="badge-soft bs-blue" title="Không rõ độ phủ kiểm tra; không có cảnh báo không có nghĩa là an toàn">Không phát hiện</span>';
      var tip = "Đủ dữ liệu: " + (cov.evaluated_count || 0) + "/" + (cov.applicable_count || 0) + " kiểm tra áp dụng"
        + ((cov.inconclusive || []).length ? "\nChưa kết luận: " + cov.inconclusive.join(", ") : "")
        + "\nKhông có cảnh báo không có nghĩa là an toàn.";
      var full = cov.state === "NO_TRIGGER_FULL_COVERAGE";
      return '<span class="badge-soft ' + (full ? "bs-green" : "bs-blue") + '" title="' + esc(tip) + '">Không phát hiện · '
        + (full ? "" : "chỉ ") + esc(cov.evaluated_count || 0) + "/" + esc(cov.applicable_count || 0) + "</span>";
    }
    vt.forEach(function (code) {
      var chk = (row.warning_checks && row.warning_checks[code]) || {};
      var tip = code + (chk.reason ? ": " + chk.reason : "");
      if (chk.reason === "OCF_BACKING_DEPENDS_ON_SINGLE_QUARTER") tip += "\nOCF TTM chỉ dương nhờ một quý (cần đọc thêm; không phải điều kiện loại)";
      html.push('<span class="badge-soft bs-amber me-1 mb-1" title="' + esc(tip) + '">' + esc(say(WARNING_TEXT, code)) + "</span>");
    });
    info.forEach(function (code) {
      var chk = (row.warning_checks && row.warning_checks[code]) || {};
      var tip = code + " (thông tin tham khảo, không phải cảnh báo bẫy giá trị)";
      if (chk.leads && chk.leads.length) {
        tip += "\n" + chk.leads.map(function (l) { return l.source_pointer || ""; }).join("\n");
      }
      html.push('<span class="badge-soft bs-blue me-1 mb-1" title="' + esc(tip) + '">' + esc(say(WARNING_TEXT, code)) + "</span>");
    });
    return html.join(" ");
  }

  function render(payload) {
    var section = document.getElementById("vowner-screen-section");
    if (!section) return;
    section.hidden = false;
    var badge = document.getElementById("vowner-screen-badge");
    var meta = document.getElementById("vowner-screen-meta");
    var info = window.BUILD_INFO || window.STOCK_LOOKUP_BUILD_INFO || {};
    if (!payload || payload.status !== "AVAILABLE") {
      badge.textContent = "Chưa có dữ liệu";
      meta.textContent = "Bộ lọc nghiên cứu V-OWNER chưa sẵn sàng: " + ((payload && payload.reason) || "UNAVAILABLE");
      return;
    }
    if (info.market_session && payload.session !== info.market_session) {
      badge.textContent = "Lệch phiên";
      meta.textContent = "Dữ liệu bộ lọc thuộc phiên " + payload.session + " khác phiên dashboard " + info.market_session + "; không hiển thị.";
      return;
    }
    var snap = (payload.source || {}).vietstock_owner_snapshot || {};
    var snapTag = snap.rows_sha256 ? " · Snapshot " + esc(String(snap.rows_sha256).slice(0, 12)) : "";
    badge.textContent = "Phiên " + payload.session + " · " + payload.ticker_count + " mã";
    meta.innerHTML = esc(payload.attribution || "Vietstock Finance (Owner personal account)")
      + " · <code>" + esc(payload.tier) + "</code> / <code>" + esc(payload.source_class) + "</code>"
      + " · <code>" + esc(payload.knowledge_clock) + "</code>" + snapTag
      + " · Khớp định giá L1: <b>" + esc(payload.valuation_matched_count || 0) + "/" + esc(payload.ticker_count || 0) + "</b> mã.";

    var presets = payload.presets || [];
    var summary = payload.preset_summary || {};
    var activePreset = "__ALL__";
    var activeOutcome = "PASS";

    var presetBar = document.getElementById("vowner-screen-presets");
    function drawPresetsBar() {
      var btns = ['<button type="button" class="btn btn-sm ' + (activePreset === "__ALL__" ? "btn-primary" : "btn-outline-secondary")
        + '" data-vs-preset="__ALL__">Tất cả (' + esc(payload.ticker_count || 0) + ")</button>"];
      presets.forEach(function (p) {
        var s = summary[p.id] || {};
        var isSel = activePreset === p.id;
        btns.push('<button type="button" class="btn btn-sm ' + (isSel ? "btn-primary" : "btn-outline-secondary")
          + '" data-vs-preset="' + esc(p.id) + '" title="' + esc(PRESET_TEXT[p.id] ? PRESET_TEXT[p.id][1] : (p.description || p.label)) + '">'
          + esc(presetName(p)) + ' <span class="badge-soft ' + outcomeBadgeClass("PASS", p.id) + ' ms-1">' + esc(s.PASS || 0) + "</span></button>");
      });
      if (activePreset !== "__ALL__") {
        var sCur = summary[activePreset] || {};
        btns.push('<label class="cockpit-note ms-2">Kết quả lọc <select id="vs-outcome">'
          + '<option value="PASS"' + (activeOutcome === "PASS" ? " selected" : "") + ">Đạt (" + esc(sCur.PASS || 0) + ")</option>"
          + '<option value="__ANY__"' + (activeOutcome === "__ANY__" ? " selected" : "") + ">Tất cả</option>"
          + '<option value="FAIL"' + (activeOutcome === "FAIL" ? " selected" : "") + ">Không đạt (" + esc(sCur.FAIL || 0) + ")</option>"
          + '<option value="INSUFFICIENT_DATA"' + (activeOutcome === "INSUFFICIENT_DATA" ? " selected" : "") + ">Thiếu dữ liệu (" + esc(sCur.INSUFFICIENT_DATA || 0) + ")</option>"
          + '<option value="NOT_APPLICABLE"' + (activeOutcome === "NOT_APPLICABLE" ? " selected" : "") + ">Không áp dụng (" + esc(sCur.NOT_APPLICABLE || 0) + ")</option>"
          + "</select></label>");
      }
      presetBar.innerHTML = btns.join(" ");
      presetBar.querySelectorAll("[data-vs-preset]").forEach(function (btn) {
        btn.addEventListener("click", function () {
          activePreset = btn.getAttribute("data-vs-preset");
          activeOutcome = "PASS";
          drawPresetsBar();
          draw();
        });
      });
      var outSel = document.getElementById("vs-outcome");
      if (outSel) {
        outSel.addEventListener("change", function () {
          activeOutcome = outSel.value;
          draw();
        });
      }
    }

    var toolbar = document.getElementById("vowner-screen-toolbar");
    toolbar.innerHTML = '<label class="cockpit-note">Tìm mã <input id="vs-query" type="search" placeholder="Mã" style="width:6em"></label>'
      + '<label class="cockpit-note">Nhóm <select id="vs-entity"><option value="">Tất cả</option>'
      + Object.keys(payload.entity_class_counts || {}).map(function (ec) {
        return '<option value="' + esc(ec) + '">' + esc(say(ENTITY_TEXT, ec)) + " (" + esc(payload.entity_class_counts[ec]) + ")</option>";
      }).join("") + "</select></label>"
      + '<label class="cockpit-note">Cảnh báo bẫy giá trị <select id="vs-warn">'
      + '<option value="">Tất cả</option><option value="__NONE__">Không có cảnh báo (0)</option>'
      + '<option value="__ANY__">Có ≥ 1 cảnh báo</option></select></label>'
      + COLS.map(function (c) {
        return '<label class="cockpit-note">' + esc(c.label)
          + ' <input type="number" step="any" placeholder="từ" data-vs-min="' + esc(c.key) + '" style="width:4.6em">'
          + ' <input type="number" step="any" placeholder="đến" data-vs-max="' + esc(c.key) + '" style="width:4.6em"></label>';
      }).join("")
      + '<span class="badge-soft bs-blue" id="vs-count"></span>';

    var rows = (payload.rows || []).map(function (row) {
      var rec = {
        ticker: row.ticker,
        entity_class: row.entity_class || "",
        value_trap_warning_count: row.value_trap_warning_count || 0,
        row: row
      };
      COLS.forEach(function (c) {
        var cell = getCell(row, c);
        rec[c.key] = filterableValue(c, cell);
      });
      return rec;
    });

    var sortKey = "ticker", sortDir = 1;
    var table = document.getElementById("tblVownerScreen");
    var head = [
      { key: "ticker", label: "Mã" },
      { key: "preset_status", label: "Bộ lọc mẫu" }
    ].concat(COLS).concat([{ key: "value_trap_warning_count", label: "Cảnh báo bẫy giá trị" }]);
    table.tHead.innerHTML = "<tr>" + head.map(function (h) {
      return '<th role="button" tabindex="0" data-vs-sort="' + esc(h.key) + '" class="'
        + (h.key === "ticker" ? "sticky-col" : (h.key === "preset_status" || h.key === "value_trap_warning_count" ? "" : "text-end"))
        + '" style="cursor:pointer">' + esc(h.label) + '<span data-vs-arrow></span></th>';
    }).join("") + "</tr>";

    function presetOrderForSort(rec) {
      if (activePreset === "__ALL__") {
        return rec.ticker;
      }
      var ev = rec.row.presets && rec.row.presets[activePreset];
      var order = { PASS: 1, FAIL: 2, INSUFFICIENT_DATA: 3, NOT_APPLICABLE: 4 };
      return ev ? (order[ev.outcome] || 9) : 9;
    }

    function visible(rec) {
      var q = (document.getElementById("vs-query").value || "").trim().toUpperCase();
      if (q && rec.ticker.indexOf(q) !== 0) return false;
      var ec = document.getElementById("vs-entity").value;
      if (ec && rec.entity_class !== ec) return false;
      var wf = document.getElementById("vs-warn").value;
      if (wf === "__NONE__" && rec.value_trap_warning_count > 0) return false;
      if (wf === "__ANY__" && rec.value_trap_warning_count === 0) return false;
      if (activePreset !== "__ALL__" && activeOutcome !== "__ANY__") {
        var ev = rec.row.presets && rec.row.presets[activePreset];
        if (!ev || ev.outcome !== activeOutcome) return false;
      }
      for (var i = 0; i < COLS.length; i++) {
        var c = COLS[i];
        var minEl = toolbar.querySelector('[data-vs-min="' + c.key + '"]');
        var maxEl = toolbar.querySelector('[data-vs-max="' + c.key + '"]');
        var minV = minEl && minEl.value !== "" ? Number(minEl.value) : null;
        var maxV = maxEl && maxEl.value !== "" ? Number(maxEl.value) : null;
        if (minV != null && !isNaN(minV)) {
          if (rec[c.key] == null || rec[c.key] < minV) return false;
        }
        if (maxV != null && !isNaN(maxV)) {
          if (rec[c.key] == null || rec[c.key] > maxV) return false;
        }
      }
      return true;
    }

    function compare(a, b) {
      var x = sortKey === "preset_status" ? presetOrderForSort(a) : a[sortKey];
      var y = sortKey === "preset_status" ? presetOrderForSort(b) : b[sortKey];
      if (x == null || x === "") return (y == null || y === "") ? a.ticker.localeCompare(b.ticker) : 1;
      if (y == null || y === "") return -1;
      if (typeof x === "number" && typeof y === "number") return (x - y) * sortDir || a.ticker.localeCompare(b.ticker);
      return String(x).localeCompare(String(y)) * sortDir;
    }

    function presetCellHtml(rec) {
      if (activePreset !== "__ALL__") {
        var ev = rec.row.presets && rec.row.presets[activePreset];
        if (!ev) return '<span class="text-muted">—</span>';
        return '<span class="badge-soft ' + outcomeBadgeClass(ev.outcome, activePreset) + '" title="' + esc(presetTooltip(ev)) + '">'
          + esc(say(OUTCOME_TEXT, ev.outcome)) + "</span>";
      }
      var passed = presets.filter(function (p) {
        var ev = rec.row.presets && rec.row.presets[p.id];
        return ev && ev.outcome === "PASS";
      });
      var rest = presets.filter(function (p) { return passed.indexOf(p) < 0 && rec.row.presets && rec.row.presets[p.id]; });
      var restTip = rest.map(function (p) {
        return presetName(p) + ": " + say(OUTCOME_TEXT, rec.row.presets[p.id].outcome) + "\n" + presetTooltip(rec.row.presets[p.id]);
      }).join("\n\n");
      if (!passed.length) return '<span class="text-muted" title="' + esc(restTip) + '">Chưa đạt bộ lọc nào</span>';
      return passed.map(function (p) {
        return '<span class="badge-soft ' + outcomeBadgeClass("PASS", p.id) + ' me-1 mb-1" title="'
          + esc(presetTooltip(rec.row.presets[p.id]) + (restTip ? "\n\n" + restTip : "")) + '">' + esc(presetName(p)) + "</span>";
      }).join(" ");
    }

    function draw() {
      var shown = rows.filter(visible).sort(compare);
      document.getElementById("vs-count").textContent = shown.length + " mã";
      table.tBodies[0].innerHTML = shown.map(function (rec) {
        var sub = '<div class="text-muted" style="font-size:0.7rem">' + esc(say(ENTITY_TEXT, rec.row.entity_class))
          + (rec.row.latest_period ? " · " + esc(rec.row.latest_period) : "") + "</div>";
        return '<tr data-vs-ticker="' + esc(rec.ticker) + '"><td class="sticky-col"><a href="investment-workspace.html?ticker='
          + encodeURIComponent(rec.ticker) + '&view=dossier">' + esc(rec.ticker) + "</a>" + sub + "</td>"
          + "<td>" + presetCellHtml(rec) + "</td>"
          + COLS.map(function (c) { return cellHtml(c, getCell(rec.row, c)); }).join("")
          + "<td>" + warnBadges(rec.row) + "</td></tr>";
      }).join("");
      table.tHead.querySelectorAll("[data-vs-sort]").forEach(function (th) {
        th.querySelector("[data-vs-arrow]").textContent = th.getAttribute("data-vs-sort") === sortKey ? (sortDir > 0 ? " ▲" : " ▼") : "";
        th.setAttribute("aria-sort", th.getAttribute("data-vs-sort") === sortKey ? (sortDir > 0 ? "ascending" : "descending") : "none");
      });
    }

    table.tHead.querySelectorAll("[data-vs-sort]").forEach(function (th) {
      function activate() {
        var key = th.getAttribute("data-vs-sort");
        if (key === sortKey) sortDir = -sortDir; else { sortKey = key; sortDir = 1; }
        draw();
      }
      th.addEventListener("click", activate);
      th.addEventListener("keydown", function (e) { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); activate(); } });
    });
    toolbar.querySelectorAll("input, select").forEach(function (el) {
      el.addEventListener("input", draw);
      el.addEventListener("change", draw);
    });
    drawPresetsBar();
    draw();
    window.VOWNER_SCREEN_VIEW = { rows: rows, draw: draw, visibleCount: function () { return rows.filter(visible).length; } };
  }

  function boot() {
    if (!isLocalSurface()) return;
    fetch("data/vowner_research_screen.json", { cache: "no-store" })
      .then(function (res) { if (!res.ok) throw new Error("HTTP_" + res.status); return res.json(); })
      .then(render)
      .catch(function () {
        var tag = document.createElement("script");
        tag.src = "data/vowner_research_screen.js";
        tag.onload = function () { render(window.VOWNER_RESEARCH_SCREEN || null); };
        tag.onerror = function () { render(null); };
        document.head.appendChild(tag);
      });
  }
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})();
"""


def mount_vowner_research_screen_view(output_dir: Path) -> bool:
    """Mount the LOCAL-only V-OWNER research screener in Explore view on investment-workspace.html.

    Idempotent; writes assets/js/private-vowner-research-screen.js. Never mutates web_dir.
    """
    js_target = Path(output_dir) / "assets" / "js" / "private-vowner-research-screen.js"
    raw = VOWNER_SCREEN_JS.encode("utf-8")
    js_target.parent.mkdir(parents=True, exist_ok=True)
    if not js_target.is_file() or js_target.read_bytes() != raw:
        atomic_write_file(js_target, raw)
    page = Path(output_dir) / MOUNT_PAGE
    if not page.is_file():
        return False
    original = page.read_text(encoding="utf-8")
    if MOUNT_MARKER in original or "</body>" not in original:
        return False
    updated = original
    for anchor in (L4_SECTION_ANCHOR, L1_SECTION_ANCHOR):
        idx = updated.find(anchor)
        if idx != -1:
            end_idx = updated.find("</section>", idx)
            if end_idx != -1:
                insert_at = end_idx + len("</section>")
                updated = updated[:insert_at] + SECTION_HTML + updated[insert_at:]
                break
    else:
        if EXPLORE_ANCHOR in updated:
            updated = updated.replace(EXPLORE_ANCHOR, EXPLORE_ANCHOR + SECTION_HTML, 1)
        else:
            return False
    updated = updated.replace("</body>", SCRIPTS_HTML + "</body>", 1)
    page.write_text(updated, encoding="utf-8", newline="\n")
    return True
