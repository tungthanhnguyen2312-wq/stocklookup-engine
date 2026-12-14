"""Capacity receipt successor for the 2026-12-15 wave (Root V9, roadmap correctives, research fields)."""
import hashlib
import json
from pathlib import Path

from _capacity_receipt_chain import peel_one, peel_standard_successors, receipt_bytes
from tools import check_owner_daily_host_preflight as preflight

NAME = "wave_20261215_consolidation_research_corrective"


def test_wave_20261215_capacity_successor_preserves_exact_predecessor():
    root = Path(__file__).resolve().parents[1]
    receipt = json.loads((root / "config/owner_daily_capacity_qualification.json").read_bytes())
    assert preflight.capacity_qualification(root)["source_matches"] is True
    receipt = peel_standard_successors(receipt, keep=(NAME,))
    correction = receipt[NAME]
    assert correction["predecessor_corrective"] == "research_suite_valuation_integration_corrective"
    prior = peel_one(receipt, NAME)
    archive = root / correction["source_archive"]
    assert receipt_bytes(prior) == (archive / "owner_daily_capacity_qualification.json.txt").read_bytes().replace(b"\r\n", b"\n")
    for path, digest in correction["prior_source_sha256_lf"].items():
        blob = (archive / (path.replace("/", "__") + ".txt")).read_bytes().replace(b"\r\n", b"\n")
        assert hashlib.sha256(blob).hexdigest() == digest
    for path, digest in correction.get("removed_source_sha256_lf", {}).items():
        blob = (archive / (path.replace("/", "__") + ".txt")).read_bytes().replace(b"\r\n", b"\n")
        assert hashlib.sha256(blob).hexdigest() == digest
        assert path not in receipt["source_sha256"]
    for path, digest in {**correction["active_source_sha256_lf"], **correction["added_source_sha256_lf"]}.items():
        assert receipt["source_sha256"][path] == digest
    assert correction["new_capacity_measurement"] is correction["whole_daily_requalification"] is False
    assert correction["release_authority"] == "NOT_GRANTED"
