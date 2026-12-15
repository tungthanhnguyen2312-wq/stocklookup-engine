"""Exact capacity predecessor and fail-closed E4 source succession."""
from _capacity_receipt_chain import copy_pinned  # noqa: E402
import hashlib
import json
from pathlib import Path

import pytest

from _capacity_receipt_chain import peel_one, peel_standard_successors, receipt_bytes
from tools import check_owner_daily_host_preflight as preflight
from tools import qualify_e4_infrastructure as e4
from tools import verify_retention_reader_transition as transition

ROOT = Path(__file__).resolve().parents[1]
NAME = "lean_daily_phase2b_corrective"


def test_capacity_predecessor_is_exact_and_existing_limits_are_unchanged():
    receipt = json.loads((ROOT / "config/owner_daily_capacity_qualification.json").read_bytes())
    receipt = peel_standard_successors(receipt, keep=(NAME,))
    prior = peel_one(receipt, NAME)
    archive = ROOT / receipt[NAME]["source_archive"]
    assert receipt_bytes(prior) == (archive / "owner_daily_capacity_qualification.json.txt").read_bytes().replace(b"\r\n", b"\n")
    assert receipt[NAME]["predecessor_corrective"] == "phase2_b1b2_d1_workbench_corrective"
    assert receipt[NAME]["new_capacity_measurement"] is False
    assert receipt[NAME]["whole_daily_requalification"] is False
    for path, digest in receipt[NAME]["active_source_sha256_lf"].items():
        assert hashlib.sha256(transition._e4_tail_source_bytes(ROOT, path)).hexdigest() == digest
    assert preflight.capacity_qualification(ROOT)["source_matches"] is True


def test_active_e4_identities_do_not_adopt_predecessor_receipts():
    spec = transition._lean_daily_spec(ROOT)
    for version in ("v1", "v2"):
        active = e4.source_identity(ROOT, version=version)
        assert transition._e4_tail_digest(ROOT, version) == spec[f"active_e4_{version}_digest"]
        assert transition._lean_daily_predecessor_digest(ROOT, version) == spec[f"previous_e4_{version}_digest"]
        assert active["code_digest"] != spec[f"previous_e4_{version}_digest"]
    active = e4.source_identity(ROOT, version="v2")
    old = {**active, "code_digest": spec["previous_e4_v2_digest"], "input_digest": "same"}
    assert not e4.candidate_reuse_eligible(old, active, input_digest="same")
    assert not e4.candidate_reuse_eligible({**active, "input_digest": "changed"}, active, input_digest="same")


def test_new_source_transition_refuses_mixed_or_tampered_bytes(tmp_path):
    import shutil
    spec = transition._lean_daily_spec(ROOT)
    from _capacity_receipt_chain import standard_successor_files
    for relative in sorted({transition.LEAN_DAILY_MANIFEST, *transition.LEAN_DAILY_SOURCES,
                            *(r["archive"] for r in spec["sources"].values()), *standard_successor_files(ROOT)}):
        if not (ROOT / relative).is_file():
            continue
        target = tmp_path / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        copy_pinned(ROOT / relative, target)
    transition._verify_lean_daily_live_sources(tmp_path, spec)
    for path in transition.LEAN_DAILY_SOURCES:
        live = transition._e4_tail_source_bytes(ROOT, path)
        prior = transition._lean_daily_prior_bytes(ROOT, path, live)
        assert prior != live
        unknown = live + b"\n# tamper\n"
        assert transition._lean_daily_prior_bytes(ROOT, path, unknown) == unknown
        (tmp_path / path).write_bytes(unknown)
        with pytest.raises(ValueError, match="LEAN_DAILY_SOURCE_TRANSITION_BINDING_INVALID"):
            transition._verify_lean_daily_live_sources(tmp_path, spec)
        (tmp_path / path).write_bytes(live)
