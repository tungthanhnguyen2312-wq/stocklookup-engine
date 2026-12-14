"""Structured utilization of official audit-adjustment, delisting, and Value Trap evidence.

Private retrospective research only (NOT PIT, NOT investment advice, NO predictive score).
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path

AUDIT_ADJ_SCHEMA = "historical_audit_adjustment_evidence/v1"
AUDIT_ADJ_SOURCE_TIER = "OFFICIAL_PRIMARY_FS_AUDIT_ADJUSTMENT_EVIDENCE"
DELIST_SCHEMA = "historical_delisting_taxonomy/v1"
DELIST_SOURCE_TIER = "OFFICIAL_EXCHANGE_DELISTING_DECISIONS"
VALUE_TRAP_SCHEMA = "value_trap_research_diagnostics/v1"

CORE_HOLDINGS_PRIORITY = ("HPG", "SSI", "PAN", "POW", "EVF")
RESEARCH_LABELS = [
    "PRIVATE_RETROSPECTIVE_RESEARCH",
    "LATEST_RESTATED_NOT_PIT",
    "NON_REPRESENTATIVE_SAMPLE",
    "NOT_INVESTMENT_ADVICE",
]


def sha256_file(path: Path) -> str:
    """Return hex SHA-256 digest of a file."""
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _parse_int_or_status(raw: str | None) -> tuple[int | None, str]:
    """Parse exact integer VND or return (None, status_label)."""
    text = (raw or "").strip()
    if not text:
        return None, "MISSING"
    if text.upper() == "NOT_PRINTED":
        return None, "NOT_PRINTED"
    try:
        val = Decimal(text)
    except InvalidOperation:
        return None, f"UNPARSABLE:{text}"
    return int(val), "EXACT"


def _parse_decimal_or_none(raw: str | None) -> float | None:
    text = (raw or "").strip()
    if not text:
        return None
    try:
        return float(Decimal(text))
    except InvalidOperation:
        return None


def _clean_str(raw: str | None) -> str | None:
    text = (raw or "").strip()
    return text or None


def _check_parent_nci_reconciliation(
    scope: str,
    total_val: int | None,
    parent_val: int | None,
    nci_val: int | None,
    total_status: str,
    parent_status: str,
    nci_status: str,
) -> str:
    if scope == "SEPARATE":
        return "NOT_APPLICABLE_SEPARATE"
    if parent_status == "NOT_PRINTED" or nci_status == "NOT_PRINTED":
        return "NOT_PRINTED"
    if total_val is None or parent_val is None or nci_val is None:
        return "PARTIAL_MISSING"
    if parent_val + nci_val == total_val:
        return "MATCH"
    # Allow 1 VND rounding tolerance in printed consolidated statements
    if abs((parent_val + nci_val) - total_val) <= 1:
        return "MATCH_ROUNDING_1VND"
    return "MISMATCH"


def _classify_discrepancy(row: dict, is_regulatory: bool) -> str:
    status = row["verification_status"]
    trans_total = row["total_pat"]["transition"]
    trans_parent = row["parent_pat"]["transition"]
    pct_total = row["total_pat"]["diff_pct"]
    pct_parent = row["parent_pat"]["diff_pct"]
    diff_total = row["total_pat"]["diff"]
    diff_parent = row["parent_pat"]["diff"]

    if is_regulatory:
        return "REGULATORY_ENFORCEMENT_FINDING"
    if status == "PARTIAL":
        if trans_total == "PROFIT_TO_LOSS" or trans_parent == "PROFIT_TO_LOSS":
            return "PARTIAL_PROFIT_TO_LOSS_REPORTED"
        return "UNRESOLVED_PARTIAL"
    if trans_total == "PROFIT_TO_LOSS" or trans_parent == "PROFIT_TO_LOSS":
        return "PROFIT_TO_LOSS_SIGN_FLIP"
    if (pct_total is not None and pct_total <= -10.0) or (
        pct_parent is not None and pct_parent <= -10.0
    ):
        return "MATERIAL_DOWNWARD_ADJUSTMENT"
    if (pct_total is not None and pct_total >= 10.0) or (
        pct_parent is not None and pct_parent >= 10.0
    ):
        return "MATERIAL_UPWARD_ADJUSTMENT"
    if diff_total == 0 and diff_parent is not None and diff_parent != 0:
        return "PARENT_NCI_REALLOCATION_ONLY"
    if diff_total == 0 and (diff_parent is None or diff_parent == 0):
        return "ZERO_ADJUSTMENT"
    return "MINOR_ADJUSTMENT"


def _parse_audit_row(raw: dict[str, str]) -> dict:
    scope = raw["statement_scope"].strip()
    pre_t, pre_t_st = _parse_int_or_status(raw.get("pre_audit_npat_total"))
    aud_t, aud_t_st = _parse_int_or_status(raw.get("audited_npat_total"))
    diff_t, _ = _parse_int_or_status(raw.get("diff_npat_total"))
    pct_t = _parse_decimal_or_none(raw.get("diff_pct_npat_total"))

    pre_p, pre_p_st = _parse_int_or_status(raw.get("pre_audit_npat_parent"))
    aud_p, aud_p_st = _parse_int_or_status(raw.get("audited_npat_parent"))
    diff_p, _ = _parse_int_or_status(raw.get("diff_npat_parent"))
    pct_p = _parse_decimal_or_none(raw.get("diff_pct_npat_parent"))

    pre_n, pre_n_st = _parse_int_or_status(raw.get("pre_audit_npat_nci"))
    aud_n, aud_n_st = _parse_int_or_status(raw.get("audited_npat_nci"))
    diff_n, _ = _parse_int_or_status(raw.get("diff_npat_nci"))

    eom_text = _clean_str(raw.get("emphasis_or_qualification_summary")) or ""
    cause_cat = _clean_str(raw.get("accounting_cause_category")) or ""
    opinion = _clean_str(raw.get("audit_opinion")) or "UNSPECIFIED"

    is_going_concern = any(
        kw in eom_text.lower()
        for kw in ("hoạt động liên tục", "going concern")
    )
    is_regulatory = (
        "REGULATORY" in cause_cat.upper()
        or "5384/UBCK" in eom_text.upper()
        or "5384/UBCK" in (_clean_str(raw.get("accounting_explanation_summary")) or "").upper()
    )

    pre_recon = _check_parent_nci_reconciliation(
        scope, pre_t, pre_p, pre_n, pre_t_st, pre_p_st, pre_n_st
    )
    aud_recon = _check_parent_nci_reconciliation(
        scope, aud_t, aud_p, aud_n, aud_t_st, aud_p_st, aud_n_st
    )

    obs = {
        "ticker": raw["ticker"].strip().upper(),
        "exchange": raw["exchange"].strip().upper(),
        "fiscal_year": int(raw["fiscal_year"].strip()),
        "fy_end_date": _clean_str(raw.get("fy_end_date")),
        "statement_scope": scope,
        "currency_unit": _clean_str(raw.get("currency_unit")) or "VND",
        "verification_status": raw["verification_status"].strip().upper(),
        "cohort_tag": _clean_str(raw.get("cohort_tag")),
        "total_pat": {
            "pre_audit": pre_t,
            "pre_audit_status": pre_t_st,
            "audited": aud_t,
            "audited_status": aud_t_st,
            "diff": diff_t,
            "diff_pct": pct_t,
            "transition": _clean_str(raw.get("transition_total")),
        },
        "parent_pat": {
            "pre_audit": pre_p,
            "pre_audit_status": pre_p_st,
            "audited": aud_p,
            "audited_status": aud_p_st,
            "diff": diff_p,
            "diff_pct": pct_p,
            "transition": _clean_str(raw.get("transition_parent")),
        },
        "nci_pat": {
            "pre_audit": pre_n,
            "pre_audit_status": pre_n_st,
            "audited": aud_n,
            "audited_status": aud_n_st,
            "diff": diff_n,
        },
        "parent_nci_reconciliation": {
            "pre_audit": pre_recon,
            "audited": aud_recon,
        },
        "pct_limitation_note": _clean_str(raw.get("pct_limitation_note")),
        "accounting_cause_category": cause_cat or None,
        "accounting_explanation_summary": _clean_str(raw.get("accounting_explanation_summary")),
        "explanation_quote_short": _clean_str(raw.get("explanation_quote_short")),
        "auditor_name": _clean_str(raw.get("auditor_name")),
        "audit_opinion": opinion,
        "emphasis_or_qualification_summary": eom_text or None,
        "is_going_concern_eom": is_going_concern,
        "is_regulatory_enforcement": is_regulatory,
        "dates": {
            "audit_report_date": _clean_str(raw.get("audit_report_date")),
            "pre_audit_pub_date": _clean_str(raw.get("pre_audit_pub_date")),
            "audited_pub_date": _clean_str(raw.get("audited_pub_date")),
            "explanation_pub_date": _clean_str(raw.get("explanation_pub_date")),
        },
        "evidence": {
            "pre_audit_url": _clean_str(raw.get("pre_audit_url")),
            "pre_audit_sha256": _clean_str(raw.get("pre_audit_sha256")),
            "pre_audit_page_line_code": _clean_str(raw.get("pre_audit_page_line_code")),
            "audited_url": _clean_str(raw.get("audited_url")),
            "audited_sha256": _clean_str(raw.get("audited_sha256")),
            "audited_page_line_code": _clean_str(raw.get("audited_page_line_code")),
            "audit_opinion_page": _clean_str(raw.get("audit_opinion_page")),
            "explanation_url": _clean_str(raw.get("explanation_url")),
            "explanation_sha256": _clean_str(raw.get("explanation_sha256")),
            "explanation_page": _clean_str(raw.get("explanation_page")),
        },
        "verification_notes": _clean_str(raw.get("verification_notes")),
    }
    if obs["verification_status"] == "PARTIAL":
        obs["partial_resolution"] = {
            "missing_component": _clean_str(raw.get("missing_component")),
            "blocker_reason": _clean_str(raw.get("blocker_reason")),
            "next_action": _clean_str(raw.get("next_action")),
        }
    obs["discrepancy_class"] = _classify_discrepancy(obs, is_regulatory)
    return obs


def _summarize_ticker_observations(observations: list[dict]) -> dict:
    flags: list[str] = []
    verified_years = sorted(
        {o["fiscal_year"] for o in observations if o["verification_status"] == "VERIFIED"}
    )
    partial_years = sorted(
        {o["fiscal_year"] for o in observations if o["verification_status"] == "PARTIAL"}
    )
    if any(o["discrepancy_class"] == "PROFIT_TO_LOSS_SIGN_FLIP" for o in observations):
        flags.append("PROFIT_TO_LOSS_VERIFIED")
    if any(o["audit_opinion"] == "DISCLAIMER" for o in observations):
        flags.append("AUDIT_OPINION_DISCLAIMER")
    if any(o["audit_opinion"] == "QUALIFIED" for o in observations):
        flags.append("AUDIT_OPINION_QUALIFIED")
    if any(o["is_going_concern_eom"] for o in observations):
        flags.append("GOING_CONCERN_EOM")
    if any(o["is_regulatory_enforcement"] for o in observations):
        flags.append("REGULATORY_AUDITOR_SUSPENSION")
    if any(
        o["verification_status"] == "VERIFIED"
        and o["discrepancy_class"] == "MATERIAL_DOWNWARD_ADJUSTMENT"
        for o in observations
    ):
        flags.append("MATERIAL_AUDIT_CUT_GT_10PCT")
    if any(
        o["discrepancy_class"] == "PARENT_NCI_REALLOCATION_ONLY"
        or (
            o["total_pat"]["diff"] == 0
            and o["parent_pat"]["diff"] not in (None, 0)
        )
        for o in observations
    ):
        flags.append("PARENT_NCI_REALLOCATION_OBSERVED")
    if len(verified_years) >= 2:
        flags.append("REPEAT_TWO_YEAR_VERIFIED")
    if partial_years:
        flags.append("PARTIAL_OBSERVATION_PRESENT")

    return {
        "verified_count": sum(1 for o in observations if o["verification_status"] == "VERIFIED"),
        "partial_count": sum(1 for o in observations if o["verification_status"] == "PARTIAL"),
        "verified_years": verified_years,
        "partial_years": partial_years,
        "summary_flags": flags,
        "observations": observations,
    }


def load_audit_adjustment_evidence(audit_dir: Path) -> dict:
    """Load and structure VERIFIED + PARTIAL audit-adjustment CSVs with SHA-256 lineage."""
    audit_dir = Path(audit_dir)
    verified_path = audit_dir / "audit_adjustments_verified.csv"
    partial_path = audit_dir / "audit_adjustments_partial.csv"
    manifest_path = audit_dir / "documents_manifest.csv"
    if not verified_path.is_file() or not partial_path.is_file():
        raise FileNotFoundError(f"Missing audit adjustment CSVs in {audit_dir}")

    source_hashes = {
        "audit_adjustments_verified.csv": sha256_file(verified_path),
        "audit_adjustments_partial.csv": sha256_file(partial_path),
    }
    if manifest_path.is_file():
        source_hashes["documents_manifest.csv"] = sha256_file(manifest_path)

    grouped: dict[str, list[dict]] = defaultdict(list)
    for path in (verified_path, partial_path):
        with path.open(encoding="utf-8-sig", newline="") as fh:
            for raw in csv.DictReader(fh):
                obs = _parse_audit_row(raw)
                grouped[obs["ticker"]].append(obs)

    tickers: dict[str, dict] = {}
    for ticker in sorted(grouped):
        obs_list = sorted(
            grouped[ticker],
            key=lambda o: (-o["fiscal_year"], o["statement_scope"], o["verification_status"]),
        )
        tickers[ticker] = _summarize_ticker_observations(obs_list)

    all_obs = [o for t in tickers.values() for o in t["observations"]]
    return {
        "schema": AUDIT_ADJ_SCHEMA,
        "source_tier": AUDIT_ADJ_SOURCE_TIER,
        "labels": list(RESEARCH_LABELS),
        "source_sha256": source_hashes,
        "counts": {
            "total_observations": len(all_obs),
            "verified_observations": sum(1 for o in all_obs if o["verification_status"] == "VERIFIED"),
            "partial_observations": sum(1 for o in all_obs if o["verification_status"] == "PARTIAL"),
            "unique_tickers": len(tickers),
            "by_opinion": dict(sorted(Counter(o["audit_opinion"] for o in all_obs).items())),
            "by_discrepancy_class": dict(
                sorted(Counter(o["discrepancy_class"] for o in all_obs).items())
            ),
        },
        "tickers": tickers,
    }


def _classify_delisting_reason(reason: str) -> tuple[str, str, list[str]]:
    """Map official stated legal reason into (track, bucket, observable_pre_event_signals)."""
    r = reason.lower()

    # 1. Statutory corporate actions (non-distress)
    if "công ty đại chúng" in r:
        return (
            "STATUTORY_CORPORATE_ACTION",
            "loss_of_public_company_status",
            ["CORPORATE_ACTION_NON_DISTRESS", "PUBLIC_SHAREHOLDER_CONCENTRATION"],
        )
    if "sáp nhập" in r or "chấm dứt sự tồn tại" in r or "tổ chức lại" in r:
        return (
            "STATUTORY_CORPORATE_ACTION",
            "merger_or_consolidation",
            ["CORPORATE_ACTION_NON_DISTRESS"],
        )

    # 2. Distress / compliance combinations
    has_audit = ("kiểm toán" in r and ("từ chối" in r or "trái ngược" in r or "ngoại trừ" in r))
    has_late_fs = "chậm nộp" in r
    has_disclosure = "công bố thông tin" in r or "cbtt" in r
    has_loss_3y = ("thua lỗ 3 năm" in r or "lợi nhuận sau thuế âm 3 năm" in r)
    has_accum_loss = "lỗ lũy kế" in r or "vcsh âm" in r or "vốn chủ sở hữu âm" in r
    has_no_trade_or_ops = (
        "ngừng hoạt động" in r or "tạm ngừng kinh doanh" in r
        or "không có giao dịch" in r or "thu hồi gcnđkdn" in r
    )
    has_restructure = "hoán đổi nợ" in r or "cơ cấu lại doanh nghiệp" in r

    # Explicit multi-ground cases
    if (
        (has_audit and (has_loss_3y or has_accum_loss or has_disclosure))
        or (has_disclosure and has_no_trade_or_ops and "nghĩa vụ tài chính" not in r)
        or "điểm h khoản 1 điều 120" in r
        or "điểm i khoản 1 điều 120" in r
    ):
        signals = []
        if has_audit:
            signals.append("AUDIT_OPINION_DISCLAIMER_ADVERSE_OR_3Y_QUALIFIED")
        if has_loss_3y or has_accum_loss:
            signals.append("RECURRING_LOSSES_OR_EQUITY_EROSION")
        if has_disclosure:
            signals.append("DISCLOSURE_OR_FILING_FAILURE")
        if has_no_trade_or_ops:
            signals.append("OPERATIONAL_CESSATION_OR_ILLIQUIDITY")
        if not signals:
            signals.append("REGULATORY_DISTRESS_DISCLOSURE_OR_FILING")
        return "DISTRESS_OR_COMPLIANCE", "multiple_distress_grounds", signals

    if has_audit:
        return (
            "DISTRESS_OR_COMPLIANCE",
            "audit_opinion_disclaimer_adverse_or_3y_qualified",
            ["AUDIT_OPINION_DISCLAIMER_ADVERSE_OR_3Y_QUALIFIED"],
        )
    if has_late_fs:
        return (
            "DISTRESS_OR_COMPLIANCE",
            "late_annual_audited_fs_3y",
            ["DISCLOSURE_OR_FILING_FAILURE", "MISSING_AUDITED_FINANCIALS"],
        )
    if has_disclosure:
        return (
            "DISTRESS_OR_COMPLIANCE",
            "serious_disclosure_violations",
            ["DISCLOSURE_OR_FILING_FAILURE"],
        )
    if has_loss_3y and has_accum_loss:
        return (
            "DISTRESS_OR_COMPLIANCE",
            "losses_3y_and_accumulated_loss_or_neg_equity",
            ["RECURRING_LOSSES_OR_EQUITY_EROSION"],
        )
    if has_loss_3y:
        return (
            "DISTRESS_OR_COMPLIANCE",
            "losses_3_consecutive_years",
            ["RECURRING_LOSSES_OR_EQUITY_EROSION"],
        )
    if has_accum_loss:
        return (
            "DISTRESS_OR_COMPLIANCE",
            "accumulated_losses_exceed_charter_capital",
            ["RECURRING_LOSSES_OR_EQUITY_EROSION"],
        )
    if has_no_trade_or_ops:
        return (
            "DISTRESS_OR_COMPLIANCE",
            "ceased_ops_no_trade_or_revoked_license",
            ["OPERATIONAL_CESSATION_OR_ILLIQUIDITY"],
        )
    if has_restructure:
        return (
            "DISTRESS_OR_COMPLIANCE",
            "post_restructuring_or_debt_swap_ineligibility",
            ["DILUTIVE_DEBT_RESTRUCTURING_LOW_ROE"],
        )
    return "DISTRESS_OR_COMPLIANCE", "other_distress_or_compliance", ["UNCLASSIFIED_LEGAL_GROUND"]


def load_delisting_taxonomy(
    delist_dir: Path,
    audit_adj_index: dict | None = None,
    duet_control_csv: Path | None = None,
) -> dict:
    """Load 190 official compulsory delistings and separate distress from corporate actions."""
    delist_dir = Path(delist_dir)
    csv_path = delist_dir / "delistings_official.csv"
    if not csv_path.is_file():
        raise FileNotFoundError(f"Missing {csv_path}")

    source_hashes = {"delistings_official.csv": sha256_file(csv_path)}
    audit_tickers = set((audit_adj_index or {}).get("tickers", {}).keys())

    records = []
    with csv_path.open(encoding="utf-8-sig", newline="") as fh:
        for raw in csv.DictReader(fh):
            reason = raw["stated_legal_reason"].strip()
            track, bucket, signals = _classify_delisting_reason(reason)
            ticker = raw["ticker"].strip().upper()
            eff_date = raw["effective_date"].strip()
            records.append(
                {
                    "ticker": ticker,
                    "company_name": raw["company_name"].strip(),
                    "exchange": raw["exchange"].strip().upper(),
                    "decision_number": raw["decision_number"].strip(),
                    "decision_date": raw["decision_date"].strip(),
                    "effective_date": eff_date,
                    "effective_year": int(eff_date[:4]),
                    "stated_legal_reason": reason,
                    "moved_to_upcom": raw["moved_to_upcom"].strip(),
                    "source_url": raw["source_url"].strip(),
                    "status": raw["status"].strip().upper(),
                    "delisting_track": track,
                    "reason_bucket": bucket,
                    "observable_pre_event_signals": signals,
                    "in_audit_adjustment_dataset": ticker in audit_tickers,
                }
            )

    control_summary = None
    if duet_control_csv is not None and Path(duet_control_csv).is_file():
        ctrl_path = Path(duet_control_csv)
        source_hashes[ctrl_path.name] = sha256_file(ctrl_path)
        by_sig: dict[str, dict] = defaultdict(
            lambda: {"total": 0, "priced": 0, "fell_50pct": 0, "fell_70pct": 0, "upcom": 0}
        )
        with ctrl_path.open(encoding="utf-8-sig", newline="") as fh:
            for row in csv.DictReader(fh):
                sig = row["signal_FY2024"].strip()
                bucket = by_sig[sig]
                bucket["total"] += 1
                if row["exchange_2025-07-01"].strip().upper() == "UPCOM":
                    bucket["upcom"] += 1
                chg = _parse_decimal_or_none(row.get("price_chg_pct_2025-06-30_to_2026-12-11"))
                if chg is not None:
                    bucket["priced"] += 1
                    if chg <= -50.0:
                        bucket["fell_50pct"] += 1
                    if chg <= -70.0:
                        bucket["fell_70pct"] += 1
        control_summary = {
            "source_file": ctrl_path.name,
            "window": "2025-06-30 to 2026-12-11 (~18 months)",
            "market_baseline_reference": "8.7% fell >=50%, 1.5% fell >=70% across 1,419 priced tickers (DUET-002)",
            "caveat": "Confounded by UPCoM concentration (215/241); 18-month window; audit opinion alone is a RENEW_RESEARCH trigger, not an automated sell/value-trap rule.",
            "by_signal": dict(sorted(by_sig.items())),
        }

    return {
        "schema": DELIST_SCHEMA,
        "source_tier": DELIST_SOURCE_TIER,
        "labels": list(RESEARCH_LABELS),
        "source_sha256": source_hashes,
        "counts": {
            "total_records": len(records),
            "official_count": sum(1 for r in records if r["status"] == "OFFICIAL"),
            "partial_count": sum(1 for r in records if r["status"] != "OFFICIAL"),
            "by_track": dict(sorted(Counter(r["delisting_track"] for r in records).items())),
            "by_exchange": dict(sorted(Counter(r["exchange"] for r in records).items())),
            "by_reason_bucket": dict(sorted(Counter(r["reason_bucket"] for r in records).items())),
            "by_pre_event_signal": dict(
                sorted(
                    Counter(
                        sig for r in records for sig in r["observable_pre_event_signals"]
                    ).items()
                )
            ),
            "audit_adjustment_overlaps": sorted(
                {r["ticker"] for r in records if r["in_audit_adjustment_dataset"]}
            ),
        },
        "control_group_context": control_summary,
        "records": records,
    }


def _card_val(node: dict | None, key: str):
    if not isinstance(node, dict):
        return None
    cell = node.get(key)
    if isinstance(cell, dict):
        return cell.get("value")
    return None


def _card_status(node: dict | None, key: str) -> str | None:
    if not isinstance(node, dict):
        return None
    cell = node.get(key)
    if isinstance(cell, dict):
        return cell.get("status")
    return None


def build_value_trap_diagnostics(
    cards_by_ticker: dict[str, dict],
    audit_adj_index: dict,
    delisting_taxonomy: dict,
) -> dict:
    """Synthesize descriptive Value Trap vs temporary deficit diagnostics across Research Cards.

    Produces no composite score, no ranking, and no predictive probability.
    """
    audit_tickers = audit_adj_index.get("tickers", {})
    delist_by_ticker = {r["ticker"]: r for r in delisting_taxonomy.get("records", [])}
    diagnostics: list[dict] = []

    for ticker in sorted(cards_by_ticker):
        card = cards_by_ticker[ticker]
        years = card.get("years") or {}
        latest_fy = max(years) if years else None
        latest_row = years.get(latest_fy, {}) if latest_fy is not None else {}
        core = latest_row.get("core") or {}
        metrics = latest_row.get("metrics") or {}
        sector = latest_row.get("sector") or {}
        summary = card.get("summary") or {}
        valuation = card.get("valuation") or {}
        books = valuation.get("books") or {}
        audit_flags = list(card.get("audit_flags") or [])
        reconcil = card.get("reconciliation") or {}
        fy_flag = reconcil.get("fiscal_year_flag")
        adj_entry = audit_tickers.get(ticker)
        adj_flags = list((adj_entry or {}).get("summary_flags") or [])

        template = card.get("template")
        cash_context = card.get("cash_context")
        cycle = _card_val(metrics, "investment_cycle")
        cfo_to_pat = _card_val(summary, "cfo_to_pat")
        median_roe = _card_val(summary, "median_parent_roe")
        cfo_after_capex = _card_val(core, "cfo_after_reported_capex")
        self_funding_gap = _card_val(core, "SELF_FUNDING_GAP")
        debt_up_cfo_weak = _card_val(core, "DEBT_UP_CFO_WEAK")
        liq_12m = _card_val(sector, "liquidity_12m")
        inv_years = _card_val(sector, "inventory_years")
        cons_pb = _card_val(books, "consolidated_pb")
        parent_pb = _card_val(books, "parent_pb")
        nci_share = _card_val(books, "nci_equity_share")

        observed_signals: list[str] = []
        counter_evidence: list[str] = []
        unresolved_gaps: list[str] = []

        if fy_flag:
            unresolved_gaps.append(f"FISCAL_YEAR_MISMATCH:{fy_flag}")
        if template != "NON_FINANCE":
            unresolved_gaps.append(f"FINANCIAL_TEMPLATE:{template}_NO_INDUSTRIAL_CFO")
        if len(years) < 8 and template == "NON_FINANCE":
            unresolved_gaps.append(f"SHORT_CARD_HISTORY:{len(years)}_FY")

        if "LATEST_ANNUAL_QUALIFIED" in audit_flags:
            observed_signals.append("VOWNER_LATEST_ANNUAL_QUALIFIED")
        if "LATEST_REVIEW_QUALIFIED" in audit_flags:
            observed_signals.append("VOWNER_LATEST_REVIEW_QUALIFIED")
        if "EMPHASIS_OF_MATTER_RECENT" in audit_flags:
            observed_signals.append("VOWNER_EMPHASIS_OF_MATTER_RECENT")

        if "GOING_CONCERN_EOM" in adj_flags:
            observed_signals.append("OFFICIAL_GOING_CONCERN_EOM")
        if "REGULATORY_AUDITOR_SUSPENSION" in adj_flags:
            observed_signals.append("SSC_AUDITOR_SUSPENSION_5384_UBCK")
        if "MATERIAL_AUDIT_CUT_GT_10PCT" in adj_flags:
            observed_signals.append("OFFICIAL_AUDIT_CUT_GT_10PCT")
        if "PROFIT_TO_LOSS_VERIFIED" in adj_flags:
            observed_signals.append("OFFICIAL_PROFIT_TO_LOSS_SIGN_FLIP")
        if "PARTIAL_OBSERVATION_PRESENT" in adj_flags:
            unresolved_gaps.append("AUDIT_ADJUSTMENT_PARTIAL_MISSING_Q4_PRE_AUDIT")

        if nci_share is not None and nci_share >= 0.20:
            observed_signals.append(f"HIGH_NCI_EQUITY_SHARE:{nci_share:.2f}")
        if self_funding_gap is True:
            observed_signals.append("SELF_FUNDING_GAP_TRUE")
        if debt_up_cfo_weak is True:
            observed_signals.append("DEBT_UP_CFO_WEAK_TRUE")
        if cfo_to_pat is not None and cfo_to_pat < 0.30:
            observed_signals.append(f"LOW_MULTI_YEAR_CFO_TO_PAT:{cfo_to_pat:.2f}")
        if liq_12m is not None and liq_12m < 0.50:
            observed_signals.append(f"RE_TIGHT_12M_LIQUIDITY:{liq_12m:.2f}")
        if cycle in ("INVESTING", "AWAITING_RAMP_UP"):
            counter_evidence.append(f"INVESTMENT_CYCLE:{cycle}")
        if cfo_to_pat is not None and cfo_to_pat >= 0.80:
            counter_evidence.append(f"HEALTHY_CFO_TO_PAT:{cfo_to_pat:.2f}")
        if median_roe is not None and median_roe >= 0.15:
            counter_evidence.append(f"SOLID_MEDIAN_ROE:{median_roe:.2f}")

        # Deterministic diagnostic bucket assignment (ordered by evidence severity)
        if (
            "GOING_CONCERN_EOM" in adj_flags
            or "AUDIT_OPINION_DISCLAIMER" in adj_flags
            or "LATEST_ANNUAL_QUALIFIED" in audit_flags
            or (cycle == "DETERIORATION_RISK" and liq_12m is not None and liq_12m < 0.50)
        ):
            bucket = "STRUCTURAL_OR_DISTRESS_RISK"
        elif (
            "REGULATORY_AUDITOR_SUSPENSION" in adj_flags
            or "LATEST_REVIEW_QUALIFIED" in audit_flags
            or (nci_share is not None and nci_share >= 0.20 and cons_pb is not None and cons_pb < 1.0)
            or (
                "MATERIAL_AUDIT_CUT_GT_10PCT" in adj_flags
                and cycle not in ("INVESTING", "AWAITING_RAMP_UP")
            )
        ):
            bucket = "ACCOUNTING_OR_BASIS_APPARENT_CHEAPNESS"
        elif fy_flag or template != "NON_FINANCE":
            bucket = "UNRESOLVED_EVIDENCE_OR_NON_COMPARABLE"
        elif cycle in ("INVESTING", "AWAITING_RAMP_UP") and (
            self_funding_gap is True
            or (cfo_after_capex is not None and cfo_after_capex < 0)
        ):
            bucket = "INVESTMENT_EXPANSION_WATCH"
        elif cash_context == "RE_CYCLE_CONTEXT" or (
            cfo_to_pat is not None and cfo_to_pat < 0.30
        ) or (median_roe is not None and median_roe < 0.05):
            bucket = "CYCLICAL_OR_WORKING_CAPITAL_WATCH"
        elif cfo_to_pat is not None and cfo_to_pat >= 0.80:
            bucket = "OPERATING_CASH_SUPPORTED_BASELINE"
        else:
            bucket = "UNRESOLVED_EVIDENCE_OR_NON_COMPARABLE"

        # Positive CFO plus capex above CFO plus non-declining earnings does not establish
        # productive investment; only incremental-return evidence carried by the card is shown.
        evidence_requirement = None
        incremental_return_evidence: dict = {}
        if bucket == "INVESTMENT_EXPANSION_WATCH":
            for key in ("incremental_roic_3y", "incremental_roic_5y"):
                if _card_val(metrics, key) is not None:
                    incremental_return_evidence[key] = {
                        "value": _card_val(metrics, key),
                        "status": _card_status(metrics, key),
                    }
            evidence_requirement = (
                "Returns on incremental capital not yet evidenced"
                if not incremental_return_evidence
                else "Card carries incremental-return observations (descriptive only); "
                "persistence of returns on incremental capital still to be verified"
            )

        diagnostics.append(
            {
                "ticker": ticker,
                "is_core_holding": ticker in CORE_HOLDINGS_PRIORITY,
                "template": template,
                "cash_context": cash_context,
                "history_years_count": len(years),
                "latest_fy": int(latest_fy) if latest_fy is not None else None,
                "diagnostic_bucket": bucket,
                "evidence_requirement": evidence_requirement,
                "incremental_return_evidence": incremental_return_evidence,
                "investment_cycle": cycle,
                "cfo_to_pat": cfo_to_pat,
                "median_parent_roe": median_roe,
                "cfo_after_reported_capex": cfo_after_capex,
                "consolidated_pb": cons_pb,
                "parent_pb": parent_pb,
                "nci_equity_share": nci_share,
                "re_liquidity_12m": liq_12m,
                "re_inventory_years": inv_years,
                "vowner_audit_flags": audit_flags,
                "official_audit_adj_flags": adj_flags,
                "delisting_record_match": ticker in delist_by_ticker,
                "observed_signals": observed_signals,
                "counter_evidence": counter_evidence,
                "unresolved_gaps": unresolved_gaps,
            }
        )

    return {
        "schema": VALUE_TRAP_SCHEMA,
        "labels": list(RESEARCH_LABELS),
        "counts": {
            "total_cards": len(diagnostics),
            "by_bucket": dict(sorted(Counter(d["diagnostic_bucket"] for d in diagnostics).items())),
        },
        "selection_bias_and_limitations": [
            "49-card research universe is a surviving, owner-selected sample (survivorship bias).",
            "Audit-adjustment dataset (63 VERIFIED, 21 PARTIAL) prioritizes TT96 explanation filers and research tickers; not market-wide incidence.",
            "DUET-002 FY2024 audit-opinion control group spans ~18 months and is heavily UPCoM-weighted (215/241).",
            "No point-in-time (PIT) knowledge timestamps; no predictive probability or composite score is claimed.",
            "INVESTMENT_EXPANSION_WATCH is not a finding of productive investment; returns on incremental capital must be evidenced separately.",
        ],
        "tickers": {d["ticker"]: d for d in diagnostics},
    }
