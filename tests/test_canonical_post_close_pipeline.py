import ast
import copy
import json
import re
from datetime import datetime
from pathlib import Path

import pytest

import stocklookup_core.decision.canonical_current_product_projections as ccpp
import canonical_post_close_pipeline as cpc
import stocklookup_core.decision.daily_research_session_operations as dros
import stocklookup_core.decision.daily_session_level2_package as level2
from stocklookup_core.decision.daily_research_session_operations import load_registry
from stocklookup_core.acquisition.vn_time import VN_TZ

from _retained_scratch import enrichment_roots

ROOT = Path(__file__).resolve().parents[1]


def _registry_copy_at(tmp_path):
    registry = copy.deepcopy(load_registry(ROOT))
    path = tmp_path / "registry.json"
    path.write_text(json.dumps(registry, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def _minimal_fake_result(tmp_path):
    return {
        "session": "2026-08-25",
        "producer_result": {"status": "COMPLETED"},
        "tiers": {
            "session_handoff_bundle": {
                "market_session_proof": {}, "market_coverage": {}, "breadth": {}, "tactical_counts": {},
                "high_priority_review_count": 0,
                "daily_producer": {"operation_identity": "x", "run_identity": "y", "status": "COMPLETED"},
                "current_research_packet_identity": None, "prospective_cohort_snapshot_identity": None,
                "blocked_dimensions": [], "warnings": [],
            },
            "full_universe_bundle_index": {"manifest_path": "x"},
            "bundle_dir": tmp_path,
            "dashboard_release_set_index": {"ready_for_governed_publication": True},
        },
    }


def _make_snapshot(session, *, requested_at, exact, total, **extra):
    return {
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
        **extra,
    }


def _write_snapshot(paths, session, *, companion=True, **kwargs):
    """A retained snapshot plus -- like every real acquisition since 2026-09-03 -- its companion
    multi-source evidence (a corroborated sentinel). ``companion=False`` models a companion-less
    snapshot, which ordinary reuse must refuse (PR8 corrective)."""
    from _retained_source_fixtures import healthy_sentinel_evidence

    snapshot = _make_snapshot(session, **kwargs)
    paths["exact_session_snapshot"].parent.mkdir(parents=True, exist_ok=True)
    paths["exact_session_snapshot"].write_text(json.dumps(snapshot), encoding="utf-8")
    if companion:
        paths["multi_source_market_evidence"].write_text(json.dumps(healthy_sentinel_evidence(session)), encoding="utf-8")
    return snapshot


def _write_triage(paths, session):
    triage = {"source_market_session": session, "artifact_identity": "full_universe_entry_candidate_triage:" + "b" * 64}
    paths["session_triage"].parent.mkdir(parents=True, exist_ok=True)
    paths["session_triage"].write_text(json.dumps(triage), encoding="utf-8")
    return triage


def _write_runtime_release(root, session, *, analysis_session=None, live_session=None):
    analysis_session = analysis_session or session
    live_session = live_session or session
    (root / "bundle_manifest.json").write_text(json.dumps({
        "freshness": {"reference_session": session, "blocked": False, "status": "fresh"},
    }), encoding="utf-8")
    (root / "screen_snapshot.csv").write_text(
        f"ticker,exchange,date\nHPG,HSX,{session}\n", encoding="utf-8")
    (root / "market_breadth.csv").write_text(
        f"group,date\nALL,{session}\n", encoding="utf-8")
    (root / "analysis_latest.json").write_text(json.dumps({
        "summary": {"session_date": analysis_session},
    }), encoding="utf-8")
    (root / "screen_snapshot_live.csv").write_text(
        f"ticker,exchange,date\nHPG,HSX,{live_session}\n", encoding="utf-8")


def test_runtime_release_readiness_rejects_stale_prior_session(tmp_path):
    _write_runtime_release(tmp_path, "2026-08-25")
    readiness = cpc.evaluate_dashboard_runtime_readiness(tmp_path, "2026-08-26")
    assert readiness["ready"] is False
    assert readiness["resolved_session"] == "2026-08-25"
    assert readiness["reason"] == "RUNTIME_RELEASE_SESSION_MISMATCH:expected=2026-08-26:observed=2026-08-25"


def test_runtime_release_readiness_accepts_exact_coherent_session(tmp_path):
    _write_runtime_release(tmp_path, "2026-08-26")
    readiness = cpc.evaluate_dashboard_runtime_readiness(tmp_path, "2026-08-26")
    assert readiness["ready"] is True
    assert readiness["resolved_session"] == "2026-08-26"
    assert readiness["reason"] is None


@pytest.mark.parametrize("variant", ("missing", "analysis_mismatch", "live_mismatch"))
def test_runtime_release_readiness_fails_closed_for_missing_or_mismatched_artifact(tmp_path, variant):
    _write_runtime_release(
        tmp_path, "2026-08-26",
        analysis_session="2026-08-25" if variant == "analysis_mismatch" else None,
        live_session="2026-08-25" if variant == "live_mismatch" else None,
    )
    if variant == "missing":
        (tmp_path / "market_breadth.csv").unlink()
    readiness = cpc.evaluate_dashboard_runtime_readiness(tmp_path, "2026-08-26")
    assert readiness["ready"] is False
    assert readiness["reason"] == "RUNTIME_RELEASE_SESSION_CONTRACT_FAILED"


# --- 1. explicit requested session required ---

def test_explicit_session_required_by_pipeline():
    with pytest.raises(cpc.CanonicalPostCloseError, match="EXPLICIT_SESSION_REQUIRED"):
        cpc.run_canonical_post_close(ROOT, ROOT.parent / "dashboard-runtime", "")


def test_omitted_session_without_working_dates_fails_closed(capsys, tmp_path, monkeypatch):
    import daily_analysis_pipeline as dap
    import daily_execution_environment as environment
    runtime = tmp_path / "runtime"
    runtime.mkdir()
    # Omitted means no selected retained session in this isolated Phase-A fixture.
    monkeypatch.setattr(level2, "resolve_level2_session", lambda session: {"session": session})
    # This test isolates the established Phase-A working-dates refusal.  The new environment
    # guard is separately exercised by test_daily_execution_environment.py and must not make
    # this fixture depend on the checkout that happens to run pytest.
    monkeypatch.setattr(environment, "preflight_canonical_daily", lambda *_a, **_k: {
        "status": "PASS", "session": "2026-08-26",
        "roots": {"runtime_root": str(runtime), "retained_evidence_root": str(tmp_path), "output_root": str(tmp_path)},
        "producer_release": {"qualified": True, "head": "fixture", "origin_main": "fixture"},
        "resume_plan": {"provider_required_components": []},
    })
    rc = dap.main([
        "--runtime-root", str(runtime),
        "--canonical-post-close",
        "--offline",
        "--requested-at", "2026-08-26T18:05:00+07:00",
    ])
    assert rc == 2
    err = capsys.readouterr().err
    assert "PROVIDER_EVIDENCE_UNAVAILABLE" in err


# --- 2. same-day partial/intraday session fails closed ---

def test_low_coverage_fails_immediately_before_liquidity_technical_recovery_or_triage(tmp_path, monkeypatch):
    # Real live-run regression (2026-09-03): P3F9B exact coverage 17/1683 must stop the pipeline
    # right after the coverage check -- before any liquidity batch, technical-history recovery, or
    # triage build ever runs. Today's incident ran 17 liquidity batches and technical-history
    # recovery to completion on this exact snapshot before the coverage gate had a chance to fire.
    session = "2026-08-26"
    paths = level2.session_artifact_paths(tmp_path, session)
    now = datetime(2026, 8, 27, 10, 0, tzinfo=VN_TZ)  # past the same-day gate; isolates the coverage check

    def fake_ensure_snapshot(root, sess, runtime_root, workers=12, now=None, execution_root=None):
        return _write_snapshot(paths, session, requested_at=f"{session}T16:07:09+07:00", exact=17, total=1683)

    def _forbidden(name):
        def _boom(*args, **kwargs):
            raise AssertionError(f"{name} must not run when exact-session coverage is below the floor")
        return _boom

    monkeypatch.setattr(cpc.level2, "ensure_exact_session_snapshot", fake_ensure_snapshot)
    monkeypatch.setattr(cpc.level2, "materialize_independent_components", _forbidden("materialize_independent_components (liquidity/technical recovery)"))
    monkeypatch.setattr(cpc.level2, "maybe_build_triage_dependent", _forbidden("maybe_build_triage_dependent (triage)"))
    with pytest.raises(cpc.CanonicalPostCloseError, match="PARTIAL_OR_INTRADAY_SESSION_EVIDENCE"):
        cpc.acquire_and_materialize(tmp_path, session, tmp_path / "runtime", now=now)


def test_degraded_recovery_completed_but_still_insufficient_coverage_fails_closed_with_evidence(tmp_path, monkeypatch):
    """Required matrix case: DNSE broad degraded + insufficient VCI/KBS recovery must fail closed
    -- no accepted canonical snapshot, evidence-bearing message -- exactly like any other
    below-floor coverage day, never silently accepted merely because degraded-provider recovery
    itself ran to completion. DEGRADED_PROVIDER_RECOVERY_MODE completing is honesty about the
    ATTEMPT, never a claim that the OUTCOME was sufficient."""
    session = "2026-08-26"
    paths = level2.session_artifact_paths(tmp_path, session)
    now = datetime(2026, 8, 27, 10, 0, tzinfo=VN_TZ)

    def fake_ensure_snapshot(root, sess, runtime_root, workers=12, now=None, execution_root=None):
        return _write_snapshot(
            paths, session, requested_at=f"{session}T16:07:09+07:00", exact=50, total=1683,
            dnse_provider_health_state="DNSE_BROAD_STALE_OR_INCOMPLETE_EOD",
            degraded_provider_recovery={"mode": "COMPLETED", "expanded_ticker_count": 1650},
        )

    def _forbidden(name):
        def _boom(*args, **kwargs):
            raise AssertionError(f"{name} must not run when exact-session coverage is below the floor")
        return _boom

    monkeypatch.setattr(cpc.level2, "ensure_exact_session_snapshot", fake_ensure_snapshot)
    monkeypatch.setattr(cpc.level2, "materialize_independent_components", _forbidden("materialize_independent_components"))
    monkeypatch.setattr(cpc.level2, "maybe_build_triage_dependent", _forbidden("maybe_build_triage_dependent"))
    with pytest.raises(cpc.CanonicalPostCloseError, match="PARTIAL_OR_INTRADAY_SESSION_EVIDENCE") as excinfo:
        cpc.acquire_and_materialize(tmp_path, session, tmp_path / "runtime", now=now)
    assert "DNSE_PROVIDER_HEALTH=DEGRADED" in str(excinfo.value)
    assert "DEGRADED_PROVIDER_RECOVERY_MODE=COMPLETED" in str(excinfo.value)


def test_low_coverage_retained_same_session_snapshot_is_preserved_and_redirects_to_fresh_attempt(tmp_path):
    # RETAINED PARTIAL SNAPSHOT / RERUN SEMANTICS: a retained same-session snapshot with coverage
    # below MIN_EXACT_SESSION_COVERAGE_RATIO (the real 2026-09-03 17/1683 shape) must never be
    # silently reused on a later rerun, even though it was genuinely acquired after the 15:30
    # cutoff -- coverage alone is disqualifying (assert_post_close_eligible reason 5). The old
    # bytes stay untouched and a fresh, distinctly-named attempt root is selected instead.
    session = "2026-09-03"
    default_paths = level2.session_artifact_paths(tmp_path, session)
    _write_snapshot(default_paths, session, requested_at=f"{session}T18:33:00+07:00", exact=17, total=1683)
    original_bytes = default_paths["exact_session_snapshot"].read_bytes()

    now = datetime(2026, 9, 3, 20, 0, tzinfo=VN_TZ)  # well past cutoff, same real-world day

    root, info = cpc.resolve_acquisition_root(tmp_path, session, now=now)

    assert root != tmp_path
    assert info["redirected"] is True
    assert info["pre_cutoff_artifact_classification"] == "PRE_CUTOFF_RETAINED_NOT_POST_CLOSE_ELIGIBLE"
    assert "EXISTING_ARTIFACT_PARTIAL_OR_INTRADAY_EVIDENCE" in info["reason"]
    assert "exact=17" in info["reason"] and "total=1683" in info["reason"]
    # byte-preserved -- never overwritten, relabeled, or silently reused
    assert default_paths["exact_session_snapshot"].read_bytes() == original_bytes
    assert json.loads(original_bytes)["exact_session_observed_count"] == 17


# --- 3. canonical mode does not use legacy VCI/KBS acquisition ---

def test_module_never_references_legacy_vci_kbs_route():
    # Prose in the module's own docstrings/comments may name vn_stock_pipeline.py to document why
    # it is deliberately excluded; only an actual import or subprocess invocation pattern matters.
    source = (ROOT / "canonical_post_close_pipeline.py").read_text(encoding="utf-8")
    assert "import vn_stock_pipeline" not in source
    assert '"vn_stock_pipeline.py"' not in source
    assert "'vn_stock_pipeline.py'" not in source


def test_canonical_post_close_flag_never_invokes_legacy_step_runner(tmp_path, monkeypatch):
    import daily_analysis_pipeline as dap
    import daily_execution_environment as environment
    calls = []

    def fake_runner(command, cwd, env, check):
        calls.append(command)
        class R:
            returncode = 0
        return R()

    monkeypatch.setattr(
        "canonical_daily_operation.run_canonical_daily_operation",
        lambda *a, **k: {
            "daily_operation_state": "LOCAL_COMPLETE",
            "session": "2026-08-25",
            "session_gate": "EXACT_SESSION_OBSERVED_AFTER_SAFETY_FLOOR",
            "daily_producer_status": "COMPLETED",
            "runtime_release_status": "READY",
            "trusted_subset_status": "READY",
            "authority_effect": "NONE",
            "market_acquisition_owner": "canonical_p3f9b_exact_session",
            "operation_identity": "canonical_daily_operation:test",
            "publication": {},
        },
    )
    runtime = tmp_path / "runtime"
    runtime.mkdir()
    monkeypatch.setattr(environment, "preflight_canonical_daily", lambda *_a, **_k: {
        "status": "PASS", "session": "2026-08-25",
        "roots": {"runtime_root": str(runtime), "retained_evidence_root": str(tmp_path), "output_root": str(tmp_path)},
        "producer_release": {"qualified": True, "head": "fixture", "origin_main": "fixture"},
        "resume_plan": {"provider_required_components": []},
    })
    rc = dap.main(
        ["--runtime-root", str(runtime), "--session", "2026-08-25", "--canonical-post-close", "--offline"],
        runner=fake_runner,
    )
    assert rc == 0
    assert calls == []  # vn_stock_pipeline.py / macro_sync.py / etc. were never subprocessed


# --- 4. DNSE retained exact-session provenance is preserved ---

def test_acquisition_provenance_passthrough(tmp_path, monkeypatch):
    session = "2026-08-26"
    paths = level2.session_artifact_paths(tmp_path, session)
    now = datetime(2026, 8, 27, 10, 0, tzinfo=VN_TZ)  # past the same-day gate
    materialize_calls = []

    def fake_ensure_snapshot(root, sess, runtime_root, workers=12, now=None, execution_root=None):
        return _write_snapshot(
            paths, session, requested_at=f"{session}T19:05:00+07:00", exact=500, total=1000,
            provider="DNSE", artifact_identity="p3f9_exact_session_mva_snapshot:deadbeef",
        )

    def fake_materialize(root, sess, runtime_root, workers=12, now=None, execution_root=None):
        materialize_calls.append((root, sess))

    def fake_maybe_build_triage(root, s, execution_root=None):
        _write_triage(paths, s)
        return {"built": True}

    monkeypatch.setattr(cpc.level2, "ensure_exact_session_snapshot", fake_ensure_snapshot)
    monkeypatch.setattr(cpc.level2, "materialize_independent_components", fake_materialize)
    monkeypatch.setattr(cpc.level2, "maybe_build_triage_dependent", fake_maybe_build_triage)

    result = cpc.acquire_and_materialize(tmp_path, session, tmp_path / "runtime", now=now)
    assert result["snapshot"]["artifact_identity"] == "p3f9_exact_session_mva_snapshot:deadbeef"
    assert result["snapshot"]["provider"] == "DNSE"
    assert result["resolved_completed_session"] == session
    # sufficient coverage (500/1000) must still proceed to the normal downstream materialization
    # path -- the counterpart regression to the low-coverage fail-fast test above.
    assert materialize_calls == [(tmp_path, session)]


# --- 5. runtime materialization targets only canonical runtime ---

def test_acquisition_never_writes_into_runtime_root(tmp_path, monkeypatch):
    session = "2026-08-26"
    runtime_root = tmp_path / "runtime"
    runtime_root.mkdir()
    paths = level2.session_artifact_paths(tmp_path, session)
    now = datetime(2026, 8, 27, 10, 0, tzinfo=VN_TZ)  # past the same-day gate

    def fake_ensure_snapshot(root, sess, runtime_root_arg, workers=12, now=None, execution_root=None):
        assert runtime_root_arg == runtime_root
        return _write_snapshot(paths, session, requested_at=f"{session}T19:05:00+07:00", exact=50, total=100)

    def fake_materialize(root, sess, runtime_root_arg, workers=12, now=None, execution_root=None):
        assert runtime_root_arg == runtime_root

    def fake_maybe_build_triage(root, s, execution_root=None):
        _write_triage(paths, s)
        return {"built": True}

    monkeypatch.setattr(cpc.level2, "ensure_exact_session_snapshot", fake_ensure_snapshot)
    monkeypatch.setattr(cpc.level2, "materialize_independent_components", fake_materialize)
    monkeypatch.setattr(cpc.level2, "maybe_build_triage_dependent", fake_maybe_build_triage)

    cpc.acquire_and_materialize(tmp_path, session, runtime_root, now=now)
    assert list(runtime_root.iterdir()) == []


# --- 6. research components receive the same exact session (real retained evidence replay) ---

@pytest.mark.retained_evidence(
    "operations-review/market-wide-current-descriptive-research-v1-20260825/market_wide_current_descriptive_research_artifact.json",
    "operations-review/p3f9b-market-wide-exact-session-scaleout-20260825/p3f9b_mva_exact_session_snapshot.json",
    "operations-review/current-official-market-universe-integration-v1-20260824/current_official_market_universe_artifact.json",
)
def test_enrichment_components_stamp_requested_session(tmp_path):
    session = "2026-08-25"
    roots = enrichment_roots(session, tmp_path)
    results = cpc.build_enrichment_components(roots["retained_evidence_root"], session, **roots)
    field_by_name = {"financial_momentum": "session", "corporate_event_context": "research_session", "historical_context": "session", "integrated_investment_decision_product": "session"}
    # The Integrated Decision step also reports how it resolved the opportunity-priority queue and
    # the operational fundamental bridge binding; those are resolution records, not component
    # artifacts.
    resolution_records = {"opportunity_priority_queue", "operational_fundamental_binding"}
    assert set(field_by_name) <= set(results) <= set(field_by_name) | resolution_records
    # build_tiered_bundle projects every enrichment entry as row["status"]; a resolution record
    # without one would fail the tiered bundle after the decision is already built.
    assert all(isinstance(row, dict) and isinstance(row.get("status"), str) for row in results.values())
    assert results["operational_fundamental_binding"]["status"] in {"BOUND", "UNAVAILABLE"}
    # corporate_event_context intentionally does NOT stamp the requested `session`: since
    # CORPORATE_EVENT_CANONICAL_DATA_REFRESH_AND_LEDGER_CONSOLIDATION_V1, it binds to retained
    # official_event_context's own evidence session instead of fabricating today's date over
    # frozen evidence -- exactly mirroring current_corporate_intelligence_axis's own build below.
    official_event_context = json.loads(
        level2.session_artifact_paths(roots["retained_evidence_root"], session)["official_event_context"].read_text(encoding="utf-8")
    )
    expected_session = {
        "financial_momentum": session, "historical_context": session,
        "integrated_investment_decision_product": session,
        "corporate_event_context": official_event_context.get("research_session"),
    }
    for name, session_field in field_by_name.items():
        row = results[name]
        assert row["status"] in ("BUILT", "PRIOR_AS_OF_CONTEXT", "UNAVAILABLE")
        if row["status"] == "BUILT":
            assert row["artifact"].get(session_field) == expected_session[name]


@pytest.mark.retained_evidence(
    "operations-review/market-wide-current-descriptive-research-v1-20260904/market_wide_current_descriptive_research_artifact.json",
    "operations-review/p3f9b-market-wide-exact-session-scaleout-20260904/p3f9b_mva_exact_session_snapshot.json",
    "operations-review/current-official-market-universe-integration-v1-20260824/current_official_market_universe_artifact.json",
)
def test_corporate_event_context_builds_fresh_with_supplemental_events(tmp_path):
    """Regression guard for CORPORATE_EVENT_CANONICAL_DATA_REFRESH_AND_LEDGER_CONSOLIDATION_V1:
    before this fix, _corporate_event_context() always called build_artifact() with
    research_session=<today's session>, which never matches the frozen official_event_context's
    own research_session=2026-08-21, so it always raised EVENT_CONTEXT_SESSION_MISMATCH and
    silently degraded to a stale PRIOR_AS_OF_CONTEXT copy every day -- confirmed empirically by the
    literal absence of a corporate_event_context.json file under canonical-post-close-v1/2026-09-04/
    enrichment/ before this fix. It also never activated supplemental_events, so
    current_research_risk_register.py/current_research_decision_packet.py (the shared enrichment
    component's consumers) never saw the HPG/VNM/VCB retained issuer/VSDC chains
    current_corporate_intelligence_axis.py already surfaces separately."""
    roots = enrichment_roots("2026-09-04", tmp_path)
    results = cpc.build_enrichment_components(roots["retained_evidence_root"], "2026-09-04", **roots)
    row = results["corporate_event_context"]
    assert row["status"] == "BUILT"
    hpg = row["artifact"]["records"].get("HPG")
    assert hpg is not None and hpg["events"]
    assert any(event.get("source") == "ISSUER_IR_AND_OFFICIAL_LEDGER" for event in hpg["events"])


def test_integrated_decision_wiring_never_regresses_to_incompatible_tactical_shape():
    """Regression guard for a real defect found and fixed alongside
    DAILY_INTEGRATED_DECISION_BRIEF_AND_PROSPECTIVE_FEEDBACK_V1: the anti-gravity correction's
    _integrated_investment_decision_product() fed integrated_investment_decision_product.
    build_artifact() paths["tactical_classifier"] (watchlist_tactical_entry_classifier's own
    deeply-nested nine-state entry_state shape -- no eligible/market_structure_state/bos_state
    keys at all) as technical_structure_artifact, and paths["descriptive_research"] (market-wide
    breadth, no per-ticker relative volume at all) as relative_volume_artifact. Both are structurally
    incompatible with evaluate_tactical_phase/evaluate_participation's flat compact-projection
    reads, so real research_action_posture came out INSUFFICIENT_CURRENT_RESEARCH for every single
    ticker -- confirmed empirically against real retained 2026-08-25/2026-08-28 evidence via
    tools/run_daily_integrated_decision_brief_replay.py before this fix. The fix builds the V3
    projection (technical_structure_context + market_structure_breakout_product_projection) and
    market_wide_relative_volume_research fresh from already-registered raw inputs instead."""
    source = (ROOT / "canonical_post_close_pipeline.py").read_text(encoding="utf-8")
    start = source.index("def _integrated_investment_decision_product")
    end = source.index("\n    _attempt(", start)
    body = source[start:end]
    assert 'technical_structure_artifact=tac,' not in body
    assert 'relative_volume_artifact=desc,' not in body
    assert "market_structure_breakout_product_projection" in body
    assert "market_wide_relative_volume_research" in body
    assert "technical_structure_artifact=tactical_projection" in body
    assert "relative_volume_artifact=relative_volume" in body


def test_integrated_decision_wiring_never_regresses_to_legacy_fundamental_artifact():
    """Regression guard for CANONICAL_DAILY_FINANCIAL_V2_AND_CURRENT_RESEARCH_ENRICHMENT_V1:
    the closure previously loaded retained_paths["fundamental"] (the legacy, structurally
    incompatible market_wide_current_fundamental_research/v1 523-record artifact) directly as
    financial_analysis_artifact, and the raw per-session market_wide_current_valuation_input_
    scaleout artifact directly as current_valuation_artifact (also structurally incompatible --
    evaluate_valuation_context() needs the evaluated methods/peer_relative_context shape).
    Both made fundamental_state INSUFFICIENT for every ticker every session. The fix builds the
    canonical Financial V2 engine + compact product fresh via canonical_daily_financial_v2_
    materialization, and evaluates the raw valuation artifact via current_research_valuation_
    context before feeding either into integrated_investment_decision_product.build_artifact()."""
    source = (ROOT / "canonical_post_close_pipeline.py").read_text(encoding="utf-8")
    start = source.index("def _integrated_investment_decision_product")
    end = source.index("\n    _attempt(", start)
    body = source[start:end]
    assert 'financial_analysis_artifact=fa,' not in body
    assert 'retained_paths["fundamental"]' not in body
    assert "canonical_daily_financial_v2_materialization" in body
    assert "financial_v2_current_input_authority" in body
    assert "build_evaluated_valuation_artifact" in body
    assert 'financial_analysis_artifact=financial_session_artifact["financial_analysis_product"]' in body
    assert "current_valuation_artifact=evaluated_valuation" in body


def test_canonical_integrated_decision_materializes_existing_momentum_and_confirmation_contexts():
    """Regression guard for INTEGRATED_DECISION_EVIDENCE_AXIS_COHERENCE_V1: both established
    contexts must be built from the same retained inputs, persisted, and passed to the standing
    Integrated Decision builder.  This is wiring only; no second technical engine is permitted."""
    source = (ROOT / "canonical_post_close_pipeline.py").read_text(encoding="utf-8")
    start = source.index("def _integrated_investment_decision_product")
    end = source.index("\n    _attempt(", start)
    body = source[start:end]
    function = next(node for node in ast.walk(ast.parse(source))
                    if isinstance(node, ast.FunctionDef)
                    and node.name == "_integrated_investment_decision_product")
    imports = {(alias.name, alias.asname) for node in ast.walk(function)
               if isinstance(node, ast.Import) for alias in node.names}
    imports.update((node.module + "." + alias.name, alias.asname)
                   for node in ast.walk(function)
                   if isinstance(node, ast.ImportFrom) and node.module
                   for alias in node.names)
    assert ("stocklookup_core.tactical.tactical_momentum_context", "momentum_context") in imports
    assert ("stocklookup_core.tactical.tactical_confirmation_context", "confirmation_context") in imports
    assert "momentum_context.build_artifact(" in body
    assert "technical_history_recovery_artifact=technical_recovery" in body
    assert "confirmation_context.build_artifact(" in body
    assert "structure_projection=tactical_projection" in body
    assert "participation=relative_volume" in body
    assert '_write_json(paths["tactical_momentum_context"], momentum)' in body
    assert '_write_json(paths["tactical_confirmation_context"], confirmation)' in body
    assert "momentum_artifact=momentum" in body
    assert "tactical_confirmation_artifact=confirmation" in body
    paths = level2.session_artifact_paths(ROOT, "2026-09-04")
    assert paths["tactical_momentum_context"].name == "tactical_momentum_context_artifact.json"
    assert paths["tactical_confirmation_context"].name == "tactical_confirmation_context_artifact.json"


def test_integrated_decision_uses_validated_retained_technical_resolution():
    """The Integrated Decision must not reload the canonical technical path after Level-2 has
    selected a valid same-session replacement for an invalid immutable retained artifact."""
    source = (ROOT / "canonical_post_close_pipeline.py").read_text(encoding="utf-8")
    start = source.index("def _integrated_investment_decision_product")
    end = source.index("\n    _attempt(", start)
    body = source[start:end]
    assert "level2.resolve_technical_recovery_artifact(" in body
    assert "authority_root=retained_evidence_root" in body
    assert 'technical_recovery = _load(technical_resolution["selected_path"])' in body
    assert 'technical_recovery = _load(paths["technical_recovery"])' not in body


def test_corporate_intelligence_axis_wired_into_integrated_decision_with_local_isolation():
    """CORPORATE_INTELLIGENCE_CATALYST_EVENT_RISK_DECISION_INTEGRATION_V1: the axis build must
    be wrapped in its own local try/except -- exactly the tactical_boundaries pattern -- so a
    corporate-evidence failure can never cascade into failing the whole Integrated Decision
    build, and its result must be threaded into the standing builder call by name."""
    source = (ROOT / "canonical_post_close_pipeline.py").read_text(encoding="utf-8")
    start = source.index("def _integrated_investment_decision_product")
    end = source.index("\n    _attempt(", start)
    body = source[start:end]
    assert "from stocklookup_core.research.current_corporate_intelligence_axis import build_artifact as build_corporate_intelligence_axis" in body
    assert "corporate_intelligence_artifact = None" in body
    assert "except Exception:\n            corporate_intelligence_artifact = None" in body
    assert "corporate_intelligence_artifact=corporate_intelligence_artifact" in body
    # Built AS OF the retained official_event_context's OWN session, not today's `session` --
    # current_corporate_event_context.build_artifact() fails closed on a session mismatch, and
    # official_event_context has been frozen since before this milestone (verified live).
    assert 'research_session=official_event_context_ci.get("research_session")' in body


@pytest.mark.retained_evidence(
    "operations-review/market-wide-current-descriptive-research-v1-20260825/market_wide_current_descriptive_research_artifact.json",
    "operations-review/p3f9b-market-wide-exact-session-scaleout-20260825/p3f9b_mva_exact_session_snapshot.json",
    "operations-review/current-official-market-universe-integration-v1-20260824/current_official_market_universe_artifact.json",
)
def test_corporate_intelligence_axis_failure_does_not_break_the_integrated_decision(monkeypatch, tmp_path):
    """The single most important isolation guarantee for this milestone: a broken corporate-
    evidence build must degrade corporate_intelligence_context to NOT_PROVIDED, never fail the
    whole session's Integrated Decision (which succeeds every day today)."""
    # Patch the historical name resolved by the root caller.

    def boom(**kwargs):
        raise RuntimeError("SIMULATED_CORPORATE_INTELLIGENCE_FAILURE")

    monkeypatch.setattr("stocklookup_core.research.current_corporate_intelligence_axis.build_artifact", boom)
    roots = enrichment_roots("2026-08-25", tmp_path)
    results = cpc.build_enrichment_components(roots["retained_evidence_root"], "2026-08-25", **roots)
    idp = results["integrated_investment_decision_product"]
    assert idp["status"] == "BUILT"
    sample_ticker = next(iter(idp["artifact"]["records"]))
    assert idp["artifact"]["records"][sample_ticker]["corporate_intelligence_context"]["state"] == "NOT_PROVIDED"
    assert idp["artifact"]["source_artifacts"]["corporate_intelligence"] is None
    assert idp["artifact"]["coverage"]["corporate_intelligence_context_evaluated"] == 0


@pytest.mark.retained_evidence(
    "operations-review/market-wide-current-descriptive-research-v1-20260825/market_wide_current_descriptive_research_artifact.json",
    "operations-review/p3f9b-market-wide-exact-session-scaleout-20260825/p3f9b_mva_exact_session_snapshot.json",
    "operations-review/current-official-market-universe-integration-v1-20260824/current_official_market_universe_artifact.json",
)
def test_live_replay_reports_corporate_intelligence_coverage_and_staleness(tmp_path):
    """Real retained-evidence replay (not a mock): every 2026-08-25 ticker gets a Corporate
    Intelligence read, and it is honestly flagged stale because no fresher official ex-date
    evidence has been retained since 2026-08-21 (verified live, not assumed)."""
    roots = enrichment_roots("2026-08-25", tmp_path)
    results = cpc.build_enrichment_components(roots["retained_evidence_root"], "2026-08-25", **roots)
    idp = results["integrated_investment_decision_product"]
    assert idp["status"] == "BUILT"
    coverage = idp["artifact"]["coverage"]
    assert coverage["corporate_intelligence_context_evaluated"] > 0
    hpg = idp["artifact"]["records"].get("HPG")
    assert hpg is not None
    ci = hpg["corporate_intelligence_context"]
    assert ci["state"] != "NOT_PROVIDED"
    assert ci["evidence_session_stale"] is True
    assert "CORPORATE_INTELLIGENCE_EVIDENCE_SESSION_STALE" in ci["blocker_reason_codes"]


# --- 7. component-local missing evidence does not globally reject unrelated uses ---

@pytest.mark.retained_evidence(
    "operations-review/market-wide-current-descriptive-research-v1-20260825/market_wide_current_descriptive_research_artifact.json",
    "operations-review/p3f9b-market-wide-exact-session-scaleout-20260825/p3f9b_mva_exact_session_snapshot.json",
    "operations-review/current-official-market-universe-integration-v1-20260824/current_official_market_universe_artifact.json",
)
def test_component_local_failure_does_not_block_unrelated_components(tmp_path, monkeypatch):
    # Patch the historical name resolved by the root caller.

    def boom(**kwargs):
        raise RuntimeError("SIMULATED_COMPONENT_FAILURE")

    monkeypatch.setattr("stocklookup_core.research.current_corporate_event_context.build_artifact", boom)
    roots = enrichment_roots("2026-08-25", tmp_path)
    results = cpc.build_enrichment_components(roots["retained_evidence_root"], "2026-08-25", **roots)
    assert "SIMULATED_COMPONENT_FAILURE" in (results["corporate_event_context"].get("reason") or "")
    assert results["corporate_event_context"]["status"] in ("PRIOR_AS_OF_CONTEXT", "UNAVAILABLE")
    if results["corporate_event_context"]["status"] == "PRIOR_AS_OF_CONTEXT":
        assert results["corporate_event_context"]["path"] == level2.session_artifact_paths(
            roots["retained_evidence_root"], "2026-08-25"
        )["corporate_event_context"]
    # unrelated components still ran independently and reached a definitive status, not skipped
    assert results["financial_momentum"]["status"] in ("BUILT", "PRIOR_AS_OF_CONTEXT", "UNAVAILABLE")
    assert results["historical_context"]["status"] in ("BUILT", "PRIOR_AS_OF_CONTEXT", "UNAVAILABLE")


# --- 8. session registration occurs only after required inputs pass ---

def test_registration_refuses_when_required_input_missing(tmp_path, monkeypatch):
    session = "2026-08-25"
    registry_path = _registry_copy_at(tmp_path)
    original_session_artifact_paths = level2.session_artifact_paths

    def broken_paths(root, s):
        paths = dict(original_session_artifact_paths(root, s))
        paths["descriptive_research"] = tmp_path / "does_not_exist.json"
        return paths

    monkeypatch.setattr(cpc.level2, "session_artifact_paths", broken_paths)
    with pytest.raises(cpc.CanonicalPostCloseError, match="REQUIRED_REGISTRY_INPUT_UNAVAILABLE:descriptive"):
        cpc.register_session_inputs(ROOT, session, registry_path=registry_path)


# --- 9. frozen conflicting session identity is refused ---

def test_frozen_conflicting_identity_refused(tmp_path, monkeypatch):
    session = "2026-08-25"  # already COMPLETED_RETAINED_EVIDENCE in the real registry
    registry_path = _registry_copy_at(tmp_path)
    fake_paths = {}
    for reg_key, l2_key in cpc.REGISTRY_KEY_TO_LEVEL2_KEY.items():
        p = tmp_path / f"{l2_key}.json"
        p.write_text(json.dumps({"artifact_identity": f"fake:{reg_key}"}), encoding="utf-8")
        fake_paths[l2_key] = p
    monkeypatch.setattr(cpc.level2, "session_artifact_paths", lambda root, s: fake_paths)
    with pytest.raises(cpc.CanonicalPostCloseError, match="COMPLETED_SESSION_INPUT_MUTATION_REJECTED"):
        cpc.register_session_inputs(ROOT, session, registry_path=registry_path)


# --- shared ordering-test setup for items 10 and 11 ---

def _patch_full_pipeline_stages(monkeypatch, order, tmp_path, *, prospective_result=None):
    monkeypatch.setattr(cpc, "acquire_and_materialize", lambda *a, **k: order.append("acquire") or {
        "snapshot": {}, "resolved_completed_session": "2026-08-26", "coverage": {}, "artifact_root": tmp_path,
    })
    monkeypatch.setattr(cpc, "build_enrichment_components", lambda *a, **k: order.append("enrich") or {
        "integrated_investment_decision_product": {
            "artifact": {"session": "2026-08-26", "contract_version": "integrated_investment_decision_product/v1", "artifact_identity": "integrated:test", "records": {}},
        },
    })
    monkeypatch.setattr(cpc, "register_session_inputs", lambda *a, **k: order.append("register") or {})
    monkeypatch.setattr(cpc, "validate_and_freeze_completed_session", lambda *a, **k: order.append("freeze") or {})
    monkeypatch.setattr(cpc, "_git_head", lambda p: "deadbeef")

    def fake_run_daily_producer(*a, **k):
        order.append("daily_producer")
        return {
            "status": "COMPLETED", "session": "2026-08-26", "run_identity": "daily_producer_run:fake",
            "run_dir": tmp_path, "operation": {"opportunity": None, "manifest": {}}, "manifest": {},
        }

    monkeypatch.setattr(cpc, "run_daily_producer", fake_run_daily_producer)
    monkeypatch.setattr(cpc, "materialize_canonical_runtime_release", lambda *a, **k: order.append("runtime_release") or {})
    monkeypatch.setattr(cpc, "build_decision_packet", lambda *a, **k: order.append("packet") or None)
    monkeypatch.setattr(cpc, "run_prospective_collection", lambda *a, **k: order.append("prospective") or (
        prospective_result if prospective_result is not None else {"status": "COLLECTED"}
    ))
    monkeypatch.setattr(cpc, "build_tiered_bundle", lambda *a, **k: order.append("bundle") or {
        "session_handoff_bundle": {}, "bundle_dir": tmp_path,
    })


# --- 10. Canonical Daily Producer runs only after registration ---

def test_daily_producer_runs_only_after_registration(tmp_path, monkeypatch):
    order = []
    _patch_full_pipeline_stages(monkeypatch, order, tmp_path)
    cpc.run_canonical_post_close(tmp_path, tmp_path / "runtime", "2026-08-26")
    assert order.index("acquire") < order.index("register")
    assert order.index("register") < order.index("daily_producer")
    assert order.index("freeze") < order.index("daily_producer")


def test_post_close_propagates_single_corporate_selection(tmp_path, monkeypatch):
    order = []
    _patch_full_pipeline_stages(monkeypatch, order, tmp_path)
    selected = object()
    seen = {}
    acquire = cpc.acquire_and_materialize
    enrich = cpc.build_enrichment_components
    def acquisition(*args, **kwargs):
        seen["enabled"] = kwargs["enable_corporate_currency_rollforward"]
        result = acquire(*args, **kwargs)
        result["corporate_currency_rollforward"] = selected
        return result
    def enrichment(*args, **kwargs):
        seen["selection"] = kwargs["corporate_currency_rollforward"]
        return enrich(*args, **kwargs)
    monkeypatch.setattr(cpc, "acquire_and_materialize", acquisition)
    monkeypatch.setattr(cpc, "build_enrichment_components", enrichment)
    cpc.run_canonical_post_close(tmp_path, tmp_path / "runtime", "2026-08-26",
                                enable_corporate_currency_rollforward=True)
    assert seen == {"enabled": True, "selection": selected}
    assert order.count("acquire") == order.count("enrich") == 1


# --- 11. prospective collection occurs after Daily Producer and does not change its authority ---

def test_prospective_collection_after_producer_and_does_not_revise_authority(tmp_path, monkeypatch):
    order = []
    _patch_full_pipeline_stages(monkeypatch, order, tmp_path, prospective_result={"status": "UNAVAILABLE", "reason": "boom"})
    result = cpc.run_canonical_post_close(tmp_path, tmp_path / "runtime", "2026-08-26")
    assert order.index("daily_producer") < order.index("prospective")
    assert result["producer_result"]["status"] == "COMPLETED"  # unaffected by prospective collection's own failure
    assert result["prospective"]["status"] == "UNAVAILABLE"


# --- 12. rerun with identical session evidence is idempotent ---

@pytest.mark.retained_evidence(
    "operations-review/market-wide-current-descriptive-research-v1-20260825/market_wide_current_descriptive_research_artifact.json",
    "operations-review/p3f9b-market-wide-exact-session-scaleout-20260825/p3f9b_mva_exact_session_snapshot.json",
)
def test_registration_and_freeze_idempotent_on_rerun(tmp_path):
    session = "2026-08-25"
    registry_path = _registry_copy_at(tmp_path)
    first = cpc.register_session_inputs(ROOT, session, registry_path=registry_path)
    assert first["status"] == "ALREADY_FROZEN_IDENTICAL"
    second = cpc.register_session_inputs(ROOT, session, registry_path=registry_path)
    assert second["status"] == "ALREADY_FROZEN_IDENTICAL"
    freeze1 = cpc.validate_and_freeze_completed_session(ROOT, session, registry_path=registry_path)
    assert freeze1["status"] == "ALREADY_COMPLETED"
    freeze2 = cpc.validate_and_freeze_completed_session(ROOT, session, registry_path=registry_path)
    assert freeze2["status"] == "ALREADY_COMPLETED"


def test_new_corporate_selection_is_captured_before_latest_changes(tmp_path, monkeypatch):
    import stocklookup_core.evidence.official_corporate_event_incremental_acquisition as incremental
    session = "2026-10-01"
    paths = {value: tmp_path / (key + ".json") for key, value in cpc.REGISTRY_KEY_TO_LEVEL2_KEY.items()}
    monkeypatch.setattr(cpc.level2, "session_artifact_paths", lambda *_: paths)
    for key in cpc.REQUIRED_REGISTRY_KEYS:
        paths[cpc.REGISTRY_KEY_TO_LEVEL2_KEY[key]].write_text(json.dumps({"artifact_identity": key + ":identity"}), encoding="utf-8")
    registry_path = tmp_path / "config" / "daily_research_session_input_registry.json"
    registry_path.parent.mkdir()
    registry_path.write_text('{"sessions":{},"completed_sessions":{}}', encoding="utf-8")
    artifact = incremental._self_verified({"contract_version": "current_official_event_context/v1", "research_session": session, "all_current_universe_event_records": [
        {"official_observed_at": "2026-10-01T14:59:59+07:00"}]}, "current_official_event_context")
    latest = paths["official_event_context"]
    latest.write_text(json.dumps(artifact), encoding="utf-8")
    selection = cpc.capture_corporate_session_inputs(tmp_path, tmp_path, session)
    captured = (tmp_path / selection["event_context"]["path"]).read_bytes()
    later = incremental._self_verified({"contract_version": "current_official_event_context/v1", "research_session": session, "all_current_universe_event_records": [
        {"official_observed_at": "2026-10-01T15:00:01+07:00"}]}, "current_official_event_context")
    latest.write_text(json.dumps(later), encoding="utf-8")
    registered = cpc.register_session_inputs(tmp_path, session, corporate_frozen_inputs=selection)
    assert registered["selection"]["event_context"] == selection["event_context"]
    assert (tmp_path / selection["event_context"]["path"]).read_bytes() == captured
    assert cpc.capture_corporate_session_inputs(tmp_path, tmp_path, session) == {}


def test_completed_optional_selection_cannot_advance_or_ignore_corrupt_lock(tmp_path, monkeypatch):
    session = "2026-10-01"
    path = tmp_path / "config" / "daily_research_session_input_registry.json"
    path.parent.mkdir()
    import stocklookup_core.evidence.official_corporate_event_incremental_acquisition as incremental
    old_artifact = incremental._self_verified({"research_session": "2026-10-01"}, "historical-context")
    old = {"path": "old-context.json", "artifact_identity": old_artifact["artifact_identity"]}
    (tmp_path / old["path"]).write_text(json.dumps(old_artifact), encoding="utf-8")
    required = {key: {"path": key+".json", "artifact_identity": key+":identity"} for key in cpc.REQUIRED_REGISTRY_KEYS}
    for key, entry in required.items():
        (tmp_path / entry["path"]).write_text(json.dumps({"artifact_identity": entry["artifact_identity"]}), encoding="utf-8")
    registry = {"sessions": {session: dict(required, event_context=old)},
                "completed_sessions": {session: {"status": "COMPLETED_RETAINED_EVIDENCE",
                  "frozen_input_identities": {key: entry["artifact_identity"] for key, entry in dict(required, event_context=old).items()}}}}
    path.write_text(json.dumps(registry), encoding="utf-8")
    latest = tmp_path / "current-context.json"
    latest.write_text(json.dumps({"artifact_identity": "current-overlay"}), encoding="utf-8")
    paths = {value: tmp_path / (key+".json") for key, value in cpc.REGISTRY_KEY_TO_LEVEL2_KEY.items()}
    paths["official_event_context"] = latest
    monkeypatch.setattr(cpc.level2, "session_artifact_paths", lambda *_: paths)
    before = path.read_bytes()
    result = cpc.register_session_inputs(tmp_path, session)
    assert result["selection"]["event_context"] == old
    assert "official_universe" not in result["selection"]
    assert latest.read_text(encoding="utf-8") == json.dumps({"artifact_identity": "current-overlay"})
    assert path.read_bytes() == before
    registry["completed_sessions"][session]["frozen_input_identities"]["event_context"] = "tampered"
    path.write_text(json.dumps(registry), encoding="utf-8")
    with pytest.raises(cpc.CanonicalPostCloseError, match="COMPLETED_SESSION_INPUT_MUTATION_REJECTED"):
        cpc.register_session_inputs(tmp_path, session)


# --- 13. no Dashboard publication occurs ---

def test_module_never_invokes_dashboard_publication():
    # The module documents (in a plain data string) that release_orchestrator.py remains the
    # publication authority; only an actual import or subprocess/CLI invocation matters here.
    source = (ROOT / "canonical_post_close_pipeline.py").read_text(encoding="utf-8")
    for forbidden in ("import publish_dashboard", "import release_orchestrator", "import operate_stocklookup"):
        assert forbidden not in source
    for forbidden_arg in ('"publish_dashboard.py"', "'publish_dashboard.py'",
                           '"release_orchestrator.py"', "'release_orchestrator.py'",
                           '"operate_stocklookup.py"', "'operate_stocklookup.py'",
                           "--live-publish"):
        assert forbidden_arg not in source


# --- 14. final terminal handoff includes exact artifact identities/paths ---

def test_terminal_handoff_includes_exact_identities_and_paths(capsys, tmp_path):
    result = {
        "session": "2026-08-25",
        "producer_result": {"status": "COMPLETED"},
        "tiers": {
            "session_handoff_bundle": {
                "market_session_proof": {"resolved_completed_session": "2026-08-25"},
                "market_coverage": {"technical": 888},
                "breadth": {"advancing": 1, "declining": 2, "unchanged": 3},
                "tactical_counts": {"BREAKOUT_READY": 14},
                "high_priority_review_count": 91,
                "daily_producer": {
                    "operation_identity": "daily_research_session_operation:377cdcc6",
                    "run_identity": "daily_producer_run:abc123", "status": "COMPLETED",
                },
                "current_research_packet_identity": "current_research_decision_packet:xyz",
                "prospective_cohort_snapshot_identity": "prospective_research_cohort_snapshot:qrs",
                "blocked_dimensions": ["STRICT_VALUATION"],
                "warnings": ["w1"],
            },
            "full_universe_bundle_index": {"manifest_path": "operations-review/x/manifest.json", "full_universe_path": "operations-review/x/ai_research_full_universe.ndjson"},
            "bundle_dir": tmp_path,
            "dashboard_release_set_index": {"ready_for_governed_publication": True},
        },
    }
    result["tiers"]["session_handoff_bundle"]["primary_ai_input"] = "operations-review/x/ai_research_session_bundle.json"
    result["tiers"]["session_handoff_bundle"]["recommended_ai_inputs"] = {
        "normal_human_review": "operations-review/x/ai_research_session_bundle.json",
        "arbitrary_ticker_lookup": "operations-review/x/ai_research_full_universe.ndjson",
    }
    cpc.print_terminal_handoff(result)
    out = capsys.readouterr().out
    assert "daily_research_session_operation:377cdcc6" in out
    assert "daily_producer_run:abc123" in out
    assert "current_research_decision_packet:xyz" in out
    assert "prospective_research_cohort_snapshot:qrs" in out
    assert "AI_PRIMARY_BUNDLE: operations-review/x/ai_research_session_bundle.json" in out
    assert "AI_FULL_UNIVERSE_LOOKUP_ONLY: operations-review/x/ai_research_full_universe.ndjson" in out
    assert "DO_NOT_USE_AS_PRIMARY: ai_research_full_universe.ndjson" in out
    assert "READY_FOR_GOVERNED_PUBLICATION: YES" in out


# --- 15. no future session is manufactured ---

def test_resolved_completed_session_never_returns_a_future_date():
    from stocklookup_core.evidence.mva_exact_session_snapshot import resolved_completed_session
    now = datetime(2026, 8, 26, 16, 0, tzinfo=VN_TZ)
    resolved = resolved_completed_session(now)
    assert resolved <= "2026-08-26"
    assert resolved != "2026-08-27"


def test_acquired_session_mismatch_never_silently_substituted(tmp_path, monkeypatch):
    requested = "2026-08-27"
    now = datetime(2026, 8, 27, 19, 0, tzinfo=VN_TZ)

    def fake_ensure_snapshot(root, sess, runtime_root, workers=12, now=None, execution_root=None):
        raise ValueError("P3F9B_ACQUIRED_SESSION_MISMATCH:requested=2026-08-27:resolved=2026-08-26")

    monkeypatch.setattr(cpc.level2, "ensure_exact_session_snapshot", fake_ensure_snapshot)
    with pytest.raises(cpc.CanonicalPostCloseError, match="never silently substituting"):
        cpc.acquire_and_materialize(tmp_path, requested, tmp_path / "runtime", now=now)


# =====================================================================================
# Pre-cutoff artifact reuse fix: session identity alone is not post-close eligibility.
# =====================================================================================

# --- 1. same-day canonical run before 15:30 fails closed (2026-09-03 rebaseline, was 18:00) ---

def test_same_day_run_before_cutoff_fails_closed():
    now = datetime(2026, 8, 26, 15, 0, tzinfo=VN_TZ)
    with pytest.raises(cpc.CanonicalPostCloseError, match="COMPLETED_SESSION_EVIDENCE_NOT_YET_ELIGIBLE"):
        cpc.assert_same_day_post_close_eligible("2026-08-26", now=now)


def test_same_day_run_at_or_after_cutoff_is_allowed():
    now = datetime(2026, 8, 26, 15, 30, tzinfo=VN_TZ)
    cpc.assert_same_day_post_close_eligible("2026-08-26", now=now)  # does not raise


def test_cutoff_is_single_sourced_from_completed_market_session_gate():
    import stocklookup_core.evidence.completed_market_session_gate as gate
    assert cpc.POST_CLOSE_COLLECTION_CUTOFF_LOCAL_TIME == gate.DEFAULT_POST_CLOSE_ATTEMPT_FLOOR
    assert cpc.POST_CLOSE_COLLECTION_CUTOFF_LOCAL_TIME == gate.time(15, 30)


def test_past_session_is_never_gated_by_same_day_cutoff():
    # A prior day's session is governed by its own retained acquisition evidence, not today's clock.
    now = datetime(2026, 8, 26, 9, 0, tzinfo=VN_TZ)
    cpc.assert_same_day_post_close_eligible("2026-08-25", now=now)  # does not raise


# --- 2. credentials/API availability does not bypass the gate ---

def test_gate_is_a_pure_function_of_session_and_clock_not_credentials(monkeypatch):
    # Simulate credentials being fully configured/reachable; the gate must still fire, because it
    # never inspects credential or API state at all -- only session identity and the injected clock.
    monkeypatch.setattr("stocklookup_core.acquisition.dnse_secrets_env.ensure_credentials_loaded", lambda: {"configured": True})
    monkeypatch.setattr("stocklookup_core.acquisition.dnse_access.credentials_for_request", lambda: ("fake-key", "fake-secret"))
    now = datetime(2026, 8, 26, 12, 0, tzinfo=VN_TZ)
    with pytest.raises(cpc.CanonicalPostCloseError, match="COMPLETED_SESSION_EVIDENCE_NOT_YET_ELIGIBLE"):
        cpc.assert_same_day_post_close_eligible("2026-08-26", now=now)


# --- 3, 4, 5. existing pre-cutoff artifact is not reused; stays byte-preserved; fresh eligible
#              artifact coexists alongside it without overwriting ---

def test_pre_cutoff_artifact_not_reused_stays_preserved_and_fresh_attempt_coexists(tmp_path, monkeypatch):
    session = "2026-08-26"
    default_paths = level2.session_artifact_paths(tmp_path, session)
    pre_cutoff = _write_snapshot(default_paths, session, requested_at=f"{session}T15:10:00+07:00", exact=889, total=1683)
    original_bytes = default_paths["exact_session_snapshot"].read_bytes()

    now = datetime(2026, 8, 26, 19, 0, tzinfo=VN_TZ)  # past the cutoff

    def fake_ensure_snapshot(root, sess, runtime_root, workers=12, now=None, execution_root=None):
        fresh_paths = level2.session_artifact_paths(root, sess)
        return _write_snapshot(fresh_paths, session, requested_at=f"{session}T19:05:00+07:00", exact=1200, total=1683)

    def fake_maybe_build_triage(root, s, execution_root=None):
        _write_triage(level2.session_artifact_paths(root, s), s)
        return {"built": True}

    monkeypatch.setattr(cpc.level2, "ensure_exact_session_snapshot", fake_ensure_snapshot)
    monkeypatch.setattr(cpc.level2, "materialize_independent_components", lambda *a, **k: None)
    monkeypatch.setattr(cpc.level2, "maybe_build_triage_dependent", fake_maybe_build_triage)

    result = cpc.acquire_and_materialize(tmp_path, session, tmp_path / "runtime", now=now)

    assert result["artifact_root"] != tmp_path  # redirected to a fresh-attempt directory
    assert result["eligibility"]["redirected"] is True
    assert result["eligibility"]["pre_cutoff_artifact_classification"] == "PRE_CUTOFF_RETAINED_NOT_POST_CLOSE_ELIGIBLE"
    # pre-cutoff artifact byte-preserved, never rewritten/relabeled
    assert default_paths["exact_session_snapshot"].read_bytes() == original_bytes
    assert json.loads(original_bytes)["exact_session_observed_count"] == 889
    # the fresh, now-eligible artifact coexists at a distinct path with its own (different) content
    fresh_snapshot_path = level2.session_artifact_paths(result["artifact_root"], session)["exact_session_snapshot"]
    assert fresh_snapshot_path != default_paths["exact_session_snapshot"]
    assert fresh_snapshot_path.is_file()
    assert result["snapshot"]["exact_session_observed_count"] == 1200
    assert result["snapshot"] != pre_cutoff


# --- 5b. P0 DEFECT 2: an existing artifact reflecting an unresolved DNSE provider-health
# degradation is never reused, even though it passes every one of the original 5 points ---

def _write_degraded_companion_evidence(paths, *, resolved=False):
    evidence = {
        "dnse_quality_sentinel": {
            "health": {"state": "DNSE_BROAD_STALE_OR_INCOMPLETE_EOD", "conflict_count": 18, "dnse_assessed_count": 18},
        },
    }
    paths["multi_source_market_evidence"].parent.mkdir(parents=True, exist_ok=True)
    paths["multi_source_market_evidence"].write_text(json.dumps(evidence), encoding="utf-8")


def test_degraded_unresolved_artifact_not_reused_stays_preserved_and_redirects(tmp_path, monkeypatch):
    """MANDATORY regression coverage at the canonical_post_close_pipeline layer for the same P0
    idempotency-escape defect: a retained default-path snapshot that is otherwise fully eligible
    (correct session identity, lineage, contract version, scope, coverage, post-cutoff timestamp)
    but whose sibling evidence proves DNSE was broadly degraded, with no completed
    degraded-provider-recovery marker on the snapshot itself, must be classified ineligible and
    redirected to a fresh attempt directory -- reusing the EXISTING fresh-attempt mechanism
    (resolve_acquisition_root), never a new one.
    """
    session = "2026-09-03"
    default_paths = level2.session_artifact_paths(tmp_path, session)
    contaminated = _write_snapshot(
        default_paths, session, requested_at=f"{session}T19:05:00+07:00", exact=772, total=1683,
    )
    _write_degraded_companion_evidence(default_paths)
    original_bytes = default_paths["exact_session_snapshot"].read_bytes()

    now = datetime(2026, 9, 3, 20, 0, tzinfo=VN_TZ)

    def fake_ensure_snapshot(root, sess, runtime_root, workers=12, now=None, execution_root=None):
        fresh_paths = level2.session_artifact_paths(root, sess)
        snapshot = _write_snapshot(
            fresh_paths, session, requested_at=f"{session}T20:05:00+07:00", exact=772, total=1683,
            degraded_provider_recovery={"mode": "COMPLETED", "expanded_ticker_count": 0},
        )
        return fresh_paths["exact_session_snapshot"]

    def fake_maybe_build_triage(root, s, execution_root=None):
        _write_triage(level2.session_artifact_paths(root, s), s)
        return {"built": True}

    monkeypatch.setattr(cpc.level2, "ensure_exact_session_snapshot", fake_ensure_snapshot)
    monkeypatch.setattr(cpc.level2, "materialize_independent_components", lambda *a, **k: None)
    monkeypatch.setattr(cpc.level2, "maybe_build_triage_dependent", fake_maybe_build_triage)

    result = cpc.acquire_and_materialize(tmp_path, session, tmp_path / "runtime", now=now)

    assert result["artifact_root"] != tmp_path  # redirected to a fresh-attempt directory
    assert result["eligibility"]["redirected"] is True
    # old contaminated bytes are never touched by this redirect
    assert default_paths["exact_session_snapshot"].read_bytes() == original_bytes
    assert json.loads(original_bytes)["exact_session_observed_count"] == 772
    # the fresh, properly-recovered artifact coexists at a distinct path
    fresh_snapshot_path = level2.session_artifact_paths(result["artifact_root"], session)["exact_session_snapshot"]
    assert fresh_snapshot_path != default_paths["exact_session_snapshot"]
    assert result["snapshot"]["degraded_provider_recovery"]["mode"] == "COMPLETED"


def test_degraded_but_recovery_completed_artifact_is_reused_without_redirect(tmp_path):
    """The corrected policy still allows real idempotent reuse once degraded-provider recovery
    genuinely completed -- the gate is about whether recovery ran, never about whether DNSE
    happened to be healthy that day."""
    session = "2026-09-03"
    default_paths = level2.session_artifact_paths(tmp_path, session)
    _write_snapshot(
        default_paths, session, requested_at=f"{session}T19:05:00+07:00", exact=772, total=1683,
        degraded_provider_recovery={"mode": "COMPLETED", "expanded_ticker_count": 0},
    )
    _write_degraded_companion_evidence(default_paths)

    now = datetime(2026, 9, 3, 20, 0, tzinfo=VN_TZ)
    artifact_root, info = cpc.resolve_acquisition_root(tmp_path, session, now=now)

    assert artifact_root == tmp_path
    assert info["redirected"] is False
    assert info["reused_existing_eligible_artifact"] is True


def test_assert_post_close_eligible_without_artifact_root_refuses_on_the_ordinary_path(tmp_path):
    """PR8 corrective (supersedes the old "skip without artifact_root" compatibility): when the
    companion evidence cannot be checked, ordinary reuse is refused. Only the explicit, non-ordinary
    historical-compatibility mode may accept a genuinely pre-V1 snapshot this way."""
    session = "2026-09-03"
    paths = level2.session_artifact_paths(tmp_path, session)
    snapshot = _write_snapshot(paths, session, requested_at=f"{session}T19:05:00+07:00", exact=772, total=1683)
    _write_degraded_companion_evidence(paths)

    now = datetime(2026, 9, 3, 20, 0, tzinfo=VN_TZ)
    with pytest.raises(cpc.PreCutoffArtifactError, match="QUALITY_EVIDENCE_NOT_CHECKED"):
        cpc.assert_post_close_eligible(snapshot, session, now=now)
    cpc.assert_post_close_eligible(snapshot, session, now=now, historical_compatibility=True)


def test_redirected_attempt_propagates_artifact_and_execution_roots(tmp_path, monkeypatch):
    session = "2026-08-26"
    default_paths = level2.session_artifact_paths(tmp_path, session)
    _write_snapshot(default_paths, session, requested_at=f"{session}T15:10:00+07:00", exact=889, total=1683)
    calls = {}
    now = datetime(2026, 8, 26, 19, 0, tzinfo=VN_TZ)

    def fake_ensure_snapshot(artifact_root, sess, runtime_root, workers=12, now=None, execution_root=None):
        calls["ensure_snapshot"] = (artifact_root, execution_root)
        return _write_snapshot(
            level2.session_artifact_paths(artifact_root, sess),
            sess,
            requested_at=f"{session}T19:05:00+07:00", exact=1200, total=1683,
        )

    def fake_materialize(artifact_root, sess, runtime_root, workers=12, now=None, execution_root=None):
        calls["materialize"] = (artifact_root, execution_root)

    def fake_triage(artifact_root, sess, execution_root=None):
        calls["triage"] = (artifact_root, execution_root)
        _write_triage(level2.session_artifact_paths(artifact_root, sess), sess)
        return {"built": True}

    monkeypatch.setattr(cpc.level2, "ensure_exact_session_snapshot", fake_ensure_snapshot)
    monkeypatch.setattr(cpc.level2, "materialize_independent_components", fake_materialize)
    monkeypatch.setattr(cpc.level2, "maybe_build_triage_dependent", fake_triage)

    result = cpc.acquire_and_materialize(tmp_path, session, tmp_path / "runtime", now=now)

    assert result["artifact_root"] != tmp_path
    assert calls["ensure_snapshot"] == (result["artifact_root"], tmp_path)
    assert calls["materialize"] == (result["artifact_root"], tmp_path)
    assert calls["triage"] == (result["artifact_root"], tmp_path)


# --- 6. downstream uses the selected eligible artifact identity/path, not a rediscovered static one ---

def test_registration_reads_from_the_redirected_artifact_root_not_the_default_path(tmp_path):
    session = "2026-08-26"
    attempt_root = tmp_path / "operations-review" / "canonical-post-close-v1" / session / "post-close-attempt-190500"
    fresh_paths = level2.session_artifact_paths(attempt_root, session)
    for reg_key, l2_key in cpc.REGISTRY_KEY_TO_LEVEL2_KEY.items():
        artifact = {"artifact_identity": f"{l2_key}:fresh-{reg_key}", "session": session, "source_market_session": session, "valuation_session": session, "research_session": session}
        path = (level2.session_artifact_paths(tmp_path, session)[l2_key]
                if l2_key in cpc.RETAINED_LEVEL2_INPUT_KEYS else fresh_paths[l2_key])
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(artifact), encoding="utf-8")
    registry_path = tmp_path / "registry.json"
    registry_path.write_text(json.dumps({"schema_version": "1.0.0", "contract_version": "daily_research_session_input_registry/v1", "completed_sessions": {}, "sessions": {}}), encoding="utf-8")

    result = cpc.register_session_inputs(tmp_path, session, registry_path=registry_path, artifact_root=attempt_root)

    assert result["status"] == "REGISTERED"
    for reg_key in cpc.REQUIRED_REGISTRY_KEYS:
        recorded_path = result["selection"][reg_key]["path"]
        if cpc.REGISTRY_KEY_TO_LEVEL2_KEY[reg_key] in cpc.RETAINED_LEVEL2_INPUT_KEYS:
            assert "post-close-attempt-190500" not in recorded_path
        else:
            assert "post-close-attempt-190500" in recorded_path
        assert (tmp_path / recorded_path).is_file()  # resolves correctly relative to the real root


# --- 7. pre-cutoff partial liquidity batches are not silently reused against a new upstream identity ---

def test_fresh_attempt_is_isolated_from_pre_cutoff_partial_liquidity_batches(tmp_path):
    session = "2026-08-26"
    default_paths = level2.session_artifact_paths(tmp_path, session)
    _write_snapshot(default_paths, session, requested_at=f"{session}T15:10:00+07:00", exact=889, total=1683)
    # simulate the genuinely partial liquidity-batch state left by the interrupted pre-cutoff run
    partial_batch = default_paths["liquidity_research"].parent / "batches" / "batch-000.json"
    partial_batch.parent.mkdir(parents=True, exist_ok=True)
    partial_batch.write_text("{}", encoding="utf-8")

    now = datetime(2026, 8, 26, 19, 0, tzinfo=VN_TZ)
    artifact_root, info = cpc.resolve_acquisition_root(tmp_path, session, now=now)

    assert info["redirected"] is True
    fresh_liquidity_dir = level2.session_artifact_paths(artifact_root, session)["liquidity_research"].parent
    default_liquidity_dir = default_paths["liquidity_research"].parent
    assert fresh_liquidity_dir != default_liquidity_dir
    # the fresh namespace has never seen the old partial batches -- nothing to silently resume from
    assert not (fresh_liquidity_dir / "batches").exists()
    # the old partial batch itself is untouched
    assert partial_batch.is_file()


# --- 8. valid terminal post-cutoff rerun is idempotent (no unnecessary network acquisition) ---

def test_eligible_post_cutoff_artifact_rerun_is_idempotent_no_redirect(tmp_path):
    session = "2026-08-25"  # a prior day -- same-day cutoff does not apply
    paths = level2.session_artifact_paths(tmp_path, session)
    _write_snapshot(paths, session, requested_at=f"{session}T19:05:00+07:00", exact=900, total=1683)
    now = datetime(2026, 8, 26, 10, 0, tzinfo=VN_TZ)

    root1, info1 = cpc.resolve_acquisition_root(tmp_path, session, now=now)
    root2, info2 = cpc.resolve_acquisition_root(tmp_path, session, now=now)

    assert root1 == root2 == tmp_path
    assert info1["redirected"] is False and info1.get("reused_existing_eligible_artifact") is True
    assert info2["redirected"] is False and info2.get("reused_existing_eligible_artifact") is True


def test_retained_historical_attempt_is_reused_without_p3f9b_reacquisition(tmp_path):
    session = "2026-08-27"
    # A failed wall-clock acquisition may have left a static path carrying a
    # different session. It is retained as evidence but must never outrank the
    # exact historical attempt below.
    _write_snapshot(
        level2.session_artifact_paths(tmp_path, session), "2026-08-28",
        requested_at="2026-08-30T10:00:00+07:00", exact=800, total=1683,
    )
    attempt_root = tmp_path / "operations-review" / "canonical-post-close-v1" / session / "post-close-attempt-190000"
    paths = level2.session_artifact_paths(attempt_root, session)
    _write_snapshot(paths, session, requested_at="2026-08-27T19:00:00+07:00", exact=839, total=1683)

    root, info = cpc.resolve_acquisition_root(
        tmp_path, session, now=datetime(2026, 8, 30, 10, 0, tzinfo=VN_TZ),
    )

    assert root == attempt_root
    assert info["reused_existing_eligible_artifact"] is True
    assert info["historical_retained_reuse"] is True
    assert paths["exact_session_snapshot"].is_file()


# --- 9. requested session mismatch still fails: see test_acquired_session_mismatch_never_silently_substituted above ---
# --- 10. legacy VCI/KBS unreachable from --canonical-post-close: see test_module_never_references_legacy_vci_kbs_route
#         and test_canonical_post_close_flag_never_invokes_legacy_step_runner above ---
# --- 11a. no Dashboard mutation: see test_module_never_invokes_dashboard_publication above ---

# --- 11b. no Consumer (ai-core-private) mutation ---

def test_module_never_mutates_consumer_repository():
    # ai-core-private is referenced exactly once, for a read-only `git rev-parse HEAD` provenance
    # stamp (_git_head) -- never opened, written to, or otherwise mutated.
    source = (ROOT / "canonical_post_close_pipeline.py").read_text(encoding="utf-8")
    assert source.count('"ai-core-private"') == 1
    assert 'root.parent / "ai-core-private"' in source


# --- 12. no authority promotion: bundle tiers pass authority fields through verbatim ---

def test_tiered_bundle_never_invents_authority_only_passes_it_through(tmp_path):
    sentinel_authority = {"is_actionable": False, "no_recommendation": True, "sentinel_marker": "NOT_INVENTED_HERE"}
    session = "2026-08-25"
    paths = level2.session_artifact_paths(tmp_path, session)
    for key in ("session_triage", "tactical_classifier", "descriptive_research", "opportunity_prioritization", "decision_packet"):
        paths[key].parent.mkdir(parents=True, exist_ok=True)
        paths[key].write_text(json.dumps({"records": {}}), encoding="utf-8")
    run_dir = tmp_path / "run"
    (run_dir / "dashboard").mkdir(parents=True, exist_ok=True)
    (run_dir / "ai_research_full_universe.ndjson").write_text("", encoding="utf-8")
    (run_dir / "ai_research_bundle_manifest.json").write_text("{}", encoding="utf-8")
    (run_dir / "dashboard" / "current_decision_cockpit_projection.json").write_text("{}", encoding="utf-8")
    (run_dir / "run_manifest.json").write_text("{}", encoding="utf-8")
    producer_result = {
        "run_identity": "daily_producer_run:fake", "run_dir": run_dir, "status": "COMPLETED",
        "manifest": {
            "upstream_artifact_identities": {}, "blocked_dimensions": [], "warnings": [],
            "authority_boundary": sentinel_authority,
            "dashboard_projection": {"identity": "current_decision_cockpit_projection:fake"},
        },
        "operation": {"manifest": {"operation_identity": "daily_research_session_operation:fake"},
                      "product": {"market_brief": {"coverage": {}}, "high_priority_full_universe_review_set": {"count": 0}}},
    }
    acquisition = {"resolved_completed_session": session, "coverage": {}}

    tiers = cpc.build_tiered_bundle(
        tmp_path, session, acquisition=acquisition, producer_result=producer_result,
        decision_packet=None, prospective=None, enrichment={}, producer_head="deadbeef", consumer_head="deadbeef",
        artifact_root=tmp_path,
    )

    assert tiers["session_handoff_bundle"]["authority_boundary"] == sentinel_authority
    assert tiers["session_handoff_bundle"]["primary_ai_input"].endswith("ai_research_session_bundle.json")
    assert tiers["session_handoff_bundle"]["recommended_ai_inputs"]["normal_human_review"].endswith("ai_research_session_bundle.json")
    assert tiers["session_handoff_bundle"]["recommended_ai_inputs"]["arbitrary_ticker_lookup"].endswith("ai_research_full_universe.ndjson")
    assert tiers["full_universe_bundle_index"]["role"] == "FULL_UNIVERSE_LOOKUP_ONLY"
    assert tiers["full_universe_bundle_index"]["not_primary_human_review_input"] is True


# --- bonus regression coverage for the two pre-existing Level-2 acquisition bugs fixed alongside this milestone ---

def test_level2_p3f9b_acquisition_no_longer_shells_out_and_uses_the_resolver():
    """2026-09-03 MULTI_SOURCE_EXACT_SESSION_MARKET_EVIDENCE_AND_DAILY_RESILIENCE_V1 superseded the
    prior source-pattern guard this test replaces (test_level2_p3f9b_acquisition_uses_real_cli_flags,
    itself already documented stale in docs/STATE.md before this milestone): ensure_exact_session_
    snapshot() no longer shells out to tools/run_p3f9b_market_wide_exact_session_scaleout.py at all --
    it acquires DNSE Pass 1 in-process (mva_exact_session_snapshot.materialize_snapshot) and recovers
    gaps via multi_source_exact_session_resolver.py. See test_daily_session_level2_package.py::
    test_ensure_exact_session_snapshot_runs_dnse_then_resolver_and_returns_the_path for the behavioral
    (not source-pattern) equivalent of what the old test checked.
    """
    source = (ROOT / "stocklookup_core/decision/daily_session_level2_package.py").read_text(encoding="utf-8")
    func = re.search(r"def ensure_exact_session_snapshot\(.*?\n\ndef ", source, re.S).group(0)
    assert "run_p3f9b_market_wide_exact_session_scaleout.py" not in func
    assert "run_cmd(" not in func
    assert "mva_exact_session_snapshot" in func
    assert "multi_source_exact_session_resolver" in func


def test_level2_universe_resolution_uses_real_cli_flags():
    source = (ROOT / "stocklookup_core/decision/daily_session_level2_package.py").read_text(encoding="utf-8")
    block = re.search(r"run_current_universe_status_and_session_coverage_resolution\.py.*?\]\)", source, re.S).group(0)
    assert "--p3f9b-snapshot" in block
    assert "--breadth-foundation-artifact" in block
    assert '"--snapshot"' not in block


# ---- _current_research_coverage: reporting-only, never the gate (DAILY_ACTIVITY_AWARE_ADAPTIVE_
# GAP_RECOVERY_V1, 2026-09-04) ----

def test_current_research_coverage_none_when_projection_absent():
    assert cpc._current_research_coverage({"exact_session_observed_count": 5, "attempted_candidate_count": 10}) is None


def test_current_research_coverage_none_when_projection_unavailable():
    snapshot = {"recovery_eligibility": {"available": False}}
    assert cpc._current_research_coverage(snapshot) is None


def test_current_research_coverage_reports_narrower_ratio_never_touching_the_gate():
    snapshot = {
        "attempted_candidate_count": 1683,
        "exact_session_observed_count": 958,
        "recovery_eligibility": {
            "available": True, "current_equity_denominator": 1506,
            "current_equity_exact": 958, "current_equity_coverage_ratio": 0.636122,
        },
    }
    # The raw gate denominator/ratio is completely untouched by this milestone.
    exact, total, ratio = cpc._exact_session_coverage(snapshot)
    assert (exact, total) == (958, 1683)
    assert round(ratio, 6) == round(958 / 1683, 6)

    coverage = cpc._current_research_coverage(snapshot)
    assert coverage["current_equity_denominator"] == 1506
    assert coverage["current_equity_exact"] == 958
    assert coverage["current_equity_coverage_ratio"] == 0.636122
    assert coverage["not_authoritative"] is True


# ---- run_post_handoff_observers / run_post_handoff_prospective_outcome_feedback
# (CANONICAL_DAILY_POST_HANDOFF_AND_OWNER_WORKFLOW_RECONCILIATION_V1): shared by both the
# production canonical Daily kernel (canonical_daily_operation.py) and this diagnostic
# module's own run_canonical_post_close, so neither can silently diverge on post-handoff
# sequencing again. ----

def test_run_post_handoff_observers_writes_amended_tier1_and_returns_all_three(tmp_path, monkeypatch):
    session = "2026-08-25"
    bundle_dir = tmp_path / "bundle"
    tiers = {"session_handoff_bundle": {"session": session}, "bundle_dir": bundle_dir}

    monkeypatch.setattr(cpc, "run_multi_session_signal_velocity_shadow",
                        lambda root, s: {"status": "COLLECTED", "session": s})
    monkeypatch.setattr(cpc, "run_current_foreign_flow_enrichment",
                        lambda root, runtime_root, s, **k: {"status": "UNAVAILABLE", "allow_network": k.get("allow_network")})
    monkeypatch.setattr(cpc, "run_flow_price_divergence_shadow",
                        lambda root, runtime_root, s, velocity: {"status": "COLLECTED", "velocity_status": velocity.get("status")})

    result = cpc.run_post_handoff_observers(tmp_path, tmp_path / "runtime", session, tiers)

    assert result["multi_session_signal_velocity"]["status"] == "COLLECTED"
    assert result["current_foreign_flow_enrichment"]["allow_network"] is False
    assert result["flow_price_divergence_shadow"]["velocity_status"] == "COLLECTED"
    written = json.loads((bundle_dir / "session_handoff_bundle.json").read_text(encoding="utf-8"))
    assert written["multi_session_signal_velocity"]["status"] == "COLLECTED"
    assert written["current_foreign_flow_enrichment"]["status"] == "UNAVAILABLE"
    assert written["flow_price_divergence_shadow"]["status"] == "COLLECTED"
    assert written["session"] == session


def test_run_post_handoff_observers_never_enables_live_foreign_flow_network_by_default(tmp_path, monkeypatch):
    session = "2026-08-25"
    tiers = {"session_handoff_bundle": {}, "bundle_dir": tmp_path}
    seen = {}

    def fake_foreign_flow(root, runtime_root, s, **k):
        seen.update(k)
        return {"status": "UNAVAILABLE"}

    monkeypatch.setattr(cpc, "run_multi_session_signal_velocity_shadow", lambda root, s: {"status": "UNAVAILABLE"})
    monkeypatch.setattr(cpc, "run_current_foreign_flow_enrichment", fake_foreign_flow)
    monkeypatch.setattr(cpc, "run_flow_price_divergence_shadow", lambda *a, **k: {"status": "UNAVAILABLE"})

    cpc.run_post_handoff_observers(tmp_path, tmp_path / "runtime", session, tiers)
    assert seen["allow_network"] is False


def test_run_post_handoff_observers_forwards_live_foreign_flow_flag(tmp_path, monkeypatch):
    session = "2026-08-25"
    tiers = {"session_handoff_bundle": {}, "bundle_dir": tmp_path}
    seen = {}

    def fake_foreign_flow(root, runtime_root, s, **k):
        seen.update(k)
        return {"status": "UNAVAILABLE"}

    monkeypatch.setattr(cpc, "run_multi_session_signal_velocity_shadow", lambda root, s: {"status": "UNAVAILABLE"})
    monkeypatch.setattr(cpc, "run_current_foreign_flow_enrichment", fake_foreign_flow)
    monkeypatch.setattr(cpc, "run_flow_price_divergence_shadow", lambda *a, **k: {"status": "UNAVAILABLE"})

    cpc.run_post_handoff_observers(
        tmp_path, tmp_path / "runtime", session, tiers, enable_current_foreign_flow_live=True,
    )
    assert seen["allow_network"] is True


def _admit_everything(monkeypatch):
    """Resource admission is host-dependent (free RAM/disk); these tests exercise the wiring, not the host."""
    import stocklookup_core.acquisition.feedback_resource_guard as guard
    monkeypatch.setattr(guard, "admit", lambda policy, **k: {"admitted": True, "reason_code": None, "reasons": [], "available_physical_bytes": 1,
                                                              "available_commit_bytes": 1, "free_disk_bytes": 1})


def _completed_bounded(identity="prospective_decision_outcome_feedback:test", **extra):
    def fake_run_bounded(command, *, cwd, policy, result_path):
        output_path = Path(command[command.index("--output") + 1])
        assert Path(command[command.index("--result") + 1]) == Path(result_path)
        assert Path(result_path) != Path(command[command.index("--status") + 1])
        assert Path(command[command.index("--status") + 1]).name == output_path.name + ".status.json"
        return {"outcome": "COMPLETED", "reason_code": None, "returncode": 0, "wall_seconds": 1.5, "containment": "TEST",
                "reaped": True, "peak_process_bytes": 123, "stderr_tail": "",
                "child_result": {"status": "COMPLETED", "artifact_identity": identity, "outcome": "BUILT", "record_count": 3,
                                "relation": {"relation": "INCREMENTAL"}, "peak_memory_bytes": 99, **extra}}
    return fake_run_bounded


def test_complete_child_with_unconfirmed_reaping_is_fail_soft_unavailable(tmp_path, monkeypatch):
    import stocklookup_core.acquisition.feedback_resource_guard as guard
    _admit_everything(monkeypatch)
    runner = _completed_bounded()
    def unreaped(*args, **kwargs):
        return {**runner(*args, **kwargs), "reaped": False}
    monkeypatch.setattr(guard, "run_bounded", unreaped)
    result = cpc.run_bounded_prospective_feedback(tmp_path, "2026-10-05", output=tmp_path / "feedback.json", stage=cpc.FEEDBACK_STAGE_PRE_HANDOFF)
    assert result["status"] == "UNAVAILABLE" and result["reason_code"] == guard.CHILD_REAP_UNCONFIRMED


def test_run_post_handoff_prospective_outcome_feedback_writes_to_distinct_post_handoff_path(tmp_path, monkeypatch):
    import stocklookup_core.acquisition.feedback_resource_guard as guard
    session = "2026-08-25"
    seen = {}
    _admit_everything(monkeypatch)
    runner = _completed_bounded()

    def recording(command, **kwargs):
        seen["command"], seen["policy"] = command, kwargs["policy"]
        return runner(command, **kwargs)

    monkeypatch.setattr(guard, "run_bounded", recording)
    result = cpc.run_post_handoff_prospective_outcome_feedback(tmp_path, session, output_root=tmp_path)

    assert result["status"] == "COLLECTED"
    assert result["artifact_identity"] == "prospective_decision_outcome_feedback:test"
    assert result["stage"] == "POST_HANDOFF" and result["relation"] == "INCREMENTAL"
    expected_path = ("operations-review/prospective-decision-outcome-feedback-post-handoff-v1/"
                     f"{session}/prospective_decision_feedback_artifact.json")
    assert result["path"] == expected_path
    # Distinct from run_prospective_collection's own pre-handoff immutable artifact path --
    # this must never write to (or conflict with) that historical evidence.
    assert "prospective-decision-outcome-feedback-v1" not in expected_path
    # Bounded child contract: paths/identities only, one total deadline, no payload over IPC.
    assert "--result" in seen["command"] and seen["policy"].deadline_seconds > 0 and seen["policy"].memory_limit_bytes
    assert all(len(part) < 1024 for part in seen["command"])
    assert result["resource"]["child_peak_bytes"] == 99


def test_run_post_handoff_prospective_outcome_feedback_degrades_on_subprocess_failure(tmp_path, monkeypatch):
    import stocklookup_core.acquisition.feedback_resource_guard as guard

    _admit_everything(monkeypatch)
    monkeypatch.setattr(guard, "run_bounded", lambda *a, **k: {
        "outcome": "EXIT_NONZERO", "reason_code": guard.COMPUTATION_ERROR, "returncode": 30, "wall_seconds": 1.0, "containment": "TEST",
        "reaped": True, "peak_process_bytes": 1, "stderr_tail": "boom", "child_result": None})
    result = cpc.run_post_handoff_prospective_outcome_feedback(tmp_path, "2026-08-25")
    assert result["status"] == "UNAVAILABLE"
    assert "boom" in result["reason"] and result["reason_code"] == guard.COMPUTATION_ERROR
    assert result["interpretation"] == "RESOURCE_OR_DEFECT_STATUS_NOT_FEEDBACK_EVIDENCE"


def test_feedback_timeout_and_admission_refusal_are_resource_reasons_and_launch_no_unbounded_work(tmp_path, monkeypatch):
    import stocklookup_core.acquisition.feedback_resource_guard as guard

    launched = []
    _admit_everything(monkeypatch)
    monkeypatch.setattr(guard, "run_bounded", lambda *a, **k: launched.append(1) or {
        "outcome": "TIMEOUT", "reason_code": guard.RESOURCE_TIMEOUT, "returncode": -1, "wall_seconds": 9.0, "containment": "TEST",
        "reaped": True, "peak_process_bytes": 5, "stderr_tail": "", "child_result": None})
    timed_out = cpc.run_bounded_prospective_feedback(tmp_path, "2026-10-05", output=tmp_path / "f.json", stage=cpc.FEEDBACK_STAGE_PRE_HANDOFF)
    assert timed_out["status"] == "UNAVAILABLE" and timed_out["reason_code"] == guard.RESOURCE_TIMEOUT == "FEEDBACK_RESOURCE_TIMEOUT"
    assert timed_out["reason_code"] in guard.RESOURCE_REASONS and "artifact_identity" not in timed_out

    tight = guard.ResourcePolicy(deadline_seconds=5, memory_limit_bytes=1 << 30, min_available_physical_bytes=1 << 62,
                                 min_available_commit_bytes=0, min_free_disk_bytes=0)
    monkeypatch.undo()  # restore the real admission check and run_bounded for the refusal case
    monkeypatch.setattr(guard, "run_bounded", lambda *a, **k: launched.append(1) or {})
    launched.clear()
    refused = cpc.run_bounded_prospective_feedback(tmp_path, "2026-10-05", output=tmp_path / "g.json", stage=cpc.FEEDBACK_STAGE_POST_HANDOFF, policy=tight)
    assert refused["status"] == "UNAVAILABLE" and refused["reason_code"] == guard.RESOURCE_UNAVAILABLE == "FEEDBACK_RESOURCE_UNAVAILABLE"
    assert launched == [] and refused["admission"]["admitted"] is False


def test_pre_handoff_collection_keeps_only_a_compact_feedback_status_in_the_parent(tmp_path, monkeypatch):
    import stocklookup_core.acquisition.feedback_resource_guard as guard

    session = "2026-10-05"

    class Completed:
        returncode, stdout, stderr = 0, "", ""

    def fake_collection(cmd, **kwargs):
        snapshot = Path(cmd[cmd.index("--output") + 1])
        snapshot.parent.mkdir(parents=True, exist_ok=True)
        snapshot.write_text(json.dumps({"snapshot_id": "cohort:1"}), encoding="utf-8")
        return Completed()

    monkeypatch.setattr(cpc, "run_observed_subprocess", lambda cmd, **kwargs: fake_collection(cmd))
    _admit_everything(monkeypatch)
    monkeypatch.setattr(guard, "run_bounded", _completed_bounded())
    # PHASE0_STORAGE_SURVIVAL_20261205: superseded by the post-handoff run unless explicitly requested.
    monkeypatch.delenv("STOCKLOOKUP_PRE_HANDOFF_FEEDBACK", raising=False)
    default = cpc.run_prospective_collection(tmp_path, session)["decision_feedback"]
    assert default["status"] == "NOT_REQUESTED"
    assert default["reason_code"] == cpc.PRE_HANDOFF_FEEDBACK_SUPERSEDED
    monkeypatch.setenv("STOCKLOOKUP_PRE_HANDOFF_FEEDBACK", "1")
    collected = cpc.run_prospective_collection(tmp_path, session)
    feedback = collected["decision_feedback"]
    assert feedback["status"] == "COLLECTED" and feedback["artifact_identity"] == "prospective_decision_outcome_feedback:test"
    assert "artifact" not in feedback and "feedback_records" not in json.dumps(feedback)
    assert len(json.dumps(feedback)) < 8000



def test_both_feedback_stages_read_the_operation_evidence_root_not_the_code_checkout(tmp_path, monkeypatch):
    # DAILY_TPLUS_REAL_T0_CORPUS_INTEGRATION_AND_RECOVERY: from 2026-10-22 to 11-02 the child got
    # --root <code checkout>, found no sealed T0 and published empty feedback.
    import stocklookup_core.acquisition.feedback_resource_guard as guard

    code, evidence, session = tmp_path / "code", tmp_path / "retained-evidence", "2026-11-02"
    roots = []

    class Completed:
        returncode, stdout, stderr = 0, "", ""

    def fake_collection(cmd, **kwargs):
        snapshot = Path(cmd[cmd.index("--output") + 1])
        snapshot.parent.mkdir(parents=True, exist_ok=True)
        snapshot.write_text(json.dumps({"snapshot_id": "cohort:1"}), encoding="utf-8")
        return Completed()

    runner = _completed_bounded()

    def recording(command, **kwargs):
        roots.append((Path(command[command.index("--root") + 1]), Path(command[command.index("--output") + 1])))
        return runner(command, **kwargs)

    monkeypatch.setattr(cpc, "run_observed_subprocess", lambda cmd, **kwargs: fake_collection(cmd))
    _admit_everything(monkeypatch)
    monkeypatch.setattr(guard, "run_bounded", recording)
    monkeypatch.setenv("STOCKLOOKUP_PRE_HANDOFF_FEEDBACK", "1")  # opt-in pre-handoff stage (PHASE0)
    cpc.run_prospective_collection(code, session, output_root=evidence)
    cpc.run_post_handoff_prospective_outcome_feedback(code, session, output_root=evidence)
    assert [root for root, _ in roots] == [evidence, evidence]
    assert all(output.is_relative_to(evidence) for _, output in roots)
    # Without a separate output root the single root still serves both roles.
    roots.clear()
    cpc.run_post_handoff_prospective_outcome_feedback(code, session)
    assert roots[0][0] == code

# ---- _sealed_workspace_lineage / run_post_handoff_presentation_projection
# (CANONICAL_DAILY_OWNER_PUBLICATION_RESUME_AND_PRESENTATION_JOIN_V1): additive, presentation-
# only re-join of Workspace/Screener now that post-handoff Signal Velocity/Flow-Price exist for
# THIS session. Must never write to, or read a stale copy of, the sealed Producer operation
# directory. ----

INTEGRATED_TEST_IDENTITY = "integrated_investment_decision_product/v1:test"


def _integrated_delivery(session):
    return {"session": session, "artifact_identity": INTEGRATED_TEST_IDENTITY, "records": {}}


def _sealed_operation(tmp_path, session, *, artifact_identity="investment_decision_workspace_projection/v1:sealed",
                      opportunity="opp:1", decision="dec:1", integrated=INTEGRATED_TEST_IDENTITY):
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    operation_rel = f"operations-review/daily-research-session-operations-v1/{session}/op"
    (tmp_path / operation_rel).mkdir(parents=True)
    (run_dir / "run_manifest.json").write_text(json.dumps({
        "daily_session_operation": {"directory": operation_rel, "identity": "daily_research_session_operation:test"},
    }), encoding="utf-8")
    (tmp_path / operation_rel / "investment_decision_workspace_projection.json").write_text(json.dumps({
        "artifact_identity": artifact_identity,
        "source_artifacts": {"opportunity_context": opportunity, "security_decision_context": decision,
                             "integrated_investment_decision_product": integrated},
    }), encoding="utf-8")
    return run_dir


def test_sealed_workspace_lineage_resolves_via_run_manifest(tmp_path):
    session = "2026-08-25"
    run_dir = _sealed_operation(tmp_path, session)
    lineage = cpc._sealed_workspace_lineage(tmp_path, run_dir)
    assert lineage["artifact_identity"] == "investment_decision_workspace_projection/v1:sealed"
    assert lineage["source_artifacts"]["opportunity_context"] == "opp:1"


def test_sealed_workspace_lineage_none_when_run_manifest_missing(tmp_path):
    assert cpc._sealed_workspace_lineage(tmp_path, tmp_path / "nope") is None


def test_run_post_handoff_presentation_projection_writes_to_new_directory_never_sealed(tmp_path, monkeypatch):
    session = "2026-08-25"
    run_dir = _sealed_operation(tmp_path, session)
    sealed_path = tmp_path / f"operations-review/daily-research-session-operations-v1/{session}/op/investment_decision_workspace_projection.json"
    sealed_before = sealed_path.read_bytes()

    monkeypatch.setattr(dros, "load_registry", lambda root: {"fake": "registry"})
    monkeypatch.setattr(dros, "resolve_inputs", lambda root, s, registry: ({"fake": "inputs"}, {}))

    written = {}

    def fake_materialize(*, root, session, operation_dir, registry_inputs, requested_at, runtime_root_override,
                         integrated_investment_decision_product=None, evaluated_valuation=None):
        written["operation_dir"] = operation_dir
        operation_dir.mkdir(parents=True, exist_ok=True)
        (operation_dir / "investment_decision_workspace_projection.json").write_text(json.dumps({
            "artifact_identity": "investment_decision_workspace_projection/v1:new",
            "source_artifacts": {
                "opportunity_context": "opp:1", "security_decision_context": "dec:1",
                "integrated_investment_decision_product": INTEGRATED_TEST_IDENTITY,
                "signal_velocity": "multi_session_signal_velocity:x",
                "flow_price_divergence_shadow": "flow_price_divergence_shadow:y",
            },
        }), encoding="utf-8")
        return {
            "status": "MATERIALIZED", "session": session,
            "workspace": {"artifact_identity": "investment_decision_workspace_projection/v1:new"},
            "screener_master_projection": {"artifact_identity": "screener_master_projection/v1:new"},
        }

    monkeypatch.setattr(ccpp, "materialize_and_write_current_product_projections", fake_materialize)

    result = cpc.run_post_handoff_presentation_projection(
        tmp_path, tmp_path / "runtime", session, producer_run_dir=run_dir,
        integrated_investment_decision_product=_integrated_delivery(session),
    )

    assert result["status"] == "COLLECTED"
    assert result["lineage_status"] == "VERIFIED_AGAINST_SEALED_PRODUCER_WORKSPACE"
    assert result["workspace_artifact_identity"] == "investment_decision_workspace_projection/v1:new"
    assert result["sealed_producer_workspace_artifact_identity"] == "investment_decision_workspace_projection/v1:sealed"
    assert result["signal_velocity_source_identity"] == "multi_session_signal_velocity:x"
    assert result["flow_price_divergence_shadow_source_identity"] == "flow_price_divergence_shadow:y"
    assert written["operation_dir"] == tmp_path / "operations-review" / "post-handoff-presentation-projection-v1" / session
    assert sealed_path.read_bytes() == sealed_before


def test_run_post_handoff_presentation_projection_unavailable_on_lineage_divergence(tmp_path, monkeypatch):
    session = "2026-08-25"
    run_dir = _sealed_operation(tmp_path, session, opportunity="opp:1", decision="dec:1")

    monkeypatch.setattr(dros, "load_registry", lambda root: {})
    monkeypatch.setattr(dros, "resolve_inputs", lambda root, s, registry: ({}, {}))

    def fake_materialize(*, root, session, operation_dir, registry_inputs, requested_at, runtime_root_override,
                         integrated_investment_decision_product=None, evaluated_valuation=None):
        operation_dir.mkdir(parents=True, exist_ok=True)
        (operation_dir / "investment_decision_workspace_projection.json").write_text(json.dumps({
            "artifact_identity": "investment_decision_workspace_projection/v1:new",
            "source_artifacts": {"opportunity_context": "opp:DIFFERENT", "security_decision_context": "dec:1",
                                 "integrated_investment_decision_product": INTEGRATED_TEST_IDENTITY},
        }), encoding="utf-8")
        return {"status": "MATERIALIZED", "session": session, "workspace": {}, "screener_master_projection": {}}

    monkeypatch.setattr(ccpp, "materialize_and_write_current_product_projections", fake_materialize)

    result = cpc.run_post_handoff_presentation_projection(
        tmp_path, tmp_path / "runtime", session, producer_run_dir=run_dir,
        integrated_investment_decision_product=_integrated_delivery(session),
    )
    assert result["status"] == "UNAVAILABLE"
    assert "LINEAGE_DIVERGED" in result["reason"]


def test_run_post_handoff_presentation_projection_degrades_on_skipped_materialization(tmp_path, monkeypatch):
    session = "2026-08-25"
    monkeypatch.setattr(dros, "load_registry", lambda root: {})
    monkeypatch.setattr(dros, "resolve_inputs", lambda root, s, registry: ({}, {}))
    monkeypatch.setattr(ccpp, "materialize_and_write_current_product_projections",
                        lambda **k: {"status": "SKIPPED", "reason_code": "TEST_REASON"})
    result = cpc.run_post_handoff_presentation_projection(
        tmp_path, tmp_path / "runtime", session, integrated_investment_decision_product=_integrated_delivery(session),
    )
    assert result["status"] == "UNAVAILABLE"
    assert result["reason"] == "TEST_REASON"


def test_run_post_handoff_presentation_projection_degrades_on_exception(tmp_path, monkeypatch):
    def boom(root):
        raise RuntimeError("no registry")

    monkeypatch.setattr(dros, "load_registry", boom)
    result = cpc.run_post_handoff_presentation_projection(
        tmp_path, tmp_path / "runtime", "2026-08-25", integrated_investment_decision_product=_integrated_delivery("2026-08-25"),
    )
    assert result["status"] == "UNAVAILABLE"
    assert "no registry" in result["reason"]


def test_run_post_handoff_presentation_projection_without_producer_run_dir_skips_lineage_check(tmp_path, monkeypatch):
    session = "2026-08-25"
    monkeypatch.setattr(dros, "load_registry", lambda root: {})
    monkeypatch.setattr(dros, "resolve_inputs", lambda root, s, registry: ({}, {}))

    def fake_materialize(*, root, session, operation_dir, registry_inputs, requested_at, runtime_root_override,
                         integrated_investment_decision_product=None, evaluated_valuation=None):
        operation_dir.mkdir(parents=True, exist_ok=True)
        (operation_dir / "investment_decision_workspace_projection.json").write_text(json.dumps({
            "artifact_identity": "investment_decision_workspace_projection/v1:new", "source_artifacts": {},
        }), encoding="utf-8")
        return {"status": "MATERIALIZED", "session": session, "workspace": {}, "screener_master_projection": {}}

    monkeypatch.setattr(ccpp, "materialize_and_write_current_product_projections", fake_materialize)

    result = cpc.run_post_handoff_presentation_projection(
        tmp_path, tmp_path / "runtime", session, producer_run_dir=None,
        integrated_investment_decision_product=_integrated_delivery(session),
    )
    assert result["status"] == "COLLECTED"
    assert result["lineage_status"] == "UNVERIFIED"


def test_run_post_handoff_presentation_projection_requires_the_same_session_integrated_decision(tmp_path, monkeypatch):
    # CURRENT_DECISION_SURFACE_CONVERGENCE_V1: no retained/supplied Integrated Decision means no
    # presentation re-join at all -- never a Workspace without its action-decision authority.
    session = "2026-08-25"
    monkeypatch.setattr(ccpp, "materialize_and_write_current_product_projections",
                        lambda **k: pytest.fail("must not materialize without the Integrated Decision"))
    result = cpc.run_post_handoff_presentation_projection(tmp_path, tmp_path / "runtime", session)
    assert result == {"status": "UNAVAILABLE", "session": session,
                      "reason": "PRESENTATION_PROJECTION_INTEGRATED_DECISION_UNAVAILABLE"}
    stale = cpc.run_post_handoff_presentation_projection(
        tmp_path, tmp_path / "runtime", session, integrated_investment_decision_product=_integrated_delivery("2026-08-22"),
    )
    assert stale["reason"] == "PRESENTATION_PROJECTION_INTEGRATED_DECISION_UNAVAILABLE"


def test_run_post_handoff_presentation_projection_diverged_integrated_identity_is_unavailable(tmp_path, monkeypatch):
    session = "2026-08-25"
    run_dir = _sealed_operation(tmp_path, session)
    monkeypatch.setattr(dros, "load_registry", lambda root: {})
    monkeypatch.setattr(dros, "resolve_inputs", lambda root, s, registry: ({}, {}))

    def fake_materialize(*, operation_dir, **kwargs):
        operation_dir.mkdir(parents=True, exist_ok=True)
        (operation_dir / "investment_decision_workspace_projection.json").write_text(json.dumps({
            "artifact_identity": "investment_decision_workspace_projection/v1:new",
            "source_artifacts": {"opportunity_context": "opp:1", "security_decision_context": "dec:1",
                                 "integrated_investment_decision_product": "integrated_investment_decision_product/v1:OTHER"},
        }), encoding="utf-8")
        return {"status": "MATERIALIZED", "session": session, "workspace": {}, "screener_master_projection": {}}

    monkeypatch.setattr(ccpp, "materialize_and_write_current_product_projections", fake_materialize)
    result = cpc.run_post_handoff_presentation_projection(
        tmp_path, tmp_path / "runtime", session, producer_run_dir=run_dir,
        integrated_investment_decision_product=_integrated_delivery(session),
    )
    assert result["status"] == "UNAVAILABLE"
    assert "LINEAGE_DIVERGED" in result["reason"]


def test_corporate_rollforward_runs_once_after_snapshot_before_materialization(tmp_path, monkeypatch):
    import stocklookup_core.decision.corporate_currency_rollforward as corporate
    session = "2026-10-01"
    paths = level2.session_artifact_paths(tmp_path, session)
    order = []
    def ensure(*args, **kwargs):
        order.append("snapshot")
        return _write_snapshot(paths, session, requested_at="2026-10-01T19:05:00+07:00", exact=500, total=1000)
    result = corporate.CorporateCurrencyRollforwardResult(b'{"refresh_action":"REFRESH_FAILED_NO_USABLE_CURRENT_CONTEXT"}', None, None)
    def refresh(*args, **kwargs):
        assert kwargs["target_market_session"] == session
        assert kwargs["observed_at"].date().isoformat() == "2026-10-02"
        order.append("corporate")
        return result
    def materialize(*args, **kwargs):
        order.append("level2")
    def triage(*args, **kwargs):
        _write_triage(paths, session)
        return {"built": True}
    monkeypatch.setattr(level2, "ensure_exact_session_snapshot", ensure)
    monkeypatch.setattr(level2, "materialize_independent_components", materialize)
    monkeypatch.setattr(level2, "maybe_build_triage_dependent", triage)
    monkeypatch.setattr(corporate, "rollforward", refresh)
    acquired = cpc.acquire_and_materialize(tmp_path, session, tmp_path / "runtime", now=datetime(2026,10,2,12,tzinfo=VN_TZ), enable_corporate_currency_rollforward=True)
    assert order == ["snapshot", "corporate", "level2"]
    assert acquired["corporate_currency_rollforward"] is result
    assert acquired["triage_status"]["status"] == level2.EXACT_SESSION_CLEAN


@pytest.mark.parametrize("observed,eligible", [
    ("2026-10-01T15:00:00+07:00", True),
    ("2026-10-01T15:00:00.000001+07:00", False),
])
def test_new_daily_binds_exact_current_context_only_before_decision_cutoff(tmp_path, monkeypatch, observed, eligible):
    import stocklookup_core.decision.corporate_currency_rollforward as corporate
    import stocklookup_core.evidence.official_corporate_event_incremental_acquisition as incremental
    session = "2026-10-01"
    paths = level2.session_artifact_paths(tmp_path, session)
    context = incremental._self_verified({"research_session": session,
        "all_current_universe_event_records": [{"official_observed_at": observed}]}, "current_official_event_context")
    result = corporate.CorporateCurrencyRollforwardResult(
        json.dumps({"acquired_at": "2026-10-01T14:00:00+07:00"}).encode(),
        json.dumps(context).encode(), None)
    monkeypatch.setattr(corporate, "rollforward", lambda *_a, **_k: result)
    monkeypatch.setattr(level2, "ensure_exact_session_snapshot", lambda *_a, **_k:
        _write_snapshot(paths, session, requested_at="2026-10-01T19:05:00+07:00", exact=500, total=1000))
    monkeypatch.setattr(level2, "materialize_independent_components", lambda *_a, **_k: None)
    def triage(*_a, **_k):
        _write_triage(paths, session)
        return {"built": True}
    monkeypatch.setattr(level2, "maybe_build_triage_dependent", triage)
    acquired = cpc.acquire_and_materialize(tmp_path, session, tmp_path / "runtime",
        now=datetime(2026, 10, 1, 19, 5, tzinfo=VN_TZ), enable_corporate_currency_rollforward=True)
    selection = acquired["corporate_frozen_inputs"].get("event_context")
    assert bool(selection) is eligible
    assert acquired["corporate_currency_rollforward"].receipt().get("frozen_market_context") == selection
    assert acquired["corporate_currency_rollforward"].current_context() == context
    if eligible:
        assert json.loads((tmp_path / selection["path"]).read_bytes()) == context


def test_current_post_handoff_brief_consumes_overlay_without_rewriting_frozen_brief(tmp_path, monkeypatch):
    import stocklookup_core.decision.canonical_current_product_projections as ccpp
    import stocklookup_core.decision.daily_research_session_operations as operations
    import stocklookup_core.decision.daily_integrated_decision_brief as brief_module
    import stocklookup_core.evidence.official_corporate_event_incremental_acquisition as incremental
    import stocklookup_core.decision.corporate_currency_rollforward as corporate
    session = "2026-10-01"
    sealed = tmp_path / "sealed"
    sealed.mkdir()
    brief = {"contract_version": brief_module.CONTRACT_VERSION, "session": session,
             "research_action_posture": "WAIT"}
    brief.update(brief_module.content_identity(brief))
    source = sealed / "daily_integrated_decision_brief_artifact.json"
    source.write_text(json.dumps(brief), encoding="utf-8")
    before = source.read_bytes()
    sources = {"opportunity_context": "opp:1", "security_decision_context": "decision:1",
               "integrated_investment_decision_product": "integrated:1"}
    monkeypatch.setattr(cpc, "_sealed_workspace_lineage", lambda *_: {
        "operation_dir": sealed, "artifact_identity": "workspace:frozen", "source_artifacts": sources})
    monkeypatch.setattr(operations, "load_registry", lambda *_: {})
    monkeypatch.setattr(operations, "resolve_inputs", lambda *_: ({}, {}))
    overlay = incremental._self_verified({"receipt": {"target_market_session": session,
        "acquisition_civil_date": "2026-10-02"}, "non_voting": True,
        "historical_use_allowed": False}, "current_corporate_knowledge_overlay")
    def materialize(**kwargs):
        assert kwargs["current_corporate_knowledge_overlay"] is overlay
        product = {"contract_version": "investment_decision_workspace_projection/v1",
                   "as_of_session": session, "source_artifacts": sources, "cards": {}}
        projected = corporate.current_product_projection(product, overlay)
        out = kwargs["operation_dir"]
        out.mkdir(parents=True)
        (out / "investment_decision_workspace_projection.json").write_text(json.dumps(projected), encoding="utf-8")
        return {"status": "MATERIALIZED", "workspace": projected}
    monkeypatch.setattr(ccpp, "materialize_and_write_current_product_projections", materialize)
    result = cpc.run_post_handoff_presentation_projection(tmp_path, tmp_path / "runtime", session,
        producer_run_dir=tmp_path / "producer", integrated_investment_decision_product={"session": session},
        current_corporate_knowledge_overlay=overlay)
    assert result["status"] == "COLLECTED"
    current = json.loads((tmp_path / result["current_knowledge_brief"]["path"]).read_bytes())
    assert current["current_corporate_knowledge_overlay"] == overlay
    assert current["research_action_posture"] == "WAIT"
    assert current["frozen_market_session_product_identity"] == brief["artifact_identity"]
    assert source.read_bytes() == before
    assert "current-corporate-product-projection-v1/2026-10-02" in result["current_knowledge_brief"]["path"]


def test_knowledge_overlay_has_separate_namespace_and_preserves_market_packet(tmp_path):
    import stocklookup_core.decision.corporate_currency_rollforward as corporate
    session = "2026-10-01"
    packet = tmp_path / "frozen-packet.json"
    packet.write_bytes(b'{"research_action_posture":"WAIT","identity":"original"}')
    before = packet.read_bytes()
    receipt = {"acquisition_civil_date": "2026-10-02", "target_market_session": session,
               "refresh_action": "REUSED_CURRENT_SUCCESS", "historical_use_allowed": False}
    result = corporate.CorporateCurrencyRollforwardResult(json.dumps(receipt).encode(), b'{"artifact_identity":"selected"}', None)
    enriched = cpc.build_enrichment_components(tmp_path, session, artifact_root=tmp_path,
                                              output_root=tmp_path, corporate_currency_rollforward=result)
    overlay = enriched["current_corporate_knowledge_overlay"]
    assert overlay["status"] == "AVAILABLE"
    assert "current-corporate-knowledge-overlay-v1/2026-10-02" in overlay["path"].as_posix()
    assert overlay["artifact"]["non_voting"] is True
    assert overlay["artifact"]["historical_use_allowed"] is False
    assert overlay["artifact"]["official_event_context"]["artifact_identity"] == "selected"
    assert packet.read_bytes() == before



def test_enrichment_task_callbacks_do_not_promote_missing_components(tmp_path):
    import canonical_post_close_pipeline as pipeline
    baseline = pipeline.build_enrichment_components(tmp_path, "2026-01-02", artifact_root=tmp_path, output_root=tmp_path)
    events = []
    observed = pipeline.build_enrichment_components(tmp_path, "2026-01-02", artifact_root=tmp_path, output_root=tmp_path, progress_callback=events.append)
    assert observed == baseline
    assert [e["status"] for e in events] == ["BEGIN", "END"] * 4
    assert all("task_label" in e and "component_outcome" in e for e in events)
    def broken(_): raise ValueError("telemetry")
    assert pipeline.build_enrichment_components(tmp_path, "2026-01-02", artifact_root=tmp_path, output_root=tmp_path, progress_callback=broken) == baseline
