"""Staged V7 sources bind both sides of the pending capacity transition."""
import ast
import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "tests/fixtures/root_consolidation_v7"
BLOCK = json.loads((ARCHIVE / "PENDING_CAPACITY_CORRECTIVE.json").read_bytes())
WAVE = json.loads((ROOT / "config/repository_layout.json").read_bytes())["root_consolidation_v7"]


def _prior(path):
    return ARCHIVE / (path.replace("/", "__") + ".txt")


def _sha(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def test_pending_capacity_corrective_pins_archive_and_live_sources():
    assert BLOCK["status"] == "PENDING_INTEGRATION_NOT_APPLIED"
    assert BLOCK["release_authority"] == "NOT_GRANTED"
    assert BLOCK["new_capacity_measurement"] is BLOCK["whole_daily_requalification"] is False
    assert BLOCK["base_commit"] == WAVE["base"]
    assert ROOT / BLOCK["source_archive"] == ARCHIVE
    changed = set(BLOCK["changed_source_paths"])
    removed = set(BLOCK["removed_source_paths"])
    added = set(BLOCK["added_source_paths"])
    assert removed == set(WAVE["relocations"])
    assert added == set(WAVE["relocations"].values()) | set(WAVE["consolidations"].values())
    assert not changed & (added | removed)
    assert set(WAVE["retained_historical_interfaces"]) | {"config/repository_layout.json"} <= changed
    prior = BLOCK["prior_source_sha256_lf"]
    active = BLOCK["active_source_sha256_lf"]
    assert set(prior) == changed | removed
    assert set(active) == changed | added
    assert BLOCK["added_source_sha256_lf"] == {p: active[p] for p in added}
    assert WAVE["source_sha256_lf"] == {p: prior[p] for p in removed | set(WAVE["retained_historical_interfaces"])}
    assert set(ARCHIVE.glob("*.txt")) == {_prior(p) for p in prior}
    assert prior == {p: _sha(_prior(p)) for p in prior}
    assert active == {p: _sha(ROOT / p) for p in active}
    assert all(not (ROOT / p).exists() for p in removed)

    receipt = json.loads((ROOT / "config/owner_daily_capacity_qualification.json").read_bytes())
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
        if old == "dashboard_session_companions.py":
            expected = expected.replace("from atomic_io import", "from stocklookup_core.acquisition.artifact_io import")
            expected += '\nDashboardSessionCompanionError.__module__ = "dashboard_session_companions"'
            expected += '\nSessionCompanionPlan.__module__ = "dashboard_session_companions"'
        assert ast.dump(ast.parse(expected)) == ast.dump(ast.parse((ROOT / new).read_bytes())), old
