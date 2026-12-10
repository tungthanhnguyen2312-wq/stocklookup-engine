"""L8 optional setup failures cannot remove the Daily brief or retain the collector."""
import json
import weakref

import pytest

from stocklookup_core.decision import daily_integrated_decision_brief as brief
from stocklookup_core.tactical import structure_base_setup_watch as setups
from test_structure_base_setup_watch import _bars


def _inputs(tmp_path, monkeypatch, snapshot):
    session, bars = _bars()
    paths = brief.fixed_session_artifact_paths(tmp_path, session)
    iid = {"session": session, "artifact_identity": "iid:x", "records": {
        "GOOD": {"ticker": "GOOD", "research_action_posture": "WAIT_FOR_CONFIRMATION"}}, "coverage": {}}
    for key, value in [("integrated_investment_decision_product", iid), ("exact_session_snapshot", snapshot)]:
        if value is not None:
            paths[key].parent.mkdir(parents=True, exist_ok=True)
            paths[key].write_text(json.dumps(value), encoding="utf-8")
    original = setups.collector
    sinks = []
    def collector():
        store, sink = original()
        sinks.append(weakref.ref(sink))
        return store, sink
    monkeypatch.setattr(setups, "collector", collector)
    def feedback_chain(*args, **kwargs):
        assert sinks and sinks[-1]() is None  # collector closure released before feedback
        return {}
    monkeypatch.setattr(brief.feedback_bridge, "governed_session_chain", feedback_chain)
    monkeypatch.setattr(brief.feedback_bridge, "build_prospective_feedback_status", lambda **kwargs: {})
    return session, paths


def test_real_single_decode_handles_corrupt_non_watchlist_ticker(tmp_path, monkeypatch):
    session, bars = _bars()
    obs = [dict(zip(("session", "high", "low", "close", "volume"), bar)) for bar in bars]
    session, paths = _inputs(tmp_path, monkeypatch, {"records": {"GOOD": {"observations": obs}, "BAD": {"observations": [None]}}})
    out = brief.build_from_session(root=tmp_path, session=session, next_session_brief={"current_session": session})
    result = out["opportunity_sets"]["structure_base_setups"]
    assert result["status"] == "AVAILABLE"
    assert [row["ticker"] for row in result["setups"]] == ["GOOD"]
    assert out["artifact_identity"] == brief.content_identity(out)["artifact_identity"]


@pytest.mark.parametrize("broken", [False, True])
def test_missing_or_unreadable_snapshot_preserves_brief_with_consistent_unavailable_schema(tmp_path, monkeypatch, broken):
    session, paths = _inputs(tmp_path, monkeypatch, None)
    if broken:
        paths["exact_session_snapshot"].parent.mkdir(parents=True, exist_ok=True)
        paths["exact_session_snapshot"].write_text('{"records":', encoding="utf-8")
    out = brief.build_from_session(root=tmp_path, session=session, next_session_brief={"current_session": session})
    result = out["opportunity_sets"]["structure_base_setups"]
    assert result["status"] == "UNAVAILABLE" and result["setups"] == []
    assert set(setups.build(session=session, bars_by_ticker={}, current_records={})) <= set(result)


def test_optional_setup_list_must_match_session():
    with pytest.raises(ValueError, match="STRUCTURE_BASE_SETUPS_SESSION_MISMATCH"):
        brief.build_artifact(session="2026-12-10", requested_at="2026-12-10T15:05:00+07:00",
                             integrated_decision_current={"session": "2026-12-10", "records": {}},
                             next_session_brief={"current_session": "2026-12-10"},
                             structure_base_setups=setups.unavailable("2026-12-09", "MISSING"))
