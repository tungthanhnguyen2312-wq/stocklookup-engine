"""Split code/evidence roots: session outputs are sealed under the governed retained root.

2026-10-19 (first T: Daily): the Producer sealed its run under retained evidence and the
runtime release, Dashboard companions and publisher pointer still searched the checkout only.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

import stocklookup_core.decision.canonical_dashboard_runtime_release as release
import stocklookup_core.decision.dashboard_release_publisher as publisher
from stocklookup_core.decision import dashboard_session_companions as companions
from stocklookup_core.evidence import evidence_roots

SESSION = "2026-10-19"


@pytest.fixture
def split(tmp_path, monkeypatch):
    from stocklookup_core.evidence import runtime_paths
    producer, retained = tmp_path / "producer", tmp_path / "retained"
    producer.mkdir()
    retained.mkdir()
    monkeypatch.delenv(evidence_roots.RETAINED_EVIDENCE_ROOT_ENV, raising=False)
    monkeypatch.setenv(evidence_roots.OPERATION_OUTPUT_ROOT_ENV, str(retained))
    monkeypatch.setattr(runtime_paths, "workspace_profile", lambda **_k: None)
    return producer, retained


def _run(root: Path, run: str = "abc") -> Path:
    path = root / "operations-review/daily-producer-runs-v1" / SESSION / run / "run_manifest.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"target_market_session": SESSION, "run_identity": "daily_producer_run:" + run}), encoding="utf-8")
    return path


def test_resolve_existing_evidence_file_reads_the_retained_copy(split):
    producer, retained = split
    relative = Path("operations-review/p3f9b-market-wide-exact-session-scaleout-20261020/p3f9b_mva_exact_session_snapshot.json")
    (retained / relative).parent.mkdir(parents=True)
    (retained / relative).write_text("{}", encoding="utf-8")
    checkout_path = producer / relative
    assert evidence_roots.resolve_existing_evidence_file(producer, checkout_path) == (retained / relative).resolve()
    assert evidence_roots.resolve_existing_evidence_file(producer, relative) == (retained / relative).resolve()


def test_resolve_existing_evidence_file_prefers_the_checkout_copy(split):
    producer, retained = split
    relative = Path("operations-review/same.json")
    for base, text in ((producer, "checkout"), (retained, "retained")):
        (base / relative).parent.mkdir(parents=True, exist_ok=True)
        (base / relative).write_text(text, encoding="utf-8")
    resolved = evidence_roots.resolve_existing_evidence_file(producer, producer / relative)
    assert resolved == (producer / relative).resolve()
    assert resolved.read_text(encoding="utf-8") == "checkout"


def test_resolve_existing_evidence_file_keeps_a_missing_checkout_path(split):
    producer, _retained = split
    relative = Path("operations-review/absent.json")
    assert evidence_roots.resolve_existing_evidence_file(producer, producer / relative) == (producer / relative).resolve()


def test_resolve_existing_evidence_file_keeps_an_absolute_hit(split):
    _producer, retained = split
    path = retained / "operations-review/already-absolute.json"
    path.parent.mkdir(parents=True)
    path.write_text("{}", encoding="utf-8")
    assert evidence_roots.resolve_existing_evidence_file(split[0], path) == path.resolve()


def test_governed_roots_order_and_dedupe(split, monkeypatch):
    producer, retained = split
    monkeypatch.setenv(evidence_roots.RETAINED_EVIDENCE_ROOT_ENV, str(retained))
    assert evidence_roots.governed_evidence_roots(producer) == [producer.resolve(), retained.resolve()]


def test_single_root_is_unchanged(tmp_path, monkeypatch):
    from stocklookup_core.evidence import runtime_paths
    monkeypatch.delenv(evidence_roots.OPERATION_OUTPUT_ROOT_ENV, raising=False)
    monkeypatch.delenv(evidence_roots.RETAINED_EVIDENCE_ROOT_ENV, raising=False)
    monkeypatch.setattr(runtime_paths, "workspace_profile", lambda **_k: None)
    assert evidence_roots.governed_evidence_roots(tmp_path) == [tmp_path.resolve()]


def test_core_resolver_does_not_consult_the_root_profile_module(tmp_path, monkeypatch):
    monkeypatch.delenv(evidence_roots.OPERATION_OUTPUT_ROOT_ENV, raising=False)
    monkeypatch.delenv(evidence_roots.RETAINED_EVIDENCE_ROOT_ENV, raising=False)
    # Layering: only the bound environment adds roots (runtime_paths.workspace_environment).
    assert "runtime_paths" not in Path(evidence_roots.__file__).read_text(encoding="utf-8").split('"""', 2)[2]
    assert evidence_roots.governed_evidence_roots(tmp_path) == [tmp_path.resolve()]


def test_runtime_release_finds_producer_run_under_retained_root(split, monkeypatch):
    producer, retained = split
    _run(retained)
    monkeypatch.setattr(release, "_load", lambda p: json.loads(Path(p).read_text(encoding="utf-8")) if Path(p).is_file() else {})
    with pytest.raises(release.CanonicalRuntimeReleaseError, match="DAILY_PRODUCER_LINEAGE_MISMATCH"):
        # Located (count=1); the empty fixture then fails the lineage check, not MISSING.
        release._producer_run(producer, SESSION, {k: (Path("x"), {"artifact_identity": k}) for k in
                                                  ("descriptive", "screening", "tactical", "triage")},
                              run_identity="daily_producer_run:abc")


def test_runtime_release_runs_in_both_roots_stay_ambiguous(split):
    producer, retained = split
    _run(retained, "abc")
    _run(producer, "def")
    with pytest.raises(release.CanonicalRuntimeReleaseError, match="count=2"):
        release._producer_run(producer, SESSION, {})


def test_public_lineage_path_outside_checkout_uses_governed_root(split):
    producer, retained = split
    inside = producer / "operations-review/a.json"
    outside = retained / "operations-review/b.json"
    assert release._public_lineage_path_fields(producer, inside) == {"path": "operations-review/a.json"}
    assert release._public_lineage_path_fields(producer, outside) == {
        "path": "operations-review/b.json",
        "path_root": release.GOVERNED_EVIDENCE_PATH_ROOT,
    }


def test_governed_lineage_hash_selects_correct_root_when_relative_paths_collide(split):
    producer, retained = split
    relative = Path("operations-review/shared/source.json")
    checkout_path, retained_path = producer / relative, retained / relative
    checkout_path.parent.mkdir(parents=True)
    retained_path.parent.mkdir(parents=True)
    checkout_path.write_text(json.dumps({"artifact_identity": "wrong", "as_of_session": SESSION}), encoding="utf-8")
    retained_payload = {"artifact_identity": "screener:exact", "as_of_session": SESSION}
    retained_path.write_text(json.dumps(retained_payload), encoding="utf-8")

    release._verify_declared_physical_artifact(
        producer, producer / "runtime",
        {
            "path": relative.as_posix(),
            "path_root": release.GOVERNED_EVIDENCE_PATH_ROOT,
            "sha256": release._sha256(retained_path),
            "artifact_identity": retained_payload["artifact_identity"],
        },
        "SCREENER", identity_key="artifact_identity", release_session=SESSION,
    )


def test_companions_find_producer_run_under_retained_root(split):
    producer, retained = split
    _run(retained)
    path, data = companions._unique_producer_run(producer, SESSION, run_identity="daily_producer_run:abc")
    assert path.is_relative_to(retained) and data["run_identity"] == "daily_producer_run:abc"
    assert companions._rel(producer, path) == (
        "operations-review/daily-producer-runs-v1/2026-10-19/abc/run_manifest.json"
    )


def test_publisher_pointer_resolves_under_retained_root(split, monkeypatch):
    producer, retained = split
    monkeypatch.setattr(publisher, "PRODUCER_ROOT", producer)
    operation = retained / "operations-review/daily-research-session-operations-v1" / SESSION / "op"
    operation.mkdir(parents=True)
    runs = retained / "operations-review/daily-producer-runs-v1"
    (runs / SESSION / "abc").mkdir(parents=True)
    (runs / SESSION / "abc" / "run_manifest.json").write_text(json.dumps(
        {"daily_session_operation": {"directory": str(operation)}}), encoding="utf-8")
    (runs / "LATEST_COMPLETED_RUN.json").write_text(json.dumps(
        {"session": SESSION, "run_identity": "daily_producer_run:abc", "relative_directory": f"{SESSION}/abc"}), encoding="utf-8")
    assert publisher._current_producer_run_identity(SESSION, operation) == "daily_producer_run:abc"
    with pytest.raises(publisher.DashboardReleaseError, match="LINEAGE_MISMATCH"):
        publisher._current_producer_run_identity(SESSION, retained)


def test_publisher_single_root_relative_directory_still_matches(tmp_path, monkeypatch):
    from stocklookup_core.evidence import runtime_paths
    monkeypatch.delenv(evidence_roots.OPERATION_OUTPUT_ROOT_ENV, raising=False)
    monkeypatch.delenv(evidence_roots.RETAINED_EVIDENCE_ROOT_ENV, raising=False)
    monkeypatch.setattr(runtime_paths, "workspace_profile", lambda **_k: None)
    monkeypatch.setattr(publisher, "PRODUCER_ROOT", tmp_path)
    rel = f"operations-review/daily-research-session-operations-v1/{SESSION}/op"
    (tmp_path / rel).mkdir(parents=True)
    runs = tmp_path / "operations-review/daily-producer-runs-v1"
    (runs / SESSION / "abc").mkdir(parents=True)
    (runs / SESSION / "abc" / "run_manifest.json").write_text(json.dumps(
        {"daily_session_operation": {"directory": rel}}), encoding="utf-8")
    (runs / "LATEST_COMPLETED_RUN.json").write_text(json.dumps(
        {"session": SESSION, "run_identity": "daily_producer_run:abc", "relative_directory": f"{SESSION}/abc"}), encoding="utf-8")
    assert publisher._current_producer_run_identity(SESSION, tmp_path / rel) == "daily_producer_run:abc"


def test_presentation_attestation_is_read_from_the_operation_output_root(split):
    import stocklookup_core.decision.post_handoff_presentation_attestation as attestation
    producer, retained = split
    path = attestation.attestation_path(retained, SESSION)
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"session": SESSION, "contract_version": "x"}), encoding="utf-8")
    assert attestation.read_attestation(producer, SESSION) == {"session": SESSION, "contract_version": "x"}


def test_presentation_attestation_single_root_unchanged(tmp_path, monkeypatch):
    import stocklookup_core.decision.post_handoff_presentation_attestation as attestation
    monkeypatch.delenv(evidence_roots.OPERATION_OUTPUT_ROOT_ENV, raising=False)
    monkeypatch.delenv(evidence_roots.RETAINED_EVIDENCE_ROOT_ENV, raising=False)
    assert attestation.read_attestation(tmp_path, SESSION) is None


def test_integrated_decision_candidates_cover_the_retained_root_in_order(split):
    from stocklookup_core.portfolio import portfolio_aware_decision as pad
    producer, retained = split
    candidates = pad.operation_bound_integrated_decision_candidates(producer, SESSION)
    assert candidates[:2] == [
        producer.resolve() / "operations-review/canonical-post-close-v1" / SESSION / "enrichment/integrated_investment_decision_product.json",
        producer.resolve() / "operations-review/integrated-investment-decision-product-v1-20261019/integrated_investment_decision_product_artifact.json",
    ]
    assert candidates[2].is_relative_to(retained.resolve()) and len(candidates) == 4


def test_current_product_supplementary_axes_resolve_from_retained_root(split):
    import stocklookup_core.decision.canonical_current_product_projections as projections
    producer, retained = split
    rel = Path("operations-review/financial-analysis-product-v2-20261019/financial_analysis_product_artifact.json")
    (retained / rel).parent.mkdir(parents=True)
    (retained / rel).write_text(json.dumps({"financial_analysis_product": {
        "contract_version": "financial_analysis_product_integration/v1"}}), encoding="utf-8")
    resolved = projections.resolve_supplementary_inputs(producer, SESSION)
    assert resolved["financial_analysis_product_v2"] is not None
    assert projections._financial_analysis_product_context(resolved) is not None
    assert resolved["tactical_boundaries"] is None  # absent everywhere: still a legitimate None


def test_current_product_supplementary_checkout_copy_wins(split):
    import stocklookup_core.decision.canonical_current_product_projections as projections
    producer, retained = split
    rel = Path("operations-review/current-market-sector-leadership-context-v1-20261019/current_market_sector_leadership_context_artifact.json")
    for base, marker in ((producer, "checkout"), (retained, "retained")):
        (base / rel).parent.mkdir(parents=True)
        (base / rel).write_text(json.dumps({"marker": marker}), encoding="utf-8")
    assert projections.resolve_supplementary_inputs(producer, SESSION)["leadership"] == {"marker": "checkout"}


def _all_supplementary_relatives():
    import stocklookup_core.decision.canonical_current_product_projections as projections
    compact = SESSION.replace("-", "")
    rows = [("supplementary", name, Path("operations-review") / d.format(session=compact) / f)
            for name, (d, f) in projections.SUPPLEMENTARY_INPUT_TEMPLATES.items()]
    rows += [("velocity_flow", name, Path("operations-review") / d / SESSION / f)
             for name, (d, f) in projections.VELOCITY_FLOW_PRICE_INPUT_PATHS.items()]
    return rows


@pytest.mark.parametrize("kind,name,relative", _all_supplementary_relatives(), ids=lambda v: str(v))
def test_every_current_product_axis_resolves_when_only_the_retained_root_has_it(split, kind, name, relative):
    # Guard against the 2026-10-19 mass degradation: an axis sealed only under the governed
    # operation-output root must never silently resolve to None (every card UNAVAILABLE).
    import stocklookup_core.decision.canonical_current_product_projections as projections
    producer, retained = split
    (retained / relative).parent.mkdir(parents=True, exist_ok=True)
    (retained / relative).write_text(json.dumps({"axis": name}), encoding="utf-8")
    resolver = (projections.resolve_supplementary_inputs if kind == "supplementary"
                else projections.resolve_velocity_and_flow_price_inputs)
    assert resolver(producer, SESSION)[name] == {"axis": name}


def test_velocity_discovery_reads_handoffs_and_operations_from_retained_root(split):
    import stocklookup_core.research.multi_session_signal_velocity as velocity
    producer, retained = split
    handoff = Path("operations-review/canonical-post-close-v1") / SESSION / "session_handoff_bundle.json"
    (retained / handoff).parent.mkdir(parents=True)
    (retained / handoff).write_text("{}", encoding="utf-8")
    assert velocity._evidence(producer, handoff) == retained.resolve() / handoff
    op = retained / "operations-review/daily-research-session-operations-v1" / SESSION / "abc" / "run_manifest.json"
    op.parent.mkdir(parents=True)
    op.write_text(json.dumps({"operation_identity": "op:1", "market_session": SESSION,
                              "generation_context": "DAILY_PRODUCER_RETAINED_COMPLETED_SESSION"}), encoding="utf-8")
    assert velocity._operation(producer, SESSION, "op:1") == {"path": str(op.resolve())}
    assert velocity._operation(producer, SESSION, "op:other") is None
