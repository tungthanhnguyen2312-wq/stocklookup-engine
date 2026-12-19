"""Compare V8 owners with the LF-pinned V7 predecessor, including the V7 overlap."""
import ast
import hashlib
import json
from pathlib import Path

from tools.verify_retention_reader_transition import peel_standard_source


ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "tests/fixtures/root_consolidation_v7"
WAVE = json.loads((ROOT / "config/repository_layout.json").read_bytes())["root_consolidation_v8"]
OWNERS = {**WAVE["relocations"], **{k + ".py": v for k, v in WAVE["consolidations"].items()}}
IMPORTS = {path[:-3]: owner[:-3].replace("/", ".") for path, owner in OWNERS.items()}
_LAYOUT = json.loads((ROOT / "config/repository_layout.json").read_bytes())
_MACRO_B = _LAYOUT["root_consolidation_macro_b"]
_B3 = _LAYOUT["root_consolidation_macro_b3"]
_B2 = _LAYOUT["root_consolidation_macro_b2"]
IMPORTS.update({old[:-3]: new[:-3].replace("/", ".") for old, new in
                {**_LAYOUT["root_consolidation_macro_b5"]["relocations"], **_LAYOUT["root_consolidation_macro_b4"]["relocations"], **_B3["relocations"], **_B3["retired_historical_interfaces"], **_B2["relocations"], **_B2["retired_historical_interfaces"], **_MACRO_B.get("relocations", {}), **_MACRO_B.get("retired_historical_interfaces", {})}.items()})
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
    # B2 retired the progress and temporal patch indirection along with their flat interfaces.
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module in IMPORTS:
            node.module = IMPORTS[node.module]
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name in IMPORTS:
                    alias.asname = alias.asname or alias.name
                    alias.name = IMPORTS[alias.name]
    if old in WAVE["retained_historical_interfaces"] and old not in (_B2["retired_historical_interfaces"] | _B3["retired_historical_interfaces"]):
        for cls in [node for node in tree.body if isinstance(node, ast.ClassDef)]:
            tree.body.extend(ast.parse(f"{cls.name}.__module__ = {old[:-3]!r}").body)
    return tree


def test_v8_exact_implementation_parity():
    assert set(OWNERS) == set(WAVE["source_sha256_lf"])
    for old, new in OWNERS.items():
        # A later standard capacity successor that changed the file is peeled with its own
        # digest-verified archive, so parity still binds V8 to the exact live bytes.
        live = peel_standard_source(ROOT, new, (ROOT / new).read_bytes(), after="observer_bounds_corrective")
        assert ast.dump(_expected(old)) == ast.dump(ast.parse(live)), old
