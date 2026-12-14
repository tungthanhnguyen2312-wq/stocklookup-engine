"""Capacity receipt successor for the research-suite / valuation-integrity integration."""
import hashlib
import json
from pathlib import Path

from _capacity_receipt_chain import peel_one, peel_standard_successors, receipt_bytes
from tools import check_owner_daily_host_preflight as preflight

NAME = "research_suite_valuation_integration_corrective"


def test_research_suite_capacity_successor_preserves_exact_predecessor():
    root = Path(__file__).resolve().parents[1]
    receipt = json.loads((root / "config/owner_daily_capacity_qualification.json").read_bytes())
    assert preflight.capacity_qualification(root)["source_matches"] is True
    receipt = peel_standard_successors(receipt, keep=(NAME,))
    correction = receipt[NAME]
    assert correction["predecessor_corrective"] == "private_dashboard_research_corrective"
    prior = peel_one(receipt, NAME)
    archive = root / correction["source_archive"]
    assert receipt_bytes(prior) == (archive / "owner_daily_capacity_qualification.json.txt").read_bytes().replace(b"\r\n", b"\n")
    for path, digest in correction["prior_source_sha256_lf"].items():
        blob = (archive / (path.replace("/", "__") + ".txt")).read_bytes().replace(b"\r\n", b"\n")
        assert hashlib.sha256(blob).hexdigest() == digest
    # Pins at this successor (later standard successors may change or relocate these sources).
    for path, digest in {**correction["active_source_sha256_lf"], **correction["added_source_sha256_lf"]}.items():
        assert receipt["source_sha256"][path] == digest
    assert correction["new_capacity_measurement"] is correction["whole_daily_requalification"] is False
    assert correction["release_authority"] == "NOT_GRANTED"
