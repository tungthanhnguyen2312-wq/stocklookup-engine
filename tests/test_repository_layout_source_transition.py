"""Repository layout source transition: import-retarget only, versioned, no receipt adoption."""
from _capacity_receipt_chain import copy_pinned  # noqa: E402
import ast
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

import pytest

from tools.verify_retention_reader_transition import (
    evf_registry_prior_manifest_bytes, issuer_registry_coverage_prior_manifest_bytes,
    LAYOUT_BASE, LAYOUT_MANIFEST, LAYOUT_SOURCES, historical_bytes, layout_source_receipt_admissible,
    layout_transition_identity, VALUATION_B_PDF_RUNTIME_MANIFEST, _valuation_b_pdf_runtime_prior_bytes,
    _source_bytes_before_valuation_b_pdf_runtime,
    CAPACITY_SOURCE, CAPACITY_ARCHIVE, CAPACITY_MANIFEST, _capacity_prior_bytes, _launcher_prior_bytes, LAUNCHER_MANIFEST, LAUNCHER_SOURCES,
)

ROOT = Path(__file__).resolve().parents[1]


def _lf(data: bytes) -> bytes:
    return data.replace(b"\r\n", b"\n")


def _base(relative: str) -> bytes:
    return _lf(subprocess.check_output(["git", "show", f"{LAYOUT_BASE}:{relative}"], cwd=ROOT))


FROZEN_PINS = "tests/fixtures/e2e3_frozen_sources.json"
ROLLBACK_SOURCE = "tools/release_orchestrator.py"


def _historical_manifest_bytes(relative: str) -> bytes:
    current = _lf((ROOT / relative).read_bytes())
    if relative != FROZEN_PINS:
        return current
    # Verify and peel EVF before the earlier issuer-registry pin addition (fail-closed).
    current = evf_registry_prior_manifest_bytes(ROOT, relative, current)
    # The earlier issuer-registry coverage lane added exactly one pin.
    current = issuer_registry_coverage_prior_manifest_bytes(ROOT, relative, current)
    # The later reviewed rollback amendment is outside the layout cohort.
    # Reconstruct the historical manifest using only its exactly pinned change.
    assert ROLLBACK_SOURCE not in LAYOUT_SOURCES
    amendments = json.loads((ROOT / "tests/fixtures/frozen_source_reviewed_amendments.json").read_bytes())
    pin = amendments["amendments"][ROLLBACK_SOURCE]
    from _capacity_receipt_chain import peel_standard_source  # import-only standard successors peel first
    source = peel_standard_source(ROOT, ROLLBACK_SOURCE, _lf((ROOT / ROLLBACK_SOURCE).read_bytes()))
    assert hashlib.sha256(source).hexdigest() == pin["sha256_lf"]
    marker = f'"{ROLLBACK_SOURCE}": "{pin["sha256_lf"]}"'.encode()
    original = f'"{ROLLBACK_SOURCE}": "{pin["base_sha256_lf"]}"'.encode()
    assert current.count(marker) == 1
    return current.replace(marker, original)


class _Imports(ast.NodeTransformer):
    """Replace every import with a placeholder and record the names it binds."""

    def __init__(self):
        self.bound = []

    def _record(self, node):
        for alias in node.names:
            plain = alias.name.split(".")[0] if isinstance(node, ast.Import) else alias.name
            self.bound.append(alias.asname or plain)
        return ast.copy_location(ast.Pass(), node)

    visit_Import = visit_ImportFrom = _record


def _without_imports(source: bytes):
    visitor = _Imports()
    tree = visitor.visit(ast.parse(source.decode("utf-8-sig")))
    return ast.dump(tree, include_attributes=False), visitor.bound


def test_transition_binds_base_archive_live_bytes_and_unchanged_historical_pins():
    identity = layout_transition_identity(ROOT)
    spec = json.loads((ROOT / LAYOUT_MANIFEST).read_bytes())
    base_pins = json.loads(_base("tests/fixtures/e2e3_frozen_sources.json"))["source_sha256_lf"]
    pins = json.loads((ROOT / "tests/fixtures/e2e3_frozen_sources.json").read_bytes())["source_sha256_lf"]
    assert json.loads(_historical_manifest_bytes(FROZEN_PINS))["source_sha256_lf"] == base_pins
    assert identity["historical_receipt_adoption"] is False and identity["release_authority"] == "NOT_GRANTED"
    for relative, governing in LAYOUT_SOURCES.items():
        row = identity["sources"][relative]
        archive = _lf((ROOT / spec["sources"][relative]["archive"]).read_bytes())
        assert archive == _base(relative)
        # The archived base bytes reproduce the digest the governing transition declared at the base.
        assert json.loads(_base(governing))["sources"][relative]["active_sha256_lf"] == row["prior_sha256_lf"]
        assert hashlib.sha256(_lf((ROOT / relative).read_bytes())).hexdigest() == row["active_sha256_lf"]
        assert hashlib.sha256(historical_bytes(ROOT, relative)).hexdigest() == pins[relative] == row["historical_pin_sha256_lf"]
        assert len({row["historical_pin_sha256_lf"], row["prior_sha256_lf"], row["active_sha256_lf"]}) == 3


def test_only_import_lines_change_and_every_bound_name_is_preserved():
    for relative in LAYOUT_SOURCES:
        base_body, base_names = _without_imports(_base(relative))
        live = _lf((ROOT / relative).read_bytes())
        # Preserve this historical import-only proof at its exact boundary.
        # The capacity successor is separately constrained to _run_daily below.
        from tools.verify_retention_reader_transition import _resident_prior_bytes
        prior_live = _valuation_b_pdf_runtime_prior_bytes(ROOT, relative, live)
        layout_live = _capacity_prior_bytes(ROOT, relative, _resident_prior_bytes(ROOT, relative, prior_live))
        live_body, live_names = _without_imports(layout_live)
        assert base_body == live_body, relative
        assert base_names == live_names, relative


def test_superseded_and_original_receipts_never_prove_the_live_source():
    identity = layout_transition_identity(ROOT)
    for relative, row in identity["sources"].items():
        assert layout_source_receipt_admissible(ROOT, relative, row["active_sha256_lf"])
        assert not layout_source_receipt_admissible(ROOT, relative, row["prior_sha256_lf"])
        assert not layout_source_receipt_admissible(ROOT, relative, row["historical_pin_sha256_lf"])


def _copy_boundary(tmp_path: Path) -> None:
    spec = json.loads((ROOT / LAYOUT_MANIFEST).read_bytes())
    paths = {LAYOUT_MANIFEST, "tests/fixtures/e2e3_frozen_sources.json", *LAYOUT_SOURCES, *LAYOUT_SOURCES.values(),
             "tests/fixtures/retention_reader_transition_v2.json", CAPACITY_MANIFEST, CAPACITY_ARCHIVE, LAUNCHER_MANIFEST,
             "tests/fixtures/owner_daily_iid_runtime_memory_source_transition_v1.json",
             "tests/fixtures/tplus_real_t0_corpus_source_transition_v1.json",
             "tests/fixtures/tplus_real_t0_corpus_v1_sources/canonical_post_close_pipeline.py.txt",
             "tests/fixtures/storage_reuse_d4a_source_transition_v1.json",
             "tests/fixtures/storage_reuse_d4a_sources/canonical_post_close_pipeline.py.txt",
             "tests/fixtures/storage_reuse_d4a_canonical_source_transition_v1.json",
             "tests/fixtures/storage_reuse_d4a_canonical_sources/canonical_daily_operation.py.txt",
             "tests/fixtures/registry_migration_v1/run_owner_daily_source_transition_v1.json",
             "tests/fixtures/registry_migration_v1/run_owner_daily.py.txt",
             "tests/fixtures/ndjson_subtree_codec_launcher_source_transition_v1.json",
             "tests/fixtures/ndjson_subtree_codec_launcher_sources/tools/run_owner_daily.py.txt",
             "tests/fixtures/tplus_retry_integrity_source_transition_v1.json",
             "tests/fixtures/tplus_retry_integrity_v1_sources/canonical_post_close_pipeline.py.txt",
             VALUATION_B_PDF_RUNTIME_MANIFEST,
             "tests/fixtures/valuation_b_pdf_runtime_v1_sources/canonical_post_close_pipeline.py.txt",
             "tests/fixtures/external_research_store_source_transition_v1.json",
             *(str(p.relative_to(ROOT)).replace("\\", "/")
               for p in (ROOT / "tests/fixtures/external_research_store_v1_sources").iterdir()),
             "tests/fixtures/vowner_d3_wiring_source_transition_v1.json",
             *(str(p.relative_to(ROOT)).replace("\\", "/")
               for p in (ROOT / "tests/fixtures/vowner_d3_wiring_v1_sources").iterdir()),
             *("tests/fixtures/owner_daily_launcher_v1_sources/" + p + ".txt" for p in LAUNCHER_SOURCES),
             *("tests/fixtures/owner_daily_iid_runtime_memory_v1_sources/" + p + ".txt"
               for p in ("tools/run_owner_daily.py", "canonical_post_close_pipeline.py",
                         "stocklookup_core/decision/integrated_investment_decision_product.py"))}
    for relative, row in spec["sources"].items():
        paths.add(row["archive"])
        for manifest in set(LAYOUT_SOURCES.values()):
            governing = json.loads((ROOT / manifest).read_bytes())
            if relative in governing["sources"]:
                paths.add(governing["sources"][relative]["archive"])
    capture = "tests/fixtures/owner_daily_capture_only_source_transition_v1.json"
    paths.update({capture, json.loads((ROOT / capture).read_bytes())["archive"]})
    pending_commit = "tests/fixtures/owner_daily_pending_commit_source_transition_v1.json"
    paths.update({pending_commit, json.loads((ROOT / pending_commit).read_bytes())["archive"]})
    publication = "tests/fixtures/owner_daily_publication_conclusion_source_transition_v1.json"
    paths.update({publication, json.loads((ROOT / publication).read_bytes())["archive"]})
    core_ai = "tests/fixtures/owner_daily_core_ai_fast_path_source_transition_v1.json"
    paths.update({core_ai, json.loads((ROOT / core_ai).read_bytes())["archive"]})
    from tools.verify_retention_reader_transition import TACTICAL_SHADOW_MANIFEST, TACTICAL_SHADOW_SOURCES
    paths.add(TACTICAL_SHADOW_MANIFEST)
    paths.update(TACTICAL_SHADOW_MANIFEST.removesuffix(".json") + "_sources/" + p + ".txt"
                 for p in TACTICAL_SHADOW_SOURCES)
    multi_freeze = "tests/fixtures/owner_daily_multi_freeze_source_transition_v1.json"
    paths.update({multi_freeze, json.loads((ROOT / multi_freeze).read_bytes())["archive"]})
    tplus = "tests/fixtures/tplus_resumable_feedback_source_transition_v1.json"
    paths.add(tplus)
    paths.update(row["archive"] for row in json.loads((ROOT / tplus).read_bytes())["sources"].values())
    daily = "tests/fixtures/tplus_daily_incremental_source_transition_v1.json"
    paths.add(daily)
    paths.update(row["archive"] for row in json.loads((ROOT / daily).read_bytes())["sources"].values())
    resident = "tests/fixtures/owner_daily_resident_iid_source_transition_v1.json"
    paths.add(resident)
    paths.update(row["archive"] for row in json.loads((ROOT / resident).read_bytes())["sources"].values())
    immediate = "tests/fixtures/daily_immediate_resource_source_transition_v1.json"
    paths.add(immediate)
    paths.update(row["archive"] for row in json.loads((ROOT / immediate).read_bytes())["sources"].values())
    sparse = "tests/fixtures/phase0b_sparse_iid_source_transition_v1.json"
    publication = "tests/fixtures/phase0c_feedback_publication_source_transition_v1.json"
    paths.add(publication)
    paths.update(json.loads((ROOT / publication).read_bytes())["sources"])
    paths.update(row["archive"] for row in json.loads((ROOT / publication).read_bytes())["sources"].values())
    paths.add(sparse)
    paths.update(json.loads((ROOT / sparse).read_bytes())["sources"])
    paths.update(row["archive"] for row in json.loads((ROOT / sparse).read_bytes())["sources"].values())
    phase0_storage = "tests/fixtures/phase0_storage_survival_source_transition_v1.json"
    paths.add(phase0_storage)
    paths.update(row["archive"] for row in json.loads((ROOT / phase0_storage).read_bytes())["sources"].values())
    p0_handoff = "tests/fixtures/p0_handoff_capacity_source_transition_v1.json"
    paths.add(p0_handoff)
    paths.update(row["archive"] for row in json.loads((ROOT / p0_handoff).read_bytes())["sources"].values())
    brief_inputs = "tests/fixtures/owner_daily_brief_inputs_source_transition_v1.json"
    paths.add(brief_inputs)
    paths.update(row["archive"] for row in json.loads((ROOT / brief_inputs).read_bytes())["sources"].values())
    evaluated = "tests/fixtures/owner_daily_evaluated_input_source_transition_v1.json"
    paths.add(evaluated)
    paths.update(row["archive"] for row in json.loads((ROOT / evaluated).read_bytes())["sources"].values())
    post_producer = "tests/fixtures/owner_daily_post_producer_source_transition_v1.json"
    paths.add(post_producer)
    paths.update(row["archive"] for row in json.loads((ROOT / post_producer).read_bytes())["sources"].values())
    velocity = "tests/fixtures/velocity_projection_and_producer_timing_v1"
    paths.add(velocity + ".json")
    paths.update(velocity + "_sources/" + path + ".txt"
                 for path in json.loads((ROOT / (velocity + ".json")).read_bytes())["sources"])
    from tools.verify_retention_reader_transition import (
        OBSERVER_RESIDENT_RELEASE_ARCHIVE, OBSERVER_RESIDENT_RELEASE_MANIFEST,
    )
    paths.update({OBSERVER_RESIDENT_RELEASE_MANIFEST, OBSERVER_RESIDENT_RELEASE_ARCHIVE})
    from _capacity_receipt_chain import standard_successor_files
    paths.update(standard_successor_files(ROOT))
    for relative in paths:
        target = tmp_path / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        copy_pinned(ROOT / relative, target)


def test_tampered_live_source_fails_the_binding(tmp_path):
    _copy_boundary(tmp_path)
    assert layout_transition_identity(tmp_path)["sources"]
    target = tmp_path / "canonical_post_close_pipeline.py"
    target.write_bytes(target.read_bytes() + b"\n# tamper\n")
    with pytest.raises(ValueError, match="BINDING_INVALID"):
        layout_transition_identity(tmp_path)


def test_an_extra_source_is_outside_the_transition_scope(tmp_path):
    _copy_boundary(tmp_path)
    manifest = tmp_path / LAYOUT_MANIFEST
    spec = json.loads(manifest.read_bytes())
    spec["sources"]["runtime_paths.py"] = spec["sources"]["stocklookup.py"]
    manifest.write_text(json.dumps(spec), encoding="utf-8")
    with pytest.raises(ValueError, match="SCOPE_INVALID"):
        layout_transition_identity(tmp_path)


def test_a_governing_manifest_that_still_declares_the_base_digest_is_refused(tmp_path):
    _copy_boundary(tmp_path)
    governing = tmp_path / LAYOUT_SOURCES["tools/run_owner_daily.py"]
    spec = json.loads(governing.read_bytes())
    layout = json.loads((tmp_path / LAYOUT_MANIFEST).read_bytes())
    spec["sources"]["tools/run_owner_daily.py"]["active_sha256_lf"] = layout["sources"]["tools/run_owner_daily.py"]["prior_sha256_lf"]
    governing.write_text(json.dumps(spec), encoding="utf-8")
    with pytest.raises(ValueError, match="BINDING_INVALID"):
        layout_transition_identity(tmp_path)


def test_capacity_changes_only_child_launch_control_and_preserves_all_historical_manifests():
    prior = _lf((ROOT / CAPACITY_ARCHIVE).read_bytes())
    base = "c19f72d794dccdeb34ecfe23a40e9ad7dbeef676"
    assert prior == _lf(subprocess.check_output(["git", "show", f"{base}:{CAPACITY_SOURCE}"], cwd=ROOT))
    before = ast.parse(prior.decode())
    after = ast.parse(_launcher_prior_bytes(ROOT, CAPACITY_SOURCE, _source_bytes_before_valuation_b_pdf_runtime(ROOT, CAPACITY_SOURCE)).decode())
    def without_launch(tree):
        tree.body = [node for node in tree.body if not (isinstance(node, ast.FunctionDef) and node.name == "_run_daily")]
        return ast.dump(tree, include_attributes=False)
    assert without_launch(before) == without_launch(after)
    for relative in {LAYOUT_MANIFEST, *LAYOUT_SOURCES.values(), "tests/fixtures/e2e3_frozen_sources.json"}:
        assert _historical_manifest_bytes(relative) == _lf(subprocess.check_output([
            "git", "show", f"{base}:{relative}"], cwd=ROOT))


def test_launcher_successor_preserves_every_workflow_body_and_historical_boundary():
    spec = json.loads((ROOT / LAUNCHER_MANIFEST).read_bytes())
    class StripImports(ast.NodeTransformer):
        def visit_Import(self, node):
            return None
        visit_ImportFrom = visit_Import
    additions = {"materialize_release_ready_runtime", "materialize_canonical_trusted_subset", "__getattr__",
                 "supervised_main", "validate_relaunch_request", "write_relaunch_failure"}
    def body(source):
        tree = ast.parse(source)
        tree.body = [n for n in tree.body if not (
            isinstance(n, ast.FunctionDef) and n.name in additions | {"relaunch_on_advanced_code", "_resolve_intended_session"}
            or isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id in {"RELAUNCH_PATH_ENV", "RELAUNCH_EXIT"} for t in n.targets)
            or isinstance(n, ast.If) and isinstance(n.test, ast.Compare) and isinstance(n.test.left, ast.Name) and n.test.left.id == "__name__")]
        return ast.dump(StripImports().visit(tree), include_attributes=False)
    for relative, row in spec["sources"].items():
        archived = _lf((ROOT / row["archive"]).read_bytes())
        base = _lf(subprocess.check_output(["git", "show", f"{spec['base_commit']}:{relative}"], cwd=ROOT))
        assert archived == base
        live = _source_bytes_before_valuation_b_pdf_runtime(ROOT, relative)
        assert _launcher_prior_bytes(ROOT, relative, live) == base
        if relative == CAPACITY_SOURCE:
            pre_corrective = _lf((ROOT / "tests/fixtures/owner_daily_iid_runtime_memory_v1_sources/tools/run_owner_daily.py.txt").read_bytes())
            assert body(base) == body(pre_corrective)
        else:
            assert ast.dump(ast.parse(live.replace(b"owner_daily.supervised_main(", b"owner_daily.main("))) == ast.dump(ast.parse(base))
    historical = {LAYOUT_MANIFEST, CAPACITY_MANIFEST, CAPACITY_ARCHIVE, *LAYOUT_SOURCES.values(),
                  "tests/fixtures/e2e3_frozen_sources.json"}
    for relative in historical:
        assert _historical_manifest_bytes(relative) == _lf(subprocess.check_output([
            "git", "show", f"{spec['base_commit']}:{relative}"], cwd=ROOT))


@pytest.mark.parametrize("tamper", ["live", "archive", "scope"])
def test_launcher_successor_rejects_tampering(tmp_path, tamper):
    _copy_boundary(tmp_path)
    source = tmp_path / CAPACITY_SOURCE
    source.write_bytes(_source_bytes_before_valuation_b_pdf_runtime(ROOT, CAPACITY_SOURCE))
    if tamper == "live":
        source.write_bytes(source.read_bytes() + b"# tamper\n")
    elif tamper == "archive":
        (tmp_path / ("tests/fixtures/owner_daily_launcher_v1_sources/" + CAPACITY_SOURCE + ".txt")).write_bytes(b"tamper")
    else:
        manifest = tmp_path / LAUNCHER_MANIFEST
        spec = json.loads(manifest.read_bytes())
        spec["sources"]["runtime_paths.py"] = spec["sources"][CAPACITY_SOURCE]
        manifest.write_text(json.dumps(spec))
    with pytest.raises(ValueError, match="(?:LAUNCHER|IID_RUNTIME_MEMORY|CAPTURE_WRITER|MULTI_FREEZE|PENDING_COMMIT|PUBLICATION_CONCLUSION|CORE_AI_FAST_PATH|TACTICAL_SHADOW)_SOURCE_TRANSITION"):
        _capacity_prior_bytes(tmp_path, CAPACITY_SOURCE, _lf(source.read_bytes()))


@pytest.mark.parametrize('tamper', ['live', 'archive', 'scope'])
def test_pending_daily_commit_successor_refuses_tampering(tmp_path, tamper):
    from tools.verify_retention_reader_transition import _pending_commit_prior_bytes
    manifest = 'tests/fixtures/owner_daily_pending_commit_source_transition_v1.json'
    spec = json.loads((ROOT / manifest).read_bytes())
    for relative in (manifest, 'tools/run_owner_daily.py', spec['archive']):
        target = tmp_path / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        copy_pinned(ROOT / relative, target)
    source = tmp_path / 'tools/run_owner_daily.py'
    live = _source_bytes_before_valuation_b_pdf_runtime(ROOT, 'tools/run_owner_daily.py')
    from tools.verify_retention_reader_transition import _core_ai_fast_path_prior_bytes, _publication_conclusion_prior_bytes
    publication = 'tests/fixtures/owner_daily_publication_conclusion_source_transition_v1.json'
    publication_spec = json.loads((ROOT / publication).read_bytes())
    core_ai = 'tests/fixtures/owner_daily_core_ai_fast_path_source_transition_v1.json'
    for relative in (publication, publication_spec['archive'], core_ai, json.loads((ROOT / core_ai).read_bytes())['archive']):
        target = tmp_path / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        copy_pinned(ROOT / relative, target)
    from tools.verify_retention_reader_transition import _tactical_shadow_prior_bytes
    live = _tactical_shadow_prior_bytes(ROOT, 'tools/run_owner_daily.py', live)
    live = _core_ai_fast_path_prior_bytes(tmp_path, 'tools/run_owner_daily.py', live)
    live = _publication_conclusion_prior_bytes(tmp_path, 'tools/run_owner_daily.py', live)
    assert _pending_commit_prior_bytes(tmp_path, 'tools/run_owner_daily.py', live) == (ROOT / spec['archive']).read_bytes().replace(b'\r\n', b'\n')
    if tamper == 'live':
        live += b'# tamper\n'
    elif tamper == 'archive':
        (tmp_path / spec['archive']).write_bytes(b'tamper')
    else:
        spec['scope'] = 'unbounded'
        (tmp_path / manifest).write_text(json.dumps(spec))
    with pytest.raises(ValueError, match='PENDING_COMMIT_SOURCE_TRANSITION_'):
        _pending_commit_prior_bytes(tmp_path, 'tools/run_owner_daily.py', live)


# OWNER_DAILY_CORE_AI_FAST_PATH: the workflow-mode successor is bound to its exact prior bytes,
# and everything that launches, guards or retains Canonical Daily is the same code as before.
CORE_AI_MANIFEST = 'tests/fixtures/owner_daily_core_ai_fast_path_source_transition_v1.json'
CORE_AI_UNCHANGED_BODIES = (
    'bind_active_workspace', 'preflight_repository', 'preflight_dashboard_repository',
    'preflight_consumer_repository', 'verify_daily_completion', 'commit_daily_state',
    'verify_dashboard_session', 'publish_dashboard_release', '_require_host_ready', '_run_daily',
    'resolve_m1_handoff_authority', 'verify_retained_daily_brief_for_handoff', 'publish_ai_handoff',
    'materialize_action_center', 'open_action_center_view', '_resolve_intended_session',
    '_auto_resumable_session', '_t0_snapshot_attestation', '_verify_dashboard_published',
    '_verify_ai_handoff_published', '_verify_action_center_ready', 'validate_result_path',
    'relaunch_on_advanced_code', 'supervised_main', 'validate_relaunch_request',
)


def _function_bodies(source: bytes) -> dict:
    import ast
    tree = ast.parse(source.decode('utf-8'))
    return {node.name: ast.dump(node, include_attributes=False)
            for node in tree.body if isinstance(node, (ast.FunctionDef, ast.ClassDef))}


def test_core_ai_successor_leaves_daily_launch_guard_and_retention_bodies_unchanged():
    spec = json.loads((ROOT / CORE_AI_MANIFEST).read_bytes())
    prior = _function_bodies((ROOT / spec['archive']).read_bytes().replace(b'\r\n', b'\n'))
    from tools.verify_retention_reader_transition import _tactical_shadow_prior_bytes
    live = _function_bodies(_tactical_shadow_prior_bytes(ROOT, 'tools/run_owner_daily.py',
        _source_bytes_before_valuation_b_pdf_runtime(ROOT, 'tools/run_owner_daily.py')))
    assert set(CORE_AI_UNCHANGED_BODIES) <= set(prior)
    assert {name: live[name] for name in CORE_AI_UNCHANGED_BODIES} == {name: prior[name] for name in CORE_AI_UNCHANGED_BODIES}
    # Only the Owner orchestration and its argument parser changed; nothing was removed.
    assert {name for name in prior if live.get(name) != prior[name]} == {'run_workflow', 'main'}
    assert set(live) - set(prior) == {'_dashboard_not_requested', '_require_remote_handoff_attestation', '_workflow_completion'}


@pytest.mark.parametrize('tamper', ['live', 'archive', 'scope'])
def test_core_ai_successor_refuses_tampering(tmp_path, tamper):
    from tools.verify_retention_reader_transition import _core_ai_fast_path_prior_bytes
    spec = json.loads((ROOT / CORE_AI_MANIFEST).read_bytes())
    for relative in (CORE_AI_MANIFEST, spec['archive']):
        target = tmp_path / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        copy_pinned(ROOT / relative, target)
    from tools.verify_retention_reader_transition import _tactical_shadow_prior_bytes
    live = _tactical_shadow_prior_bytes(ROOT, 'tools/run_owner_daily.py',
        _source_bytes_before_valuation_b_pdf_runtime(ROOT, 'tools/run_owner_daily.py'))
    assert _core_ai_fast_path_prior_bytes(tmp_path, 'tools/run_owner_daily.py', live) == (
        ROOT / spec['archive']).read_bytes().replace(b'\r\n', b'\n')
    assert _core_ai_fast_path_prior_bytes(tmp_path, 'stocklookup.py', b'other') == b'other'
    if tamper == 'live':
        live += b'# tamper\n'
    elif tamper == 'archive':
        (tmp_path / spec['archive']).write_bytes(b'tamper')
    else:
        spec['scope'] = 'unbounded'
        (tmp_path / CORE_AI_MANIFEST).write_text(json.dumps(spec))
    with pytest.raises(ValueError, match='CORE_AI_FAST_PATH_SOURCE_TRANSITION_'):
        _core_ai_fast_path_prior_bytes(tmp_path, 'tools/run_owner_daily.py', live)
