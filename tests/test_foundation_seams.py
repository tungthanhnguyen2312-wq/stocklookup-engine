"""Frozen baseline behavior, policy ownership and lightweight foundation boundaries."""
import ast
import hashlib
import importlib
import json
from pathlib import Path
import subprocess
import sys

import pytest

from _historical_names import execute_source
from tools.verify_retention_reader_transition import evf_registry_prior_manifest_bytes

from stocklookup_core.evidence import session_registry as registry
from stocklookup_core.evidence import temporal_freshness as temporal
from stocklookup_core.financial import period_freshness as financial
from stocklookup_core.valuation import freshness as valuation
from stocklookup_core.decision import opportunity_axis_freshness as legacy

ROOT = Path(__file__).resolve().parents[1]
CASES = json.loads((ROOT / "tests/fixtures/e2e3_freshness_baseline.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["name"])
def test_freshness_matches_immutable_e1_behavior(case):
    """Expected envelopes/errors were captured by executing E1, not the new code."""
    function = getattr(legacy, case["name"])
    try:
        value = function(**case["kwargs"])
        if case["name"] == "completed_quarter_lag":
            assert isinstance(value, tuple)
        outcome = {"value": value}
    except Exception as error:
        outcome = {"error_type": type(error).__name__, "error": str(error)}
    # JSON evidence encodes the original tuple as an array; its Python type is checked above.
    assert json.loads(json.dumps(outcome, ensure_ascii=False)) == case["result"]


def test_foundation_accepts_explicit_policy_without_owning_axes():
    assert not hasattr(temporal, "AXIS_CONTRACTS")
    kwargs = dict(axis="caller_defined_axis", decision_session="2026-10-11", source_session="2026-10-10")
    stale = temporal.classify_freshness(contract={"older_usable": False, "period_based": False}, **kwargs)
    usable = temporal.classify_freshness(contract={"older_usable": True, "period_based": False}, **kwargs)
    assert stale["freshness_status"] == "STALE_NOT_USABLE_FOR_THIS_AXIS"
    assert usable["freshness_status"] == "STALE_BUT_RESEARCH_USABLE"
    assert not stale["rewritten_as_current"] and not usable["rewritten_as_current"]
    with pytest.raises(ValueError, match="UNKNOWN_OPPORTUNITY_AXIS"):
        legacy.classify_axis_freshness(**kwargs)


def test_legacy_exports_and_domain_contracts_share_identity(monkeypatch):
    assert legacy.FutureInformationError is temporal.FutureInformationError
    assert legacy.completed_quarter_lag is temporal.completed_quarter_lag
    assert legacy.reporting_period_basis is temporal.reporting_period_basis
    assert legacy.classify_financial_period_freshness is financial.classify_financial_period_freshness
    assert legacy.axis_is_research_usable is valuation.axis_is_research_usable
    assert legacy.AXIS_CONTRACTS["fundamental"] is financial.FUNDAMENTAL_CONTRACT
    assert legacy.AXIS_CONTRACTS["valuation"] is valuation.VALUATION_CONTRACT
    monkeypatch.setitem(legacy.AXIS_CONTRACTS["fundamental"], "older_usable", False)
    assert not financial.classify_financial_period_freshness(
        source_period="2026-Q2", decision_session="2026-10-11", maximum_completed_quarter_lag=2
    )["older_evidence_usable"]
    monkeypatch.setitem(legacy.AXIS_CONTRACTS["valuation"], "older_usable", False)
    args = dict(decision_session="2026-10-11", source_session="2026-10-10")
    assert valuation.classify_valuation_freshness(**args) == legacy.classify_axis_freshness(axis="valuation", **args)
    with pytest.raises(legacy.FutureInformationError):
        temporal.assert_artifact_session_not_future("2026-10-12", decision_session="2026-10-11", label="source")


@pytest.mark.parametrize("reverse", [False, True])
def test_fresh_interpreter_import_orders_keep_compatibility(reverse):
    names = ["stocklookup_core.decision.opportunity_axis_freshness", "stocklookup_core.financial.period_freshness",
             "stocklookup_core.evidence.temporal_freshness", "stocklookup_core.valuation.freshness"]
    if reverse:
        names.reverse()
    script = "\n".join("import " + name for name in names) + "\n" + '''
from stocklookup_core.decision import opportunity_axis_freshness as old
from stocklookup_core.financial import period_freshness as new
from stocklookup_core.evidence import temporal_freshness as temporal
assert old.classify_financial_period_freshness is new.classify_financial_period_freshness
assert old.FutureInformationError is temporal.FutureInformationError
assert old.AXIS_CONTRACTS['fundamental'] is new.FUNDAMENTAL_CONTRACT
assert 'canonical_daily_operation' not in __import__('sys').modules
'''
    subprocess.run([sys.executable, "-c", script], cwd=ROOT, check=True, capture_output=True, text=True)


def test_registry_default_override_errors_and_legacy_callable(tmp_path, monkeypatch):
    from stocklookup_core.decision.daily_research_session_operations import load_registry
    assert load_registry is registry.load_registry
    root = tmp_path / "root"
    (root / "config").mkdir(parents=True)
    path = root / "config/daily_research_session_input_registry.json"
    payload = {"contract_version": "daily_research_session_input_registry/v1", "sessions": {"α": None}}
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    foreign = tmp_path / "foreign"
    foreign.mkdir()
    monkeypatch.chdir(foreign)
    assert load_registry(root) == payload == registry.load_registry(root)
    override = tmp_path / "override.json"
    override.write_text(json.dumps(dict(payload, sessions={"β": 0})), encoding="utf-8")
    assert registry.load_registry(root, override)["sessions"] == {"β": 0}
    assert path.read_text(encoding="utf-8") == json.dumps(payload, ensure_ascii=False)
    for text, error, match in [("{}", ValueError, "SESSION_INPUT_REGISTRY_CONTRACT_INVALID"),
                               ("[1]", AttributeError, "get"), ("{bad", json.JSONDecodeError, None)]:
        override.write_text(text, encoding="utf-8")
        with pytest.raises(error, match=match):
            registry.load_registry(root, override)
    with pytest.raises(FileNotFoundError):
        registry.load_registry(root, tmp_path / "missing.json")


def test_foundation_imports_do_not_load_orchestration_or_domain_policy():
    script = '''
import sys
from stocklookup_core.evidence import session_registry, temporal_freshness
assert not any(name.startswith(('stocklookup_core.decision.', 'stocklookup_core.financial.',
                                'stocklookup_core.valuation.')) for name in sys.modules)
assert 'stocklookup_core.decision.daily_research_session_operations' not in sys.modules
assert 'stocklookup_core.evidence.prospective_decision_retention' not in sys.modules
'''
    subprocess.run([sys.executable, "-c", script], cwd=ROOT, check=True, capture_output=True, text=True)
    for filename in ("session_registry.py", "temporal_freshness.py"):
        tree = ast.parse((ROOT / "stocklookup_core/evidence" / filename).read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                assert all(alias.name.split(".")[0] in sys.stdlib_module_names for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                assert node.level == 0 and node.module.split(".")[0] in sys.stdlib_module_names


def test_frozen_source_and_relocation_contracts_remain_exact():
    manifest = json.loads((ROOT / "tests/fixtures/e2e3_frozen_sources.json").read_text(encoding="utf-8"))
    for filename, expected in manifest["source_sha256_lf"].items():
        from tools.verify_retention_reader_transition import historical_bytes
        assert hashlib.sha256(historical_bytes(ROOT, filename)).hexdigest() == expected, filename
    layout = json.loads((ROOT / "config/repository_layout.json").read_text(encoding="utf-8"))
    # Every addition belongs to an exact reviewed, pairwise-disjoint cohort map.
    bulk = json.loads((ROOT / "tests/fixtures/bulk_root_package_consolidation_relocations.json").read_text(encoding="utf-8"))
    bulk_v2 = json.loads((ROOT / "tests/fixtures/bulk_root_package_consolidation_v2_relocations.json").read_text(encoding="utf-8"))
    hub_v3 = json.loads((ROOT / "tests/fixtures/root_hub_dependency_reduction_v3_relocations.json").read_text(encoding="utf-8"))
    w1 = json.loads((ROOT / "tests/fixtures/root_historical_surface_w1_relocations.json").read_text(encoding="utf-8"))
    w2 = json.loads((ROOT / "tests/fixtures/source_root_dependency_wave2_relocations.json").read_text(encoding="utf-8"))
    w3 = json.loads((ROOT / "tests/fixtures/root_tool_engine_w3_relocations.json").read_text(encoding="utf-8"))
    w4 = json.loads((ROOT / "tests/fixtures/repository_layout_migration_20261025_relocations.json").read_text(encoding="utf-8"))
    groups = [manifest["relocations"], bulk["relocations"], bulk_v2["relocations"], hub_v3["relocations"], w1["relocations"], w2["relocations"], w3["relocations"], layout["root_consolidation_v4"]["relocations"], layout["root_dependency_breakout_v5"]["relocations"], w4["relocations"]]
    for wave in ("root_consolidation_v7", "root_consolidation_v8", "root_consolidation_v9"):
        fixture = json.loads((ROOT / f"tests/fixtures/{wave}_relocations.json").read_bytes())
        assert fixture == {key: layout[wave][key] for key in ("base", "relocations")}
        groups.append(fixture["relocations"])
    # V10 already carries both sides in the reviewed capacity transition.
    receipt = json.loads((ROOT / "config/owner_daily_capacity_qualification.json").read_bytes())
    change = receipt["major_consolidation_20261215_corrective"]
    retired = set(change["removed_source_sha256_lf"])
    pairs = {Path(path).name: path for path in change["added_source_paths"] if Path(path).name in retired}
    assert pairs.keys() == retired and pairs == layout["root_consolidation_v10"]["relocations"]
    groups.append(pairs)
    change_v13 = receipt["major_consolidation_v13_pit_ca_20261215_corrective"]
    retired_v13 = set(change_v13["removed_source_sha256_lf"])
    pairs_v13 = {Path(path).name: path for path in change_v13["added_source_paths"] if Path(path).name in retired_v13}
    assert pairs_v13.keys() == retired_v13 and pairs_v13 == layout["root_consolidation_v13"]["relocations"]
    groups.append(pairs_v13)
    macro_b = layout.get("root_consolidation_macro_b")
    if macro_b:
        change_b = receipt["macro_b_domain_package_consolidation_corrective"]
        moved_b = set(change_b["removed_source_sha256_lf"]) - set(macro_b["retired_historical_interfaces"])
        pairs_b = {Path(path).name: path for path in change_b["added_source_paths"] if Path(path).name in moved_b}
        assert pairs_b.keys() == moved_b and pairs_b == macro_b["relocations"]
        groups.append(pairs_b)
    # The two sealed B2 moves are also recorded in the append-only frozen map.
    b2 = layout["root_consolidation_macro_b2"]
    change_b2 = receipt["macro_b2_foundation_corrective"]
    removed = set(change_b2["removed_source_sha256_lf"]) - set(b2["retired_historical_interfaces"])
    pairs = {Path(path).name: path for path in change_b2["added_source_paths"]}
    assert pairs.keys() == removed and pairs == b2["relocations"]
    sealed = {"runtime_paths.py", "vn_time.py"}
    assert pairs.keys() & manifest["relocations"].keys() == sealed
    assert all(pairs[p] == manifest["relocations"][p] for p in sealed)
    groups.append({p: target for p, target in pairs.items() if p not in sealed})
    b3 = layout["root_consolidation_macro_b3"]
    change_b3 = receipt["macro_b3_feedback_corrective"]
    pairs = {Path(path).name: path for path in change_b3["added_source_paths"]}
    assert pairs == b3["relocations"]
    assert pairs.keys() == set(change_b3["removed_source_sha256_lf"]) - set(b3["retired_historical_interfaces"])
    sealed = pairs.keys() & manifest["source_sha256_lf"].keys()
    assert len(sealed) == 10
    assert all(pairs[p] == manifest["relocations"][p] for p in sealed)
    groups.append({p: target for p, target in pairs.items() if p not in sealed})
    b4 = layout["root_consolidation_macro_b4"]
    step = receipt["macro_b4_domain_corrective"]
    pairs = {Path(path).name: path for path in step["added_source_paths"]}
    assert pairs == b4["relocations"] and pairs.keys() == set(step["removed_source_sha256_lf"])
    groups.append(pairs)
    b5 = layout["root_consolidation_macro_b5"]
    step = receipt["macro_b5_session_corrective"]
    pairs = {Path(path).name: path for path in step["added_source_paths"]}
    assert pairs == b5["relocations"] and pairs.keys() == set(step["removed_source_sha256_lf"])
    groups.append(pairs)
    assert sum(map(len, groups)) == len(set().union(*groups))  # pairwise disjoint accepted maps
    assert layout["relocations"] == {k: v for group in groups for k, v in group.items()}


@pytest.mark.parametrize("target", ["orchestrator", "stocklookup_core.decision.policy", "tools.runner"])
def test_new_upward_dependencies_from_foundation_fail_closed(tmp_path, target):
    from tools import check_architecture as guard
    policy = json.loads((ROOT / guard.POLICY).read_text(encoding="utf-8"))
    path = tmp_path / (target.replace(".", "/") + ".py")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("", encoding="utf-8")
    baseline = guard.snapshot(tmp_path, policy)
    path = tmp_path / "stocklookup_core/evidence/foundation.py"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("import " + target + "\n", encoding="utf-8")
    assert any("NEW_BACKWARD_DEPENDENCY" in error for error in
               guard.regressions(guard.snapshot(tmp_path, policy), baseline, policy))


B2_MANIFEST = "tests/fixtures/e2e3_frozen_sources.json"
B2_WAVE = json.loads((ROOT / "config/repository_layout.json").read_bytes())["root_consolidation_macro_b2"]


B3_WAVE = json.loads((ROOT / "config/repository_layout.json").read_bytes())["root_consolidation_macro_b3"]


@pytest.mark.parametrize("wave, successor", [
    (B2_WAVE, "macro_b2_foundation_corrective"),
    (B3_WAVE, "macro_b3_feedback_corrective"),
    (json.loads((ROOT / "config/repository_layout.json").read_bytes())["root_consolidation_macro_b4"],
     "macro_b4_domain_corrective"),
    (json.loads((ROOT / "config/repository_layout.json").read_bytes())["root_consolidation_macro_b5"],
     "macro_b5_session_corrective"),
])
def test_originals_match_the_successor_and_scoped_imports_share_one_owner(wave, successor):
    ledger = json.loads((ROOT / "config/owner_daily_capacity_qualification.json").read_bytes())
    step = ledger[successor]
    assert step["base_commit"] == wave["base_commit"]
    assert step["removed_source_sha256_lf"] == wave["source_sha256_lf"]
    paths = {**wave["relocations"], **wave["retired_historical_interfaces"]}
    assert paths.keys() == wave["source_sha256_lf"].keys()
    from _capacity_receipt_chain import archived_source_bytes
    for old, new in paths.items():
        assert not (ROOT / old).exists()
        original = archived_source_bytes(ROOT, successor, old, receipt=ledger)
        assert hashlib.sha256(original.replace(b"\r\n", b"\n")).hexdigest() == wave["source_sha256_lf"][old]
        owner = importlib.import_module(new[:-3].replace("/", "."))
        assert execute_source(f"import {old[:-3]} as bound", successor).bound is owner
        assert old[:-3] not in sys.modules


@pytest.mark.parametrize("name", ["runtime_paths.py", "vn_time.py", *sorted(
    B3_WAVE["relocations"].keys() & json.loads((ROOT / B2_MANIFEST).read_bytes())["source_sha256_lf"].keys()
)])
def test_frozen_relocations_are_exact_and_cannot_change_a_pin(name):
    active = (ROOT / B2_MANIFEST).read_bytes().replace(b"\r\n", b"\n")
    current = json.loads(active)
    assert current["relocations"][name] == (B2_WAVE["relocations"] | B3_WAVE["relocations"])[name]
    prior = json.loads(evf_registry_prior_manifest_bytes(ROOT, B2_MANIFEST, active))
    assert prior["source_sha256_lf"][name] == current["source_sha256_lf"][name]
    for old in (current["relocations"][name], current["source_sha256_lf"][name]):
        with pytest.raises(ValueError, match="EVF_REGISTRY_MANIFEST_BINDING_INVALID"):
            evf_registry_prior_manifest_bytes(ROOT, B2_MANIFEST, active.replace(old.encode(), b"changed"))


def test_frozen_replay_needs_no_pytest_import_hooks(tmp_path):
    script = """
import hashlib, json, sys
from pathlib import Path
root = Path(sys.argv[1])
sys.path.insert(0, str(root))
from tools.verify_retention_reader_transition import historical_bytes
pins = json.loads((root / sys.argv[2]).read_bytes())["source_sha256_lf"]
for name, expected in pins.items():
    assert hashlib.sha256(historical_bytes(root, name)).hexdigest() == expected, name
"""
    subprocess.run([sys.executable, "-I", "-B", "-c", script, str(ROOT), B2_MANIFEST],
                   cwd=tmp_path, check=True, timeout=120)

def test_b4_native_extraction_identity_reads_package_owners(tmp_path, monkeypatch):
    from stocklookup_core.evidence import official_document_qualification as qualification

    # An empty corpus still binds all extractor sources before consulting the cache.
    monkeypatch.setattr(qualification, "_NATIVE_ARTIFACT_BUILDER", lambda **kw: pytest.fail("unexpected build"))
    original = Path.read_bytes
    reads = set()

    def observe(path):
        reads.add(path.resolve())
        return original(path)

    monkeypatch.setattr(Path, "read_bytes", observe)
    assert qualification.load_retained_native_verification_projections(
        [], evidence_root=tmp_path, cache_root=None, relevant_config_digest="a" * 64,
    ) == {}
    assert ROOT / "stocklookup_core/financial/financial_evidence_currency_refresh.py" in reads
    assert ROOT / "stocklookup_core/evidence/financial_evidence_currency_contract.py" in reads
    assert ROOT / "config/official_source_registry.json" in reads
