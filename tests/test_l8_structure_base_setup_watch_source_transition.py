"""L8 structure base setup watch capacity successor: exact predecessor conservation and source pins."""
import hashlib
import json
from pathlib import Path

import pytest

from _capacity_receipt_chain import STANDARD_SUCCESSORS, peel_one, receipt_bytes
from tools import check_owner_daily_host_preflight as preflight

ROOT = Path(__file__).resolve().parents[1]
NAME = "l8_structure_base_setup_watch_corrective"
ARCHIVE = ROOT / "tests/fixtures/l8_structure_base_setup_watch_v1_sources"
CHANGED = [
    "stocklookup_core/decision/daily_integrated_decision_brief.py",
    "stocklookup_core/evidence/record_artifact_loading.py",
    "tools/verify_retention_reader_transition.py",
]
ADDED = [
    "stocklookup_core/tactical/structure_base_setup_watch.py",
]


def sha(data: bytes) -> str:
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def test_corrective_conserves_predecessor_and_all_bounds():
    receipt = json.loads((ROOT / "config/owner_daily_capacity_qualification.json").read_bytes())
    names = list(receipt)
    index = names.index(NAME)
    assert names[index + 1:] == list(STANDARD_SUCCESSORS[STANDARD_SUCCESSORS.index(NAME) + 1:])[:len(names) - index - 1]
    for later in reversed(names[index + 1:]):
        receipt = peel_one(receipt, later)
    correction = receipt[NAME]
    assert correction["predecessor_corrective"] == "l7_valuation_basis_integrity_corrective"
    assert correction["changed_source_paths"] == CHANGED
    assert correction["added_source_paths"] == ADDED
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



def test_e4_transition_proves_exact_prior_sources_and_rejects_receipt_reuse():
    import subprocess
    from tools import qualify_e4_infrastructure as e4
    from tools import verify_retention_reader_transition as transition
    spec = transition._l8_structure_setup_spec(ROOT)
    for name, row in spec["sources"].items():
        archived = (ROOT / row["archive"]).read_bytes().replace(b"\r\n", b"\n")
        base = subprocess.check_output(["git", "show", spec["base_commit"] + ":" + name], cwd=ROOT).replace(b"\r\n", b"\n")
        assert archived == base
        assert sha(base) == row["prior_sha256_lf"]
        live = transition._lean_daily_prior_bytes(ROOT, name, transition._e4_tail_source_bytes(ROOT, name))
        assert sha(live) == row["active_sha256_lf"]
        assert transition._l8_structure_setup_prior_bytes(ROOT, name, live) == archived
    current = e4.source_identity(ROOT, version="v2")
    lean = transition._lean_daily_spec(ROOT)
    assert lean["previous_e4_v2_digest"] == spec["active_e4_v2_digest"]
    assert transition.active_thesis_evidence_identity(ROOT)["active_e4_v2_digest"] == current["code_digest"]
    assert transition._e4_tail_digest(ROOT, "v2") == lean["active_e4_v2_digest"]
    assert current["code_digest"] != spec["previous_e4_v2_digest"]
    previous = {**current, "code_digest": spec["previous_e4_v2_digest"], "input_digest": "fixed"}
    current = {**current, "input_digest": "fixed"}
    assert not e4.candidate_reuse_eligible(previous, current, input_digest="fixed")
    assert not e4.candidate_reuse_eligible(current, previous, input_digest="fixed")
    assert e4.candidate_reuse_eligible(current, current, input_digest="fixed")


def test_l8_keeps_actual_runtime_feedback_verifier_and_projection_digests():
    import subprocess
    import stocklookup_core.decision.prospective_feedback_streaming as feedback
    from stocklookup_core.evidence import source_verifier
    from tools import qualify_e4_infrastructure as e4
    from tools import verify_retention_reader_transition as transition
    spec = transition._l8_structure_setup_spec(ROOT)
    def prior(name):
        return subprocess.check_output(["git", "show", spec["base_commit"] + ":" + name], cwd=ROOT).replace(b"\r\n", b"\n")
    lean = transition._lean_daily_spec(ROOT)
    assert transition._lean_daily_predecessor_digest(ROOT, "v1") == spec["unchanged_e4_v1_digest"] == lean["previous_e4_v1_digest"]
    assert transition._e4_tail_digest(ROOT, "v1") == lean["active_e4_v1_digest"]
    assert feedback.code_digest() == e4.source_identity(ROOT, version="v1")["code_digest"]
    assert feedback.code_digest() != lean["active_e4_v1_digest"]
    # A verification unit relocated by any later wave (Macro B2..B5) is read at its base-commit path.
    layout = json.loads((ROOT / "config/repository_layout.json").read_bytes())
    origins = {new: old for section in layout.values() if isinstance(section, dict)
               for old, new in (section.get("relocations") or {}).items()}

    def at_base(path):
        present = subprocess.run(["git", "cat-file", "-e", spec["base_commit"] + ":" + path], cwd=ROOT,
                                 capture_output=True).returncode == 0
        return path if present else origins[path]

    verifier = hashlib.sha256()
    for name in source_verifier.verification_units():
        path = name.replace(".", "/") + ".py"
        verifier.update(hashlib.sha256(prior(at_base(path))).digest())
    prior_verifier = verifier.hexdigest()
    current_verifier = hashlib.sha256()
    for name in source_verifier.verification_units():
        current_verifier.update(hashlib.sha256((ROOT / (name.replace(".", "/") + ".py")).read_bytes().replace(b"\r\n", b"\n")).digest())
    assert feedback._verification_code_digest() == current_verifier.hexdigest()
    assert current_verifier.hexdigest() != prior_verifier
    projection = hashlib.sha256()
    for name in ("prospective_decision_outcome_feedback", "integrated_decision_prospective_feedback", "prospective_feedback_streaming"):
        path = name + ".py"
        assert transition._e4_tail_source_bytes(ROOT, path) == prior(path)
        live = source_verifier.unit_path("stocklookup_core.decision." + name)  # current package path
        projection.update(hashlib.sha256(live.read_bytes().replace(b"\r\n", b"\n")).digest())
    assert feedback._projection_code_digest() == projection.hexdigest()


@pytest.mark.parametrize("tamper", ["scope", "base", "prior", "active", "archive", "previous_digest", "active_digest", "v1_digest", "live_brief"])
def test_l8_exact_e4_transition_rejects_tampering(tmp_path, tamper):
    from test_thesis_evidence_source_transition import _copy_domain
    from tools import verify_retention_reader_transition as transition
    _copy_domain(tmp_path)
    path = tmp_path / transition.L8_STRUCTURE_SETUP_MANIFEST
    spec = json.loads(path.read_bytes())
    lean = transition._lean_daily_spec(tmp_path)
    from tools import qualify_e4_infrastructure as e4
    # Untampered sandbox: the chain verifies, the live identity is reported, and the
    # successor-peeled digest is exactly the recorded chain head.
    assert (transition.active_thesis_evidence_identity(tmp_path)["active_e4_v2_digest"]
            == e4.source_identity(tmp_path, version="v2")["code_digest"])
    assert transition._e4_tail_digest(tmp_path, "v2") == lean["active_e4_v2_digest"]
    name = transition.L8_STRUCTURE_SETUP_SOURCES[0]
    row = spec["sources"][name]
    if tamper == "scope": spec["scope"] = "EXPANDED"
    elif tamper == "base": spec["base_commit"] = "0" * 40
    elif tamper == "prior": row["prior_sha256_lf"] = "0" * 64
    elif tamper == "active": row["active_sha256_lf"] = "0" * 64
    elif tamper == "archive": (tmp_path / row["archive"]).write_bytes(b"tampered")
    elif tamper == "previous_digest": spec["previous_e4_v2_digest"] = "0" * 64
    elif tamper == "active_digest": spec["active_e4_v2_digest"] = "0" * 64
    elif tamper == "v1_digest": spec["unchanged_e4_v1_digest"] = "0" * 64
    else: (tmp_path / name).write_bytes((tmp_path / name).read_bytes() + b"# tampered\n")
    path.write_text(json.dumps(spec), encoding="utf-8")
    # The existing capacity-source peel may detect a shared archive mutation first.
    with pytest.raises((ValueError, AssertionError)):
        transition.active_thesis_evidence_identity(tmp_path)


@pytest.mark.parametrize("tamper", ["successor_archive", "unrecorded_live_change", "successor_active_pin"])
def test_e4_standard_successor_peel_rejects_tampering(tmp_path, tamper):
    """Later standard successors may change E4 inputs only through digest-bound archives."""
    from test_thesis_evidence_source_transition import _copy_domain
    from tools import verify_retention_reader_transition as transition
    _copy_domain(tmp_path)
    receipt_path = tmp_path / "config/owner_daily_capacity_qualification.json"
    receipt = json.loads(receipt_path.read_bytes())
    name = "macro_b_domain_package_consolidation_corrective"
    source = "stocklookup_core/decision/daily_integrated_decision_brief.py"
    assert source in receipt[name]["prior_source_sha256_lf"]
    transition.active_thesis_evidence_identity(tmp_path)
    if tamper == "successor_archive":
        archive = tmp_path / receipt[name]["source_archive"] / (source.replace("/", "__") + ".txt")
        archive.write_bytes(archive.read_bytes() + b"# tampered\n")
    elif tamper == "unrecorded_live_change":
        live = tmp_path / source
        live.write_bytes(live.read_bytes() + b"# unrecorded\n")
    else:
        receipt[name]["active_source_sha256_lf"][source] = "0" * 64
        receipt_path.write_bytes((json.dumps(receipt, indent=2, ensure_ascii=False) + "\n").encode())
    with pytest.raises((ValueError, AssertionError)):
        transition.active_thesis_evidence_identity(tmp_path)
