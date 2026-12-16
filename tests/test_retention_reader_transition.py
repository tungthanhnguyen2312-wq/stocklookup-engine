from _capacity_receipt_chain import copy_pinned, pinned_bytes  # noqa: E402
import hashlib
import json
from pathlib import Path
import shutil
import types
import _historical_names as historical_names
import builtins
import importlib
import ast

import pytest
import stocklookup_core.evidence.prospective_decision_retention as retention
import stocklookup_core.decision.prospective_feedback_streaming as streaming
from tools import qualify_e4_infrastructure as e4
from tools.verify_retention_reader_transition import historical_bytes, legacy_source_identity, active_reader_identity, ARCHIVE, MANIFEST
from test_prospective_t0_reuse_lineage import reuse, inventory

ROOT = Path(__file__).resolve().parents[1]


def test_b_transition_peels_before_parent_and_truthfulness_and_preserves_e4():
    from tools import verify_retention_reader_transition as verifier
    spec = json.loads((ROOT / verifier.DUAL_READER_TTM_VALUATION_B_TRANSITION_MANIFEST).read_bytes())
    for relative, row in spec["sources"].items():
        live = verifier._source_bytes_before_earnings_quality(ROOT, relative)
        prior = (ROOT / row["archive"]).read_bytes().replace(b"\r\n", b"\n")
        assert verifier._dual_reader_ttm_valuation_b_prior_bytes(ROOT, relative, live) == prior
        assert verifier._dual_reader_ttm_valuation_b_prior_bytes(ROOT, relative, prior) == prior
        assert verifier._parent_pe_prior_bytes(ROOT, relative, live) == verifier._parent_pe_prior_bytes(ROOT, relative, prior)
        assert verifier._valuation_truthfulness_prior_bytes(ROOT, relative, live) == verifier._valuation_truthfulness_prior_bytes(ROOT, relative, prior)
    digest = "dc3befaed8cd461bcd083104b35f6cc210c3e6b383beecf4672550415533d1d7"
    d3_rights = json.loads((ROOT / verifier.D3_PROVIDER_RIGHTS_MANIFEST).read_bytes())
    assert spec["e4_v2_code_digest"] == digest == d3_rights["previous_e4_v2_digest"]
    pe = json.loads((ROOT / verifier.PE_UNBLOCK_PROVIDER_TTM_MANIFEST).read_bytes())
    assert pe["previous_e4_v2_digest"] == d3_rights["active_e4_v2_digest"]
    # Later E4-changing successors chain from the P/E unblock digest (Phase 0-B sparse IID is the newest).
    sparse = json.loads((ROOT / verifier.PHASE0B_SPARSE_IID_MANIFEST).read_bytes())
    assert sparse["previous_e4_v2_digest"] == pe["active_e4_v2_digest"]
    publication = json.loads((ROOT / "tests/fixtures/phase0c_feedback_publication_source_transition_v1.json").read_bytes())
    assert publication["previous_e4_v2_digest"] == sparse["active_e4_v2_digest"]
    structure_setup = json.loads((ROOT / "tests/fixtures/l8_structure_setup_e4_source_transition_v1.json").read_bytes())
    lean_daily = json.loads((ROOT / "tests/fixtures/lean_daily_phase2b_source_transition_v1.json").read_bytes())
    assert lean_daily["previous_e4_v2_digest"] == structure_setup["active_e4_v2_digest"]
    assert structure_setup["previous_e4_v2_digest"] == publication["active_e4_v2_digest"]
    # Live E4 inputs may differ only by later standard successors; peeled, they are the chain head.
    from tools.verify_retention_reader_transition import _e4_tail_digest
    assert _e4_tail_digest(ROOT, "v2") == lean_daily["active_e4_v2_digest"]
    publication = json.loads((ROOT / "tests/fixtures/phase0c_feedback_publication_source_transition_v1.json").read_bytes())
    assert publication["previous_e4_v2_digest"] == sparse["active_e4_v2_digest"]
    assert verifier.active_thesis_evidence_identity(ROOT)["active_e4_v2_digest"] == e4.source_identity(ROOT, version="v2")["code_digest"]


@pytest.mark.parametrize("tamper", ["archive", "scope", "prior", "active"])
def test_b_transition_temp_root_copies_all_new_inputs_and_refuses_tampering(tmp_path, tamper):
    from tools import verify_retention_reader_transition as verifier
    manifest = verifier.DUAL_READER_TTM_VALUATION_B_TRANSITION_MANIFEST
    spec = json.loads((ROOT / manifest).read_bytes())
    relative = verifier.DUAL_READER_TTM_VALUATION_B_SOURCES[0]
    row = spec["sources"][relative]
    for path in (manifest, *(r["archive"] for r in spec["sources"].values())):
        target = tmp_path / path
        target.parent.mkdir(parents=True, exist_ok=True)
        copy_pinned(ROOT / path, target)
    active = verifier._source_bytes_before_earnings_quality(ROOT, relative)
    (tmp_path / relative).write_bytes(active)
    if tamper == "archive": (tmp_path / row["archive"]).write_bytes(b"tampered")
    elif tamper == "scope": spec["scope"] = "EXPANDED"
    elif tamper == "prior": row["prior_sha256_lf"] = "0" * 64
    else:
        assert verifier._dual_reader_ttm_valuation_b_prior_bytes(tmp_path, relative, active + b"# tamper") == active + b"# tamper"
        return  # Downstream historical binding rejects the unpeeled bytes.
    (tmp_path / manifest).write_text(json.dumps(spec), encoding="utf-8")
    with pytest.raises(ValueError, match="DUAL_READER_TTM_VALUATION_B_SOURCE_TRANSITION"):
        verifier._dual_reader_ttm_valuation_b_prior_bytes(tmp_path, relative, active)


def test_original_closed_domains_recomputed_and_new_execution_is_separate():
    assert legacy_source_identity(ROOT, version="v1")["code_digest"] == "fa79baadcca197493b9ca70067fbd153f5e8bb7f50dfb6dbc6da53f253483d46"
    assert legacy_source_identity(ROOT, version="v2")["code_digest"] == "07c2a363df0e91a1dee230f0316a081249b247f7aa74bd67e04e45b1d1886567"
    new = active_reader_identity(ROOT)
    assert new["reader_version"] == retention.LINEAGE_READER_VERSION
    assert new["execution_code_digest"] == streaming.code_digest() == e4.source_identity(ROOT, version="v1")["code_digest"]
    assert new["execution_code_digest"] != legacy_source_identity(ROOT, version="v1")["code_digest"]
    assert not new["legacy_receipt_adoption"]


@pytest.mark.parametrize("target", [ARCHIVE, "prospective_decision_retention.py", MANIFEST])
def test_tampered_boundary_fails_closed(tmp_path, target):
    for relative in (ARCHIVE, "prospective_decision_retention.py", MANIFEST, "tests/fixtures/e2e3_frozen_sources.json"):
        p = tmp_path / relative; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(pinned_bytes(ROOT / relative))
    p = tmp_path / target
    if target == MANIFEST:
        value = json.loads(p.read_bytes()); value["legacy_sha256_lf"] = "0" * 64; p.write_text(json.dumps(value))
    else: p.write_bytes(p.read_bytes() + b"\n# tamper\n")
    with pytest.raises(ValueError, match="VERSION_BOUNDARY"):
        historical_bytes(tmp_path, "prospective_decision_retention.py")


def test_original_reader_remains_executable_and_excludes_only_new_reuse_route(reuse):
    old = types.ModuleType("frozen_retention_reader")
    historical_names.execute_source(historical_bytes(ROOT, "prospective_decision_retention.py"), ARCHIVE, old)
    result = old.discover_snapshots(reuse["root"])
    reasons = result["inventory"][0]["proof_reason_codes"]
    assert "HANDOFF_OPERATION_IDENTITY_MISMATCH" in reasons
    assert "HANDOFF_SOURCE_DECISION_IDENTITY_MISMATCH" in reasons
    assert not result["genuine_snapshots"]
    assert inventory(reuse)["genuine_snapshots"]


def test_old_verifier_cache_is_not_adopted(reuse):
    root = reuse["root"] / "cache"
    handle = streaming.load_snapshot_handle(reuse["path"], root)
    raw = handle.raw_sha256
    p = streaming._receipt_path(root, raw)
    value = json.loads(p.read_bytes())
    old = hashlib.sha256()
    for name in ("prospective_decision_retention", "bounded_artifact_stream", "prospective_feedback_streaming"):
        old.update(hashlib.sha256(historical_bytes(ROOT, name + ".py")).digest())
    assert value["code_digest"] == streaming._verification_code_digest() != old.hexdigest()
    value.update(code_digest=old.hexdigest(), valid=False)
    p.write_text(json.dumps(value), encoding="utf-8")
    metrics = {}
    assert streaming.load_snapshot_handle(reuse["path"], root, metrics).valid
    assert metrics["t0_receipt_misses"] == 1
    assert json.loads(p.read_bytes())["code_digest"] == streaming._verification_code_digest()


def test_actual_historical_verifier_rejects_new_receipt_and_reverse(reuse):
    # Exec the historical bytes of the stream and of every E4 V1 source whose historical
    # bytes differ from active source (the archived reader and any storage-prior source),
    # so the isolated stream is the original verifier, not active code with one swap.
    historical, modules, packages = {}, {}, {}
    for _, relative in e4.V1_SOURCES:
        content = historical_bytes(ROOT, relative)
        if relative == "prospective_feedback_streaming.py" or not (ROOT / relative).exists() or content != (ROOT / relative).read_bytes().replace(b"\r\n", b"\n"):
            historical[relative[:-3].replace("/", ".")] = (relative, content)
    assert "prospective_decision_retention" in historical
    # The exact isolated V1 sources take priority over scoped fallback to
    # relocated owners for all other imports.
    original_import = builtins.__import__
    def load(name):
        if name not in modules:
            relative, content = historical[name]
            path = reuse["root"] / "historical-sources" / relative
            path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(content)
            module = modules[name] = types.ModuleType("isolated_historical_" + name)
            module.__file__ = str(path)
            historical_names.execute_source(content, str(path), module, base_import=old_import,
                                            isolated_names=historical)
            if "import_module" in module.__dict__:
                module.import_module = lambda n: load(n) if n in historical else importlib.import_module(n)
        return modules[name]
    def old_import(name, globals=None, locals=None, fromlist=(), level=0):
        if level == 0 and name in historical:
            module = load(name)
            if fromlist or "." not in name:
                return module
            # Python's plain dotted import returns the root package. Keep an
            # isolated package tree rather than mutating real imported packages.
            parts = name.split(".")
            for index in range(1, len(parts)):
                prefix = ".".join(parts[:index])
                package = packages.setdefault(prefix, types.ModuleType("isolated_" + prefix))
                child = module if index == len(parts) - 1 else packages.setdefault(
                    ".".join(parts[:index + 1]), types.ModuleType("isolated_" + ".".join(parts[:index + 1])))
                setattr(package, parts[index], child)
            return packages[parts[0]]
        return original_import(name, globals, locals, fromlist, level)
    old_stream = load("prospective_feedback_streaming")
    assert old_stream.retention is modules["prospective_decision_retention"]
    assert old_stream.code_digest() == legacy_source_identity(ROOT, version="v1")["code_digest"]
    cache = reuse["root"] / "bidirectional-cache"
    streaming.load_snapshot_handle(reuse["path"], cache)
    metrics = {}
    assert old_stream.load_snapshot_handle(reuse["path"], cache, metrics).valid
    assert metrics["t0_receipt_misses"] == 1
    metrics = {}
    assert streaming.load_snapshot_handle(reuse["path"], cache, metrics).valid
    assert metrics["t0_receipt_misses"] == 1


def test_snapshot_validator_writer_and_identity_algorithms_are_verbatim():
    from tools.migrate_root_imports import migrate_source
    # Only the reviewed imports may differ inside these original algorithms.
    original = historical_bytes(ROOT, "prospective_decision_retention.py").decode("utf-8")
    old = ast.parse(migrate_source(original, {
        "bounded_artifact_stream": "stocklookup_core.evidence.bounded_artifact_stream",
        "owner_daily_progress": "stocklookup_core.acquisition.owner_daily_progress",
        "prospective_market_snapshot_contract": "stocklookup_core.evidence.prospective_market_snapshot_contract",
        "retained_evidence_catalog": "stocklookup_core.evidence.retained_evidence_catalog",
    }))
    new = ast.parse(Path(retention.__file__).read_text(encoding="utf-8"))
    functions = lambda tree: {node.name: ast.dump(node, include_attributes=False) for node in tree.body if isinstance(node, ast.FunctionDef)}
    before, after = functions(old), functions(new)
    for name in ("validate_snapshot", "build_snapshot", "write_immutable_snapshot", "_identity", "_hash"):
        assert before[name] == after[name], name


def test_feedback_sources_keep_labels_resolve_live_owners_and_invalidate_reuse(monkeypatch):
    from stocklookup_core.evidence import source_verifier
    from stocklookup_core.decision import daily_session_level2_package

    assert daily_session_level2_package.ROOT_DEFAULT == ROOT
    identity = e4.source_identity(ROOT, version="v1")
    assert list(identity["sources"]) == [label for label, _ in e4.V1_SOURCES]
    assert streaming.code_digest() == identity["code_digest"]
    real_read = Path.read_bytes
    for name in source_verifier.FEEDBACK_MODULES:
        path = Path(importlib.import_module(name).__file__).resolve()
        label = name.rsplit(".", 1)[1]
        assert identity["sources"][label]["path"] == path.relative_to(ROOT).as_posix()
        with monkeypatch.context() as patch:
            def mutated(file):
                return real_read(file) + (b"# altered" if file == path else b"")
            patch.setattr(Path, "read_bytes", mutated)
            changed = streaming.code_digest()
            assert changed != identity["code_digest"]
            assert changed == e4.source_identity(ROOT, version="v1")["code_digest"]


@pytest.mark.parametrize("pretty", [False, True])
def test_shared_stream_encoder_matches_predecessor_bytes(pretty):
    from stocklookup_core.evidence import bounded_artifact_stream as stream
    from _capacity_receipt_chain import pinned_bytes

    source = pinned_bytes(ROOT / "prospective_decision_retention.py")
    previous = historical_names.execute_source(source.decode("utf-8"), "<pre-B3>")
    assert retention._json_bytes is stream.json_bytes
    for data in ({"records": {"z": ["Đồng", None, 7], "a": True}},
                 {"records": [{"k": "a" * 65537}, {}]}, ["x", 1, 3.5]):
        assert list(stream.json_bytes(data, pretty=pretty)) == list(previous._json_bytes(data, pretty=pretty))
