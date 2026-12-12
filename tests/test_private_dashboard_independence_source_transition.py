"""Private dashboard independence capacity successor: exact predecessor conservation and source pins."""
import hashlib
import json
from pathlib import Path

from _capacity_receipt_chain import STANDARD_SUCCESSORS, peel_one, receipt_bytes
from tools import check_owner_daily_host_preflight as preflight

ROOT = Path(__file__).resolve().parents[1]
NAME = "private_dashboard_independence_corrective"
ARCHIVE = ROOT / "tests/fixtures/private_dashboard_independence_v1_sources"
CHANGED = [
    "tools/run_owner_daily.py",
    "stocklookup_core/decision/private_owner_surface.py",
    "stocklookup_core/decision/vowner_fundamental_trends.py",
    "stocklookup_core/decision/vowner_research_screen.py",
    "stocklookup_core/decision/private_local_valuation_index.py",
    "tools/open_private_dashboard.py",
    "config/daily_path_launchers.json",
]
ADDED = []


def sha(data: bytes) -> str:
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def test_corrective_conserves_predecessor_and_all_bounds():
    receipt = json.loads((ROOT / "config/owner_daily_capacity_qualification.json").read_bytes())
    assert NAME in STANDARD_SUCCESSORS
    names = list(receipt)
    index = names.index(NAME)
    assert names[index + 1:] == list(STANDARD_SUCCESSORS[STANDARD_SUCCESSORS.index(NAME) + 1:])[:len(names) - index - 1]
    for later in reversed(names[index + 1:]):
        receipt = peel_one(receipt, later)
    correction = receipt[NAME]
    assert correction["predecessor_corrective"] == "lean_daily_phase2b_corrective"
    assert correction["changed_source_paths"] == CHANGED
    assert correction["added_source_paths"] == ADDED
    assert correction["source_archive"] == ARCHIVE.relative_to(ROOT).as_posix() + "/"
    assert set(correction["prior_source_sha256_lf"]) == set(correction["active_source_sha256_lf"]) == set(CHANGED)
    assert correction["added_source_sha256_lf"] == {}
    prior = peel_one(receipt, NAME)
    before = (ARCHIVE / "owner_daily_capacity_qualification.json.txt").read_bytes().replace(b"\r\n", b"\n")
    assert receipt_bytes(prior) == before
    for name, digest in correction["prior_source_sha256_lf"].items():
        assert sha((ARCHIVE / (name.replace("/", "__") + ".txt")).read_bytes()) == digest
        assert prior["source_sha256"][name] == digest
    for name, digest in {**correction["active_source_sha256_lf"], **correction["added_source_sha256_lf"]}.items():
        assert receipt["source_sha256"][name] == digest
    assert correction["new_capacity_measurement"] is correction["whole_daily_requalification"] is False
    assert correction["release_authority"] == "NOT_GRANTED"
    for key in ("iid_max_bytes", "qualified_iid", "measurement_basis"):
        assert prior[key] == receipt[key]


def test_live_sources_match_active_and_added_pins_when_last():
    receipt = json.loads((ROOT / "config/owner_daily_capacity_qualification.json").read_bytes())
    if list(receipt)[-1] != NAME:
        return
    pins = {**receipt[NAME]["active_source_sha256_lf"], **receipt[NAME]["added_source_sha256_lf"]}
    for name, digest in pins.items():
        assert sha((ROOT / name).read_bytes()) == digest
    assert preflight.capacity_qualification(ROOT)["source_matches"] is True
