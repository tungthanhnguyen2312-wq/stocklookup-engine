"""Tests for Phase 2A: DLCK-VN B1 (N24/G21), B2 (bank sector diagnostics), and D1 (Private Owner Workbench)."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from stocklookup_core.acquisition.vietstock_policy import OWNER_GRANT  # noqa: E402
from stocklookup_core.decision import private_owner_surface as pos  # noqa: E402
from stocklookup_core.decision import vowner_fundamental_trends as vft  # noqa: E402
from stocklookup_core.financial import vietstock_owner_export_import as voei  # noqa: E402
from stocklookup_core.financial import vietstock_owner_snapshot_store as owner_store  # noqa: E402


def _json_line(obj: dict) -> bytes:
    return (json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")


def _obs(
    ticker: str,
    year: int,
    kind: str,
    statement: str,
    item: str,
    value: int | float | None,
    *,
    family: str = "corporate",
    ms: str | None = None,
    unit: str = "1 VND",
    extra: dict | None = None,
) -> dict:
    basis = "quarterly_discrete" if kind in {"Q1", "Q2", "Q3", "Q4"} else "cumulative_ytd"
    coord = f"{ticker}_{year}_{kind}_{statement}_{ms or item[:16]}"
    oid = hashlib.sha256(f"{ticker}|{year}|{kind}|Hợp nhất|{statement}|{ms}|{item}|{coord}".encode("utf-8")).hexdigest()
    row = {
        "ticker": ticker,
        "period_label": f"{kind}/{year}",
        "period_kind": kind,
        "period_basis": basis,
        "period_year": year,
        "consolidation": "Hợp nhất",
        "unit": unit,
        "statement": statement,
        "statement_family": family,
        "item": item,
        "parent_label": "",
        "printed_ms_code": ms,
        "value": value,
        "native_text": "" if value is None else str(value),
        "is_blank": value is None,
        "audit_status": "Kiểm toán",
        "auditor": "Big4",
        "audit_opinion": "Chấp nhận toàn phần",
        "vendor_disclosure_date": "01-11-2026",
        "vendor_publish_date": "01-11-2026",
        "vendor_audit_sign_date": "01-11-2026",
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


def _write_snapshot(retained_root: Path, observations: list[dict]) -> dict:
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


def _base_corp_quarters(ticker: str, year: int, da_values: tuple[int | None, ...], accum_values: tuple[int | None, ...]) -> list[dict]:
    obs = []
    for idx, q in enumerate(("Q1", "Q2", "Q3", "Q4")):
        obs.append(_obs(ticker, year, q, "IS", "3. Doanh thu thuần về bán hàng và cung cấp dịch vụ", 1000, ms="10"))
        obs.append(_obs(ticker, year, q, "IS", "19. Lợi nhuận sau thuế của cổ đông của công ty mẹ", 100, ms="61"))
        if da_values[idx] is not None:
            obs.append(_obs(ticker, year, q, "CF", "Khấu hao TSCĐ và BĐSĐT", da_values[idx]))
        if accum_values[idx] is not None:
            obs.append(_obs(ticker, year, q, "BS", "- Giá trị hao mòn lũy kế", accum_values[idx]))
    return obs


def test_b1_n24_eps_q4_copies_fy_positive_negative_and_share_explained(tmp_path: Path):
    observations = []
    # AAA: N24 positive hit (EPS Q4 == FY = 2000, PAT Q4=500 vs FY=2000)
    observations.extend([
        _obs("AAA", 2025, "Q4", "IS", "19. Lãi cơ bản trên cổ phiếu", 2000),
        _obs("AAA", 2025, "FY", "IS", "19. Lãi cơ bản trên cổ phiếu", 2000),
        _obs("AAA", 2025, "Q4", "IS", "19. Lợi nhuận sau thuế của cổ đông của công ty mẹ", 500, ms="61"),
        _obs("AAA", 2025, "FY", "IS", "19. Lợi nhuận sau thuế của cổ đông của công ty mẹ", 2000, ms="61"),
    ])
    # BBB: clean negative control (EPS Q4=500 vs FY=2000, proportional to PAT)
    observations.extend([
        _obs("BBB", 2025, "Q4", "IS", "19. Lãi cơ bản trên cổ phiếu", 500),
        _obs("BBB", 2025, "FY", "IS", "19. Lãi cơ bản trên cổ phiếu", 2000),
        _obs("BBB", 2025, "Q4", "IS", "19. Lợi nhuận sau thuế của cổ đông của công ty mẹ", 500, ms="61"),
        _obs("BBB", 2025, "FY", "IS", "19. Lợi nhuận sau thuế của cổ đông của công ty mẹ", 2000, ms="61"),
    ])
    # CCC: false-positive control — qualified share count changed > 10% between FY and Q4
    observations.extend([
        _obs("CCC", 2025, "Q4", "IS", "19. Lãi cơ bản trên cổ phiếu", 2000),
        _obs("CCC", 2025, "FY", "IS", "19. Lãi cơ bản trên cổ phiếu", 2004),  # within 0.5%
        _obs("CCC", 2025, "Q4", "IS", "19. Lợi nhuận sau thuế của cổ đông của công ty mẹ", 3000, ms="61"),
        _obs("CCC", 2025, "FY", "IS", "19. Lợi nhuận sau thuế của cổ đông của công ty mẹ", 2000, ms="61"),
        _obs("CCC", 2025, "Q4", "BS", "Cổ phiếu phổ thông", 1500, unit="shares",
             extra={"canonical_metric": "weighted_average_shares", "share_basis_qualified": True}),
        _obs("CCC", 2025, "FY", "BS", "Cổ phiếu phổ thông", 1000, unit="shares",
             extra={"canonical_metric": "weighted_average_shares", "share_basis_qualified": True}),
    ])
    pin = _write_snapshot(tmp_path, observations)
    payload = vft.build_vowner_fundamental_trends(
        tmp_path, "2026-12-11", repo_root=ROOT, session_pin=pin,
        entity_profiles={"AAA": "corporate", "BBB": "corporate", "CCC": "corporate"},
    )
    by_t = {r["ticker"]: r for r in payload["rows"]}
    n24_a = by_t["AAA"]["data_quality_diagnostics"]["eps_q4_copies_fy"]
    assert n24_a["status"] == "FLAGGED"
    assert n24_a["flagged_years"][0]["eps_q4"] == 2000
    assert n24_a["flagged_years"][0]["pat_q4"] == 500
    assert by_t["BBB"]["data_quality_diagnostics"]["eps_q4_copies_fy"]["status"] == "CLEAR"
    n24_c = by_t["CCC"]["data_quality_diagnostics"]["eps_q4_copies_fy"]
    assert n24_c["status"] == "CLEAR"
    assert n24_c["reason"] == "WEIGHTED_SHARE_CHANGE_EXPLAINS_DIVERGENCE"
    assert payload["data_quality_diagnostic_summary"]["eps_q4_copies_fy_flagged"] == 1


def test_b1_g21_zero_da_vs_missing_and_accumulated_depreciation(tmp_path: Path):
    observations = []
    # AAA: 4 quarters explicit real zero D&A + rising accumulated depreciation magnitude -> FLAGGED
    observations.extend(_base_corp_quarters("AAA", 2025, (0, 0, 0, 0), (-100, -120, -140, -160)))
    # BBB: missing Q3 D&A -> INSUFFICIENT_DATA (never equated to 0)
    observations.extend(_base_corp_quarters("BBB", 2025, (0, 0, None, 0), (-100, -120, -140, -160)))
    # CCC: is_blank=True with value=0 on Q2 -> INSUFFICIENT_DATA
    observations.extend(_base_corp_quarters("CCC", 2025, (0, 0, 0, 0), (-100, -120, -140, -160)))
    for row in observations:
        if row["ticker"] == "CCC" and row["period_kind"] == "Q2" and row["statement"] == "CF":
            row["is_blank"] = True
    # DDD: 1 nonzero quarter D&A -> CLEAR
    observations.extend(_base_corp_quarters("DDD", 2025, (0, 0, 50, 0), (-100, -120, -140, -160)))
    # EEE: 4 quarters zero D&A + non-rising accumulated depreciation -> CLEAR
    observations.extend(_base_corp_quarters("EEE", 2025, (0, 0, 0, 0), (-100, -100, -100, -100)))

    pin = _write_snapshot(tmp_path, observations)
    payload = vft.build_vowner_fundamental_trends(
        tmp_path, "2026-12-11", repo_root=ROOT, session_pin=pin,
        entity_profiles={t: "corporate" for t in ("AAA", "BBB", "CCC", "DDD", "EEE")},
    )
    by_t = {r["ticker"]: r for r in payload["rows"]}
    assert by_t["AAA"]["data_quality_diagnostics"]["da_zero_vs_accumulated_depreciation"]["status"] == "FLAGGED"
    assert by_t["BBB"]["data_quality_diagnostics"]["da_zero_vs_accumulated_depreciation"]["status"] == "INSUFFICIENT_DATA"
    assert by_t["CCC"]["data_quality_diagnostics"]["da_zero_vs_accumulated_depreciation"]["status"] == "INSUFFICIENT_DATA"
    assert by_t["DDD"]["data_quality_diagnostics"]["da_zero_vs_accumulated_depreciation"]["status"] == "CLEAR"
    assert by_t["EEE"]["data_quality_diagnostics"]["da_zero_vs_accumulated_depreciation"]["status"] == "CLEAR"
    assert payload["data_quality_diagnostic_summary"]["da_zero_vs_accumulated_depreciation_flagged"] == 1


def test_b2_bank_sector_diagnostics_and_strict_entity_scoping(tmp_path: Path):
    observations = []
    # Real bank VCB: 4 quarters in 2025
    for q in ("Q1", "Q2", "Q3", "Q4"):
        observations.extend([
            _obs("VCB", 2025, q, "IS", "I. Thu nhập lãi thuần (1-2)", 15000, family="bank"),
            _obs("VCB", 2025, q, "IS", "VIII. Chi phí hoạt động", 5000, family="bank"),
            _obs("VCB", 2025, q, "IS", "IX. Lợi nhuận thuần từ hoạt động kinh doanh trước chi phí dự phòng rủi ro tín dụng (I+II+III+IV+V+VI+VII-VIII)", 10000, family="bank"),
            _obs("VCB", 2025, q, "IS", "X. Chi phí dự phòng rủi ro tín dụng", 1000, family="bank"),
            _obs("VCB", 2025, q, "IS", "XV. Lợi nhuận sau thuế của cổ đông của Ngân hàng mẹ (XIII-XIV)", 7200, family="bank"),
        ])
    observations.extend([
        _obs("VCB", 2025, "Q4", "BS", "1. Cho vay và cho thuê tài chính khách hàng", 1000000, family="bank"),
        _obs("VCB", 2025, "Q4", "BS", "2. Dự phòng rủi ro cho vay và cho thuê tài chính khách hàng", -20000, family="bank"),
        _obs("VCB", 2025, "Q4", "BS", "III. Tiền gửi của khách hàng", 1250000, family="bank"),
        _obs("VCB", 2025, "Q4", "BS", "TỔNG CỘNG TÀI SẢN", 2000000, family="bank"),
        _obs("VCB", 2025, "Q4", "BS", "VIII. Vốn và các quỹ", 200000, family="bank", ms="V.23"),
    ])
    # EVF has statement_family="bank" in V-OWNER, but entity_class="finance_company" -> MUST be NOT_APPLICABLE!
    observations.extend([
        _obs("EVF", 2025, "Q4", "BS", "1. Cho vay và cho thuê tài chính khách hàng", 50000, family="bank"),
        _obs("EVF", 2025, "Q4", "BS", "III. Tiền gửi của khách hàng", 10000, family="bank"),
    ])
    # SSI securities -> NOT_APPLICABLE
    observations.append(_obs("SSI", 2025, "Q4", "IS", "X. Lợi nhuận sau thuế phân bổ cho chủ sở hữu", 5000, family="securities"))

    pin = _write_snapshot(tmp_path, observations)
    payload = vft.build_vowner_fundamental_trends(
        tmp_path, "2026-12-11", repo_root=ROOT, session_pin=pin,
        entity_profiles={"VCB": "bank", "EVF": "finance_company", "SSI": "securities"},
    )
    by_t = {r["ticker"]: r for r in payload["rows"]}
    vcb_b2 = by_t["VCB"]["bank_sector_diagnostics"]
    assert vcb_b2["status"] == "AVAILABLE"
    assert abs(vcb_b2["metrics"]["loan_to_deposit_ratio"]["value"] - 0.8) < 1e-6
    assert abs(vcb_b2["metrics"]["provision_to_loans_ratio"]["value"] - 0.02) < 1e-6
    assert abs(vcb_b2["metrics"]["credit_cost_ttm_ratio"]["value"] - 0.004) < 1e-6
    # OPEX_TTM = 20000, PPOP_TTM = 40000 -> TOI_TTM = 60000 -> CIR = 20000/60000 = 1/3
    assert abs(vcb_b2["metrics"]["cost_to_income_ttm_ratio"]["value"] - (1 / 3)) < 1e-6
    assert abs(vcb_b2["metrics"]["financial_leverage_assets_to_equity"]["value"] - 10.0) < 1e-6
    for note_key in ("casa_ratio", "npl_ratio", "llcr_ratio", "car_reported", "car_computed"):
        assert vcb_b2["note_dependent_metrics"][note_key]["status"] == "UNAVAILABLE"
        assert vcb_b2["note_dependent_metrics"][note_key]["value"] is None

    assert by_t["EVF"]["bank_sector_diagnostics"]["status"] == "NOT_APPLICABLE_ENTITY_CLASS"
    assert by_t["SSI"]["bank_sector_diagnostics"]["status"] == "NOT_APPLICABLE_ENTITY_CLASS"
    assert payload["bank_sector_diagnostics_count"] == 1


def test_d1_private_owner_brief_workbench_enrichment_and_horizon_separation():
    session = "2026-12-11"
    screener = {
        "artifact_identity": "screener_master_projection/v1:test",
        "price_freshness": {"status": "CURRENT", "snapshot_session": session, "lag_sessions": 0},
        "cards": {
            "HPG": {
                "ticker": "HPG",
                "display_exchange": "HSX",
                "price": {"value": 26.5, "change_pct": 0.01, "status": "PRICE_AVAILABLE", "as_of": session},
                "sector": {"label": "Tài nguyên Cơ bản", "status": "AVAILABLE"},
                "entity_type": {"value": "corporate", "status": "AVAILABLE"},
                "tactical": {"entry_state": "EARLY_WATCH"},
                "decision": {"research_action_posture": "EARLY_WATCH", "evidence_currency": "CURRENT_SESSION"},
            }
        },
    }
    brief_artifact = {
        "artifact_identity": "daily_integrated_decision_brief/v1:test",
        "previous_qualified_session": "2026-12-10",
        "opportunity_sets": {
            "structure_base_setups": {
                "session": session,
                "qualifying_count": 1,
                "rows": [{"ticker": "QNS", "setup_state": "BASE_WATCH", "close": 48.0, "trigger_level": 49.0, "invalidation_level": 46.5}],
            }
        },
        "decision_transitions": {
            "watchlist_transitions": {
                "HPG": {"previous_posture": "AVOID", "transition": "UPGRADED", "current_tactical_phase": "BREAKOUT_SETUP"}
            }
        },
    }
    vowner_trends = {
        "status": "AVAILABLE",
        "rows": [{
            "ticker": "HPG",
            "entity_class": "corporate",
            "latest_period": "2026-Q3",
            "warnings": ["DEBT_UP_WHILE_OCF_DOWN"],
            "metrics": {
                "revenue_ttm_yoy": {"value": 0.12},
                "parent_pat_ttm_yoy": {"value": 0.18},
                "ocf_to_parent_pat_ttm": {"value": 1.1},
                "cash_dividends_paid_to_ocf_ttm": {"value": 0.25},
                "roe_ttm": {"value": 0.14},
            },
            "data_quality_diagnostics": {"eps_q4_copies_fy": {"status": "CLEAR"}, "da_zero_vs_accumulated_depreciation": {"status": "CLEAR"}},
            "bank_sector_diagnostics": {"status": "NOT_APPLICABLE_ENTITY_CLASS"},
        }],
    }
    local_valuation = {
        "status": "AVAILABLE",
        "rows": [{
            "ticker": "HPG",
            "metrics": {
                "pe_ttm": {"value": 13.2},
                "pb": {"value": 1.55, "pb_basis": "PARENT_EQUITY_EXCLUDES_NCI"},
                "eps_ttm": {"value": 2000.0},
                "bvps": {"value": 17100.0},
                "roe_ttm": {"value": 0.14},
            },
            "earnings_quality": None,
        }],
    }
    brief = pos.build_private_owner_brief(
        session=session,
        home_summary={"artifact_identity": "home/v1:test", "session_breadth": {}, "research_action_posture": {}, "evidence_currency": {}},
        cockpit={"projection_identity": "cockpit/v1:test", "market_overview": {}, "market_close_intelligence": {}, "macro_market_regime_context": {}, "source": {}},
        screener=screener,
        brief_artifact=brief_artifact,
        bundle_sections=None,
        holdings_info={"status": "READY", "confirmed": [{"ticker": "HPG", "quantity": 1000}], "unresolved": []},
        owner_focus_tickers=["HPG"],
        rights={"surfaces": {}},
        local_valuation=local_valuation,
        vowner_trends=vowner_trends,
    )
    assert brief["price_freshness"]["status"] == "CURRENT"
    assert brief["question_1_market_state"]["price_freshness"]["status"] == "CURRENT"
    assert brief["structure_base_setup_watch"]["authority_note"] == "RESEARCH_WATCH_ONLY_60_SESSION_INITIAL_EVIDENCE_NOT_CALIBRATED_STRATEGY"
    assert len(brief["structure_base_setup_watch"]["rows"]) == 1
    held = brief["question_2_holdings"]["confirmed_holdings"][0]
    assert held["fundamental_intelligence"]["revenue_ttm_yoy"] == 0.12
    assert held["valuation_snapshot_local"]["pb_basis"] == "PARENT_EQUITY_EXCLUDES_NCI"
    assert held["horizon_separation"]["separation_rule"] == "SHORT_TERM_TACTICAL_SIGNAL_IS_NOT_A_CORE_POSITION_SELL_TRIGGER"
    assert held["horizon_separation"]["tactical_view"]["tactical_phase"] == "BREAKOUT_SETUP"
    alert_kinds = {a["kind"] for a in brief["question_2_holdings"]["holdings_alerts"]}
    assert "POSTURE_TRANSITION" in alert_kinds
    assert "FUNDAMENTAL_WARNINGS" in alert_kinds
