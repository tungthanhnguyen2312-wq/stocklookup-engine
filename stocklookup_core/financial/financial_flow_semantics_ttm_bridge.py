"""Fail-closed flow-period normalization, TTM, and current-YTD bridge foundation.

This is an adapter over already-retained canonical facts.  It never alters a raw or
canonical fact, fetches data, or treats a quarter label as duration evidence.  It
records the exact source contract used for the narrow KBS income-statement case and
otherwise requires an explicit retained flow basis before making a subtraction.
"""
from __future__ import annotations

from collections import Counter, defaultdict
import hashlib
import json
import re
from pathlib import Path
from typing import Any, Callable, Iterable, Mapping, Sequence

from stocklookup_core.financial.financial_analysis_engine_v2 import sign_transition
from stocklookup_core.financial.market_wide_current_fundamental_research import (
    INCOME_STATEMENT_PERIOD_SEMANTICS_VERSION,
    KBS_KQKD_QUARTER_SEMANTICS,
)

CONTRACT_VERSION = "financial_flow_semantics_and_ttm_bridge/v2"
FLOW_BASES = ("STANDALONE_QUARTER", "CUMULATIVE_YTD", "FULL_YEAR", "UNKNOWN")
FLOW_METRICS = ("revenue", "profit_before_tax", "net_income", "operating_cash_flow", "depreciation_and_amortization")
#: Flows whose sign is profit versus loss: a positive base turning negative is PROFIT_TO_LOSS.
EARNINGS_FLOW_METRICS = frozenset({"profit_before_tax", "net_income"})
SUPPORTED_ENTITY_TYPES = frozenset({"corporate"})


def _canonical(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)


def content_identity(value: Mapping[str, Any]) -> dict[str, str]:
    payload = {key: item for key, item in value.items()
               if key not in {"artifact_sha256", "artifact_identity", "requested_at"}}
    digest = hashlib.sha256(_canonical(payload).encode("utf-8")).hexdigest()
    return {"artifact_sha256": digest, "artifact_identity": f"{CONTRACT_VERSION}:{digest}"}


def _period_key(value: Any) -> tuple[int, int] | None:
    text = str(value or "")
    try:
        year, quarter = text.split("-Q", 1)
        q = int(quarter)
        return (int(year), q) if q in {1, 2, 3, 4} else None
    except (ValueError, TypeError):
        return None


def _year(value: Any) -> int | None:
    key = _period_key(value)
    if key:
        return key[0]
    try:
        return int(str(value)[:4])
    except ValueError:
        return None


# Retained HPG audited FY2025 identity. Raw KBS heads stay immutable. This is not a
# market-wide quarter shift: only this ticker, provider, family, and label signature
# can receive a normalized period, and only when the column sum foots to the anchor.
HPG_KBS_FY2025_RAW_TO_NORMALIZED = {
    "2025-Q3": "2025-Q2",
    "2025-Q4": "2025-Q3",
    "2025-Q4_1": "2025-Q1",
    "2026-Q1": "2025-Q4",
}
HPG_KBS_FY2025_ANCHORS = {
    "net_income": {"fiscal_year": 2025, "value_vnd": 15_514_931_571_606, "max_residual_vnd": 10},
    "revenue": {"fiscal_year": 2025, "value_vnd": 156_116_094_618_482, "max_residual_vnd": 518},
}
SAME_FISCAL_PERIOD_COUNTED_TWICE = "SAME_FISCAL_PERIOD_COUNTED_TWICE"
KBS_PERIOD_ALIGNMENT_UNRECONCILED = "KBS_PERIOD_ALIGNMENT_UNRECONCILED"
#: A parseable KBS quarter label is provenance only. Period arithmetic needs a qualified fiscal period.
KBS_PERIOD_IDENTITY_UNVERIFIED = "KBS_PERIOD_IDENTITY_UNVERIFIED"
RAW_KBS_PERIOD_LABEL_RETAINED = "RAW_KBS_PERIOD_LABEL_RETAINED_NOT_PERIOD_PROOF"


# ---------------------------------------------------------------- ISO period-bound qualification
#: Reasons a KBS head cannot become a canonical quarter. A label is never period proof.
KBS_PERIOD_NOT_SINGLE_QUARTER = "KBS_PERIOD_NOT_SINGLE_QUARTER"
KBS_LABEL_BOUNDS_DISAGREE = "KBS_LABEL_BOUNDS_DISAGREE"
KBS_AMBIGUOUS_PERIOD_HEAD = "KBS_AMBIGUOUS_PERIOD_HEAD"
KBS_STATEMENT_SCOPE_UNKNOWN = "KBS_STATEMENT_SCOPE_UNKNOWN"
KBS_CURRENCY_NOT_VND = "KBS_CURRENCY_NOT_VND"
QUALIFIED = "QUALIFIED"
QUALIFIED_KBS_ISO_BOUNDS = "QUALIFIED_KBS_ISO_BOUNDS"
_COMPARABLE_SCOPES = frozenset({"CONSOLIDATED", "STANDALONE_PARENT"})


def iso_quarter_from_bounds(period_start: Any, period_end: Any) -> tuple[str | None, str | None]:
    """(``YYYY-Qn``, None) only for exact ISO bounds of one calendar quarter, else (None, reason).

    ``YYYYMM`` tokens, six/nine/twelve-month spans, partial months and spans that do not start
    on the first day of the quarter that holds ``period_end`` are refused.
    """
    import calendar
    from datetime import date
    texts = [str(v or "").strip() for v in (period_start, period_end)]
    if not all(re.fullmatch(r"\d{4}-\d{2}-\d{2}", t) for t in texts):
        return None, KBS_PERIOD_IDENTITY_UNVERIFIED
    try:
        start, end = (date.fromisoformat(t) for t in texts)
    except ValueError:
        return None, KBS_PERIOD_IDENTITY_UNVERIFIED
    quarter = (end.month - 1) // 3 + 1
    first_month = (quarter - 1) * 3 + 1
    last_day = calendar.monthrange(end.year, quarter * 3)[1]
    if (start != date(end.year, first_month, 1) or end != date(end.year, quarter * 3, last_day)):
        return None, KBS_PERIOD_NOT_SINGLE_QUARTER
    return f"{end.year}-Q{quarter}", None


def label_quarter(reporting_period: Any) -> str | None:
    match = re.fullmatch(r"(\d{4})-Q([1-4])(?:_\d+)?", str(reporting_period or ""))
    return f"{match.group(1)}-Q{match.group(2)}" if match else None


def head_period_qualification(row: Mapping[str, Any]) -> tuple[str | None, str]:
    """Single-head rule (spec section 3, steps 2-4, 9, 10): ISO bounds win over the label."""
    quarter, reason = iso_quarter_from_bounds(row.get("period_start"), row.get("period_end"))
    if quarter is None:
        return None, str(reason)
    labelled = label_quarter(row.get("reporting_period"))
    if labelled is not None and labelled != quarter:
        return None, KBS_LABEL_BOUNDS_DISAGREE
    if str(row.get("statement_scope") or "").upper() not in _COMPARABLE_SCOPES:
        return None, KBS_STATEMENT_SCOPE_UNKNOWN
    if str(row.get("currency") or "").upper() != "VND":
        return None, KBS_CURRENCY_NOT_VND
    return quarter, QUALIFIED


def ambiguous_heads(rows: Iterable[Mapping[str, Any]], group: Callable[[Mapping[str, Any]], Any]) -> set[int]:
    """Indexes of heads that share a label with different ISO bounds, or overlap another range.

    Identical ranges are not ambiguity here (value equality is decided by the fact layer).
    """
    from datetime import date
    rows = list(rows)
    flagged: set[int] = set()
    by_group: dict[Any, list[int]] = {}
    for index, row in enumerate(rows):
        by_group.setdefault(group(row), []).append(index)
    for members in by_group.values():
        bounds = {}
        for i in members:
            try:
                bounds[i] = (date.fromisoformat(str(rows[i].get("period_start"))),
                             date.fromisoformat(str(rows[i].get("period_end"))))
            except ValueError:
                continue
        labels: dict[str, set] = {}
        for i, b in bounds.items():
            labels.setdefault(str(rows[i].get("reporting_period")), set()).add(b)
        for i, b in bounds.items():
            if len(labels[str(rows[i].get("reporting_period"))]) > 1:
                flagged.add(i)
            for j, other in bounds.items():
                if i != j and other != b and b[0] <= other[1] and other[0] <= b[1]:
                    flagged.add(i)
    return flagged


def _fiscal_label(row: Mapping[str, Any]) -> str:
    return str(row.get("qualified_normalized_period") or row.get("reporting_period") or row.get("native_period_label") or "")


def qualify_proven_kbs_income_period(rows: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Copy rows. Attach a normalized period only for the proven HPG KBS income signature.

    ``reporting_period`` is never rewritten. Any other issuer, provider, or family is
    returned unchanged. A matching label set that does not foot to the audited anchor
    is fail-closed and cannot feed a TTM.
    """
    output = [dict(row) for row in rows]
    groups: dict[tuple, list[dict[str, Any]]] = defaultdict(list)
    for row in output:
        if (not row.get("ttm_blocker") and row.get("ticker") == "HPG" and row.get("provider") == "KBS"
                and row.get("statement_family") == "income_statement"
                and row.get("canonical_metric") in HPG_KBS_FY2025_ANCHORS):
            groups[(row.get("canonical_metric"), row.get("statement_scope"),
                    row.get("currency"), row.get("scale"))].append(row)
    for (metric, _scope, _currency, _scale), members in groups.items():
        labels = {str(row.get("reporting_period")) for row in members}
        anchor = HPG_KBS_FY2025_ANCHORS[str(metric)]
        if labels != set(HPG_KBS_FY2025_RAW_TO_NORMALIZED):
            continue
        by_label: dict[str, Any] = {}
        conflict = False
        for row in members:
            label = str(row.get("reporting_period"))
            value = row.get("value")
            if label in by_label and by_label[label] != value:
                conflict = True
            by_label[label] = value
        usable = all(isinstance(value, (int, float)) and not isinstance(value, bool) for value in by_label.values())
        residual = abs(sum(by_label.values()) - anchor["value_vnd"]) if usable and not conflict else None
        qualified = usable and not conflict and residual is not None and residual <= anchor["max_residual_vnd"]
        for row in members:
            raw = str(row.get("reporting_period"))
            row["reporting_period"] = raw
            if qualified:
                row["qualified_normalized_period"] = HPG_KBS_FY2025_RAW_TO_NORMALIZED[raw]
                row["period_normalization"] = "QUALIFIED_HPG_KBS_FY2025"
                row["normalization_evidence"] = {
                    "fiscal_year": anchor["fiscal_year"], "canonical_metric": metric,
                    "audited_value_vnd": anchor["value_vnd"], "residual_vnd": residual,
                    "raw_label_immutable": True, "market_wide_shift": False,
                }
            else:
                row["qualified_normalized_period"] = None
                row["period_normalization"] = "FAIL_CLOSED"
                row["ttm_blocker"] = KBS_PERIOD_ALIGNMENT_UNRECONCILED
                row["reconciliation_residual_vnd"] = residual
    return output


def qualify_kbs_income_from_retained_head(rows: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Copy rows. Attach a research quarter to KBS income facts only from exact ISO head bounds.

    Spec SOURCE_RECOVERY_SPEC_KBS_AND_FIVE section 3. Writes only ``qualified_normalized_period``
    and ``period_normalization`` (plus a closed ``canonical_period_qualification`` reason);
    ``reporting_period`` and values are never rewritten and ``flow_period_basis`` is never set.
    Equal duplicate heads keep one observation; conflicting duplicates fail the whole payload;
    a disagreement with the HPG FY2025 footing map fails both. Status stays provider research.
    """
    output = [dict(row) for row in rows]
    eligible = [i for i, row in enumerate(output)
                if row.get("provider") == "KBS" and row.get("statement_family") == "income_statement"
                and not row.get("ttm_blocker") and (row.get("period_start") or row.get("period_end"))]
    def payload(row):
        return (row.get("ticker"), row.get("source_sha256") or row.get("raw_response_sha256"))
    def group(row):
        return (*payload(row), str(row.get("statement_scope") or "").upper(),
                str(row.get("currency") or "").upper(), row.get("scale"), row.get("canonical_metric"))
    flagged = {eligible[k] for k in ambiguous_heads([output[i] for i in eligible], group)}
    qualified: dict[int, str] = {}
    for i in eligible:
        quarter, status = head_period_qualification(output[i])
        if i in flagged:
            quarter, status = None, KBS_AMBIGUOUS_PERIOD_HEAD
        output[i]["canonical_period_qualification"] = status
        if quarter is not None:
            qualified[i] = quarter
    # Same group + same ISO quarter: equal values keep the first head, unequal values gate the payload.
    slots: dict[tuple, list[int]] = defaultdict(list)
    for i, quarter in qualified.items():
        slots[(*group(output[i]), quarter)].append(i)
    conflicted, redundant = set(), set()
    for members in slots.values():
        if len({repr(output[i].get("value")) for i in members}) > 1:
            conflicted.add(payload(output[members[0]]))
        redundant.update(sorted(members, key=lambda i: (output[i].get("head_ordinal") or 0, i))[1:])
    for i in eligible:
        row = output[i]
        if payload(row) in conflicted:
            row["qualified_normalized_period"] = None
            row["ttm_blocker"] = KBS_PERIOD_ALIGNMENT_BLOCKER
            row["canonical_period_qualification"] = KBS_PERIOD_ALIGNMENT_BLOCKER
            continue
        if i not in qualified:
            continue
        if i in redundant:
            row["canonical_period_qualification"] = "EQUAL_RESTATEMENT_VARIANT_REDUNDANT"
            row["ttm_blocker"] = "EQUAL_RESTATEMENT_VARIANT_REDUNDANT"
            continue
        prior = row.get("qualified_normalized_period")
        if prior and row.get("period_normalization") == "QUALIFIED_HPG_KBS_FY2025" and prior != qualified[i]:
            row["qualified_normalized_period"] = None
            row["period_normalization"] = "FAIL_CLOSED"
            row["ttm_blocker"] = KBS_PERIOD_ALIGNMENT_UNRECONCILED
            row["canonical_period_qualification"] = KBS_PERIOD_ALIGNMENT_UNRECONCILED
            continue
        if prior:
            continue  # same quarter as the footed HPG map: keep that evidence
        row["qualified_normalized_period"] = qualified[i]
        row["period_normalization"] = QUALIFIED_KBS_ISO_BOUNDS
        row["canonical_period_qualification"] = QUALIFIED
    return output


def refuse_duplicate_fiscal_period(rows: Sequence[Mapping[str, Any]]) -> dict[str, Any] | None:
    """Block a TTM that would add one fiscal period twice. Return None when the rows are distinct."""
    seen: dict[str, str] = {}
    for row in rows:
        if row.get("ttm_blocker"):
            return {"status": "BLOCKED", "blocker": str(row["ttm_blocker"]), "value": None, "is_actionable": False}
        label = _fiscal_label(row)
        raw = str(row.get("reporting_period") or row.get("native_period_label") or "")
        if not label or label in seen:
            return {"status": "BLOCKED", "blocker": SAME_FISCAL_PERIOD_COUNTED_TWICE, "value": None,
                    "fiscal_period": label, "is_actionable": False}
        seen[label] = raw or label
    return None


KBS_PERIOD_ALIGNMENT_BLOCKER = "KBS_DUPLICATE_PERIOD_HEAD_ALIGNMENT_UNVERIFIED"
_DUPLICATE_HEAD_CONFLICT = "restated_period_column_disagrees"


def _kbs_income_payload(row: Mapping[str, Any]) -> tuple[str, str] | None:
    lineage = row.get("source_lineage") or {}
    if lineage.get("provider") != "KBS" or row.get("statement_family") != "income_statement":
        return None
    return str(row.get("ticker")), str(lineage.get("source_file") or lineage.get("source_sha256") or "")


def misaligned_kbs_income_payloads(rows: Sequence[Mapping[str, Any]]) -> set[tuple[str, str]]:
    """KBS quarterly income payloads whose period heads repeat.

    Retained official anchors (HPG audited FY2025 to the VND; NVL and PVD reviewed Q2/2026
    comparatives) show that once a KBS response repeats a period head, *every* column of
    that payload can carry another quarter's values, not only the duplicated one.
    """
    return {key for row in rows if (key := _kbs_income_payload(row))
            and any((c or {}).get("kind") == _DUPLICATE_HEAD_CONFLICT for c in row.get("source_conflicts") or [])}


def gate_kbs_period_alignment(rows: Sequence[Mapping[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Fail closed: standalone-quarter flows from a misaligned KBS payload lose duration.

    Values, provenance and the original semantic state are preserved on the row; only the
    duration claim is withdrawn so no margin, QoQ, YoY or TTM is built on a wrong period.
    """
    bad = misaligned_kbs_income_payloads(rows)
    gated, affected = [], Counter()
    for row in rows:
        key = _kbs_income_payload(row)
        if key in bad and KBS_PERIOD_ALIGNMENT_BLOCKER not in (row.get("blocker_reason_codes") or []):
            row = dict(row)
            row["period_alignment_gate"] = {"original_period_semantic_state": row.get("period_semantic_state"),
                                            "original_research_semantic_state": row.get("research_semantic_state"),
                                            "reason": KBS_PERIOD_ALIGNMENT_BLOCKER}
            if row.get("period_semantic_state") == "STANDALONE_QUARTER":
                row["period_semantic_state"] = "UNKNOWN_DURATION"
                affected[row.get("canonical_metric")] += 1
            row["research_semantic_state"] = "RESEARCH_SEMANTIC_BLOCKED_OR_BOUNDED"
            row["blocker_reason_codes"] = sorted(set(row.get("blocker_reason_codes") or []) | {KBS_PERIOD_ALIGNMENT_BLOCKER})
        gated.append(row)
    return gated, {"misaligned_payloads": len(bad), "misaligned_tickers": sorted({t for t, _ in bad}),
                   "gated_rows_by_metric": dict(sorted(affected.items())), "reason": KBS_PERIOD_ALIGNMENT_BLOCKER}


def flow_semantics(fact: Mapping[str, Any]) -> dict[str, Any]:
    """Classify one flow fact from retained explicit evidence only.

    `period_type` and a reporting label are copied for provenance but never independently
    decide duration.  Explicitly carried future metadata is accepted so the same contract
    can construct the prescribed YTD and full-year bridge without a redesign.
    """
    result = {
        "flow_period_basis": "UNKNOWN", "period_start": fact.get("period_start"),
        "period_end": fact.get("period_end"), "duration_months": fact.get("duration_months"),
        "statement_scope": fact.get("statement_scope"), "currency": fact.get("currency"),
        "scale": fact.get("scale"), "provider": fact.get("provider"),
        "source_sha256": fact.get("source_sha256"), "method": "NONE_SEMANTICS_UNRESOLVED",
        "evidence": "retained_canonical_fact_fields", "reason": "FLOW_PERIOD_BASIS_UNKNOWN",
    }
    if fact.get("ttm_blocker") == KBS_PERIOD_ALIGNMENT_BLOCKER:
        result["reason"] = KBS_PERIOD_ALIGNMENT_BLOCKER
        return result
    # VCI's retained Q label/yearReport/lengthReport fields do not establish a flow
    # duration.  Not even an incidental copied flow-basis field may bypass the separate
    # cash-flow resolver contract below.
    if fact.get("provider") == "VCI":
        if fact.get("canonical_metric") != "operating_cash_flow":
            result["reason"] = "VCI_PERIOD_DURATION_REMAINS_UNKNOWN"
            return result
        if not (fact.get("cumulative_state") == "period_only" and fact.get("period_start") and fact.get("period_end")):
            result["reason"] = "VCI_OPERATING_CASH_FLOW_RESOLVER_EVIDENCE_REQUIRED"
            return result
    explicit = str(fact.get("flow_period_basis") or "")
    # A KBS income fact may carry the endpoint's label-only STANDALONE_QUARTER claim (retention
    # sidecar). That claim is not period proof: only a qualified normalized period is.
    kbs_income = fact.get("provider") == "KBS" and fact.get("statement_family") == "income_statement"
    if kbs_income and not fact.get("qualified_normalized_period"):
        explicit = ""
    if explicit in FLOW_BASES and explicit != "UNKNOWN":
        result.update({"flow_period_basis": explicit, "method": "DIRECT_RETAINED_FLOW_METADATA",
                       "evidence": str(fact.get("flow_period_basis_evidence") or "retained_flow_period_basis"),
                       "reason": None})
        return result
    # Existing provider-owned endpoint contract, already used by the current fundamental
    # consumer.  It is limited to KBS KQKD termtype=2 and income-statement flows.
    if (fact.get("provider") == "KBS" and fact.get("statement_family") == "income_statement"
            and fact.get("ttm_blocker")):
        result["reason"] = str(fact["ttm_blocker"])
        return result
    # The raw KBS quarter label stays on the fact. It is not fiscal-period proof for QoQ,
    # YoY, TTM, margin trend, or earnings turnaround. A qualified normalized period is the
    # only label this path may treat as the fiscal quarter, and only for this issuer,
    # provider, family, scope, currency, and scale. No +1 or +3 offset is applied here.
    if fact.get("provider") == "KBS" and fact.get("statement_family") == "income_statement":
        qualified_key = _period_key(fact.get("qualified_normalized_period"))
        raw_key = _period_key(fact.get("reporting_period") or fact.get("native_period_label"))
        if raw_key and not qualified_key:
            result["reason"] = KBS_PERIOD_IDENTITY_UNVERIFIED
            result["evidence"] = RAW_KBS_PERIOD_LABEL_RETAINED
            return result
        if qualified_key:
            result.update({"flow_period_basis": "STANDALONE_QUARTER", "method": "DIRECT_KBS_KQKD_QUARTER",
                           "evidence": str(fact.get("period_normalization") or KBS_KQKD_QUARTER_SEMANTICS["evidence"]),
                           "reason": None, "duration_months": 3,
                           "semantic_contract_version": INCOME_STATEMENT_PERIOD_SEMANTICS_VERSION})
            return result
    # Cash-flow resolver evidence is intentionally narrower than a provider-wide claim.
    if (fact.get("canonical_metric") == "operating_cash_flow" and fact.get("cumulative_state") == "period_only"
            and fact.get("period_start") and fact.get("period_end")):
        result.update({"flow_period_basis": "STANDALONE_QUARTER", "method": "DIRECT_RETAINED_CASH_FLOW_RESOLVER",
                       "evidence": "retained_cash_flow_beginning_cash_basis_resolver", "reason": None})
    elif fact.get("cumulative_state") == "cumulative_ytd":
        result.update({"flow_period_basis": "CUMULATIVE_YTD", "method": "DIRECT_RETAINED_CUMULATIVE_STATE",
                       "evidence": "retained_canonical_cumulative_state", "reason": None})
    return result


def _usable(fact: Mapping[str, Any]) -> bool:
    return (fact.get("status") in {"provider_reported", "qualified", "partial"}
            and isinstance(fact.get("value"), (int, float)) and not isinstance(fact.get("value"), bool))


def _compatible(a: Mapping[str, Any], b: Mapping[str, Any]) -> bool:
    fields = ("ticker", "canonical_metric", "provider", "statement_scope", "currency", "scale")
    return all(a.get(field) == b.get(field) for field in fields)


def _same_representation(a: Mapping[str, Any], b: Mapping[str, Any]) -> bool:
    fields = ("ticker", "provider", "statement_scope", "currency", "scale")
    return all(a.get(field) == b.get(field) for field in fields)


def _combined_status(inputs: Sequence[Mapping[str, Any]]) -> Any:
    """The weakest source status among a quarter's operands: a quarter derived from a `partial`
    fact is itself partial, never relabelled as the stronger operand's status."""
    statuses = {item.get("status") for item in inputs}
    if len(statuses) == 1:
        return next(iter(statuses))
    return "partial" if "partial" in statuses else "provider_reported"


def _quarter_record(fact: Mapping[str, Any], semantic: Mapping[str, Any], value: float,
                    method: str, inputs: Sequence[Mapping[str, Any]], quarter_override: int | None = None) -> dict[str, Any]:
    qualified = _period_key(fact.get("qualified_normalized_period"))
    raw_key = _period_key(fact.get("reporting_period"))
    fiscal_year = qualified[0] if qualified and quarter_override is None else _year(fact.get("reporting_period"))
    quarter = quarter_override or (qualified[1] if qualified else (raw_key or (None, None))[1])
    record = {
        "ticker": fact.get("ticker"), "canonical_metric": fact.get("canonical_metric"),
        "reporting_period": fact.get("reporting_period"), "fiscal_year": fiscal_year,
        "quarter": quarter,
        "value": value, "provider": fact.get("provider"), "statement_scope": fact.get("statement_scope"),
        "statement_family": fact.get("statement_family"),
        "currency": fact.get("currency"), "scale": fact.get("scale"),
        "source_file": fact.get("source_file"), "source_sha256": fact.get("source_sha256"),
        "source_status": _combined_status(inputs),
        "flow_period_basis": "STANDALONE_QUARTER", "derivation_method": method,
        "derived": method != "DIRECT_STANDALONE_QUARTER", "operands": [item.get("fact_id") for item in inputs],
        "semantic_evidence": semantic.get("evidence"),
        "source_fact_ids": [item.get("fact_id") for item in inputs],
        "source_sha256s": sorted({str(item.get("source_sha256")) for item in inputs if item.get("source_sha256")}),
        "warnings": [], "evidence_tier": "OPERATIONAL_PROXY", "fitness_for_use": {
            "display_eligible": True, "research_eligible": True, "trend_eligible": True,
            "valuation_research_eligible": False, "authoritative_financial_eligible": False,
            "pit_backtest_eligible": False,
        }, "is_actionable": False,
    }
    if fact.get("qualified_normalized_period"):
        record["qualified_normalized_period"] = fact["qualified_normalized_period"]
        record["raw_reporting_period"] = fact.get("reporting_period")
        record["period_normalization"] = fact.get("period_normalization")
    return record


def standalone_quarters(facts: Sequence[Mapping[str, Any]]) -> tuple[list[dict[str, Any]], Counter]:
    """Return direct or subtraction-derived standalone quarters; never make Q labels proof."""
    facts = qualify_kbs_income_from_retained_head(qualify_proven_kbs_income_period(facts))
    candidates = [fact for fact in facts if fact.get("canonical_metric") in FLOW_METRICS and _usable(fact)]
    # A period label is never a representation key.  Keeping provider/scope/unit in
    # the key prevents a later provider row from overwriting an otherwise compatible
    # retained quarter.
    direct: dict[tuple[str, str, int, int, str, str, str, str], tuple[Mapping[str, Any], Mapping[str, Any]]] = {}
    ytd: dict[tuple[str, str, int, int, str, str, str, str], tuple[Mapping[str, Any], Mapping[str, Any]]] = {}
    full: dict[tuple[str, str, int, str, str, str, str], tuple[Mapping[str, Any], Mapping[str, Any]]] = {}
    blockers = Counter()
    for fact in candidates:
        period_for_key = fact.get("qualified_normalized_period") or fact.get("reporting_period")
        key = _period_key(period_for_key)
        semantic = flow_semantics(fact)
        if semantic["flow_period_basis"] == "UNKNOWN":
            blockers[semantic["reason"]] += 1
            continue
        year = _year(period_for_key)
        if semantic["flow_period_basis"] == "STANDALONE_QUARTER" and key:
            slot = (str(fact["ticker"]), str(fact["canonical_metric"]), key[0], key[1],
                    str(fact.get("provider")), str(fact.get("statement_scope")),
                    str(fact.get("currency")), str(fact.get("scale")))
            if slot in direct:
                blockers[SAME_FISCAL_PERIOD_COUNTED_TWICE] += 1
                direct[slot] = None  # type: ignore[assignment]
            else:
                direct[slot] = (fact, semantic)
        elif semantic["flow_period_basis"] == "CUMULATIVE_YTD" and key:
            ytd[(str(fact["ticker"]), str(fact["canonical_metric"]), key[0], key[1],
                 str(fact.get("provider")), str(fact.get("statement_scope")),
                 str(fact.get("currency")), str(fact.get("scale")))] = (fact, semantic)
        elif semantic["flow_period_basis"] == "FULL_YEAR" and year is not None:
            full[(str(fact["ticker"]), str(fact["canonical_metric"]), year,
                  str(fact.get("provider")), str(fact.get("statement_scope")),
                  str(fact.get("currency")), str(fact.get("scale")))] = (fact, semantic)
    output = []
    for _, item in sorted(direct.items()):
        if item is None:
            continue
        fact, semantic = item
        output.append(_quarter_record(fact, semantic, float(fact["value"]), "DIRECT_STANDALONE_QUARTER", [fact]))
    # Required deterministic transformations.  Exact comparability gates precede every subtraction.
    for (ticker, metric, year, quarter, provider, scope, currency, scale), (fact, semantic) in sorted(ytd.items()):
        if quarter == 1:
            output.append(_quarter_record(fact, semantic, float(fact["value"]), "Q1_YTD_AS_Q1_STANDALONE", [fact]))
            continue
        previous = ytd.get((ticker, metric, year, quarter - 1, provider, scope, currency, scale)) if quarter in {2, 3} else None
        prior = previous[0] if previous else None
        if prior is None or not _compatible(fact, prior):
            blockers["YTD_SUBTRACTION_INPUTS_INCOMPATIBLE_OR_MISSING"] += 1
            continue
        method = "Q2_YTD_MINUS_Q1_YTD" if quarter == 2 else "Q3_YTD_MINUS_H1_YTD"
        output.append(_quarter_record(fact, semantic, float(fact["value"]) - float(prior["value"]), method, [fact, prior]))
    for (ticker, metric, year, provider, scope, currency, scale), (annual, semantic) in sorted(full.items()):
        prior_ytd = ytd.get((ticker, metric, year, 3, provider, scope, currency, scale))
        if prior_ytd is None or not _compatible(annual, prior_ytd[0]):
            blockers["Q4_FULL_YEAR_MINUS_9M_YTD_INPUTS_INCOMPATIBLE_OR_MISSING"] += 1
            continue
        output.append(_quarter_record(annual, semantic, float(annual["value"]) - float(prior_ytd[0]["value"]),
                                      "Q4_FULL_YEAR_MINUS_9M_YTD", [annual, prior_ytd[0]], quarter_override=4))
    return sorted(output, key=lambda row: (row["ticker"], row["canonical_metric"], row["fiscal_year"], row["quarter"])), blockers


def _ttm(quarters: Sequence[Mapping[str, Any]]) -> dict[str, Any] | None:
    if len(quarters) < 4 or any(not isinstance(row, Mapping) for row in quarters):
        return None
    latest = sorted(quarters, key=lambda row: (row["fiscal_year"], row["quarter"]))[-4:]
    if refuse_duplicate_fiscal_period(latest):
        return None
    positions = [(row["fiscal_year"], row["quarter"]) for row in latest]
    expected = [(latest[0]["fiscal_year"] + (latest[0]["quarter"] - 1 + i) // 4,
                 (latest[0]["quarter"] - 1 + i) % 4 + 1) for i in range(4)]
    if positions != expected or any(not _compatible(latest[0], row) for row in latest[1:]):
        return None
    return {"ticker": latest[0]["ticker"], "canonical_metric": latest[0]["canonical_metric"],
            "value": sum(row["value"] for row in latest), "as_of_period": _fiscal_label(latest[-1]),
            "source_periods": [_fiscal_label(row) for row in latest],
            "source_raw_periods": [row.get("reporting_period") for row in latest],
            "provider": latest[0]["provider"],
            "statement_scope": latest[0]["statement_scope"], "currency": latest[0]["currency"], "scale": latest[0]["scale"],
            "method": "TTM_ROLLING_4_STANDALONE_QUARTERS", "evidence_tier": "OPERATIONAL_PROXY",
            "fitness_for_use": latest[0]["fitness_for_use"], "is_actionable": False}


def _representation(row: Mapping[str, Any]) -> tuple[str, str, str, str, str, str]:
    return (str(row.get("ticker")), str(row.get("canonical_metric")), str(row.get("provider")),
            str(row.get("statement_scope")), str(row.get("currency")), str(row.get("scale")))


def _series_by_representation(quarters: Sequence[Mapping[str, Any]]) -> dict[tuple[str, str, str, str, str, str], dict[str, Mapping[str, Any]]]:
    output: dict[tuple[str, str, str, str, str, str], dict[str, Mapping[str, Any]]] = defaultdict(dict)
    for row in quarters:
        output[_representation(row)][_fiscal_label(row)] = row
    return output


def _best_ttm(quarters: Sequence[Mapping[str, Any]]) -> dict[str, Any] | None:
    candidates = [_ttm(list(series.values())) for series in _series_by_representation(quarters).values()]
    concrete = [item for item in candidates if item is not None]
    return max(concrete, key=lambda item: (str(item["as_of_period"]), tuple(item["source_periods"])), default=None)


def _growth(feature: str, series: Mapping[str, Mapping[str, Any]], *, basis: str, earnings: bool = False) -> dict[str, Any]:
    current = series[max(series)] if series else None
    key = _period_key(_fiscal_label(current)) if current else None
    if not key:
        return {"status": "BLOCKED", "blocker": "MISSING_COMPATIBLE_STANDALONE_QUARTER_SERIES", "basis": basis}
    if basis == "QOQ":
        prior_key = (key[0] - 1, 4) if key[1] == 1 else (key[0], key[1] - 1)
        prior = series.get(f"{prior_key[0]}-Q{prior_key[1]}")
        missing = "MISSING_CONSECUTIVE_STANDALONE_QUARTER_INPUTS"
    elif basis == "SAME_QUARTER_YOY":
        prior = series.get(f"{key[0] - 1}-Q{key[1]}")
        missing = "MISSING_SAME_QUARTER_PRIOR_YEAR"
    else:
        return {"status": "BLOCKED", "blocker": "UNSUPPORTED_GROWTH_BASIS", "basis": basis}
    if not prior:
        return {"status": "BLOCKED", "blocker": missing, "basis": basis}
    old, new = float(prior["value"]), float(current["value"])
    result: dict[str, Any] = {"status": "AVAILABLE", "basis": basis,
                              "source_periods": [prior["reporting_period"], current["reporting_period"]],
                              "source_fact_ids": list(prior.get("source_fact_ids") or []) + list(current.get("source_fact_ids") or [])}
    _classify(result, old, new, earnings=earnings)
    return result


def _classify(result: dict[str, Any], old: float, new: float, *, earnings: bool) -> None:
    """A sign transition (engine vocabulary, never a growth rate) or an ordinary growth value."""
    transition = sign_transition(old, new, earnings=earnings)
    if transition:
        result["semantic_transition"] = transition
        result["warnings"] = ["GROWTH_BASE_NON_POSITIVE" if old <= 0 else "EARNINGS_SIGN_CHANGED_PROFIT_TO_LOSS"]
    else:
        result["value"] = new / old - 1


def _ttm_yoy(series: Mapping[str, Mapping[str, Any]], *, earnings: bool = False) -> dict[str, Any]:
    current_rows = list(series.values())
    current = _ttm(current_rows)
    if not current:
        return {"status": "BLOCKED", "blocker": "MISSING_CONSECUTIVE_STANDALONE_QUARTER_INPUTS", "basis": "TTM_YOY"}
    prior_rows: list[Mapping[str, Any]] = []
    for label in current["source_periods"]:
        year, quarter = _period_key(label) or (None, None)
        prior = series.get(f"{year - 1}-Q{quarter}") if year else None
        if not prior:
            return {"status": "BLOCKED", "blocker": "MISSING_PRIOR_YEAR_TTM_WINDOW", "basis": "TTM_YOY"}
        prior_rows.append(prior)
    old, new = sum(float(row["value"]) for row in prior_rows), float(current["value"])
    current_window = [series[label] for label in current["source_periods"]]
    result: dict[str, Any] = {"status": "AVAILABLE", "basis": "TTM_YOY",
                              "source_periods": [row["reporting_period"] for row in prior_rows] + current["source_periods"],
                              "source_fact_ids": [fact_id for row in prior_rows + current_window for fact_id in row.get("source_fact_ids") or []]}
    _classify(result, old, new, earnings=earnings)
    return result


def _best_growth(quarters: Sequence[Mapping[str, Any]], *, basis: str, earnings: bool = False) -> dict[str, Any]:
    candidates = [_growth("flow_growth", series, basis=basis, earnings=earnings) if basis != "TTM_YOY"
                  else _ttm_yoy(series, earnings=earnings)
                  for series in _series_by_representation(quarters).values()]
    available = [item for item in candidates if item["status"] == "AVAILABLE"]
    if available:
        return max(available, key=lambda item: tuple(item.get("source_periods") or []))
    blockers = Counter(str(item.get("blocker")) for item in candidates)
    return {"status": "BLOCKED", "blocker": next(iter(sorted(blockers)), "MISSING_COMPATIBLE_STANDALONE_QUARTER_SERIES"),
            "basis": basis}


def _turnaround_state(growth: Mapping[str, Mapping[str, Any]]) -> str:
    for basis in ("qoq", "same_quarter_yoy", "ttm_yoy"):
        transition = growth.get(basis, {}).get("semantic_transition")
        if transition:
            return str(transition)
    return "UNAVAILABLE"


def ytd_bridge_ttm(facts: Sequence[Mapping[str, Any]]) -> dict[str, dict[str, Any]]:
    """Apply CURRENT_YTD + PRIOR_FULL_YEAR - PRIOR_SAME_PERIOD_YTD when explicit.

    Labels merely align an already-proved flow basis; they never establish it.  The result
    therefore remains absent for today's retained VCI/KBS source shapes unless a fact itself
    carries cumulative-YTD/full-year semantics.
    """
    ytd: dict[tuple[str, str, int, int], tuple[Mapping[str, Any], Mapping[str, Any]]] = {}
    full: dict[tuple[str, str, int], tuple[Mapping[str, Any], Mapping[str, Any]]] = {}
    for fact in facts:
        if fact.get("canonical_metric") not in FLOW_METRICS or not _usable(fact):
            continue
        semantic = flow_semantics(fact)
        key = _period_key(fact.get("reporting_period"))
        if semantic["flow_period_basis"] == "CUMULATIVE_YTD" and key:
            ytd[(str(fact["ticker"]), str(fact["canonical_metric"]), key[0], key[1])] = (fact, semantic)
        elif semantic["flow_period_basis"] == "FULL_YEAR" and (year := _year(fact.get("reporting_period"))) is not None:
            full[(str(fact["ticker"]), str(fact["canonical_metric"]), year)] = (fact, semantic)
    result: dict[str, dict[str, Any]] = {}
    for (ticker, metric, year, quarter), (current, current_semantic) in sorted(ytd.items()):
        prior_ytd = ytd.get((ticker, metric, year - 1, quarter))
        prior_full = full.get((ticker, metric, year - 1))
        if prior_ytd is None or prior_full is None:
            continue
        operands = [current, prior_full[0], prior_ytd[0]]
        if not all(_compatible(current, operand) for operand in operands[1:]):
            continue
        result[metric] = {
            "ticker": ticker, "canonical_metric": metric,
            "value": float(current["value"]) + float(prior_full[0]["value"]) - float(prior_ytd[0]["value"]),
            "as_of_period": current.get("reporting_period"), "source_periods": [
                current.get("reporting_period"), prior_full[0].get("reporting_period"), prior_ytd[0].get("reporting_period")],
            "provider": current.get("provider"), "statement_scope": current.get("statement_scope"),
            "currency": current.get("currency"), "scale": current.get("scale"),
            "method": "TTM_YTD_BRIDGE", "operands": [item.get("fact_id") for item in operands],
            "semantic_evidence": [current_semantic.get("evidence"), prior_full[1].get("evidence"), prior_ytd[1].get("evidence")],
            "evidence_tier": "OPERATIONAL_PROXY", "fitness_for_use": {
                "display_eligible": True, "research_eligible": True, "trend_eligible": True,
                "valuation_research_eligible": False, "authoritative_financial_eligible": False,
                "pit_backtest_eligible": False}, "is_actionable": False,
        }
    return result


def _known(value: Any) -> str:
    return "KNOWN" if value not in {None, "", "unknown", "UNKNOWN"} else "UNKNOWN"


def _coverage_before_after(facts_by_ticker: Mapping[str, Sequence[Mapping[str, Any]]]) -> dict[str, Any]:
    before_basis, after_basis = Counter(), Counter()
    scope, currency, scale = Counter(), Counter(), Counter()
    retained_depth: Counter[int] = Counter()
    for facts in facts_by_ticker.values():
        periods: set[str] = set()
        for fact in facts:
            if fact.get("canonical_metric") not in FLOW_METRICS or not _usable(fact):
                continue
            periods.add(str(fact.get("reporting_period")))
            before_basis[str(fact.get("flow_period_basis") or "UNKNOWN")] += 1
            after_basis[flow_semantics(fact)["flow_period_basis"]] += 1
            scope[_known(fact.get("statement_scope"))] += 1
            currency[_known(fact.get("currency"))] += 1
            scale[_known(fact.get("scale"))] += 1
        retained_depth[len(periods)] += 1
    stable = lambda values: {"before": dict(sorted(values.items())), "after": dict(sorted(values.items()))}
    return {"flow_period_basis": {"before": dict(sorted(before_basis.items())), "after": dict(sorted(after_basis.items()))},
            "statement_scope": stable(scope), "currency": stable(currency), "scale": stable(scale),
            "retained_flow_period_depth_before": dict(sorted(retained_depth.items()))}


def qualified_flow_coverage(records: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    """Exact ticker/quarter coverage and explicit blockers for the V2 bridge output."""
    metrics = ("revenue", "profit_before_tax", "net_income", "operating_cash_flow")
    output: dict[str, Any] = {"before": {name: 0 for name in metrics}, "after": {}}
    blockers: Counter[str] = Counter()
    for metric in metrics:
        standalone = qoq = yoy = ttm = ttm_yoy = 0
        for record in records.values():
            rows = [row for row in record.get("standalone_quarters", []) if row.get("canonical_metric") == metric]
            standalone += len(rows)
            if rows:
                # One representative series is enough for a ticker coverage count.
                pass
            flow_growth = (record.get("growth") or {}).get(metric) or {}
            qoq += flow_growth.get("qoq", {}).get("status") == "AVAILABLE"
            yoy += flow_growth.get("same_quarter_yoy", {}).get("status") == "AVAILABLE"
            ttm_yoy += flow_growth.get("ttm_yoy", {}).get("status") == "AVAILABLE"
            ttm += metric in (record.get("ttm") or {})
            for value in flow_growth.values():
                if value.get("status") == "BLOCKED": blockers[str(value.get("blocker"))] += 1
            for code, count in (record.get("flow_blockers") or {}).items():
                blockers[str(code)] += int(count)
        output["after"][metric] = {"standalone_quarters": standalone, "qoq_ticker_count": qoq,
                                    "same_quarter_yoy_ticker_count": yoy, "ttm_ticker_count": ttm,
                                    "ttm_yoy_ticker_count": ttm_yoy}
    output["after"]["ttm_margin_ticker_count"] = sum(
        (record.get("derived_metrics") or {}).get("ttm_net_margin", {}).get("status") == "AVAILABLE"
        for record in records.values())
    output["after"]["ttm_pbt_margin_ticker_count"] = sum(
        (record.get("derived_metrics") or {}).get("ttm_pbt_margin", {}).get("status") == "AVAILABLE"
        for record in records.values())
    output["after"]["cfo_to_net_income_ttm_ticker_count"] = sum(
        (record.get("derived_metrics") or {}).get("ttm_cfo_to_net_income", {}).get("status") == "AVAILABLE"
        for record in records.values())
    output["after"]["turnaround_state_ticker_count"] = sum(
        (record.get("qualitative_states") or {}).get("earnings_turnaround_state") not in {None, "UNAVAILABLE"}
        for record in records.values())
    output["blockers_by_reason"] = dict(sorted(blockers.items()))
    return output


def facts_from_structured_semantic_rows(rows: Sequence[Mapping[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    """Adapt the retained full-universe semantic projection back into bridge inputs.

    This is deliberately a one-way adapter: it only admits provider-reported,
    lineage-complete, conflict-free records.  A VCI label, ``yearReport`` or
    ``lengthReport`` remains merely copied metadata and never receives a duration basis.
    The only cash-flow exception is the already-emitted independent resolver method.
    """
    rows, _ = gate_kbs_period_alignment(rows)
    output: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        ticker = str(row.get("ticker") or "").upper()
        metric = str(row.get("canonical_metric") or "")
        lineage = row.get("source_lineage") or {}
        if (not ticker or metric not in FLOW_METRICS or row.get("source_status") != "provider_reported"
                or row.get("lineage_complete") is not True or row.get("source_conflicts")
                or not _usable({"status": "provider_reported", "value": row.get("reported_value")})):
            continue
        unit = row.get("normalized_candidate_unit") or {}
        fact = {"ticker": ticker, "canonical_metric": metric, "provider": lineage.get("provider"),
                "statement_family": row.get("statement_family"), "reporting_period": row.get("native_period_label"),
                "period_type": row.get("native_period_type"), "period_start": row.get("period_start"),
                "period_end": row.get("period_end"), "value": row.get("reported_value"),
                "status": "provider_reported", "statement_scope": row.get("statement_scope"),
                "currency": unit.get("currency"), "scale": unit.get("scale"),
                "source_sha256": lineage.get("source_sha256"), "source_file": lineage.get("source_file"),
                "fact_id": lineage.get("fact_id"), "provider_report_metadata": dict(row.get("provider_report_metadata") or {})}
        if KBS_PERIOD_ALIGNMENT_BLOCKER in (row.get("blocker_reason_codes") or []):
            fact["ttm_blocker"] = KBS_PERIOD_ALIGNMENT_BLOCKER
        if metric == "operating_cash_flow" and row.get("period_semantic_method") == "retained_cash_flow_cumulative_state_resolver/v1":
            if row.get("period_semantic_state") == "STANDALONE_QUARTER":
                fact["cumulative_state"] = "period_only"
            elif row.get("period_semantic_state") == "YTD_CUMULATIVE_INTERIM":
                fact["cumulative_state"] = "cumulative_ytd"
        if row.get("qualified_normalized_period"):
            fact["qualified_normalized_period"] = row["qualified_normalized_period"]
            fact["period_normalization"] = row.get("period_normalization")
        output[ticker].append(fact)
    return dict(output)


def research_observations(facts: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Raw KBS values whose quarter label is not fiscal-period proof.

    The value, provider, scope, unit, and native label stay attached. They are not a
    standalone quarter and cannot feed growth, TTM, or earnings turnaround.
    """
    observations = []
    for fact in qualify_kbs_income_from_retained_head(qualify_proven_kbs_income_period(facts)):
        if not _usable(fact) or fact.get("canonical_metric") not in FLOW_METRICS:
            continue
        if flow_semantics(fact).get("reason") != KBS_PERIOD_IDENTITY_UNVERIFIED:
            continue
        observations.append({
            "ticker": fact.get("ticker"), "canonical_metric": fact.get("canonical_metric"),
            "provider": fact.get("provider"), "statement_family": fact.get("statement_family"),
            "statement_scope": fact.get("statement_scope"), "currency": fact.get("currency"),
            "scale": fact.get("scale"), "native_period_label": fact.get("reporting_period"),
            "value": fact.get("value"), "source_sha256": fact.get("source_sha256"),
            "source_file": fact.get("source_file"), "fact_id": fact.get("fact_id"),
            "warning": RAW_KBS_PERIOD_LABEL_RETAINED,
            "reason_code": KBS_PERIOD_IDENTITY_UNVERIFIED, "is_actionable": False,
        })
    return observations


def engine_rows_from_artifact(artifact: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Expose bridge-qualified quarters in the existing V2 row contract, without values from unqualified facts.

    Each row keeps its operands' own source status, statement family and retained payload
    provenance. The engine joins on semantic identity, never on ``source_file``, so the real file
    stays provenance; the adapter is named by ``lineage_method`` (FINANCIAL_V2_ANALYSIS_INPUT_
    INTEGRITY_V1: an adapter file name here split bridge quarters from raw quarters of the same
    statement, and a blanket ``provider_reported`` let `partial` operands past the engine gate).
    """
    rows: list[dict[str, Any]] = []
    for record in (artifact.get("records") or {}).values():
        for row in record.get("standalone_quarters", []):
            operands = [str(item) for item in row.get("source_fact_ids") or []]
            engine_row = {"ticker": row.get("ticker"), "canonical_metric": row.get("canonical_metric"),
                         "reported_value": row.get("value"), "native_period_label": row.get("reporting_period"),
                         "period_end": row.get("reporting_period"), "period_semantic_state": "STANDALONE_QUARTER",
                         "source_status": row.get("source_status"), "lineage_complete": True, "source_conflicts": [],
                         "statement_scope": row.get("statement_scope"), "statement_family": row.get("statement_family"),
                         "normalized_candidate_unit": {"currency": row.get("currency"), "scale": row.get("scale")},
                         "source_lineage": {"provider": row.get("provider"), "source_file": row.get("source_file"),
                                            "source_sha256": row.get("source_sha256") or (row.get("source_sha256s") or [None])[0],
                                            "fact_id": ":".join(operands) or None,
                                            "lineage_method": f"{CONTRACT_VERSION}:{row.get('derivation_method')}",
                                            "operand_fact_ids": operands},
                         "bridge_qualified": True}
            if row.get("qualified_normalized_period"):
                engine_row["qualified_normalized_period"] = row["qualified_normalized_period"]
            rows.append(engine_row)
        # Same-column ratios may still see the raw value. Growth, TTM, and trend code
        # refuse these rows because they carry no qualified fiscal period.
        for obs in record.get("research_observations") or []:
            source_file = obs.get("source_file") or "retained_kbs_income_payload"
            rows.append({
                "ticker": obs.get("ticker"), "canonical_metric": obs.get("canonical_metric"),
                "reported_value": obs.get("value"), "native_period_label": obs.get("native_period_label"),
                "period_end": obs.get("native_period_label"), "period_semantic_state": "STANDALONE_QUARTER",
                "source_status": "provider_reported", "lineage_complete": True, "source_conflicts": [],
                "statement_scope": obs.get("statement_scope"), "statement_family": obs.get("statement_family"),
                "normalized_candidate_unit": {"currency": obs.get("currency"), "scale": obs.get("scale")},
                "source_lineage": {
                    "provider": obs.get("provider"), "source_file": source_file,
                    "source_sha256": obs.get("source_sha256"), "fact_id": obs.get("fact_id"),
                    "lineage_method": RAW_KBS_PERIOD_LABEL_RETAINED,
                },
                "bridge_qualified": False,
            })
    return rows


def build_ticker_record(*, ticker: str, entity_type: str | None,
                        facts: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    if entity_type not in SUPPORTED_ENTITY_TYPES:
        return {"ticker": ticker, "entity_type": entity_type, "status": "BLOCKED", "blocker": "ENTITY_TYPE_NOT_SUPPORTED_THIS_MILESTONE",
                "standalone_quarters": [], "ttm": {}, "derived_metrics": {}, "is_actionable": False,
                "research_observations": research_observations(facts)}
    quarters, blockers = standalone_quarters(facts)
    observations = research_observations(facts)
    by_metric: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in quarters:
        by_metric[row["canonical_metric"]].append(row)
    ttm = {metric: value for metric, series in sorted(by_metric.items()) if (value := _best_ttm(series)) is not None}
    # This V2 output uses rolling exact standalone quarters only.  The retained explicit
    # YTD bridge remains callable for its historical contract but is not a current input.
    ytd_bridge: dict[str, dict[str, Any]] = {}
    growth = {metric: {
        "qoq": _best_growth(series, basis="QOQ", earnings=metric in EARNINGS_FLOW_METRICS),
        "same_quarter_yoy": _best_growth(series, basis="SAME_QUARTER_YOY", earnings=metric in EARNINGS_FLOW_METRICS),
        "ttm_yoy": _best_growth(series, basis="TTM_YOY", earnings=metric in EARNINGS_FLOW_METRICS),
    } for metric, series in sorted(by_metric.items())}
    derived: dict[str, Any] = {}
    revenue, pbt, income, cfo = ttm.get("revenue"), ttm.get("profit_before_tax"), ttm.get("net_income"), ttm.get("operating_cash_flow")
    if revenue and income and revenue["value"] != 0 and _same_representation(revenue, income):
        derived["ttm_net_margin"] = {"status": "AVAILABLE", "value": income["value"] / revenue["value"],
            "method": "TTM_NET_INCOME_DIVIDED_BY_TTM_REVENUE", "evidence_tier": "OPERATIONAL_PROXY", "is_actionable": False}
    else:
        derived["ttm_net_margin"] = {"status": "BLOCKED", "blocker": "TTM_REVENUE_AND_NET_INCOME_COMPATIBLE_PAIR_REQUIRED"}
    if revenue and pbt and revenue["value"] != 0 and _same_representation(revenue, pbt):
        derived["ttm_pbt_margin"] = {"status": "AVAILABLE", "value": pbt["value"] / revenue["value"],
            "method": "TTM_PROFIT_BEFORE_TAX_DIVIDED_BY_TTM_REVENUE", "evidence_tier": "OPERATIONAL_PROXY", "is_actionable": False}
    else:
        derived["ttm_pbt_margin"] = {"status": "BLOCKED", "blocker": "TTM_REVENUE_AND_PROFIT_BEFORE_TAX_COMPATIBLE_PAIR_REQUIRED"}
    if cfo and income and income["value"] != 0 and _same_representation(cfo, income):
        derived["ttm_cfo_to_net_income"] = {"status": "AVAILABLE", "value": cfo["value"] / income["value"],
            "method": "TTM_OPERATING_CASH_FLOW_DIVIDED_BY_TTM_NET_INCOME", "evidence_tier": "OPERATIONAL_PROXY", "is_actionable": False}
    else:
        derived["ttm_cfo_to_net_income"] = {"status": "BLOCKED", "blocker": "TTM_OPERATING_CASH_FLOW_AND_NET_INCOME_COMPATIBLE_PAIR_REQUIRED"}
    # Exact EBITDA is intentionally impossible until the canonical registry contains exact EBIT.
    derived["ttm_ebitda"] = {"status": "BLOCKED", "blocker": "EXACT_EBIT_IDENTITY_NOT_RETAINED;_EBIT_CONTEXT_PROXY_NOT_EBITDA"}
    return {"ticker": ticker, "entity_type": entity_type, "status": "AVAILABLE" if ttm else "BLOCKED",
            "blocker": None if ttm else "BLOCKED_INSUFFICIENT_COMPATIBLE_STANDALONE_QUARTERS",
            "standalone_quarters": quarters, "ttm": ttm, "ttm_ytd_bridge": ytd_bridge, "growth": growth, "derived_metrics": derived,
            "qualitative_states": {"earnings_turnaround_state": _turnaround_state(growth.get("net_income", {})),
                                   "cash_conversion_state": ("HEALTHY" if derived["ttm_cfo_to_net_income"].get("status") == "AVAILABLE" and derived["ttm_cfo_to_net_income"]["value"] > 0
                                                             else "WEAK" if derived["ttm_cfo_to_net_income"].get("status") == "AVAILABLE" else "UNAVAILABLE")},
            "flow_blockers": dict(sorted(blockers.items())), "research_observations": observations,
            "is_actionable": False}


def build_artifact(*, tickers: Sequence[str], facts_by_ticker: Mapping[str, Sequence[Mapping[str, Any]]],
                   entity_type_by_ticker: Mapping[str, str | None], requested_at: str) -> dict[str, Any]:
    names = sorted({str(ticker).upper() for ticker in tickers})
    records = {ticker: build_ticker_record(ticker=ticker, entity_type=entity_type_by_ticker.get(ticker),
                                            facts=facts_by_ticker.get(ticker, [])) for ticker in names}
    ttm_counts = Counter(metric for record in records.values() for metric in record["ttm"])
    bridge_counts = Counter(metric for record in records.values() for metric in record.get("ttm_ytd_bridge", {}))
    derived_counts = Counter(metric for record in records.values()
                             for metric, value in record["derived_metrics"].items() if value.get("status") == "AVAILABLE")
    standalone_depth = Counter(len({row["reporting_period"] for row in record.get("standalone_quarters", [])})
                              for record in records.values())
    lookback_8q = Counter()
    for record in records.values():
        by_metric: dict[str, set[str]] = defaultdict(set)
        for row in record.get("standalone_quarters", []):
            by_metric[row["canonical_metric"]].add(str(row["reporting_period"]))
        for metric, periods in by_metric.items():
            if len(periods) >= 8:
                lookback_8q[metric] += 1
    artifact = {"schema_version": "2.0.0", "contract_version": CONTRACT_VERSION,
        "milestone": "QUALIFIED_STANDALONE_TTM_AND_GROWTH_ENGINE_SCALEOUT_V1", "requested_at": requested_at,
        "records": records,
        "coverage": {"denominator": len(names), "terminal_count": len(records), "residual": len(names) - len(records),
            "ttm_rolling_4q_by_metric": dict(sorted(ttm_counts.items())), "ttm_ytd_bridge_by_metric": dict(sorted(bridge_counts.items())),
            "derived_metrics": dict(sorted(derived_counts.items())), "semantic_coverage": _coverage_before_after(facts_by_ticker),
            "standalone_period_depth_after": dict(sorted(standalone_depth.items())),
            "lookback_8q_or_more_by_metric": dict(sorted(lookback_8q.items())),
            "both_revenue_and_net_income_ttm": sum(
                "revenue" in record["ttm"] and "net_income" in record["ttm"] for record in records.values()),
            "qualified_flow_before_after": qualified_flow_coverage(records),
            "terminal_blockers": dict(sorted(Counter(record.get("blocker") or "AVAILABLE" for record in records.values()).items())),
            "flow_basis_evidence": "KBS_KQKD direct standalone quarter; retained cash-flow resolver; otherwise unknown"},
        "valuation_context": {"status": "BLOCKED", "reason": "CURRENCY_SCALE_DENOMINATOR_SEMANTICS_INSUFFICIENT",
                              "labels_supported": ["TTM", "LFY", "ANNUALIZED_RUN_RATE"], "rankings_promoted": False,
                              "coverage": {"pe_ttm": 0, "ps_ttm": 0, "ev_sales_ttm": 0, "ev_ebitda_ttm": 0,
                                           "pe_lfy": 0, "ps_lfy": 0, "ev_sales_lfy": 0, "ev_ebitda_lfy": 0,
                                           "lfy_revenue": 0, "lfy_earnings": 0,
                                           "annualized_run_rate_research_proxy": 0,
                                           "ebitda_exact": 0, "ebit_context_proxy": 0}},
        "authority_boundary": {"authoritative_evidence_promoted": False, "authoritative_issuer_count_before": 13,
            "authoritative_issuer_count_after": 13, "no_value_ranking_target_recommendation_sizing_probability_pit": True,
            "network_used": False, "new_provider": False, "is_actionable": False}}
    artifact.update(content_identity(artifact))
    return artifact
