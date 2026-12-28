"""D3 field-scoped provider valuation. Rights and semantics are independent gates.

No provider body, official qualification, engine feature, or PIT record is created.
Rights are use-scoped; private permission never implies public distribution.
"""
from __future__ import annotations

import copy
import json
import math
import hashlib
import re
import calendar
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Mapping, Sequence

from stocklookup_core.financial import monetary_basis_contract as basis
from stocklookup_core.evidence.price_representation_contract import LAST_TRADE_CONTRACT, label_last_trade
from stocklookup_core.evidence.temporal_freshness import completed_quarter_lag
from stocklookup_core.financial.operational_fundamental_context_integration import MAX_COMPLETED_QUARTER_LAG
from stocklookup_core.acquisition.vietstock_policy import (
    contains_vietstock, unavailable_source, OWNER_GRANT, owner_finance_provider,
)

from stocklookup_core.financial.algolab_owner_snapshot import GRANT as ALGOLAB_GRANT, PARENT_ITEM as ALGOLAB_PARENT_ITEM

OWNER_PROVIDERS = {"VietstockOwner", "AlgolabOwner"}
TIER = "PROVIDER_RESEARCH"
# L7 2026-12-10: first session exposing the V-OWNER parent-equity P/B as a basis alternative
# on a kept (total-equity or unlabeled) headline P/B. Earlier retained sessions replay unchanged.
PB_PARENT_EQUITY_ALTERNATIVE_FROM_SESSION = "2026-12-14"
CONTRACT ="provider_research_valuation/v1"
RIGHTS_SCHEMA = "provider_research_valuation_rights/v1"
RIGHTS_BLOCKED = "PROVIDER_DERIVED_RESEARCH_DISTRIBUTION_RIGHTS_NOT_ESTABLISHED"
LABELS = ["CURRENT_RESEARCH_ONLY", "NOT_OFFICIAL", "HISTORICAL_PIT_UNKNOWN",
          "NOT_FOR_VALUE_STRATEGY", "NOT_FOR_AUTHORITATIVE_RANKING", "NOT_FOR_PIT_BACKTEST"]
METHOD_FIELDS = ("tier", "provider", "reporting_period", "period_end", "period_semantics",
                 "freshness", "calculation_basis", "share_basis_label", "labels",
                 "source_fact_refs", "rights_grant_ids", "currency", "scale", "statement_scope",
                 "rights_verification", "attribution", "distribution_surface")
TTM_METHOD = "PROVIDER_TTM_SUM_OF_4_STANDALONE_QUARTERS"
TTM_FIELDS = ("method", "quarters_used", "quarter_vintages", "restatement_resolution", "corporate_action_basis",
              "eps_basis", "share_basis", "share_basis_date", "display_label", "weighted_average_share_evidence")
METHOD_FIELDS += TTM_FIELDS + ("knowledge_clock", "equity_definition")
PRIVATE_SURFACES = {"LOCAL", "PRIVATE_AI_HANDOFF", "PRIVATE_CONSUMER"}
PUBLIC_SURFACE = "PUBLIC_DASHBOARD"
ATTRIBUTION = "Data via vnstock (personal/research licence)"
NEW_METRICS = ("EPS", "EPS_TTM_PROXY_CURRENT_SHARES", "EPS_TTM_WEIGHTED_AVG", "BVPS", "EBITDA", "EV",
               "earnings_yield", "earnings_yield_TTM", "ROE", "ROA", "ROE_TTM", "ROA_TTM")
WEIGHTED_SHARES = "share_count_weighted_average_basic"
INDUSTRIAL = {"P/S", "P/S_TTM", "P/S_REPORTED_PERIOD", "EBITDA", "EV", "EV/Sales", "EV/EBITDA"}
FINANCIAL = {"bank", "securities", "finance_company", "insurance"}
PARENT = {"attributable_net_income", "net_income_attributable_to_parent", "net_income_parent", "net_profit_parent", "profit_after_tax_parent"}
DEBT_COMPONENTS = {"short_term_interest_bearing_debt", "long_term_interest_bearing_debt"}
# Exact parent lines already present in the canonical registry/retained sector
# forms. A generic corporate profit line is not a financial-sector substitute.
SECTOR_PARENT_ITEMS = {
    "bank": {"net_profit_attributable_to_the_equity_holders_of_the_bank",
             "net_profit_atttributable_to_the_equity_holders_of_the_bank"},
    "securities": {"profit_after_tax_for_shareholders_of_the_parents_company"},
    # EVF's retained form uses the bank parent line; no inference from industry.
    "finance_company": {"net_profit_attributable_to_the_equity_holders_of_the_bank",
                        "net_profit_atttributable_to_the_equity_holders_of_the_bank"},
}


def verify_owner_snapshot(folder: Path, pin: Mapping[str, Any]) -> tuple[list[dict], list[dict]]:
    """Verify exact normalized bytes and resource bounds before admitting any Owner-account facts."""
    from stocklookup_core.financial import vietstock_owner_snapshot_store as owner_store
    limits = None
    if "resource_limits" not in pin:
        try:
            limits = owner_store.load_policy(Path(__file__).resolve().parents[2]).get("resource_limits")
        except (OSError, ValueError):
            limits = None
    observations, facts, _summary = owner_store.verify_snapshot_dir(folder, pin, limits=limits)
    return observations, facts


def load_owner_snapshot(*, retained_root: Path | None = None, repo_root: Path | None = None,
                        snapshot_dir: Path | None = None, pin: Mapping[str, Any] | None = None) -> tuple[list[dict], dict[str, Any] | None]:
    """Load verified V-OWNER rows plus compact active snapshot metadata.

    Optional private research input; corrupt/missing/oversized snapshots fail closed
    and never stop Daily. Vendor disclosure dates are descriptive clocks, never
    retained acquisition or historical PIT evidence. No raw rows leave this loader.
    """
    from stocklookup_core.financial import vietstock_owner_snapshot_store as owner_store
    repo_root = repo_root or Path(__file__).resolve().parents[2]
    try:
        resolved = owner_store.resolve_active_snapshot(
            retained_root=retained_root,
            repo_root=repo_root,
            snapshot_dir=snapshot_dir,
            pin=pin,
        )
        if resolved is None:
            return [], None
        observations, facts, verified = owner_store.verify_snapshot_dir(
            resolved["folder"], resolved, limits=resolved.get("resource_limits"),
        )
        from stocklookup_core.financial.vietstock_owner_export_import import _fold, _structured_unit, _SCOPE_TOKENS
        by_id = {r["observation_id"]: r for r in observations}
        mapping = {"parent_profit_after_tax_ttm": "attributable_net_income", "net_revenue_ttm": "revenue",
                   "profit_before_tax_ttm": "profit_before_tax", "operating_cash_flow_ttm": "operating_cash_flow",
                   "parent_equity": "parent_equity", "total_equity": "total_equity", "total_assets": "total_assets",
                   "cash_and_equivalents": "cash_and_cash_equivalents",
                   "borrowings_and_finance_leases": "borrowings_and_finance_leases"}
        snap_id = resolved["snapshot_identity"]
        rows_sha = resolved["rows_sha256"]
        result = []
        for fact in facts:
            metric = mapping.get(fact.get("metric"))
            if not metric or fact.get("status") != "RESEARCH_USABLE" or not fact.get("operands"):
                continue
            operands = [by_id[oid] for oid in fact["operands"]]
            unit = _structured_unit(fact["unit"])
            scope = _SCOPE_TOKENS.get(fact["consolidation"])
            if not unit or unit[2] != "VND" or not scope:
                continue
            clocks = [datetime.strptime(r["vendor_disclosure_date"], "%d-%m-%Y").date() for r in operands]
            year, quarter = divmod(fact["target_fiscal_quarter_index"], 4)
            month = (quarter + 1) * 3
            end = date(year, month, calendar.monthrange(year, month)[1])
            ttm = fact["metric"].endswith("_ttm")
            start = date(year - 1, month + 1, 1) if month < 12 else date(year, 1, 1)
            fact_id = hashlib.sha256(json.dumps(fact, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
            vintages = []
            for operand, clock in zip(operands, clocks):
                assurance = {"kiem toan": "audited", "soat xet": "reviewed",
                             "chua kiem toan": "unaudited"}.get(_fold(operand.get("audit_status")))
                try:
                    signed = datetime.strptime(operand["vendor_audit_sign_date"], "%d-%m-%Y").date()
                except (KeyError, TypeError, ValueError):
                    signed = None
                vintage = {"reporting_period": f"{operand['period_year']}-{operand['period_kind']}",
                           "assurance": assurance,
                           "report_date": signed.isoformat() if signed and signed <= clock else None,
                           "vendor_disclosure_date": clock.isoformat()}
                if vintage not in vintages:
                    vintages.append(vintage)
            result.append({"ticker": fact["ticker"], "canonical_metric": metric,
                "reported_value": fact["value"], "source_status": "provider_reported", "lineage_complete": True,
                "statement_scope": scope, "period_end": end.isoformat(),
                "period_start": start.isoformat() if ttm else None,
                "period_semantic_state": "TTM" if ttm else "POINT_IN_TIME_BALANCE_SHEET",
                "native_period_label": f"{year}-Q{quarter + 1}",
                "knowledge_available_at": max(clocks).isoformat() + "T00:00:00+07:00",
                "knowledge_time_basis": "VENDOR_DATES_ONLY_NOT_PIT", "source_class": "V-OWNER",
                "ttm_operand_provenance": fact["operands"] if ttm else None,
                "owner_derivation_method": fact["method"],
                "reporting_vintages": sorted(vintages, key=lambda v: json.dumps(v, sort_keys=True)),
                "monetary_basis": {"currency": "VND", "normalized_unit": "VND", "native_scale": unit[0],
                    "multiplier_to_vnd": unit[1], "basis_status": basis.RESEARCH_CONTRACT_QUALIFIED,
                    "basis_source": "V_OWNER_EXPLICIT_EXPORT_HEADER"},
                "source_lineage": {"provider": "VietstockOwner", "source_file": "sha256:" + rows_sha,
                    "source_sha256": rows_sha, "snapshot_identity": snap_id, "fact_id": fact_id,
                    "source_observation_ids": fact["operands"]}})
        return result, owner_store.public_snapshot_summary(resolved, verified)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, OverflowError):
        return [], None


def load_owner_rows(*, retained_root: Path | None = None, repo_root: Path | None = None,
                    snapshot_dir: Path | None = None, pin: Mapping[str, Any] | None = None) -> list[dict]:
    """Optional private research input; corrupt/missing snapshots never stop Daily.

    Vendor disclosure dates are descriptive clocks, never retained acquisition
    or historical PIT evidence. No raw rows leave this loader.
    """
    return load_owner_snapshot(
        retained_root=retained_root, repo_root=repo_root, snapshot_dir=snapshot_dir, pin=pin,
    )[0]


_DEFAULT_LOAD_OWNER_ROWS = load_owner_rows


def resolve_owner_snapshot_metadata(*, retained_root: Path | None = None,
                                    repo_root: Path | None = None) -> dict[str, Any] | None:
    """Fast verified metadata lookup for non-valuation consumers (Financial Engine session wrapper)."""
    from stocklookup_core.financial import vietstock_owner_snapshot_store as owner_store
    repo_root = repo_root or Path(__file__).resolve().parents[2]
    try:
        resolved = owner_store.resolve_active_snapshot(retained_root=retained_root, repo_root=repo_root)
        if resolved is None:
            return None
        verified = owner_store.verify_snapshot_metadata(
            resolved["folder"], resolved, limits=resolved.get("resource_limits"),
        )
        return owner_store.public_snapshot_summary(resolved, verified)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, OverflowError):
        return None


def retain_candidate(row: Mapping[str, Any]) -> bool:
    """Keep failed later parent vintages visible to the TTM fail-closed check."""
    return (row.get("source_status") == "provider_reported" or
            (row.get("canonical_metric") in PARENT | {WEIGHTED_SHARES}
             and (row.get("source_lineage") or {}).get("provider") in {"VCI", "KBS"}))


def latest_knowledge(clocks):
    return max(clocks, key=lambda value: datetime.fromisoformat(value.replace("Z", "+00:00")))


def prepare_rows(rows: Sequence[Mapping[str, Any]], verdict: Mapping[str, Any] | None) -> list[dict]:
    """Bridge retained semantic metadata, without filling absent provider facts.

    The pinned verdict proves only VCI balance-sheet units. Scope is transported
    only between facts in the exact same payload, statement and reporting period.
    Neither provider conventions nor a matching value can establish scope.
    """
    from stocklookup_core.financial.provider_financial_monetary_basis_verdict import EXPECTED_IDENTITY

    body = {k: v for k, v in (verdict or {}).items() if k not in {"artifact_identity", "artifact_sha256"}}
    digest = hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":"),
                                      ensure_ascii=False, allow_nan=False).encode()).hexdigest()
    valid = ((verdict or {}).get("artifact_identity") == EXPECTED_IDENTITY
             and (verdict or {}).get("artifact_sha256") == digest
             and EXPECTED_IDENTITY.endswith(":" + digest))
    contracts = ((verdict or {}).get("semantic_basis_registry") or {}).get("contracts") or {}
    scopes: dict[tuple, dict[str, list[dict]]] = {}

    # canonical_financial_facts.METRIC_REGISTRY defines this retained sum. The
    # old semantic projection kept its observation IDs but dropped composed
    # lineage. Reattach only the exact complete operand chain, never liabilities.
    repaired = []
    for original in rows:
        row = dict(original)
        src = row.get("source_lineage") or {}
        refs = set(src.get("source_observation_ids") or [])
        if (row.get("canonical_metric") == "total_interest_bearing_debt" and refs
                and row.get("source_status") == "provider_reported" and not row.get("source_conflicts")
                and set(row.get("missing_lineage_fields") or []) == {"provider", "source_sha256", "source_file"}
                and set(row.get("blocker_reason_codes") or []) == {"FINANCIAL_REVIEW_LINEAGE_INCOMPLETE"}):
            parts = []
            for field in sorted(DEBT_COMPONENTS):
                matches = [r for r in rows if r.get("canonical_metric") == field
                           and all(r.get(k) == row.get(k) for k in
                                   ("ticker", "statement_family", "native_period_label", "period_end", "statement_scope"))
                           and r.get("statement_family") == "balance_sheet"
                           and r.get("source_status") == "provider_reported" and r.get("lineage_complete") is True
                           and not r.get("blocker_reason_codes") and not r.get("source_conflicts")
                           and numeric(r.get("reported_value")) and r["reported_value"] >= 0
                           and (r.get("source_lineage") or {}).get("source_observation_ids")
                           and set(r["source_lineage"]["source_observation_ids"]) <= refs]
                if len(matches) == 1:
                    parts.append(matches[0])
            if len(parts) == 2:
                sources = [{k: r["source_lineage"].get(k) for k in ("provider", "source_sha256", "source_file")} for r in parts]
                part_refs = [set(r["source_lineage"]["source_observation_ids"]) for r in parts]
                times = [r.get("retrieval_or_observation_timestamp") for r in parts]
                if (sources[0] == sources[1] and all(basis.known(v) for v in sources[0].values())
                        and not part_refs[0] & part_refs[1] and part_refs[0] | part_refs[1] == refs
                        and sum(r["reported_value"] for r in parts) == row.get("reported_value")
                        and all(times) and len(set(times)) == 1
                        and all(r.get("timestamp_root_cause") is None and
                                (r.get("metadata_missing") or {}).get("timestamp") is False for r in parts)):
                    row.update(source_lineage={**src, **sources[0], "component_fact_refs": [r["source_lineage"] for r in parts]},
                               lineage_complete=True, missing_lineage_fields=[], blocker_reason_codes=[],
                               retrieval_or_observation_timestamp=times[0], timestamp_root_cause=None,
                               metadata_missing={**(row.get("metadata_missing") or {}), "timestamp": False},
                               derivation_evidence="RETAINED_TOTAL_DEBT_EQUALS_EXACT_SHORT_PLUS_LONG_BORROWING_OBSERVATIONS")
        repaired.append(row)
    rows = repaired

    def key(row):
        src = row.get("source_lineage") or {}
        return (row.get("ticker"), src.get("provider"), src.get("source_sha256"),
                src.get("source_file"), row.get("statement_family"), row.get("period_end"),
                row.get("native_period_label"))

    for row in rows:
        if (row.get("source_status") == "provider_reported" and row.get("lineage_complete") is True
                and not row.get("source_conflicts") and row.get("statement_scope") in {"consolidated", "standalone", "separate"}
                and all(key(row))):
            scopes.setdefault(key(row), {}).setdefault(row["statement_scope"], []).append(dict(row["source_lineage"]))
    result = []
    for original in rows:
        row = dict(original)
        lineage = row.get("source_lineage") or {}
        proofs = scopes.get(key(row), {})
        if not basis.known(row.get("statement_scope")) and len(proofs) == 1:
            row["statement_scope"] = next(iter(proofs))
            row["scope_evidence"] = {"method": "EXACT_PAYLOAD_STATEMENT_PERIOD_SCOPE_TRANSPORT",
                                      "source_fact_refs": proofs[row["statement_scope"]]}
        elif len(proofs) > 1:
            row["blocker_reason_codes"] = sorted(set(row.get("blocker_reason_codes") or []) | {"PROVIDER_SCOPE_CONFLICT"})
        contract = contracts.get(str(lineage.get("provider")) + ":" + str(row.get("statement_family"))) or {}
        if (valid and lineage.get("provider") == "VCI" and row.get("statement_family") == "balance_sheet"
                and contract.get("verdict") == "PROVIDER_ABSOLUTE_RESEARCH_QUALIFIED"
                and row.get("canonical_metric") in (contract.get("canonical_identity") or [])
                and not row.get("monetary_basis")):
            row["monetary_basis"] = basis.build_basis(
                currency=contract["currency"], scale=contract["scale"],
                multiplier_to_vnd=contract["multiplier_to_vnd"], normalized_unit=contract["normalized_unit"],
                basis_status=basis.RESEARCH_CONTRACT_QUALIFIED,
                basis_source=EXPECTED_IDENTITY + ":VCI:balance_sheet")
        if (not row.get("knowledge_available_at") and row.get("retrieval_or_observation_timestamp")
                and row.get("timestamp_root_cause") is None
                and (row.get("metadata_missing") or {}).get("timestamp") is False
                and row.get("lineage_complete") is True):
            row["knowledge_available_at"] = row["retrieval_or_observation_timestamp"]
            row["knowledge_time_basis"] = "RETAINED_ACQUISITION_RECORD"
        result.append(row)
    return result


def check_owner_surface_rights(
    rights: Mapping[str, Any],
    *,
    surface: str,
    repo_root: Path,
) -> tuple[bool, str | None]:
    """Require a verified grant naming the requested private surface."""
    from stocklookup_core.financial import vietstock_owner_snapshot_store as owner_store

    if surface == PUBLIC_SURFACE:
        return False, "PUBLIC_V_OWNER_VALUES_DENIED"
    if surface not in PRIVATE_SURFACES:
        return False, "UNKNOWN_DISTRIBUTION_SURFACE"
    try:
        grant = owner_store.verify_owner_rights(repo_root, rights=rights)
    except (OSError, ValueError):
        return False, "V_OWNER_RIGHTS_UNAUTHORIZED"
    surfaces = grant.get("surfaces") or {}
    if surfaces.get(surface) != "ALLOWED":
        return False, "V_OWNER_SURFACE_RIGHTS_DENIED"
    return True, None


def load_rights() -> Mapping[str, Any]:
    try:
        value = json.loads((Path(__file__).resolve().parents[2] /
                            "config/provider_research_valuation_rights.json").read_text(encoding="utf-8"))
        return value if value.get("schema") == RIGHTS_SCHEMA else {}
    except (OSError, ValueError, AttributeError):
        return {}


def numeric(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


_TZ_UTC7 = timezone(timedelta(hours=7))
_ANNUAL_LABEL_RE = re.compile(r"(?:FY)?\d{4}")


def rights_grant(row: Mapping[str, Any], rights: Mapping[str, Any],
                 surface: str = "LOCAL") -> tuple[str | None, str | None]:
    lineage = row.get("source_lineage") or {}
    provider = str(lineage.get("provider") or "")
    owner_finance = owner_finance_provider(provider)
    if rights.get("schema") != RIGHTS_SCHEMA:
        return None, RIGHTS_BLOCKED
    grants = rights.get("grants") or ()
    if not grants:
        return None, RIGHTS_BLOCKED
    metric = row.get("canonical_metric")
    source_sha = lineage.get("source_sha256")
    has_vietstock: bool | None = None
    for grant in grants:
        base_match = (grant.get("grant_id") == ALGOLAB_GRANT and grant.get("provider") == "Algolab") if provider == "AlgolabOwner" else (grant.get("provider") == provider)
        vs_match = owner_finance and grant.get("grant_id") == OWNER_GRANT
        if base_match == vs_match:
            matches = base_match
        else:
            if has_vietstock is None:
                has_vietstock = contains_vietstock(row)
            matches = vs_match if has_vietstock else base_match
        if (matches
                and ((grant.get("source_sha256") and grant.get("source_sha256") == source_sha)
                     or grant.get("source_scope") == "RETAINED_PROVIDER_SEMANTIC_FACTS")
                and metric in (grant.get("canonical_fields") or ())
                and grant.get("status") == "REVIEWED_ALLOWED"
                and grant.get("derived_research") is True
                and grant.get("grant_id") and grant.get("review_decision_id") and grant.get("terms_evidence_ref")
                and grant.get("retrieval_date") and grant.get("rights_verification")
                and grant.get("source") and grant.get("attribution")):
            permission = (grant.get("surfaces") or {}).get(surface)
            if permission == "STATUS_ONLY":
                return None, "PUBLIC_PROVIDER_DERIVED_NUMBERS_STATUS_ONLY"
            if permission != "ALLOWED" or surface not in PRIVATE_SURFACES:
                return None, RIGHTS_BLOCKED
            return str(grant["grant_id"]), None
    return None, RIGHTS_BLOCKED


def observed_by_cutoff(row, cutoff):
    if not cutoff or len(cutoff) <= 10:
        return True
    try:
        observed = datetime.fromisoformat(row["knowledge_available_at"].replace("Z", "+00:00"))
        limit = datetime.fromisoformat(cutoff.replace("Z", "+00:00"))
        if limit.utcoffset() is None:
            limit = limit.replace(tzinfo=timezone(timedelta(hours=7)))
        return observed <= limit
    except (ValueError, TypeError, KeyError):
        return False


def qualify(row: Mapping[str, Any], *, session: str | None, rights: Mapping[str, Any],
            surface: str = "LOCAL", maximum_quarter_lag: int = MAX_COMPLETED_QUARTER_LAG,
            weighted_shares: bool = False) -> tuple[dict | None, str | None]:
    if (row.get("canonical_metric") == "total_interest_bearing_debt"
            and row.get("lineage_complete") is not True
            and (row.get("source_lineage") or {}).get("source_observation_ids")):
        return None, "PROVIDER_DERIVED_COMPONENT_LINEAGE_UNRESOLVED"
    grant, reason = rights_grant(row, rights, surface)
    if reason:
        return None, reason
    lineage = row.get("source_lineage") or {}
    if (row.get("source_status") != "provider_reported" or row.get("lineage_complete") is not True
            or row.get("source_conflicts") or not numeric(row.get("reported_value"))
            or not basis.known(lineage.get("provider")) or not basis.known(lineage.get("source_file"))
            or not basis.known(lineage.get("source_sha256")) or not basis.known(lineage.get("fact_id"))):
        return None, "PROVIDER_FIELD_PROVENANCE_OR_VALUE_UNQUALIFIED"
    if row.get("blocker_reason_codes"):
        return None, "PROVIDER_FIELD_SEMANTIC_BLOCKED"
    if row.get("statement_scope") not in {"consolidated", "standalone", "separate"}:
        return None, "PROVIDER_STATEMENT_SCOPE_UNRESOLVED"
    monetary = row.get("monetary_basis") or {}
    multiplier = monetary.get("multiplier_to_vnd")
    if weighted_shares:
        if (row.get("canonical_metric") != WEIGHTED_SHARES or row.get("unit") != "shares"
                or row.get("share_basis") != "weighted_average_basic" or row["reported_value"] <= 0
                or not basis.known(row.get("share_adjustment_basis"))
                or row.get("basic_earnings_parent_profit_reconciled") is not True):
            return None, "WEIGHTED_AVERAGE_SHARES_UNAVAILABLE"
        multiplier = 1
    elif (monetary.get("basis_status") not in {basis.QUALIFIED, basis.RESEARCH_CONTRACT_QUALIFIED}
            or monetary.get("currency") != "VND" or monetary.get("normalized_unit") != "VND"
            or not basis.known(monetary.get("native_scale")) or not monetary.get("basis_source")
            or not numeric(multiplier) or multiplier <= 0):
        return None, "PROVIDER_MONETARY_BASIS_UNRESOLVED"
    semantics = {"STANDALONE_QUARTER": "SINGLE_QUARTER", "YTD_CUMULATIVE_INTERIM": "YEAR_TO_DATE"}.get(
        row.get("period_semantic_state"), row.get("period_semantic_state"))
    if semantics not in {"POINT_IN_TIME_BALANCE_SHEET", "SINGLE_QUARTER", "ANNUAL", "YEAR_TO_DATE", "TTM"}:
        return None, "PROVIDER_PERIOD_DURATION_UNRESOLVED"
    try:
        day = date.fromisoformat(session)
        end = date.fromisoformat(row["period_end"])
        # Require retained, timezone-aware observation; an export/file clock is not proof.
        observed = datetime.fromisoformat(row["knowledge_available_at"].replace("Z", "+00:00"))
        if observed.utcoffset() is None or (row.get("knowledge_time_basis") != "RETAINED_ACQUISITION_RECORD"
                and not (lineage.get("provider") in OWNER_PROVIDERS and row.get("source_class") in {"V-OWNER", "ALGOLAB-OWNER"}
                         and row.get("knowledge_time_basis") == "VENDOR_DATES_ONLY_NOT_PIT")):
            raise ValueError
        observed_day = observed.astimezone(_TZ_UTC7).date()
        if end > day or observed_day > day:
            return None, "PROVIDER_INPUT_AFTER_DECISION_SESSION"
        # Annual labels were accidentally sent to a quarter-only parser. Keep
        # quarter identity checks and support an explicitly dated annual period.
        label = str(row.get("native_period_label") or row.get("reporting_period") or "")
        end_quarter = f"{end.year}-Q{(end.month - 1) // 3 + 1}"
        if _ANNUAL_LABEL_RE.fullmatch(label) and (semantics == "ANNUAL" or
                (semantics == "POINT_IN_TIME_BALANCE_SHEET" and (end.month, end.day) == (12, 31))):
            if int(label.removeprefix("FY")) != end.year:
                return None, "PROVIDER_REPORTING_PERIOD_CONFLICT"
            label = end_quarter
        elif label != end_quarter:
            return None, "PROVIDER_REPORTING_PERIOD_CONFLICT"
        lag, _, blocker = completed_quarter_lag(label, session)
        if blocker or lag is None:
            return None, "PROVIDER_REPORTING_PERIOD_UNRESOLVED"
        if lag > maximum_quarter_lag:
            return None, "PROVIDER_FINANCIAL_PERIOD_STALE"
    except (KeyError, TypeError, ValueError):
        return None, "PROVIDER_FRESHNESS_OR_KNOWLEDGE_TIME_UNRESOLVED"
    if semantics != "POINT_IN_TIME_BALANCE_SHEET":
        try:
            start = date.fromisoformat(row["period_start"])
            days = (end - start).days + 1
            bounds = {"SINGLE_QUARTER": (80, 100), "ANNUAL": (350, 380), "TTM": (350, 380), "YEAR_TO_DATE": (80, 366)}
            if not bounds[semantics][0] <= days <= bounds[semantics][1]:
                return None, "PROVIDER_PERIOD_DURATION_CONFLICT"
        except (KeyError, TypeError, ValueError):
            return None, "PROVIDER_PERIOD_DURATION_UNRESOLVED"
        if semantics == "TTM" and not row.get("ttm_operand_provenance"):
            return None, "PROVIDER_TTM_OPERAND_PROVENANCE_MISSING"
    matched_grant = next(g for g in rights["grants"] if g["grant_id"] == grant)
    return {"value": row["reported_value"] * multiplier,
            "provider": lineage["provider"], "reporting_period": row.get("native_period_label") or row.get("reporting_period"),
            "period_start": row.get("period_start"), "period_end": row["period_end"], "period_semantics": semantics,
            "statement_scope": row["statement_scope"], "currency": "VND", "scale": "units",
            "freshness": {"period_age_days": (day - end).days, "observation_age_days": (day - observed_day).days,
                          "completed_quarter_lag": lag, "knowledge_available_at": observed.isoformat()},
            "source_fact_refs": [{**{k: lineage[k] for k in ("provider", "source_sha256", "fact_id")},
                                  **({"snapshot_identity": lineage["snapshot_identity"]} if lineage.get("snapshot_identity") else {}),
                                  "monetary_basis_source": monetary.get("basis_source"),
                                  **({"component_fact_refs": lineage["component_fact_refs"]} if lineage.get("component_fact_refs") else {}),
                                  **({"reported_metric_method": row["reported_metric_method"]} if row.get("reported_metric_method") else {}),
                                  "scope_evidence": row.get("scope_evidence") or "RETAINED_FACT_STATEMENT_SCOPE"}],
            "knowledge_clock": row.get("knowledge_time_basis"),
            "associate_income_treatment": row.get("associate_income_treatment"),
            "method": row.get("owner_derivation_method"),
            "reporting_vintages": row.get("reporting_vintages") or [{
                "reporting_period": row.get("native_period_label") or row.get("reporting_period"),
                "assurance": row.get("audit_or_review_status"), "report_date": row.get("report_date"),
                "knowledge_available_at": observed.isoformat(),
            }],
            "rights_grant_ids": [grant], "distribution_surface": surface,
            "rights_verification": matched_grant["rights_verification"],
            "attribution": matched_grant["attribution"]}, None


def derive_parent_ttm(rows: Sequence[Mapping[str, Any]], *, entity: str, session: str | None,
                      rights: Mapping[str, Any], surface: str = "LOCAL") -> tuple[dict | None, list[str]]:
    """Latest retained vintages, four exact calendar quarters, no annualization.

    Latest quarter uses the existing Current Research lag bound (4 session-quarter
    indices). Earlier operands may be 3 quarters older; they are not individually
    current denominators. Unknown/failing newer versions never reveal an older
    qualified value. Acquisition vintage is not a provider publication/PIT claim.
    """
    series: dict[tuple, dict[int, list[Mapping[str, Any]]]] = {}
    errors: set[str] = set()
    for row in rows:
        if row.get("canonical_metric") not in PARENT:
            continue
        label = re.fullmatch(r"(\d{4})-Q([1-4])", str(row.get("native_period_label") or ""))
        if not label:
            continue
        src = row.get("source_lineage") or {}
        key = (src.get("provider"), row.get("canonical_metric"))
        series.setdefault(key, {}).setdefault(int(label[1]) * 4 + int(label[2]) - 1, []).append(row)
    successes = []
    newest_index = max((max(periods) for periods in series.values()), default=None)
    if entity in FINANCIAL and entity not in SECTOR_PARENT_ITEMS:
        return None, ["PROVIDER_SECTOR_PARENT_PROFIT_LINE_UNMAPPED:" + entity]
    if entity in SECTOR_PARENT_ITEMS and not any(
            (r.get("source_lineage") or {}).get("raw_item_id") in SECTOR_PARENT_ITEMS[entity]
            for r in rows if r.get("canonical_metric") in PARENT):
        return None, ["PROVIDER_SECTOR_PARENT_PROFIT_LINE_UNMAPPED:" + entity]
    for key in sorted(series, key=str):
        periods = series[key]
        latest = max(periods)
        if latest != newest_index:
            continue
        selected: dict[int, tuple[Mapping[str, Any], dict]] = {}
        route_errors: set[str] = set()
        # Include preceding YTD operand if Q1 is outside the four-quarter window.
        oldest = latest - 3
        needs_previous = any(r.get("period_semantic_state") in {"YEAR_TO_DATE", "YTD_CUMULATIVE_INTERIM"}
                             for r in periods.get(oldest, [])) and oldest % 4 != 0
        for index in range(oldest - int(needs_previous), latest + 1):
            versions = periods.get(index, [])
            if not versions:
                continue
            clocks = []
            for row in versions:
                try:
                    clock = datetime.fromisoformat(row["knowledge_available_at"].replace("Z", "+00:00"))
                    if clock.utcoffset() is None or row.get("knowledge_time_basis") != "RETAINED_ACQUISITION_RECORD":
                        raise ValueError
                    clocks.append((clock, row))
                except (KeyError, TypeError, ValueError):
                    route_errors.add("PROVIDER_TTM_VINTAGE_UNRESOLVED")
            if len(clocks) != len(versions):
                continue
            clock = max(c for c, _ in clocks)
            newest = [r for c, r in clocks if c == clock]
            # Equal-vintage disagreement is unresolved. Check all semantics and
            # provenance, not just the amount, before picking a representative.
            def signature(r):
                return json.dumps({k: r.get(k) for k in (
                    "reported_value", "statement_scope", "monetary_basis", "period_start", "period_end",
                    "period_semantic_state", "canonical_metric", "statement_family", "lineage_complete",
                    "blocker_reason_codes", "source_conflicts", "source_lineage", "reported_cumulative_state",
                    "period_semantic_method", "period_semantic_evidence", "corporate_action_conflict",
                    "fiscal_year_change", "merger_or_demerger_comparability_unresolved")}, sort_keys=True)
            if len({signature(r) for r in newest}) != 1:
                route_errors.add("PROVIDER_TTM_RESTATEMENT_CONFLICT")
                continue
            row = newest[0]
            value, reason = qualify(row, session=session, rights=rights, surface=surface,
                                    maximum_quarter_lag=MAX_COMPLETED_QUARTER_LAG + 4)
            if reason:
                route_errors.add(reason)
            if entity in SECTOR_PARENT_ITEMS and (row.get("source_lineage") or {}).get("raw_item_id") not in SECTOR_PARENT_ITEMS[entity]:
                route_errors.add("PROVIDER_SECTOR_PARENT_PROFIT_LINE_UNMAPPED:" + entity)
            if row.get("statement_family") != "income_statement":
                route_errors.add("PROVIDER_TTM_PARENT_STATEMENT_IDENTITY_UNPROVEN")
            if any(row.get(k) for k in ("corporate_action_conflict", "fiscal_year_change",
                                       "merger_or_demerger_comparability_unresolved")):
                route_errors.add("PROVIDER_TTM_CORPORATE_ACTION_OR_PERIOD_COMPARABILITY_UNRESOLVED")
            if value is not None:
                selected[index] = row, value
        required = range(latest - 3, latest + 1)
        if any(i not in periods for i in required):
            route_errors.add("PROVIDER_TTM_QUARTER_GAP")
        label = f"{latest // 4}-Q{latest % 4 + 1}"
        try:
            lag, _, blocker = completed_quarter_lag(label, session)
            if blocker or lag is None:
                route_errors.add("PROVIDER_REPORTING_PERIOD_UNRESOLVED")
            elif lag > MAX_COMPLETED_QUARTER_LAG:
                route_errors.add("PROVIDER_FINANCIAL_PERIOD_STALE")
        except (TypeError, ValueError):
            route_errors.add("PROVIDER_REPORTING_PERIOD_UNRESOLVED")
        quarters = []
        for index in required:
            if index not in selected:
                continue
            row, value = selected[index]
            year, quarter = index // 4, index % 4 + 1
            start = date(year, quarter * 3 - 2, 1)
            end = date(year, quarter * 3, calendar.monthrange(year, quarter * 3)[1])
            part = dict(value)
            part["quarter_vintages"] = [{"quarter": f"{year}-Q{quarter}",
                "vintage": value["freshness"]["knowledge_available_at"],
                "vintage_basis": "RETAINED_ACQUISITION_RECORD", "source_fact_refs": value["source_fact_refs"]}]
            if value["period_semantics"] == "YEAR_TO_DATE":
                # Explicit cumulative state plus dated fiscal identity, not a Qn
                # label, proves YTD. Differencing uses matching current vintages.
                if (row.get("reported_cumulative_state") != "cumulative_ytd"
                        or not row.get("period_semantic_method") or not row.get("period_semantic_evidence")
                        or value["period_start"] != f"{year}-01-01"):
                    route_errors.add("PROVIDER_TTM_YTD_IDENTITY_UNPROVEN")
                    continue
                if quarter > 1:
                    previous = selected.get(index - 1)
                    if previous is None:
                        route_errors.add("PROVIDER_TTM_YTD_PREDECESSOR_UNAVAILABLE")
                        continue
                    prev_row, prev = previous
                    expected_end = (start - timedelta(days=1)).isoformat()
                    keys = ("provider", "statement_scope", "monetary_basis", "canonical_metric", "statement_family")
                    if (prev["period_semantics"] != "YEAR_TO_DATE" or prev["period_start"] != f"{year}-01-01"
                            or prev["period_end"] != expected_end
                            or prev_row.get("reported_cumulative_state") != "cumulative_ytd"
                            or not prev_row.get("period_semantic_method") or not prev_row.get("period_semantic_evidence")
                            or any(row.get(k) != prev_row.get(k) for k in keys)
                            or (row.get("source_lineage") or {}).get("raw_item_id") != (prev_row.get("source_lineage") or {}).get("raw_item_id")):
                        route_errors.add("PROVIDER_TTM_YTD_IDENTITY_UNPROVEN")
                        continue
                    # Different snapshots can revise an earlier YTD in between;
                    # exact payload linkage proves a compatible cumulative pair.
                    if any(row["source_lineage"].get(k) != prev_row["source_lineage"].get(k)
                           for k in ("source_file", "source_sha256")):
                        route_errors.add("PROVIDER_TTM_YTD_VINTAGE_MISMATCH")
                        continue
                    part["value"] -= prev["value"]
                    part["freshness"] = {**part["freshness"],
                        "knowledge_available_at": latest_knowledge([value["freshness"]["knowledge_available_at"],
                                                                    prev["freshness"]["knowledge_available_at"]]),
                        "observation_age_days": max(value["freshness"]["observation_age_days"],
                                                    prev["freshness"]["observation_age_days"])}
                    part["source_fact_refs"] = value["source_fact_refs"] + prev["source_fact_refs"]
                    part["reporting_vintages"] = value["reporting_vintages"] + prev["reporting_vintages"]
                    part["quarter_vintages"].append({"quarter": prev["reporting_period"],
                        "vintage": prev["freshness"]["knowledge_available_at"],
                        "vintage_basis": "RETAINED_ACQUISITION_RECORD", "role": "YTD_SUBTRACTION_OPERAND",
                        "source_fact_refs": prev["source_fact_refs"]})
                part.update(period_start=start.isoformat(), period_semantics="SINGLE_QUARTER")
            if (part["period_semantics"] != "SINGLE_QUARTER" or part["period_start"] != start.isoformat()
                    or part["period_end"] != end.isoformat()):
                route_errors.add("PROVIDER_TTM_STANDALONE_QUARTER_BOUNDS_UNPROVEN")
                continue
            quarters.append((row, part))
        if len(quarters) != 4:
            route_errors.add("PROVIDER_TTM_FOUR_QUALIFIED_STANDALONE_QUARTERS_REQUIRED")
        if len(quarters) == 4:
            keys = {json.dumps([r.get("statement_scope"), r.get("monetary_basis"),
                                r.get("canonical_metric"), (r.get("source_lineage") or {}).get("raw_item_id")],
                               sort_keys=True) for r, _ in quarters}
            if len(keys) != 1:
                route_errors.add("PROVIDER_TTM_SCOPE_BASIS_OR_PARENT_IDENTITY_MISMATCH")
        if route_errors:
            errors.update(route_errors)
            continue
        parts = [v for _, v in quarters]
        total = sum(v["value"] for v in parts)
        if not numeric(total):
            errors.add("PROVIDER_CALCULATION_NONFINITE")
            continue
        result = dict(parts[-1])
        result.update(value=total, period_start=parts[0]["period_start"], period_semantics="TTM",
            method=TTM_METHOD, quarters_used=[v["reporting_period"] for v in parts],
            quarter_vintages=[vintage for v in parts for vintage in v["quarter_vintages"]],
            reporting_vintages=[vintage for v in parts for vintage in v["reporting_vintages"]],
            restatement_resolution="LATEST_RETAINED_ACQUISITION_VINTAGE_PER_QUARTER",
            corporate_action_basis="TOTAL_PARENT_PROFIT_NO_PER_SHARE_BACK_ADJUSTMENT_CURRENT_SHARE_GATE_REQUIRED",
            source_fact_refs=[ref for v in parts for ref in v["source_fact_refs"]],
            rights_grant_ids=sorted({g for v in parts for g in v["rights_grant_ids"]}))
        result["freshness"] = {**result["freshness"],
            "maximum_latest_completed_quarter_lag": MAX_COMPLETED_QUARTER_LAG,
            "knowledge_available_at": latest_knowledge(v["freshness"]["knowledge_available_at"] for v in parts),
            "observation_age_days": max(v["freshness"]["observation_age_days"] for v in parts)}
        successes.append(result)
    if successes:
        newest = max(r["period_end"] for r in successes)
        matches = [r for r in successes if r["period_end"] == newest]
        if len({(r["value"], r["provider"], r["statement_scope"]) for r in matches}) == 1:
            return matches[0], []
        return None, ["PROVIDER_TTM_SOURCE_CONFLICT"]
    return None, sorted(errors or {"PROVIDER_TTM_FOUR_QUALIFIED_STANDALONE_QUARTERS_REQUIRED"})


def weighted_average_ttm(rows, ttm, *, session, rights, surface):
    """Day-weight quarter basic shares on one proven comparable share basis.

    Current shares and cumulative YTD share averages cannot supply this operand.
    Official EPS already produced upstream wins in apply(), as for every metric.
    """
    if ttm[0] is None:
        return None, sorted(set(ttm[1]) | {"WEIGHTED_AVERAGE_SHARES_UNAVAILABLE"})
    parent = ttm[0]
    parts, bases = [], set()
    if not parent.get("quarters_used"):
        return None, ["WEIGHTED_AVERAGE_SHARES_UNAVAILABLE"]
    for quarter in parent["quarters_used"]:
        pool = [r for r in rows if r.get("canonical_metric") == WEIGHTED_SHARES
                and r.get("native_period_label") == quarter]
        try:
            clocks = [datetime.fromisoformat(r["knowledge_available_at"].replace("Z", "+00:00")) for r in pool]
            if not clocks or any(c.utcoffset() is None for c in clocks):
                raise ValueError
            latest = max(clocks)
            newest = [r for r, c in zip(pool, clocks) if c == latest]
            if len({json.dumps(r, sort_keys=True) for r in newest}) != 1:
                raise ValueError
            row = newest[0]
            part, reason = qualify(row, session=session, rights=rights, surface=surface,
                                  maximum_quarter_lag=MAX_COMPLETED_QUARTER_LAG + 3, weighted_shares=True)
            year, q = map(int, quarter.split("-Q"))
            start = date(year, q * 3 - 2, 1)
            end = date(year, q * 3, calendar.monthrange(year, q * 3)[1])
            if (reason or part["period_semantics"] != "SINGLE_QUARTER"
                    or part["period_start"] != start.isoformat() or part["period_end"] != end.isoformat()
                    or part["provider"] != parent["provider"] or part["statement_scope"] != parent["statement_scope"]
                    or any(row.get(k) for k in ("corporate_action_conflict", "fiscal_year_change",
                                               "merger_or_demerger_comparability_unresolved"))):
                raise ValueError
            bases.add(row["share_adjustment_basis"])
            part["days"] = (end - start).days + 1
            parts.append(part)
        except (KeyError, TypeError, ValueError):
            return None, ["WEIGHTED_AVERAGE_SHARES_UNAVAILABLE"]
    if len(bases) != 1:
        return None, ["WEIGHTED_AVERAGE_SHARES_UNAVAILABLE"]
    result = dict(parent)
    result.update(value=sum(p["value"] * p["days"] for p in parts) / sum(p["days"] for p in parts),
                  source_fact_refs=[ref for p in parts for ref in p["source_fact_refs"]],
                  rights_grant_ids=sorted({g for p in parts for g in p["rights_grant_ids"]}),
                  weighted_average_share_evidence={"share_adjustment_basis": next(iter(bases)),
                      "method": "CALENDAR_DAY_WEIGHTED_QUARTER_BASIC_SHARES",
                      "quarters": [{"quarter": q, "value": p["value"], "days": p["days"],
                                    "knowledge_available_at": p["freshness"]["knowledge_available_at"]}
                                   for q, p in zip(parent["quarters_used"], parts)]})
    if not numeric(result["value"]) or result["value"] <= 0:
        return None, ["WEIGHTED_AVERAGE_SHARES_UNAVAILABLE"]
    result["freshness"] = {**result["freshness"],
        "knowledge_available_at": latest_knowledge(p["freshness"]["knowledge_available_at"] for p in parts),
        "observation_age_days": max(p["freshness"]["observation_age_days"] for p in parts)}
    return result, []


def resolve_ev_nci(pick):
    """Non-controlling interests for the EV bridge, as a (row, codes) part.

    Consolidated EBITDA and revenue include 100% of every subsidiary, so the EV
    numerator must carry the minority claim too. The claim is taken at book value
    (a BOOK_VALUE_APPROXIMATION of its market value), either as a printed NCI row or as
    total equity minus parent equity read from the SAME provider, scope and balance date.
    Never inferred from a single ambiguous equity row.
    """
    printed = pick({"non_controlling_interests"}, {"POINT_IN_TIME_BALANCE_SHEET"})
    if printed[0] is not None:
        return printed, "PRINTED_NCI_BOOK_VALUE"
    total, parent = pick({"total_equity"}, {"POINT_IN_TIME_BALANCE_SHEET"}), pick({"parent_equity"}, {"POINT_IN_TIME_BALANCE_SHEET"})
    if total[0] is None or parent[0] is None:
        return (None, ["EV_NCI_UNRESOLVED"]), "UNAVAILABLE"
    t, p = total[0], parent[0]
    if (t["provider"], t["statement_scope"], t["period_end"]) != (p["provider"], p["statement_scope"], p["period_end"]):
        return (None, ["EV_NCI_COMPONENT_PERIOD_SCOPE_MISMATCH"]), "UNAVAILABLE"
    nci = t["value"] - p["value"]
    if not numeric(nci) or nci < 0 or nci > t["value"]:
        return (None, ["EV_NCI_DERIVATION_COLLISION"]), "UNAVAILABLE"
    row = dict(t)
    row.update(value=nci,
               source_fact_refs=list(t["source_fact_refs"]) + list(p["source_fact_refs"]),
               rights_grant_ids=sorted(set(t["rights_grant_ids"]) | set(p["rights_grant_ids"])),
               freshness={**t["freshness"],
                          "period_age_days": max(t["freshness"]["period_age_days"], p["freshness"]["period_age_days"]),
                          "observation_age_days": max(t["freshness"]["observation_age_days"], p["freshness"]["observation_age_days"]),
                          "completed_quarter_lag": max(t["freshness"]["completed_quarter_lag"], p["freshness"]["completed_quarter_lag"]),
                          "knowledge_available_at": latest_knowledge([t["freshness"]["knowledge_available_at"], p["freshness"]["knowledge_available_at"]])})
    return (row, []), "DERIVED_TOTAL_MINUS_PARENT_EQUITY_BOOK_VALUE"


def resolve_associate_treatment(op):
    """Whether associate income sits inside the operating-profit denominator.

    INCLUDED: associates stay in EV (numerator and denominator agree). EXCLUDED: their book
    value must be deducted from EV. UNRESOLVED: no deduction is invented; the bridge reports
    the associates' book value as a sensitivity instead. Only an explicit retained flag decides.
    """
    flag = (op[0] or {}).get("associate_income_treatment") if op and op[0] else None
    return flag if flag in {"INCLUDED", "EXCLUDED"} else "UNRESOLVED"


def build_ev_bridge(ev, market_cap, cap_ok, debt, cash, nci, nci_basis, associates, treatment, deducted):
    """Ledger of every EV component, distinguishing qualified, approximated and unavailable parts."""
    def part(label, sign, row_codes, basis):
        row, codes = row_codes
        return {"component": label, "sign": sign, "value": None if row is None else row["value"],
                "status": basis if row is not None else "UNAVAILABLE",
                "blocker_reason_codes": [] if row is not None else sorted(set(codes)),
                "period_end": None if row is None else row["period_end"]}
    cap_part = {"component": "market_cap", "sign": "+", "value": market_cap.get("value") if cap_ok else None,
                "status": "QUALIFIED_INPUT" if cap_ok else "UNAVAILABLE",
                "blocker_reason_codes": [] if cap_ok else ["MARKET_CAP_MONETARY_BASIS_UNAVAILABLE"], "period_end": None}
    components = [cap_part,
                  part("interest_bearing_debt_incl_finance_leases", "+", debt, "QUALIFIED_INPUT"),
                  part("non_controlling_interests", "+", nci, "BOOK_VALUE_APPROXIMATION"),
                  part("cash_and_equivalents", "-", cash, "QUALIFIED_INPUT")]
    assoc = part("investments_in_associates", "-" if deducted else "0", associates, "BOOK_VALUE_APPROXIMATION")
    if not deducted:
        assoc["status"] = "NOT_DEDUCTED_" + treatment if associates[0] is not None else "UNAVAILABLE"
        assoc["sensitivity_if_deducted"] = None if associates[0] is None or ev["value"] is None else ev["value"] - associates[0]["value"]
        assoc["blocker_reason_codes"] = [] if associates[0] is not None else ["INVESTMENTS_IN_ASSOCIATES_NOT_RETAINED"]
    components.append(assoc)
    return {"components": components, "nci_basis": nci_basis, "associate_income_treatment": treatment,
            "debt_basis": "INTEREST_BEARING_BORROWINGS_INCLUDING_FINANCE_LEASES_NO_OPERATING_LEASE_LIABILITY",
            "non_operating_investments": "NOT_ADJUSTED_UNAVAILABLE",
            "consolidation_scope": "CONSOLIDATED_100_PERCENT_OF_SUBSIDIARIES"}


def evaluate(*, ticker: str, entity: str, session: str | None, rows: Sequence[Mapping[str, Any]],
             share: Mapping[str, Any], market_cap: Mapping[str, Any],
             rights: Mapping[str, Any], surface: str = "LOCAL",
             semantic_basis_verdict: Mapping[str, Any] | None = None,
             pe_ttm_evidence: dict | None = None) -> dict[str, dict]:
    """Compute only compatible fields; denied amounts never leave this boundary."""
    candidates = [r for r in rows if r.get("ticker") == ticker]
    if semantic_basis_verdict is not None:
        candidates = prepare_rows(candidates, semantic_basis_verdict)
    exclusions: dict[str, set[str]] = {}
    qualified: dict[str, list[dict]] = {}
    from stocklookup_core.financial.algolab_owner_snapshot import entity_form_conflict
    conflict = entity_form_conflict(
        [r for r in candidates if (r.get("source_lineage") or {}).get("provider") == "AlgolabOwner"], entity)
    for row in candidates:
        field = row.get("canonical_metric")
        if not field:
            continue
        if field == WEIGHTED_SHARES:
            continue
        lineage = row.get("source_lineage") or {}
        if conflict and lineage.get("provider") == "AlgolabOwner":
            exclusions.setdefault(field, set()).add("ALGOLAB_ENTITY_STATEMENT_FORM_CONFLICT")
            continue
        if field in PARENT and lineage.get("provider") == "AlgolabOwner" and entity in FINANCIAL:
            # VCB/EVF bank form reconciliation; securities parent = total PAT minus NCI.
            # Insurance uses its directly reported parent PAT line.
            expected = {"bank": ALGOLAB_PARENT_ITEM["BANK"], "finance_company": ALGOLAB_PARENT_ITEM["BANK"],
                        "securities": ALGOLAB_PARENT_ITEM["SECURITIES"],
                        "insurance": ALGOLAB_PARENT_ITEM["INSURANCE"]}.get(entity)
            if expected is None or lineage.get("raw_item_id") != expected:
                exclusions.setdefault(field, set()).add("PROVIDER_SECTOR_PARENT_PROFIT_LINE_UNMAPPED:" + entity)
                continue
        result, reason = qualify(row, session=session, rights=rights, surface=surface)
        if result is not None:
            qualified.setdefault(field, []).append(result)
        else:
            exclusions.setdefault(field, set()).add(reason)

    def pick(names, semantics=None):
        pool = [r for name in names for r in qualified.get(name, [])
                if semantics is None or r["period_semantics"] in semantics]
        if not pool:
            codes = sorted({code for name in names for code in exclusions.get(name, ())})
            if not any(r.get("canonical_metric") in names for r in candidates):
                codes.append("PROVIDER_FIELD_NOT_AVAILABLE:" + "/".join(sorted(names)))
            if semantics and not any(r.get("canonical_metric") in names and
                    {"STANDALONE_QUARTER": "SINGLE_QUARTER", "YTD_CUMULATIVE_INTERIM": "YEAR_TO_DATE"}.get(
                        r.get("period_semantic_state"), r.get("period_semantic_state")) in semantics for r in candidates):
                codes.append("PROVIDER_REQUIRED_PERIOD_NOT_AVAILABLE:" + "/".join(sorted(semantics)))
            return None, codes or ["PROVIDER_FIELD_NOT_AVAILABLE:" + "/".join(sorted(names))]
        latest = max(r["period_end"] for r in pool)
        matches = [r for r in pool if r["period_end"] == latest]
        if any(r["provider"] == "AlgolabOwner" and r["period_semantics"] == "TTM" for r in matches):
            matches = [r for r in matches if r["period_semantics"] == "TTM"]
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
    ttm = (pick(PARENT, {"TTM"}) if any((r.get("source_lineage") or {}).get("provider") in OWNER_PROVIDERS
                                     for r in candidates) else
           derive_parent_ttm(candidates, entity=entity, session=session, rights=rights, surface=surface))
    weighted = weighted_average_ttm(candidates, ttm, session=session, rights=rights, surface=surface)
    equity = pick({"parent_equity"}, {"POINT_IN_TIME_BALANCE_SHEET"})
    parent_equity = equity[0] is not None
    if not parent_equity:
        fallback = pick({"shareholders_equity", "total_equity"}, {"POINT_IN_TIME_BALANCE_SHEET"})
        # Algolab insurance total equity includes NCI, so it cannot replace missing parent equity.
        if not (entity == "insurance" and fallback[0] is not None and fallback[0]["provider"] == "AlgolabOwner"):
            equity = fallback
    revenue = pick({"revenue"}, {"ANNUAL", "TTM", "SINGLE_QUARTER", "YEAR_TO_DATE"})
    op = pick({"operating_profit"}, {"ANNUAL", "TTM", "SINGLE_QUARTER", "YEAR_TO_DATE"})
    da = pick({"depreciation_and_amortization"}, {"ANNUAL", "TTM", "SINGLE_QUARTER", "YEAR_TO_DATE"})
    # Negative expense signs cannot be silently treated as a positive add-back.
    if da[0] is not None and da[0]["value"] < 0:
        da = None, ["PROVIDER_D_AND_A_ADD_BACK_SIGN_UNRESOLVED"]
    debt = pick({"total_interest_bearing_debt", "borrowings_and_finance_leases"}, {"POINT_IN_TIME_BALANCE_SHEET"})
    cash = pick({"cash_and_cash_equivalents"}, {"POINT_IN_TIME_BALANCE_SHEET"})
    assets = pick({"total_assets"}, {"POINT_IN_TIME_BALANCE_SHEET"})
    ev_nci, ev_nci_basis = resolve_ev_nci(pick)
    associates = pick({"investments_in_associates"}, {"POINT_IN_TIME_BALANCE_SHEET"})
    associate_treatment = resolve_associate_treatment(op)
    share_ok = (share.get("research_proxy_eligible") or share.get("authoritative_current_market_cap_eligible")) and (
        (share.get("retained_evidence") or {}).get("unit") == "shares" and numeric(share.get("value")) and share["value"] > 0)
    cap_basis = market_cap.get("monetary_basis") or {}
    cap_ok = (market_cap.get("status") in {"READY", "RESEARCH_USABLE"} and numeric(market_cap.get("value")) and market_cap["value"] > 0
              and cap_basis.get("currency") == "VND" and cap_basis.get("basis_status") in {basis.QUALIFIED, basis.RESEARCH_CONTRACT_QUALIFIED}
              and cap_basis.get("multiplier_to_vnd") == 1)
    if market_cap.get("price_basis") == "LAST_TRADE_AS_OF":
        cap_ok = cap_ok and share_ok and market_cap.get("price_contract") == LAST_TRADE_CONTRACT
        cap_ok = cap_ok and type(market_cap.get("price_age_sessions")) is int and 1 <= market_cap["price_age_sessions"] <= 5
        cap_ok = cap_ok and bool(market_cap.get("event_window_identity") and market_cap.get("price_calendar"))
    result = {}

    def emit(name, parts, formula, calc, *, need_cap=False, need_shares=False, positive_denominator=False,
             period_from_denominator=False):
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
        if (need_cap and not cap_ok) or (need_shares and not share_ok):
            errors = errors + [
                str(code) for code in (share.get("blocked_reasons") or ())
                if str(code).startswith((
                    "REGISTRATION_INVALIDATED_BY_SHARE_EVENT:",
                    "SHARE_COUNT_UNPROVEN_EX_RIGHT_PRICE_GAP:",
                ))
            ]
        if name == "EPS_TTM_PROXY_CURRENT_SHARES":
            try:
                if date.fromisoformat(share["observation_date"]) > date.fromisoformat(session):
                    raise ValueError
            except (KeyError, TypeError, ValueError):
                errors = errors + ["PROVIDER_SHARE_BASIS_DATE_UNRESOLVED"]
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
                "calculation_basis": formula, "historical_pit_eligible": False, "is_actionable": False,
                "distribution_surface": surface}
        if status == "RESEARCH_USABLE":
            # A ratio's period is its flow denominator's period (EV is a point-in-time bridge).
            first = values[-1] if period_from_denominator else values[0]
            item.update({k: first[k] for k in ("provider", "reporting_period", "period_start", "period_end", "period_semantics", "freshness", "statement_scope")})
            item.update({k: first[k] for k in ("rights_verification", "attribution", "distribution_surface")})
            item["freshness"] = {
                "period_age_days": max(r["freshness"]["period_age_days"] for r in values),
                "observation_age_days": max(r["freshness"]["observation_age_days"] for r in values),
                "completed_quarter_lag": max(r["freshness"]["completed_quarter_lag"] for r in values),
                "knowledge_available_at": latest_knowledge(r["freshness"]["knowledge_available_at"] for r in values),
            }
            item.update({k: first[k] for k in TTM_FIELDS if k in first})
            if first.get("method") == TTM_METHOD:
                item["freshness"]["maximum_latest_completed_quarter_lag"] = MAX_COMPLETED_QUARTER_LAG
            item.update(period_basis=("TTM:" + "/".join(first["quarters_used"])) if first.get("quarters_used") else first["reporting_period"],
                        currency="VND" if name.startswith("EPS") or name in {"BVPS", "EBITDA", "EV"} else "ratio",
                        scale="units", formula=formula, labels=list(LABELS), limitations=list(LABELS),
                        share_basis_label="LAGGED_PROVIDER_SHARES" if str(share.get("authority", "")).startswith("provider_") else share.get("status"),
                        share_basis=share.get("authority"), share_basis_date=share.get("observation_date"),
                        source_fact_refs=[ref for r in values for ref in r["source_fact_refs"]],
                        rights_grant_ids=sorted({gid for r in values for gid in r["rights_grant_ids"]}))
            if first["provider"] in OWNER_PROVIDERS:
                owner_label = "PROVIDER_RESEARCH_V_OWNER" if first["provider"] == "VietstockOwner" else "PROVIDER_RESEARCH_ALGOLAB_OWNER"
                item["labels"].append(owner_label)
                item["limitations"].append(owner_label)
                item["knowledge_clock"] = "VENDOR_DATES_ONLY_NOT_PIT"
                if name == "P/E_TTM":
                    item["calculation_basis"] = item["formula"] = "current_market_cap / retained_TTM_parent_profit"
                if name == "EV":
                    item["labels"].append("BORROWINGS_INCLUDE_FINANCE_LEASES")
            if name.startswith("P/E"):
                item.update(earnings_attribution="PARENT_ATTRIBUTABLE", headline_pe_policy="OWNER_DECISION_D3_20261129",
                            display_label="P/E parent profit (" + first["reporting_period"] + "; PROVIDER_RESEARCH)")
            if name in {"P/B", "BVPS"} and parent_equity:
                item["equity_definition"] = "PARENT_EQUITY_EXCLUDES_NCI"
            if name in {"P/B", "BVPS"} and not parent_equity:
                item["equity_definition"] = "TOTAL_OWNERS_EQUITY_AS_REPORTED_INCLUDES_NCI_WHERE_PRESENT"
                item["labels"].append("NCI_NOT_DEDUCTED")
                item["limitations"].append("NCI_NOT_DEDUCTED")
            if any(ref.get("component_fact_refs") for r in values for ref in r["source_fact_refs"]):
                item["labels"].append("TOTAL_DEBT_RETAINED_COMPONENTS_RECONCILED")
        if (name.startswith("P/E") and errors == ["NONPOSITIVE_DENOMINATOR_NOT_MEANINGFUL"]
                and values and values[0]["provider"] in OWNER_PROVIDERS):
            item.update(status="PE_NOT_MEANINGFUL", provider=values[0]["provider"],
                        labels=[*LABELS, "PROVIDER_RESEARCH_V_OWNER" if values[0]["provider"] == "VietstockOwner" else "PROVIDER_RESEARCH_ALGOLAB_OWNER"],
                        knowledge_clock="VENDOR_DATES_ONLY_NOT_PIT", rights_grant_ids=values[0]["rights_grant_ids"])
        if need_cap or name in {"EV/EBITDA", "EV/Sales"}:
            label_last_trade(item, market_cap)
        if (share.get("screen_eligible") is False
                and (need_cap or need_shares or name in {"EV/EBITDA", "EV/Sales"})
                and item["status"] == "RESEARCH_USABLE"):
            observe_reasons = list(share.get("observe_only_reasons") or [])
            item["screen_eligible"] = False
            item["warnings"] = list(dict.fromkeys([*(item.get("warnings") or []), *observe_reasons]))
            item["limitations"] = list(dict.fromkeys([*(item.get("limitations") or []), *observe_reasons]))
        result[name] = item
        return item

    emit("P/E", [annual], "current_market_cap / reported_annual_parent_profit", lambda v: market_cap["value"] / v[0], need_cap=True, positive_denominator=True)
    pe_ttm = emit("P/E_TTM", [ttm], "current_market_cap / sum_4_standalone_quarter_parent_profit", lambda v: market_cap["value"] / v[0], need_cap=True, positive_denominator=True)
    pe_ttm["eps_basis"] = "EPS_TTM_PROXY_CURRENT_SHARES"
    if pe_ttm_evidence is not None and pe_ttm["status"] == "RESEARCH_USABLE":
        from stocklookup_core.valuation.current_valuation_denominator_integrity import PE_TTM_QUALITY_FIELDS
        parent = ttm[0]
        provider = parent["provider"]
        evidence_id = {"VietstockOwner": "D3_V_OWNER", "AlgolabOwner": "D3_ALGOLAB_OWNER"}.get(provider, "D3_" + provider)
        pe_ttm_evidence[evidence_id] = {
            "method": pe_ttm, "profit": {**parent, "earnings_line": "PARENT_ATTRIBUTABLE",
                "restatement_resolution": parent.get("restatement_resolution") or
                    ("VENDOR_CONFLICTS_BLOCKED_AT_IMPORT" if provider == "VietstockOwner" else None)},
            "quality_rows": {field: [part for part in qualified.get(field, ()) if part["provider"] == provider]
                             for field in PE_TTM_QUALITY_FIELDS},
            "weighted_average": weighted[0],
        }
    emit("P/E_REPORTED_PERIOD", [profit], "current_market_cap / reported_parent_profit_NOT_ANNUALIZED", lambda v: market_cap["value"] / v[0], need_cap=True, positive_denominator=True)
    emit("P/B", [equity], "current_market_cap / reported_equity", lambda v: market_cap["value"] / v[0], need_cap=True, positive_denominator=True)
    def revenue_basis(rev, default):
        """Name the revenue denominator by the period actually selected; only interim periods are unannualized."""
        semantics = rev[0]["period_semantics"] if rev[0] is not None else default
        return {"ANNUAL": "reported_annual_revenue", "TTM": "TTM_revenue"}.get(semantics, "reported_revenue_NOT_ANNUALIZED")

    for name, rev, default in (("P/S", pick({"revenue"}, {"ANNUAL"}), "ANNUAL"), ("P/S_TTM", pick({"revenue"}, {"TTM"}), "TTM"),
                               ("P/S_REPORTED_PERIOD", revenue, None)):
        ps = emit(name, [rev], "current_market_cap / " + revenue_basis(rev, default), lambda v: market_cap["value"] / v[0],
                  need_cap=True, positive_denominator=True)
        if ps["status"] == "RESEARCH_USABLE":
            ps["denominator_period_semantics"] = rev[0]["period_semantics"]
    emit("EPS", [profit], "reported_parent_profit / current_share_count_NOT_WEIGHTED_AVERAGE", lambda v: v[0] / share["value"], need_shares=True)
    proxy = emit("EPS_TTM_PROXY_CURRENT_SHARES", [ttm], "TTM_parent_profit / current_share_count_NOT_WEIGHTED_AVERAGE", lambda v: v[0] / share["value"], need_shares=True)
    proxy.update(eps_basis="EPS_TTM_PROXY_CURRENT_SHARES", display_label="earnings per current share proxy")
    wa = emit("EPS_TTM_WEIGHTED_AVG", [ttm, weighted], "TTM_parent_basic_earnings / day_weighted_quarter_basic_shares_VAS30", lambda v: v[0] / v[1], positive_denominator=True)
    wa.update(eps_basis="EPS_TTM_WEIGHTED_AVG", display_label="VAS 30 basic EPS TTM")
    if weighted[0] is None:
        wa["blocker_reason_codes"] = sorted(set(wa["blocker_reason_codes"]) | {"WEIGHTED_AVERAGE_SHARES_UNAVAILABLE"})
    if wa["status"] == "RESEARCH_USABLE":
        wa.update(share_basis="weighted_average_basic", share_basis_label="WEIGHTED_AVERAGE_BASIC",
                  share_basis_date=ttm[0]["period_end"], weighted_average_share_evidence=weighted[0]["weighted_average_share_evidence"])
    bvps = emit("BVPS", [equity], "reported_equity / current_share_count_NOT_COMMON_EQUITY_ADJUSTED", lambda v: v[0] / share["value"], need_shares=True)
    if bvps["status"] == "RESEARCH_USABLE":
        bvps["share_count_used"] = share["value"]
    ebitda = emit("EBITDA", [op, da], "reported_operating_profit + reported_D&A", lambda v: v[0] + v[1])
    deduct_associates = associate_treatment == "EXCLUDED"
    ev_parts = [debt, cash, ev_nci] + ([associates] if deduct_associates else [])
    ev_formula = ("current_market_cap + explicit_interest_bearing_debt_incl_finance_leases + non_controlling_interests_book - cash"
                  + (" - investments_in_associates_book" if deduct_associates else ""))
    ev = emit("EV", ev_parts, ev_formula,
              lambda v: market_cap["value"] + v[0] + v[2] - v[1] - (v[3] if deduct_associates else 0), need_cap=True)
    if ev["status"] != "NOT_APPLICABLE":  # a financial institution has no industrial EV bridge at all
        ev["ev_bridge"] = build_ev_bridge(ev, market_cap, cap_ok, debt, cash, ev_nci, ev_nci_basis,
                                          associates, associate_treatment, deduct_associates)
    if ev["status"] == "RESEARCH_USABLE":
        ev["labels"].append("EV_BRIDGE_INCLUDES_NON_CONTROLLING_INTERESTS_AT_BOOK_VALUE")
        ev["limitations"].append("NCI_AT_BOOK_VALUE_NOT_MARKET_VALUE")
        if associate_treatment == "UNRESOLVED":
            ev["labels"].append("ASSOCIATES_TREATMENT_UNRESOLVED")
            ev["limitations"].append("ASSOCIATES_TREATMENT_UNRESOLVED")
    def derived_input(item):
        return (item, []) if item["status"] == "RESEARCH_USABLE" else (None, item["blocker_reason_codes"])
    ev_ebitda = emit("EV/EBITDA", [derived_input(ev), derived_input(ebitda)], "research_EV / reported_operating_profit_plus_D&A",
                     lambda v: v[0] / v[1], positive_denominator=True, period_from_denominator=True)
    ev_sales = emit("EV/Sales", [derived_input(ev), revenue], "research_EV / " + revenue_basis(revenue, None),
                    lambda v: v[0] / v[1], positive_denominator=True, period_from_denominator=True)
    for ratio in (ev_ebitda, ev_sales):
        if ratio["status"] == "RESEARCH_USABLE":
            ratio["denominator_period_semantics"] = ratio["period_semantics"]
    emit("earnings_yield", [profit], "reported_parent_profit / current_market_cap_NOT_ANNUALIZED", lambda v: v[0] / market_cap["value"], need_cap=True)
    emit("ROE", [profit, equity], "reported_parent_profit / ending_equity_PROXY_NOT_ANNUALIZED", lambda v: v[0] / v[1], positive_denominator=True)
    emit("ROA", [profit, assets], "reported_parent_profit / ending_assets_PROXY_NOT_ANNUALIZED", lambda v: v[0] / v[1], positive_denominator=True)
    emit("earnings_yield_TTM", [ttm], "TTM_parent_profit / current_market_cap", lambda v: v[0] / market_cap["value"], need_cap=True)
    emit("ROE_TTM", [ttm, equity], "TTM_parent_profit / ending_equity_PROXY", lambda v: v[0] / v[1], positive_denominator=True)
    emit("ROA_TTM", [ttm, assets], "TTM_parent_profit / ending_assets_PROXY", lambda v: v[0] / v[1], positive_denominator=True)
    return result


def legacy_sector_ttm_na(name, existing, entity):
    """D3 now attempts sector parent TTM; old unimplemented N/A is input-blocked.

    Official/D2 qualified outcomes and industrial sector N/A remain unchanged.
    """
    return (name == "P/E_TTM" and entity in FINANCIAL and existing.get("status") == "NOT_APPLICABLE"
            and existing.get("blocker_reason_codes") == ["SECTOR_ENTITY_METHOD_NOT_SUPPORTED"]
            and not existing.get("tier") and not existing.get("evidence_tier"))


def apply(methods: dict, **kwargs) -> None:
    """Qualified official and D2 outcomes, including nonmeaningful earnings, win."""
    rows = kwargs.get("rows", ())
    legacy_rows = [r for r in rows if (r.get("source_lineage") or {}).get("provider") not in OWNER_PROVIDERS]
    candidates = evaluate(**{**kwargs, "rows": legacy_rows})
    for provider in ("AlgolabOwner", "VietstockOwner"):
        owner_rows = [r for r in rows if (r.get("source_lineage") or {}).get("provider") == provider]
        if owner_rows:
            for name, candidate in evaluate(**{**kwargs, "rows": owner_rows}).items():
                if candidate["status"] in {"RESEARCH_USABLE", "PE_NOT_MEANINGFUL"}:
                    candidates[name] = candidate
                elif (provider == "AlgolabOwner" and candidates[name]["status"] == "INPUT_BLOCKED"
                      and name in {"P/E_TTM", "EPS_TTM_PROXY_CURRENT_SHARES"}
                      and candidate["blocker_reason_codes"]
                      and set(candidate["blocker_reason_codes"]) <= {"MARKET_CAP_MONETARY_BASIS_UNAVAILABLE",
                          "PROVIDER_SHARE_BASIS_UNAVAILABLE", "PROVIDER_SHARE_BASIS_DATE_UNRESOLVED"}):
                    # Report the actual owner-route blocker instead of the empty legacy route.
                    candidates[name] = candidate
    # Compare already-qualified same-period TTM numerators without changing precedence.
    parent_by_provider = {}
    for row in rows:
        provider = (row.get("source_lineage") or {}).get("provider")
        if (provider in OWNER_PROVIDERS and row.get("ticker") == kwargs.get("ticker")
                and row.get("canonical_metric") in PARENT and row.get("period_semantic_state") == "TTM"):
            qualified, _ = qualify(row, session=kwargs.get("session"), rights=kwargs["rights"], surface=kwargs.get("surface", "LOCAL"))
            if qualified is not None:
                parent_by_provider[provider] = qualified
    if OWNER_PROVIDERS <= parent_by_provider.keys():
        v, a = (parent_by_provider[p] for p in ("VietstockOwner", "AlgolabOwner"))
        if v["period_end"] == a["period_end"] and v["statement_scope"] == a["statement_scope"] and v["value"]:
            relative = abs(a["value"] - v["value"]) / abs(v["value"])
            if candidates["P/E_TTM"].get("provider") == "VietstockOwner":
                candidates["P/E_TTM"]["algolab_cross_source_diagnostic"] = {
                    "relative_difference": relative, "warning": relative > 0.02,
                    "rights_grant_ids": [OWNER_GRANT, ALGOLAB_GRANT], "tier": TIER}
    for name, candidate in candidates.items():
        existing = methods.get(name) or {}
        sector_ttm = legacy_sector_ttm_na(name, existing, kwargs.get("entity"))
        if (candidate.get("provider") in OWNER_PROVIDERS and name in {"P/B", "BVPS"}
                and kwargs.get("entity") in FINANCIAL
                and existing.get("status") == "NOT_APPLICABLE" and not existing.get("tier")
                and existing.get("blocker_reason_codes") == ["SECTOR_ENTITY_METHOD_NOT_SUPPORTED"]):
            sector_ttm = True
        owner_supersedes = (candidate.get("provider") in OWNER_PROVIDERS
                            and existing.get("tier") == TIER and existing.get("provider") != "VietstockOwner")
        if existing.get("status") in {"READY", "RESEARCH_USABLE", "PE_NOT_MEANINGFUL", "NOT_APPLICABLE"} and not sector_ttm and not owner_supersedes:
            if (name == "P/E_TTM" and candidate.get("status") == "RESEARCH_USABLE"
                    and (kwargs.get("session") or "") >= "2026-12-02"):
                existing["basis_alternatives"] = [{k: candidate.get(k) for k in (
                    "method_id", "value", "tier", "provider", "period_start", "period_end",
                    "period_basis", "share_basis", "share_basis_date", "rights_grant_ids") }]
                existing["precedence_note"] = "TIER_PRECEDENCE_PRESERVED_COMPARE_WINDOWS_NO_NEW_WINNER"
            if (name == "P/B" and candidate.get("status") == "RESEARCH_USABLE"
                    and candidate.get("provider") == "VietstockOwner"
                    and candidate.get("equity_definition") == "PARENT_EQUITY_EXCLUDES_NCI"
                    and existing.get("equity_definition") != "PARENT_EQUITY_EXCLUDES_NCI"
                    and (kwargs.get("session") or "") >= PB_PARENT_EQUITY_ALTERNATIVE_FROM_SESSION):
                # L7: the kept headline P/B divides by total (NCI-inclusive) or unlabeled equity,
                # while BVPS/ROE use parent equity. Expose the parent-equity P/B as a basis
                # alternative; tier precedence and the headline value are unchanged.
                existing["basis_alternatives"] = [{k: candidate.get(k) for k in (
                    "method_id", "value", "tier", "provider", "reporting_period", "period_end",
                    "period_basis", "equity_definition", "calculation_basis", "share_basis",
                    "share_basis_date", "rights_grant_ids")}]
                existing["precedence_note"] = "TIER_PRECEDENCE_PRESERVED_PARENT_EQUITY_BASIS_ALTERNATIVE"
            continue
        if (kwargs.get("entity") in {"corporate", *FINANCIAL}
                and "ENTITY_CLASS_UNRESOLVED" in (existing.get("blocker_reason_codes") or [])):
            # The raw lane's narrower class is historical input, not the current
            # applicability supplied by the governed evaluated lane.
            existing = {**existing, "blocker_reason_codes": [c for c in existing["blocker_reason_codes"]
                                                           if c != "ENTITY_CLASS_UNRESOLVED"]}
            methods[name] = existing
        if not existing or name in NEW_METRICS or candidate["status"] in {"RESEARCH_USABLE", "PE_NOT_MEANINGFUL"} or sector_ttm:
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
            if kwargs.get("entity") in {"corporate", *FINANCIAL}:
                old.discard("ENTITY_CLASS_UNRESOLVED")
            methods[name] = {**existing, "status": candidate["status"], "applicability": candidate["applicability"],
                             "blocker_reason_codes": sorted(old | set(candidate["blocker_reason_codes"]))}
        elif kwargs.get("semantic_basis_verdict") is not None:
            methods[name] = {**existing, "blocker_reason_codes": sorted(
                set(existing.get("blocker_reason_codes") or []) | set(candidate["blocker_reason_codes"]))}


# The same projection is applied at production public builders and the publisher
# boundary, including legacy artifacts which predate D3 tier labels. Only status,
# freshness and check metadata survive a restricted valuation subtree: nested
# operands, peer statistics and formatted numerical comparisons are not safe.
VALUATION_KEYS = {"valuation", "valuation_context", "valuation_context_summary",
                  "valuation_summary", "absolute_research_context", "peer_relative_context",
                  "applicable_methods", "method_diagnostics", "research_metrics", "pe_basis",
                  "pb_basis", "current_state_relative_valuation", "relative_valuation",
                  "provider_series_growth", "provider_trajectory_context"}
METRIC_KEYS = {"market_cap", "P/B_CURRENT_RESEARCH", "P/E_TOTAL_INCLUDING_NCI",
               "P/E", "P/E_TTM", "P/E_REPORTED_PERIOD", "P/S", "P/S_TTM", "P/S_REPORTED_PERIOD",
               "P/B", "EV/EBITDA", "EV/Sales", *NEW_METRICS,
               "pe", "pb", "ps", "eps", "bvps", "ebitda", "enterprise_value", "ev_ebitda", "ev_sales"}
METRIC_KEYS |= {"pe_ttm", "ps_ttm", "pb_current_research", "pe_value", "pb_value", "ps_value", "roe", "roa",
                "earnings_yield", "ev", "market_cap_vnd", "pe_multiple", "pb_multiple", "ps_multiple",
                "ev_ebitda_multiple", "pe_supplementary", "peer_percentile", "peer_relative_drivers"}
STATUS_FIELDS = {"status", "applicability", "availability_state", "blocker_reason_codes",
                 "freshness", "freshness_status", "source_session", "reporting_period", "period_end",
                 "period_semantics", "period_basis", "tier", "provider", "labels", "limitations",
                 "rights_verification", "distribution_surface", "attribution", "method_id",
                 "relative_research_state", "raw_upstream_relative_research_state", "earnings_state",
                 "entity_class", "check_status", "source_status", "display_state", "peer_relative_state",
                 "statement_scope", "earnings_definition", "equity_definition", "knowledge_cutoff",
                 "denominator_authority", "peer_valuation_status", "method",
                 "share_observe_only_reasons"}


def _status_metadata(key: str, value: Any) -> bool:
    return (key in STATUS_FIELDS or isinstance(value, bool)
            or (key.endswith("_count") and isinstance(value, int))
            or (key.endswith(("_state", "_status")) and isinstance(value, str)))


def public_method(item: Mapping[str, Any], method_id: str = "", *, rights=None) -> dict:
    """Fail closed for legacy or D3 derived values, including official/price mixes."""
    rights = load_rights() if rights is None else rights
    ids = item.get("rights_grant_ids") or []
    if item.get("distribution_status") == "DENY" or item.get("provider") == "AlgolabOwner" or contains_vietstock(item) or any(
            g.get("grant_id") in ids and (g.get("surfaces") or {}).get(PUBLIC_SURFACE) == "DENY"
            for g in rights.get("grants") or []):
        # DENY is stricter than D3 STATUS_ONLY: no retained freshness/operand numbers.
        return {**unavailable_source(), "distribution_surface": PUBLIC_SURFACE,
                "distribution_status": "DENY", "value": None}
    provider = item.get("tier") == TIER
    official = not provider and (item.get("tier") == "QUALIFIED_OFFICIAL"
        or item.get("denominator_authority") == "QUALIFIED_OFFICIAL"
        or item.get("source") in {"OFFICIAL_QUALIFIED_EQUITY", "OFFICIAL_QUALIFIED_REPORTED_PERIOD"})
    price_dependent = method_id not in {"EPS", "BVPS", "EBITDA", "ROE", "ROA"}
    price = item.get("numerator_price_input") or item.get("price_input") or {}
    allowed_price = any(
        g.get("status") == "REVIEWED_ALLOWED" and g.get("provider") == price.get("provider")
        and price.get("source_sha256") and g.get("source_sha256") == price["source_sha256"]
        and g.get("terms_evidence_ref") and g.get("grant_id")
        and (g.get("surfaces") or {}).get(PUBLIC_SURFACE) == "ALLOWED"
        for g in rights.get("price_input_grants") or [])
    if official and (not price_dependent or allowed_price) and item.get("price_basis") != "LAST_TRADE_AS_OF":
        result = dict(item)
        # A different provider lane cannot inherit this method's public grant.
        result.pop("basis_alternatives", None)
        if isinstance(result.get("valuation_consistency"), Mapping):
            result["valuation_consistency"] = {k: result["valuation_consistency"][k]
                for k in ("status", "coherent_pair", "reason_codes") if k in result["valuation_consistency"]}
        return result
    reason = ("PUBLIC_PROVIDER_DERIVED_NUMBERS_STATUS_ONLY" if provider else
              "PUBLIC_PRICE_INPUT_DISTRIBUTION_RIGHTS_UNVERIFIED" if official else
              "PUBLIC_LEGACY_VALUATION_OR_PRICE_INPUT_RIGHTS_UNVERIFIED")
    import copy
    kept = {k: copy.deepcopy(v) for k, v in item.items() if _status_metadata(k, v)}
    kept.update(value=None, distribution_surface=PUBLIC_SURFACE,
                distribution_status="STATUS_ONLY", distribution_reason=reason)
    return kept


_ALGOLAB_MARKERS = frozenset({
    "AlgolabOwner", "D3_ALGOLAB_OWNER", ALGOLAB_GRANT, "PROVIDER_RESEARCH_ALGOLAB_OWNER",
    "algolab_cross_source_diagnostic", "ALGOLAB_NOT_SHARED",
})
_ALGOLAB_NON_STR_SCALARS = frozenset((int, float, bool, type(None)))


def contains_algolab(payload):
    t = type(payload)
    if t is str:
        return payload in _ALGOLAB_MARKERS
    if t in _ALGOLAB_NON_STR_SCALARS:
        return False
    if t is dict:
        for key, value in payload.items():
            if (key in _ALGOLAB_MARKERS) if type(key) is str else contains_algolab(key):
                return True
            vt = type(value)
            if (value in _ALGOLAB_MARKERS) if vt is str else (vt not in _ALGOLAB_NON_STR_SCALARS and contains_algolab(value)):
                return True
        return False
    if t is list or t is tuple:
        for value in payload:
            vt = type(value)
            if (value in _ALGOLAB_MARKERS) if vt is str else (vt not in _ALGOLAB_NON_STR_SCALARS and contains_algolab(value)):
                return True
        return False
    if isinstance(payload, Mapping):
        return any(contains_algolab(key) or contains_algolab(value) for key, value in payload.items())
    if isinstance(payload, (list, tuple)):
        return any(contains_algolab(value) for value in payload)
    return isinstance(payload, str) and payload in _ALGOLAB_MARKERS


def redact_algolab_handoff(payload):
    """Remove restricted methods, their numeric aliases and linked comparisons."""
    withheld = {"status": "UNAVAILABLE", "distribution_status": "STATUS_ONLY",
                "distribution_reason": RIGHTS_BLOCKED}
    if isinstance(payload, Mapping):
        # Compact valuation summaries contain scalar aliases beside their method bases.
        if ((any(key in payload for key in ("pe_multiple", "pb_multiple", "ps_multiple",
                                           "ev_ebitda_multiple", "left_percentile", "right_percentile"))
             and contains_algolab(payload))
                or any(contains_algolab(payload.get(key)) for key in
                       ("provider", "rights_grant_ids", "method_id", "evidence_id",
                        "source_fact_refs", "source_method", "labels"))
                or isinstance(payload.get("methods"), list) and contains_algolab(payload["methods"])):
            return withheld
        return {key: redact_algolab_handoff(value) for key, value in payload.items()
                if key not in {"algolab_cross_source_diagnostic", "D3_ALGOLAB_OWNER"}}
    if isinstance(payload, list):
        return [redact_algolab_handoff(value) for value in payload]
    return payload


_SCALAR_TYPES = (str, int, float, bool, type(None))
_LINEAGE_KEYS = frozenset({"input_artifacts", "output_artifacts", "source_artifacts", "source_artifact_identities"})
_LINEAGE_FIELDS = frozenset({"artifact_identity", "contract_version", "session", "freshness_state"})
_ALLOWED_SURFACES = PRIVATE_SURFACES | {PUBLIC_SURFACE}


def _is_mapping(value: Any) -> bool:
    t = type(value)
    return t is dict or (t is not list and t not in _SCALAR_TYPES and isinstance(value, Mapping))


def project_surface(payload: Any, surface: str = PUBLIC_SURFACE, *, rights=None,
                    _valuation: bool = False, _key: str = "") -> Any:
    """Pure public projection. Private artifacts retain numbers and provenance.

    Conservative legacy valuation containers have no distribution proof. Do not
    infer public price rights from official denominator qualification.
    """
    rights = load_rights() if rights is None else rights
    if surface not in _ALLOWED_SURFACES:
        raise ValueError("UNKNOWN_DISTRIBUTION_SURFACE")
    t = type(payload)
    if t in _SCALAR_TYPES:
        return payload if surface in PRIVATE_SURFACES else (
            None if (_valuation or _key in METRIC_KEYS) and _key not in STATUS_FIELDS else payload
        )
    is_map = t is dict or (t is not list and isinstance(payload, Mapping))
    if is_map and payload.get("contract_version") == "pe_ttm_basis_and_earnings_quality/v1":
        from stocklookup_core.valuation.current_valuation_denominator_integrity import project_pe_ttm_context
        return project_pe_ttm_context(payload, surface=surface, rights=rights)
    if is_map and payload.get("tier") == "AI_WEB_RESEARCH_UNVERIFIED" and surface == PUBLIC_SURFACE:
        return {"tier": "AI_WEB_RESEARCH_UNVERIFIED", "PUBLIC": "DENY",
                "status": "WITHHELD", "distribution_status": "STATUS_ONLY"}
    if surface in PRIVATE_SURFACES:
        if is_map:
            if surface == "PRIVATE_AI_HANDOFF" and (
                    payload.get("provider") == "AlgolabOwner"
                    or ALGOLAB_GRANT in (payload.get("rights_grant_ids") or [])):
                return {"status": "UNAVAILABLE", "distribution_status": "STATUS_ONLY",
                        "distribution_reason": RIGHTS_BLOCKED}
            result = {k: project_surface(v, surface, rights=rights) for k, v in payload.items()}
            if payload.get("tier") == TIER:
                registry = load_rights() if rights is None else rights
                grants = {g.get("grant_id"): g for g in registry.get("grants") or []}
                ids = payload.get("rights_grant_ids") or []
                if payload.get("value") is not None and (not ids or any(
                        grants.get(gid, {}).get("status") != "REVIEWED_ALLOWED"
                        or (grants.get(gid, {}).get("surfaces") or {}).get(surface) != "ALLOWED"
                        for gid in ids)):
                    result = {k: v for k, v in result.items() if k in STATUS_FIELDS}
                    result.update(value=None, distribution_status="STATUS_ONLY", distribution_reason=RIGHTS_BLOCKED)
                result["distribution_surface"] = surface
            return result
        if isinstance(payload, list):
            return [project_surface(v, surface, rights=rights) for v in payload]
        return payload
    if is_map:
        provider_tier = (payload.get("tier") == TIER or payload.get("authority_tier") == TIER
                         or payload.get("financial_authority_tier") == TIER)
        if _key in METRIC_KEYS or provider_tier or ("value" in payload and _valuation):
            return public_method(payload, _key or str(payload.get("method_id") or ""), rights=rights)
        result = {}
        all_values_mapping = True
        for key, value in payload.items():
            vt = type(value)
            v_is_map = vt is dict or (vt is not list and vt not in _SCALAR_TYPES and isinstance(value, Mapping))
            if _valuation and all_values_mapping and not v_is_map:
                all_values_mapping = False
            if key in _LINEAGE_KEYS and v_is_map:
                if all(type(ref) is str or ref is None or (
                        _is_mapping(ref) and "artifact_identity" in ref
                        and set(ref) <= _LINEAGE_FIELDS
                        and all(v is None or type(v) is str for v in ref.values()))
                       for ref in value.values()):
                    result[key] = copy.deepcopy(value)
                    continue
            if key == "display_metric_catalog":
                result[key] = copy.deepcopy(value)
                continue
            v_is_container = v_is_map or vt is list or (vt not in _SCALAR_TYPES and isinstance(value, list))
            restricted = (_valuation or key in VALUATION_KEYS or key in METRIC_KEYS
                          or (v_is_container and "valuation" in key.lower()))
            if _valuation and key == "display_note":
                result[key] = "Status only: public numeric distribution rights are unverified."
                continue
            if _valuation and _status_metadata(key, value):
                result[key] = copy.deepcopy(value)
                continue
            if _valuation and key not in STATUS_FIELDS and not key.endswith("_count") and not v_is_container:
                result[key] = None
            else:
                result[key] = project_surface(value, surface, rights=rights,
                                              _valuation=restricted, _key=key)
        if _valuation and not all_values_mapping:
            result.update(distribution_surface=surface, distribution_status="STATUS_ONLY",
                          distribution_reason="PUBLIC_VALUATION_INPUT_RIGHTS_UNVERIFIED")
        return result
    if isinstance(payload, list):
        return [project_surface(v, surface, rights=rights, _valuation=_valuation, _key=_key)
                for v in payload if not _valuation or _is_mapping(v)]
    return None if (_valuation or _key in METRIC_KEYS) and _key not in STATUS_FIELDS else payload
