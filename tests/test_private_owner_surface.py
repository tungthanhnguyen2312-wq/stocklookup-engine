"""Deterministic tests for the Phase 1-B local/private Owner Dashboard surface."""
from __future__ import annotations

import json
import urllib.request
from pathlib import Path
from typing import Any

import pytest

from stocklookup_core.decision import private_owner_surface as pos
from stocklookup_core.valuation.provider_research_valuation import project_surface
from tools import open_private_dashboard as opener
from tools import run_owner_daily as workflow
import stocklookup_core.acquisition.owner_daily_journal as journal

SESSION = "2026-12-04"
PREV_SESSION = "2026-12-03"


def _rotation_fixture(session):
    from stocklookup_core.decision.current_market_sector_leadership_context import content_identity

    namespace = "VCI.symbols_by_industries/retained-20260728"
    key = f"PROVIDER_DESCRIPTIVE_CLASSIFICATION|{namespace}|bank"
    group = dict(group_key=key, group_identity="bank", classification_namespace=namespace,
                 classification_authority="PROVIDER_DESCRIPTIVE_CLASSIFICATION", group_scope="PROVIDER_DESCRIPTIVE_INDUSTRY",
                 minimum_member_requirement=5, universe_member_count=10, exact_session_observed_count=5,
                 missing_current_session_count=5, advancing=3, declining=2, unchanged=0,
                 status="AVAILABLE", leadership_state="LEADING", median_momentum_20d=.1, advance_ratio=.6)
    artifact = dict(contract_version="current_market_sector_leadership_context/v1", schema_version="1.0.0",
                    session=session, input_lineage=dict(technical_session=session,
                        current_descriptive_artifact_identity="desc", current_screening_artifact_identity="screen",
                        current_official_universe_artifact_identity="universe"),
                    state_rules={}, groups={"records": {key: group}},
                    market=dict(official_universe_count=10, exact_session_observed_count=5, missing_current_session_count=5),
                    coverage=dict(official_universe_count=10))
    artifact.update(content_identity(artifact))
    return artifact, group


@pytest.mark.parametrize("case,reason", [
    ("comparable", None), ("namespace", "CLASSIFICATION_NAMESPACE_CHANGED"),
    ("missing_group", "PRIOR_GROUP_MISSING"), ("unusable", "CURRENT_OR_PRIOR_GROUP_UNUSABLE"),
    ("non_governed", "PRIOR_SESSION_NOT_GOVERNED"), ("missing_prior", "PRIOR_ARTIFACT_MISSING"),
    ("denominator", "DENOMINATOR_INVALID"),
])
def test_sector_rotation_comparability(case, reason):
    from copy import deepcopy
    from stocklookup_core.decision.current_market_sector_leadership_context import content_identity

    current, _ = _rotation_fixture(SESSION)
    prior, group = _rotation_fixture(PREV_SESSION)
    group["median_momentum_20d"] = .05
    if case == "namespace":
        group["classification_namespace"] += "-changed"
        group["group_key"] += "-changed"
        prior["groups"]["records"] = {group["group_key"]: group}
    elif case == "missing_group":
        prior["groups"]["records"] = {}
    elif case == "unusable":
        group["status"] = "DATA_LIMITED"
    elif case == "non_governed":
        prior["session"] = "2026-12-02"
    elif case == "denominator":
        group["advance_ratio"] = .9
    prior.update(content_identity(prior))
    if case == "missing_prior":
        prior = None
    registry = {"completed_sessions": {s: {"status": "COMPLETED_RETAINED_EVIDENCE",
        "frozen_input_identities": {"descriptive": "desc", "screening": "screen", "official_universe": "universe"}}
        for s in (SESSION, PREV_SESSION)}}
    before = deepcopy((current, prior))
    result = pos.build_sector_rotation(current, prior, session=SESSION, registry=registry)
    assert result == pos.build_sector_rotation(current, prior, session=SESSION, registry=registry)
    assert before == (current, prior)
    if result["rows"]:
        row = result["rows"][0]
        assert row["reason"] == reason
        assert row["momentum_delta_pp"] == (None if reason else pytest.approx(5))
    else:
        assert result["reason"] == reason
    assert result["authority"] == "NON_VOTING"


def test_sector_rotation_surface_failsoft():
    brief = pos.build_private_owner_brief(session=SESSION, home_summary={}, cockpit={}, screener={},
        brief_artifact=None, bundle_sections=None, holdings_info={}, owner_focus_tickers=[])
    assert brief["question_1_market_state"]["sectors"]["rotation"]["reason"] == "NO_COMPARABLE_PRIOR_SESSION"
    assert "Luân chuyển nhóm ngành" in pos._PRIVATE_OWNER_HOLDINGS_JS
    assert "rotation.rows" in pos._PRIVATE_OWNER_HOLDINGS_JS


def _event_calendar_fixture():
    from stocklookup_core.evidence.current_official_event_context import _identity

    def event(ticker, ex_date, record_date=None, execution_date=None):
        return dict(ticker=ticker, event_id=ticker, event_type="CASH_DIVIDEND",
                    event_state="UPCOMING", qualification="EX_DATE_OFFICIAL_QUALIFIED",
                    ex_date=ex_date, record_date=record_date, execution_date=execution_date,
                    source="hnx_official_rights_event_index/v1", source_identity="official",
                    source_url="https://hnx.vn/", cash_amount_per_share="1.000 đồng/CP", ratio="10:1")

    artifact = dict(contract_version="current_official_event_context/v1", research_session=SESSION,
                    all_current_universe_event_records=[
                        event("TODAY", SESSION), event("HELD", "2027-01-03"),
                        event("WATCH", "2026-12-02", execution_date="2026-12-05"),
                        event("RECORD", "2026-12-03", record_date=SESSION),
                        event("OUTSIDE", "2027-01-04"), event("PAST", "2026-12-03")])
    artifact.update(_identity(artifact))
    return artifact


def test_event_calendar_horizon_and_priority():
    artifact = _event_calendar_fixture()
    result = pos.build_event_calendar(artifact, session=SESSION, held={"HELD"}, watch={"WATCH"})
    assert result["status"] == "AVAILABLE"
    assert result["authority"] == "NON_VOTING"
    assert result["horizon_end"] == "2027-01-03"
    assert [r["ticker"] for r in result["rows"]] == ["WATCH", "HELD", "RECORD", "TODAY"]
    assert [r["badge"] for r in result["rows"][:2]] == ["Theo dõi", "Đang nắm giữ"]
    assert result["rows"][-1]["ex_today"] is True
    assert result["rows"][0]["dates"] == {"execution_date": "2026-12-05"}
    assert result["rows"][0]["terms"] == {"cash_amount_per_share": "1.000 đồng/CP", "ratio": "10:1"}
    assert result["rows"][0]["qualification"] == "EX_DATE_OFFICIAL_QUALIFIED"
    assert "HOSE" in result["coverage_note"] and "HPG" in result["coverage_note"]


@pytest.mark.parametrize("case", ["missing", "session", "identity"])
def test_event_calendar_failsoft(case):
    artifact = _event_calendar_fixture()
    if case == "missing":
        artifact = None
    elif case == "session":
        artifact["research_session"] = PREV_SESSION
    else:
        artifact["artifact_identity"] = "invalid"
    result = pos.build_event_calendar(artifact, session=SESSION)
    assert result["status"] == "UNAVAILABLE" and not result["rows"]


def test_event_calendar_private_surface_and_loader(monkeypatch):
    from stocklookup_core.decision import daily_session_level2_package as level2

    artifact = _event_calendar_fixture()
    monkeypatch.setattr(level2, "registered_official_event_context", lambda root, session: artifact)
    result = pos._load_event_calendar(Path.cwd(), SESSION)
    brief = pos.build_private_owner_brief(session=SESSION, home_summary={}, cockpit={}, screener={},
        brief_artifact=None, bundle_sections=None, holdings_info={}, owner_focus_tickers=[], event_calendar=result)
    assert brief["event_calendar"] == result
    assert brief["data_rights"]["publication_surface"] == "LOCAL"
    assert "Lịch sự kiện doanh nghiệp sắp tới" in pos._PRIVATE_OWNER_HOLDINGS_JS
    assert "if (!isLocalSurface()) return;" in pos._PRIVATE_OWNER_HOLDINGS_JS
    assert "calendar.session !== briefSession" in pos._PRIVATE_OWNER_HOLDINGS_JS



def _materialize(**kwargs):
    """Inject the composition-root dependencies the Daily tail and the CLI inject."""
    from stocklookup_core.evidence import release_session_contract
    import stocklookup_core.decision.canonical_dashboard_runtime_release as cdrr

    kwargs.setdefault("resolve_release_session", release_session_contract.resolve_release_session)
    kwargs.setdefault("materialize_runtime",
                      lambda *a, **k: cdrr.materialize_release_ready_runtime(*a, **k))
    return pos.materialize_private_owner_surface(**kwargs)

def _make_runtime_fixture(
    tmp_path: Path,
    *,
    session: str = SESSION,
    cockpit_session: str | None = None,
    with_operation: bool = True,
) -> tuple[Path, Path, Path, Path | None]:
    runtime = tmp_path / "dashboard-runtime"
    (runtime / "data").mkdir(parents=True)
    web = tmp_path / "market-dashboard"
    (web / "assets" / "js").mkdir(parents=True)
    output = tmp_path / "private-dashboard"

    (web / "dashboard.html").write_text(
        '<!DOCTYPE html><html><head><link rel="stylesheet" href="style.css?v=old"></head>'
        '<body><main><section class="card mb-4" aria-labelledby="home-market-close-heading"></section></main>'
        '<script src="data/build_info.js?v=old" defer></script>'
        '<script src="assets/js/session-coherence.js?v=old" defer></script></body></html>\n',
        encoding="utf-8",
    )
    (web / "style.css").write_text("body { color: #fff; }\n", encoding="utf-8")
    (web / "assets" / "js" / "session-coherence.js").write_text(
        "window.VSSessionCoherence = { isLocalSurface: () => true };\n", encoding="utf-8"
    )

    (runtime / "screen_snapshot.csv").write_text(
        "ticker,date,close,chg_today_pct,exchange\n"
        f"HPG,{session},20.0,-0.5,HSX\n"
        f"POW,{session},12.95,1.17,HSX\n"
        f"SSI,{session},18.8,0.27,HSX\n",
        encoding="utf-8",
    )
    (runtime / "market_breadth.csv").write_text(
        "date,advancers,decliners,unchanged\n"
        f"{session},332,330,232\n",
        encoding="utf-8",
    )
    (runtime / "analysis_latest.json").write_text(
        json.dumps({"schema_version": "canonical_dashboard_runtime_release/v1", "date": session, "session": session,
                    "summary": {"session_date": session}}),
        encoding="utf-8",
    )
    (runtime / "data" / "dashboard_home_summary.json").write_text(
        json.dumps({
            "schema_version": "1.0.0",
            "contract_version": "dashboard_home_summary/v1",
            "as_of_session": session,
            "artifact_identity": "dashboard_home_summary/v1:test",
            "denominator": 3,
            "session_breadth": {"available": True, "priced": 3, "up": 2, "down": 1, "flat": 0, "state": "GIANG_CO"},
            "research_action_posture": {"available": True, "coverage": 3, "counts": {"AVOID": 2, "WAIT_FOR_CONFIRMATION": 1}},
            "evidence_currency": {"counts": {"CURRENT_SESSION": 3}},
        }),
        encoding="utf-8",
    )
    (runtime / "data" / "screener_master_projection.json").write_text(
        json.dumps({
            "schema_version": "1.0.0",
            "contract_version": "screener_master_projection/v1",
            "as_of_session": session,
            "artifact_identity": "screener_master_projection/v1:test",
            "coverage": {"ticker_denominator": 3, "zero_silent_drops": True},
            "cards": {
                "HPG": {
                    "ticker": "HPG",
                    "display_exchange": "HSX",
                    "price": {"value": 20.0, "change_pct": -0.005, "change_pct_unit": "FRACTION", "status": "PRICE_AVAILABLE", "as_of": session},
                    "sector": {"label": "Tài nguyên Cơ bản", "status": "AVAILABLE"},
                    "entity_type": {"value": "corporate", "status": "AVAILABLE"},
                    "tactical": {"entry_state": "DOWNTREND"},
                    "decision": {"research_action_posture": "AVOID", "evidence_currency": "CURRENT_SESSION"},
                },
                "POW": {
                    "ticker": "POW",
                    "display_exchange": "HSX",
                    "price": {"value": 12.95, "change_pct": 0.0117, "change_pct_unit": "FRACTION", "status": "PRICE_AVAILABLE", "as_of": session},
                    "sector": {"label": "Điện, nước", "status": "AVAILABLE"},
                    "entity_type": {"value": "corporate", "status": "AVAILABLE"},
                    "tactical": {"entry_state": "EARLY_REVERSAL_CANDIDATE"},
                    "decision": {"research_action_posture": "WAIT_FOR_CONFIRMATION", "evidence_currency": "CURRENT_SESSION"},
                },
                "SSI": {
                    "ticker": "SSI",
                    "display_exchange": "HSX",
                    "price": {"value": 18.8, "change_pct": 0.0027, "change_pct_unit": "FRACTION", "status": "PRICE_AVAILABLE", "as_of": session},
                    "sector": {"label": "Dịch vụ tài chính", "status": "AVAILABLE"},
                    "entity_type": {"value": "securities", "status": "AVAILABLE"},
                    "tactical": {"entry_state": "BASE_BUILDING"},
                    "decision": {"research_action_posture": "AVOID", "evidence_currency": "CURRENT_SESSION"},
                },
            },
        }),
        encoding="utf-8",
    )
    (runtime / "data" / "current_decision_cockpit.json").write_text(
        json.dumps({
            "schema_version": "current_decision_cockpit_projection/v2",
            "session": cockpit_session or session,
            "projection_identity": "dashboard_decision_cockpit_projection:test",
            "authority_boundary": {"is_actionable": False},
            "source": {"operation_identity": "daily_research_session_operation:test"},
            "market_overview": {
                "breadth_state": "MARKET_BREADTH_MIXED",
                "momentum_state": "MOMENTUM_BREADTH_NEGATIVE",
                "market_scenario_context": {"market_state": "MIXED_NO_CLEAR_MARKET_REGIME", "advance_ratio": 0.371},
                "trend_state": {"above_ma20": 248, "at_or_below_ma20": 646, "unavailable": 0},
                "coverage": {"observed_session_cohort": 903, "input_candidates": 1683},
            },
            "market_close_intelligence": {
                "component_status": {"benchmark_index": "AVAILABLE", "foreign_flow": "UNAVAILABLE", "liquidity": "UNAVAILABLE", "universe_turnover_proxy": "AVAILABLE", "sectors": "AVAILABLE"},
                "components": {
                    "benchmark_index": {"index": "VN-INDEX", "close": 1250.5, "previous_close": 1245.0, "change_points": 5.5, "change_percent": 0.44, "previous_session": PREV_SESSION},
                    "foreign_flow": {"status": "UNAVAILABLE", "reason_codes": ["FOREIGN_FLOW_SNAPSHOT_UNAVAILABLE"]},
                    "universe_turnover_proxy": {"authority": "NON_AUTHORITATIVE_RESEARCH_PROXY", "covered_ticker_count": 894, "eligible_universe_count": 1496, "coverage_ratio": 0.597},
                    "sectors": {"group_count": 2, "groups_by_leadership_state": {"LEADING": ["Bán lẻ"]}},
                },
            },
            "macro_market_regime_context": {"macro_regime": "NEUTRAL", "disposition": "PARTIAL"},
            "pe_ttm_basis_and_earnings_quality": {"records": {"HPG": {"distribution_status": "STATUS_ONLY", "status": "AVAILABLE"}}},
            "risk_data_gaps": {"strict_valuation_ready": 0},
        }),
        encoding="utf-8",
    )

    granted_vowner = {
        "value": 6.15,
        "tier": "PROVIDER_RESEARCH",
        "provider": "VietstockOwner",
        "reporting_period": "2026-Q3",
        "rights_grant_ids": ["HL_OWNER_20261129_VIETSTOCK_OWNER_ACCOUNT_PERSONAL_RESEARCH"],
        "attribution": "Vietstock Finance (Owner personal account)",
        "labels": ["CURRENT_RESEARCH_ONLY", "NOT_OFFICIAL"],
    }
    ungranted_provider = {
        "value": 99.9,
        "tier": "PROVIDER_RESEARCH",
        "provider": "UNKNOWN_VENDOR",
        "reporting_period": "2026-Q3",
        "rights_grant_ids": ["UNGRANTED_ID"],
    }

    (runtime / "data" / "investment_decision_workspace.json").write_text(
        json.dumps({
            "schema_version": "1.0.0",
            "contract_version": "investment_decision_workspace_projection/v1",
            "as_of_session": session,
            "artifact_identity": "investment_decision_workspace_projection/v1:test",
            "coverage": {"ticker_denominator": 3, "zero_silent_ticker_drops": True},
            "cards": {
                "HPG": {"ticker": "HPG", "as_of_session": session, "research_action_posture": "AVOID", "evidence_currency": "CURRENT_SESSION",
                        "valuation": {"method_diagnostics": {"P/E_TTM": granted_vowner, "P/S_UNGRANTED": ungranted_provider}}},
                "POW": {"ticker": "POW", "as_of_session": session, "research_action_posture": "WAIT_FOR_CONFIRMATION", "evidence_currency": "CURRENT_SESSION"},
                "SSI": {"ticker": "SSI", "as_of_session": session, "research_action_posture": "AVOID", "evidence_currency": "CURRENT_SESSION"},
            },
        }),
        encoding="utf-8",
    )

    op_dir: Path | None = None
    if with_operation:
        op_dir = tmp_path / "retained" / "operations-review" / "daily-research-session-operations-v1" / session / "op1"
        op_dir.mkdir(parents=True)
        (op_dir / "run_manifest.json").write_text(
            json.dumps({"market_session": session, "operation_identity": "daily_research_session_operation:test"}),
            encoding="utf-8",
        )
        (op_dir / "daily_integrated_decision_brief_artifact.json").write_text(
            json.dumps({
                "session": session,
                "daily_integrated_decision_brief": {
                    "artifact_identity": "daily_integrated_decision_brief/v1:test",
                    "session": session,
                    "previous_qualified_session": PREV_SESSION,
                    "what_changed_today": {
                        "market_breadth_change": {"advance_ratio_delta_percentage_points": 12.88, "advance_ratio_direction": "IMPROVING"},
                    },
                    "sector_summary": {
                        "sectors": [
                            {"group_label": "Bán lẻ", "leadership_state": "LEADING", "exact_session_observed_count": 15,
                             "breadth_transition_vs_previous_session": {"current": {"advance_ratio": 0.533, "advancing": 8, "declining": 5}, "previous": {"advance_ratio": 0.364}, "transition": "IMPROVING"}},
                            {"group_label": "Bất động sản", "leadership_state": "LAGGING", "exact_session_observed_count": 40,
                             "breadth_transition_vs_previous_session": {"current": {"advance_ratio": 0.25, "advancing": 10, "declining": 25}, "previous": {"advance_ratio": 0.30}, "transition": "WEAKENING"}},
                        ]
                    },
                    "decision_transitions": {
                        "watchlist_transitions": {
                            "HPG": {"previous_posture": "WAIT_FOR_CONFIRMATION", "current_posture": "AVOID", "transition": "WAIT_TO_AVOID", "current_tactical_phase": "BREAKOUT_SETUP", "previous_tactical_phase": "BASE"},
                            "POW": {"previous_posture": "WAIT_FOR_CONFIRMATION", "current_posture": "WAIT_FOR_CONFIRMATION", "transition": "POSTURE_UNCHANGED"},
                        }
                    },
                    "watchlist": {
                        "records": [
                            {"ticker": "HPG", "breakout_state": "TESTING_PIVOT", "bos_state": "NO_BOS", "choch_state": "NO_CHOCH", "research_action_posture": "AVOID"},
                        ]
                    },
                    "financial_evidence_context": {"financial_evidence_as_of_period": "2026-Q3"},
                },
            }),
            encoding="utf-8",
        )
        (op_dir / "ai_research_session_bundle.json").write_text(
            json.dumps({
                "session": session,
                "operation_identity": "daily_research_session_operation:test",
                "pe_ttm_basis_and_earnings_quality": {
                    "records": {
                        "HPG": {
                            "contract_version": "pe_ttm_basis_and_earnings_quality/v1",
                            "methods": {
                                "D3_V_OWNER": {
                                    "pe_ttm": 6.15,
                                    "earnings_line": "PARENT_ATTRIBUTABLE",
                                    "earnings_window": {"end": "2026-09-30", "method": "R3b_FY_PREV_PLUS_YTD_CUR_MINUS_YTD_PREV"},
                                    "tier": "PROVIDER_RESEARCH",
                                    "rights_grant_ids": ["HL_OWNER_20261129_VIETSTOCK_OWNER_ACCOUNT_PERSONAL_RESEARCH"],
                                    "attribution": "Vietstock Finance (Owner personal account)",
                                }
                            },
                            "comparisons": [],
                            "assessment_limits": {"recurring_earnings": "UNKNOWN"},
                        }
                    }
                },
                "owner_focus_research_contexts": [
                    {
                        "ticker": "HPG",
                        "fundamental_context": {"authority_tier": "OFFICIAL_QUALIFIED", "earnings_direction": "IMPROVING"},
                        "corporate_intelligence_context": {
                            "status": "HISTORICAL_INTELLIGENCE_ONLY",
                            "confirmed": [{"event_id": "evt1"}],
                            "planned_or_pending": [],
                            "what_changed": ["HOSE disclosure retained"],
                        },
                        "integrated_decision_v1": {
                            "research_action_posture": "AVOID",
                            "evidence_currency": "CURRENT_SESSION",
                            "tactical_phase": "BREAKOUT_SETUP",
                            "fundamental_state": "FUNDAMENTAL_SUPPORTED",
                            "why_now": "Technical weakness overrides solid fundamentals",
                            "counter_thesis": ["Low P/E TTM"],
                            "corporate_intelligence_context": {"fitness": "AVAILABLE", "evidence_session": session, "active_catalyst_count": 0, "active_risk_count": 0, "event_identities": ["ev:1"]},
                            "valuation_context_summary": {
                                "status": "AVAILABLE",
                                "own_history_state": "UNAVAILABLE_INSUFFICIENT_OWN_HISTORY",
                                "own_history_reason_codes": ["HISTORICAL_PIT_VALUATION_SERIES_ABSENT"],
                                "peer_relative_state": "AVAILABLE",
                            },
                            "valuation_methods": {
                                "P/E_TTM": granted_vowner,
                                "P/B_OFFICIAL_RESEARCH": {"value": 1.19, "tier": "QUALIFIED_OFFICIAL", "reporting_period": "2026-Q3"},
                                "P/S_TTM": ungranted_provider,
                            },
                        },
                    }
                ],
            }),
            encoding="utf-8",
        )
    return runtime, web, output, op_dir


def test_materialize_private_owner_surface_local_rights_and_exact_session(tmp_path):
    runtime, web, output, op_dir = _make_runtime_fixture(tmp_path)
    web_before = {p.relative_to(web).as_posix(): p.read_bytes() for p in web.rglob("*") if p.is_file()}

    result = _materialize(
        session=SESSION,
        runtime_root=runtime,
        web_dir=web,
        output_dir=output,
        operation_dir=op_dir,
        explicit_held_tickers=["HPG", "POW", "SSI"],
        ensure_runtime=False,
        run_dashboard_tools=False,
    )

    assert result["status"] == "READY"
    assert result["session"] == SESSION
    assert result["publication_surface"] == "LOCAL"
    assert result["verification"]["status"] == "READY"
    assert result["workspace_tickers"] == 3
    assert result["confirmed_holdings_count"] == 3
    assert Path(result["entry_page"]).is_file()

    # Read-only web checkout must stay byte-identical (never mutated).
    web_after = {p.relative_to(web).as_posix(): p.read_bytes() for p in web.rglob("*") if p.is_file()}
    assert web_after == web_before

    # verify_dashboard_session and verify_private_surface_session both pass on output_dir.
    assert workflow.verify_dashboard_session(output, SESSION)["status"] == "READY"
    assert pos.verify_private_surface_session(output, SESSION)["status"] == "READY"

    # build_info marks LOCAL surface & exact session.
    build_info = json.loads((output / "data/build_info.json").read_text(encoding="utf-8"))
    assert build_info["publication_surface"] == "LOCAL"
    assert build_info["market_session"] == SESSION
    assert build_info["local_only"] is True
    assert build_info["published_at"] is None

    # Local dashboard.html has mounted private panel and versioned assets.
    html = (output / "dashboard.html").read_text(encoding="utf-8")
    assert "private-owner-holdings-section" in html
    assert f"private-owner-holdings.js?v={build_info['build_id']}" in html
    assert (output / "assets/js/private-owner-holdings.js").is_file()

    # Question 1 + Question 2 content & LOCAL data-rights enforcement.
    brief = json.loads((output / "data/private_owner_brief.json").read_text(encoding="utf-8"))
    assert brief["session"] == SESSION
    assert brief["publication_surface"] == "LOCAL"
    assert brief["authority_boundary"]["is_actionable"] is False
    q1 = brief["question_1_market_state"]
    assert q1["regime"]["market_state"] == "MIXED_NO_CLEAR_MARKET_REGIME"
    assert q1["benchmark_index"]["close"] == 1250.5
    assert q1["breadth"]["delta_vs_previous_session"]["advance_ratio_direction"] == "IMPROVING"
    assert q1["flows_and_liquidity"]["universe_turnover_proxy"]["is_official_liquidity"] is False
    assert [s["label"] for s in q1["sectors"]["leading"]] == ["Bán lẻ"]

    q2 = brief["question_2_holdings"]
    assert q2["portfolio_status"] == "EXPLICIT_TICKER_OVERRIDE"
    by_ticker = {r["ticker"]: r for r in q2["confirmed_holdings"]}
    assert set(by_ticker) == {"HPG", "POW", "SSI"}
    hpg = by_ticker["HPG"]
    assert hpg["price_and_technical"]["close"] == 20.0
    assert hpg["price_and_technical"]["posture_transition"] == "WAIT_TO_AVOID"
    assert hpg["corporate_events"]["confirmed_count"] == 1
    # Granted V-OWNER value survives on LOCAL with attribution; ungranted provider is redacted to None / STATUS_ONLY.
    assert hpg["valuation_and_own_history"]["methods"]["P/E_TTM"]["value"] == 6.15
    assert hpg["valuation_and_own_history"]["methods"]["P/E_TTM"]["distribution_surface"] == "LOCAL"
    assert hpg["valuation_and_own_history"]["methods"]["P/S_TTM"]["value"] is None
    assert hpg["valuation_and_own_history"]["methods"]["P/S_TTM"]["distribution_status"] == "STATUS_ONLY"
    assert hpg["valuation_and_own_history"]["own_history_state"] == "UNAVAILABLE_INSUFFICIENT_OWN_HISTORY"
    assert "Vietstock Finance (Owner personal account)" in brief["data_rights"]["attributions_present"]

    # Streamed workspace shard preserves granted LOCAL value & redacts ungranted value; PUBLIC still denies V-OWNER.
    shard_h = json.loads((output / "data/workspace_detail/H.json").read_text(encoding="utf-8"))
    h_val = shard_h["tickers"]["HPG"]["valuation"]["method_diagnostics"]
    assert h_val["P/E_TTM"]["value"] == 6.15
    assert h_val["P/S_UNGRANTED"]["value"] is None
    public_projected = project_surface(h_val["P/E_TTM"], surface="PUBLIC_DASHBOARD")
    assert public_projected["value"] is None and public_projected["distribution_status"] == "DENY"


def test_session_mismatch_and_git_target_refuse_fail_closed(tmp_path):
    runtime, web, output, op_dir = _make_runtime_fixture(tmp_path, cockpit_session="2026-12-03")
    with pytest.raises(pos.PrivateOwnerSurfaceError, match="RUNTIME_NOT_SESSION_EXACT"):
        _materialize(
            session=SESSION,
            runtime_root=runtime,
            web_dir=web,
            output_dir=output,
            operation_dir=op_dir,
            ensure_runtime=False,
            run_dashboard_tools=False,
        )

    # Refuses to write into web_dir or any directory containing .git.
    git_target = tmp_path / "some-git-repo"
    (git_target / ".git").mkdir(parents=True)
    with pytest.raises(pos.PrivateOwnerSurfaceError, match="PRIVATE_SURFACE_TARGET_MUST_NOT_BE_GIT_CHECKOUT"):
        _materialize(
            session=SESSION,
            runtime_root=runtime,
            web_dir=web,
            output_dir=git_target,
            ensure_runtime=False,
            run_dashboard_tools=False,
        )


def test_verify_private_surface_flags_stale_session_and_non_local_surface(tmp_path):
    runtime, web, output, op_dir = _make_runtime_fixture(tmp_path)
    _materialize(
        session=SESSION,
        runtime_root=runtime,
        web_dir=web,
        output_dir=output,
        operation_dir=op_dir,
        ensure_runtime=False,
        run_dashboard_tools=False,
    )
    stale = pos.verify_private_surface_session(output, "2026-12-05")
    assert stale["status"] == "FAILED" and stale["stale"] is True

    # Tamper build_info surface to PUBLIC -> rejected.
    bi_path = output / "data/build_info.json"
    bi = json.loads(bi_path.read_text(encoding="utf-8"))
    bi["publication_surface"] = "PUBLIC"
    bi_path.write_text(json.dumps(bi), encoding="utf-8")
    non_local = pos.verify_private_surface_session(output, SESSION)
    assert non_local["status"] == "FAILED" and "PRIVATE_SURFACE_NOT_LOCAL" in non_local["reason"]


def test_portfolio_not_supplied_keeps_owner_focus_separate_from_holdings(tmp_path):
    runtime, web, output, op_dir = _make_runtime_fixture(tmp_path)
    empty_portfolio = tmp_path / "empty-portfolio"
    result = _materialize(
        session=SESSION,
        runtime_root=runtime,
        web_dir=web,
        output_dir=output,
        operation_dir=op_dir,
        portfolio_root=empty_portfolio,
        ensure_runtime=False,
        run_dashboard_tools=False,
    )
    assert result["portfolio_status"] == "PRIVATE_PORTFOLIO_NOT_SUPPLIED"
    assert result["confirmed_holdings_count"] == 0
    brief = json.loads((output / "data/private_owner_brief.json").read_text(encoding="utf-8"))
    q2 = brief["question_2_holdings"]
    assert q2["confirmed_holdings"] == []
    assert q2["owner_focus_scope"]["is_portfolio_holdings"] is False
    assert "HPG" in q2["owner_focus_scope"]["tickers"]


def test_ensure_runtime_invokes_canonical_release_when_runtime_stale(monkeypatch, tmp_path):
    runtime, web, output, op_dir = _make_runtime_fixture(tmp_path, cockpit_session="2026-12-03")
    calls: list[str] = []

    def fake_materialize(root, rt, session, producer_run_identity=None):
        calls.append(session)
        ck_path = rt / "data/current_decision_cockpit.json"
        ck = json.loads(ck_path.read_text(encoding="utf-8"))
        ck["session"] = session
        ck_path.write_text(json.dumps(ck), encoding="utf-8")
        return {"status": "READY"}

    import stocklookup_core.decision.canonical_dashboard_runtime_release as cdrr
    monkeypatch.setattr(cdrr, "materialize_release_ready_runtime", fake_materialize)

    result = _materialize(
        session=SESSION,
        runtime_root=runtime,
        web_dir=web,
        output_dir=output,
        repo_root=tmp_path,
        operation_dir=op_dir,
        ensure_runtime=True,
        run_dashboard_tools=False,
    )
    assert calls == [SESSION]
    assert result["runtime_action"] == "MATERIALIZED_RELEASE_READY_RUNTIME"
    assert result["status"] == "READY"


def test_open_private_dashboard_check_only_and_loopback_server(tmp_path):
    runtime, web, output, op_dir = _make_runtime_fixture(tmp_path)
    _materialize(
        session=SESSION,
        runtime_root=runtime,
        web_dir=web,
        output_dir=output,
        operation_dir=op_dir,
        explicit_held_tickers=["HPG"],
        ensure_runtime=False,
        run_dashboard_tools=False,
    )
    assert opener.main(["--dir", str(output), "--session", SESSION, "--check-only"]) == 0
    assert opener.main(["--dir", str(output), "--session", "2026-12-05", "--check-only"]) == 1
    assert opener.main(["--dir", str(tmp_path / "missing"), "--session", SESSION, "--check-only"]) == 1

    server, url = opener.start_loopback_server(output, port=0)
    try:
        assert url.startswith("http://127.0.0.1:")
        import threading
        t = threading.Thread(target=server.serve_forever, daemon=True)
        t.start()
        with urllib.request.urlopen(url, timeout=5) as resp:
            assert resp.status == 200
            assert resp.headers.get("Cache-Control") == "no-store"
            body = resp.read().decode("utf-8")
            assert "private-owner-holdings-section" in body
        brief_url = url.replace("/dashboard.html", "/data/private_owner_brief.json")
        with urllib.request.urlopen(brief_url, timeout=5) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
            assert payload["session"] == SESSION
    finally:
        server.shutdown()
        server.server_close()


def test_core_ai_daily_refreshes_private_surface_after_handoff_and_fails_soft(monkeypatch, tmp_path):
    # Minimal completion fixture matching test_owner_daily_workflow.
    (tmp_path / "config").mkdir(parents=True)
    (tmp_path / "config/daily_research_session_input_registry.json").write_text(
        json.dumps({"completed_sessions": {SESSION: {"status": "COMPLETED_RETAINED_EVIDENCE", "trading_day_valid": True}}}),
        encoding="utf-8",
    )
    source = tmp_path / "operations-review/daily-research-session-operations-v1" / SESSION / "op"
    source.mkdir(parents=True)
    for name in ("ai_research_session_bundle.json", "daily_opportunity_decision_queue_artifact.json"):
        (source / name).write_text("{}", encoding="utf-8")
    (source / "ai_research_bundle_manifest.json").write_text(
        json.dumps({"operation_identity": "daily_research_session_operation:test"}), encoding="utf-8"
    )
    record_path = tmp_path / "operations-review/canonical-daily-operation-v1" / SESSION / "op/daily_operation_record.json"
    record_path.parent.mkdir(parents=True)
    record_path.write_text(
        json.dumps({
            "session": SESSION,
            "daily_operation_state": "LOCAL_COMPLETE",
            "daily_producer_status": "COMPLETED",
            "runtime_release_status": "READY",
            "trusted_subset_status": "READY",
            "acquisition": {"resolved_completed_session": SESSION},
            "daily_producer_run_identity": "run:test",
            "daily_producer_operation_identity": "daily_research_session_operation:test",
            "operation_identity": "canonical:test",
        }),
        encoding="utf-8",
    )
    runtime = tmp_path / "runtime"
    runtime.mkdir()
    (runtime / "bundle_manifest.json").write_text("{}", encoding="utf-8")

    order: list[str] = []
    monkeypatch.setattr(workflow, "preflight_repository", lambda *a, **k: {"head": "p", "status": "UP_TO_DATE"})
    monkeypatch.setattr(workflow, "preflight_consumer_repository", lambda *a, **k: {"head": "c", "status": "UP_TO_DATE"})
    monkeypatch.setattr(workflow, "_require_host_ready", lambda *a, **k: {"classification": "READY"})
    monkeypatch.setattr(workflow, "_run_daily", lambda *a, **k: order.append("daily"))
    monkeypatch.setattr(workflow, "commit_daily_state", lambda *a, **k: order.append("state") or {"sha": "p", "status": "NO_CHANGE"})
    monkeypatch.setattr(workflow, "_presentation_bound_state", lambda *a, **k: "LEGITIMATE_UNAVAILABLE")
    monkeypatch.setattr(workflow, "_verify_ai_handoff_published", lambda *a, **k: None)
    # 2026-12-12: local handoff-evidence validation runs before the LOCAL refresh (covered by
    # test_private_dashboard_independence); stub it here.
    monkeypatch.setattr(workflow, "_validate_handoff_evidence", lambda *a, **k: {"brief_path": None})
    monkeypatch.setattr(
        workflow,
        "publish_ai_handoff",
        lambda *a, **k: order.append("handoff") or {
            "publication": {"status": "PUBLISHED_READY_FOR_AI"},
            "remote": {"remote_sha": "ai-sha", "latest_session": SESSION, "handoff_build_id": "hb"},
        },
    )

    # 1. Happy path: private surface runs BEFORE the remote handoff (2026-12-12) and records READY.
    monkeypatch.setattr(
        pos,
        "materialize_private_owner_surface",
        lambda **kwargs: order.append("private_surface") or {
            "status": "READY",
            "session": kwargs["session"],
            "publication_surface": "LOCAL",
            "output_dir": str(tmp_path / "private-dashboard"),
            "entry_page": str(tmp_path / "private-dashboard/dashboard.html"),
            "build_id": f"{SESSION}-local-abc",
            "wall_seconds": 0.42,
        },
    )
    result = workflow.run_workflow(
        root=tmp_path,
        runtime_root=runtime,
        handoff_repo=tmp_path / "handoff",
        dashboard_web_dir=tmp_path / "web",
        workflow_mode=workflow.WORKFLOW_CORE_AI,
    )
    assert result["status"] == "PASS"
    assert order == ["daily", "state", "private_surface", "handoff"]
    assert result["dashboard"]["status"] == "NOT_REQUESTED"
    assert result["private_owner_surface"]["status"] == "READY"
    assert result["private_owner_surface"]["publication_surface"] == "LOCAL"
    assert journal.read_journal(tmp_path)["attestation"]["private_owner_surface"]["status"] == "READY"

    # 2. Fail-soft path: private surface exception NEVER fails or degrades Daily PASS.
    def _boom(**_kwargs):
        raise RuntimeError("DISK_FULL_OR_CORRUPT_SHELL")

    monkeypatch.setattr(pos, "materialize_private_owner_surface", _boom)
    result_failsoft = workflow.run_workflow(
        root=tmp_path,
        runtime_root=runtime,
        handoff_repo=tmp_path / "handoff",
        dashboard_web_dir=tmp_path / "web",
        workflow_mode=workflow.WORKFLOW_CORE_AI,
        replay_completed_session=SESSION,
    )
    assert result_failsoft["status"] == "PASS"
    assert result_failsoft["private_owner_surface"]["status"] == "UNAVAILABLE"
    assert "DISK_FULL_OR_CORRUPT_SHELL" in result_failsoft["private_owner_surface"]["reason_code"]

    # 3. Opt-out switch: STOCKLOOKUP_PRIVATE_OWNER_SURFACE=0.
    monkeypatch.setenv("STOCKLOOKUP_PRIVATE_OWNER_SURFACE", "0")
    result_disabled = workflow.run_workflow(
        root=tmp_path,
        runtime_root=runtime,
        handoff_repo=tmp_path / "handoff",
        dashboard_web_dir=tmp_path / "web",
        workflow_mode=workflow.WORKFLOW_CORE_AI,
        replay_completed_session=SESSION,
    )
    assert result_disabled["status"] == "PASS"
    assert result_disabled["private_owner_surface"]["status"] == "NOT_REQUESTED"
    assert result_disabled["private_owner_surface"]["reason_code"] == "DISABLED"
