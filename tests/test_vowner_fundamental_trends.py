"""Unit and integration tests for L4 V-OWNER multi-period fundamental trends and value-trap warnings."""
from __future__ import annotations

import re

import hashlib
import json
from pathlib import Path
from typing import Any

import pytest

import test_private_owner_surface as pos_base
from stocklookup_core.acquisition.vietstock_policy import OWNER_GRANT
from stocklookup_core.decision import private_local_valuation_index as lvi
from stocklookup_core.decision import private_owner_surface as pos
from stocklookup_core.decision import vowner_fundamental_trends as vft
from stocklookup_core.financial import vietstock_owner_export_import as voei
from stocklookup_core.financial import vietstock_owner_snapshot_store as owner_store
from stocklookup_core.valuation.provider_research_valuation import project_surface

ROOT = Path(__file__).resolve().parents[1]
SESSION = pos_base.SESSION


def _json_line(obj: Any) -> bytes:
    return (json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")


def _obs(
    *,
    ticker: str,
    year: int,
    kind: str,
    statement: str,
    item: str,
    value: int | None,
    ms: str | None = None,
    family: str = "corporate",
    consolidation: str = "Hợp nhất",
    unit: str = "1 VND",
    audit_status: str = "Kiểm toán",
    disclosure_date: str = "01-11-2026",
    cell: str | None = None,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    basis = "quarterly_discrete" if kind in {"Q1", "Q2", "Q3", "Q4"} else "cumulative_ytd"
    coord = cell or f"{ticker}_{year}_{kind}_{statement}_{ms or item[:12]}"
    oid = hashlib.sha256(f"{ticker}|{year}|{kind}|{consolidation}|{statement}|{ms}|{item}|{coord}".encode("utf-8")).hexdigest()
    row: dict[str, Any] = {
        "ticker": ticker,
        "period_label": f"{kind}/{year}",
        "period_kind": kind,
        "period_basis": basis,
        "period_year": year,
        "consolidation": consolidation,
        "unit": unit,
        "statement": statement,
        "statement_family": family,
        "item": item,
        "parent_label": "",
        "printed_ms_code": ms,
        "value": value,
        "native_text": "" if value is None else str(value),
        "is_blank": value is None,
        "audit_status": audit_status,
        "auditor": "Big4",
        "audit_opinion": "Chấp nhận toàn phần",
        "vendor_disclosure_date": disclosure_date,
        "vendor_publish_date": disclosure_date,
        "vendor_audit_sign_date": disclosure_date,
        "vendor_data_updated": "01-11-2026",
        "source": "VietstockOwner",
        "source_class": "V-OWNER",
        "source_file": "sha256:" + ("a" * 64) + ".xlsx",
        "source_sha256": "a" * 64,
        "source_sheet": statement,
        "source_cell": coord,
        "observation_id": oid,
        "extractor_version": voei.EXTRACTOR_VERSION,
        "reason_codes": [],
    }
    if extra:
        row.update(extra)
    return row


def _write_snapshot(retained_root: Path, observations: list[dict[str, Any]]) -> dict[str, Any]:
    """Write a verified content-addressed V-OWNER snapshot directory under retained_root."""
    derived = voei.derive_research_facts(observations)
    rows_raw = b"".join(_json_line(r) for r in observations)
    facts_raw = b"".join(_json_line(f) for f in derived["facts"])
    conflicts_raw = b"".join(_json_line(c) for c in derived["conflicts"])
    rows_sha = hashlib.sha256(rows_raw).hexdigest()
    facts_sha = hashlib.sha256(facts_raw).hexdigest()
    conflicts_sha = hashlib.sha256(conflicts_raw).hexdigest()
    snap_sha = hashlib.sha256((rows_sha + facts_sha).encode("utf-8")).hexdigest()
    manifest = {
        "snapshot_sha256": snap_sha,
        "source_sha256": "a" * 64,
        "source_sha256s": ["a" * 64],
        "snapshot_kind": "SOURCE",
        "extractor_version": voei.EXTRACTOR_VERSION,
        "rows_sha256": rows_sha,
        "facts_sha256": facts_sha,
        "conflicts_sha256": conflicts_sha,
        "observation_count": len(observations),
        "fact_count": len(derived["facts"]),
        "conflict_count": len(derived["conflicts"]),
        "source_class": "V-OWNER",
        "tier": voei.TIER,
        "knowledge_clock": "VENDOR_DATES_ONLY_NOT_PIT",
        "projection": "LOCAL_ONLY",
        "normalized_long_contract": "structured_financial_research_input/v1",
    }
    folder = retained_root / owner_store.STORE_RELATIVE_ROOT / rows_sha
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "observations.jsonl").write_bytes(rows_raw)
    (folder / "research_facts.jsonl").write_bytes(facts_raw)
    (folder / "conflicts.jsonl").write_bytes(conflicts_raw)
    (folder / "manifest.json").write_bytes(_json_line(manifest))
    return {
        "snapshot_identity": owner_store.snapshot_identity(rows_sha, facts_sha),
        "rows_sha256": rows_sha,
        "facts_sha256": facts_sha,
        "extractor_version": voei.EXTRACTOR_VERSION,
        "source_class": "V-OWNER",
        "knowledge_clock": "VENDOR_DATES_ONLY_NOT_PIT",
        "rights_grant_id": OWNER_GRANT,
        "relative_path": f"{owner_store.STORE_RELATIVE_ROOT}/{rows_sha}",
        "selection_source": "EXPLICIT_PIN",
        "folder": folder,
    }


def _corp_fixture_rows(
    ticker: str,
    *,
    consolidation: str = "Hợp nhất",
    rev_24_fy: int = 1000,
    rev_24_9m: int = 750,
    rev_25_fy: int = 1200,
    rev_25_9m: int = 900,
    rev_25_q3: int = 300,
    rev_26_9m: int = 1000,
    rev_26_q3: int = 350,
    pat_24_fy: int = 100,
    pat_24_9m: int = 70,
    pat_25_fy: int = 120,
    pat_25_9m: int = 90,
    pat_25_q3: int = 30,
    pat_26_9m: int = 70,
    pat_26_q3: int = 20,
    ocf_24_fy: int = 120,
    ocf_24_q1: int = 25,
    ocf_24_6m: int = 55,
    ocf_24_9m: int = 90,
    ocf_25_fy: int = 100,
    ocf_25_q1: int = 20,
    ocf_25_6m: int = 45,
    ocf_25_9m: int = 80,
    ocf_26_q1: int = 5,
    ocf_26_6m: int = 15,
    ocf_26_9m: int = 20,
    debt_s_25: int = 200,
    debt_l_25: int | None = 100,
    debt_s_26: int = 300,
    debt_l_26: int | None = 150,
    recv_25: int = 100,
    recv_26: int = 150,
    inv_25: int = 100,
    inv_26: int = 160,
    eq_25: int = 500,
    eq_26: int = 600,
    nci_25: int = 20,
    nci_26: int = 20,
    div_25_fy: int | None = -60,
    div_25_9m: int | None = -40,
    div_26_9m: int | None = -50,
    include_charter_capital: bool = True,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    # IS revenue + parent PAT (FY, 9M, Q3)
    for yr, kind, val in (
        (2024, "9M", rev_24_9m), (2024, "FY", rev_24_fy),
        (2025, "Q3", rev_25_q3), (2025, "9M", rev_25_9m), (2025, "FY", rev_25_fy),
        (2026, "Q3", rev_26_q3), (2026, "9M", rev_26_9m),
    ):
        rows.append(_obs(ticker=ticker, year=yr, kind=kind, statement="IS",
                         item="3. Doanh thu thuần về bán hàng và cung cấp dịch vụ", ms="10",
                         value=val, consolidation=consolidation))
    for yr, kind, val in (
        (2024, "9M", pat_24_9m), (2024, "FY", pat_24_fy),
        (2025, "Q3", pat_25_q3), (2025, "9M", pat_25_9m), (2025, "FY", pat_25_fy),
        (2026, "Q3", pat_26_q3), (2026, "9M", pat_26_9m),
    ):
        rows.append(_obs(ticker=ticker, year=yr, kind=kind, statement="IS",
                         item="Lợi nhuận sau thuế của cổ đông của Công ty mẹ",
                         value=val, consolidation=consolidation))
    # CF OCF (YTD only: Q1, 6M, 9M, FY — no standalone Q2/Q3/Q4)
    for yr, kind, val in (
        (2024, "Q1", ocf_24_q1), (2024, "6M", ocf_24_6m), (2024, "9M", ocf_24_9m), (2024, "FY", ocf_24_fy),
        (2025, "Q1", ocf_25_q1), (2025, "6M", ocf_25_6m), (2025, "9M", ocf_25_9m), (2025, "FY", ocf_25_fy),
        (2026, "Q1", ocf_26_q1), (2026, "6M", ocf_26_6m), (2026, "9M", ocf_26_9m),
    ):
        rows.append(_obs(ticker=ticker, year=yr, kind=kind, statement="CF",
                         item="Lưu chuyển tiền thuần từ hoạt động kinh doanh", ms="20",
                         value=val, consolidation=consolidation))
    # CF dividends paid
    for yr, kind, val in ((2025, "9M", div_25_9m), (2025, "FY", div_25_fy), (2026, "9M", div_26_9m)):
        if val is not None:
            rows.append(_obs(ticker=ticker, year=yr, kind=kind, statement="CF",
                             item="6. Cổ tức, lợi nhuận đã trả cho chủ sở hữu", ms="36",
                             value=val, consolidation=consolidation))
    # BS stock items at 2025 Q3 and 2026 Q3
    for yr, ds, dl, rc, iv, eq, nci in (
        (2025, debt_s_25, debt_l_25, recv_25, inv_25, eq_25, nci_25),
        (2026, debt_s_26, debt_l_26, recv_26, inv_26, eq_26, nci_26),
    ):
        rows.append(_obs(ticker=ticker, year=yr, kind="Q3", statement="BS",
                         item="11. Vay và nợ thuê tài chính ngắn hạn", ms="321", value=ds, consolidation=consolidation))
        rows.append(_obs(ticker=ticker, year=yr, kind="Q3", statement="BS",
                         item="9. Vay và nợ thuê tài chính dài hạn", ms="339", value=dl, consolidation=consolidation))
        rows.append(_obs(ticker=ticker, year=yr, kind="Q3", statement="BS",
                         item="1. Phải thu ngắn hạn của khách hàng", ms="131", value=rc, consolidation=consolidation))
        rows.append(_obs(ticker=ticker, year=yr, kind="Q3", statement="BS",
                         item="IV. Hàng tồn kho", ms="140", value=iv, consolidation=consolidation))
        rows.append(_obs(ticker=ticker, year=yr, kind="Q3", statement="BS",
                         item="D. VỐN CHỦ SỞ HỮU", ms="400", value=eq, consolidation=consolidation))
        rows.append(_obs(ticker=ticker, year=yr, kind="Q3", statement="BS",
                         item="13. Lợi ích cổ đông không kiểm soát", value=nci, consolidation=consolidation))
        if include_charter_capital:
            # Charter capital must NEVER be divided by 10,000 to fabricate share count.
            rows.append(_obs(ticker=ticker, year=yr, kind="Q3", statement="BS",
                             item="- Cổ phiếu phổ thông có quyền biểu quyết", ms="411a",
                             value=1_000_000_000_000 if yr == 2025 else 2_000_000_000_000,
                             consolidation=consolidation))
    return rows


def test_growth_ytd_bridge_warnings_and_provenance(tmp_path):
    """Verify R3b TTM, YTD-to-discrete CF bridge, growth, all corporate value-trap warnings, and provenance."""
    # AAA triggers PROFIT_DECLINE_TTM, EARNINGS_NOT_BACKED_BY_CASH, RECEIVABLES_OUTGROW_REVENUE,
    # INVENTORY_OUTGROW_REVENUE, DEBT_UP_WHILE_OCF_DOWN, DIVIDEND_NOT_COVERED_BY_OCF, and NON_RECURRING_RESEARCH_LEAD.
    obs = _corp_fixture_rows("HPG")
    pin = _write_snapshot(tmp_path, obs)

    payload = vft.build_vowner_fundamental_trends(
        tmp_path,
        "2026-12-09",
        repo_root=ROOT,
        session_pin=pin,
        entity_profiles={"HPG": "corporate"},
    )
    assert payload["status"] == "AVAILABLE"
    assert payload["tier"] == "PROVIDER_RESEARCH"
    assert payload["source_class"] == "V-OWNER"
    assert payload["attribution"] == "Vietstock Finance (Owner personal account)"
    assert payload["knowledge_clock"] == "VENDOR_DATES_ONLY_NOT_PIT"
    assert payload["authority"] == "DISPLAY_ONLY_NO_SCORE_NO_RANK_NO_TRADE_INSTRUCTION"
    assert payload["publication_surface"] == "LOCAL"
    assert payload["ticker_count"] == 1

    row = payload["rows"][0]
    assert row["ticker"] == "HPG"
    assert row["statement_scope"] == "consolidated"
    assert row["latest_period"] == "2026-Q3"

    # YTD-to-discrete CF bridge:
    # 2025-Q2 = 6M(45) - Q1(20) = 25; 2025-Q3 = 9M(80) - 6M(45) = 35; 2025-Q4 = FY(100) - 9M(80) = 20
    ocf_periods = row["series"]["operating_cash_flow"]["periods"]
    assert ocf_periods["2025-Q1"]["value"] == 20
    assert ocf_periods["2025-Q1"]["method"] == "REPORTED_STANDALONE_QUARTER"
    assert ocf_periods["2025-Q2"]["value"] == 25
    assert ocf_periods["2025-Q2"]["method"] == "YTD_DIFF_6M_MINUS_Q1"
    assert len(ocf_periods["2025-Q2"]["observation_ids"]) == 2
    assert ocf_periods["2025-Q3"]["value"] == 35
    assert ocf_periods["2025-Q3"]["method"] == "YTD_DIFF_9M_MINUS_6M"
    assert ocf_periods["2025-Q4"]["value"] == 20
    assert ocf_periods["2025-Q4"]["method"] == "YTD_DIFF_FY_MINUS_9M"
    assert ocf_periods["2026-Q2"]["value"] == 10
    assert ocf_periods["2026-Q3"]["value"] == 5

    # R3b TTM:
    # rev_ttm_curr = 1200 + 1000 - 900 = 1300; rev_ttm_prev = 1000 + 900 - 750 = 1150
    # pat_ttm_curr = 120 + 70 - 90 = 100; pat_ttm_prev = 100 + 90 - 70 = 120 -> YoY = -20/120 = -0.166667
    # ocf_ttm_curr = 100 + 20 - 80 = 40; ocf_ttm_prev = 120 + 80 - 90 = 110 -> YoY = -70/110 = -0.636364
    # div_ttm_curr = -60 + (-50) - (-40) = -70 -> outflow = 70 -> div/ocf = 70/40 = 1.75
    # parent_equity: 2025-Q3 = 500-20 = 480; 2026-Q3 = 600-20 = 580; avg = 530 -> ROE = 100/530
    m = row["metrics"]
    assert m["revenue_ttm_yoy"]["value"] == pytest.approx((1300 - 1150) / 1150, abs=1e-5)
    assert m["parent_pat_ttm_yoy"]["value"] == pytest.approx((100 - 120) / 120, abs=1e-5)
    assert m["revenue_fy_yoy"]["value"] == pytest.approx((1200 - 1000) / 1000, abs=1e-5)
    assert m["parent_pat_fy_yoy"]["value"] == pytest.approx((120 - 100) / 100, abs=1e-5)
    assert m["revenue_latest_q_yoy"]["value"] == pytest.approx((350 - 300) / 300, abs=1e-5)
    assert m["parent_pat_latest_q_yoy"]["value"] == pytest.approx((20 - 30) / 30, abs=1e-5)
    assert m["ocf_to_parent_pat_ttm"]["value"] == pytest.approx(40 / 100, abs=1e-5)
    assert m["debt_yoy"]["value"] == pytest.approx((450 - 300) / 300, abs=1e-5)
    assert m["ocf_ttm_yoy"]["value"] == pytest.approx((40 - 110) / 110, abs=1e-5)
    assert m["receivables_yoy"]["value"] == pytest.approx(0.5, abs=1e-5)
    assert m["inventory_yoy"]["value"] == pytest.approx(0.6, abs=1e-5)
    assert m["cash_dividends_paid_to_ocf_ttm"]["value"] == pytest.approx(70 / 40, abs=1e-5)
    assert m["roe_ttm"]["value"] == pytest.approx(100 / 530, abs=1e-5)
    assert m["roe_ttm"]["equity_definition"] == "PARENT_EQUITY_EXCLUDES_NCI"
    # Every available metric preserves source observation_ids
    assert len(m["parent_pat_ttm_yoy"]["observation_ids"]) >= 4

    # Charter capital (411a doubled!) MUST NOT fabricate share count or trigger DILUTION.
    assert row["series"]["share_count"]["periods"]["2026-Q3"]["value"] is None
    assert row["series"]["share_count"]["periods"]["2026-Q3"]["reason"] == "NO_QUALIFIED_SHARE_COUNT_BASIS_IN_VOWNER_EXPORT"
    assert row["warning_checks"]["DILUTION"]["status"] == "INSUFFICIENT_HISTORY"

    expected_warnings = {
        "PROFIT_DECLINE_TTM",
        "EARNINGS_NOT_BACKED_BY_CASH",
        "RECEIVABLES_OUTGROW_REVENUE",
        "INVENTORY_OUTGROW_REVENUE",
        "DEBT_UP_WHILE_OCF_DOWN",
        "DIVIDEND_NOT_COVERED_BY_OCF",
        "NON_RECURRING_RESEARCH_LEAD",
    }
    assert set(row["warnings"]) == expected_warnings
    assert row["non_recurring_leads"] and "4,915.6B" in row["non_recurring_leads"][0]["source_pointer"]


def test_entity_class_not_applicable_and_separate_statement_fallback(tmp_path):
    """Banks/securities/insurers get NOT_APPLICABLE_ENTITY_CLASS on corporate OCF/WC checks; separate fallback labeled."""
    bank_rows = [
        _obs(ticker="ACB", year=2024, kind="9M", statement="IS", family="bank", consolidation="Riêng",
             item="I. Thu nhập lãi thuần (1-2)", value=1000),
        _obs(ticker="ACB", year=2024, kind="FY", statement="IS", family="bank", consolidation="Riêng",
             item="I. Thu nhập lãi thuần (1-2)", value=1400),
        _obs(ticker="ACB", year=2025, kind="9M", statement="IS", family="bank", consolidation="Riêng",
             item="I. Thu nhập lãi thuần (1-2)", value=1100),
        _obs(ticker="ACB", year=2025, kind="FY", statement="IS", family="bank", consolidation="Riêng",
             item="I. Thu nhập lãi thuần (1-2)", value=1500),
        _obs(ticker="ACB", year=2026, kind="9M", statement="IS", family="bank", consolidation="Riêng",
             item="I. Thu nhập lãi thuần (1-2)", value=1200),
        _obs(ticker="ACB", year=2024, kind="9M", statement="IS", family="bank", consolidation="Riêng",
             item="XV. Lợi nhuận sau thuế của cổ đông của Ngân hàng mẹ (XIII-XIV)", value=600),
        _obs(ticker="ACB", year=2024, kind="FY", statement="IS", family="bank", consolidation="Riêng",
             item="XV. Lợi nhuận sau thuế của cổ đông của Ngân hàng mẹ (XIII-XIV)", value=800),
        _obs(ticker="ACB", year=2025, kind="9M", statement="IS", family="bank", consolidation="Riêng",
             item="XV. Lợi nhuận sau thuế của cổ đông của Ngân hàng mẹ (XIII-XIV)", value=650),
        _obs(ticker="ACB", year=2025, kind="FY", statement="IS", family="bank", consolidation="Riêng",
             item="XV. Lợi nhuận sau thuế của cổ đông của Ngân hàng mẹ (XIII-XIV)", value=900),
        _obs(ticker="ACB", year=2026, kind="9M", statement="IS", family="bank", consolidation="Riêng",
             item="XV. Lợi nhuận sau thuế của cổ đông của Ngân hàng mẹ (XIII-XIV)", value=700),
        _obs(ticker="ACB", year=2025, kind="Q3", statement="BS", family="bank", consolidation="Riêng",
             item="VIII. Vốn và các quỹ", value=5000),
        _obs(ticker="ACB", year=2026, kind="Q3", statement="BS", family="bank", consolidation="Riêng",
             item="VIII. Vốn và các quỹ", value=6000),
    ]
    pin = _write_snapshot(tmp_path, bank_rows)
    payload = vft.build_vowner_fundamental_trends(
        tmp_path, "2026-12-09", repo_root=ROOT, session_pin=pin,
        entity_profiles={"ACB": "bank"},
    )
    row = payload["rows"][0]
    assert row["entity_class"] == "bank"
    assert row["statement_scope"] == "separate"
    assert row["statement_scope_note"] == "SEPARATE_FALLBACK_NO_CONSOLIDATED_STATEMENTS"
    for check in (
        "EARNINGS_NOT_BACKED_BY_CASH",
        "RECEIVABLES_OUTGROW_REVENUE",
        "INVENTORY_OUTGROW_REVENUE",
        "DEBT_UP_WHILE_OCF_DOWN",
        "DIVIDEND_NOT_COVERED_BY_OCF",
    ):
        assert row["warning_checks"][check]["status"] == vft.NOT_APPLICABLE_ENTITY_CLASS
    assert row["metrics"]["ocf_to_parent_pat_ttm"]["status"] == vft.NOT_APPLICABLE_ENTITY_CLASS
    assert row["metrics"]["receivables_vs_revenue_spread"]["status"] == vft.NOT_APPLICABLE_ENTITY_CLASS
    assert row["metrics"]["inventory_vs_revenue_spread"]["status"] == vft.NOT_APPLICABLE_ENTITY_CLASS
    # Bank ROE and PROFIT_DECLINE_TTM still work cleanly (950 / 5500)
    assert row["metrics"]["roe_ttm"]["value"] == pytest.approx(950 / 5500, abs=1e-5)
    assert row["metrics"]["roe_ttm"]["equity_definition"] == "TOTAL_OWNERS_EQUITY_AS_REPORTED_INCLUDES_NCI_WHERE_PRESENT"
    assert row["warning_checks"]["PROFIT_DECLINE_TTM"]["status"] == "CLEAR"
    assert row["warnings"] == []


def test_missing_inputs_never_become_zero_and_unknown_entity_fails_closed(tmp_path):
    """Blank long-term debt (line 339), missing dividends, and unknown entity class produce null/INSUFFICIENT_HISTORY."""
    obs = _corp_fixture_rows(
        "XYZ",
        debt_l_25=None,
        debt_l_26=None,
        div_25_fy=None,
        div_25_9m=None,
        div_26_9m=None,
    )
    pin = _write_snapshot(tmp_path, obs)
    # 1. Corporate with blank 339 and missing dividends -> never zero.
    corp_out = vft.build_vowner_fundamental_trends(
        tmp_path, "2026-12-09", repo_root=ROOT, session_pin=pin,
        entity_profiles={"XYZ": "corporate"},
    )
    row = corp_out["rows"][0]
    assert row["series"]["interest_bearing_debt"]["periods"]["2026-Q3"]["value"] is None
    assert row["series"]["interest_bearing_debt"]["periods"]["2026-Q3"]["reason"] == "LONG_TERM_BORROWINGS_LINE_339_BLANK_NOT_ASSUMED_ZERO"
    assert row["metrics"]["debt_yoy"]["value"] is None
    assert row["warning_checks"]["DEBT_UP_WHILE_OCF_DOWN"]["status"] == "INSUFFICIENT_HISTORY"
    assert row["metrics"]["cash_dividends_paid_to_ocf_ttm"]["value"] is None
    assert row["warning_checks"]["DIVIDEND_NOT_COVERED_BY_OCF"]["status"] == "INSUFFICIENT_HISTORY"

    # 2. Unknown entity class (not in entity_profiles) -> never guesses corporate from name!
    unk_out = vft.build_vowner_fundamental_trends(
        tmp_path, "2026-12-09", repo_root=ROOT, session_pin=pin,
        entity_profiles={},
    )
    unk_row = unk_out["rows"][0]
    assert unk_row["entity_class"] == "unknown"
    assert unk_row["warning_checks"]["EARNINGS_NOT_BACKED_BY_CASH"]["status"] == "INSUFFICIENT_HISTORY"
    assert unk_row["warning_checks"]["EARNINGS_NOT_BACKED_BY_CASH"]["reason"] == "ENTITY_CLASS_UNRESOLVED"


def test_qualified_share_count_triggers_dilution(tmp_path):
    """DILUTION triggers ONLY when a qualified share count basis exists and increases > 5% YoY."""
    obs = _corp_fixture_rows("DIL")
    pin = _write_snapshot(tmp_path, obs)
    qualified_shares = {
        "DIL": {
            "2025-Q3": {"value": 100_000_000, "basis_qualified": True, "share_basis": "OFFICIAL_VSDC_REGISTERED", "observation_ids": ["sh_25"]},
            "2026-Q3": {"value": 112_000_000, "basis_qualified": True, "share_basis": "OFFICIAL_VSDC_REGISTERED", "observation_ids": ["sh_26"]},
        }
    }
    payload = vft.build_vowner_fundamental_trends(
        tmp_path, "2026-12-09", repo_root=ROOT, session_pin=pin,
        entity_profiles={"DIL": "corporate"},
        share_count_series=qualified_shares,
    )
    row = payload["rows"][0]
    assert row["metrics"]["share_count_change_yoy"]["value"] == pytest.approx(0.12, abs=1e-6)
    assert row["warning_checks"]["DILUTION"]["status"] == "TRIGGERED"
    assert "DILUTION" in row["warnings"]
    assert row["series"]["share_count"]["periods"]["2026-Q3"]["observation_ids"] == ["sh_26"]


def test_session_pin_is_strictly_honored_over_active_snapshot_pointer(tmp_path):
    """When a session_pin is supplied, ACTIVE_SNAPSHOT.json is NOT re-resolved."""
    snap_a = _write_snapshot(tmp_path, _corp_fixture_rows("AAA", pat_26_9m=150))
    snap_b = _write_snapshot(tmp_path, _corp_fixture_rows("BBB", pat_26_9m=200))
    # Point ACTIVE_SNAPSHOT.json to snap_b
    pointer = {
        "schema": owner_store.ACTIVE_POINTER_SCHEMA,
        "enabled": True,
        "source_class": "V-OWNER",
        "rights_grant_id": OWNER_GRANT,
        "knowledge_clock": "VENDOR_DATES_ONLY_NOT_PIT",
        "extractor_version": voei.EXTRACTOR_VERSION,
        "rows_sha256": snap_b["rows_sha256"],
        "facts_sha256": snap_b["facts_sha256"],
        "snapshot_identity": snap_b["snapshot_identity"],
        "relative_path": snap_b["relative_path"],
        "activated_at": "2026-12-09T12:00:00+07:00",
    }
    ptr_path = owner_store.active_pointer_path(tmp_path)
    ptr_path.write_text(json.dumps(pointer), encoding="utf-8")

    # Passing session_pin=snap_a MUST load AAA (not BBB from ACTIVE_SNAPSHOT.json)
    out = vft.build_vowner_fundamental_trends(
        tmp_path, "2026-12-09", repo_root=ROOT, session_pin=snap_a,
        entity_profiles={"AAA": "corporate", "BBB": "corporate"},
    )
    assert out["status"] == "AVAILABLE"
    assert [r["ticker"] for r in out["rows"]] == ["AAA"]
    assert out["source"]["vietstock_owner_snapshot"]["rows_sha256"] == snap_a["rows_sha256"]
    assert out["source"]["vietstock_owner_snapshot"]["session_frozen"] is True


def test_public_surface_redaction_and_fail_closed_rights(tmp_path):
    """PUBLIC_DASHBOARD receives zero V-OWNER values both directly and via projection helpers."""
    pin = _write_snapshot(tmp_path, _corp_fixture_rows("FPT"))

    # 1. Direct build for PUBLIC_DASHBOARD fails closed with DENY and empty rows
    pub_direct = vft.build_vowner_fundamental_trends(
        tmp_path, "2026-12-09", repo_root=ROOT, session_pin=pin,
        entity_profiles={"FPT": "corporate"}, surface="PUBLIC_DASHBOARD",
    )
    assert pub_direct["status"] == "DENY"
    assert pub_direct["distribution_status"] == "DENY"
    assert pub_direct["rows"] == [] and pub_direct["ticker_count"] == 0

    # 2. Local payload projected to PUBLIC_DASHBOARD via project_trends_surface AND provider_research_valuation.project_surface
    local_out = vft.build_vowner_fundamental_trends(
        tmp_path, "2026-12-09", repo_root=ROOT, session_pin=pin,
        entity_profiles={"FPT": "corporate"}, surface="LOCAL",
    )
    assert local_out["status"] == "AVAILABLE"
    pub_proj = vft.project_trends_surface(local_out, surface="PUBLIC_DASHBOARD")
    assert pub_proj["distribution_status"] == "DENY" and pub_proj["rows"] == []

    prv_proj = project_surface(local_out, surface="PUBLIC_DASHBOARD")
    assert prv_proj["distribution_status"] == "DENY"
    assert prv_proj["value"] is None

    # 3. Denied LOCAL rights fail closed
    denied_rights = {"schema": "provider_research_valuation_rights/v1", "grants": []}
    denied_out = vft.build_vowner_fundamental_trends(
        tmp_path, "2026-12-09", repo_root=ROOT, session_pin=pin,
        rights=denied_rights, entity_profiles={"FPT": "corporate"},
    )
    assert denied_out["status"] == "DENY" and denied_out["rows"] == []


def test_private_owner_surface_writes_and_mounts_trends_next_to_l1(tmp_path):
    """materialize_private_owner_surface writes data/vowner_fundamental_trends.json/.js and mounts UI in private Explore."""
    runtime, web, output, op_dir = pos_base._make_runtime_fixture(tmp_path)
    (web / lvi.MOUNT_PAGE).write_text(
        '<!DOCTYPE html><html><head></head><body><main class="vs-content">'
        + lvi.MOUNT_ANCHOR
        + '</div></main><script src="data/build_info.js?v=old" defer></script></body></html>\n',
        encoding="utf-8",
    )
    web_before = {p.relative_to(web).as_posix(): p.read_bytes() for p in web.rglob("*") if p.is_file()}

    retained = tmp_path / "retained"
    snap_pin = _write_snapshot(retained, _corp_fixture_rows("HPG"))
    # Write a minimal L1 valuation context carrying the frozen vietstock_owner_snapshot pin
    ctx_path = lvi.source_path(retained, SESSION)
    ctx_path.parent.mkdir(parents=True, exist_ok=True)
    ctx_payload = {
        "artifact_identity": "ctx:test",
        "artifact_sha256": "0" * 64,
        "contract_version": lvi.SOURCE_CONTRACT,
        "requested_at": f"{SESSION}T15:00:00+07:00",
        "vietstock_owner_snapshot": {k: v for k, v in snap_pin.items() if k != "folder"},
        "records": {
            "HPG": {
                "entity_class": "corporate",
                "share_status": "PROVIDER_REPORTED_LAGGED",
                "methods": {
                    "ROE_TTM": {
                        "value": 0.2,
                        "status": "RESEARCH_USABLE",
                        "tier": "PROVIDER_RESEARCH",
                        "provider": "VietstockOwner",
                        "period_end": "2026-09-30",
                        "reporting_period": "2026-Q3",
                        "rights_grant_ids": [OWNER_GRANT],
                    }
                },
            }
        },
    }
    ctx_path.write_text(json.dumps(ctx_payload), encoding="utf-8")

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
    assert result["vowner_fundamental_trends"]["status"] == "AVAILABLE"
    assert result["vowner_fundamental_trends"]["ticker_count"] == 1
    assert result["vowner_fundamental_trends"]["view_mounted"] is True

    trends_json = json.loads((output / "data/vowner_fundamental_trends.json").read_text(encoding="utf-8"))
    assert trends_json["ticker_count"] == 1
    assert trends_json["rows"][0]["ticker"] == "HPG"
    assert trends_json["source"]["vietstock_owner_snapshot"]["session_frozen"] is True
    assert (output / "data/vowner_fundamental_trends.js").read_text(encoding="utf-8").startswith(
        "window.VOWNER_FUNDAMENTAL_TRENDS = "
    )

    build_info = json.loads((output / "data/build_info.json").read_text(encoding="utf-8"))
    assert build_info["vowner_fundamental_trends"]["status"] == "AVAILABLE"
    assert build_info["vowner_fundamental_trends"]["ticker_count"] == 1

    html = (output / vft.MOUNT_PAGE).read_text(encoding="utf-8")
    assert lvi.MOUNT_MARKER in html and vft.MOUNT_MARKER in html
    assert html.index("tblVownerTrends") > html.index("tblLocalValuation")
    assert f"private-vowner-fundamental-trends.js?v={build_info['build_id']}" in html
    js = (output / "assets/js/private-vowner-fundamental-trends.js").read_text(encoding="utf-8")
    assert "if (!isLocalSurface()) return;" in js

    # Public web_dir untouched & idempotent re-mount
    web_after = {p.relative_to(web).as_posix(): p.read_bytes() for p in web.rglob("*") if p.is_file()}
    assert web_after == web_before
    assert vft.mount_vowner_fundamental_trends_view(output) is False


def test_trends_module_stays_out_of_public_publication_paths():
    """Only private_owner_surface imports vowner_fundamental_trends; no public publisher/runtime module does."""
    allowed = {
        "stocklookup_core/decision/private_owner_surface.py",
        "stocklookup_core/decision/vowner_fundamental_trends.py",
        # Private LOCAL L7 reuses L4 pure earnings-quality checks.
        "stocklookup_core/decision/private_local_valuation_index.py",
        # Private LOCAL L5 table shares the on-demand loader.
        "stocklookup_core/decision/vowner_research_screen.py",
        # Private on-demand FY report (P2) reuses the L4 private observation stream; never published.
        "stocklookup_core/decision/vowner_fy_cash_quality.py",
    }
    for path in ROOT.rglob("*.py"):
        rel = path.relative_to(ROOT).as_posix()
        if rel.startswith(("tests/", ".")) or "/." in rel or rel in allowed:
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        # Whole-identifier match: a longer name such as a capacity-successor label
        # ("l5_vowner_fundamental_trends_corrective") is not an import of the module.
        assert not re.search(r"(?<![A-Za-z0-9_])vowner_fundamental_trends(?![A-Za-z0-9_])", text), rel


def test_private_owner_surface_stays_ready_when_trends_computation_fails(tmp_path, monkeypatch):
    """HL review: a defect in the display-only trends panel degrades to UNAVAILABLE, never fails the surface."""
    runtime, web, output, op_dir = pos_base._make_runtime_fixture(tmp_path)

    def boom(*_args, **_kwargs):
        raise ZeroDivisionError("synthetic")

    monkeypatch.setattr(vft, "build_vowner_fundamental_trends", boom)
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
    trends = result["vowner_fundamental_trends"]
    assert trends["status"] == "UNAVAILABLE"
    assert trends["reason"].startswith("VOWNER_TRENDS_COMPUTATION_ERROR:ZeroDivisionError")
    assert trends["ticker_count"] == 0
    saved = json.loads((output / "data/vowner_fundamental_trends.json").read_text(encoding="utf-8"))
    assert saved["rows"] == []
