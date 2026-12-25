"""Phase 2-B capacity successor: exact predecessor conservation and added-source pins."""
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
NAME = "phase2b_engine_observations_corrective"
ARCHIVE = ROOT / "tests/fixtures/phase2b_engine_observations_v1_sources"
OFFLINE = (
    "stocklookup_core/financial/statement_line_observations.py",
    "stocklookup_core/financial/statement_note_observations.py",
    "tools/golden_benchmark_engine_runner.py",
)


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
    assert correction["predecessor_corrective"] == "compaction_location_fingerprint_corrective"
    assert correction["changed_source_paths"] == [] and correction["prior_source_sha256_lf"] == {}
    assert tuple(correction["added_source_paths"]) == OFFLINE
    prior = peel_one(receipt, NAME)
    assert receipt_bytes(prior) == archived_receipt_bytes(ROOT, NAME)
    for name, digest in correction["added_source_sha256_lf"].items():
        assert receipt["source_sha256"][name] == digest
    assert correction["new_capacity_measurement"] is correction["whole_daily_requalification"] is False
    assert correction["release_authority"] == "NOT_GRANTED"
    for key in ("iid_max_bytes", "qualified_iid", "measurement_basis"):
        assert prior[key] == receipt[key]


def test_live_source_matches_added_pin_when_last():
    receipt = json.loads((ROOT / "config/owner_daily_capacity_qualification.json").read_bytes())
    if list(receipt)[-1] != NAME:
        return
    for name, digest in receipt[NAME]["added_source_sha256_lf"].items():
        assert sha((ROOT / name).read_bytes()) == digest


def test_offline_observers_stay_outside_daily_imports():
    """Only the observers and their runner reference each other; no Daily-path source imports them."""
    stems = ("statement_line_observations", "statement_note_observations", "golden_benchmark_engine_runner")
    for path in ROOT.rglob("*.py"):
        rel = path.relative_to(ROOT).as_posix()
        if rel.startswith(("tests/", ".")) or rel in OFFLINE or "/." in rel:
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        assert not any(stem in text for stem in stems), rel
