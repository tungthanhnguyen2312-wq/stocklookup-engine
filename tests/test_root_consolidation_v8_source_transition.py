"""Compare V8 owners with the LF-pinned V7 predecessor, including the V7 overlap."""
import ast
import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "tests/fixtures/root_consolidation_v7"
WAVE = json.loads((ROOT / "config/repository_layout.json").read_bytes())["root_consolidation_v8"]
OWNERS = {**WAVE["relocations"], **{k + ".py": v for k, v in WAVE["consolidations"].items()}}
IMPORTS = {path[:-3]: owner[:-3].replace("/", ".") for path, owner in OWNERS.items()}
_MACRO_B = json.loads((ROOT / "config/repository_layout.json").read_bytes()).get("root_consolidation_macro_b", {})
IMPORTS.update({old[:-3]: new[:-3].replace("/", ".") for old, new in
                {**_MACRO_B.get("relocations", {}), **_MACRO_B.get("retired_historical_interfaces", {})}.items()})
IMPORTS.update(
    freshness_history="stocklookup_core.evidence.freshness_history",
    entity_classification_contract="stocklookup_core.evidence.entity_classification_contract",
    official_source_registry="stocklookup_core.evidence.official_source_registry",
    atomic_io="stocklookup_core.acquisition.artifact_io",
)


def _expected(old):
    source = (ARCHIVE / (old + ".txt")).read_text(encoding="utf-8")
    if old == "dashboard_release_publisher.py":
        # V7 already redirected this import before V8 moved the publisher.
        source = source.replace("from dashboard_session_companions import",
                                "from stocklookup_core.decision.dashboard_session_companions import")
    assert hashlib.sha256(source.encode()).hexdigest() == WAVE["source_sha256_lf"][old]
    if old == "dashboard_release_publisher.py":
        source = source.replace("Path(__file__).resolve().parent", "Path(__file__).resolve().parents[2]")
    if old == "first_real_session_acceptance.py":
        source = source.replace("Path(__file__).parent/", "Path(__file__).parents[3]/")
    if old == "owner_daily_progress.py":
        source = source.replace("import subprocess\n", "import subprocess\nimport sys\n", 1)
        source = source.replace('        self.run_output_bytes = _path_size(self.run_output_paths)', '''        historical = sys.modules.get("owner_daily_progress")
        size = getattr(historical, "_path_size", _path_size)
        self.run_output_bytes = size(self.run_output_paths)''')
        source = source.replace('        telemetry = progress_from_environment(session=session)', '''        historical = sys.modules.get("owner_daily_progress")
        factory = getattr(historical, "progress_from_environment", progress_from_environment)
        telemetry = factory(session=session)''')
    if old == "field_temporal_contract.py":
        source = source.replace("        return stable_id({", '''        import sys
        historical = sys.modules.get("field_temporal_contract")
        digest = getattr(historical, "stable_id", _original_stable_id)
        if digest is _original_stable_id:
            digest = stable_id
        return digest({''')
        source += "\n_original_stable_id = stable_id\n"
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module in IMPORTS:
            node.module = IMPORTS[node.module]
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name in IMPORTS:
                    alias.asname = alias.asname or alias.name
                    alias.name = IMPORTS[alias.name]
    if old in WAVE["retained_historical_interfaces"]:
        for cls in [node for node in tree.body if isinstance(node, ast.ClassDef)]:
            tree.body.extend(ast.parse(f"{cls.name}.__module__ = {old[:-3]!r}").body)
    return tree


def test_v8_exact_implementation_parity():
    assert set(OWNERS) == set(WAVE["source_sha256_lf"])
    for old, new in OWNERS.items():
        assert ast.dump(_expected(old)) == ast.dump(ast.parse((ROOT / new).read_bytes())), old
