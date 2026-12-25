"""2026-12-07 compaction location-fingerprint successor: exact predecessor conservation and source pins."""
import hashlib
import json
from pathlib import Path

from _capacity_receipt_chain import (
    STANDARD_SUCCESSORS,
    archived_receipt_bytes,
    archived_source_bytes,
    peel_one,
    receipt_bytes,
)

ROOT = Path(__file__).resolve().parents[1]
NAME = "compaction_location_fingerprint_corrective"
ARCHIVE = ROOT / "tests/fixtures/compaction_location_fingerprint_v1_sources"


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
    assert correction["predecessor_corrective"] == "phase1b_private_surface_corrective"
    before_bytes = archived_receipt_bytes(ROOT, NAME)
    prior = peel_one(receipt, NAME)
    assert receipt_bytes(prior) == before_bytes.replace(b"\r\n", b"\n")
    for name, digest in correction["prior_source_sha256_lf"].items():
        assert sha(archived_source_bytes(ROOT, NAME, name)) == digest
    for name, digest in correction["active_source_sha256_lf"].items():
        assert receipt["source_sha256"][name] == digest
    assert correction["new_capacity_measurement"] is correction["whole_daily_requalification"] is False
    assert correction["release_authority"] == "NOT_GRANTED"
    for key in ("iid_max_bytes", "qualified_iid", "measurement_basis"):
        assert prior[key] == receipt[key]


def test_live_source_matches_active_pin_when_last():
    receipt = json.loads((ROOT / "config/owner_daily_capacity_qualification.json").read_bytes())
    if list(receipt)[-1] != NAME:
        return
    for name, digest in receipt[NAME]["active_source_sha256_lf"].items():
        assert sha((ROOT / name).read_bytes()) == digest
