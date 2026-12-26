"""Source placement and relocated import contracts; never inspect runtime evidence."""
import ast
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
LAYOUT = json.loads((ROOT / "config/repository_layout.json").read_text(encoding="utf-8"))


def test_root_python_additions_require_a_reviewed_placement_exception():
    allowed = set(LAYOUT["grandfathered_root_python"])
    actual = {p.name for p in ROOT.glob("*.py")}
    assert actual <= allowed, f"Place implementation in stocklookup_core/ or reusable tools in tools/: {actual - allowed}"


def test_reviewed_path_launchers_survive_layout_changes():
    from tools.check_daily_launchers import check
    manifest = json.loads((ROOT / "config/daily_path_launchers.json").read_text(encoding="utf-8"))
    assert not check(ROOT, manifest)


def test_relocated_modules_have_one_implementation_and_resolve():
    for old, new in LAYOUT["relocations"].items():
        path = ROOT / new
        assert path.is_file(), new
        assert (path.parent / "__init__.py").is_file(), new
        spec = importlib.util.find_spec(new[:-3].replace("/", "."))
        assert spec is not None and Path(spec.origin).resolve() == path.resolve(), new
        if old not in LAYOUT["compatibility_entrypoints"]:
            assert not (ROOT / old).exists(), old


def test_v5_io_breakout_has_exact_owners_and_only_required_root_interfaces():
    v5 = LAYOUT["root_dependency_breakout_v5"]
    expected = {
        "raw_financial_store.py": "stocklookup_core/financial/raw_financial_observations.py",
        "current_official_universe_evidence_retention.py": "stocklookup_core/evidence/current_official_market_universe.py",
        "dnse_market_risk_evidence_store.py": "stocklookup_core/evidence/dnse_market_risk_evidence_store.py",
        "dnse_trades_canonical_shadow.py": "stocklookup_core/evidence/dnse_trades_canonical_shadow.py",
        "market_wide_coverage_report.py": "stocklookup_core/acquisition/market_wide_coverage_report.py",
    }
    assert v5["relocations"] == expected
    assert v5["retained_historical_interfaces"] == ["atomic_io.py", "observability_events.py"]
    for old, new in expected.items():
        assert LAYOUT["relocations"][old] == new
        assert old not in LAYOUT["grandfathered_root_python"]
        assert old not in LAYOUT["compatibility_entrypoints"]
        assert not (ROOT / old).exists() and importlib.util.find_spec(old[:-3]) is None
    owner = ast.parse((ROOT / v5["canonical_io_owner"]).read_text(encoding="utf-8"))
    assert not any(isinstance(n, ast.ImportFrom) and n.module in {"atomic_io", "observability_events"}
                   for n in ast.walk(owner))


E1_OFFICIAL_EXCHANGE_EVIDENCE = (
    "corporate_action_events", "corporate_action_evidence_registry", "hnx_disclosure_feed_parser",
    "hnx_filing_evidence_binding", "hnx_financial_filing_scaleout", "hnx_multi_attachment_binding",
    "hnx_official_issuer_profile_multi_gate", "hose_source_surface_authority_qualification",
    "insider_and_major_holder_events", "official_authority_candidates", "official_issuer_disclosure_registry",
    "official_listing_page_parser", "real_official_corporate_action_factor_evidence",
)


def test_e1_official_exchange_evidence_has_no_root_path_or_shim():
    from tools import check_architecture as guard
    policy = json.loads((ROOT / guard.POLICY).read_text(encoding="utf-8"))
    for name in E1_OFFICIAL_EXCHANGE_EVIDENCE:
        assert LAYOUT["relocations"][name + ".py"] == f"stocklookup_core/evidence/{name}.py"
        assert name + ".py" not in LAYOUT["grandfathered_root_python"]
        assert name + ".py" not in LAYOUT["compatibility_entrypoints"]
        assert importlib.util.find_spec(name) is None, name
    targets = [v for name in ("root_consolidation_macro_b", "root_consolidation_macro_b2", "root_consolidation_macro_b3", "root_consolidation_macro_b4", "root_consolidation_macro_b5")
               for v in LAYOUT[name]["relocations"].values()]
    macro_b_targets = {Path(p).stem for p in targets}
    # A sealed edge renamed only because its *target* moved in Macro B is carried debt of that relocation.
    carried = {row[0].rsplit(".", 1)[1] for row in policy["relocated_debt_edges"]
               if row[1].rsplit(".", 1)[-1] not in macro_b_targets}
    v13_relocated = {Path(p).stem for p in LAYOUT.get("root_consolidation_v13", {}).get("relocations", {}).values()}
    assert carried <= set(E1_OFFICIAL_EXCHANGE_EVIDENCE) | v13_relocated | macro_b_targets


BULK = json.loads((ROOT / "tests/fixtures/bulk_root_package_consolidation_relocations.json").read_text(encoding="utf-8"))
BULK_V2 = json.loads((ROOT / "tests/fixtures/bulk_root_package_consolidation_v2_relocations.json").read_text(encoding="utf-8"))
HUB_V3 = json.loads((ROOT / "tests/fixtures/root_hub_dependency_reduction_v3_relocations.json").read_text(encoding="utf-8"))
# Accepted V1, V2 and V3 cohort maps stay separate fixtures; checks below cover their disjoint union.
BULK_RELOCATIONS = {**BULK["relocations"], **BULK_V2["relocations"], **HUB_V3["relocations"]}
assert len(BULK_RELOCATIONS) == len(BULK["relocations"]) + len(BULK_V2["relocations"]) + len(HUB_V3["relocations"])


def test_bulk_relocations_are_exact_without_root_path_shim_or_carried_debt():
    from tools import check_architecture as guard
    policy = json.loads((ROOT / guard.POLICY).read_text(encoding="utf-8"))
    carried = {row[0] for row in policy["relocated_debt_edges"]}
    for old, new in BULK_RELOCATIONS.items():
        assert LAYOUT["relocations"][old] == new
        assert old not in LAYOUT["grandfathered_root_python"] and old not in LAYOUT["compatibility_entrypoints"]
        assert not (ROOT / old).exists() and importlib.util.find_spec(old[:-3]) is None, old
        assert new.count("/") == 2 and new.startswith("stocklookup_core/"), new
        assert new[:-3].replace("/", ".") not in carried, new  # the E1 carry allowance is not extended


def test_v4_consolidations_have_single_owners_and_no_root_aliases():
    """Many original files may share an owner; none may survive as a shim."""
    import importlib
    v4 = LAYOUT["root_consolidation_v4"]
    expected = {
        "opportunity_snapshot.py": "stocklookup_core/decision/opportunity_snapshot.py",
        "opportunity_snapshot_retention.py": "stocklookup_core/decision/opportunity_snapshot.py",
        "ssi_securities_pilot.py": "stocklookup_core/evidence/official_document_downstream_shadow.py",
        "vnm_execution_contract.py": "stocklookup_core/portfolio/vnm_execution_contract.py",
    }
    assert v4["relocations"] == expected
    for old, new in expected.items():
        assert LAYOUT["relocations"][old] == new
        assert old not in LAYOUT["grandfathered_root_python"]
        assert old not in LAYOUT["compatibility_entrypoints"]
        assert not (ROOT / old).exists() and importlib.util.find_spec(old[:-3]) is None
    snapshot = importlib.import_module("stocklookup_core.decision.opportunity_snapshot")
    shadow = importlib.import_module("stocklookup_core.evidence.official_document_downstream_shadow")
    reconstruction = importlib.import_module("tools.replay.pilots.vnm_historical_snapshot_reconstruction")
    assert reconstruction.build_snapshot is snapshot.build_snapshot
    assert reconstruction.append_snapshot is snapshot.append_snapshot
    assert reconstruction.RetentionError is snapshot.RetentionError
    assert snapshot.RANKING_VERSION is snapshot.RANKING_CONTRACT_VERSION
    execution = importlib.import_module("stocklookup_core.portfolio.vnm_execution_contract")
    backtest = importlib.import_module("stocklookup_core.portfolio.vnm_shadow_backtest")
    assert backtest.resolve_vnm_fill is execution.resolve_vnm_fill
    # Preserve the existing shadow's version separately from the SSI qualifier's version.
    assert shadow.VERSION == "1.0.0" and shadow.SSI_VERSION == "1.1.0"
    assert shadow.evaluate_ssi is shadow.evaluate
    assert shadow.evaluate_ssi.__name__ == "evaluate"
    assert shadow.evaluate_ssi([])["schema_version"] == "1.1.0"


@pytest.mark.parametrize("module,flag,expected_sha256", [
    ("stocklookup_core.decision.opportunity_snapshot", "--frozen-pilot",
     "d7a17eec2e881fcdff3750ce7eed8d6bab9bfe8291990b239cf0664a269e1909"),
    ("stocklookup_core.decision.opportunity_snapshot", "--historical-pilot",
     "cfe2a01497b3b2e9f942cc02772846f3ebd99ade53c25d30a50fcfa57a4711e0"),
    ("stocklookup_core.portfolio.vnm_execution_contract", "--frozen-pilot",
     "3e2e9fcc03a6755b31e4f6506595ef51469ce2b50ea5079f396838047f6a42ec"),
])
def test_v4_pilot_module_clis_preserve_baseline_result_identity(module, flag, expected_sha256):
    """Digests captured by executing unchanged 416c3083 source, not generated from candidate."""
    import hashlib
    import subprocess
    import sys
    result = subprocess.run([sys.executable, "-m", module, flag], cwd=ROOT,
                            capture_output=True, text=True, encoding="utf-8", check=True)
    payload = json.loads(result.stdout)
    encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True,
                         separators=(",", ":"), allow_nan=False).encode()
    assert hashlib.sha256(encoded).hexdigest() == expected_sha256


RETIRED = {old: owner for wave in ("root_consolidation_macro_a", "root_consolidation_macro_b",
                                   "root_consolidation_macro_b2", "root_consolidation_macro_b3", "root_consolidation_macro_b4", "root_consolidation_macro_b5")
           for old, owner in LAYOUT[wave]["retired_historical_interfaces"].items()}
HISTORICAL_HARNESSES = ("tests/test_e4_infrastructure.py", "tests/test_e5_runtime_seams.py", "tests/test_e6_financial_boundary.py",
                        "tests/test_producer_financial_computation.py", "tests/test_retention_reader_transition.py")


def test_root_names_imported_by_executed_historical_sources_are_not_relocated():
    """Parity harnesses and replays execute immutable accepted sources by their original import names.

    Macro A: a relocated or retired name is allowed only when the scoped historical resolver
    (tests/_historical_names.py) binds it to an importable current canonical module, and every
    harness executes those sources through that resolver rather than a bare exec.
    """
    import subprocess
    import _historical_names as historical_names
    moved = {old[:-3] for old in BULK_RELOCATIONS}
    moved |= {old[:-3] for old in LAYOUT["root_consolidation_v4"]["relocations"]}
    moved |= {old[:-3] for old in LAYOUT["root_dependency_breakout_v5"]["relocations"]}
    moved |= {old[:-3] for old in LAYOUT["root_consolidation_v7"]["relocations"]}
    moved |= {old[:-3] for old in LAYOUT["root_consolidation_v8"]["relocations"]}
    moved |= {old[:-3] for old in LAYOUT["root_consolidation_v9"]["relocations"]}
    moved |= {old[:-3] for old in LAYOUT["root_consolidation_v10"]["relocations"]}
    moved |= {old[:-3] for old in RETIRED}
    mapping = historical_names.historical_name_map(ROOT)
    for name in BULK["retained_root_for_historical_execution"]:
        if name in RETIRED:
            assert not (ROOT / name).exists() and name not in LAYOUT["grandfathered_root_python"], name
            assert mapping[name[:-3]] == RETIRED[name][:-3].replace("/", "."), name
        else:
            assert (ROOT / name).is_file() and name not in LAYOUT["relocations"], name
    for ref, relative in BULK["historically_executed_sources"]:
        source = subprocess.check_output(["git", "show", f"{ref}:{relative}"], cwd=ROOT)
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
                names = [node.module]
            else:
                continue
            for name in names:
                head = name.split(".")[0]
                if head not in moved:
                    continue
                target = historical_names.resolve(name, ROOT)
                assert target != name and importlib.util.find_spec(target) is not None, (ref, relative, name)
                assert (ROOT / (target.replace(".", "/") + ".py")).is_file(), (ref, relative, name, target)
    for harness in HISTORICAL_HARNESSES:
        tree = ast.parse((ROOT / harness).read_bytes())
        calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call)]
        assert not [n for n in calls if isinstance(n.func, ast.Name) and n.func.id == "exec"], harness
        assert [n for n in calls if isinstance(n.func, ast.Attribute) and n.func.attr == "execute_source"], harness


def test_historical_resolver_is_scoped_and_binds_current_objects():
    """Retired names resolve only inside the executed namespace, to the canonical module object."""
    import subprocess
    import sys
    probe = r"""
import importlib, pickle, sys
sys.path.insert(0, sys.argv[1]); sys.path.insert(0, sys.argv[1] + '/tests')
import _historical_names as h
retired = h.historical_name_map(sys.argv[1])
for old in sys.argv[2:]:
    owner = importlib.import_module(retired[old])
    module = h.execute_source(('import %s as bound\nfrom %s import *\n' % (old, old)).encode(), '<historical>', root=sys.argv[1])
    assert module.bound is owner and module.bound is sys.modules[retired[old]], old
    assert old not in sys.modules and importlib.util.find_spec(old) is None, old
    try:
        __import__(old)
    except ImportError:
        pass
    else:
        raise AssertionError('global import resolved ' + old)
    for name, value in vars(owner).items():
        if isinstance(value, type) and value.__module__ == owner.__name__:
            assert getattr(module, name, value) is value
            legacy = b'c' + old.encode() + b'\n' + name.encode() + b'\n.'
            assert h.load_pickle(legacy, sys.argv[1]) is value, (old, name)
            assert pickle.loads(pickle.dumps(value)) is value
"""
    subprocess.run([sys.executable, "-B", "-c", probe, str(ROOT), *[o[:-3] for o in RETIRED]],
                   cwd=ROOT, check=True)


def _root_identity_only_hub_importers(seam):
    """Root modules importing only the field-identity primitives through the temporal hub path."""
    found = set()
    paths = list(ROOT.glob("*.py")) + [ROOT / LAYOUT["relocations"][old]
                                      for old in seam["retained_hub_importers"] if old in LAYOUT["relocations"]]
    for path in paths:
        tree = ast.parse(path.read_bytes().decode("utf-8-sig"))
        nodes = [n for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module == seam["hub"] and not n.level]
        if nodes and all({a.name for a in n.names} <= set(seam["primitives"]) for n in nodes):
            found.add(path.name)
    return found


def test_field_identity_primitives_have_one_owner_and_hub_reexport_is_identical():
    """V3: the temporal hub re-exports, never re-implements, the field-identity primitives."""
    import importlib
    from _historical_names import resolve
    seam = dict(HUB_V3["identity_seam"], hub=resolve(HUB_V3["identity_seam"]["hub"]))
    owner = importlib.import_module(seam["owner"])
    hub = importlib.import_module(seam["hub"])
    for name in seam["primitives"]:
        assert getattr(hub, name) is getattr(owner, name), name
        assert getattr(owner, name).__module__ == seam["owner"], name
    # Only frozen/protected sources and Daily launcher targets keep the hub path for these names.
    assert _root_identity_only_hub_importers(seam) == set(seam["retained_hub_importers"])
    for new in HUB_V3["relocations"].values():
        tree = ast.parse((ROOT / new).read_bytes().decode("utf-8-sig"))
        assert not [n for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom))
                    and seam["hub"] in ([a.name for a in n.names] if isinstance(n, ast.Import) else [n.module])], new


# Exact (module -> top-level package) pairs whose import chain needs a documented optional dependency
# outside the hermetic core install (docs/CI_AND_DEPENDENCY_TIERS.md "Undeclared optional imports").
# cited_evidence_backup -> evidence.official_document_retrieval -> `from pypdf import PdfReader`
# (unchanged from the E6 root module). Absence is tolerated only for that exact missing name.
OPTIONAL_IMPORT_DEPENDENCIES = {"stocklookup_core.evidence.cited_evidence_backup": "pypdf"}

_IMPORT_PROBE = r'''
import importlib, importlib.util, json, sys, traceback
modules, rooted, root, optional = json.loads(sys.argv[1])
report = {"failed": {}, "optional_absent": {}, "root_mismatch": {}}
for name in modules:  # one interpreter, the original manifest order
    try:
        importlib.import_module(name)
    except ModuleNotFoundError as error:
        missing = (error.name or "").split(".")[0]
        if optional.get(name) == missing and importlib.util.find_spec(missing) is None:
            report["optional_absent"][name] = missing
        else:
            report["failed"][name] = traceback.format_exc()
    except BaseException:
        report["failed"][name] = traceback.format_exc()
for name in rooted:
    value = getattr(sys.modules.get(name), "ROOT", None)
    if str(value) != root:
        report["root_mismatch"][name] = repr(value)
report["imported"] = sorted(name for name in modules if name in sys.modules)
report["providers"] = sorted(m for m in sys.modules if m.split(".")[0] in ("vnstock", "vnai"))
print("IMPORT_PROBE_REPORT=" + json.dumps(report, sort_keys=True))
'''


def test_bulk_relocated_modules_import_cleanly_and_keep_checkout_root(tmp_path):
    import os
    import subprocess
    import sys
    modules = [new[:-3].replace("/", ".") for new in BULK_RELOCATIONS.values()]
    assert len(modules) == len(set(modules)) == len(BULK_RELOCATIONS)
    assert set(OPTIONAL_IMPORT_DEPENDENCIES) <= set(modules)
    rooted = [m for m, new in zip(modules, BULK_RELOCATIONS.values())
              if "ROOT=Path(__file__).resolve().parents[2]" in (ROOT / new).read_text(encoding="utf-8").replace(" ", "")]
    assert not set(rooted) & set(OPTIONAL_IMPORT_DEPENDENCIES)
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(filter(None, [str(ROOT), os.environ.get("PYTHONPATH")]))}
    payload = json.dumps([modules, rooted, str(ROOT), OPTIONAL_IMPORT_DEPENDENCIES])
    completed = subprocess.run([sys.executable, "-c", _IMPORT_PROBE, payload], cwd=tmp_path, env=env,
                               capture_output=True, text=True, encoding="utf-8")
    diagnostic = f"exit={completed.returncode}\nstdout:\n{completed.stdout}\nstderr:\n{completed.stderr}"
    assert completed.returncode == 0, diagnostic
    lines = [line for line in completed.stdout.splitlines() if line.startswith("IMPORT_PROBE_REPORT=")]
    assert len(lines) == 1, diagnostic
    report = json.loads(lines[0].split("=", 1)[1])
    assert report["failed"] == {}, "\n".join(f"{name}:\n{trace}" for name, trace in report["failed"].items())
    assert report["root_mismatch"] == {}, report["root_mismatch"]
    assert report["providers"] == [], report["providers"]
    absent = set(report["optional_absent"])
    assert report["imported"] == sorted(set(modules) - absent), set(modules) - absent - set(report["imported"])
    for name, package in report["optional_absent"].items():
        assert importlib.util.find_spec(package) is None, (name, package)  # never excused when installed


def test_import_probe_fails_on_missing_required_dependency_and_wrong_root(tmp_path):
    """Negative controls: the optional allowance is exact and the probe still detects real failures."""
    import os
    import subprocess
    import sys
    package = tmp_path / "probe_pkg"
    package.mkdir()
    (package / "__init__.py").write_text("", encoding="utf-8")
    (package / "needs_required.py").write_text("import surely_absent_required_dependency\n", encoding="utf-8")
    (package / "needs_optional.py").write_text("import surely_absent_optional_dependency\n", encoding="utf-8")
    (package / "wrong_root.py").write_text("ROOT = 'elsewhere'\n", encoding="utf-8")
    (package / "fine.py").write_text("ROOT = 'expected'\n", encoding="utf-8")
    modules = ["probe_pkg.needs_required", "probe_pkg.needs_optional", "probe_pkg.wrong_root", "probe_pkg.fine"]
    optional = {"probe_pkg.needs_optional": "surely_absent_optional_dependency",
                "probe_pkg.needs_required": "some_other_dependency"}
    payload = json.dumps([modules, ["probe_pkg.wrong_root", "probe_pkg.fine"], "expected", optional])
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(filter(None, [str(tmp_path), os.environ.get("PYTHONPATH")]))}
    completed = subprocess.run([sys.executable, "-c", _IMPORT_PROBE, payload], cwd=tmp_path, env=env,
                               capture_output=True, text=True, encoding="utf-8", check=True)
    report = json.loads(completed.stdout.splitlines()[-1].split("=", 1)[1])
    assert list(report["failed"]) == ["probe_pkg.needs_required"]
    assert "surely_absent_required_dependency" in report["failed"]["probe_pkg.needs_required"]
    assert report["optional_absent"] == {"probe_pkg.needs_optional": "surely_absent_optional_dependency"}
    assert report["root_mismatch"] == {"probe_pkg.wrong_root": "'elsewhere'"}
    assert report["imported"] == ["probe_pkg.fine", "probe_pkg.wrong_root"]


def test_recreated_root_copy_of_relocated_evidence_fails_placement(tmp_path, monkeypatch):
    (tmp_path / "corporate_action_events.py").write_text("", encoding="utf-8")
    monkeypatch.setitem(globals(), "ROOT", tmp_path)
    with pytest.raises(AssertionError, match="corporate_action_events.py"):
        test_root_python_additions_require_a_reviewed_placement_exception()


def _call_ends_with(func, suffixes):
    if isinstance(func, ast.Name):
        return func.id.endswith(suffixes)
    if isinstance(func, ast.Attribute):
        return func.attr.endswith(suffixes)
    return ast.unparse(func).endswith(suffixes)


def test_relocated_imports_and_reflection_targets_are_not_stale():
    import re
    old_modules = {p[:-3] for p in LAYOUT["relocations"]}
    pattern = (
        re.compile(r"(?<![.\w])(?:" + "|".join(re.escape(name) for name in sorted(old_modules, key=len, reverse=True)) + r")\b")
        if old_modules else None
    )
    paths = list(ROOT.glob("*.py"))
    for folder in ("stocklookup_core", "tools", "tests"):
        paths.extend((ROOT / folder).rglob("*.py"))
    stale = []
    for path in paths:
        source = path.read_text(encoding="utf-8-sig")
        if pattern is None or not pattern.search(source):
            continue
        for node in ast.walk(ast.parse(source)):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and not node.level:
                names = [node.module]
            elif (isinstance(node, ast.For) and isinstance(node.target, ast.Name)
                  and isinstance(node.iter, (ast.Tuple, ast.List))):
                imports_loop_target = any(
                    isinstance(call, ast.Call)
                    and isinstance(call.func, (ast.Name, ast.Attribute))
                    and _call_ends_with(call.func, ("import_module", "__import__"))
                    and call.args and isinstance(call.args[0], ast.Name)
                    and call.args[0].id == node.target.id
                    for statement in node.body for call in ast.walk(statement)
                )
                if imports_loop_target:
                    names = [value.value.split(".")[0] for value in node.iter.elts
                             if isinstance(value, ast.Constant) and isinstance(value.value, str)]
            elif isinstance(node, ast.Call) and isinstance(node.func, (ast.Name, ast.Attribute)):
                if _call_ends_with(node.func, ("import_module", "__import__", "patch")) and node.args:
                    value = node.args[0]
                    if isinstance(value, ast.Constant) and isinstance(value.value, str):
                        names = [value.value.split(".")[0]]
            if old_modules.intersection(names):
                stale.append(f"{path.relative_to(ROOT)}:{node.lineno}")
    assert not stale, stale


def test_import_loop_guard_detects_the_iid_fixture_regression(tmp_path, monkeypatch):
    source = (ROOT / "tests/test_iid_single_serialization.py").read_text(encoding="utf-8")
    fixture = tmp_path / "iid_fixture.py"
    fixture.write_text(source, encoding="utf-8")
    monkeypatch.setitem(globals(), "ROOT", tmp_path)
    test_relocated_imports_and_reflection_targets_are_not_stale()
    stale = source.replace("stocklookup_core.tactical.market_structure_breakout_product_projection",
                           "market_structure_breakout_product_projection", 1)
    assert stale != source
    fixture.write_text(stale, encoding="utf-8")
    with pytest.raises(AssertionError, match="iid_fixture.py"):
        test_relocated_imports_and_reflection_targets_are_not_stale()


def test_package_initializers_do_not_activate_runtime_work():
    for path in (ROOT / "stocklookup_core").rglob("__init__.py"):
        nodes = ast.parse(path.read_text(encoding="utf-8")).body
        assert all(isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant)
                   and isinstance(n.value.value, str) for n in nodes), path


def test_packaged_defaults_still_use_checkout_root_after_cwd_change(tmp_path, monkeypatch):
    from stocklookup_core.financial import financial_operational_proxy, fundamental_cross_sectional_scoring
    from stocklookup_core.financial import fundamental_market_opportunity_ranking, fundamental_research_cohort_scaleout
    from stocklookup_core.financial import multi_period_financial_panel as panel
    from stocklookup_core.valuation import current_valuation_research_proxy
    from stocklookup_core.portfolio import private_portfolio_context
    monkeypatch.chdir(tmp_path)
    assert private_portfolio_context.REPOSITORY_ROOT == ROOT
    for module in (financial_operational_proxy, fundamental_cross_sectional_scoring,
                   fundamental_market_opportunity_ranking, fundamental_research_cohort_scaleout, current_valuation_research_proxy):
        assert module.ROOT == ROOT
    seen = []
    monkeypatch.setattr(panel, "load_promoted_sector_extractions",
                        lambda path: seen.append(path) or {"promoted_sectors": {}})
    panel.load_promoted_sector_citations()
    assert seen == [ROOT / "config/promoted_sector_extractions.json"]


W1 = json.loads((ROOT / "tests/fixtures/root_historical_surface_w1_relocations.json").read_text(encoding="utf-8"))
W2 = json.loads((ROOT / "tests/fixtures/source_root_dependency_wave2_relocations.json").read_text(encoding="utf-8"))


def test_wave2_keeps_one_implementation_and_no_frozen_or_launcher_relocation():
    import subprocess
    launch = json.loads((ROOT / "config/daily_path_launchers.json").read_text(encoding="utf-8"))
    forbidden = {item["path"] for item in launch["targets"]}
    forbidden.update(launch.get("python_callers", {}))
    forbidden.update(json.loads((ROOT / "tests/fixtures/e2e3_frozen_sources.json").read_text())
                     .get("source_sha256_lf", {}))
    assert len(W2["relocations"]) == 5
    for old, new in W2["relocations"].items():
        assert old not in forbidden
        assert LAYOUT["relocations"][old] == new
        assert old not in LAYOUT["grandfathered_root_python"]
        assert old not in LAYOUT["compatibility_entrypoints"]
        assert not (ROOT / old).exists() and importlib.util.find_spec(old[:-3]) is None
        assert Path(importlib.util.find_spec(new[:-3].replace("/", ".")).origin) == ROOT / new
    moved = {old[:-3] for old in W2["relocations"]}
    for ref, relative in BULK["historically_executed_sources"]:
        tree = ast.parse(subprocess.check_output(["git", "show", f"{ref}:{relative}"], cwd=ROOT))
        for node in ast.walk(tree):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else \
                [node.module] if isinstance(node, ast.ImportFrom) and node.module and not node.level else []
            assert not moved.intersection(n.split(".")[0] for n in names), (ref, relative, names)


def test_wave2_registry_defaults_and_identity_labels_survive_foreign_cwd(tmp_path, monkeypatch):
    from stocklookup_core.tactical import strategy_framework
    monkeypatch.chdir(tmp_path)
    assert strategy_framework.REGISTRY_PATH == ROOT / "config/strategy_registry.json"
    plugin = strategy_framework.load_strategy_registry()["MOMENTUM_V1"]
    # Serialized labels are historical contract identity; the layout owns source placement.
    assert plugin.scoring_handler == "momentum_screening_v1.evaluate_momentum"
    assert plugin.execution_enabled and len(plugin.contract_lineage_id) == 64


def test_w1_historical_surface_is_archived_under_tools_replay_without_root_shim():
    """Wave 1: historical runners, pilots and legacy materializers leave the root; nothing runs them Daily."""
    import subprocess
    launch = json.loads((ROOT / "config/daily_path_launchers.json").read_text(encoding="utf-8"))
    launched = {t["path"] for t in launch["targets"]}
    assert sorted(W1["relocations"]) == sorted(m for c in W1["cohorts"].values() for m in c["modules"])
    for old, new in W1["relocations"].items():
        assert LAYOUT["relocations"][old] == new and new not in BULK_RELOCATIONS.values()
        assert old not in LAYOUT["grandfathered_root_python"] and old not in LAYOUT["compatibility_entrypoints"]
        assert not (ROOT / old).exists() and importlib.util.find_spec(old[:-3]) is None, old
        assert new.startswith("tools/replay/") and new.count("/") == 3, new
        assert old not in launched and new not in launched, old
    moved = {old[:-3] for old in W1["relocations"]}
    for ref, relative in BULK["historically_executed_sources"]:
        source = subprocess.check_output(["git", "show", f"{ref}:{relative}"], cwd=ROOT)
        for node in ast.walk(ast.parse(source)):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else \
                [node.module] if isinstance(node, ast.ImportFrom) and node.module and not node.level else []
            assert not moved.intersection(n.split(".")[0] for n in names), (ref, relative, names)


W3 = json.loads((ROOT / "tests/fixtures/root_tool_engine_w3_relocations.json").read_text(encoding="utf-8"))


def test_w3_engines_leave_the_root_without_shim_or_pinned_caller():
    """Wave 3 (2026-10-24): single-milestone engines move beside their runners; two leaf evidence modules join the package."""
    import subprocess
    launch = json.loads((ROOT / "config/daily_path_launchers.json").read_text(encoding="utf-8"))
    pinned = {item["path"] for item in launch["targets"]} | set(launch["python_callers"])
    pinned |= set(json.loads((ROOT / "tests/fixtures/e2e3_frozen_sources.json").read_text(encoding="utf-8"))["source_sha256_lf"])
    assert sorted(W3["relocations"]) == sorted(m for c in W3["cohorts"].values() for m in c["modules"])
    assert len(W3["relocations"]) == 19
    for old, new in W3["relocations"].items():
        assert LAYOUT["relocations"][old] == new
        assert old not in LAYOUT["grandfathered_root_python"] and old not in LAYOUT["compatibility_entrypoints"]
        assert old not in pinned and new not in pinned, old
        assert not (ROOT / old).exists() and importlib.util.find_spec(old[:-3]) is None, old
        assert Path(importlib.util.find_spec(new[:-3].replace("/", ".")).origin) == ROOT / new
        if new.startswith("tools/replay/"):
            assert new.count("/") == 3, new
            source = (ROOT / new).read_text(encoding="utf-8")
            assert "Path(__file__).resolve().parent\n" not in source, new
    moved = {old[:-3] for old in W3["relocations"]}
    for ref, relative in BULK["historically_executed_sources"]:
        tree = ast.parse(subprocess.check_output(["git", "show", f"{ref}:{relative}"], cwd=ROOT))
        for node in ast.walk(tree):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else \
                [node.module] if isinstance(node, ast.ImportFrom) and node.module and not node.level else []
            assert not moved.intersection(n.split(".")[0] for n in names), (ref, relative, names)


def test_w3_moved_engines_keep_the_checkout_root():
    """Static: optional extras (e.g. PyMuPDF) are not installed in every CI tier, so nothing is imported."""
    for new in W3["relocations"].values():
        if not new.startswith("tools/replay/"):
            continue
        tree = ast.parse((ROOT / new).read_text(encoding="utf-8"))
        for node in tree.body:
            if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "ROOT" for t in node.targets):
                assert ast.unparse(node.value) == "Path(__file__).resolve().parents[3]", new
                assert (ROOT / new).resolve().parents[3] == ROOT.resolve(), new


W4 = json.loads((ROOT / "tests/fixtures/repository_layout_migration_20261025_relocations.json").read_text(encoding="utf-8"))


def test_layout_migration_20261025_moves_leave_one_owner_and_no_root_dependency():
    """2026-10-25 layout migration: moved roots keep no copy; their owners import no root module."""
    import subprocess
    launch = json.loads((ROOT / "config/daily_path_launchers.json").read_text(encoding="utf-8"))
    pinned = {item["path"] for item in launch["targets"]} | set(launch["python_callers"])
    pinned |= set(json.loads((ROOT / "tests/fixtures/e2e3_frozen_sources.json").read_text(encoding="utf-8"))["source_sha256_lf"])
    root_names = {p.stem for p in ROOT.glob("*.py")}
    assert W4["relocations"] == {k: v for c in W4["cohorts"].values() for k, v in c["relocations"].items()}
    for old, new in W4["relocations"].items():
        assert LAYOUT["relocations"][old] == new
        assert old not in LAYOUT["grandfathered_root_python"] and old not in LAYOUT["compatibility_entrypoints"]
        assert old not in pinned and new not in pinned, old
        assert not (ROOT / old).exists() and importlib.util.find_spec(old[:-3]) is None, old
        assert Path(importlib.util.find_spec(new[:-3].replace("/", ".")).origin) == ROOT / new
        for node in ast.walk(ast.parse((ROOT / new).read_text(encoding="utf-8-sig"))):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else \
                [node.module] if isinstance(node, ast.ImportFrom) and node.module and not node.level else []
            assert not root_names.intersection(n.split(".")[0] for n in names), (new, names)
    moved = {old[:-3] for old in W4["relocations"]}
    for ref, relative in BULK["historically_executed_sources"]:
        tree = ast.parse(subprocess.check_output(["git", "show", f"{ref}:{relative}"], cwd=ROOT))
        for node in ast.walk(tree):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else \
                [node.module] if isinstance(node, ast.ImportFrom) and node.module and not node.level else []
            assert not moved.intersection(n.split(".")[0] for n in names), (ref, relative, names)


def test_layout_source_transition_binding_runs_in_structural_ci(monkeypatch):
    """The import-retarget transition stays bound to its archived base bytes and live digests."""
    import hashlib
    from tools import verify_retention_reader_transition as transition
    real_peel = transition.peel_standard_source
    peel_cache: dict[tuple[str, str, int, bytes, str | None], bytes] = {}

    def cached_peel(root, relative, data: bytes, *, after: str | None = None) -> bytes:
        key = (str(root), relative, len(data), hashlib.sha256(data).digest(), after)
        cached = peel_cache.get(key)
        if cached is not None:
            return cached
        rebuilt = real_peel(root, relative, data, after=after)
        peel_cache[key] = rebuilt
        return rebuilt

    # Read-only check of ROOT: memoize identical peel requests so every distinct
    # (root, relative, bytes, after) is still verified once against its archive.
    monkeypatch.setattr(transition, "peel_standard_source", cached_peel)
    identity = transition.layout_transition_identity(ROOT)
    assert identity["historical_receipt_adoption"] is False
    assert all(len(set(row.values())) == 3 for row in identity["sources"].values())
    # The dedicated source-transition suite checks each live/prior receipt. Here
    # also distinguish the older capacity predecessor once, outside the tamper matrix.
    path = transition.CAPACITY_SOURCE
    assert transition.layout_source_receipt_admissible(ROOT, path, identity["sources"][path]["active_sha256_lf"])
    assert not transition.layout_source_receipt_admissible(
        ROOT, path, "8201ddb26c8f3ace60a23fd86c4ffe8d07490c60b3e6061178f602adda08d84d")


@pytest.mark.parametrize("tamper", ["live", "archive", "scope"])
def test_capacity_successor_conserves_historical_launcher_and_rejects_tampering(tmp_path, tamper):
    from tools import verify_retention_reader_transition as transition
    import hashlib
    for name in (transition.CAPACITY_MANIFEST, transition.CAPACITY_ARCHIVE, transition.LAYOUT_MANIFEST,
                 transition.LAUNCHER_MANIFEST, transition.IID_RUNTIME_MANIFEST,
                 "tests/fixtures/owner_daily_capture_only_source_transition_v1.json",
                 "tests/fixtures/owner_daily_capture_only_v1_sources/tools/run_owner_daily.py.txt",
                 "tests/fixtures/owner_daily_pending_commit_source_transition_v1.json",
                 "tests/fixtures/owner_daily_pending_commit_v1_sources/tools/run_owner_daily.py.txt",
                 "tests/fixtures/owner_daily_publication_conclusion_source_transition_v1.json",
                 "tests/fixtures/owner_daily_publication_conclusion_v1_sources/tools/run_owner_daily.py.txt",
                 "tests/fixtures/owner_daily_core_ai_fast_path_source_transition_v1.json",
                 "tests/fixtures/owner_daily_core_ai_fast_path_v1_sources/tools/run_owner_daily.py.txt",
                 transition.TACTICAL_SHADOW_MANIFEST,
                 transition.TACTICAL_SHADOW_MANIFEST.removesuffix(".json") + "_sources/tools/run_owner_daily.py.txt",
                 "tests/fixtures/owner_daily_multi_freeze_source_transition_v1.json",
                 "tests/fixtures/owner_daily_multi_freeze_v1_sources/tools/run_owner_daily.py.txt",
                 "tests/fixtures/registry_migration_v1/run_owner_daily_source_transition_v1.json",
                 "tests/fixtures/registry_migration_v1/run_owner_daily.py.txt",
                 transition.SUBTREE_CODEC_LAUNCHER_MANIFEST,
                 "tests/fixtures/ndjson_subtree_codec_launcher_sources/tools/run_owner_daily.py.txt",
                 *("tests/fixtures/owner_daily_launcher_v1_sources/" + p + ".txt" for p in transition.LAUNCHER_SOURCES),
                 *("tests/fixtures/owner_daily_iid_runtime_memory_v1_sources/" + p + ".txt" for p in transition.IID_RUNTIME_SOURCES)):
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((ROOT / name).read_bytes())
    # This isolated fixture starts before the later runtime/source successors.
    live = transition._source_bytes_before_valuation_b_pdf_runtime(ROOT, transition.CAPACITY_SOURCE)
    prior = transition._capacity_prior_bytes(tmp_path, transition.CAPACITY_SOURCE, live)
    assert hashlib.sha256(prior).hexdigest() == "8201ddb26c8f3ace60a23fd86c4ffe8d07490c60b3e6061178f602adda08d84d"
    assert prior != live
    if tamper == "live":
        live += b"# unqualified\n"
    elif tamper == "archive":
        (tmp_path / transition.CAPACITY_ARCHIVE).write_bytes(b"changed")
    else:
        path = tmp_path / transition.CAPACITY_MANIFEST
        spec = json.loads(path.read_text())
        spec["source_path"] = "another.py"
        path.write_text(json.dumps(spec))
    with pytest.raises(ValueError, match="(?:CAPACITY|LAUNCHER|IID_RUNTIME_MEMORY|CAPTURE_WRITER|MULTI_FREEZE|PENDING_COMMIT|PUBLICATION_CONCLUSION|CORE_AI_FAST_PATH|TACTICAL_SHADOW)_SOURCE_TRANSITION_"):
        transition._capacity_prior_bytes(tmp_path, transition.CAPACITY_SOURCE, live)


def test_layout_migration_20261025_root_interfaces_reexport_one_owner():
    """Root interfaces kept for frozen importers hold no implementation and export the owner's objects."""
    import subprocess
    import sys
    root_names = {p.stem for p in ROOT.glob("*.py")}
    for old, row in W4.get("root_interfaces", {}).items():
        owner = row["owner"]
        module = owner[:-3].replace("/", ".")
        if old in RETIRED:
            # Macro A retired this interface; its owner now carries its own module identity.
            assert RETIRED[old] == owner and not (ROOT / old).exists(), old
            assert old not in LAYOUT["grandfathered_root_python"], old
            continue
        tree = ast.parse((ROOT / old).read_text(encoding="utf-8-sig"))
        body = [n for n in tree.body if not (isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant))]
        assert len(body) == 1 and isinstance(body[0], ast.ImportFrom) and body[0].module == module, old
        assert old in LAYOUT["grandfathered_root_python"] and old not in LAYOUT["relocations"], old
        owner_tree = ast.parse((ROOT / owner).read_text(encoding="utf-8-sig"))
        for node in ast.walk(owner_tree):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else \
                [node.module] if isinstance(node, ast.ImportFrom) and node.module and not node.level else []
            assert not root_names.intersection(n.split(".")[0] for n in names), (owner, names)
        defined = sorted(n.name for n in owner_tree.body if isinstance(n, (ast.FunctionDef, ast.ClassDef)))
        assert defined, owner
        probe = (f"import {old[:-3]} as root, {module} as owner\n"
                 "shared = [k for k in vars(owner) if not (k.startswith('__') and k.endswith('__')) and k != 'annotations']\n"
                 "assert all(getattr(root, k) is getattr(owner, k) for k in shared), 'object identity'\n"
                 "assert set(shared) <= set(vars(root)), 'missing export'\n"
                 f"assert all(getattr(owner, k).__module__ == '{old[:-3]}' for k in {defined!r}), 'historical module name'\n")
        subprocess.run([sys.executable, "-c", probe], cwd=ROOT, check=True, capture_output=True)


V7 = json.loads((ROOT / "tests/fixtures/root_consolidation_v7/relocations.json").read_bytes())


def test_v7_owners_and_frozen_importers():
    wave = LAYOUT["root_consolidation_v7"]
    assert wave["relocations"] == V7["relocations"]
    assert wave["retained_historical_interfaces"] == list(V7["interfaces"])
    assert wave["consolidations"] == {old[:-3]: row["owner"] for old, row in V7["interfaces"].items()}
    for old, owner in V7["relocations"].items():
        assert LAYOUT["relocations"][old] == owner
        assert old not in LAYOUT["grandfathered_root_python"]
        assert old not in LAYOUT["compatibility_entrypoints"]
        assert not (ROOT / old).exists() and importlib.util.find_spec(old[:-3]) is None
    for old, row in V7["interfaces"].items():
        if old in RETIRED:
            assert RETIRED[old] == row["owner"] and not (ROOT / old).exists(), old
            continue
        assert old in LAYOUT["grandfathered_root_python"]
        assert old not in LAYOUT["relocations"] and old not in LAYOUT["compatibility_entrypoints"]
        statement, = ast.parse((ROOT / old).read_bytes()).body
        assert isinstance(statement, ast.ImportFrom) and not statement.level
        assert statement.module == row["owner"][:-3].replace("/", ".")
        exports = {alias.name for alias in statement.names}
        for path in row["required_by"]:
            required = {alias.name for node in ast.walk(ast.parse((ROOT / path).read_bytes()))
                        if isinstance(node, ast.ImportFrom) and node.module == old[:-3]
                        for alias in node.names}
            assert required and required <= exports, path


_V7_PROBE = r"""
import importlib
from pathlib import Path
import sys

root = Path(sys.argv[1])
sys.path.insert(0, str(root))
from tools.replay.market_data_recovery import recovery_replay, session_registry_gap_reconciliation
from tools.replay.official_financial_evidence import owner_focus_core_financial_panel_coverage
assert recovery_replay.ROOT == owner_focus_core_financial_panel_coverage.ROOT == root
assert recovery_replay.RecoveryWriter.__module__ == recovery_replay.__name__
from stocklookup_core.decision import dashboard_session_companions as companions
from stocklookup_core.acquisition import feedback_publication_lock as locks
sys.path.insert(0, str(root / "tests"))
from _historical_names import execute_source
historical = execute_source("import feedback_publication_lock", "<v7>").feedback_publication_lock
# dashboard_session_companions was retired by Macro B: no root module, owner-named classes.
import importlib.util
assert importlib.util.find_spec("dashboard_session_companions") is None
for interface, owner in ((historical, locks),):
    for name, obj in vars(interface).items():
        if not name.startswith("__"):
            assert obj is getattr(owner, name), name
for cls in (companions.SessionCompanionPlan, companions.DashboardSessionCompanionError):
    assert cls.__module__ == companions.__name__
    assert getattr(importlib.import_module(cls.__module__), cls.__name__) is cls
assert historical._held is locks._held
assert historical.publication_lock is locks.publication_lock
assert historical.publication_locks is locks.publication_locks
"""


def test_v7_cold_imports_and_historical_identity_from_foreign_cwd(tmp_path):
    import subprocess
    import sys

    subprocess.run([sys.executable, "-B", "-c", _V7_PROBE, str(ROOT)], cwd=tmp_path, check=True)


V8 = json.loads((ROOT / "tests/fixtures/root_consolidation_v8/relocations.json").read_bytes())


def test_v8_owners_and_required_historical_interfaces():
    wave = LAYOUT["root_consolidation_v8"]
    assert len(V8["relocations"]) == 10 and len(V8["interfaces"]) == 13
    assert wave["relocations"] == V8["relocations"]
    assert wave["retained_historical_interfaces"] == list(V8["interfaces"])
    assert wave["consolidations"] == {old[:-3]: row["owner"] for old, row in V8["interfaces"].items()}
    for old, owner in V8["relocations"].items():
        assert LAYOUT["relocations"][old] == owner
        assert old not in LAYOUT["grandfathered_root_python"]
        assert old not in LAYOUT["compatibility_entrypoints"]
        assert not (ROOT / old).exists() and importlib.util.find_spec(old[:-3]) is None
    for old, row in V8["interfaces"].items():
        if old in RETIRED:
            assert RETIRED[old] == row["owner"] and not (ROOT / old).exists(), old
            owner = row["owner"][:-3].replace("/", ".")
            for path in row["required_by"]:
                nodes = list(ast.walk(ast.parse((ROOT / LAYOUT["relocations"].get(path, path)).read_bytes())))
                imports = {a.name for n in nodes if isinstance(n, ast.Import) for a in n.names}
                imports.update(n.module for n in nodes if isinstance(n, ast.ImportFrom))
                imports.update(f"{n.module}.{a.name}" for n in nodes if isinstance(n, ast.ImportFrom)
                               and not n.level for a in n.names)
                assert owner in imports and old[:-3] not in imports, path
            continue
        assert old in LAYOUT["grandfathered_root_python"] and old not in LAYOUT["relocations"]
        statement, = ast.parse((ROOT / old).read_bytes()).body
        assert isinstance(statement, ast.ImportFrom) and not statement.level
        assert statement.module == row["owner"][:-3].replace("/", ".")
        exports = {a.name for a in statement.names if not a.asname}
        assert "*" not in exports and row["required_by"]
        for path in row["required_by"]:
            # A required importer may itself move into its package; its import must not change.
            nodes = list(ast.walk(ast.parse((ROOT / LAYOUT["relocations"].get(path, path)).read_bytes())))
            names = {a.name for n in nodes if isinstance(n, ast.ImportFrom) and n.module == old[:-3]
                     for a in n.names}
            assert names or any(a.name == old[:-3] for n in nodes if isinstance(n, ast.Import)
                                for a in n.names), path
            assert names <= exports, (path, names - exports)


def test_v8_foreign_cwd_interface_identity(tmp_path):
    import subprocess
    import sys

    script = r"""
import importlib, json, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
rows = json.loads(Path(sys.argv[2]).read_bytes())["interfaces"]
sys.path.insert(0, sys.argv[1] + "/tests")
from _historical_names import historical_name_map
retired = {name + ".py" for name in historical_name_map()}
for old, row in rows.items():
    if old in retired:
        continue  # covered by test_historical_resolver_is_scoped_and_binds_current_objects
    legacy = importlib.import_module(old[:-3])
    owner = importlib.import_module(row["owner"][:-3].replace("/", "."))
    for name, value in vars(legacy).items():
        if not name.startswith("__"):
            assert getattr(owner, name) is value, (old, name)
"""
    fixture = ROOT / "tests/fixtures/root_consolidation_v8/relocations.json"
    subprocess.run([sys.executable, "-B", "-c", script, str(ROOT), str(fixture)], cwd=tmp_path, check=True)


def test_legacy_publisher_owner_has_no_remote_control_plane():
    row = V8["interfaces"]["dashboard_release_publisher.py"]
    source = (ROOT / row["owner"]).read_text(encoding="utf-8")
    implementation = source[source.index("def publish_dashboard_release("):]
    assert "LEGACY_DASHBOARD_PUBLISHER_REMOTE_DISABLED" in implementation
    assert '"git", "push"' not in implementation


V9 = json.loads((ROOT / "tests/fixtures/root_consolidation_v9/relocations.json").read_bytes())


def test_v9_relocations_leave_no_root_path_shim_or_pinned_caller():
    """V9: no frozen, launcher or historically executed caller, so every root path retires."""
    wave = LAYOUT["root_consolidation_v9"]
    launch = json.loads((ROOT / "config/daily_path_launchers.json").read_text(encoding="utf-8"))
    pinned = {item["path"] for item in launch["targets"]} | set(launch["python_callers"])
    pinned |= set(launch.get("non_python_callers", {}))
    pinned |= set(json.loads((ROOT / "tests/fixtures/e2e3_frozen_sources.json").read_text(encoding="utf-8"))["source_sha256_lf"])
    assert wave["relocations"] == V9["relocations"] and len(V9["relocations"]) == 17
    assert wave["retained_historical_interfaces"] == [] and V9["interfaces"] == {}
    for old, new in V9["relocations"].items():
        assert LAYOUT["relocations"][old] == new
        assert old not in LAYOUT["grandfathered_root_python"] and old not in LAYOUT["compatibility_entrypoints"]
        assert old not in pinned and new not in pinned, old
        assert not (ROOT / old).exists() and importlib.util.find_spec(old[:-3]) is None, old
        assert Path(importlib.util.find_spec(new[:-3].replace("/", ".")).origin) == ROOT / new
        if new.startswith("tools/replay/"):
            assert new.count("/") == 3, new
        else:
            assert new.startswith("stocklookup_core/") and new.count("/") == 2, new
    package = ROOT / "tools/replay/legacy_provider_sync/__init__.py"
    body = ast.parse(package.read_text(encoding="utf-8")).body
    assert len(body) == 1 and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant)


_V9_PROBE = r"""
import importlib, json, sys
from pathlib import Path
root = Path(sys.argv[1])
sys.path.insert(0, str(root))
rows = json.loads(Path(sys.argv[2]).read_bytes())["relocations"]
for old, new in rows.items():
    module = importlib.import_module(new[:-3].replace("/", "."))
    assert Path(module.__file__).resolve() == (root / new).resolve(), new
from tools.replay.legacy_provider_sync import bctc_sync, shareholders_sync
assert bctc_sync.ROOT_DIR == root and bctc_sync.OUT_DIR == root / "data_bctc"
assert shareholders_sync.ROOT == root
assert shareholders_sync.PIPELINE_CONFIG_PATH == root / "config" / "shareholder_pipeline.json"
import provider_execution_guard as guard
for name in ("bctc_sync._finance", "shareholders_sync._provider_payload", "index_constituents_sync.fetch_current_payload"):
    assert guard.OPERATIONS[name].treatment == guard.TREATMENT_RETIRED_PROVIDER, name
"""


def test_v9_cold_imports_keep_checkout_root_from_foreign_cwd(tmp_path):
    import subprocess
    import sys

    fixture = ROOT / "tests/fixtures/root_consolidation_v9/relocations.json"
    subprocess.run([sys.executable, "-B", "-c", _V9_PROBE, str(ROOT), str(fixture)], cwd=tmp_path, check=True)
