"""Canonical daily one-command operation: two-phase gate, one P3F9B owner, publication delegation."""
from __future__ import annotations

from datetime import datetime
import inspect
import json
from pathlib import Path
import shutil
import socket

import pytest
from _test_tiers import retained_evidence_root

import canonical_daily_operation as cdo
import stocklookup_core.evidence.completed_market_session_gate as gate
from stocklookup_core.decision.canonical_dashboard_runtime_release import CanonicalRuntimeReleaseError
from canonical_trusted_subset_release import CanonicalTrustedSubsetError
from daily_producer_pipeline import DailyProducerError
from governed_publication_completion import PublicationCompletionError
from stocklookup_core.acquisition.vn_time import VN_TZ

ROOT = Path(__file__).resolve().parents[1]
SESSION = "2026-08-26"
BEFORE = datetime(2026, 8, 26, 15, 29, tzinfo=VN_TZ)
AFTER = datetime(2026, 8, 26, 15, 35, tzinfo=VN_TZ)
POST_CLOSE = datetime(2026, 8, 26, 19, 19, tzinfo=VN_TZ)
SOURCE_SHA = "534e4971edf2b9be62467ce89758b6625544558d"


def _working_dates(*dates: str) -> dict:
    return {"workingDates": list(dates)}


def _p3f9b(session: str, *, requested_at: str, exact: int = 889, total: int = 1683, **extra) -> dict:
    payload = {
        "resolved_completed_session": session,
        "retained_snapshot_session": session,
        "snapshot_sha256": "a" * 64,
        "snapshot_identity": "p3f9_exact_session_snapshot:" + "a" * 64,
        "contract_version": "p3f9_exact_session_mva_snapshot/v2",
        "materialization_scope": "FULL_CANONICAL_CANDIDATE_SET",
        "unattempted_without_explicit_disposition": 0,
        "attempted_candidate_count": total,
        "exact_session_observed_count": exact,
        "requested_at": requested_at,
    }
    payload.update(extra)
    return payload


def _acquired(tmp_path: Path, session: str = SESSION, *, reused: bool = False, companion: bool = True, **snap_kw) -> dict:
    snapshot = _p3f9b(session, requested_at=snap_kw.pop("requested_at", f"{session}T19:19:00+07:00"), **snap_kw)
    if companion:
        # Every real acquisition retains its companion multi-source evidence; ordinary post-close
        # reuse refuses a companion-less snapshot (PR8 corrective).
        import stocklookup_core.decision.daily_session_level2_package as level2
        from _retained_source_fixtures import healthy_sentinel_evidence

        evidence_path = level2.session_artifact_paths(tmp_path, session)["multi_source_market_evidence"]
        evidence_path.parent.mkdir(parents=True, exist_ok=True)
        evidence_path.write_text(json.dumps(healthy_sentinel_evidence(session)), encoding="utf-8")
    return {
        "snapshot": snapshot,
        "resolved_completed_session": session,
        "coverage": {
            "exact_session_retained_count": snapshot["exact_session_observed_count"],
            "total_candidates": snapshot["attempted_candidate_count"],
            "ratio": snapshot["exact_session_observed_count"] / snapshot["attempted_candidate_count"],
        },
        "artifact_root": tmp_path,
        "eligibility": {"reused_existing_eligible_artifact": reused, "redirected": False},
        "triage_status": {},
        "paths": {},
    }


def _write_runtime(runtime_root: Path, session: str) -> None:
    runtime_root.mkdir(parents=True, exist_ok=True)
    (runtime_root / "bundle_manifest.json").write_text(json.dumps({
        "freshness": {"reference_session": session, "blocked": False, "status": "fresh"},
    }), encoding="utf-8")
    (runtime_root / "screen_snapshot.csv").write_text(
        f"ticker,exchange,date\nHPG,HSX,{session}\n", encoding="utf-8")
    (runtime_root / "market_breadth.csv").write_text(
        f"group,date\nALL,{session}\n", encoding="utf-8")
    (runtime_root / "analysis_latest.json").write_text(json.dumps({
        "summary": {"session_date": session},
    }), encoding="utf-8")
    (runtime_root / "screen_snapshot_live.csv").write_text(
        f"ticker,exchange,date\nHPG,HSX,{session}\n", encoding="utf-8")


def _producer(tmp_path: Path, session: str = SESSION) -> dict:
    return {
        "status": "COMPLETED",
        "session": session,
        "run_identity": "daily_producer_run:9f8dcbb36d9428ff772d94a3dec85d96d0a573e39d5905b433c7ba28ffb856b0",
        "run_dir": tmp_path,
        "operation": {
            "opportunity": None,
            "manifest": {"operation_identity": "daily_research_session_operation:1883a16b50f0ef2d8e367391811ad164c1742532b7d4ae3c72fe6e3c218c30e0"},
        },
        "manifest": {
            "daily_session_shadow_recommendation": {
                "status": "REUSED",
                "session": session,
                "artifact_identity": "daily_session_shadow_recommendation:test",
                "shadow_security_recommendation_identity": "shadow_security_recommendation:test",
                "fundamental_invalidation_identity": "fundamental_thesis_invalidation_precision:test",
                "source_artifact_identities": {},
            },
        },
    }


def _patch_downstream(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(cdo, "register_session_inputs", lambda *a, **k: {"status": "REGISTERED"})
    monkeypatch.setattr(cdo, "validate_and_freeze_completed_session", lambda *a, **k: {"status": "FROZEN"})
    monkeypatch.setattr(cdo, "build_enrichment_components", lambda _root, session, **_kwargs: {
        "integrated_investment_decision_product": {
            "status": "BUILT",
            "artifact": {
                "contract_version": "integrated_investment_decision_product/v1",
                "session": session,
                "artifact_identity": "integrated_investment_decision_product/v1:test",
                "records": {},
            },
        },
    })
    monkeypatch.setattr(cdo, "retain_prospective_decision_snapshot", lambda *_a, **_k: {
        "status": "RETAINED",
        "artifact": {
            "snapshot_identity": "prospective_decision_snapshot:test",
            "source_integrated_decision_artifact": {
                "artifact_identity": "integrated_investment_decision_product/v1:test",
            },
        },
        "path": tmp_path / "prospective-decision-snapshot.json",
    })
    monkeypatch.setattr(cdo, "build_decision_packet", lambda *a, **k: {"artifact_identity": "current_research_decision_packet:ed1bfde1"})
    monkeypatch.setattr(cdo, "run_prospective_collection", lambda *a, **k: {
        "status": "COLLECTED", "snapshot": {"snapshot_id": "prospective_research_cohort_snapshot:6b98b392"}, "path": str(tmp_path),
    })
    monkeypatch.setattr(cdo, "build_tiered_bundle", lambda *a, **k: {
        "session_handoff_bundle": {}, "bundle_dir": tmp_path,
    })
    monkeypatch.setattr(cdo, "run_post_handoff_observers", lambda *a, **k: {
        "multi_session_signal_velocity": {"status": "UNAVAILABLE"},
        "current_foreign_flow_enrichment": {"status": "UNAVAILABLE"},
        "flow_price_divergence_shadow": {"status": "UNAVAILABLE"},
    })
    monkeypatch.setattr(cdo, "run_post_handoff_prospective_outcome_feedback", lambda *a, **k: {"status": "UNAVAILABLE"})
    monkeypatch.setattr(cdo, "run_post_handoff_presentation_projection", lambda *a, **k: {"status": "UNAVAILABLE"})


def _run(tmp_path: Path, monkeypatch, *, now=POST_CLOSE, session=SESSION, complete_publication=False,
         acquire_fn=None, producer_fn=None, runtime_fn=None, trusted_fn=None, publication_runner=None,
         working=None, exact=None, runtime_session=None, enrichment_fn=None,
         tiered_bundle_fn=None, post_handoff_observers_fn=None, post_handoff_feedback_fn=None,
         presentation_projection_fn=None, **kwargs):
    _patch_downstream(monkeypatch, tmp_path)
    if enrichment_fn is not None:
        monkeypatch.setattr(cdo, "build_enrichment_components", enrichment_fn)
    if tiered_bundle_fn is not None:
        monkeypatch.setattr(cdo, "build_tiered_bundle", tiered_bundle_fn)
    if post_handoff_observers_fn is not None:
        monkeypatch.setattr(cdo, "run_post_handoff_observers", post_handoff_observers_fn)
    if post_handoff_feedback_fn is not None:
        monkeypatch.setattr(cdo, "run_post_handoff_prospective_outcome_feedback", post_handoff_feedback_fn)
    if presentation_projection_fn is not None:
        monkeypatch.setattr(cdo, "run_post_handoff_presentation_projection", presentation_projection_fn)
    runtime = tmp_path / "runtime"
    _write_runtime(runtime, runtime_session or session)

    calls = {"acquire": 0, "runtime": 0, "trusted": 0, "producer": 0, "publication": []}

    def acquire(*a, **k):
        calls["acquire"] += 1
        if acquire_fn:
            return acquire_fn(*a, **k)
        return _acquired(tmp_path, session)

    def produce(*a, **k):
        calls["producer"] += 1
        if producer_fn:
            return producer_fn(*a, **k)
        return _producer(tmp_path, session)

    def runtime_mat(*a, **k):
        calls["runtime"] += 1
        if runtime_fn:
            return runtime_fn(*a, **k)
        return {"session": session, "live_count": 889}

    def trusted_mat(*a, **k):
        calls["trusted"] += 1
        if trusted_fn:
            return trusted_fn(*a, **k)
        return {"session": session, "trusted_subset_ready": True, "records_fingerprint": "fp"}

    def pub_runner(argv):
        calls["publication"].append(list(argv))
        if publication_runner:
            return publication_runner(argv)
        return {
            "publication_state": "PUBLISHED",
            "release_source_sha": SOURCE_SHA,
            "dashboard_ci_status": "SUCCESS",
            "deploy_pages_status": "SUCCESS",
            "public_byte_identity": "PASS",
            "attestation_identity": "governed_publication_attestation:test",
        }

    record = cdo.run_canonical_daily_operation(
        tmp_path,
        runtime,
        session,
        now=now,
        complete_publication=complete_publication,
        working_dates_evidence=working if working is not None else _working_dates(session, "2026-08-27"),
        exact_session_evidence=exact,
        acquire_fn=acquire,
        producer_fn=produce,
        runtime_fn=runtime_mat,
        trusted_fn=trusted_mat,
        publication_runner=pub_runner if complete_publication else None,
        out_dir=tmp_path / "operations-review",
        **kwargs,
    )
    record["_calls"] = calls
    return record


def _completed_registry(root: Path, *sessions: str) -> None:
    path = root / "config" / "daily_research_session_input_registry.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"completed_sessions": {
        session: {"status": "COMPLETED_RETAINED_EVIDENCE", "trading_day_valid": True,
                  "completion_evidence": {"basis": "EXACT_SESSION_UPSTREAM_ARTIFACT_REGISTRY"}}
        for session in sessions
    }}), encoding="utf-8")


def test_canonical_producer_receives_explicit_preseal_brief_builder(monkeypatch, tmp_path):
    seen = {}

    def brief_builder(operation):
        integrated = operation["integrated_delivery"]["integrated_investment_decision_product"]
        seen["integrated_identity"] = integrated["artifact_identity"]
        return {
            "contract_version": "daily_integrated_decision_brief/v1",
            "session": SESSION,
            "artifact_identity": "daily_integrated_decision_brief/v1:canonical-test",
            "source_artifact_identities": {
                "integrated_investment_decision_product": integrated["artifact_identity"],
            },
            "coverage": {"watchlist_coverage": 11},
        }

    def producer(*_args, **kwargs):
        builder = kwargs["daily_integrated_decision_brief_builder"]
        draft = {
            "manifest": {"market_session": SESSION},
            "integrated_delivery": {
                "integrated_investment_decision_product": kwargs["integrated_investment_decision_product"],
            },
        }
        generated = builder(draft)
        seen["brief_identity"] = generated["artifact_identity"]
        return _producer(tmp_path, SESSION)

    _run(
        tmp_path, monkeypatch,
        producer_fn=producer,
        daily_integrated_decision_brief_builder=brief_builder,
    )
    assert seen == {
        "integrated_identity": "integrated_investment_decision_product/v1:test",
        "brief_identity": "daily_integrated_decision_brief/v1:canonical-test",
    }


def test_production_call_shape_resolves_load_registry_without_nameerror(monkeypatch, tmp_path):
    """Regression for the 2026-09-11 Daily release blocker.

    canonical_daily_operation.py:691 calls ``load_registry(root)`` only when the caller
    supplies neither ``producer_fn`` nor ``daily_integrated_decision_brief_builder`` --
    exactly the real production shape used by stocklookup.py's Daily entrypoint. Every
    other test in this file routes through ``_run()``, which always injects a
    ``producer_fn`` and therefore never reaches this branch; it was reachable only by a
    genuine production run, which is how commit 354361b shipped a call to
    ``load_registry`` with no corresponding import and stayed green through CI.
    """
    _patch_downstream(monkeypatch, tmp_path)
    runtime = tmp_path / "runtime"
    _write_runtime(runtime, SESSION)
    registry_path = tmp_path / "config" / "daily_research_session_input_registry.json"
    registry_path.parent.mkdir(parents=True, exist_ok=True)
    registry_path.write_text(json.dumps({
        "contract_version": "daily_research_session_input_registry/v1",
        "completed_sessions": {},
    }), encoding="utf-8")

    captured: dict = {}

    def fake_run_daily_producer(*_args, **kwargs):
        captured["daily_integrated_decision_brief_builder"] = kwargs.get("daily_integrated_decision_brief_builder")
        return _producer(tmp_path, SESSION)

    monkeypatch.setattr(cdo, "run_daily_producer", fake_run_daily_producer)

    record = cdo.run_canonical_daily_operation(
        tmp_path, runtime, SESSION,
        now=POST_CLOSE, complete_publication=False,
        working_dates_evidence=_working_dates(SESSION, "2026-08-27"),
        exact_session_evidence=None,
        acquire_fn=lambda *a, **k: _acquired(tmp_path, SESSION),
        producer_fn=None,
        runtime_fn=lambda *a, **k: {"session": SESSION, "live_count": 889},
        trusted_fn=lambda *a, **k: {"session": SESSION, "trusted_subset_ready": True, "records_fingerprint": "fp"},
        publication_runner=None,
        out_dir=tmp_path / "operations-review",
    )

    assert record is not None
    assert "daily_integrated_decision_brief_builder" in captured
    assert callable(captured["daily_integrated_decision_brief_builder"])


def test_production_evaluated_valuation_avoids_whole_file_unicode(monkeypatch, tmp_path):
    from stocklookup_core.decision.daily_session_level2_package import session_artifact_paths
    from stocklookup_core.valuation import current_valuation_opportunity_integration as valuation
    _patch_downstream(monkeypatch, tmp_path)
    runtime = tmp_path / "runtime"
    _write_runtime(runtime, SESSION)
    registry = tmp_path / "config/daily_research_session_input_registry.json"
    registry.parent.mkdir(parents=True, exist_ok=True)
    registry.write_text(json.dumps({"contract_version": "daily_research_session_input_registry/v1",
                                    "completed_sessions": {}}), encoding="utf-8")
    path = session_artifact_paths(tmp_path, SESSION)["current_valuation_evaluated"]
    path.parent.mkdir(parents=True, exist_ok=True)
    expected = {"records": {str(i): {"opaque": "x" * 1024**2} for i in range(18)},
                "metadata": {"unknown": None, "flag": False, "text": "Việt Nam"}}
    path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
    original_read = Path.read_text
    def read(self, *args, **kwargs):
        if self == path:
            pytest.fail("production evaluated valuation created a whole-file Unicode buffer")
        return original_read(self, *args, **kwargs)
    monkeypatch.setattr(Path, "read_text", read)
    monkeypatch.setattr(valuation, "accept_evaluated_valuation", lambda value: value)
    class ReachedProducer(Exception):
        pass
    def producer(*args, **kwargs):
        assert kwargs["evaluated_valuation"] == expected
        raise ReachedProducer
    monkeypatch.setattr(cdo, "run_daily_producer", producer)
    with pytest.raises(ReachedProducer):
        cdo.run_canonical_daily_operation(
            tmp_path, runtime, SESSION, now=POST_CLOSE, complete_publication=False,
            working_dates_evidence=_working_dates(SESSION, "2026-08-27"),
            acquire_fn=lambda *a, **k: _acquired(tmp_path, SESSION), producer_fn=None,
            out_dir=tmp_path / "operations-review")


@pytest.mark.parametrize("producer_retains", [False, True])
def test_evaluated_arguments_end_at_producer_without_changing_returned_graph_ownership(monkeypatch, tmp_path, producer_retains):
    import weakref
    from stocklookup_core.decision.daily_session_level2_package import session_artifact_paths
    from stocklookup_core.valuation import current_valuation_opportunity_integration as valuation
    _patch_downstream(monkeypatch, tmp_path)
    runtime = tmp_path / "runtime"
    _write_runtime(runtime, SESSION)
    registry = tmp_path / "config/daily_research_session_input_registry.json"
    registry.parent.mkdir(parents=True, exist_ok=True)
    registry.write_text(json.dumps({"contract_version": "daily_research_session_input_registry/v1",
                                    "completed_sessions": {}}), encoding="utf-8")
    path = session_artifact_paths(tmp_path, SESSION)["current_valuation_evaluated"]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('{"records":{"AAA":{"opaque":"preserved"}}}', encoding="utf-8")
    references = []
    class Graph(dict):
        pass
    def accept(value):
        graph = Graph(value)
        references.append(weakref.ref(graph))
        return graph
    monkeypatch.setattr(valuation, "accept_evaluated_valuation", accept)
    def producer(*args, **kwargs):
        assert kwargs["evaluated_valuation"]["records"]["AAA"]["opaque"] == "preserved"
        result = _producer(tmp_path)
        if producer_retains:
            result["operation"]["borrowed_evaluated"] = kwargs["evaluated_valuation"]
        return result
    monkeypatch.setattr(cdo, "run_daily_producer", producer)
    observed = []
    def materialize(*args, **kwargs):
        observed.append(True)
        assert (references[0]() is not None) == producer_retains
        return {"session": SESSION, "live_count": 889}
    cdo.run_canonical_daily_operation(
        tmp_path, runtime, SESSION, now=POST_CLOSE, complete_publication=False,
        working_dates_evidence=_working_dates(SESSION, "2026-08-27"),
        acquire_fn=lambda *a, **k: _acquired(tmp_path, SESSION), producer_fn=None,
        runtime_fn=materialize,
        trusted_fn=lambda *a, **k: {"session": SESSION, "trusted_subset_ready": True, "records_fingerprint": "fp"},
        out_dir=tmp_path / "operations-review")
    assert observed == [True]


def test_production_call_shape_reads_registry_for_comparator_only_after_freeze(monkeypatch, tmp_path):
    """SESSION_REGISTRY_PROMOTION_AND_COMPARISON_SEMANTICS_CORRECTIVE_V1 production-call-shape
    regression: the exact same producer_fn=None branch that constructs
    ``preseal_brief_builder`` (canonical_daily_operation.py ~L695) must call ``load_registry(root)``
    -- the registry the comparison resolver and comparison_metadata are built from -- strictly
    after ``validate_and_freeze_completed_session`` has run, never before. A refactor that moved
    the registry read earlier would silently feed the comparator a pre-freeze, stale registry
    view. This is the exact production call shape (no producer_fn, no explicit brief builder
    injected) that let the 2026-09-11 load_registry NameError ship unnoticed; every other test in
    this file routes through _run()'s producer_fn seam and never reaches this branch."""
    order: list[str] = []
    _patch_downstream(monkeypatch, tmp_path)

    def freeze(*_a, **_k):
        order.append("freeze")
        return {"status": "FROZEN"}

    def load_registry_spy(*_a, **_k):
        order.append("load_registry")
        return {"completed_sessions": {}, "sessions": {}}

    monkeypatch.setattr(cdo, "validate_and_freeze_completed_session", freeze)
    monkeypatch.setattr(cdo, "load_registry", load_registry_spy)

    def fake_run_daily_producer(*_args, **kwargs):
        order.append("daily_producer")
        return _producer(tmp_path, SESSION)

    monkeypatch.setattr(cdo, "run_daily_producer", fake_run_daily_producer)
    runtime = tmp_path / "runtime"
    _write_runtime(runtime, SESSION)

    cdo.run_canonical_daily_operation(
        tmp_path, runtime, SESSION,
        now=POST_CLOSE, complete_publication=False,
        working_dates_evidence=_working_dates(SESSION, "2026-08-27"),
        exact_session_evidence=None,
        acquire_fn=lambda *a, **k: _acquired(tmp_path, SESSION),
        producer_fn=None,
        runtime_fn=lambda *a, **k: {"session": SESSION, "live_count": 889},
        trusted_fn=lambda *a, **k: {"session": SESSION, "trusted_subset_ready": True, "records_fingerprint": "fp"},
        publication_runner=None,
        out_dir=tmp_path / "operations-review",
    )

    assert "freeze" in order and "load_registry" in order
    assert order.index("freeze") < order.index("load_registry") < order.index("daily_producer")


def test_production_call_shape_macro_refresh_and_load_run_once_before_producer(monkeypatch, tmp_path):
    """AI_HANDOFF_FRESHNESS_AND_SOURCE_CONVERGENCE_V1 ordering regression: the macro
    synchronizer must run at most once (no duplicate refresh for AI vs. Dashboard), and it
    -- along with loading the resulting snapshot into a presentation context -- must happen
    strictly before the Daily Producer, so the AI handoff can carry the exact same retained
    macro evidence the Dashboard later reuses from disk. Uses the production call shape
    (producer_fn=None), the same seam that let the 2026-09-11 load_registry NameError and
    the original macro-after-Producer ordering gap both ship unnoticed."""
    order: list[str] = []
    _patch_downstream(monkeypatch, tmp_path)
    monkeypatch.setattr(cdo, "load_registry", lambda *_a, **_k: {"completed_sessions": {}, "sessions": {}})

    refresh_calls: list[int] = []

    def fake_refresh(_root, _runtime_root):
        refresh_calls.append(1)
        order.append("macro_refresh")
        return {"status": "REFRESHED", "reason_code": None}

    monkeypatch.setattr(cdo, "refresh_macro_snapshot", fake_refresh)

    load_calls: list[int] = []

    def fake_load(_root, _runtime_root, *, macro_refresh, generated_at):
        load_calls.append(1)
        order.append("macro_load")
        assert macro_refresh == {"status": "REFRESHED", "reason_code": None}
        return {"status": "AVAILABLE", "artifact_identity": "macro_presentation_context:test"}

    monkeypatch.setattr(cdo, "build_macro_presentation_context", fake_load)

    captured: dict = {}
    events = []

    def fake_run_daily_producer(*_args, **kwargs):
        order.append("daily_producer")
        captured["macro_presentation_context"] = kwargs.get("macro_presentation_context")
        kwargs["progress_callback"]({"subtask": "producer_seal_detail", "status": "BEGIN"})
        kwargs["progress_callback"]({"subtask": "producer_seal_detail", "status": "END"})
        return _producer(tmp_path, SESSION)

    monkeypatch.setattr(cdo, "run_daily_producer", fake_run_daily_producer)
    runtime = tmp_path / "runtime"
    _write_runtime(runtime, SESSION)

    result = cdo.run_canonical_daily_operation(
        tmp_path, runtime, SESSION,
        now=POST_CLOSE, complete_publication=False,
        working_dates_evidence=_working_dates(SESSION, "2026-08-27"),
        exact_session_evidence=None,
        acquire_fn=lambda *a, **k: _acquired(tmp_path, SESSION),
        producer_fn=None,
        progress_callback=events.append,
        runtime_fn=lambda *a, **k: {"session": SESSION, "live_count": 889},
        trusted_fn=lambda *a, **k: {"session": SESSION, "trusted_subset_ready": True, "records_fingerprint": "fp"},
        publication_runner=None,
        out_dir=tmp_path / "operations-review",
    )

    seal_events = [(e["subtask"], e["status"]) for e in events
                   if e.get("subtask") in {"producer_seal", "producer_seal_detail"}]
    assert seal_events == [
        ("producer_seal", "BEGIN"), ("producer_seal", "END"),
        ("producer_seal", "BEGIN"), ("producer_seal", "END"),
        ("producer_seal", "BEGIN"), ("producer_seal_detail", "BEGIN"),
        ("producer_seal_detail", "END"), ("producer_seal", "END"),
    ]
    assert len(refresh_calls) == 1, "macro refresh must run at most once per operation"
    assert len(load_calls) == 1
    assert order.index("macro_refresh") < order.index("macro_load") < order.index("daily_producer")
    # Producer must receive the exact same macro presentation context object later surfaced
    # on the operation record -- not a second, independently-loaded copy.
    assert captured["macro_presentation_context"] == {"status": "AVAILABLE", "artifact_identity": "macro_presentation_context:test"}
    assert result["macro_presentation_context_status"] == "AVAILABLE"


def test_macro_refresh_failure_does_not_block_core_daily_and_reports_unavailable(monkeypatch, tmp_path):
    """A failed macro refresh must degrade to an explicit unavailable macro presentation
    context, never abort or weaken the exact-session equity core."""
    _patch_downstream(monkeypatch, tmp_path)
    monkeypatch.setattr(cdo, "load_registry", lambda *_a, **_k: {"completed_sessions": {}, "sessions": {}})
    monkeypatch.setattr(cdo, "refresh_macro_snapshot", lambda *_a, **_k: {
        "status": "FAILED", "reason_code": "MACRO_SYNC_EXTERNAL_OR_PIPELINE_FAILURE",
    })
    monkeypatch.setattr(cdo, "run_daily_producer", lambda *_a, **_k: _producer(tmp_path, SESSION))
    runtime = tmp_path / "runtime"
    _write_runtime(runtime, SESSION)

    result = cdo.run_canonical_daily_operation(
        tmp_path, runtime, SESSION,
        now=POST_CLOSE, complete_publication=False,
        working_dates_evidence=_working_dates(SESSION, "2026-08-27"),
        exact_session_evidence=None,
        acquire_fn=lambda *a, **k: _acquired(tmp_path, SESSION),
        producer_fn=None,
        runtime_fn=lambda *a, **k: {"session": SESSION, "live_count": 889},
        trusted_fn=lambda *a, **k: {"session": SESSION, "trusted_subset_ready": True, "records_fingerprint": "fp"},
        publication_runner=None,
        out_dir=tmp_path / "operations-review",
    )

    assert result["daily_operation_state"] in {"LOCAL_COMPLETE", "PUBLISHED"}
    assert result["macro_refresh"]["status"] == "FAILED"
    assert result["macro_presentation_context_status"] == "UNAVAILABLE"


def test_sunday_auto_resolves_latest_governed_completed_session_without_floor(monkeypatch, tmp_path):
    sunday = datetime(2026, 8, 30, 13, 0, tzinfo=VN_TZ)
    target = "2026-08-28"
    _completed_registry(tmp_path, target)
    exact = _p3f9b(target, requested_at="2026-08-28T19:19:00+07:00")
    monkeypatch.setattr(gate, "load_exact_session_evidence_from_root", lambda *_args: exact)
    resolution = gate.resolve_latest_qualified_completed_session(tmp_path, sunday.date().isoformat())
    assert resolution and resolution["session"] == target
    monkeypatch.setattr(cdo, "resolve_latest_qualified_completed_session", lambda *_args: resolution)
    record = _run(
        tmp_path, monkeypatch, now=sunday, session=None, runtime_session=target,
        working=_working_dates("2026-08-31", "2026-09-01"),
        acquire_fn=lambda *_args, **_kwargs: _acquired(tmp_path, target, reused=True),
        producer_fn=lambda *_args, **_kwargs: _producer(tmp_path, target),
        runtime_fn=lambda *_args, **_kwargs: {"session": target, "live_count": 889},
        trusted_fn=lambda *_args, **_kwargs: {"session": target, "trusted_subset_ready": True},
    )
    assert record["session"] == target
    assert record["phase_a"]["automatic_non_trading_resolution"]["session"] == target


def test_holiday_auto_resolution_uses_ledger_not_calendar_day_subtraction(monkeypatch, tmp_path):
    holiday = datetime(2026, 9, 2, 13, 0, tzinfo=VN_TZ)
    target = "2026-08-28"
    _completed_registry(tmp_path, "2026-08-27", target)
    exact = _p3f9b(target, requested_at="2026-08-28T19:19:00+07:00")
    monkeypatch.setattr(gate, "load_exact_session_evidence_from_root", lambda _root, session: exact if session == target else None)
    resolution = gate.resolve_latest_qualified_completed_session(tmp_path, holiday.date().isoformat())
    assert resolution and resolution["session"] == target


def test_non_trading_day_without_qualified_ledger_evidence_fails_closed():
    result = gate.evaluate_attempt_eligibility(
        requested_at=datetime(2026, 8, 30, 13, 0, tzinfo=VN_TZ),
        working_dates_evidence=_working_dates("2026-08-31", "2026-09-01"),
    )
    assert result["attempt_gate_status"] == gate.STATUS_PROVIDER_EVIDENCE_UNAVAILABLE
    assert "NON_TRADING_DAY_NO_QUALIFIED_COMPLETED_SESSION" in result["reason_codes"]


def test_before_safety_floor_no_acquisition(tmp_path, monkeypatch):
    def forbidden(*a, **k):
        raise AssertionError("acquisition_must_not_run")

    with pytest.raises(cdo.CanonicalDailyOperationError) as exc:
        _run(tmp_path, monkeypatch, now=BEFORE, acquire_fn=forbidden)
    assert exc.value.stage == cdo.STAGE_TOO_EARLY


def test_phase_a_eligible_after_floor_not_completion_ready_before_acquisition(tmp_path):
    phase_a = gate.evaluate_attempt_eligibility(
        requested_at=AFTER,
        requested_session=SESSION,
        working_dates_evidence=_working_dates(SESSION),
    )
    phase_b = gate.evaluate_completed_market_session_gate(
        requested_at=AFTER,
        requested_session=SESSION,
        working_dates_evidence=_working_dates(SESSION),
    )
    assert phase_a["attempt_gate_status"] == gate.STATUS_ATTEMPT_ELIGIBLE
    assert phase_b["completion_gate_status"] != gate.STATUS_READY
    assert phase_b["completion_gate_status"] == gate.STATUS_EXACT_SESSION_EVIDENCE_INSUFFICIENT


def test_time_alone_cannot_establish_phase_b():
    phase_b = gate.evaluate_completed_market_session_gate(
        requested_at=AFTER,
        requested_session=SESSION,
        working_dates_evidence=_working_dates(SESSION),
    )
    assert phase_b["completion_gate_status"] != gate.STATUS_READY
    assert phase_b["ready_semantic"] is None


def test_one_valid_exact_session_acquisition_phase_b_ready(tmp_path, monkeypatch):
    record = _run(tmp_path, monkeypatch)
    assert record["phase_b"]["status"] == gate.STATUS_READY
    assert record["session_gate"] == gate.READY_SEMANTIC
    assert record["_calls"]["acquire"] == 1


def test_backdated_retained_session_uses_exact_evidence_and_preserves_requested_session(tmp_path, monkeypatch):
    backdated_now = datetime(2026, 8, 30, 20, 5, tzinfo=VN_TZ)
    seen_sessions = []

    def acquire(_root, requested_session, *_args, **_kwargs):
        seen_sessions.append(requested_session)
        return _acquired(tmp_path, requested_session, reused=True)

    record = _run(
        tmp_path,
        monkeypatch,
        now=backdated_now,
        working=_working_dates("2026-08-31", "2026-09-01"),
        exact=_p3f9b(SESSION, requested_at="2026-08-26T19:19:00+07:00"),
        acquire_fn=acquire,
    )
    assert record["phase_a"]["status"] == gate.STATUS_ATTEMPT_ELIGIBLE
    assert record["phase_b"]["status"] == gate.STATUS_READY
    assert seen_sessions == [SESSION]


def test_2026_08_26_retained_artifact_is_loaded_read_only_without_regeneration(tmp_path, monkeypatch):
    nodash = SESSION.replace("-", "")
    retained = (
        tmp_path / "operations-review" / "canonical-post-close-v1" / SESSION
        / "post-close-attempt-191900" / "operations-review"
        / f"p3f9b-market-wide-exact-session-scaleout-{nodash}"
        / "p3f9b_market_wide_exact_session_scaleout_artifact.json"
    )
    retained.parent.mkdir(parents=True)
    retained.write_text(gate.canonical_dump({
        "artifact_identity": "p3f9b_market_wide_exact_session_scaleout:" + "c" * 64,
        "artifact_sha256": "c" * 64,
        "contract_version": "p3f9b_market_wide_exact_session_scaleout/v1",
        "execution_timestamp": "2026-08-26T19:19:00+07:00",
        "exact_session_coverage": {"attempted_candidate_count": 1683, "exact_session_observed_count": 889},
        "resolved_session": {
            "resolved_completed_session": SESSION,
            "retained_snapshot_session": SESSION,
            "execution_timestamp": "2026-08-26T19:19:00+07:00",
        },
        "snapshot_identity": "p3f9_exact_session_snapshot:" + "c" * 64,
    }), encoding="utf-8")
    original_bytes = retained.read_bytes()
    record = _run(
        tmp_path,
        monkeypatch,
        now=datetime(2026, 8, 30, 20, 5, tzinfo=VN_TZ),
        working=_working_dates("2026-08-31", "2026-09-01"),
    )
    assert record["phase_a"]["status"] == gate.STATUS_ATTEMPT_ELIGIBLE
    assert retained.read_bytes() == original_bytes


def test_backdated_historical_session_without_exact_evidence_requests_exact_target(tmp_path, monkeypatch):
    seen_sessions = []

    def acquire(_root, requested_session, *_args, **_kwargs):
        seen_sessions.append(requested_session)
        return _acquired(tmp_path, requested_session)

    record = _run(
        tmp_path,
        monkeypatch,
        now=datetime(2026, 8, 30, 20, 5, tzinfo=VN_TZ),
        working=_working_dates("2026-08-31", "2026-09-01"),
        acquire_fn=acquire,
    )
    assert record["phase_a"]["status"] == gate.STATUS_ATTEMPT_ELIGIBLE
    assert seen_sessions == [SESSION]


def test_stale_prior_session_response_fails(tmp_path, monkeypatch):
    def acquire(*a, **k):
        return _acquired(tmp_path, "2026-08-21", requested_at="2026-08-21T19:19:00+07:00")

    with pytest.raises(cdo.CanonicalDailyOperationError) as exc:
        _run(tmp_path, monkeypatch, acquire_fn=acquire)
    assert exc.value.stage == cdo.STAGE_BLOCKED_POST_ACQUISITION


def test_future_explicit_session_fails(tmp_path, monkeypatch):
    with pytest.raises(cdo.CanonicalDailyOperationError) as exc:
        _run(tmp_path, monkeypatch, now=AFTER, session="2026-08-27")
    assert exc.value.stage == cdo.STAGE_FUTURE_SESSION


def test_weekend_fails(tmp_path, monkeypatch):
    with pytest.raises(cdo.CanonicalDailyOperationError) as exc:
        cdo.run_canonical_daily_operation(
            tmp_path, tmp_path / "runtime", "2026-08-29",
            now=datetime(2026, 8, 29, 20, 5, tzinfo=VN_TZ),
            working_dates_evidence=_working_dates("2026-08-31", "2026-09-01"),
            acquire_fn=lambda *a, **k: (_ for _ in ()).throw(AssertionError("no acquire")),
            out_dir=tmp_path / "ops",
        )
    assert exc.value.stage == cdo.STAGE_NON_WORKING_DATE


def test_holiday_in_observed_window_fails(tmp_path, monkeypatch):
    with pytest.raises(cdo.CanonicalDailyOperationError) as exc:
        cdo.run_canonical_daily_operation(
            tmp_path, tmp_path / "runtime", "2026-09-02",
            now=datetime(2026, 9, 2, 20, 5, tzinfo=VN_TZ),
            working_dates_evidence=_working_dates("2026-09-01", "2026-09-03"),
            acquire_fn=lambda *a, **k: (_ for _ in ()).throw(AssertionError("no acquire")),
            out_dir=tmp_path / "ops",
        )
    assert exc.value.stage == cdo.STAGE_NON_WORKING_DATE


def test_provider_evidence_unavailable_fails_precisely(tmp_path, monkeypatch):
    with pytest.raises(cdo.CanonicalDailyOperationError) as exc:
        _run(tmp_path, monkeypatch, working={})
    assert exc.value.stage == cdo.STAGE_PROVIDER_EVIDENCE_UNAVAILABLE


def test_canonical_post_close_error_from_acquisition_is_classified_not_ready(tmp_path, monkeypatch):
    # A deliberate, evidence-based refusal (thin/partial coverage, session mismatch, missing
    # snapshot, ...) from acquire_and_materialize itself is genuinely "not ready yet".
    def acquire(*a, **k):
        raise cdo.CanonicalPostCloseError(
            "REFUSE_CANONICAL_POST_CLOSE:PARTIAL_OR_INTRADAY_SESSION_EVIDENCE:"
            "exact=17:total=1683:ratio=0.0101:floor=0.2"
        )

    with pytest.raises(cdo.CanonicalDailyOperationError) as exc:
        _run(tmp_path, monkeypatch, acquire_fn=acquire)
    assert exc.value.stage == cdo.STAGE_BLOCKED_ACQUISITION
    assert exc.value.stage in cdo.POST_ACQUISITION_NOT_READY_STAGES
    assert exc.value.stage in cdo.NOT_READY_STAGES


@pytest.mark.parametrize("exc_factory", [
    lambda: FileNotFoundError(
        2, "No such file or directory",
        "market-wide-current-technical-coverage-scaleout-v1-20260903/"
        "market_wide_current_technical_coverage_recovery_artifact.json",
    ),
    lambda: __import__("subprocess").CalledProcessError(
        1, ["python", "tools/run_market_wide_current_technical_coverage_scaleout.py", "--consolidate"],
    ),
    lambda: TypeError("unexpected keyword argument"),
])
def test_unexpected_exception_from_acquisition_is_a_genuine_pipeline_failure_not_data_not_ready(tmp_path, monkeypatch, exc_factory):
    # Real live regression (2026-09-03): a FileNotFoundError raised deep inside acquire_and_
    # materialize (technical-recovery consolidate() crashing on an absent output directory)
    # surfaced as DAILY_OPERATION_STATE=BLOCKED_ACQUISITION / Status: POST_CLOSE_DATA_NOT_READY --
    # indistinguishable from routine thin session evidence. Any unexpected exception type raised
    # from the acquisition stage must classify as the distinct, non-"not-ready" failure stage
    # instead, whatever its concrete type (FileNotFoundError; subprocess.CalledProcessError, the
    # real shape run_cmd's subprocess.run(check=True) raises for a failing child tool; or a plain
    # programming defect like TypeError).
    def acquire(*a, **k):
        raise exc_factory()

    with pytest.raises(cdo.CanonicalDailyOperationError) as exc:
        _run(tmp_path, monkeypatch, acquire_fn=acquire)
    assert exc.value.stage == cdo.STAGE_FAILED_ACQUISITION_PIPELINE
    assert exc.value.stage not in cdo.POST_ACQUISITION_NOT_READY_STAGES
    assert exc.value.stage not in cdo.NOT_READY_STAGES


def test_exactly_one_market_wide_acquisition(tmp_path, monkeypatch):
    record = _run(tmp_path, monkeypatch)
    assert record["market_acquisition_attempts"] == 1
    assert record["_calls"]["acquire"] == 1
    assert record["market_acquisition_owner"] == cdo.MARKET_ACQUISITION_OWNER


def test_no_duplicate_capability_first_and_canonical_collection():
    source = inspect.getsource(cdo)
    assert "import collect_market_evidence" not in source
    assert "from tools import collect_market_evidence" not in source
    assert "run_capability_first_eod_operation" not in inspect.getsource(cdo.run_canonical_daily_operation)
    assert cdo.MARKET_ACQUISITION_OWNER == "canonical_p3f9b_exact_session"


def test_canonical_path_never_falls_back_to_legacy_provider_pipeline():
    assert "vn_stock_pipeline.py" not in inspect.getsource(cdo.run_canonical_daily_operation)


def test_registration_only_after_phase_b(tmp_path, monkeypatch):
    order = []
    _patch_downstream(monkeypatch, tmp_path)
    monkeypatch.setattr(cdo, "register_session_inputs", lambda *a, **k: order.append("register") or {"status": "REGISTERED"})
    monkeypatch.setattr(cdo, "validate_and_freeze_completed_session", lambda *a, **k: order.append("freeze") or {"status": "FROZEN"})

    def acquire(*a, **k):
        order.append("acquire")
        return _acquired(tmp_path)

    runtime = tmp_path / "runtime"
    _write_runtime(runtime, SESSION)
    cdo.run_canonical_daily_operation(
        tmp_path, runtime, SESSION, now=POST_CLOSE,
        working_dates_evidence=_working_dates(SESSION),
        acquire_fn=acquire,
        producer_fn=lambda *a, **k: order.append("producer") or _producer(tmp_path),
        runtime_fn=lambda *a, **k: {"session": SESSION},
        trusted_fn=lambda *a, **k: {"session": SESSION, "trusted_subset_ready": True},
        out_dir=tmp_path / "ops",
    )
    assert order.index("acquire") < order.index("register")
    assert order.index("register") < order.index("producer")


def test_integrated_decision_is_built_after_freeze_and_explicitly_supplied_to_producer(tmp_path, monkeypatch):
    order, received = [], {}
    _patch_downstream(monkeypatch, tmp_path)
    monkeypatch.setattr(cdo, "register_session_inputs", lambda *a, **k: order.append("register") or {"status": "REGISTERED"})
    monkeypatch.setattr(cdo, "validate_and_freeze_completed_session", lambda *a, **k: order.append("freeze") or {"status": "FROZEN"})

    integrated = {
        "contract_version": "integrated_investment_decision_product/v1",
        "session": SESSION,
        "artifact_identity": "integrated_investment_decision_product/v1:exact-frozen-inputs",
        "records": {},
    }
    monkeypatch.setattr(cdo, "build_enrichment_components", lambda *_a, **_k: order.append("integrated") or {
        "integrated_investment_decision_product": {"status": "BUILT", "artifact": integrated},
    })

    def acquire(*_a, **_k):
        order.append("acquire")
        return _acquired(tmp_path)

    def producer(*_a, **kwargs):
        order.append("producer")
        received.update(kwargs)
        return _producer(tmp_path)

    runtime = tmp_path / "runtime"
    _write_runtime(runtime, SESSION)
    cdo.run_canonical_daily_operation(
        tmp_path, runtime, SESSION, now=POST_CLOSE,
        working_dates_evidence=_working_dates(SESSION),
        acquire_fn=acquire,
        producer_fn=producer,
        runtime_fn=lambda *a, **k: {"session": SESSION},
        trusted_fn=lambda *a, **k: {"session": SESSION, "trusted_subset_ready": True},
        macro_refresh_fn=lambda *a, **k: {},
        out_dir=tmp_path / "ops",
    )
    assert order.index("freeze") < order.index("integrated") < order.index("producer")
    assert received["integrated_investment_decision_product"] is integrated


def test_missing_or_cross_session_integrated_decision_fails_before_producer(tmp_path, monkeypatch):
    producer_called = False

    def producer(*_a, **_k):
        nonlocal producer_called
        producer_called = True
        return _producer(tmp_path)

    with pytest.raises(cdo.CanonicalDailyOperationError, match="INTEGRATED_DECISION_DELIVERY_INPUT_UNAVAILABLE") as exc:
        _run(tmp_path, monkeypatch, producer_fn=producer, enrichment_fn=lambda *_a, **_k: {})
    assert exc.value.stage == cdo.STAGE_BLOCKED_DAILY_PRODUCER
    assert producer_called is False

    with pytest.raises(cdo.CanonicalDailyOperationError, match="INTEGRATED_DECISION_DELIVERY_SESSION_MISMATCH"):
        _run(
            tmp_path, monkeypatch,
            enrichment_fn=lambda *_a, **_k: {"integrated_investment_decision_product": {"artifact": {
                "contract_version": "integrated_investment_decision_product/v1",
                "session": "2026-08-25",
                "artifact_identity": "integrated_investment_decision_product/v1:wrong-session",
                "records": {},
            }}},
        )


def test_daily_producer_failure_skips_runtime_and_publication(tmp_path, monkeypatch):
    def boom(*a, **k):
        raise DailyProducerError("PRODUCER_BROKEN")

    def runtime_forbidden(*a, **k):
        raise AssertionError("runtime_must_not_run")

    with pytest.raises(cdo.CanonicalDailyOperationError) as exc:
        _run(tmp_path, monkeypatch, producer_fn=boom, runtime_fn=runtime_forbidden, complete_publication=True)
    assert exc.value.stage == cdo.STAGE_BLOCKED_DAILY_PRODUCER


def test_runtime_failure_skips_trusted_and_publication(tmp_path, monkeypatch):
    def boom(*a, **k):
        raise CanonicalRuntimeReleaseError("RUNTIME_BROKEN")

    def trusted_forbidden(*a, **k):
        raise AssertionError("trusted_must_not_run")

    with pytest.raises(cdo.CanonicalDailyOperationError) as exc:
        _run(tmp_path, monkeypatch, runtime_fn=boom, trusted_fn=trusted_forbidden, complete_publication=True)
    assert exc.value.stage == cdo.STAGE_BLOCKED_RUNTIME_RELEASE


def test_trusted_failure_skips_publication(tmp_path, monkeypatch):
    pubs = []

    def boom(*a, **k):
        raise CanonicalTrustedSubsetError("TRUSTED_BROKEN")

    def pub(argv):
        pubs.append(argv)
        raise AssertionError("publication_must_not_run")

    with pytest.raises(cdo.CanonicalDailyOperationError) as exc:
        _run(tmp_path, monkeypatch, trusted_fn=boom, complete_publication=True, publication_runner=pub)
    assert exc.value.stage == cdo.STAGE_BLOCKED_TRUSTED_SUBSET
    assert pubs == []


def test_runtime_trusted_producer_session_mismatch_fails_closed(tmp_path, monkeypatch):
    with pytest.raises(cdo.CanonicalDailyOperationError) as exc:
        _run(
            tmp_path, monkeypatch,
            trusted_fn=lambda *a, **k: {"session": "2026-08-25", "trusted_subset_ready": True},
        )
    assert exc.value.stage in {cdo.STAGE_BLOCKED_TRUSTED_SUBSET, cdo.STAGE_BLOCKED_SESSION_IDENTITY}


def test_publication_called_only_as_release_orchestrator_complete_publication(tmp_path, monkeypatch):
    record = _run(tmp_path, monkeypatch, complete_publication=True)
    argv = record["_calls"]["publication"][0]
    assert argv[0] == "all"
    assert "--live" in argv
    assert "--complete-publication" in argv
    assert "--expected-session" in argv
    assert SESSION in argv
    assert record["daily_operation_state"] == cdo.STATE_PUBLISHED


def test_publication_failure_retains_recoverable_local_state(tmp_path, monkeypatch):
    def pub(argv):
        raise PublicationCompletionError("BLOCKED_PUBLIC_BYTE_PROOF", "public byte missing")

    with pytest.raises(cdo.CanonicalDailyOperationError) as exc:
        _run(tmp_path, monkeypatch, complete_publication=True, publication_runner=pub)
    assert exc.value.stage.startswith("BLOCKED_PUBLICATION_")
    assert exc.value.local_state.get("runtime_release")
    assert exc.value.local_state.get("trusted_subset", {}).get("ready") is True


def test_success_fixture_reaches_published(tmp_path, monkeypatch):
    record = _run(tmp_path, monkeypatch, complete_publication=True)
    assert record["daily_operation_state"] == "PUBLISHED"
    assert record["session"] == SESSION
    assert record["session_gate"] == "EXACT_SESSION_OBSERVED_AFTER_SAFETY_FLOOR"
    assert record["daily_producer_status"] == "COMPLETED"
    assert record["runtime_release_status"] == "READY"
    assert record["trusted_subset_status"] == "READY"
    assert record["publication"]["dashboard_ci_status"] == "SUCCESS"
    assert record["publication"]["deploy_pages_status"] == "SUCCESS"
    assert record["publication"]["public_byte_identity"] == "PASS"


def test_idempotent_replay_creates_no_duplicate_semantic_operation(tmp_path, monkeypatch):
    first = _run(tmp_path, monkeypatch, complete_publication=True)
    second = _run(tmp_path, monkeypatch, complete_publication=True)
    assert first["operation_identity"] == second["operation_identity"]
    assert second["is_idempotent_replay"] is True


def test_post_handoff_observers_run_after_tiered_bundle_and_land_in_record(tmp_path, monkeypatch):
    """CANONICAL_DAILY_POST_HANDOFF_AND_OWNER_WORKFLOW_RECONCILIATION_V1: normal Daily must
    attempt Signal Velocity / current foreign flow / Flow-Price only after the same-session
    canonical handoff (session_handoff_bundle.json via build_tiered_bundle) is bound, and the
    prospective outcome-feedback rerun must happen in that same post-handoff position."""
    order: list[str] = []
    seen_tiers = {}

    def tiered_bundle(*a, **k):
        order.append("build_tiered_bundle")
        return {"session_handoff_bundle": {}, "bundle_dir": tmp_path}

    def post_handoff_observers(root, runtime_root, session, tiers, **k):
        order.append("run_post_handoff_observers")
        seen_tiers["tiers"] = tiers
        assert session == SESSION
        assert k.get("enable_current_foreign_flow_live") is True
        return {
            "multi_session_signal_velocity": {"status": "COLLECTED"},
            "current_foreign_flow_enrichment": {"status": "UNAVAILABLE"},
            "flow_price_divergence_shadow": {"status": "COLLECTED"},
        }

    def post_handoff_feedback(root, session, **k):
        order.append("run_post_handoff_prospective_outcome_feedback")
        assert session == SESSION
        return {"status": "COLLECTED", "path": "prospective-decision-outcome-feedback-post-handoff-v1/x"}

    record = _run(
        tmp_path, monkeypatch, complete_publication=True,
        tiered_bundle_fn=tiered_bundle,
        post_handoff_observers_fn=post_handoff_observers,
        post_handoff_feedback_fn=post_handoff_feedback,
    )
    assert order == [
        "build_tiered_bundle", "run_post_handoff_observers", "run_post_handoff_prospective_outcome_feedback",
    ]
    assert seen_tiers["tiers"]["bundle_dir"] == tmp_path
    assert record["post_handoff_observers"]["multi_session_signal_velocity"]["status"] == "COLLECTED"
    assert record["post_handoff_observers"]["flow_price_divergence_shadow"]["status"] == "COLLECTED"
    assert record["post_handoff_prospective_decision_feedback"]["status"] == "COLLECTED"
    assert cdo.NORMAL_DAILY_ENABLE_CURRENT_FOREIGN_FLOW_LIVE is True


def test_heavy_children_run_strictly_one_at_a_time_and_a_feedback_resource_failure_never_blocks_publication(tmp_path, monkeypatch):
    """OWNER_DAILY_FEEDBACK_RESOURCE_CONTAINMENT_V1: Thesis T0 child -> pre-handoff feedback -> handoff -> observers (Thesis current)
    -> post-handoff feedback never overlap, and a resource-unavailable post-handoff feedback is reported truthfully while the
    already-sealed Daily still publishes (fail-soft contract)."""
    active = {"now": 0, "max": 0}
    order: list[str] = []

    def heavy(name, result):
        def run(*a, **k):
            active["now"] += 1
            active["max"] = max(active["max"], active["now"])
            order.append(name)
            try:
                return result(*a, **k) if callable(result) else result
            finally:
                active["now"] -= 1
        return run

    unavailable = {"status": "UNAVAILABLE", "reason_code": "FEEDBACK_RESOURCE_TIMEOUT", "session": SESSION,
                   "interpretation": "RESOURCE_OR_DEFECT_STATUS_NOT_FEEDBACK_EVIDENCE"}
    monkeypatch.setattr(cdo, "run_thesis_t0_sidecar", heavy("thesis_t0_child", {"status": "UNAVAILABLE", "reason": "TEST"}))
    record = _run(
        tmp_path, monkeypatch, complete_publication=True,
        tiered_bundle_fn=lambda *a, **k: order.append("handoff") or {"session_handoff_bundle": {}, "bundle_dir": tmp_path},
        post_handoff_observers_fn=heavy("thesis_current_child", lambda *a, **k: {
            "multi_session_signal_velocity": {"status": "COLLECTED"}, "current_foreign_flow_enrichment": {"status": "UNAVAILABLE"},
            "flow_price_divergence_shadow": {"status": "COLLECTED"}}),
        post_handoff_feedback_fn=heavy("post_handoff_feedback_child", unavailable),
    )
    # The pre-handoff feedback child is launched from run_prospective_collection, patched by the shared helper above.
    assert active["max"] == 1 and active["now"] == 0
    assert order.index("thesis_t0_child") < order.index("handoff") < order.index("thesis_current_child") < order.index("post_handoff_feedback_child")
    feedback = record["post_handoff_prospective_decision_feedback"]
    assert feedback["status"] == "UNAVAILABLE" and feedback["reason_code"] == "FEEDBACK_RESOURCE_TIMEOUT"
    assert record["daily_operation_state"] == "PUBLISHED" and record["publication"]["public_byte_identity"] == "PASS"
    printed = []
    monkeypatch.setattr("builtins.print", lambda *a, **k: printed.append(" ".join(str(x) for x in a)))
    cdo.print_daily_operation_handoff(record)
    assert "POST_HANDOFF_PROSPECTIVE_DECISION_FEEDBACK=UNAVAILABLE" in printed
    assert "POST_HANDOFF_PROSPECTIVE_DECISION_FEEDBACK_REASON=FEEDBACK_RESOURCE_TIMEOUT" in printed


def test_post_handoff_observer_variance_never_triggers_immutable_conflict_on_replay(tmp_path, monkeypatch):
    """Post-handoff observer/feedback content may genuinely vary run-to-run (a transient
    network hiccup, a newly matured cohort) without that variance meaning the Daily production
    result changed -- it must never raise IMMUTABLE_OPERATION_RECORD_CONFLICT on replay."""
    call = {"n": 0}

    def post_handoff_observers(*a, **k):
        call["n"] += 1
        return {
            "multi_session_signal_velocity": {"status": "COLLECTED", "run": call["n"]},
            "current_foreign_flow_enrichment": {"status": "UNAVAILABLE"},
            "flow_price_divergence_shadow": {"status": "UNAVAILABLE"},
        }

    def post_handoff_feedback(*a, **k):
        return {"status": "COLLECTED", "run": call["n"]}

    first = _run(
        tmp_path, monkeypatch, complete_publication=True,
        post_handoff_observers_fn=post_handoff_observers, post_handoff_feedback_fn=post_handoff_feedback,
    )
    second = _run(
        tmp_path, monkeypatch, complete_publication=True,
        post_handoff_observers_fn=post_handoff_observers, post_handoff_feedback_fn=post_handoff_feedback,
    )
    assert first["post_handoff_observers"]["multi_session_signal_velocity"]["run"] == 1
    assert second["post_handoff_observers"]["multi_session_signal_velocity"]["run"] == 2
    assert second["operation_identity"] == first["operation_identity"]
    assert second["is_idempotent_replay"] is True


def test_presentation_projection_runs_after_post_handoff_observers_and_lands_in_record(tmp_path, monkeypatch):
    """CANONICAL_DAILY_OWNER_PUBLICATION_RESUME_AND_PRESENTATION_JOIN_V1: the additive
    presentation join must run after the post-handoff observers (it consumes their Signal
    Velocity/Flow-Price output) and its result must be attested in the final record without
    ever gating publication or the Daily Producer result."""
    order: list[str] = []

    def observers(*a, **k):
        order.append("observers")
        return {
            "multi_session_signal_velocity": {"status": "COLLECTED"},
            "current_foreign_flow_enrichment": {"status": "UNAVAILABLE"},
            "flow_price_divergence_shadow": {"status": "COLLECTED"},
        }

    def presentation(root, runtime_root, session, *, producer_run_dir=None, output_root=None,
                     integrated_investment_decision_product=None):
        order.append("presentation")
        assert session == SESSION
        assert producer_run_dir == tmp_path  # this test's _producer() fixture sets run_dir=tmp_path
        # CURRENT_DECISION_SURFACE_CONVERGENCE_V1: the re-join receives the exact same-session
        # Integrated Decision object the Daily Producer consumed.
        assert isinstance(integrated_investment_decision_product, dict)
        assert integrated_investment_decision_product.get("session") == SESSION
        return {
            "status": "COLLECTED", "session": session,
            "contract_version": "post_handoff_presentation_projection/v1",
            "workspace_artifact_identity": "investment_decision_workspace_projection/v1:overlay",
            "lineage_status": "VERIFIED_AGAINST_SEALED_PRODUCER_WORKSPACE",
        }

    record = _run(
        tmp_path, monkeypatch, complete_publication=True,
        post_handoff_observers_fn=observers, presentation_projection_fn=presentation,
    )
    assert order == ["observers", "presentation"]
    assert record["post_handoff_presentation_projection"]["status"] == "COLLECTED"
    assert record["post_handoff_presentation_projection"]["lineage_status"] == "VERIFIED_AGAINST_SEALED_PRODUCER_WORKSPACE"
    assert record["daily_operation_state"] == cdo.STATE_PUBLISHED


def test_foreign_flow_failure_never_blocks_core_daily_or_publication(tmp_path, monkeypatch):
    """CURRENT_FOREIGN_FLOW_DAILY_ACTIVATION_V1: credential/network/partial foreign-flow
    failure is an explicit observer status and cannot invalidate the core Daily result."""
    def observers(*a, **k):
        assert k.get("enable_current_foreign_flow_live") is True
        return {
            "multi_session_signal_velocity": {"status": "COLLECTED"},
            "current_foreign_flow_enrichment": {
                "status": "FAILED_OPERATIONAL", "reason": "CREDENTIAL_UNAVAILABLE",
                "complete_count": 0, "requested_count": 11, "network_calls_made": 0,
            },
            "flow_price_divergence_shadow": {"status": "UNAVAILABLE"},
        }

    record = _run(
        tmp_path, monkeypatch, complete_publication=True, post_handoff_observers_fn=observers,
    )
    assert record["daily_operation_state"] == cdo.STATE_PUBLISHED
    assert record["daily_producer_status"] == "COMPLETED"
    ff = record["post_handoff_observers"]["current_foreign_flow_enrichment"]
    assert ff["status"] == "FAILED_OPERATIONAL"
    assert ff["network_calls_made"] == 0


def test_print_daily_handoff_surfaces_current_foreign_flow_status(tmp_path, monkeypatch, capsys):
    def observers(*a, **k):
        return {
            "multi_session_signal_velocity": {"status": "COLLECTED"},
            "current_foreign_flow_enrichment": {
                "status": "PARTIAL", "complete_count": 8, "requested_count": 11,
                "network_calls_made": 11, "reason": None,
            },
            "flow_price_divergence_shadow": {"status": "COLLECTED"},
        }

    record = _run(tmp_path, monkeypatch, post_handoff_observers_fn=observers)
    cdo.print_daily_operation_handoff(record)
    out = capsys.readouterr().out
    assert "CURRENT_FOREIGN_FLOW_ENRICHMENT=PARTIAL" in out
    assert "CURRENT_FOREIGN_FLOW_COMPLETE=8/11" in out
    assert "CURRENT_FOREIGN_FLOW_NETWORK_CALLS=11" in out


def test_presentation_projection_unavailable_never_blocks_daily_or_publication(tmp_path, monkeypatch):
    record = _run(
        tmp_path, monkeypatch, complete_publication=True,
        presentation_projection_fn=lambda *a, **k: {"status": "UNAVAILABLE", "reason": "test"},
    )
    assert record["post_handoff_presentation_projection"]["status"] == "UNAVAILABLE"
    assert record["daily_operation_state"] == cdo.STATE_PUBLISHED


def test_presentation_projection_variance_never_triggers_immutable_conflict_on_replay(tmp_path, monkeypatch):
    call = {"n": 0}

    def presentation(*a, **k):
        call["n"] += 1
        return {"status": "COLLECTED", "workspace_artifact_identity": f"run-{call['n']}"}

    first = _run(tmp_path, monkeypatch, complete_publication=True, presentation_projection_fn=presentation)
    second = _run(tmp_path, monkeypatch, complete_publication=True, presentation_projection_fn=presentation)
    assert first["post_handoff_presentation_projection"]["workspace_artifact_identity"] == "run-1"
    assert second["post_handoff_presentation_projection"]["workspace_artifact_identity"] == "run-2"
    assert second["operation_identity"] == first["operation_identity"]
    assert second["is_idempotent_replay"] is True


def test_tampered_retained_artifact_fails(tmp_path, monkeypatch):
    def acquire(*a, **k):
        payload = _acquired(tmp_path, SESSION)
        payload["snapshot"]["snapshot_identity"] = "p3f9_exact_session_snapshot:tampered"
        return payload

    with pytest.raises(cdo.CanonicalDailyOperationError) as exc:
        _run(tmp_path, monkeypatch, acquire_fn=acquire)
    assert exc.value.stage == cdo.STAGE_BLOCKED_POST_ACQUISITION


def test_no_sleep_poll_or_background_loops():
    source = inspect.getsource(cdo)
    assert "sleep(" not in source
    assert "time.sleep" not in source
    assert "BackgroundScheduler" not in source
    assert "sched." not in source
    assert inspect.getsource(cdo.run_canonical_daily_operation).count("while ") == 0


def test_no_new_provider_and_no_authority_changes(tmp_path, monkeypatch):
    record = _run(tmp_path, monkeypatch, complete_publication=True)
    source = inspect.getsource(cdo)
    assert "eodhd" not in source.lower()
    assert record["authority_effect"] == "NONE"
    bounds = record["authority_boundaries"]
    assert bounds["raw_as_traded_promoted"] is False
    assert bounds["pit_backtest_eligible"] is False
    assert bounds["liquidity_sizing_authority"] == "BLOCKED"
    assert bounds["valuation_authority"] is False
    assert bounds["recommendation_authority"] is False
    blob = json.dumps(record["authority_boundaries"])
    assert "TARGET_PRICE" not in blob
    assert "PROBABILITY" not in blob


def test_cli_complete_publication_requires_canonical_flag(capsys, tmp_path):
    import daily_analysis_pipeline as dap
    runtime = tmp_path / "runtime"
    runtime.mkdir()
    rc = dap.main(["--runtime-root", str(runtime), "--complete-publication"])
    assert rc == 2
    assert "requires --canonical-post-close" in capsys.readouterr().err


def test_contradictory_pre_acquisition_evidence_blocks_before_acquire(tmp_path, monkeypatch):
    def forbidden(*a, **k):
        raise AssertionError("acquisition_must_not_run")

    with pytest.raises(cdo.CanonicalDailyOperationError) as exc:
        _run(
            tmp_path, monkeypatch,
            exact=_p3f9b("2026-08-21", requested_at="2026-08-21T19:19:00+07:00"),
            acquire_fn=forbidden,
        )
    assert exc.value.stage == cdo.STAGE_BLOCKED_PRE_ACQUISITION


_PRE_WORKSPACE_SCALEOUT_ARTIFACT = (
    "operations-review/canonical-post-close-v1/2026-08-26/post-close-attempt-191900/operations-review/"
    "p3f9b-market-wide-exact-session-scaleout-20260826/p3f9b_market_wide_exact_session_scaleout_artifact.json"
)


# Retained-evidence tier: replays the real, gitignored 2026-08-26 operation retained under
# operations-review/. The synthetic counterpart of the fail-closed boundary itself is
# tests/test_canonical_dashboard_runtime_release.py (WORKSPACE_PRODUCER_MATERIALIZATION_UNAVAILABLE).
@pytest.mark.retained_evidence(_PRE_WORKSPACE_SCALEOUT_ARTIFACT)
def test_retained_pre_workspace_session_fails_closed_before_publication(tmp_path, monkeypatch):
    """The August operation predates Workspace retention; publication must fail closed."""
    from tests.test_governed_publication_completion import (
        FakeGh, FakeGit, PUBLIC_LINE, CI_ID, PAGES_ID, CANONICAL_ORIGIN,
    )
    import governed_publication_completion as gpc
    import stocklookup_core.decision.canonical_dashboard_runtime_release as runtime_release
    import canonical_trusted_subset_release as trusted

    scaleout = retained_evidence_root() / _PRE_WORKSPACE_SCALEOUT_ARTIFACT
    envelope = json.loads(scaleout.read_text(encoding="utf-8"))
    acquisition = _acquired(
        tmp_path, SESSION, reused=True,
        requested_at=str(envelope["resolved_session"]["execution_timestamp"]),
        exact=int(envelope["exact_session_coverage"]["exact_session_observed_count"]),
        total=int(envelope["exact_session_coverage"]["attempted_candidate_count"]),
    )
    acquire_calls = []

    def acquire(*a, **k):
        acquire_calls.append(1)
        return acquisition

    runtime = tmp_path / "runtime"
    src_bctc = ROOT / "data_bctc"
    if src_bctc.is_dir():
        shutil.copytree(src_bctc, runtime / "data_bctc")

    def runtime_mat(root, runtime_root, session, *, producer_run_identity=None):
        return runtime_release.materialize_canonical_runtime_release(
            retained_evidence_root(), runtime_root, session, producer_run_identity=producer_run_identity,
        )

    def trusted_mat(producer_root, runtime_root, session, **kwargs):
        return trusted.materialize_canonical_trusted_subset(
            ROOT, runtime_root, session, consumer_root=kwargs.get("consumer_root") or ROOT.parent / "ai-core-private",
        )

    gh = FakeGh()
    gh.ci_runs = [{
        "databaseId": CI_ID, "headSha": SOURCE_SHA, "status": "completed", "conclusion": "success",
        "name": "Dashboard CI", "workflowName": "Dashboard CI", "event": "workflow_dispatch",
        "headBranch": "main", "url": f"https://github.com/example/actions/runs/{CI_ID}",
        "displayTitle": "Dashboard CI", "createdAt": "2026-08-26T12:00:00Z", "number": 1,
    }]
    gh.pages_runs = [{
        "databaseId": PAGES_ID, "headSha": "691b63dedec8625bfab7f6b126d8928a2184abf4",
        "status": "completed", "conclusion": "success", "name": "Deploy Pages",
        "workflowName": "Deploy Pages", "event": "workflow_dispatch", "headBranch": "main",
        "url": f"https://github.com/example/actions/runs/{PAGES_ID}",
        "displayTitle": "Deploy Pages", "createdAt": "2026-08-26T12:10:00Z", "number": 2,
    }]
    gh.logs[PAGES_ID] = PUBLIC_LINE
    git = FakeGit(head=SOURCE_SHA, origin_main=SOURCE_SHA, origin_url=CANONICAL_ORIGIN)
    web_dir = tmp_path / "web"
    web_dir.mkdir()
    monkeypatch.setenv("STOCK_LOOKUP_RELEASE_IDENTITY_TEST_FIXTURE", str(web_dir.resolve()))
    monkeypatch.setattr(gpc, "which_gh", lambda: "gh")

    def publication_runner(argv):
        assert argv[0] == "all"
        assert "--complete-publication" in argv
        assert "--live" in argv
        assert SESSION in argv
        return gpc.complete_publication(
            web_dir=web_dir,
            expected_session=SESSION,
            producer_root=tmp_path,
            release_source_sha=SOURCE_SHA,
            require_identical_main=True,
            allow_dispatch=False,
            runner=gh,
            git_runner=git,
            watch_timeout=5,
        )

    def forbidden_net(*a, **k):
        raise AssertionError("network_forbidden")

    monkeypatch.setattr(socket, "create_connection", forbidden_net)
    _patch_downstream(monkeypatch, tmp_path)
    monkeypatch.setattr(cdo, "register_session_inputs", lambda *a, **k: {"status": "ALREADY_FROZEN_IDENTICAL"})
    monkeypatch.setattr(cdo, "validate_and_freeze_completed_session", lambda *a, **k: {"status": "ALREADY_COMPLETED"})

    with pytest.raises(cdo.CanonicalDailyOperationError, match="WORKSPACE_PRODUCER_MATERIALIZATION_UNAVAILABLE") as exc:
        cdo.run_canonical_daily_operation(
            tmp_path, runtime, SESSION, now=POST_CLOSE,
            working_dates_evidence=_working_dates(SESSION, "2026-08-27"),
            complete_publication=True,
            acquire_fn=acquire,
            producer_fn=lambda *a, **k: _producer(tmp_path, SESSION),
            runtime_fn=runtime_mat,
            trusted_fn=trusted_mat,
            publication_runner=publication_runner,
            out_dir=tmp_path / "operations-review",
            consumer_root=ROOT.parent / "ai-core-private",
        )
    assert exc.value.stage == cdo.STAGE_BLOCKED_RUNTIME_RELEASE
    assert gh.ci_dispatch_count == 0
    assert gh.pages_dispatch_count == 0
    assert len(acquire_calls) == 1
    assert not (runtime / "bundle_manifest.json").exists()


# =====================================================================================
# 2026-09-21 DAILY_RETAINED_EXACT_SESSION_RESUME_RESILIENCE_V1 real acceptance: this repo's
# ACTUAL retained operations-review evidence for 2026-09-21 (copied byte-for-byte into an
# isolated tmp_path -- never touching the real repository) must let a same-day resume after
# the safety floor skip working_dates entirely, end to end through run_canonical_daily_operation.
# =====================================================================================


_REAL_2026_09_21_SNAPSHOT = (
    "operations-review/p3f9b-market-wide-exact-session-scaleout-20260921/p3f9b_mva_exact_session_snapshot.json"
)


def _assert_retained_resume_skips_working_dates_probe(
    tmp_path: Path, monkeypatch, *, session: str, now: datetime, evidence_dir: Path,
) -> None:
    """Copy one retained exact-session evidence directory into an isolated root and prove a
    same-day resume after the safety floor skips working_dates end to end."""
    snapshot_path = evidence_dir / "p3f9b_mva_exact_session_snapshot.json"
    assert snapshot_path.is_file(), f"retained {session} exact-session snapshot must exist for this acceptance test"

    dest_dir = tmp_path / "operations-review" / f"p3f9b-market-wide-exact-session-scaleout-{session.replace('-', '')}"
    dest_dir.mkdir(parents=True)
    shutil.copy2(snapshot_path, dest_dir / "p3f9b_mva_exact_session_snapshot.json")
    evidence_sibling = evidence_dir / "multi_source_exact_session_market_evidence.json"
    if evidence_sibling.is_file():
        shutil.copy2(evidence_sibling, dest_dir / "multi_source_exact_session_market_evidence.json")

    snapshot = json.loads(snapshot_path.read_text(encoding="utf-8"))
    assert snapshot.get("resolved_completed_session") == session

    # The loader/eligibility helpers must recognize the retained evidence copy.
    loaded = gate.load_exact_session_evidence_from_root(tmp_path, session)
    assert loaded is not None
    assert "records" not in loaded
    eligible, reasons = gate.retained_exact_session_resume_eligible(
        requested_at=now, session=session, exact_session_evidence=loaded,
    )
    assert eligible is True
    assert gate.RETAINED_EXACT_SESSION_RESUME_REASON in reasons

    def forbidden_net(*a, **k):
        raise AssertionError("network_forbidden: working_dates must not be probed for a qualified retained resume")

    monkeypatch.setattr(socket, "create_connection", forbidden_net)
    _patch_downstream(monkeypatch, tmp_path)
    runtime = tmp_path / "runtime"
    _write_runtime(runtime, session)

    probe_calls = {"count": 0}

    def counting_probe():
        probe_calls["count"] += 1
        raise AssertionError("working_dates probe must not be called for a qualified retained resume")

    calls = {"acquire": 0}

    def acquire(*a, **k):
        calls["acquire"] += 1
        return _acquired(tmp_path, session)

    record = cdo.run_canonical_daily_operation(
        tmp_path,
        runtime,
        session,
        now=now,
        working_dates_evidence=None,
        exact_session_evidence=None,
        working_dates_fetcher=counting_probe,
        allow_provider_probe=True,
        acquire_fn=acquire,
        producer_fn=lambda *a, **k: _producer(tmp_path, session),
        runtime_fn=lambda *a, **k: {"session": session, "live_count": 889},
        trusted_fn=lambda *a, **k: {"session": session, "trusted_subset_ready": True, "records_fingerprint": "fp"},
        out_dir=tmp_path / "operations-review-out",
    )
    assert probe_calls["count"] == 0
    assert calls["acquire"] == 1
    assert record["session"] == session
    assert record["session_gate_semantic"] == gate.READY_SEMANTIC


# Retained-evidence tier: the real, gitignored 2026-09-21 retained evidence.
@pytest.mark.retained_evidence(_REAL_2026_09_21_SNAPSHOT)
def test_real_2026_09_21_retained_evidence_skips_working_dates_probe(tmp_path: Path, monkeypatch):
    _assert_retained_resume_skips_working_dates_probe(
        tmp_path, monkeypatch,
        session="2026-09-21",
        now=datetime(2026, 9, 21, 19, 0, tzinfo=VN_TZ),
        evidence_dir=(retained_evidence_root() / _REAL_2026_09_21_SNAPSHOT).parent,
    )


def test_synthetic_retained_mva_snapshot_skips_working_dates_probe(tmp_path: Path, monkeypatch):
    """Hermetic counterpart of the real 2026-09-21 acceptance above: the same end-to-end path over
    a synthetic Level-2 MVA exact-session snapshot (full-universe ``records`` map included, so the
    loader's discard of it is exercised too)."""
    session = "2026-09-21"
    evidence_dir = tmp_path / "synthetic-evidence"
    evidence_dir.mkdir()
    snapshot = _p3f9b(session, requested_at=f"{session}T18:40:00+07:00")
    snapshot["records"] = {"AAA": {"session": session}, "BBB": {"session": session}}
    (evidence_dir / "p3f9b_mva_exact_session_snapshot.json").write_text(json.dumps(snapshot), encoding="utf-8")
    _assert_retained_resume_skips_working_dates_probe(
        tmp_path / "root", monkeypatch,
        session=session,
        now=datetime(2026, 9, 21, 19, 0, tzinfo=VN_TZ),
        evidence_dir=evidence_dir,
    )


@pytest.mark.parametrize("reused,soft_unavailable", [(False, False), (True, False), (True, True)])
def test_phase2_checkpoints_follow_real_graph_with_identity_and_call_parity(tmp_path, monkeypatch, reused, soft_unavailable):
    from stocklookup_core.acquisition.owner_daily_progress import CANONICAL_CHECKPOINTS, PIPELINE_CHECKPOINT_PROGRESS
    acquired = _acquired(tmp_path, reused=reused)
    events = []
    options = dict(acquire_fn=lambda *a, **k: acquired)
    if soft_unavailable:
        options.update(post_handoff_observers_fn=lambda *a, **k: {"multi_session_signal_velocity": {"status": "UNAVAILABLE"}},
                       post_handoff_feedback_fn=lambda *a, **k: {"status": "NOT_APPLICABLE"})
    baseline = _run(tmp_path, monkeypatch, **options)
    operation_path = Path(baseline["operation_directory"]) / "daily_operation_record.json"
    before = operation_path.read_bytes()
    observed = _run(tmp_path, monkeypatch, progress_callback=events.append, **options)
    assert observed["operation_identity"] == baseline["operation_identity"]
    assert observed["_calls"] == baseline["_calls"]
    assert operation_path.read_bytes() == before
    checkpoints = [e for e in events if e["progress_kind"] == PIPELINE_CHECKPOINT_PROGRESS]
    ends = [e for e in checkpoints if e["status"] == "END"]
    assert [e["checkpoint_id"] for e in ends] == [x[0] for x in CANONICAL_CHECKPOINTS]
    assert {e["checkpoint_total"] for e in checkpoints} == {13}
    counts = [e["checkpoint_completed"] for e in checkpoints]
    assert counts == sorted(counts) and counts[0] == 0 and counts[-1] == 13
    assert ends[-1]["checkpoint_percent"] == 100
    assert '"checkpoint_' not in before.decode("utf-8")
    assert ends[1]["checkpoint_id"] == "MARKET_EVIDENCE_READY"  # includes reused acquisition


@pytest.mark.parametrize("failure", ["acquire", "producer", "runtime", "record"])
def test_failed_real_boundary_never_claims_phase2_complete(tmp_path, monkeypatch, failure):
    events = []
    def fail(*a, **k):
        raise RuntimeError("FIXTURE_BOUNDARY_FAILURE")
    options = {}
    if failure == "record":
        monkeypatch.setattr(cdo, "_write_json", fail)
    else:
        options[failure + "_fn"] = fail
    with pytest.raises((RuntimeError, cdo.CanonicalDailyOperationError)):
        _run(tmp_path, monkeypatch, progress_callback=events.append, **options)
    assert events[-1]["status"] == "FAILED"
    assert events[-1]["checkpoint_percent"] < 100
    assert all(e.get("checkpoint_percent", 0) < 100 for e in events)
    if failure == "producer":
        seal = [(e["task_label"], e["status"]) for e in events if e.get("subtask") == "producer_seal"]
        assert [status for _, status in seal] == ["BEGIN", "END", "BEGIN", "END", "BEGIN", "FAILED"]
        assert [label for label, _ in seal[::2]] == [label for label, _ in seal[1::2]]


def test_broken_progress_callback_does_not_change_canonical_record(tmp_path, monkeypatch):
    baseline = _run(tmp_path, monkeypatch)
    def broken(_):
        raise RuntimeError("TELEMETRY_ONLY")
    observed = _run(tmp_path, monkeypatch, progress_callback=broken)
    assert observed["operation_identity"] == baseline["operation_identity"]
    assert observed["_calls"] == baseline["_calls"]


def test_tactical_shadow_deferral_preserves_seal_t0_and_handoff(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(cdo, "run_tactical_reversal_shadow_collection",
                        lambda *a, **k: calls.append("shadow") or {"status": "SHADOW_COLLECTION_COMPLETE"})
    complete = _run(tmp_path, monkeypatch)
    core = _run(tmp_path, monkeypatch, include_tactical_shadow=False)
    assert calls == ["shadow"]
    assert core["tactical_reversal_shadow_collection"]["status"] == "DEFERRED"
    assert complete["tactical_reversal_shadow_collection"]["status"] == "SHADOW_COLLECTION_COMPLETE"
    for key in ("operation_identity", "producer_result", "prospective_decision_snapshot", "tiers"):
        assert core[key] == complete[key]
