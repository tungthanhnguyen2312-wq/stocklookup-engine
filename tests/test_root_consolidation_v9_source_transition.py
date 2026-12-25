"""V9 owners equal their LF-pinned predecessors; in-place callers change only relocated import lines."""
import ast
import hashlib
import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "tests/fixtures/root_consolidation_v9"
FIXTURE = json.loads((ARCHIVE / "relocations.json").read_bytes())
WAVE = json.loads((ROOT / "config/repository_layout.json").read_bytes())["root_consolidation_v9"]
DOTTED = {old[:-3]: new[:-3].replace("/", ".") for old, new in WAVE["relocations"].items()}
# Later reviewed waves rewrite the same import lines to their own owners (Macro B relocations
# and retirements); V9's own mapping keeps precedence.
_LAYOUT = json.loads((ROOT / "config/repository_layout.json").read_bytes())
_MACRO_B = _LAYOUT["root_consolidation_macro_b"]
_B3 = _LAYOUT["root_consolidation_macro_b3"]
_B2 = _LAYOUT["root_consolidation_macro_b2"]
DOTTED = {**{old[:-3]: new[:-3].replace("/", ".") for old, new in
             {**_LAYOUT["root_consolidation_macro_b5"]["relocations"], **_LAYOUT["root_consolidation_macro_b4"]["relocations"], **_B3["relocations"], **_B3["retired_historical_interfaces"], **_B2["relocations"], **_B2["retired_historical_interfaces"], **_MACRO_B.get("relocations", {}), **_MACRO_B.get("retired_historical_interfaces", {})}.items()},
          **DOTTED}
# The two replay-surface modules that resolve the checkout from their own path.
CHECKOUT_ROOT_IDIOM = {"bctc_sync.py", "shareholders_sync.py"}


def _sha(data: bytes) -> str:
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def _retarget(tree: ast.Module) -> ast.Module:
    """Apply exactly the reviewed rewrite: an import naming a relocated root module names its owner."""
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and not node.level and node.module in DOTTED:
            node.module = DOTTED[node.module]
    for parent in ast.walk(tree):
        for field in ("body", "orelse", "finalbody", "handlers"):
            statements = getattr(parent, field, None)
            if not isinstance(statements, list):
                continue
            for index, node in enumerate(statements):
                if isinstance(node, ast.Import) and len(node.names) == 1 and node.names[0].name in DOTTED:
                    alias = node.names[0]
                    package, leaf = DOTTED[alias.name].rsplit(".", 1)
                    if alias.asname and alias.name + ".py" in (_LAYOUT["root_consolidation_macro_b5"]["relocations"] | _LAYOUT["root_consolidation_macro_b4"]["relocations"] | _B3["relocations"] | _B3["retired_historical_interfaces"]):
                        alias.name = DOTTED[alias.name]
                        continue
                    statements[index] = ast.copy_location(
                        ast.ImportFrom(module=package, names=[ast.alias(leaf, alias.asname)], level=0), node)
    return tree


def _expected_owner(old: str) -> ast.Module:
    source = (ARCHIVE / (old + ".txt")).read_text(encoding="utf-8")
    assert _sha(source.encode()) == WAVE["source_sha256_lf"][old], old
    if old in CHECKOUT_ROOT_IDIOM:
        assert source.count("Path(__file__).resolve().parent") == 1, old
        source = source.replace("Path(__file__).resolve().parent", "Path(__file__).resolve().parents[3]")
    return _retarget(ast.parse(source))


def test_v9_registry_and_fixture_agree():
    assert FIXTURE["base"] == WAVE["base"]
    assert FIXTURE["relocations"] == WAVE["relocations"]
    assert FIXTURE["interfaces"] == {} and WAVE["retained_historical_interfaces"] == []
    assert WAVE["consolidations"] == {}
    assert set(WAVE["source_sha256_lf"]) == set(WAVE["relocations"])
    families = FIXTURE["families"]
    assert sorted(m for f in families.values() for m in f["modules"]) == sorted(WAVE["relocations"])
    for family in families.values():
        for module in family["modules"]:
            assert WAVE["relocations"][module] == family["package"] + "/" + module


def test_v9_exact_implementation_parity():
    for old, new in WAVE["relocations"].items():
        live = ast.parse((ROOT / new).read_bytes())
        assert ast.dump(_expected_owner(old)) == ast.dump(live), old


def test_v9_in_place_callers_change_only_relocated_import_lines():
    prior = FIXTURE["prior_source_sha256_lf"]
    for path in FIXTURE["changed_in_place"]:
        if path == "config/repository_layout.json":
            continue
        live = (ROOT / path).read_text(encoding="utf-8").splitlines()
        archived = ARCHIVE / (path.replace("/", "__") + ".txt")
        if path in prior:
            assert _sha(archived.read_bytes()) == prior[path], path
            before = archived.read_text(encoding="utf-8").splitlines()
            assert len(before) == len(live), path
            for old_line, new_line in zip(before, live):
                if old_line == new_line:
                    continue
                name = re.match(r"\s*(?:import|from) ([A-Za-z_][A-Za-z0-9_]*)", old_line).group(1)
                assert name in DOTTED, (path, old_line)
                package, leaf = DOTTED[name].rsplit(".", 1)
                assert new_line in {
                    old_line.replace(f"from {name} import", f"from {DOTTED[name]} import", 1),
                    re.sub(rf"\bimport {name}\b", f"from {package} import {leaf}", old_line, count=1),
                }, (path, old_line, new_line)
    for path in prior:
        assert path in FIXTURE["changed_in_place"]


def test_v9_layout_predecessor_is_archived():
    prior = FIXTURE["prior_source_sha256_lf"]["config/repository_layout.json"]
    archived = (ARCHIVE / "config__repository_layout.json.txt").read_bytes()
    assert _sha(archived) == prior
    before = json.loads(archived)
    # V10's source archive preserves the exact V9 layout before retiring tactical roots.
    from _capacity_receipt_chain import archived_source_bytes, peel_standard_successors
    receipt = peel_standard_successors(json.loads((ROOT / "config/owner_daily_capacity_qualification.json").read_bytes()),
                                        keep=("major_consolidation_20261215_corrective",))
    transition = receipt["major_consolidation_20261215_corrective"]
    archived_layout = archived_source_bytes(ROOT, "major_consolidation_20261215_corrective", "config/repository_layout.json")
    assert _sha(archived_layout) == transition["prior_source_sha256_lf"]["config/repository_layout.json"]
    after = json.loads(archived_layout)
    assert "root_consolidation_v9" not in before
    assert {k: v for k, v in after.items() if k != "root_consolidation_v9"}.keys() == before.keys()
    assert set(before["grandfathered_root_python"]) - set(after["grandfathered_root_python"]) == set(WAVE["relocations"])
    assert {k: v for k, v in after["relocations"].items() if k not in before["relocations"]} == WAVE["relocations"]
