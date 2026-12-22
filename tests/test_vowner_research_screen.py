"""Unit and integration tests for L5 V-OWNER research screener (joins L1 valuation + L4 trends, LOCAL)."""
from __future__ import annotations

import re

import json
from pathlib import Path
from typing import Any

import pytest

import test_private_owner_surface as pos_base
import test_vowner_fundamental_trends as l4_base
from stocklookup_core.acquisition.vietstock_policy import OWNER_GRANT
from stocklookup_core.decision import private_local_valuation_index as lvi
from stocklookup_core.decision import vowner_fundamental_trends as vft
from stocklookup_core.decision import vowner_research_screen as vrs
from stocklookup_core.valuation.provider_research_valuation import project_surface

ROOT = Path(__file__).resolve().parents[1]
SESSION = pos_base.SESSION
SNAP_ID = "vietstock_owner_research_snapshot/v1:" + ("a" * 64) + ":" + ("b" * 64)


def _snap_meta(snap_id: str = SNAP_ID, rows_sha: str = "a" * 64, facts_sha: str = "b" * 64) -> dict[str, Any]:
    return {
        "snapshot_identity": snap_id,
        "rows_sha256": rows_sha,
        "facts_sha256": facts_sha,
        "extractor_version": "vietstock_owner_export/1.1.0",
        "source_class": "V-OWNER",
        "knowledge_clock": "VENDOR_DATES_ONLY_NOT_PIT",
        "rights_grant_id": OWNER_GRANT,
        "relative_path": f"operations-review/vietstock-owner-research-v1/{rows_sha}",
        "session_frozen": True,
    }


def _val_cell(
    value: float | None,
    *,
    method: str = "P/E_TTM",
    status: str = "RESEARCH_USABLE",
    screen_eligible: bool = True,
    reasons: list[str] | None = None,
    provider: str = "VietstockOwner",
) -> dict[str, Any]:
    if value is None:
        return {
            "value": None,
            "status": status if status != "RESEARCH_USABLE" else "INPUT_BLOCKED",
            "method": method,
            "blocker_reason_codes": list(reasons or ["TTM_INPUT_UNAVAILABLE"]),
        }
    return {
        "value": value,
        "status": status,
        "method": method,
        "tier": "PROVIDER_RESEARCH",
        "provider": provider,
        "label": f"{method} label",
        "calculation_basis": "basis",
        "period_end": "2026-09-30",
        "reporting_period": "2026-Q3",
        "period_basis": "2026-Q3",
        "share_basis_date": "2026-08-14",
        "warnings": [],
        "screen_eligible": screen_eligible,
        "screen_ineligible_reasons": list(reasons or ([] if screen_eligible else ["OBSERVE_ONLY_REASON"])),
    }


def _val_row(
    ticker: str,
    *,
    entity_class: str = "corporate",
    pe: dict[str, Any] | None = None,
    pb: dict[str, Any] | None = None,
    roe: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "ticker": ticker,
        "entity_class": entity_class,
        "share_status": "PROVIDER_REPORTED_LAGGED",
        "row_warnings": [],
        "review_hold": None,
        "price_basis_review": None,
        "metrics": {
            "pe_ttm": pe if pe is not None else _val_cell(None, method="P/E_TTM"),
            "pb": pb if pb is not None else _val_cell(None, method="P/B"),
            "eps_ttm": _val_cell(None, method="EPS_TTM_PROXY_CURRENT_SHARES"),
            "bvps": _val_cell(None, method="BVPS"),
            "roe_ttm": roe if roe is not None else _val_cell(None, method="ROE_TTM"),
            "roa_ttm": _val_cell(None, method="ROA_TTM"),
            "ev_sales": _val_cell(None, method="EV/Sales"),
        },
    }


def _trend_metric(
    value: float | None,
    *,
    status: str = "AVAILABLE",
    reason: str | None = None,
    period_label: str = "TTM 2026-Q3",
) -> dict[str, Any]:
    if status == vft.NOT_APPLICABLE_ENTITY_CLASS:
        return {
            "value": None,
            "status": vft.NOT_APPLICABLE_ENTITY_CLASS,
            "reason": reason or vft.NOT_APPLICABLE_ENTITY_CLASS,
            "period_label": None,
            "observation_ids": [],
        }
    if value is None:
        return {
            "value": None,
            "status": status if status != "AVAILABLE" else vft.INSUFFICIENT_HISTORY,
            "reason": reason or vft.INSUFFICIENT_HISTORY,
            "period_label": period_label,
            "observation_ids": [],
        }
    return {
        "value": value,
        "status": "AVAILABLE",
        "reason": None,
        "period_label": period_label,
        "observation_ids": ["obs-1", "obs-2"],
    }


def _trend_row(
    ticker: str,
    *,
    entity_class: str = "corporate",
    pat_yoy: dict[str, Any] | None = None,
    ocf_pat: dict[str, Any] | None = None,
    div_ocf: dict[str, Any] | None = None,
    roe_ttm: dict[str, Any] | None = None,
    warnings: list[str] | None = None,
) -> dict[str, Any]:
    is_fin = entity_class in {"bank", "securities", "insurance", "finance_company"}
    na = _trend_metric(None, status=vft.NOT_APPLICABLE_ENTITY_CLASS, reason=f"ENTITY_CLASS:{entity_class}")
    warns = list(warnings or [])
    warning_checks = {
        code: {
            "status": "TRIGGERED" if code in warns else "CLEAR",
            "reason": f"TRIGGERED:{code}" if code in warns else None,
        }
        for code in vft.WARNING_CODES
    }
    return {
        "ticker": ticker,
        "entity_class": entity_class,
        "statement_family": "bank" if entity_class == "bank" else "corporate",
        "statement_scope": "CONSOLIDATED_PRIMARY",
        "latest_period": "2026-Q3",
        "prior_yoy_period": "2025-Q3",
        "latest_ttm_window": "2025-Q4..2026-Q3",
        "warnings": warns,
        "warning_count": len(warns),
        "non_recurring_leads": (
            [{"available_from_session": SESSION, "source_pointer": "ops/lead.md"}]
            if "NON_RECURRING_RESEARCH_LEAD" in warns
            else []
        ),
        "warning_checks": warning_checks,
        "metrics": {
            "revenue_ttm_yoy": _trend_metric(0.12),
            "parent_pat_ttm_yoy": pat_yoy if pat_yoy is not None else _trend_metric(0.15),
            "revenue_fy_yoy": _trend_metric(0.10),
            "parent_pat_fy_yoy": _trend_metric(0.10),
            "revenue_latest_q_yoy": _trend_metric(0.11),
            "parent_pat_latest_q_yoy": _trend_metric(0.14),
            "ocf_to_parent_pat_ttm": ocf_pat if ocf_pat is not None else (na if is_fin else _trend_metric(1.1)),
            "debt_yoy": na if is_fin else _trend_metric(0.02),
            "ocf_ttm_yoy": na if is_fin else _trend_metric(0.10),
            "receivables_yoy": na if is_fin else _trend_metric(0.05),
            "receivables_vs_revenue_spread": na if is_fin else _trend_metric(-0.07),
            "inventory_yoy": na if is_fin else _trend_metric(0.04),
            "inventory_vs_revenue_spread": na if is_fin else _trend_metric(-0.08),
            "share_count_change_yoy": _trend_metric(None, reason="NO_QUALIFIED_SHARE_COUNT_BASIS_IN_VOWNER_EXPORT"),
            "cash_dividends_paid_to_ocf_ttm": div_ocf if div_ocf is not None else (na if is_fin else _trend_metric(0.35)),
            "roe_ttm": roe_ttm if roe_ttm is not None else _trend_metric(0.18),
        },
    }


def _payloads(
    val_rows: list[dict[str, Any]],
    trend_rows: list[dict[str, Any]],
    *,
    val_session: str = SESSION,
    trends_session: str = SESSION,
    val_snap: dict[str, Any] | None = None,
    trends_snap: dict[str, Any] | None = None,
    val_status: str = "AVAILABLE",
    trends_status: str = "AVAILABLE",
) -> tuple[dict[str, Any], dict[str, Any]]:
    vs = _snap_meta() if val_snap is None else val_snap
    ts = _snap_meta() if trends_snap is None else trends_snap
    local_valuation = {
        "contract_version": lvi.CONTRACT_VERSION,
        "publication_surface": "LOCAL",
        "session": val_session,
        "status": val_status,
        "reason": None if val_status == "AVAILABLE" else "VALUATION_CONTEXT_MISSING",
        "artifact_identity": "private_local_valuation_index/v1:test",
        "source": {**({"vietstock_owner_snapshot": vs} if vs else {})},
        "rows": val_rows,
    }
    vowner_trends = {
        "contract_version": vft.CONTRACT_VERSION,
        "publication_surface": "LOCAL",
        "session": trends_session,
        "status": trends_status,
        "reason": None if trends_status == "AVAILABLE" else "V_OWNER_SNAPSHOT_MISSING",
        "artifact_identity": "vowner_fundamental_trends/v1:test",
        "source": {**({"vietstock_owner_snapshot": ts} if ts else {})},
        "rows": trend_rows,
    }
    return local_valuation, vowner_trends


def test_presets_evaluation_and_informational_lead_exclusion():
    """All 4 presets evaluate deterministically; NON_RECURRING_RESEARCH_LEAD is informational only."""
    val_rows = [
        # AAA: strong corporate with informational lead only -> passes CBG, DIV, QARP; fails CBF
        _val_row("AAA", pe=_val_cell(12.0, method="P/E_TTM"), pb=_val_cell(1.8, method="P/B")),
        # BBB: cheap P/E (8.0) with value-trap warning -> passes CBF; fails CBG & QARP
        _val_row("BBB", pe=_val_cell(8.0, method="P/E_TTM"), pb=_val_cell(1.5, method="P/B")),
        # CCC: missing P/E, cheap P/B (0.75) + value-trap warning -> passes CBF via OR P/B
        _val_row("CCC", pe=_val_cell(None, method="P/E_TTM"), pb=_val_cell(0.75, method="P/B")),
        # DDD: high P/E (20.0), zero dividend (0.0), good OCF/PAT -> passes CBG, fails DIV & QARP & CBF
        _val_row("DDD", pe=_val_cell(20.0, method="P/E_TTM"), pb=_val_cell(2.5, method="P/B")),
    ]
    trend_rows = [
        _trend_row(
            "AAA",
            pat_yoy=_trend_metric(0.20),
            ocf_pat=_trend_metric(1.10),
            div_ocf=_trend_metric(0.40),
            roe_ttm=_trend_metric(0.22),
            warnings=["NON_RECURRING_RESEARCH_LEAD"],
        ),
        _trend_row(
            "BBB",
            pat_yoy=_trend_metric(-0.10),
            ocf_pat=_trend_metric(0.40),
            div_ocf=_trend_metric(0.90),
            roe_ttm=_trend_metric(0.16),
            warnings=["PROFIT_DECLINE_TTM", "EARNINGS_NOT_BACKED_BY_CASH"],
        ),
        _trend_row(
            "CCC",
            pat_yoy=_trend_metric(0.05),
            ocf_pat=_trend_metric(0.95),
            div_ocf=_trend_metric(0.50),
            roe_ttm=_trend_metric(0.18),
            warnings=["INVENTORY_OUTGROW_REVENUE"],
        ),
        _trend_row(
            "DDD",
            pat_yoy=_trend_metric(0.10),
            ocf_pat=_trend_metric(0.85),
            div_ocf=_trend_metric(0.0),
            roe_ttm=_trend_metric(0.18),
            warnings=[],
        ),
    ]
    lv, vt = _payloads(val_rows, trend_rows)
    out = vrs.build_vowner_research_screen(lv, vt, session=SESSION, repo_root=ROOT)

    assert out["status"] == "AVAILABLE"
    assert out["tier"] == "PROVIDER_RESEARCH"
    assert out["source_class"] == "V-OWNER"
    assert out["attribution"] == "Vietstock Finance (Owner personal account)"
    assert out["knowledge_clock"] == "VENDOR_DATES_ONLY_NOT_PIT"
    assert out["authority"] == "DISPLAY_ONLY_NO_SCORE_NO_RANK_NO_TRADE_INSTRUCTION"
    assert out["ticker_count"] == 4
    assert [r["ticker"] for r in out["rows"]] == ["AAA", "BBB", "CCC", "DDD"]

    by_t = {r["ticker"]: r for r in out["rows"]}

    # AAA has NON_RECURRING_RESEARCH_LEAD only -> value_trap_warning_count == 0
    assert by_t["AAA"]["value_trap_warnings"] == []
    assert by_t["AAA"]["informational_warnings"] == ["NON_RECURRING_RESEARCH_LEAD"]
    assert by_t["AAA"]["presets"]["CASH_BACKED_GROWTH"]["outcome"] == "PASS"
    assert by_t["AAA"]["presets"]["DIVIDEND_COVERED"]["outcome"] == "PASS"
    assert by_t["AAA"]["presets"]["QUALITY_AT_REASONABLE_PRICE"]["outcome"] == "PASS"
    assert by_t["AAA"]["presets"]["CHEAP_BUT_FLAGGED"]["outcome"] == "FAIL"

    # BBB passes CHEAP_BUT_FLAGGED via P/E <= 10 + warnings
    assert by_t["BBB"]["presets"]["CHEAP_BUT_FLAGGED"]["outcome"] == "PASS"
    assert by_t["BBB"]["presets"]["CASH_BACKED_GROWTH"]["outcome"] == "FAIL"
    assert by_t["BBB"]["presets"]["DIVIDEND_COVERED"]["outcome"] == "FAIL"
    assert by_t["BBB"]["presets"]["QUALITY_AT_REASONABLE_PRICE"]["outcome"] == "FAIL"

    # CCC passes CHEAP_BUT_FLAGGED via P/B <= 1 even though P/E is missing
    assert by_t["CCC"]["presets"]["CHEAP_BUT_FLAGGED"]["outcome"] == "PASS"
    assert by_t["CCC"]["presets"]["DIVIDEND_COVERED"]["outcome"] == "PASS"
    assert by_t["CCC"]["presets"]["CASH_BACKED_GROWTH"]["outcome"] == "FAIL"

    # DDD: dividend 0.0 fails > 0; P/E 20 fails <= 15
    assert by_t["DDD"]["presets"]["CASH_BACKED_GROWTH"]["outcome"] == "PASS"
    assert by_t["DDD"]["presets"]["DIVIDEND_COVERED"]["outcome"] == "FAIL"
    assert by_t["DDD"]["presets"]["QUALITY_AT_REASONABLE_PRICE"]["outcome"] == "FAIL"
    assert by_t["DDD"]["presets"]["CHEAP_BUT_FLAGGED"]["outcome"] == "FAIL"

    assert out["preset_pass_tickers"] == {
        "CASH_BACKED_GROWTH": ["AAA", "DDD"],
        "DIVIDEND_COVERED": ["AAA", "CCC"],
        "QUALITY_AT_REASONABLE_PRICE": ["AAA"],
        "CHEAP_BUT_FLAGGED": ["BBB", "CCC"],
    }


def test_missing_and_observe_only_values_never_pass_and_never_treated_as_zero():
    """Observe-only (screen_eligible=False) and missing values yield INSUFFICIENT_DATA, never PASS."""
    val_rows = [
        # PNJ: observe-only P/E 3.36 and P/B 0.8 (price basis unproven) -> NEVER passes QARP or CBF
        _val_row(
            "PNJ",
            pe=_val_cell(3.36, method="P/E_TTM", screen_eligible=False, reasons=[lvi.PRICE_BASIS_UNPROVEN]),
            pb=_val_cell(0.80, method="P/B", screen_eligible=False, reasons=[lvi.PRICE_BASIS_UNPROVEN]),
        ),
        # MISS: not present in L1 at all, and missing dividend & OCF/PAT in L4
    ]
    trend_rows = [
        _trend_row(
            "PNJ",
            pat_yoy=_trend_metric(0.10),
            ocf_pat=_trend_metric(1.0),
            div_ocf=_trend_metric(None, reason="INSUFFICIENT_HISTORY"),
            roe_ttm=_trend_metric(0.20),
            warnings=["INVENTORY_OUTGROW_REVENUE"],
        ),
        _trend_row(
            "MISS",
            pat_yoy=_trend_metric(0.05),
            ocf_pat=_trend_metric(None, reason="INSUFFICIENT_HISTORY"),
            div_ocf=_trend_metric(None, reason="INSUFFICIENT_HISTORY"),
            roe_ttm=_trend_metric(0.20),
            warnings=[],
        ),
    ]
    lv, vt = _payloads(val_rows, trend_rows)
    out = vrs.build_vowner_research_screen(lv, vt, session=SESSION, repo_root=ROOT)
    by_t = {r["ticker"]: r for r in out["rows"]}

    # PNJ observe-only P/E and P/B must NEVER pass CHEAP_BUT_FLAGGED despite having a warning
    cbf = by_t["PNJ"]["presets"]["CHEAP_BUT_FLAGGED"]
    assert cbf["outcome"] == "INSUFFICIENT_DATA"
    assert any("OBSERVE_ONLY_NOT_SCREEN_ELIGIBLE" in (c["reason"] or "") for c in cbf["criteria_results"])
    assert by_t["PNJ"]["valuation"]["pe_ttm"]["observe_only"] is True
    assert by_t["PNJ"]["valuation"]["pe_ttm"]["value"] == 3.36
    # PNJ missing dividend yields INSUFFICIENT_DATA on DIVIDEND_COVERED (not treated as 0 -> FAIL)
    assert by_t["PNJ"]["presets"]["DIVIDEND_COVERED"]["outcome"] == "INSUFFICIENT_DATA"

    # MISS has no L1 row and missing OCF/PAT -> INSUFFICIENT_DATA on CBG, DIV, QARP; FAIL on CBF (0 warnings)
    assert by_t["MISS"]["valuation_matched"] is False
    assert by_t["MISS"]["presets"]["CASH_BACKED_GROWTH"]["outcome"] == "INSUFFICIENT_DATA"
    assert by_t["MISS"]["presets"]["DIVIDEND_COVERED"]["outcome"] == "INSUFFICIENT_DATA"
    assert by_t["MISS"]["presets"]["QUALITY_AT_REASONABLE_PRICE"]["outcome"] == "INSUFFICIENT_DATA"
    assert by_t["MISS"]["presets"]["CHEAP_BUT_FLAGGED"]["outcome"] == "FAIL"


def test_financial_entity_classes_yield_not_applicable_not_fail():
    """Banks/securities/insurers get NOT_APPLICABLE on corporate-OCF presets even when PAT declined."""
    val_rows = [
        _val_row("ACB", entity_class="bank", pe=_val_cell(7.2, method="P/E_TTM"), pb=_val_cell(1.1, method="P/B")),
        _val_row("SSI", entity_class="securities", pe=_val_cell(12.0, method="P/E_TTM"), pb=_val_cell(1.4, method="P/B")),
    ]
    trend_rows = [
        # ACB: bank with negative PAT YoY & PROFIT_DECLINE_TTM -> CBG and DIV must be NOT_APPLICABLE (not FAIL!)
        _trend_row(
            "ACB",
            entity_class="bank",
            pat_yoy=_trend_metric(-0.05),
            roe_ttm=_trend_metric(0.16),
            warnings=["PROFIT_DECLINE_TTM"],
        ),
        # SSI: securities with healthy ROE & P/E <= 15 & no warnings -> passes QARP, N/A on CBG & DIV
        _trend_row(
            "SSI",
            entity_class="securities",
            pat_yoy=_trend_metric(0.25),
            roe_ttm=_trend_metric(0.18),
            warnings=[],
        ),
    ]
    lv, vt = _payloads(val_rows, trend_rows)
    out = vrs.build_vowner_research_screen(lv, vt, session=SESSION, repo_root=ROOT)
    by_t = {r["ticker"]: r for r in out["rows"]}

    assert by_t["ACB"]["presets"]["CASH_BACKED_GROWTH"]["outcome"] == "NOT_APPLICABLE"
    assert by_t["ACB"]["presets"]["DIVIDEND_COVERED"]["outcome"] == "NOT_APPLICABLE"
    assert by_t["ACB"]["presets"]["QUALITY_AT_REASONABLE_PRICE"]["outcome"] == "FAIL"
    assert by_t["ACB"]["presets"]["CHEAP_BUT_FLAGGED"]["outcome"] == "PASS"

    assert by_t["SSI"]["presets"]["CASH_BACKED_GROWTH"]["outcome"] == "NOT_APPLICABLE"
    assert by_t["SSI"]["presets"]["DIVIDEND_COVERED"]["outcome"] == "NOT_APPLICABLE"
    assert by_t["SSI"]["presets"]["QUALITY_AT_REASONABLE_PRICE"]["outcome"] == "PASS"
    assert by_t["SSI"]["presets"]["CHEAP_BUT_FLAGGED"]["outcome"] == "FAIL"


def test_custom_exclude_warnings_preset_rule(tmp_path):
    """Owner-configured exclude_warnings fails only on listed warning codes."""
    cfg = {
        "schema": vrs.PRESETS_SCHEMA,
        "informational_warning_codes": ["NON_RECURRING_RESEARCH_LEAD"],
        "presets": [
            {
                "id": "NO_DEBT_STRESS",
                "label": "No Debt Stress",
                "criteria": [{"metric": "trends.parent_pat_ttm_yoy", "op": ">", "threshold": 0.0}],
                "exclude_warnings": ["DEBT_UP_WHILE_OCF_DOWN"],
            }
        ],
    }
    cfg_path = tmp_path / "presets.json"
    cfg_path.write_text(json.dumps(cfg), encoding="utf-8")
    lv, vt = _payloads(
        [_val_row("AAA"), _val_row("BBB")],
        [
            _trend_row("AAA", pat_yoy=_trend_metric(0.10), warnings=["INVENTORY_OUTGROW_REVENUE"]),
            _trend_row("BBB", pat_yoy=_trend_metric(0.10), warnings=["DEBT_UP_WHILE_OCF_DOWN"]),
        ],
    )
    out = vrs.build_vowner_research_screen(lv, vt, session=SESSION, repo_root=ROOT, config_path=cfg_path)
    by_t = {r["ticker"]: r for r in out["rows"]}
    assert by_t["AAA"]["presets"]["NO_DEBT_STRESS"]["outcome"] == "PASS"
    assert by_t["BBB"]["presets"]["NO_DEBT_STRESS"]["outcome"] == "FAIL"


def test_session_snapshot_or_status_mismatch_returns_unavailable():
    """Session mismatch, snapshot identity mismatch, or non-AVAILABLE input -> UNAVAILABLE."""
    base_val = [_val_row("AAA", pe=_val_cell(10.0))]
    base_tr = [_trend_row("AAA")]

    # Session mismatch
    lv, vt = _payloads(base_val, base_tr, val_session="2026-12-08", trends_session="2026-12-09")
    res = vrs.build_vowner_research_screen(lv, vt, repo_root=ROOT)
    assert res["status"] == "UNAVAILABLE" and res["reason"].startswith("SESSION_MISMATCH") and res["rows"] == []

    # Snapshot identity mismatch
    other_snap = _snap_meta(
        snap_id="vietstock_owner_research_snapshot/v1:" + ("c" * 64) + ":" + ("d" * 64),
        rows_sha="c" * 64,
        facts_sha="d" * 64,
    )
    lv, vt = _payloads(base_val, base_tr, val_snap=_snap_meta(), trends_snap=other_snap)
    res = vrs.build_vowner_research_screen(lv, vt, session=SESSION, repo_root=ROOT)
    assert res["status"] == "UNAVAILABLE" and res["reason"].startswith("VOWNER_SNAPSHOT_IDENTITY_MISMATCH")

    # Missing snapshot identity on L1
    lv, vt = _payloads(base_val, base_tr, val_snap={}, trends_snap=_snap_meta())
    res = vrs.build_vowner_research_screen(lv, vt, session=SESSION, repo_root=ROOT)
    assert res["status"] == "UNAVAILABLE" and res["reason"].startswith("VOWNER_SNAPSHOT_IDENTITY_MISSING")

    # L1 UNAVAILABLE
    lv, vt = _payloads(base_val, base_tr, val_status="UNAVAILABLE")
    res = vrs.build_vowner_research_screen(lv, vt, session=SESSION, repo_root=ROOT)
    assert res["status"] == "UNAVAILABLE" and res["reason"].startswith("LOCAL_VALUATION_INDEX_UNAVAILABLE")

    # L4 UNAVAILABLE
    lv, vt = _payloads(base_val, base_tr, trends_status="UNAVAILABLE")
    res = vrs.build_vowner_research_screen(lv, vt, session=SESSION, repo_root=ROOT)
    assert res["status"] == "UNAVAILABLE" and res["reason"].startswith("VOWNER_TRENDS_UNAVAILABLE")


def test_public_surface_and_unauthorized_rights_denied():
    """PUBLIC_DASHBOARD never receives numeric values; unauthorized LOCAL rights fail closed."""
    lv, vt = _payloads([_val_row("AAA", pe=_val_cell(9.0))], [_trend_row("AAA")])

    direct_pub = vrs.build_vowner_research_screen(lv, vt, session=SESSION, repo_root=ROOT, surface="PUBLIC_DASHBOARD")
    assert direct_pub["status"] == "DENY" and direct_pub["rows"] == []

    local_ok = vrs.build_vowner_research_screen(lv, vt, session=SESSION, repo_root=ROOT, surface="LOCAL")
    assert local_ok["status"] == "AVAILABLE" and local_ok["ticker_count"] == 1

    pub_proj = vrs.project_screen_surface(local_ok, surface="PUBLIC_DASHBOARD", repo_root=ROOT)
    assert pub_proj["status"] == "DENY" and pub_proj["rows"] == [] and pub_proj["ticker_count"] == 0

    generic_pub = project_surface(local_ok, surface="PUBLIC_DASHBOARD")
    assert generic_pub["distribution_status"] == "DENY"
    assert generic_pub["value"] is None

    denied_rights = {"grants": [{"grant_id": OWNER_GRANT, "status": "REVIEWED_ALLOWED", "surfaces": {"LOCAL": "DENY"}}]}
    denied = vrs.build_vowner_research_screen(lv, vt, session=SESSION, repo_root=ROOT, rights=denied_rights)
    assert denied["status"] == "DENY" and denied["rows"] == []


def test_private_owner_surface_stays_ready_when_screen_raises(tmp_path, monkeypatch):
    """Fail-soft parity with L4 HL fix: a defect in L5 degrades to UNAVAILABLE, never fails the surface."""
    runtime, web, output, op_dir = pos_base._make_runtime_fixture(tmp_path)

    def boom(*_args, **_kwargs):
        raise RuntimeError("synthetic_l5_defect")

    monkeypatch.setattr(vrs, "build_vowner_research_screen", boom)
    result = pos_base._materialize(
        session=SESSION,
        runtime_root=runtime,
        web_dir=web,
        output_dir=output,
        operation_dir=op_dir,
        retained_evidence_root=tmp_path / "retained",
        explicit_held_tickers=["HPG"],
        ensure_runtime=False,
        run_dashboard_tools=False,
    )
    assert result["status"] == "READY"
    screen = result["vowner_research_screen"]
    assert screen["status"] == "UNAVAILABLE"
    assert screen["reason"].startswith("VOWNER_SCREEN_COMPUTATION_ERROR:RuntimeError")
    assert screen["ticker_count"] == 0
    saved = json.loads((output / "data/vowner_research_screen.json").read_text(encoding="utf-8"))
    assert saved["rows"] == [] and saved["status"] == "UNAVAILABLE"


def test_private_owner_surface_joins_in_memory_and_mounts_l5_view(tmp_path):
    """End-to-end private surface build joins L1+L4 in memory, writes JSON/JS, and mounts Explore view."""
    runtime, web, output, op_dir = pos_base._make_runtime_fixture(tmp_path)
    (web / "investment-workspace.html").write_text(
        '<!DOCTYPE html><html><head></head><body>'
        '<div id="ws-view-explore" data-ws-view role="tabpanel" aria-labelledby="ws-tab-explore" hidden></div>'
        '</body></html>\n',
        encoding="utf-8",
    )
    retained = tmp_path / "retained"
    snap = l4_base._write_snapshot(retained, l4_base._corp_fixture_rows("HPG"))
    val_ctx = {
        "contract_version": lvi.SOURCE_CONTRACT,
        "artifact_identity": "ctx:l5test",
        "artifact_sha256": "0" * 64,
        "requested_at": f"{SESSION}T15:00:00+07:00",
        "vietstock_owner_snapshot": {k: v for k, v in snap.items() if k != "folder"},
        "records": {
            "HPG": {
                "entity_class": "corporate",
                "share_status": "PROVIDER_REPORTED_LAGGED",
                "methods": {
                    "P/E_TTM": {
                        "value": 9.5,
                        "status": "RESEARCH_USABLE",
                        "tier": "PROVIDER_RESEARCH",
                        "provider": "VietstockOwner",
                        "calculation_basis": "current_market_cap / retained_TTM_parent_profit",
                        "period_end": "2026-09-30",
                        "reporting_period": "2026-Q3",
                        "period_basis": "2026-Q3",
                        "share_basis_date": "2026-08-14",
                        "rights_grant_ids": [OWNER_GRANT],
                        "warnings": [],
                    },
                    "P/B": {
                        "value": 1.3,
                        "status": "RESEARCH_USABLE",
                        "tier": "PROVIDER_RESEARCH",
                        "provider": "VietstockOwner",
                        "calculation_basis": "current_market_cap / reported_equity",
                        "period_end": "2026-09-30",
                        "reporting_period": "2026-Q3",
                        "period_basis": "2026-Q3",
                        "share_basis_date": "2026-08-14",
                        "rights_grant_ids": [OWNER_GRANT],
                        "warnings": [],
                    },
                },
            }
        },
    }
    ctx_path = lvi.source_path(retained, SESSION)
    ctx_path.parent.mkdir(parents=True, exist_ok=True)
    ctx_path.write_text(json.dumps(val_ctx), encoding="utf-8")

    result = pos_base._materialize(
        session=SESSION,
        runtime_root=runtime,
        web_dir=web,
        output_dir=output,
        operation_dir=op_dir,
        retained_evidence_root=retained,
        explicit_held_tickers=["HPG"],
        ensure_runtime=False,
        run_dashboard_tools=False,
    )
    assert result["status"] == "READY"
    assert result["vowner_research_screen"]["status"] == "AVAILABLE"
    assert result["vowner_research_screen"]["ticker_count"] == 1
    assert result["vowner_research_screen"]["valuation_matched_count"] == 1
    assert result["vowner_research_screen"]["view_mounted"] is True

    saved = json.loads((output / "data/vowner_research_screen.json").read_text(encoding="utf-8"))
    assert saved["status"] == "AVAILABLE"
    assert saved["rows"][0]["ticker"] == "HPG"
    assert saved["rows"][0]["valuation"]["pe_ttm"]["value"] == 9.5
    # L7: the fixture's TTM earnings are not backed by cash (L4 EARNINGS_NOT_BACKED_BY_CASH), so the
    # L1 earnings-quality gate keeps the P/E visible but observe-only in the joined screen.
    assert saved["rows"][0]["valuation"]["pe_ttm"]["screen_eligible"] is False
    assert "EARNINGS_QUALITY:EARNINGS_NOT_BACKED_BY_CASH" in saved["rows"][0]["valuation"]["pe_ttm"]["screen_ineligible_reasons"]
    assert saved["rows"][0]["valuation"]["pb"]["screen_eligible"] is True
    l1 = json.loads((output / "data/local_valuation_index.json").read_text(encoding="utf-8"))
    assert l1["earnings_quality_overlay"]["status"] == "APPLIED"
    assert (output / "data/vowner_research_screen.js").read_text(encoding="utf-8").startswith("window.VOWNER_RESEARCH_SCREEN = ")
    assert (output / "assets/js/private-vowner-research-screen.js").is_file()

    html = (output / "investment-workspace.html").read_text(encoding="utf-8")
    assert vrs.MOUNT_MARKER in html
    assert "vowner-screen-section" in html
    assert "private-vowner-research-screen.js" in html
    # Web source directory must never be mutated.
    assert vrs.MOUNT_MARKER not in (web / "investment-workspace.html").read_text(encoding="utf-8")
    # Mount is idempotent.
    assert vrs.mount_vowner_research_screen_view(output) is False


def test_screen_module_stays_out_of_public_publication_paths():
    """Only private_owner_surface imports vowner_research_screen; no public publisher/runtime module does."""
    allowed = {
        "stocklookup_core/decision/private_owner_surface.py",
        "stocklookup_core/decision/vowner_research_screen.py",
    }
    for path in ROOT.rglob("*.py"):
        rel = path.relative_to(ROOT).as_posix()
        if rel.startswith(("tests/", ".")) or "/." in rel or rel in allowed:
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        # Whole-identifier match: a longer name such as a capacity-successor label
        # ("l5_vowner_research_screen_corrective") is not an import of the module.
        assert not re.search(r"(?<![A-Za-z0-9_])vowner_research_screen(?![A-Za-z0-9_])", text), rel


def test_screen_page_speaks_plain_vietnamese_and_never_marks_a_review_list_green():
    js = vrs.VOWNER_SCREEN_JS
    config = json.loads((ROOT / "config/vowner_research_screen_presets.json").read_text(encoding="utf-8"))
    for preset in config["presets"]:
        assert f'{preset["id"]}: ["' in js
    assert 'if (presetId === "CHEAP_BUT_FLAGGED") return outcome === "PASS" ? "bs-amber" : "bs-blue";' in js
    assert '"CBF"' not in js and ">PASS (" not in js
