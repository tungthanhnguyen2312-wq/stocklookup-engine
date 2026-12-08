"""L2 current share basis capacity successor: exact predecessor conservation and source pins."""
import hashlib
import json
from pathlib import Path

from _capacity_receipt_chain import STANDARD_SUCCESSORS, peel_one, receipt_bytes

ROOT = Path(__file__).resolve().parents[1]
NAME = "l2_current_share_basis_corrective"
ARCHIVE = ROOT / "tests/fixtures/l2_current_share_basis_v1_sources"
CHANGED = ["market_wide_current_shares_resolver.py",
           "stocklookup_core/evidence/corporate_action_events.py",
           "stocklookup_core/valuation/market_wide_current_valuation_input_scaleout.py",
           "stocklookup_core/decision/private_local_valuation_index.py",
           "config/official_source_registry.json"]


def sha(data):
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def test_corrective_conserves_predecessor_and_all_bounds():
    receipt = json.loads((ROOT / "config/owner_daily_capacity_qualification.json").read_bytes())
    names = list(receipt)
    index = names.index(NAME)
    assert names[index + 1:] == list(STANDARD_SUCCESSORS[STANDARD_SUCCESSORS.index(NAME) + 1:])[:len(names) - index - 1]
    for later in reversed(names[index + 1:]):
        receipt = peel_one(receipt, later)
    correction = receipt[NAME]
    assert correction["predecessor_corrective"] == "l1_private_local_valuation_corrective"
    assert correction["changed_source_paths"] == CHANGED
    assert correction["added_source_paths"] == [] and correction["added_source_sha256_lf"] == {}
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


def test_only_the_vsdc_flag_line_changes_in_the_registry():
    prior = (ARCHIVE / "config__official_source_registry.json.txt").read_bytes()
    live = (ROOT / "config/official_source_registry.json").read_bytes().replace(b"\r\n", b"\n")
    off = b'"feature_flags": {"vsdc_hose_share_staleness_prototype": false},'
    on = b'"feature_flags": {"vsdc_hose_share_staleness_prototype": true},'
    assert prior.count(off) == 1 and live == prior.replace(off, on, 1)
