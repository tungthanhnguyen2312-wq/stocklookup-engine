"""D3 field-scoped provider valuation. Rights and semantics are independent gates.

No provider body, official qualification, engine feature, or PIT record is created.
The reviewed rights registry is deliberately empty until distribution is evidenced.
"""
from __future__ import annotations

import json
import math
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Mapping, Sequence

from stocklookup_core.financial import monetary_basis_contract as basis
from stocklookup_core.evidence.temporal_freshness import completed_quarter_lag
from stocklookup_core.financial.operational_fundamental_context_integration import MAX_COMPLETED_QUARTER_LAG

TIER = "PROVIDER_RESEARCH"
CONTRACT = "provider_research_valuation/v1"
RIGHTS_SCHEMA = "provider_research_valuation_rights/v1"
RIGHTS_BLOCKED = "PROVIDER_DERIVED_RESEARCH_DISTRIBUTION_RIGHTS_NOT_ESTABLISHED"
LABELS = ["CURRENT_RESEARCH_ONLY", "NOT_OFFICIAL", "HISTORICAL_PIT_UNKNOWN",
          "NOT_FOR_VALUE_STRATEGY", "NOT_FOR_AUTHORITATIVE_RANKING", "NOT_FOR_PIT_BACKTEST"]
METHOD_FIELDS = ("tier", "provider", "reporting_period", "period_end", "period_semantics",
                 "freshness", "calculation_basis", "share_basis_label", "labels",
                 "source_fact_refs", "rights_grant_ids", "currency", "scale", "statement_scope")
NEW_METRICS = ("EPS", "BVPS", "EBITDA", "EV", "earnings_yield", "ROE", "ROA")
INDUSTRIAL = {"P/S", "P/S_TTM", "P/S_REPORTED_PERIOD", "EBITDA", "EV", "EV/Sales", "EV/EBITDA"}
FINANCIAL = {"bank", "securities", "finance_company", "insurance"}
PARENT = {"attributable_net_income", "net_income_attributable_to_parent", "net_income_parent", "net_profit_parent", "profit_after_tax_parent"}


def load_rights() -> Mapping[str, Any]:
    try:
        value = json.loads((Path(__file__).resolve().parents[2] /
                            "config/provider_research_valuation_rights.json").read_text(encoding="utf-8"))
        return value if value.get("schema") == RIGHTS_SCHEMA else {}
    except (OSError, ValueError, AttributeError):
        return {}


def numeric(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def rights_grant(row: Mapping[str, Any], rights: Mapping[str, Any]) -> tuple[str | None, str | None]:
    lineage = row.get("source_lineage") or {}
    provider = str(lineage.get("provider") or "")
    # Existing closed source route must never be opened by a generic provider grant.
    source = " ".join(str(row.get(k) or "") for k in ("provider", "source", "source_url", "rights_route"))
    source += " " + " ".join(str(v) for v in lineage.values())
    if "vietstock" in source.lower():
        return None, "VIETSTOCK_VALUATION_USE_CLOSED_REMOTE_DISCLOSURE_NOT_ESTABLISHED"
    if rights.get("schema") != RIGHTS_SCHEMA:
        return None, RIGHTS_BLOCKED
    for grant in rights.get("grants") or []:
        if (grant.get("provider") == provider and grant.get("source_sha256") == lineage.get("source_sha256")
                and row.get("canonical_metric") in (grant.get("canonical_fields") or [])
                and grant.get("status") == "REVIEWED_ALLOWED"
                and all(grant.get(k) is True for k in ("derived_research", "ai_handoff_distribution", "dashboard_distribution"))
                and grant.get("grant_id") and grant.get("review_decision_id") and grant.get("terms_evidence_ref")
                and len(str(grant.get("terms_sha256") or "")) == 64):
            return str(grant["grant_id"]), None
    return None, RIGHTS_BLOCKED


def qualify(row: Mapping[str, Any], *, session: str | None, rights: Mapping[str, Any]) -> tuple[dict | None, str | None]:
    grant, reason = rights_grant(row, rights)
    if reason:
        return None, reason
    lineage = row.get("source_lineage") or {}
    if (row.get("source_status") != "provider_reported" or row.get("lineage_complete") is not True
            or row.get("source_conflicts") or not numeric(row.get("reported_value"))
            or not all(basis.known(lineage.get(k)) for k in ("provider", "source_file", "source_sha256", "fact_id"))):
        return None, "PROVIDER_FIELD_PROVENANCE_OR_VALUE_UNQUALIFIED"
    if row.get("blocker_reason_codes"):
        return None, "PROVIDER_FIELD_SEMANTIC_BLOCKED"
    if row.get("statement_scope") not in {"consolidated", "standalone", "separate"}:
        return None, "PROVIDER_STATEMENT_SCOPE_UNRESOLVED"
    monetary = row.get("monetary_basis") or {}
    multiplier = monetary.get("multiplier_to_vnd")
    if (monetary.get("basis_status") not in {basis.QUALIFIED, basis.RESEARCH_CONTRACT_QUALIFIED}
            or monetary.get("currency") != "VND" or monetary.get("normalized_unit") != "VND"
            or not basis.known(monetary.get("native_scale")) or not monetary.get("basis_source")
            or not numeric(multiplier) or multiplier <= 0):
        return None, "PROVIDER_MONETARY_BASIS_UNRESOLVED"
    try:
        day = date.fromisoformat(session)
        end = date.fromisoformat(row["period_end"])
        # Require retained, timezone-aware observation; an export/file clock is not proof.
        observed = datetime.fromisoformat(row["knowledge_available_at"].replace("Z", "+00:00"))
        if observed.utcoffset() is None or row.get("knowledge_time_basis") != "RETAINED_ACQUISITION_RECORD":
            raise ValueError
        observed_day = observed.astimezone(timezone(timedelta(hours=7))).date()
        if end > day or observed_day > day:
            return None, "PROVIDER_INPUT_AFTER_DECISION_SESSION"
        lag, _, blocker = completed_quarter_lag(row.get("native_period_label") or row.get("reporting_period"), session)
        if blocker or lag is None:
            return None, "PROVIDER_REPORTING_PERIOD_UNRESOLVED"
        if lag > MAX_COMPLETED_QUARTER_LAG:
            return None, "PROVIDER_FINANCIAL_PERIOD_STALE"
    except (KeyError, TypeError, ValueError):
        return None, "PROVIDER_FRESHNESS_OR_KNOWLEDGE_TIME_UNRESOLVED"
    semantics = {"STANDALONE_QUARTER": "SINGLE_QUARTER", "YTD_CUMULATIVE_INTERIM": "YEAR_TO_DATE"}.get(
        row.get("period_semantic_state"), row.get("period_semantic_state"))
    if semantics not in {"POINT_IN_TIME_BALANCE_SHEET", "SINGLE_QUARTER", "ANNUAL", "YEAR_TO_DATE", "TTM"}:
        return None, "PROVIDER_PERIOD_DURATION_UNRESOLVED"
    if semantics != "POINT_IN_TIME_BALANCE_SHEET":
        try:
            start = date.fromisoformat(row["period_start"])
            days = (end - start).days + 1
            bounds = {"SINGLE_QUARTER": (80, 100), "ANNUAL": (350, 380), "TTM": (350, 380), "YEAR_TO_DATE": (80, 365)}
            if not bounds[semantics][0] <= days <= bounds[semantics][1]:
                return None, "PROVIDER_PERIOD_DURATION_CONFLICT"
        except (KeyError, TypeError, ValueError):
            return None, "PROVIDER_PERIOD_DURATION_UNRESOLVED"
        if semantics == "TTM" and not row.get("ttm_operand_provenance"):
            return None, "PROVIDER_TTM_OPERAND_PROVENANCE_MISSING"
    return {"value": row["reported_value"] * multiplier,
            "provider": lineage["provider"], "reporting_period": row.get("native_period_label") or row.get("reporting_period"),
            "period_start": row.get("period_start"), "period_end": row["period_end"], "period_semantics": semantics,
            "statement_scope": row["statement_scope"], "currency": "VND", "scale": "units",
            "freshness": {"period_age_days": (day - end).days, "observation_age_days": (day - observed_day).days,
                          "completed_quarter_lag": lag, "knowledge_available_at": observed.isoformat()},
            "source_fact_refs": [{k: lineage[k] for k in ("provider", "source_sha256", "fact_id")}],
            "rights_grant_ids": [grant]}, None


def evaluate(*, ticker: str, entity: str, session: str | None, rows: Sequence[Mapping[str, Any]],
             share: Mapping[str, Any], market_cap: Mapping[str, Any],
             rights: Mapping[str, Any]) -> dict[str, dict]:
    """Compute only compatible fields; denied amounts never leave this boundary."""
    candidates = [r for r in rows if r.get("ticker") == ticker]
    exclusions: dict[str, set[str]] = {}
    qualified: dict[str, list[dict]] = {}
    for row in candidates:
        field = row.get("canonical_metric")
        if not field:
            continue
        result, reason = qualify(row, session=session, rights=rights)
        if result is not None:
            qualified.setdefault(field, []).append(result)
        else:
            exclusions.setdefault(field, set()).add(reason)

    def pick(names, semantics=None):
        pool = [r for name in names for r in qualified.get(name, [])
                if semantics is None or r["period_semantics"] in semantics]
        if not pool:
            codes = sorted({code for name in names for code in exclusions.get(name, ())})
            return None, codes or ["PROVIDER_FIELD_NOT_AVAILABLE:" + "/".join(sorted(names))]
        latest = max(r["period_end"] for r in pool)
        matches = [r for r in pool if r["period_end"] == latest]
        keys = {(r["value"], r["provider"], r["statement_scope"], r["period_start"], r["period_semantics"]) for r in matches}
        return (matches[0], []) if len(keys) == 1 else (None, ["PROVIDER_FIELD_CONFLICT"])

    def combination(parts, *, flow=False):
        errors = sorted({code for _, codes in parts for code in codes})
        if errors:
            return None, errors
        values = [r for r, _ in parts]
        keys = {(r["provider"], r["statement_scope"], r["period_end"]) for r in values}
        flows = {(r["period_start"], r["period_semantics"]) for r in values if r["period_semantics"] != "POINT_IN_TIME_BALANCE_SHEET"}
        if len(keys) != 1 or (flow and len(flows) > 1):
            return None, ["PROVIDER_INPUT_PERIOD_SCOPE_OR_SOURCE_MISMATCH"]
        return values, []

    profit = pick(PARENT, {"ANNUAL", "TTM", "SINGLE_QUARTER", "YEAR_TO_DATE"})
    annual = pick(PARENT, {"ANNUAL"})
    ttm = pick(PARENT, {"TTM"})
    equity = pick({"shareholders_equity", "total_equity"}, {"POINT_IN_TIME_BALANCE_SHEET"})
    revenue = pick({"revenue"}, {"ANNUAL", "TTM", "SINGLE_QUARTER", "YEAR_TO_DATE"})
    op = pick({"operating_profit"}, {"ANNUAL", "TTM", "SINGLE_QUARTER", "YEAR_TO_DATE"})
    da = pick({"depreciation_and_amortization"}, {"ANNUAL", "TTM", "SINGLE_QUARTER", "YEAR_TO_DATE"})
    # Negative expense signs cannot be silently treated as a positive add-back.
    if da[0] is not None and da[0]["value"] < 0:
        da = None, ["PROVIDER_D_AND_A_ADD_BACK_SIGN_UNRESOLVED"]
    debt = pick({"total_interest_bearing_debt"}, {"POINT_IN_TIME_BALANCE_SHEET"})
    cash = pick({"cash_and_cash_equivalents"}, {"POINT_IN_TIME_BALANCE_SHEET"})
    assets = pick({"total_assets"}, {"POINT_IN_TIME_BALANCE_SHEET"})
    share_ok = (share.get("research_proxy_eligible") or share.get("authoritative_current_market_cap_eligible")) and (
        (share.get("retained_evidence") or {}).get("unit") == "shares" and numeric(share.get("value")) and share["value"] > 0)
    cap_basis = market_cap.get("monetary_basis") or {}
    cap_ok = (market_cap.get("status") in {"READY", "RESEARCH_USABLE"} and numeric(market_cap.get("value")) and market_cap["value"] > 0
              and cap_basis.get("currency") == "VND" and cap_basis.get("basis_status") in {basis.QUALIFIED, basis.RESEARCH_CONTRACT_QUALIFIED}
              and cap_basis.get("multiplier_to_vnd") == 1)
    result = {}

    def emit(name, parts, formula, calc, *, need_cap=False, need_shares=False, positive_denominator=False):
        values, errors = combination(parts, flow=True)
        applicability = "APPLICABLE"
        if entity not in {"corporate", *FINANCIAL}:
            errors, applicability = ["ENTITY_CLASS_UNRESOLVED"], "INPUT_BLOCKED"
        elif entity in FINANCIAL and name in INDUSTRIAL:
            errors, applicability = ["SECTOR_ENTITY_METHOD_NOT_SUPPORTED"], "NOT_APPLICABLE"
        if need_cap and not cap_ok:
            errors = errors + ["MARKET_CAP_MONETARY_BASIS_UNAVAILABLE"]
        if need_shares and not share_ok:
            errors = errors + ["PROVIDER_SHARE_BASIS_UNAVAILABLE"]
        value = None
        if not errors:
            if positive_denominator and values[-1]["value"] <= 0:
                errors = ["NONPOSITIVE_DENOMINATOR_NOT_MEANINGFUL"]
            else:
                value = calc([r["value"] for r in values])
                if not numeric(value):
                    value, errors = None, ["PROVIDER_CALCULATION_NONFINITE"]
        status = "NOT_APPLICABLE" if applicability == "NOT_APPLICABLE" else "INPUT_BLOCKED" if errors else "RESEARCH_USABLE"
        item = {"method_id": name, "status": status, "value": value, "applicability": applicability,
                "blocker_reason_codes": sorted(set(errors)), "tier": TIER,
                "calculation_basis": formula, "historical_pit_eligible": False, "is_actionable": False}
        if status == "RESEARCH_USABLE":
            first = values[0]
            item.update({k: first[k] for k in ("provider", "reporting_period", "period_start", "period_end", "period_semantics", "freshness", "statement_scope")})
            item["freshness"] = {
                "period_age_days": max(r["freshness"]["period_age_days"] for r in values),
                "observation_age_days": max(r["freshness"]["observation_age_days"] for r in values),
                "completed_quarter_lag": max(r["freshness"]["completed_quarter_lag"] for r in values),
                "knowledge_available_at": max(r["freshness"]["knowledge_available_at"] for r in values),
            }
            item.update(period_basis=first["reporting_period"], currency="VND" if name in {"EPS", "BVPS", "EBITDA", "EV"} else "ratio",
                        scale="units", formula=formula, labels=list(LABELS), limitations=list(LABELS),
                        share_basis_label="LAGGED_PROVIDER_SHARES" if str(share.get("authority", "")).startswith("provider_") else share.get("status"),
                        share_basis=share.get("authority"), source_fact_refs=[ref for r in values for ref in r["source_fact_refs"]],
                        rights_grant_ids=sorted({gid for r in values for gid in r["rights_grant_ids"]}))
            if name.startswith("P/E"):
                item.update(earnings_attribution="PARENT_ATTRIBUTABLE", headline_pe_policy="OWNER_DECISION_D3_20261129",
                            display_label="P/E parent profit (" + first["reporting_period"] + "; PROVIDER_RESEARCH)")
        result[name] = item
        return item

    emit("P/E", [annual], "current_market_cap / reported_annual_parent_profit", lambda v: market_cap["value"] / v[0], need_cap=True, positive_denominator=True)
    emit("P/E_TTM", [ttm], "current_market_cap / reported_parent_TTM", lambda v: market_cap["value"] / v[0], need_cap=True, positive_denominator=True)
    emit("P/E_REPORTED_PERIOD", [profit], "current_market_cap / reported_parent_profit_NOT_ANNUALIZED", lambda v: market_cap["value"] / v[0], need_cap=True, positive_denominator=True)
    emit("P/B", [equity], "current_market_cap / reported_equity", lambda v: market_cap["value"] / v[0], need_cap=True, positive_denominator=True)
    for name, rev in (("P/S", pick({"revenue"}, {"ANNUAL"})), ("P/S_TTM", pick({"revenue"}, {"TTM"})), ("P/S_REPORTED_PERIOD", revenue)):
        emit(name, [rev], "current_market_cap / reported_revenue_NOT_ANNUALIZED", lambda v: market_cap["value"] / v[0], need_cap=True, positive_denominator=True)
    emit("EPS", [profit], "reported_parent_profit / current_share_count_NOT_WEIGHTED_AVERAGE", lambda v: v[0] / share["value"], need_shares=True)
    emit("BVPS", [equity], "reported_equity / current_share_count_NOT_COMMON_EQUITY_ADJUSTED", lambda v: v[0] / share["value"], need_shares=True)
    ebitda = emit("EBITDA", [op, da], "reported_operating_profit + reported_D&A", lambda v: v[0] + v[1])
    ev = emit("EV", [debt, cash], "current_market_cap + explicit_interest_bearing_debt - cash", lambda v: market_cap["value"] + v[0] - v[1], need_cap=True)
    def derived_input(item):
        return (item, []) if item["status"] == "RESEARCH_USABLE" else (None, item["blocker_reason_codes"])
    emit("EV/EBITDA", [derived_input(ev), derived_input(ebitda)], "research_EV / reported_operating_profit_plus_D&A", lambda v: v[0] / v[1], positive_denominator=True)
    emit("EV/Sales", [derived_input(ev), revenue], "research_EV / reported_revenue_NOT_ANNUALIZED", lambda v: v[0] / v[1], positive_denominator=True)
    emit("earnings_yield", [profit], "reported_parent_profit / current_market_cap_NOT_ANNUALIZED", lambda v: v[0] / market_cap["value"], need_cap=True)
    emit("ROE", [profit, equity], "reported_parent_profit / ending_equity_PROXY_NOT_ANNUALIZED", lambda v: v[0] / v[1], positive_denominator=True)
    emit("ROA", [profit, assets], "reported_parent_profit / ending_assets_PROXY_NOT_ANNUALIZED", lambda v: v[0] / v[1], positive_denominator=True)
    return result


def apply(methods: dict, **kwargs) -> None:
    """Qualified official and D2 outcomes, including nonmeaningful earnings, win."""
    for name, candidate in evaluate(**kwargs).items():
        existing = methods.get(name) or {}
        if existing.get("status") in {"READY", "RESEARCH_USABLE", "PE_NOT_MEANINGFUL"}:
            continue
        if name in NEW_METRICS or candidate["status"] == "RESEARCH_USABLE":
            methods[name] = candidate
        elif any(code in {
                "PROVIDER_RESEARCH_NOT_AUTHORIZED_FOR_ABSOLUTE_VALUATION_INPUTS",
                "PROVIDER_RESEARCH_REQUIRES_FIELD_LEVEL_RIGHTS_AND_SEMANTICS"}
                for code in existing.get("blocker_reason_codes") or ()):
            # Retained pre-D3 blocked inputs remain readable. Name the actual
            # new field-level failure rather than repeating the superseded ban.
            old = set(existing.get("blocker_reason_codes") or ())
            old -= {"PROVIDER_RESEARCH_NOT_AUTHORIZED_FOR_ABSOLUTE_VALUATION_INPUTS",
                    "PROVIDER_RESEARCH_REQUIRES_FIELD_LEVEL_RIGHTS_AND_SEMANTICS"}
            methods[name] = {**existing, "blocker_reason_codes": sorted(old | set(candidate["blocker_reason_codes"]))}
