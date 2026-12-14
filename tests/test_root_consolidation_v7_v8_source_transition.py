"""Preserve the exact receipt across the consolidated rehearsal's source moves."""
import hashlib
import json
import subprocess
from pathlib import Path

from _capacity_receipt_chain import STANDARD_SUCCESSORS, peel_one, peel_standard_successors, receipt_bytes
from tools import check_owner_daily_host_preflight as preflight

ROOT = Path(__file__).resolve().parents[1]
NAME = "root_consolidation_v7_v8_corrective"
RECEIPT = "config/owner_daily_capacity_qualification.json"


def sha(data):
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def test_root_consolidation_v7_v8_corrective_exact_chain_and_history():
    live = json.loads((ROOT / RECEIPT).read_bytes())
    receipt = peel_standard_successors(live, keep=(NAME,))
    assert list(receipt)[-1] == NAME
    correction = receipt[NAME]
    assert correction["predecessor_corrective"] == "private_dashboard_independence_corrective"
    assert STANDARD_SUCCESSORS[STANDARD_SUCCESSORS.index(NAME) - 1] == correction["predecessor_corrective"]
    assert correction["new_capacity_measurement"] is correction["whole_daily_requalification"] is False
    assert correction["release_authority"] == "NOT_GRANTED"
    prior = peel_one(receipt, NAME)
    archive = ROOT / correction["source_archive"]
    expected = subprocess.check_output(["git", "show", correction["base_commit"] + ":" + RECEIPT], cwd=ROOT)
    assert receipt_bytes(prior) == expected == (
        archive / "owner_daily_capacity_qualification.json.txt").read_bytes().replace(b"\r\n", b"\n")
    before, after = prior["source_sha256"], receipt["source_sha256"]
    changed = sorted(k for k in before.keys() & after.keys() if before[k] != after[k])
    added = sorted(after.keys() - before.keys())
    removed = {k: i for i, k in enumerate(before) if k not in after}
    assert correction["changed_source_paths"] == changed
    assert correction["added_source_paths"] == added
    assert correction["removed_source_positions"] == removed
    assert correction["removed_source_sha256_lf"] == {k: before[k] for k in removed}
    assert correction["prior_source_sha256_lf"] == {k: before[k] for k in changed}
    assert correction["active_source_sha256_lf"] == {k: after[k] for k in changed}
    assert correction["added_source_sha256_lf"] == {k: after[k] for k in added}
    moves = {}
    for wave in ("v7", "v8"):
        fixture = ROOT / f"tests/fixtures/root_consolidation_{wave}_relocations.json"
        moves.update(json.loads(fixture.read_bytes())["relocations"])
    assert moves.keys() == removed.keys()
    assert set(moves.values()) <= set(added)
    for path in [*changed, *removed]:
        assert sha((archive / (path.replace("/", "__") + ".txt")).read_bytes()) == before[path]
    if list(live)[-1] == NAME:
        assert preflight.capacity_qualification(ROOT)["source_matches"] is True
