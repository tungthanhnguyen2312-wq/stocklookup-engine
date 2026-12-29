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
import stocklookup_core.acquisition.owner_daily_journal as journal

SESSION = "2026-12-04"
PREV_SESSION = "2026-12-03"


def _track_record_sections():
    return {
        "contract_version": "prospective_decision_outcome_feedback/v3",
        "prospective_corpus": {"unique_sessions": [PREV_SESSION, SESSION]},
        "forward_outcome_coverage": {"horizons": {
            f"forward_close_return_{h}": {"MATURE": 2, "PENDING_NOT_ENOUGH_FUTURE_SESSIONS": 3,
                                           "CLOSE_PRICE_NOT_RETAINED": 1}
            for h in (1, 3, 5, 10, 20)
        }},
        "posture_outcome_summary": {
            "authority_boundary": "DESCRIPTIVE_SAMPLE_STATISTICS_NOT_CALIBRATION_OR_CAUSAL_RANKING",
            "cross_policy_epoch_comparison": "NOT_COMPARABLE_POLICY_CHANGE",
            "groups": [{"value": "AVOID", "fundamental_decision_policy_version": "v1",
                        "sample_size": 6, "mature_T5_sample_size": 2,
                        "median_forward_return_T5": 0.01, "observed_positive_rate_T5": {"N": 2, "value": .5}}],
        },
    }


def test_track_record_builder():
    sections = _track_record_sections()
    result = pos.build_decision_track_record(sections, session=SESSION, artifact_session=SESSION)
    assert result["status"] == "AVAILABLE"
    assert result["authority"] == "NON_VOTING"
    assert result["window_start"] == PREV_SESSION
    assert result["rows"][0]["small_sample"] is True
    assert result["rows"][0]["observed_positive_rate_T5"] == {"N": 2, "value": .5}
    assert result["horizons"][2]["pending"] == 3
    assert result["horizons"][2]["other"] == 1
    assert pos.build_decision_track_record(sections, session=SESSION, artifact_session=PREV_SESSION)["reason"] == "SESSION_MISMATCH"
    del sections["posture_outcome_summary"]
    assert pos.build_decision_track_record(sections, session=SESSION, artifact_session=SESSION)["status"] == "UNAVAILABLE"


def test_track_record_loader_failsoft(tmp_path):
    assert pos._load_decision_track_record(tmp_path, SESSION)["status"] == "UNAVAILABLE"
    path = tmp_path / "operations-review" / "prospective-decision-outcome-feedback-post-handoff-v1" / SESSION / "prospective_decision_feedback_artifact.json"
    path.parent.mkdir(parents=True)
    path.write_text("invalid", encoding="utf-8")
    assert pos._load_decision_track_record(tmp_path, SESSION)["status"] == "UNAVAILABLE"


def test_track_record_js():
    js = pos._PRIVATE_OWNER_HOLDINGS_JS
    assert "summaryCardsHtml + holdingsBlock + calendarHtml + foreignFlowHtml + fold(rotationHtml) + fold(boardCompHtml) + fold(trackHtml) + footerNote" in js
    assert "track.session !== briefSession" in js
    assert "esc(r.value)" in js
    assert "esc(r.fundamental_decision_policy_version)" in js
    assert "r.small_sample" in js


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


def _synthetic_foreign_flow_series(
    ticker: str,
    *,
    session: str = SESSION,
    latest_session_date: str | None = None,
    buy: int = 98_383_324_501,
    sell: int = 91_584_990_000,
    net: int | None = None,
    freshness_status: str = "current",
    sessions_behind: int | None = 0,
    freshness_reason: str | None = None,
    window_summaries: dict[str, Any] | None = None,
) -> dict[str, Any]:
    obs_date = latest_session_date or session
    computed_net = (buy - sell) if net is None else net
    latest = {
        "ticker": ticker,
        "session_date": obs_date,
        "observed_at": f"{obs_date} 15:33:12.519",
        "foreign_buy_value_vnd": buy,
        "foreign_sell_value_vnd": sell,
        "foreign_net_value_vnd": computed_net,
        "source": "DNSE",
        "source_contract_version": "dnse_foreign_flow/2026-08-10",
        "point_in_time_status": "qualified",
        "provenance": {"source_endpoint": f"/price/{ticker}/foreign-trading"},
        "qualification_status": "QUALIFIED_VALUE_ONLY",
    }
    default_windows = {
        "5_session": {
            "window_size": 5,
            "sessions": ["2026-11-30", "2026-12-01", "2026-12-02", "2026-12-03", obs_date],
            "coverage": "complete",
            "reason": None,
            "cumulative_net_value_vnd": 12_345_678_901,
            "buy_value_vnd": 450_000_000_000,
            "sell_value_vnd": 437_654_321_099,
            "continuity_reference": {
                "source": "vn_stock_db_ohlcv",
                "authority_scope": "EXHAUSTIVE_TRADING_DATE_REFERENCE",
                "exhaustive": True,
                "proof_state": "PROVEN_CONTINUOUS",
                "interval_capability": "EXHAUSTIVE_REFERENCE_INTERVAL_COVERED",
            },
        },
        "10_session": {
            "window_size": 10,
            "sessions": ["2026-11-20", obs_date],
            "coverage": "incomplete",
            "reason": "gap detected -- missing session(s): ['2026-11-25']",
            "cumulative_net_value_vnd": None,
            "buy_value_vnd": None,
            "sell_value_vnd": None,
            "continuity_reference": {
                "source": "vn_stock_db_ohlcv",
                "authority_scope": "EXHAUSTIVE_TRADING_DATE_REFERENCE",
                "exhaustive": True,
                "proof_state": "PROVEN_GAP",
                "interval_capability": "EXHAUSTIVE_REFERENCE_INTERVAL_COVERED",
            },
        },
    }
    return {
        "schema_version": "1.0.0",
        "ticker": ticker,
        "status": "available",
        "source": "DNSE",
        "source_contract_version": "dnse_foreign_flow/2026-08-10",
        "source_scope": "per_ticker_foreign_investor_value_flow",
        "point_in_time_status": "qualified",
        "latest_session": latest,
        "observations": [latest],
        "qualified_session_count": 12,
        "cumulative_net_value_vnd": computed_net,
        "cumulative_window": {"first_session": obs_date, "last_session": obs_date, "session_count": 1},
        "positive_session_count": 7,
        "negative_session_count": 5,
        "neutral_session_count": 0,
        "current_consecutive_net_buy_sessions": 2,
        "current_consecutive_net_sell_sessions": 0,
        "window_summaries": default_windows if window_summaries is None else window_summaries,
        "freshness": {
            "reference_session_date": session,
            "latest_qualified_session_date": obs_date,
            "sessions_behind": sessions_behind,
            "status": freshness_status,
            "reason": freshness_reason,
        },
        "warnings": [],
        "limitations": [],
        "is_actionable": False,
    }


def test_foreign_flow_focus_builder_current_non_current_missing_and_verbatim():
    from copy import deepcopy

    series_by_ticker = {
        "HPG": _synthetic_foreign_flow_series(
            "HPG",
            session=SESSION,
            buy=98_383_324_501,
            sell=91_584_990_000,
        ),
        "STALE": _synthetic_foreign_flow_series(
            "STALE",
            session=SESSION,
            latest_session_date=PREV_SESSION,
            buy=50_000_000_000,
            sell=40_000_000_000,
            freshness_status="stale",
            sessions_behind=1,
            freshness_reason="retained foreign-flow data is 1 trading session(s) behind the reference session",
        ),
        "BADARITH": _synthetic_foreign_flow_series(
            "BADARITH",
            session=SESSION,
            buy=10_000_000_000,
            sell=4_000_000_000,
            net=9_999_999_999,
        ),
    }
    before = deepcopy(series_by_ticker)
    result = pos.build_foreign_flow_focus(
        series_by_ticker, session=SESSION, cohort=["HPG", "STALE", "BADARITH", "MISS"],
    )
    assert series_by_ticker == before
    assert result == pos.build_foreign_flow_focus(
        series_by_ticker, session=SESSION, cohort=["HPG", "STALE", "BADARITH", "MISS"],
    )

    assert result["authority"] == "NON_VOTING"
    assert result["status"] == "AVAILABLE"
    assert result["session"] == SESSION
    assert result["boundary"] == (
        "Giá trị mua/bán ròng khối ngoại (DNSE), không phải tín hiệu; "
        "không suy ra room, khối lượng hay ý đồ."
    )
    assert result["cohort"] == ["HPG", "STALE", "BADARITH", "MISS"]
    assert result["current_count"] == 1
    assert result["non_current_count"] == 3

    by_ticker = {row["ticker"]: row for row in result["rows"]}

    # CURRENT row copies numbers verbatim from series and surfaces window completeness + gap info.
    hpg = by_ticker["HPG"]
    assert hpg["status"] == "CURRENT"
    assert hpg["reason"] is None
    assert hpg["latest_session_date"] == SESSION
    assert hpg["foreign_buy_value_vnd"] == 98_383_324_501
    assert hpg["foreign_sell_value_vnd"] == 91_584_990_000
    assert hpg["foreign_net_value_vnd"] == 6_798_334_501
    assert hpg["windows"]["5_session"]["complete"] is True
    assert hpg["windows"]["5_session"]["coverage"] == "complete"
    assert hpg["windows"]["5_session"]["cumulative_net_value_vnd"] == 12_345_678_901
    assert hpg["windows"]["5_session"]["buy_value_vnd"] == 450_000_000_000
    assert hpg["windows"]["5_session"]["sell_value_vnd"] == 437_654_321_099
    assert hpg["windows"]["10_session"]["complete"] is False
    assert hpg["windows"]["10_session"]["coverage"] == "incomplete"
    assert hpg["windows"]["10_session"]["cumulative_net_value_vnd"] is None
    assert hpg["freshness"]["status"] == "current"
    assert hpg["freshness"]["sessions_behind"] == 0
    assert hpg["missing_days"]["has_window_gap"] is True
    assert hpg["missing_days"]["incomplete_windows"] == ["10_session"]

    # Non-CURRENT and MISSING rows have status + reason and NO numbers.
    for sym, expected_status in (("STALE", "NOT_CURRENT"), ("BADARITH", "NOT_CURRENT"), ("MISS", "MISSING")):
        row = by_ticker[sym]
        assert row["status"] == expected_status
        assert row["reason"]
        assert row["foreign_buy_value_vnd"] is None
        assert row["foreign_sell_value_vnd"] is None
        assert row["foreign_net_value_vnd"] is None
        assert row["windows"] == {}
        assert row["qualified_session_count"] is None
        assert row["freshness"]["sessions_behind"] is None
        assert row["missing_days"]["sessions_behind"] is None
    assert by_ticker["STALE"]["latest_session_date"] == PREV_SESSION
    assert "freshness_current" in by_ticker["STALE"]["failing_checks"]
    assert "buy_sell_net_arithmetic_consistent" in by_ticker["BADARITH"]["failing_checks"]
    assert by_ticker["MISS"]["latest_session_date"] is None


def test_foreign_flow_focus_verbatim_from_build_series_tmp_store(tmp_path):
    from stocklookup_core.evidence import dnse_foreign_flow_store as ff

    runtime = tmp_path / "runtime"
    ff.write_observations(
        runtime,
        "HPG",
        [
            {
                "ticker": "HPG",
                "session_date": "2026-12-18",
                "observed_at": "2026-12-18 15:33:12.000",
                "foreign_buy_value": 50_000_000_000,
                "foreign_sell_value": 45_000_000_000,
                "foreign_net_value": 5_000_000_000,
                "source": "DNSE",
                "source_contract_version": "dnse_foreign_flow/2026-08-10",
                "provenance": {"source_endpoint": "/price/HPG/foreign-trading"},
            },
            {
                "ticker": "HPG",
                "session_date": "2026-12-21",
                "observed_at": "2026-12-21 15:33:12.519",
                "foreign_buy_value": 98_383_324_500,
                "foreign_sell_value": 91_584_990_000,
                "foreign_net_value": 6_798_334_500,
                "source": "DNSE",
                "source_contract_version": "dnse_foreign_flow/2026-08-10",
                "provenance": {"source_endpoint": "/price/HPG/foreign-trading"},
            },
        ],
    )
    ff.write_observations(
        runtime,
        "FPT",
        [
            {
                "ticker": "FPT",
                "session_date": "2026-12-18",
                "observed_at": "2026-12-18 15:33:12.000",
                "foreign_buy_value": 20_000_000_000,
                "foreign_sell_value": 25_000_000_000,
                "foreign_net_value": -5_000_000_000,
                "source": "DNSE",
                "source_contract_version": "dnse_foreign_flow/2026-08-10",
                "provenance": {"source_endpoint": "/price/FPT/foreign-trading"},
            },
        ],
    )
    hpg_series = ff.build_series(runtime, "HPG", reference_session_date="2026-12-21")
    fpt_series = ff.build_series(runtime, "FPT", reference_session_date="2026-12-21")

    result = pos.build_foreign_flow_focus(
        {"HPG": hpg_series, "FPT": fpt_series},
        session="2026-12-21",
        cohort=["HPG", "FPT", "VNM"],
    )
    by_ticker = {r["ticker"]: r for r in result["rows"]}
    assert by_ticker["HPG"]["status"] == "CURRENT"
    assert by_ticker["HPG"]["foreign_buy_value_vnd"] == hpg_series["latest_session"]["foreign_buy_value_vnd"]
    assert by_ticker["HPG"]["foreign_sell_value_vnd"] == hpg_series["latest_session"]["foreign_sell_value_vnd"]
    assert by_ticker["HPG"]["foreign_net_value_vnd"] == hpg_series["latest_session"]["foreign_net_value_vnd"]
    assert set(by_ticker["HPG"]["windows"]) == set(hpg_series["window_summaries"])
    assert by_ticker["FPT"]["status"] == "NOT_CURRENT"
    assert by_ticker["FPT"]["foreign_net_value_vnd"] is None
    assert by_ticker["VNM"]["status"] == "MISSING"
    assert by_ticker["VNM"]["foreign_net_value_vnd"] is None


def test_foreign_flow_focus_brief_key_default_and_explicit():
    default_brief = pos.build_private_owner_brief(
        session=SESSION, home_summary={}, cockpit={}, screener={},
        brief_artifact=None, bundle_sections=None, holdings_info={}, owner_focus_tickers=[],
    )
    assert default_brief["foreign_flow_focus"]["authority"] == "NON_VOTING"
    assert default_brief["foreign_flow_focus"]["status"] == "UNAVAILABLE"
    assert default_brief["foreign_flow_focus"]["session"] == SESSION
    assert default_brief["foreign_flow_focus"]["rows"] == []
    assert "DNSE" in default_brief["foreign_flow_focus"]["boundary"]

    custom = pos.build_foreign_flow_focus(
        {"HPG": _synthetic_foreign_flow_series("HPG", session=SESSION)},
        session=SESSION,
        cohort=["HPG"],
    )
    explicit_brief = pos.build_private_owner_brief(
        session=SESSION, home_summary={}, cockpit={}, screener={},
        brief_artifact=None, bundle_sections=None, holdings_info={}, owner_focus_tickers=[],
        foreign_flow_focus=custom,
    )
    assert explicit_brief["foreign_flow_focus"] == custom
    assert "Dòng tiền khối ngoại · nhóm theo dõi · chỉ tham khảo" in pos._PRIVATE_OWNER_HOLDINGS_JS
    assert "ffFocus.session !== briefSession" in pos._PRIVATE_OWNER_HOLDINGS_JS
    assert "calendarHtml + foreignFlowHtml" in pos._PRIVATE_OWNER_HOLDINGS_JS


def test_foreign_flow_focus_loader_cohort_and_failsoft(tmp_path, monkeypatch):
    from stocklookup_core.evidence import dnse_foreign_flow_store as ff

    runtime = tmp_path / "runtime"
    repo = tmp_path / "repo"
    ff.write_observations(
        runtime,
        "VNM",
        [
            {
                "ticker": "VNM",
                "session_date": "2026-12-21",
                "observed_at": "2026-12-21 15:33:12.000",
                "foreign_buy_value": 12_500_000_000,
                "foreign_sell_value": 10_000_000_000,
                "foreign_net_value": 2_500_000_000,
                "source": "DNSE",
                "source_contract_version": "dnse_foreign_flow/2026-08-10",
                "provenance": {"source_endpoint": "/price/VNM/foreign-trading"},
            }
        ],
    )
    ff.write_observations(
        runtime,
        "EVF",
        [
            {
                "ticker": "EVF",
                "session_date": "2026-12-21",
                "observed_at": "2026-12-21 15:33:12.000",
                "foreign_buy_value": 3_000_000_000,
                "foreign_sell_value": 5_000_000_000,
                "foreign_net_value": -2_000_000_000,
                "source": "DNSE",
                "source_contract_version": "dnse_foreign_flow/2026-08-10",
                "provenance": {"source_endpoint": "/price/EVF/foreign-trading"},
            }
        ],
    )

    # 1. Fallback cohort: sorted tickers with an observation file when no enrichment op exists.
    fallback = pos._load_foreign_flow_focus(runtime, "2026-12-21", None, repo_root=repo)
    assert fallback["status"] == "AVAILABLE"
    assert fallback["cohort"] == ["EVF", "VNM"]
    assert [r["ticker"] for r in fallback["rows"]] == ["EVF", "VNM"]
    assert all(r["status"] == "CURRENT" for r in fallback["rows"])

    # 2. Enrichment operation cohort takes precedence when present for the session.
    op_file = (
        repo / "operations-review" / "current-foreign-flow-enrichment-v1"
        / "2026-12-21" / "current_foreign_flow_enrichment_operation.json"
    )
    op_file.parent.mkdir(parents=True, exist_ok=True)
    op_file.write_text(
        json.dumps({"reference_session": "2026-12-21", "requested_tickers": ["VNM", "MISS"]}),
        encoding="utf-8",
    )
    from_op = pos._load_foreign_flow_focus(runtime, "2026-12-21", None, repo_root=repo)
    assert from_op["cohort"] == ["VNM", "MISS"]
    by_op = {r["ticker"]: r for r in from_op["rows"]}
    assert by_op["VNM"]["status"] == "CURRENT"
    assert by_op["MISS"]["status"] == "MISSING"
    assert by_op["MISS"]["foreign_net_value_vnd"] is None

    # 3. Per-ticker fail-soft: one corrupt observation file does not block valid tickers.
    corrupt_path = ff.observation_path(runtime, "BAD")
    corrupt_path.write_text("{corrupt json", encoding="utf-8")
    partial = pos._load_foreign_flow_focus(runtime, "2026-12-21", ["VNM", "BAD"])
    assert partial["status"] == "AVAILABLE"
    by_partial = {r["ticker"]: r for r in partial["rows"]}
    assert by_partial["VNM"]["status"] == "CURRENT"
    assert by_partial["BAD"]["status"] == "UNAVAILABLE"
    assert "LOAD_ERROR:" in by_partial["BAD"]["reason"]
    assert by_partial["BAD"]["foreign_net_value_vnd"] is None

    # 4. Overall failure fail-soft: missing runtime_root or top-level error returns UNAVAILABLE + empty rows.
    missing_rt = pos._load_foreign_flow_focus(None, "2026-12-21", ["VNM"])
    assert missing_rt["status"] == "UNAVAILABLE" and missing_rt["rows"] == []
    assert missing_rt["authority"] == "NON_VOTING"

    monkeypatch.setattr(pos, "_resolve_foreign_flow_cohort", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom")))
    overall_err = pos._load_foreign_flow_focus(runtime, "2026-12-21", None)
    assert overall_err["status"] == "UNAVAILABLE" and overall_err["rows"] == []
    assert "FOREIGN_FLOW_LOAD_ERROR:RuntimeError" in overall_err["reason"]


def _synthetic_board_composition_artifact(
    *,
    session: str = SESSION,
    contract_version: str = "market_wide_current_liquidity_research/v1",
    records: dict[str, Any] | None = None,
) -> dict[str, Any]:
    ratio_basis = "CURRENT_SESSION_PROVIDER_RAW_COUNTERS_ONLY_NOT_EXECUTED_SHARE_OR_TURNOVER_RATIO"
    default_records = {
        "ALPHA": {
            "ticker": "ALPHA",
            "session": session,
            "disposition": "CURRENT_SESSION_DESCRIPTIVE_ELIGIBLE",
            "board_composition": {
                "MATCHED_ROUND_LOT": {
                    "active_volume_raw_total": 12000.0,
                    "boards": ["G1", "G3"],
                    "boards_not_counted": [{"activity_state": "NOT_OBSERVED", "board_id": "G3"}],
                    "provider_raw_composition_ratio": 0.8,
                    "ratio_basis": ratio_basis,
                },
                "MATCHED_ODD_LOT": {
                    "active_volume_raw_total": 300.0,
                    "boards": ["G4"],
                    "boards_not_counted": [],
                    "provider_raw_composition_ratio": 0.02,
                    "ratio_basis": ratio_basis,
                },
                "PUT_THROUGH_ROUND_LOT": {
                    "active_volume_raw_total": 2500.0,
                    "boards": ["T1", "T3"],
                    "boards_not_counted": [{"activity_state": "OBSERVED_INACTIVE_STALE", "board_id": "T3"}],
                    "provider_raw_composition_ratio": 0.1666666667,
                    "ratio_basis": ratio_basis,
                },
                "PUT_THROUGH_ODD_LOT": {
                    "active_volume_raw_total": 200.0,
                    "boards": ["T4", "T6"],
                    "boards_not_counted": [{"activity_state": "NOT_OBSERVED", "board_id": "T6"}],
                    "provider_raw_composition_ratio": 0.0133333333,
                    "ratio_basis": ratio_basis,
                },
            },
            "board_snapshot": {
                "target_session_date": session,
                "boards": {
                    "G1": {"activity_state": "OBSERVED_ACTIVE_THIS_SESSION", "raw_time": f"{session} 14:40:05.123"},
                    "G3": {"activity_state": "NOT_OBSERVED"},
                    "G4": {"activity_state": "OBSERVED_ACTIVE_THIS_SESSION", "raw_time": f"{session} 14:15:00.000"},
                    "T1": {"activity_state": "OBSERVED_ACTIVE_THIS_SESSION", "raw_time": f"{session} 14:42:11.900"},
                    "T3": {"activity_state": "OBSERVED_INACTIVE_STALE", "raw_time": "2026-11-01 14:59:59.999"},
                    "T4": {"activity_state": "OBSERVED_ACTIVE_THIS_SESSION", "raw_time": f"{session} 13:05:10.000"},
                    "T6": {"activity_state": "NOT_OBSERVED"},
                },
            },
        },
        "BETA": {
            "ticker": "BETA",
            "disposition": "INCOMPLETE",
            "reason": "NO_CURRENT_SESSION_ACTIVE_BOARD",
            "board_snapshot": {"target_session_date": None, "boards": {}},
        },
        "GAMMA": {
            "ticker": "GAMMA",
            "disposition": "PROVIDER_REJECTED",
            "reason": "TRADES_LATEST_UNAVAILABLE",
        },
        "STALEREC": {
            "ticker": "STALEREC",
            "session": PREV_SESSION,
            "disposition": "CURRENT_SESSION_DESCRIPTIVE_ELIGIBLE",
            "board_composition": {
                "MATCHED_ROUND_LOT": {
                    "active_volume_raw_total": 500.0,
                    "boards": ["G1"],
                    "boards_not_counted": [],
                    "provider_raw_composition_ratio": 1.0,
                    "ratio_basis": ratio_basis,
                },
            },
        },
    }
    return {
        "contract_version": contract_version,
        "resolved_completed_session": session,
        "artifact_identity": "market_wide_current_liquidity_research:synthetic-digest",
        "coverage": {
            "disposition_counts": {
                "CURRENT_SESSION_DESCRIPTIVE_ELIGIBLE": 400,
                "INCOMPLETE": 150,
                "MISSING": 430,
                "PROVIDER_REJECTED": 20,
            },
            "eligible_current_session_count": 400,
            "reconciled_count": 1000,
            "unattempted_without_disposition": 0,
        },
        "authority_boundary": {
            "CURRENT_SESSION_LIQUIDITY_RESEARCH": {
                "authority": "CURRENT_SESSION_DNSE_BOARD_COMPOSITION_ONLY",
                "denominator": 1000,
                "eligible_count": 400,
                "scope": "SCOPED",
                "state": "DESCRIPTIVE_ONLY",
            },
            "EXECUTION_CAPACITY": "BLOCKED",
            "POSITION_SIZING": "BLOCKED",
            "PIT_BACKTEST": "BLOCKED",
        },
        "records": default_records if records is None else records,
    }


def test_board_composition_builder_eligible_ineligible_missing_and_mismatch():
    from copy import deepcopy

    artifact = _synthetic_board_composition_artifact(session=SESSION)
    before = deepcopy(artifact)
    result = pos.build_board_composition(
        artifact,
        session=SESSION,
        held={"ALPHA", "BETA"},
        watch={"ALPHA", "GAMMA", "ABSENTX", "STALEREC"},
    )
    assert artifact == before
    assert result == pos.build_board_composition(
        artifact,
        session=SESSION,
        held={"ALPHA", "BETA"},
        watch={"ALPHA", "GAMMA", "ABSENTX", "STALEREC"},
    )

    assert result["authority"] == "NON_VOTING"
    assert result["status"] == "AVAILABLE"
    assert result["session"] == SESSION
    assert result["artifact_session"] == SESSION
    assert result["reason"] is None
    assert result["coverage"] == {
        "eligible_current_session_count": 400,
        "reconciled_count": 1000,
        "disposition_counts": {
            "CURRENT_SESSION_DESCRIPTIVE_ELIGIBLE": 400,
            "INCOMPLETE": 150,
            "MISSING": 430,
            "PROVIDER_REJECTED": 20,
        },
        "unattempted_without_disposition": 0,
    }
    assert "DNSE" in result["boundary"]
    assert "năng lực khớp lệnh" in result["boundary"]
    assert "quy mô kinh tế" in result["boundary"]
    # Held tickers first (sorted), then watch-only tickers (sorted), deduplicated.
    assert result["cohort"] == ["ALPHA", "BETA", "ABSENTX", "GAMMA", "STALEREC"]
    assert result["eligible_count"] == 1
    assert result["ineligible_count"] == 4

    by_ticker = {r["ticker"]: r for r in result["rows"]}

    # Eligible row copies ratios/volumes verbatim and extracts latest active raw_time + boards_not_counted count.
    alpha = by_ticker["ALPHA"]
    assert alpha["badge"] == "Đang nắm giữ"
    assert alpha["eligible"] is True
    assert alpha["disposition"] == "CURRENT_SESSION_DESCRIPTIVE_ELIGIBLE"
    assert alpha["reason"] is None
    assert alpha["latest_board_raw_time"] == f"{SESSION} 14:42:11.900"
    assert alpha["boards_not_counted_count"] == 3
    assert alpha["categories"]["MATCHED_ROUND_LOT"]["provider_raw_composition_ratio"] == 0.8
    assert alpha["categories"]["MATCHED_ROUND_LOT"]["active_volume_raw_total"] == 12000.0
    assert alpha["categories"]["MATCHED_ODD_LOT"]["provider_raw_composition_ratio"] == 0.02
    assert alpha["categories"]["MATCHED_ODD_LOT"]["active_volume_raw_total"] == 300.0
    assert alpha["categories"]["PUT_THROUGH_ROUND_LOT"]["provider_raw_composition_ratio"] == 0.1666666667
    assert alpha["categories"]["PUT_THROUGH_ROUND_LOT"]["active_volume_raw_total"] == 2500.0
    assert alpha["categories"]["PUT_THROUGH_ODD_LOT"]["provider_raw_composition_ratio"] == 0.0133333333
    assert alpha["categories"]["PUT_THROUGH_ODD_LOT"]["active_volume_raw_total"] == 200.0

    # Ineligible, absent, and record-session-mismatch rows have reason and NO numbers.
    for sym, expected_disp, expected_reason_part in (
        ("BETA", "INCOMPLETE", "NO_CURRENT_SESSION_ACTIVE_BOARD"),
        ("GAMMA", "PROVIDER_REJECTED", "TRADES_LATEST_UNAVAILABLE"),
        ("ABSENTX", "ABSENT", "TICKER_ABSENT_FROM_ARTIFACT"),
        ("STALEREC", "CURRENT_SESSION_DESCRIPTIVE_ELIGIBLE", "RECORD_SESSION_MISMATCH"),
    ):
        row = by_ticker[sym]
        assert row["eligible"] is False
        assert row["disposition"] == expected_disp
        assert expected_reason_part in row["reason"]
        assert row["categories"] == {}
        assert row["latest_board_raw_time"] is None
        assert row["boards_not_counted_count"] is None
    assert by_ticker["GAMMA"]["badge"] == "Theo dõi"

    # Missing artifact -> UNAVAILABLE + empty rows.
    missing = pos.build_board_composition(None, session=SESSION, held=["ALPHA"])
    assert missing["authority"] == "NON_VOTING"
    assert missing["status"] == "UNAVAILABLE"
    assert missing["reason"] == "LIQUIDITY_RESEARCH_ARTIFACT_UNAVAILABLE"
    assert missing["rows"] == []
    assert missing["coverage"] is None

    # Session mismatch -> STALE + reason + empty rows.
    stale_artifact = _synthetic_board_composition_artifact(session=PREV_SESSION)
    stale = pos.build_board_composition(stale_artifact, session=SESSION, held=["ALPHA"])
    assert stale["authority"] == "NON_VOTING"
    assert stale["status"] == "STALE"
    assert "SESSION_MISMATCH" in stale["reason"]
    assert stale["artifact_session"] == PREV_SESSION
    assert stale["rows"] == []
    assert stale["coverage"] is None

    # Contract version mismatch -> UNAVAILABLE + empty rows.
    bad_contract = _synthetic_board_composition_artifact(session=SESSION, contract_version="other/v9")
    bad = pos.build_board_composition(bad_contract, session=SESSION, held=["ALPHA"])
    assert bad["status"] == "UNAVAILABLE"
    assert bad["reason"] == "LIQUIDITY_RESEARCH_CONTRACT_MISMATCH"
    assert bad["rows"] == []


def test_board_composition_loader_path_resolution_and_failsoft(tmp_path, monkeypatch):
    from stocklookup_core.evidence.session_paths import fixed_session_artifact_paths

    repo = tmp_path / "repo"
    retained = tmp_path / "retained"

    # 1. Missing file -> fail-soft UNAVAILABLE.
    missing = pos._load_board_composition(repo, SESSION, retained_evidence_root=retained, held=["ALPHA"])
    assert missing["authority"] == "NON_VOTING"
    assert missing["status"] == "UNAVAILABLE"
    assert missing["rows"] == []

    # 2. Resolves path through session_paths (key liquidity_research) under repo_root.
    repo_path = fixed_session_artifact_paths(repo, SESSION)["liquidity_research"]
    repo_path.parent.mkdir(parents=True, exist_ok=True)
    repo_path.write_text(json.dumps(_synthetic_board_composition_artifact(session=SESSION)), encoding="utf-8")

    from_repo = pos._load_board_composition(repo, SESSION, held=["ALPHA"], watch=["BETA"])
    assert from_repo["status"] == "AVAILABLE"
    assert [r["ticker"] for r in from_repo["rows"]] == ["ALPHA", "BETA"]
    assert from_repo["rows"][0]["eligible"] is True
    assert from_repo["rows"][1]["eligible"] is False

    # 3. Retained-evidence root takes precedence when present.
    ret_path = fixed_session_artifact_paths(retained, SESSION)["liquidity_research"]
    ret_path.parent.mkdir(parents=True, exist_ok=True)
    ret_artifact = _synthetic_board_composition_artifact(session=SESSION)
    ret_artifact["coverage"]["eligible_current_session_count"] = 555
    ret_path.write_text(json.dumps(ret_artifact), encoding="utf-8")

    from_retained = pos._load_board_composition(repo, SESSION, retained_evidence_root=retained, held=["ALPHA"])
    assert from_retained["status"] == "AVAILABLE"
    assert from_retained["coverage"]["eligible_current_session_count"] == 555

    # 4. Session mismatch in file on disk -> fail-soft STALE.
    stale_ret = tmp_path / "stale_retained"
    stale_path = fixed_session_artifact_paths(stale_ret, SESSION)["liquidity_research"]
    stale_path.parent.mkdir(parents=True, exist_ok=True)
    stale_path.write_text(json.dumps(_synthetic_board_composition_artifact(session=PREV_SESSION)), encoding="utf-8")
    stale_loaded = pos._load_board_composition(None, SESSION, retained_evidence_root=stale_ret, held=["ALPHA"])
    assert stale_loaded["status"] == "STALE"
    assert "SESSION_MISMATCH" in stale_loaded["reason"]
    assert stale_loaded["rows"] == []

    # 5. Corrupt JSON -> fail-soft UNAVAILABLE.
    corrupt_ret = tmp_path / "corrupt_retained"
    corrupt_path = fixed_session_artifact_paths(corrupt_ret, SESSION)["liquidity_research"]
    corrupt_path.parent.mkdir(parents=True, exist_ok=True)
    corrupt_path.write_text("{corrupt json", encoding="utf-8")
    corrupt_loaded = pos._load_board_composition(None, SESSION, retained_evidence_root=corrupt_ret, held=["ALPHA"])
    assert corrupt_loaded["status"] == "UNAVAILABLE"
    assert corrupt_loaded["reason"] == "LIQUIDITY_RESEARCH_ARTIFACT_UNREADABLE"
    assert corrupt_loaded["rows"] == []

    # 6. Top-level loader exception -> fail-soft UNAVAILABLE.
    monkeypatch.setattr(pos, "_resolve_liquidity_research_path", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom")))
    err = pos._load_board_composition(repo, SESSION, held=["ALPHA"])
    assert err["status"] == "UNAVAILABLE"
    assert err["reason"] == "BOARD_COMPOSITION_LOAD_ERROR:RuntimeError"
    assert err["rows"] == []


def test_board_composition_brief_key_and_js_checks():
    default_brief = pos.build_private_owner_brief(
        session=SESSION, home_summary={}, cockpit={}, screener={},
        brief_artifact=None, bundle_sections=None, holdings_info={}, owner_focus_tickers=[],
    )
    assert default_brief["board_composition"]["authority"] == "NON_VOTING"
    assert default_brief["board_composition"]["status"] == "UNAVAILABLE"
    assert default_brief["board_composition"]["session"] == SESSION
    assert default_brief["board_composition"]["rows"] == []
    assert "DNSE" in default_brief["board_composition"]["boundary"]

    custom = pos.build_board_composition(
        _synthetic_board_composition_artifact(session=SESSION),
        session=SESSION,
        held=["ALPHA"],
        watch=["BETA"],
    )
    explicit_brief = pos.build_private_owner_brief(
        session=SESSION, home_summary={}, cockpit={}, screener={},
        brief_artifact=None, bundle_sections=None, holdings_info={}, owner_focus_tickers=[],
        board_composition=custom,
    )
    assert explicit_brief["board_composition"] == custom

    js = pos._PRIVATE_OWNER_HOLDINGS_JS
    assert "Cơ cấu khớp lệnh / thỏa thuận · chỉ tham khảo" in js
    assert "boardComp.session !== briefSession" in js
    assert "CURRENT_SESSION_DESCRIPTIVE_ELIGIBLE" in js
    assert "foreignFlowHtml + fold(rotationHtml) + fold(boardCompHtml)" in js
    for cat in ("MATCHED_ROUND_LOT", "MATCHED_ODD_LOT", "PUT_THROUGH_ROUND_LOT", "PUT_THROUGH_ODD_LOT"):
        assert cat in js
    bc_block = js.split("var boardComp = (brief && brief.board_composition) || {};", 1)[1].split("body.innerHTML =", 1)[0]
    assert "<a " not in bc_block
    assert "http://" not in bc_block and "https://" not in bc_block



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


def test_materialize_wires_foreign_flow_focus_from_runtime_root(tmp_path):
    from stocklookup_core.evidence import dnse_foreign_flow_store as ff

    runtime, web, output, op_dir = _make_runtime_fixture(tmp_path)
    ff.write_observations(
        runtime,
        "HPG",
        [
            {
                "ticker": "HPG",
                "session_date": SESSION,
                "observed_at": f"{SESSION} 15:33:12.000",
                "foreign_buy_value": 100_000_000_000,
                "foreign_sell_value": 85_000_000_000,
                "foreign_net_value": 15_000_000_000,
                "source": "DNSE",
                "source_contract_version": "dnse_foreign_flow/2026-08-10",
                "provenance": {"source_endpoint": "/price/HPG/foreign-trading"},
            }
        ],
    )
    result = _materialize(
        session=SESSION,
        runtime_root=runtime,
        web_dir=web,
        output_dir=output,
        operation_dir=op_dir,
        explicit_held_tickers=["HPG"],
        ensure_runtime=False,
        run_dashboard_tools=False,
    )
    assert result["status"] == "READY"
    brief = json.loads((output / "data/private_owner_brief.json").read_text(encoding="utf-8"))
    ff_focus = brief["foreign_flow_focus"]
    assert ff_focus["authority"] == "NON_VOTING"
    assert ff_focus["status"] == "AVAILABLE"
    assert ff_focus["session"] == SESSION
    assert [r["ticker"] for r in ff_focus["rows"]] == ["HPG"]
    assert ff_focus["rows"][0]["status"] == "CURRENT"
    assert ff_focus["rows"][0]["foreign_net_value_vnd"] == 15_000_000_000


def test_materialize_wires_board_composition_from_retained_root(tmp_path):
    from stocklookup_core.evidence.session_paths import fixed_session_artifact_paths

    runtime, web, output, op_dir = _make_runtime_fixture(tmp_path)
    repo = tmp_path / "repo"
    (repo / "config").mkdir(parents=True)
    (repo / "config" / "owner_research_focus.json").write_text(
        json.dumps({"owner_focus_tickers": ["BETA"], "broader_watchlist": ["GAMMA"]}),
        encoding="utf-8",
    )
    retained = tmp_path / "retained"
    liq_path = fixed_session_artifact_paths(retained, SESSION)["liquidity_research"]
    liq_path.parent.mkdir(parents=True, exist_ok=True)
    liq_path.write_text(
        json.dumps(_synthetic_board_composition_artifact(session=SESSION)),
        encoding="utf-8",
    )
    result = _materialize(
        session=SESSION,
        runtime_root=runtime,
        web_dir=web,
        output_dir=output,
        repo_root=repo,
        retained_evidence_root=retained,
        operation_dir=op_dir,
        explicit_held_tickers=["ALPHA"],
        ensure_runtime=False,
        run_dashboard_tools=False,
    )
    assert result["status"] == "READY"
    brief = json.loads((output / "data/private_owner_brief.json").read_text(encoding="utf-8"))
    bc = brief["board_composition"]
    assert bc["authority"] == "NON_VOTING"
    assert bc["status"] == "AVAILABLE"
    assert bc["session"] == SESSION
    assert bc["cohort"] == ["ALPHA", "BETA", "GAMMA"]
    by_ticker = {r["ticker"]: r for r in bc["rows"]}
    assert by_ticker["ALPHA"]["badge"] == "Đang nắm giữ"
    assert by_ticker["ALPHA"]["eligible"] is True
    assert by_ticker["ALPHA"]["categories"]["MATCHED_ROUND_LOT"]["provider_raw_composition_ratio"] == 0.8
    assert by_ticker["BETA"]["badge"] == "Theo dõi"
    assert by_ticker["BETA"]["eligible"] is False
    assert by_ticker["BETA"]["categories"] == {}
    assert by_ticker["GAMMA"]["eligible"] is False
    assert by_ticker["GAMMA"]["disposition"] == "PROVIDER_REJECTED"


def test_materialize_private_owner_surface_local_rights_and_exact_session(tmp_path):
    from tools import run_owner_daily as workflow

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
    from tools import run_owner_daily as workflow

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


def test_rotation_entity_class_rows_and_market_foreign_flow_note_js():
    js = pos._PRIVATE_OWNER_HOLDINGS_JS
    # Entity-class groups (a different taxonomy from provider industries) render in their own table.
    assert '"|QUALIFIED_ENTITY_CLASS|"' in js
    assert "allRotationRows.filter(function (r) { return !isEntityClassRow(r); })" in js
    assert "allRotationRows.filter(isEntityClassRow)" in js
    assert 'corporate: "Doanh nghiệp phi tài chính"' in js
    assert "esc(ENTITY_CLASS_LABEL[r.label])" in js
    # Market-wide foreign flow renders Vietnamese reason labels with raw codes in title tooltips.
    assert "flows.foreign_flow_reason_codes.map" in js
    assert "enumWithCode(FOREIGN_FLOW_REASON_LABEL, c)" in js
    assert 'brief.foreign_flow_focus.status === "AVAILABLE"' in js


def test_vietnamese_enum_label_maps_and_fallback_js():
    js = pos._PRIVATE_OWNER_HOLDINGS_JS
    # Label maps exist for all unambiguous enum code families on the private surface.
    for map_name in (
        "MARKET_STATE_LABEL",
        "DIRECTION_LABEL",
        "PRICE_FRESHNESS_LABEL",
        "PRICE_FRESHNESS_REASON_LABEL",
        "FOREIGN_FLOW_STATUS_LABEL",
        "FOREIGN_FLOW_REASON_LABEL",
        "POSTURE_LABEL",
        "POSTURE_TRANSITION_LABEL",
        "TACTICAL_ENTRY_STATE_LABEL",
        "BREAKOUT_STATE_LABEL",
        "FUNDAMENTAL_STATE_LABEL",
        "AUTHORITY_TIER_LABEL",
        "PE_TTM_METHOD_LABEL",
        "FUNDAMENTAL_WARNING_LABEL",
        "CORPORATE_EVENTS_STATUS_LABEL",
        "OWN_HISTORY_STATE_LABEL",
        "OWN_HISTORY_REASON_LABEL",
        "PORTFOLIO_STATUS_LABEL",
        "HOLDINGS_ALERT_KIND_LABEL",
        "UNRESOLVED_NOTE_LABEL",
        "SETUP_WATCH_STATE_LABEL",
        "BOARD_COMP_STATUS_LABEL",
        "BOARD_COMP_DISPOSITION_LABEL",
        "BOARD_COMP_REASON_LABEL",
        "TRACK_RECORD_STATUS_LABEL",
        "TRACK_RECORD_REASON_LABEL",
        "POLICY_EPOCH_LABEL",
    ):
        assert f"var {map_name} = {{" in js

    # Representative codes from producing Python modules have Vietnamese labels.
    for token in (
        'RISK_OFF_BROAD_WEAKNESS: "Thận trọng — suy yếu diện rộng"',
        'WEAKENING: "Suy yếu"',
        'CURRENT: "Đúng phiên"',
        'NO_MARKET_WIDE_QUALIFIED_FOREIGN_VALUE_BOUND: "',
        'ACCUMULATE_ON_RETEST: "',
        'WAIT_FOR_CONFIRMATION: "',
        'AVOID: "',
        'POSTURE_CHANGED_OTHER: "',
        'BREAKDOWN_RISK: "',
        'BELOW_PIVOT: "',
        'INSUFFICIENT: "',
        'OFFICIAL_QUALIFIED: "',
        'D3_V_OWNER: "',
        'D4_VALUATION_B: "',
        'EARNINGS_NOT_BACKED_BY_CASH: "',
        'HISTORICAL_INTELLIGENCE_ONLY: "',
        'COMPARABLE_VALUATION_HISTORY_NOT_RETAINED: "',
        'PRIVATE_PORTFOLIO_NOT_SUPPLIED: "',
        'FUNDAMENTAL_WARNINGS: "',
        'NEAR_PIVOT: "',
        'CURRENT_SESSION_DESCRIPTIVE_ELIGIBLE: "',
        'NO_CURRENT_SESSION_ACTIVE_BOARD: "',
        'SUMMARY_MISSING: "',
        'PRIOR_SESSION_NOT_GOVERNED: "',
        'FIELD_NOT_RETAINED_AT_T0: "',
    ):
        assert token in js

    # Unknown codes fall back to visible raw code; known codes move raw code to title tooltip.
    assert "return code ? (map[code] || code) : \"—\";" in js
    assert 'if (!label) return "<code>" + esc(code) + "</code>";' in js
    assert 'return \'<span title="\' + esc(code) + \'">\' + esc(label) + "</span>";' in js
    assert 'if (!label) return esc(code);' in js

    # Key render sites wire the Vietnamese label helpers.
    assert "MARKET_STATE_LABEL[marketStateCode]" in js
    assert "enumWithTitle(DIRECTION_LABEL, delta.advance_ratio_direction)" in js
    assert "enumLabel(PRICE_FRESHNESS_LABEL, pfStatus)" in js
    assert "enumWithCode(FOREIGN_FLOW_STATUS_LABEL, flows.foreign_flow_status || \"UNAVAILABLE\")" in js
    assert "enumWithTitle(TACTICAL_ENTRY_STATE_LABEL, pt.tactical_entry_state)" in js
    assert "enumWithTitle(BREAKOUT_STATE_LABEL, pt.breakout_state)" in js
    assert "enumWithTitle(POSTURE_TRANSITION_LABEL, pt.posture_transition)" in js
    assert "enumWithCode(FUNDAMENTAL_STATE_LABEL, ff.fundamental_state || \"UNAVAILABLE\")" in js
    assert "enumWithCode(CORPORATE_EVENTS_STATUS_LABEL, ce.status || \"UNAVAILABLE\")" in js
    assert "enumWithCode(OWN_HISTORY_STATE_LABEL, ownState)" in js
    assert "enumWithTitle(HOLDINGS_ALERT_KIND_LABEL, a.kind)" in js
    assert "formatAlertSummary(a)" in js
    assert "enumLabel(BOARD_COMP_DISPOSITION_LABEL, r.disposition)" in js
    assert "reasonWithCode(BOARD_COMP_REASON_LABEL, BOARD_COMP_REASON_PREFIXES, r.reason)" in js
    assert "POSTURE_LABEL[r.value]" in js


def _render_private_owner_js(brief: dict[str, Any]) -> dict[str, Any]:
    import shutil
    import subprocess

    node = shutil.which("node")
    if not node:
        pytest.skip("node not available in PATH")
    harness = r"""
const fs = require('fs');
const vm = require('vm');
const payload = JSON.parse(fs.readFileSync(0, 'utf8'));
const brief = payload.brief;
const elements = {
  'private-owner-holdings-section': { hidden: true },
  'private-owner-holdings-body': { innerHTML: '' },
  'private-owner-session-badge': { textContent: '', className: '' },
};
const styles = [];
const sandbox = {
  console,
  window: {
    BUILD_INFO: { publication_surface: 'LOCAL', market_session: brief.session },
    PRIVATE_OWNER_BRIEF: brief,
  },
  document: {
    readyState: 'complete',
    head: { appendChild: (el) => { styles.push(el.textContent); elements[el.id] = el; } },
    createElement: (tag) => ({ tagName: tag.toUpperCase(), id: '', textContent: '' }),
    getElementById: (id) => elements[id] || null,
    addEventListener: () => {},
  },
  fetch: () => Promise.reject(new Error('offline')),
};
sandbox.globalThis = sandbox;
vm.runInNewContext(payload.js, sandbox);
setImmediate(() => {
  process.stdout.write(JSON.stringify({
    styles,
    badge: elements['private-owner-session-badge'].textContent,
    html: elements['private-owner-holdings-body'].innerHTML,
  }));
});
"""
    proc = subprocess.run(
        [node, "-e", harness],
        input=json.dumps({"brief": brief, "js": pos._PRIVATE_OWNER_HOLDINGS_JS}),
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    return json.loads(proc.stdout)


def _ux_sample_brief(*, with_focus_calendar: bool = False) -> dict[str, Any]:
    session = "2026-12-22"
    cal_rows = [
        {
            "date": "2026-12-22",
            "dates": {"execution_date": "2026-12-22"},
            "ticker": "BVS",
            "ex_today": False,
            "badge": None,
            "event_type": "CASH_DIVIDEND",
            "event_state": "RECENT",
            "qualification": "EX_DATE_OFFICIAL_QUALIFIED",
            "lifecycle_state": None,
            "terms": {},
            "source": "hnx_official_rights_event_index/v1",
            "source_url": "https://hnx.vn/",
            "source_identity": "id-bvs",
            "event_id": "ev-bvs",
        },
        {
            "date": "2026-12-22",
            "dates": {"record_date": "2026-12-22"},
            "ticker": "CAR",
            "ex_today": False,
            "badge": None,
            "event_type": "AGM",
            "event_state": "RECENT",
            "qualification": "EX_DATE_OFFICIAL_QUALIFIED",
            "lifecycle_state": None,
            "terms": {},
            "source": "hnx_official_rights_event_index/v1",
            "source_url": "https://hnx.vn/",
            "source_identity": "id-car",
            "event_id": "ev-car",
        },
        {
            "date": "2026-12-22",
            "dates": {"record_date": "2026-12-22", "execution_date": "2027-01-08"},
            "ticker": "IDV",
            "ex_today": False,
            "badge": None,
            "event_type": "CASH_DIVIDEND",
            "event_state": "RECENT",
            "qualification": "EX_DATE_OFFICIAL_QUALIFIED",
            "lifecycle_state": None,
            "terms": {},
            "source": "hnx_official_rights_event_index/v1",
            "source_url": "https://hnx.vn/",
            "source_identity": "id-idv",
            "event_id": "ev-idv",
        },
        {
            "date": "2026-12-22",
            "dates": {"ex_date": "2026-12-22", "record_date": "2026-12-23", "execution_date": "2026-12-30"},
            "ticker": "EME",
            "ex_today": True,
            "badge": None,
            "event_type": "CASH_DIVIDEND",
            "event_state": "EX_DATE_TODAY",
            "qualification": "EX_DATE_OFFICIAL_QUALIFIED",
            "lifecycle_state": None,
            "terms": {},
            "source": "hnx_official_rights_event_index/v1",
            "source_url": "https://hnx.vn/",
            "source_identity": "id-eme",
            "event_id": "ev-eme",
        },
        {
            "date": "2026-12-24",
            "dates": {"ex_date": "2026-12-24", "execution_date": "2027-01-15"},
            "ticker": "A32",
            "ex_today": False,
            "badge": None,
            "event_type": "CASH_DIVIDEND",
            "event_state": "UPCOMING",
            "qualification": "EX_DATE_OFFICIAL_QUALIFIED",
            "lifecycle_state": None,
            "terms": {},
            "source": "hnx_official_rights_event_index/v1",
            "source_url": "https://hnx.vn/",
            "source_identity": "id-a32",
            "event_id": "ev-a32",
        },
        {
            "date": "2027-01-15",
            "dates": {"execution_date": "2027-01-15"},
            "ticker": "ACE",
            "ex_today": False,
            "badge": None,
            "event_type": "CASH_DIVIDEND",
            "event_state": "RECENT",
            "qualification": "EX_DATE_OFFICIAL_QUALIFIED",
            "lifecycle_state": None,
            "terms": {},
            "source": "hnx_official_rights_event_index/v1",
            "source_url": "https://hnx.vn/",
            "source_identity": "id-ace",
            "event_id": "ev-ace",
        },
    ]
    if with_focus_calendar:
        cal_rows = [
            {**cal_rows[0], "ticker": "HPG", "badge": "Đang nắm giữ", "event_id": "ev-hpg"},
            {**cal_rows[5], "ticker": "VNM", "badge": "Theo dõi", "event_id": "ev-vnm"},
            *cal_rows,
        ]
    return {
        "session": session,
        "publication_surface": "LOCAL",
        "data_rights": {"attributions_present": []},
        "question_1_market_state": {
            "session": session,
            "previous_qualified_session": "2026-12-21",
            "regime": {"market_state": "MIXED_NO_CLEAR_MARKET_REGIME"},
            "benchmark_index": {"close": 1619.59, "change_percent": 0.06},
            "breadth": {
                "session_breadth": {"up": 286, "flat": 181, "down": 333},
                "delta_vs_previous_session": {"advance_ratio_delta_percentage_points": 14.72, "advance_ratio_direction": "IMPROVING"},
            },
            "flows_and_liquidity": {
                "foreign_flow_status": "UNAVAILABLE",
                "foreign_flow_reason_codes": ["NO_MARKET_WIDE_QUALIFIED_FOREIGN_VALUE_BOUND", "UNMAPPED_FLOW_REASON_CODE"],
                "universe_turnover_proxy": {"covered_ticker_count": 796},
            },
            "sectors": {
                "leading": [
                    {"label": "bank", "advance_ratio": 0.67},
                    {"label": "dịch vụ tài chính", "advance_ratio": 0.59},
                    {"label": "corporate", "advance_ratio": 0.56},
                    {"label": "ngân hàng", "advance_ratio": 0.52},
                    {"label": "du lịch và giải trí", "advance_ratio": 0.50},
                ],
                "rotation": {
                    "status": "AVAILABLE",
                    "previous_session": "2026-12-21",
                    "rows": [
                        {
                            "group_key": "QUALIFIED_CLASSIFICATION|QUALIFIED_ENTITY_CLASS|bank",
                            "label": "bank",
                            "current_state": "LEADING",
                            "prior_state": "MIXED",
                            "momentum_delta_pp": 1.2,
                            "advance_ratio_delta_pp": 5.0,
                            "coverage": [6, 10],
                            "prior_coverage": [6, 10],
                            "reason": None,
                        },
                        {
                            "group_key": "QUALIFIED_CLASSIFICATION|QUALIFIED_ENTITY_CLASS|corporate",
                            "label": "corporate",
                            "current_state": "LEADING",
                            "prior_state": "MIXED",
                            "momentum_delta_pp": 0.8,
                            "advance_ratio_delta_pp": 4.0,
                            "coverage": [27, 40],
                            "prior_coverage": [27, 40],
                            "reason": None,
                        },
                        {
                            "group_key": "PROVIDER_DESCRIPTIVE_CLASSIFICATION|VCI|ngân hàng",
                            "label": "ngân hàng",
                            "current_state": "LEADING",
                            "prior_state": "MIXED",
                            "momentum_delta_pp": 1.5,
                            "advance_ratio_delta_pp": 6.0,
                            "coverage": [21, 25],
                            "prior_coverage": [21, 25],
                            "reason": None,
                        },
                    ],
                },
            },
        },
        "question_2_holdings": {
            "portfolio_status": "READY",
            "confirmed_count": 2,
            "holdings_alerts": [
                {
                    "ticker": "PAN",
                    "kind": "EARNINGS_QUALITY_OVERLAY",
                    "severity": "WARN",
                    "summary": "TTM earnings quality flagged observe-only (verify filings before relying on P/E).",
                },
            ],
            "confirmed_holdings": [
                {
                    "ticker": "HPG",
                    "sector": "Tài nguyên Cơ bản",
                    "position_context": {"quantity": "12100.1200000000002"},
                    "price_and_technical": {
                        "close": 19.25,
                        "change_pct": -0.0052,
                        "tactical_entry_state": "DOWNTREND",
                        "breakout_state": "BELOW_PIVOT",
                        "research_action_posture": "AVOID",
                    },
                    "filings_and_fundamentals": {
                        "fundamental_state": "IMPROVING",
                        "authority_tier": "OFFICIAL_QUALIFIED",
                        "pe_ttm_basis_methods": {
                            "D3_V_OWNER": {"pe_ttm": 5.92, "earnings_window_end": "2026-09-30"},
                        },
                    },
                    "corporate_events": {"status": "HISTORICAL_INTELLIGENCE_ONLY", "confirmed_count": 1, "planned_or_pending_count": 0},
                    "valuation_and_own_history": {
                        "own_history_state": "UNAVAILABLE",
                        "own_history_reason_codes": ["COMPARABLE_VALUATION_HISTORY_NOT_RETAINED"],
                        "methods": {
                            "P/B_OFFICIAL_RESEARCH": {"value": 1.15, "reporting_period": "2026-Q3"},
                            "market_cap": {"value": 162527067010000.0},
                        },
                    },
                },
                {
                    "ticker": "POW",
                    "sector": "Điện, nước",
                    "position_context": {"quantity": "1000"},
                    "price_and_technical": {
                        "close": 12.70,
                        "change_pct": 0.012,
                        "tactical_entry_state": "SIDEWAYS_NEUTRAL",
                        "breakout_state": "BELOW_PIVOT",
                        "research_action_posture": "UNKNOWN_CUSTOM_POSTURE",
                    },
                    "filings_and_fundamentals": {
                        "fundamental_state": "MIXED",
                        "authority_tier": "OFFICIAL_QUALIFIED",
                        "pe_ttm_basis_methods": {
                            "D3_V_OWNER": {"pe_ttm": 5.5625, "earnings_window_end": "2026-09-30"},
                            "D4_VALUATION_B": {"pe_ttm": 6.5437, "earnings_window_end": "2026-06-30"},
                        },
                    },
                    "corporate_events": {"status": "NO_RETAINED_INTELLIGENCE", "confirmed_count": 0, "planned_or_pending_count": 0},
                    "valuation_and_own_history": {
                        "own_history_state": "UNAVAILABLE",
                        "own_history_reason_codes": ["COMPARABLE_VALUATION_HISTORY_NOT_RETAINED"],
                        "methods": {
                            "P/E_TTM": {"value": 6.5437, "period_end": "2026-06-30"},
                            "P/B": {"value": 1.1234},
                            "market_cap": {"value": 38961640237600.0},
                        },
                    },
                },
            ],
            "unresolved_holdings": [
                {"ticker": "MBB", "position_state": "CURRENT_POSITION_UNRESOLVED", "note": "CURRENT_POSITION_UNRESOLVED_REVIEW_WORKBOOK"},
            ],
            "owner_focus_scope": {
                "count": 1,
                "tickers": ["VNM"],
                "records": [
                    {
                        "ticker": "VNM",
                        "sector": "Thực phẩm",
                        "position_context": None,
                        "price_and_technical": {"close": 65.0, "change_pct": 0.0, "research_action_posture": "WAIT_FOR_CONFIRMATION"},
                        "filings_and_fundamentals": {"fundamental_state": "STABLE", "pe_ttm_basis_methods": {}},
                        "corporate_events": {"status": "NO_RETAINED_INTELLIGENCE", "confirmed_count": 0, "planned_or_pending_count": 0},
                        "valuation_and_own_history": {"own_history_state": "UNAVAILABLE", "methods": {}},
                    }
                ],
            },
        },
        "event_calendar": {
            "status": "AVAILABLE",
            "session": session,
            "horizon_end": "2027-01-21",
            "source_coverage": {"hnx_rights": {"requested_ex_date_window": ["2026-12-22", "2027-01-21"]}},
            "rows": cal_rows,
        },
        "foreign_flow_focus": {
            "status": "AVAILABLE",
            "session": session,
            "cohort_count": 1,
            "current_count": 1,
            "rows": [
                {
                    "ticker": "HPG",
                    "status": "CURRENT",
                    "latest_session_date": session,
                    "foreign_buy_value_vnd": 76_000_000_000,
                    "foreign_sell_value_vnd": 60_000_000_000,
                    "foreign_net_value_vnd": 16_000_000_000,
                    "windows": {
                        "5_session": {"coverage": "unverifiable", "complete": False, "cumulative_net_value_vnd": None},
                    },
                    "missing_days": {"has_window_gap": False, "incomplete_windows": ["5_session"]},
                }
            ],
        },
        "board_composition": {
            "status": "AVAILABLE",
            "session": session,
            "coverage": {"eligible_current_session_count": 1, "reconciled_count": 1, "disposition_counts": {}},
            "rows": [],
        },
        "decision_track_record": {
            "status": "AVAILABLE",
            "session": session,
            "window_start": "2026-12-01",
            "window_end": session,
            "horizons": [{"horizon": "T+5", "mature": 10, "pending": 5, "other": 0}],
            "rows": [
                {
                    "value": "AVOID",
                    "fundamental_decision_policy_version": "FIELD_NOT_RETAINED_AT_T0",
                    "mature_T5_sample_size": 10,
                    "sample_size": 15,
                    "small_sample": True,
                    "median_forward_return_T5": -0.01,
                    "observed_positive_rate_T5": {"value": 0.4},
                    "median_CLOSE_MFE_T5": 0.02,
                    "median_CLOSE_MAE_T5": -0.03,
                }
            ],
        },
    }


def test_owner_surface_ux_order_calendar_taxonomy_qty_valuation_and_tooltips():
    import re
    from copy import deepcopy

    brief = _ux_sample_brief(with_focus_calendar=False)
    brief_before = deepcopy(brief)
    rendered = _render_private_owner_js(brief)
    html = rendered["html"]
    assert brief == brief_before  # Stored data never mutated.

    # Item 1: exact section order.
    markers = [
        "1. Chế độ",
        "Vị thế nắm giữ xác nhận",
        "Cảnh báo danh mục",
        "Vị thế chưa đối soát",
        "Phạm vi theo dõi Owner Focus",
        "Lịch sự kiện doanh nghiệp sắp tới",
        "Dòng tiền khối ngoại",
        "Luân chuyển nhóm ngành",
        "Cơ cấu khớp lệnh / thỏa thuận",
        "Kết quả nghiên cứu trước đây",
    ]
    positions = [html.find(m) for m in markers]
    assert all(p >= 0 for p in positions), dict(zip(markers, positions))
    assert positions == sorted(positions), dict(zip(markers, positions))

    # Item 2 (no held/watched events): Vietnamese one-sentence notice + closed <details> with count.
    cal_html = html[html.find("Lịch sự kiện doanh nghiệp sắp tới"):html.find("Dòng tiền khối ngoại")]
    assert "Không có sự kiện nào cho các mã đang nắm giữ hoặc theo dõi" in cal_html
    assert '<details class="mb-3"><summary' in cal_html
    assert '<details class="mb-3" open' not in cal_html
    assert "(6 sự kiện)" in cal_html

    # Item 2 (with held/watched events): focus rows shown first with badges before closed <details>.
    brief_focus = _ux_sample_brief(with_focus_calendar=True)
    html_focus = _render_private_owner_js(brief_focus)["html"]
    cal_focus = html_focus[html_focus.find("Lịch sự kiện doanh nghiệp sắp tới"):html_focus.find("Dòng tiền khối ngoại")]
    details_pos = cal_focus.find('<details class="mb-3">')
    assert details_pos > 0
    above_details = cal_focus[:details_pos]
    assert "Đang nắm giữ" in above_details and "HPG" in above_details
    assert "Theo dõi" in above_details and "VNM" in above_details
    assert "(8 sự kiện)" in cal_focus

    # Item 3: calendar display state derived from dates against session; underlying state code untouched.
    def _cal_row(ticker: str) -> str:
        m = re.search(r"<tr>(?:(?!<tr>).)*?<b>" + ticker + r"</b>.*?</tr>", cal_html)
        assert m, f"missing calendar row for {ticker}"
        return m.group(0)

    assert '<span title="RECENT">Sắp thực hiện</span>' in _cal_row("ACE")
    assert '<span title="RECENT">Sắp thực hiện</span>' in _cal_row("IDV")
    assert '<span title="RECENT">Thực hiện hôm nay</span>' in _cal_row("BVS")
    assert '<span title="RECENT">Gần đây</span>' in _cal_row("CAR")
    assert '<span title="EX_DATE_TODAY">GDKHQ hôm nay</span>' in _cal_row("EME")
    assert '<span title="UPCOMING">Sắp tới</span>' in _cal_row("A32")
    assert all(r["event_state"] == "RECENT" for r in brief["event_calendar"]["rows"] if r["ticker"] in {"ACE", "IDV", "BVS", "CAR"})

    # Item 4: "Nhóm ngành dẫn dắt" excludes entity-class rows ("bank", "corporate").
    lead_m = re.search(r"Nhóm ngành dẫn dắt</div><div>(.*?)</div>", html)
    assert lead_m
    assert lead_m.group(1) == "dịch vụ tài chính, ngân hàng, du lịch và giải trí"

    # Item 5: vi-VN quantity formatting with at most 2 decimals; stored string unchanged.
    assert "SL: 12.100,12" in html
    assert "SL: 1.000" in html
    assert "12100.1200000000002" not in html
    assert brief["question_2_holdings"]["confirmed_holdings"][0]["position_context"]["quantity"] == "12100.1200000000002"

    # Item 6: period on every multiple and "kỳ cũ hơn" when a newer-period value exists on same card.
    pow_row = re.search(r"<tr>(?:(?!<tr>).)*?>POW</a>.*?</tr>", html).group(0)
    assert "P/E TTM: <b>6.54x</b> (2026-06-30) <span class=\"badge-soft bs-amber\">kỳ cũ hơn</span>" in pow_row
    assert "5.56x [2026-09-30]" in pow_row
    assert "5.56x [2026-09-30] <span class=\"badge-soft bs-amber\">kỳ cũ hơn</span>" not in pow_row
    assert "6.54x [2026-06-30] <span class=\"badge-soft bs-amber\">kỳ cũ hơn</span>" in pow_row
    assert "P/B: <b>1.12x</b> (chưa rõ kỳ)" in pow_row

    hpg_row = re.search(r"<tr>(?:(?!<tr>).)*?>HPG</a>.*?</tr>", html).group(0)
    assert "P/B: <b>1.15x</b> (2026-Q3)" in hpg_row
    assert "kỳ cũ hơn" not in hpg_row

    # Item 7: known English codes move to title tooltip; unknown codes stay visible in <code>; observe-only alert translated.
    assert '<b title="MIXED_NO_CLEAR_MARKET_REGIME">Phân hóa — chưa rõ xu hướng</b>' in html
    assert "<code>MIXED_NO_CLEAR_MARKET_REGIME</code>" not in html
    assert "<code>NO_MARKET_WIDE_QUALIFIED_FOREIGN_VALUE_BOUND</code>" not in html
    assert "<code>CURRENT_POSITION_UNRESOLVED_REVIEW_WORKBOOK</code>" not in html
    assert "<code>OFFICIAL_QUALIFIED</code>" not in html
    assert "<code>FIELD_NOT_RETAINED_AT_T0</code>" not in html
    assert "<code>AVOID</code>" not in html
    assert "<code>UNMAPPED_FLOW_REASON_CODE</code>" in html
    assert "<code>UNKNOWN_CUSTOM_POSTURE</code>" in html
    assert 'title="TTM earnings quality flagged observe-only (verify filings before relying on P/E)."' in html
    assert "Chất lượng lợi nhuận TTM được gắn cờ chỉ quan sát (kiểm tra BCTC trước khi dựa vào P/E)." in html

    # Item 9: phone-width responsive styles and every table wrapped in .table-responsive.
    assert rendered["styles"] and "overflow-x:auto" in rendered["styles"][0] and "max-width:100%" in rendered["styles"][0]
    assert "overflow-x:auto" in pos._PRIVATE_PANEL_SECTION_HTML
    assert len(re.findall(r"<table\b", html)) == len(re.findall(r'<div class="table-responsive[^"]*"><table\b', html))

    # UTF-8 / no mojibake check.
    assert "\ufffd" not in html and "\ufffd" not in pos._PRIVATE_OWNER_HOLDINGS_JS


def test_extract_leading_and_lagging_sectors_preserves_group_key_and_alerts_keep_contract():
    brief_inner = {
        "sector_summary": {
            "sectors": [
                {"group_key": "QUALIFIED_CLASSIFICATION|QUALIFIED_ENTITY_CLASS|bank", "group_label": "bank", "leadership_state": "LEADING", "advance_ratio": 0.7, "exact_session_observed_count": 6},
                {"group_key": "PROVIDER_DESCRIPTIVE_CLASSIFICATION|VCI|ngân hàng", "group_label": "ngân hàng", "leadership_state": "LEADING", "advance_ratio": 0.6, "exact_session_observed_count": 21},
            ]
        }
    }
    extracted = pos._extract_leading_and_lagging_sectors(brief_inner, {})
    by_label = {r["label"]: r for r in extracted["leading"]}
    assert by_label["bank"]["group_key"] == "QUALIFIED_CLASSIFICATION|QUALIFIED_ENTITY_CLASS|bank"
    assert by_label["ngân hàng"]["group_key"] == "PROVIDER_DESCRIPTIVE_CLASSIFICATION|VCI|ngân hàng"

    alerts = pos._build_holdings_alerts([{"ticker": "PAN", "valuation_snapshot_local": {"earnings_quality": {"ttm_window": "2026-Q3"}}}])
    assert alerts[0]["kind"] == "EARNINGS_QUALITY_OVERLAY"
    assert alerts[0]["summary"] == "TTM earnings quality flagged observe-only (verify filings before relying on P/E)."


def test_foreign_flow_loader_binds_retained_calendar_evidence_and_fails_closed(tmp_path, monkeypatch):
    from stocklookup_core.evidence import dnse_foreign_flow_store, prospective_pit_capture_retention

    seen = []

    def fake_series(_root, ticker, *, reference_session_date=None, calendar_evidence=None):
        seen.append(calendar_evidence)
        raise ValueError("stop after binding")

    monkeypatch.setattr(dnse_foreign_flow_store, "build_series", fake_series)
    calls = []
    marker = {"contract_version": "governed_calendar_evidence_at_cutoff/v1"}

    def fake_calendar(root, *, cutoff, static_path=None):
        calls.append((root, cutoff, static_path))
        return marker

    monkeypatch.setattr(prospective_pit_capture_retention, "calendar_evidence_at_cutoff", fake_calendar)
    kwargs = dict(repo_root=tmp_path / "repo", retained_evidence_root=tmp_path / "retained")
    pos._load_foreign_flow_focus(tmp_path, SESSION, ["HPG"], **kwargs)
    assert seen == [marker]
    assert calls == [(tmp_path / "retained", SESSION + "T23:59:59+07:00",
                      tmp_path / "repo" / "config" / "governed_trading_session_calendar_v1.json")]

    def broken(*_args, **_kwargs):
        raise OSError("receipts unreadable")

    monkeypatch.setattr(prospective_pit_capture_retention, "calendar_evidence_at_cutoff", broken)
    pos._load_foreign_flow_focus(tmp_path, SESSION, ["HPG"], **kwargs)
    pos._load_foreign_flow_focus(tmp_path, SESSION, ["HPG"])
    assert seen[1:] == [None, None]


def test_attach_industry_names_only_known_labels():
    from stocklookup_core.decision.private_owner_surface import attach_industry

    index = {"rows": [{"ticker": "AAA"}, {"ticker": "BBB"}, {"ticker": "CCC"}]}
    attach_industry(index, {"cards": {"AAA": {"sector": {"label": " Bán lẻ "}}, "BBB": {"sector": {"label": None}}}})
    assert index["rows"] == [{"ticker": "AAA", "industry": "Bán lẻ"}, {"ticker": "BBB"}, {"ticker": "CCC"}]


def test_nested_public_checkout_is_rejected(tmp_path):
    runtime, web, output, op_dir = _make_runtime_fixture(tmp_path)
    (web / ".git").mkdir(exist_ok=True)
    with pytest.raises(pos.PrivateOwnerSurfaceError, match="PRIVATE_SURFACE_TARGET_MUST_NOT_BE_GIT_CHECKOUT"):
        _materialize(session=SESSION, runtime_root=runtime, web_dir=web, output_dir=web / "nested" / "private",
                     operation_dir=op_dir, ensure_runtime=False, run_dashboard_tools=False)


def test_invalid_cost_withholds_holdings_only(tmp_path):
    runtime, web, output, op_dir = _make_runtime_fixture(tmp_path)
    folder = tmp_path / "portfolio" / "owner_statements"
    folder.mkdir(parents=True)
    (folder / f"{SESSION}.json").write_text(json.dumps({
        "as_of": SESSION, "rows": [{"ticker": "AAA", "quantity": 1, "cost": float("nan")}]}))
    result = _materialize(session=SESSION, runtime_root=runtime, web_dir=web, output_dir=output,
                          portfolio_root=folder.parent, operation_dir=op_dir, ensure_runtime=False,
                          run_dashboard_tools=False)
    assert result["status"] == "READY" and result["confirmed_holdings_count"] == 0


def test_private_owner_holdings_js_labels_execution_date_and_invalid_statement():
    import re
    js = pos._PRIVATE_OWNER_HOLDINGS_JS
    match = re.search(r"var dateLabels = \{([^}]+)\};", js)
    assert match is not None and "execution_date" in match.group(1)
    assert "OWNER_STATEMENT_INVALID" in js
    assert "q2.portfolio_reason" in js
