"""Staged V7 and V8 sources bind both sides of the pending capacity transition."""
import ast
import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "tests/fixtures/root_consolidation_v7"
BLOCK = json.loads((ARCHIVE / "PENDING_CAPACITY_CORRECTIVE.json").read_bytes())
WAVE = json.loads((ROOT / "config/repository_layout.json").read_bytes())["root_consolidation_v7"]


V8 = json.loads((ROOT / "config/repository_layout.json").read_bytes())["root_consolidation_v8"]
_LAYOUT = json.loads((ROOT / "config/repository_layout.json").read_bytes())
MACRO_B = _LAYOUT.get("root_consolidation_macro_b", {})
MACRO_A_IMPORTS = {old[:-3]: new[:-3].replace("/", ".") for old, new in [
    *_LAYOUT["root_consolidation_macro_a"]["retired_historical_interfaces"].items(),
    *_LAYOUT["root_consolidation_macro_b5"]["relocations"].items(),
    *_LAYOUT["root_consolidation_macro_b4"]["relocations"].items(),
    *_LAYOUT["root_consolidation_macro_b3"]["relocations"].items(),
    *_LAYOUT["root_consolidation_macro_b3"]["retired_historical_interfaces"].items(),
    *_LAYOUT["root_consolidation_macro_b2"]["relocations"].items(),
    *_LAYOUT["root_consolidation_macro_b2"]["retired_historical_interfaces"].items(),
    *MACRO_B.get("relocations", {}).items(), *MACRO_B.get("retired_historical_interfaces", {}).items()]}
from tools.migrate_root_imports import migrate_source  # noqa: E402
from _capacity_receipt_chain import archived_source_bytes, later_archived_source_bytes, peel_standard_source  # noqa: E402


def _prior(path):
    return ARCHIVE / (path.replace("/", "__") + ".txt")


def _sha(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


V9_ARCHIVE = ROOT / "tests/fixtures/root_consolidation_v9"
V9 = json.loads((V9_ARCHIVE / "relocations.json").read_bytes())


def _sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def _live_bytes(path) -> bytes:
    """A later wave's archived predecessor stands in for a source that wave changed or retired."""
    if path == "tools/replay/market_data_recovery/cross_sectional_export.py":
        return archived_source_bytes(ROOT, "major_consolidation_20261215_corrective", path)
    if path in V9["relocations"]:
        return (V9_ARCHIVE / (path + ".txt")).read_bytes()
    if path in V9["prior_source_sha256_lf"]:
        return (V9_ARCHIVE / (path.replace("/", "__") + ".txt")).read_bytes()
    receipt = json.loads((ROOT / "config/owner_daily_capacity_qualification.json").read_bytes())
    v13_name = "major_consolidation_v13_pit_ca_20261215_corrective"
    if path in receipt[v13_name].get("prior_source_sha256_lf", {}) or path in receipt[v13_name].get("removed_source_sha256_lf", {}):
        return archived_source_bytes(ROOT, v13_name, path, receipt=receipt)
    later = later_archived_source_bytes(ROOT, path, v13_name)
    if later is not None:
        return later
    return (ROOT / path).read_bytes()


def test_pending_capacity_corrective_pins_archive_and_live_sources():
    assert BLOCK["status"] == "PENDING_INTEGRATION_NOT_APPLIED"
    assert BLOCK["release_authority"] == "NOT_GRANTED"
    assert BLOCK["new_capacity_measurement"] is BLOCK["whole_daily_requalification"] is False
    assert BLOCK["base_commit"] == WAVE["base"]
    assert ROOT / BLOCK["source_archive"] == ARCHIVE
    changed = set(BLOCK["changed_source_paths"])
    removed = set(BLOCK["removed_source_paths"])
    added = set(BLOCK["added_source_paths"])
    assert BLOCK["proposed_name"] == "root_consolidation_v7_v8_corrective"
    assert removed == set(WAVE["relocations"]) | set(V8["relocations"])
    assert added == {path for wave in (WAVE, V8) for group in ("relocations", "consolidations")
                     for path in wave[group].values()}
    assert set(V8["retained_historical_interfaces"]) <= changed
    assert len(added) == 28 and len(removed) == 13
    assert not changed & (added | removed)
    assert set(WAVE["retained_historical_interfaces"]) | {"config/repository_layout.json"} <= changed
    prior = BLOCK["prior_source_sha256_lf"]
    active = BLOCK["active_source_sha256_lf"]
    assert set(prior) == changed | removed
    assert set(active) == changed | added
    assert BLOCK["added_source_sha256_lf"] == {p: active[p] for p in added}
    assert WAVE["source_sha256_lf"] == {p: prior[p] for p in set(WAVE["relocations"]) | set(WAVE["retained_historical_interfaces"])}
    assert set(ARCHIVE.glob("*.txt")) == {_prior(p) for p in prior}
    assert prior == {p: _sha(_prior(p)) for p in prior}
    assert active == {p: _sha_bytes(_live_bytes(p)) for p in active}
    assert all(not (ROOT / p).exists() for p in removed)

    receipt = json.loads((ROOT / "config/owner_daily_capacity_qualification.json").read_bytes())
    from _capacity_receipt_chain import peel_standard_successors
    receipt = peel_standard_successors(receipt, keep=(BLOCK["proposed_name"],))
    pins = receipt["source_sha256"]
    # Accept a complete predecessor or a complete applied transition, never mixed pins.
    expected = active if BLOCK["proposed_name"] in receipt else prior
    assert {p: pins[p] for p in changed | added | removed if p in pins} == expected


def test_v7_implementation_parity():
    owners = {**WAVE["relocations"], **{k + ".py": v for k, v in WAVE["consolidations"].items()}}
    for old, new in owners.items():
        expected = _prior(old).read_text(encoding="utf-8")
        if old in {"recovery_replay.py", "owner_focus_core_financial_panel_coverage.py"}:
            expected = expected.replace("Path(__file__).resolve().parent", "Path(__file__).resolve().parents[3]")
        if old == "recovery_replay.py":
            expected = expected.replace("from mva_exact_session_snapshot import",
                                        "from stocklookup_core.evidence.mva_exact_session_snapshot import")
        if old == "dashboard_session_companions.py":
            expected = expected.replace("from atomic_io import", "from stocklookup_core.acquisition.artifact_io import")
            if old not in MACRO_B.get("retired_historical_interfaces", {}):
                expected += '\nDashboardSessionCompanionError.__module__ = "dashboard_session_companions"'
                expected += '\nSessionCompanionPlan.__module__ = "dashboard_session_companions"'
        # Later waves' import-only migrations (tools/migrate_root_imports.py) apply on top.
        expected = migrate_source(expected, MACRO_A_IMPORTS)
        # A later standard capacity successor that changed the file is peeled with its own
        # digest-verified archive, so parity still binds V7 to the exact live bytes.
        live = peel_standard_source(ROOT, new, (ROOT / new).read_bytes(), after="venue_transfer_corrective")
        assert ast.dump(ast.parse(expected)) == ast.dump(ast.parse(live)), old
