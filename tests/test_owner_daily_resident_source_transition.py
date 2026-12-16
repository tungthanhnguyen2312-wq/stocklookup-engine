"""Resident preseal changes preserve historical bytes and the deployed T+ reuse domain."""
from _capacity_receipt_chain import copy_pinned, pinned_bytes  # noqa: E402
import hashlib
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from tools.verify_retention_reader_transition import (
    RESIDENT_MANIFEST, RESIDENT_SOURCES, _resident_prior_bytes,
    BRIEF_INPUT_MANIFEST, BRIEF_INPUT_SOURCE, BRIEF_INPUT_ARCHIVE, _brief_input_prior_bytes,
    _decision_context_prior_bytes, active_thesis_evidence_identity, legacy_source_identity,
)
from tools.qualify_e4_infrastructure import V1_SOURCES

ROOT = Path(__file__).resolve().parents[1]
BASE = "b9c4ff102f74bc41f4cb863f43a875a93e07cd9d"


def test_post_producer_boundary_only_releases_the_finished_argument_container():
    import ast
    from tools.verify_retention_reader_transition import (
        POST_PRODUCER_MANIFEST, POST_PRODUCER_ARCHIVE, _post_producer_prior_bytes,
    )
    spec = json.loads((ROOT / POST_PRODUCER_MANIFEST).read_bytes())
    relative = "canonical_daily_operation.py"
    prior = subprocess.check_output(["git", "show", spec["base_commit"]+":"+relative], cwd=ROOT).replace(b"\r\n", b"\n")
    active = (ROOT/relative).read_bytes().replace(b"\r\n", b"\n")
    assert (ROOT/POST_PRODUCER_ARCHIVE).read_bytes().replace(b"\r\n", b"\n") == prior
    assert _post_producer_prior_bytes(ROOT, relative, active) == prior != active
    from tools.verify_retention_reader_transition import _tactical_shadow_prior_bytes
    before, after = ast.parse(prior), ast.parse(_tactical_shadow_prior_bytes(ROOT, relative, active))
    removals = []
    for node in ast.walk(after):
        if isinstance(node, ast.Try):
            for item in list(node.body):
                if isinstance(item, ast.Delete) and ast.dump(item) == "Delete(targets=[Name(id='producer_kwargs', ctx=Del())])":
                    node.body.remove(item)
                    removals.append(item)
    assert len(removals) == 1
    assert ast.dump(before) == ast.dump(after)


@pytest.mark.parametrize("tamper", ["live", "archive", "scope", "forged_prior", "extra_source"])
def test_post_producer_boundary_refuses_tampering(tmp_path, tamper):
    from tools.verify_retention_reader_transition import (
        POST_PRODUCER_MANIFEST, POST_PRODUCER_ARCHIVE, _post_producer_prior_bytes,
    )
    relative = "canonical_daily_operation.py"
    for path in (POST_PRODUCER_MANIFEST, POST_PRODUCER_ARCHIVE, relative):
        target = tmp_path/path
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT/path, target)
    from tools.verify_retention_reader_transition import _tactical_shadow_prior_bytes
    (tmp_path/relative).write_bytes(_tactical_shadow_prior_bytes(
        ROOT, relative, (tmp_path/relative).read_bytes().replace(b"\r\n", b"\n")))
    assert _post_producer_prior_bytes(tmp_path, relative, (tmp_path/relative).read_bytes().replace(b"\r\n", b"\n"))
    spec = json.loads((tmp_path/POST_PRODUCER_MANIFEST).read_bytes())
    if tamper == "live":
        (tmp_path/relative).write_bytes(b"tampered")
    elif tamper in {"archive", "forged_prior"}:
        (tmp_path/POST_PRODUCER_ARCHIVE).write_bytes(b"tampered")
        if tamper == "forged_prior":
            spec["sources"][relative]["prior_sha256_lf"] = hashlib.sha256(b"tampered").hexdigest()
    elif tamper == "extra_source":
        spec["sources"]["unrelated.py"] = spec["sources"][relative]
    else:
        spec["scope"] = "UNBOUNDED"
    (tmp_path/POST_PRODUCER_MANIFEST).write_text(json.dumps(spec), encoding="utf-8")
    with pytest.raises(ValueError, match="POST_PRODUCER_SOURCE_TRANSITION_"):
        _post_producer_prior_bytes(tmp_path, relative, (tmp_path/relative).read_bytes().replace(b"\r\n", b"\n"))


def test_evaluated_input_allocation_preserves_exact_predecessor_and_e4_domain():
    from tools.verify_retention_reader_transition import (
        EVALUATED_INPUT_MANIFEST, EVALUATED_INPUT_SOURCE, _evaluated_input_prior_bytes,
    )
    spec = json.loads((ROOT / EVALUATED_INPUT_MANIFEST).read_bytes())
    prior = subprocess.check_output(["git", "show", "ce188125:" + EVALUATED_INPUT_SOURCE], cwd=ROOT).replace(b"\r\n", b"\n")
    active = (ROOT / EVALUATED_INPUT_SOURCE).read_bytes().replace(b"\r\n", b"\n")
    assert _evaluated_input_prior_bytes(ROOT, EVALUATED_INPUT_SOURCE, active) == prior != active
    # The orchestration file is outside the feedback/E4 executable domain.
    assert spec["active_e4_v2_digest"] == spec["previous_e4_v2_digest"]
    for relative in (RESIDENT_MANIFEST, BRIEF_INPUT_MANIFEST):
        assert (ROOT / relative).read_bytes().replace(b"\r\n", b"\n") == subprocess.check_output(
            ["git", "show", "ce188125:" + relative], cwd=ROOT).replace(b"\r\n", b"\n")


@pytest.mark.parametrize("tamper", ["live", "archive", "scope", "forged_prior"])
def test_evaluated_input_boundary_refuses_tampering(tmp_path, tamper):
    from tools.verify_retention_reader_transition import (
        EVALUATED_INPUT_MANIFEST, EVALUATED_INPUT_SOURCE, EVALUATED_INPUT_ARCHIVE,
        _evaluated_input_prior_bytes,
    )
    spec = json.loads((ROOT / EVALUATED_INPUT_MANIFEST).read_bytes())
    for relative in (EVALUATED_INPUT_MANIFEST, EVALUATED_INPUT_SOURCE, EVALUATED_INPUT_ARCHIVE):
        target = tmp_path / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        copy_pinned(ROOT / relative, target)
    # Exercise this historical boundary with its own active bytes; the newest
    # lifetime boundary has independent live/archive/scope tamper checks above.
    from tools.verify_retention_reader_transition import POST_PRODUCER_ARCHIVE
    shutil.copyfile(ROOT / POST_PRODUCER_ARCHIVE, tmp_path / EVALUATED_INPUT_SOURCE)
    assert _evaluated_input_prior_bytes(tmp_path, EVALUATED_INPUT_SOURCE,
                                       (tmp_path / EVALUATED_INPUT_SOURCE).read_bytes().replace(b"\r\n", b"\n"))
    if tamper == "live":
        (tmp_path / EVALUATED_INPUT_SOURCE).write_bytes(b"tampered")
    elif tamper in {"archive", "forged_prior"}:
        (tmp_path / EVALUATED_INPUT_ARCHIVE).write_bytes(b"tampered")
        if tamper == "forged_prior":
            spec["sources"][EVALUATED_INPUT_SOURCE]["prior_sha256_lf"] = hashlib.sha256(b"tampered").hexdigest()
    else:
        spec["scope"] = "UNBOUNDED"
    (tmp_path / EVALUATED_INPUT_MANIFEST).write_text(json.dumps(spec), encoding="utf-8")
    with pytest.raises(ValueError, match="EVALUATED_INPUT_SOURCE_TRANSITION_"):
        _evaluated_input_prior_bytes(tmp_path, EVALUATED_INPUT_SOURCE,
                                    (tmp_path / EVALUATED_INPUT_SOURCE).read_bytes().replace(b"\r\n", b"\n"))


def test_exact_merged_archives_and_feedback_dependencies():
    spec = json.loads((ROOT / RESIDENT_MANIFEST).read_bytes())
    for relative in RESIDENT_SOURCES:
        prior = subprocess.check_output(["git", "show", BASE + ":" + relative], cwd=ROOT).replace(b"\r\n", b"\n")
        live = (ROOT / relative).read_bytes().replace(b"\r\n", b"\n")
        # The 2026-11-08 decision-context successor peels first (brief only; others pass through).
        live = _decision_context_prior_bytes(ROOT, relative, live)
        assert _resident_prior_bytes(ROOT, relative, live) == prior != live
    from tools.verify_retention_reader_transition import (
        _legacy_summary_fingerprint_prior_bytes, _tplus_incremental_cost_prior_bytes,
        _tplus_m1b_prior_bytes, _tplus_real_corpus_prior_bytes)
    for _, relative in V1_SOURCES:
        deployed = subprocess.check_output(["git", "show", BASE + ":" + relative], cwd=ROOT).replace(b"\r\n", b"\n")
        # Newest successor peels first: summary fingerprint, M1b, incremental cost, then the evidence-root pin.
        # Relocated v1 sources resolve to their digest-verified archive (standard successor peel).
        live = pinned_bytes(ROOT / relative).replace(b"\r\n", b"\n")
        current = _legacy_summary_fingerprint_prior_bytes(ROOT, relative, live)
        current = _tplus_incremental_cost_prior_bytes(ROOT, relative, _tplus_m1b_prior_bytes(ROOT, relative, current))
        assert _tplus_real_corpus_prior_bytes(ROOT, relative, current) == deployed
    for relative in ("retained_evidence_catalog.py", "stocklookup_core/evidence/storage_portability.py"):
        deployed = subprocess.check_output(["git", "show", BASE + ":" + relative], cwd=ROOT).replace(b"\r\n", b"\n")
        from _capacity_receipt_chain import peel_standard_source
        assert peel_standard_source(ROOT, relative, pinned_bytes(ROOT / relative).replace(b"\r\n", b"\n")) == deployed
    assert legacy_source_identity(ROOT, version="v1")["code_digest"] == "fa79baadcca197493b9ca70067fbd153f5e8bb7f50dfb6dbc6da53f253483d46"
    successor = json.loads((ROOT / "tests/fixtures/owner_daily_brief_inputs_source_transition_v1.json").read_bytes())
    assert successor["previous_e4_v2_digest"] == spec["active_e4_v2_digest"]
    real_corpus = json.loads((ROOT / "tests/fixtures/tplus_real_t0_corpus_source_transition_v1.json").read_bytes())
    assert real_corpus["previous_e4_v2_digest"] == successor["active_e4_v2_digest"]
    incremental = json.loads((ROOT / "tests/fixtures/tplus_incremental_cost_v2_source_transition_v1.json").read_bytes())
    assert incremental["previous_e4_v2_digest"] == real_corpus["active_e4_v2_digest"]
    m1b = json.loads((ROOT / "tests/fixtures/tplus_incremental_cost_v2_m1b_source_transition_v1.json").read_bytes())
    assert m1b["previous_e4_v2_digest"] == incremental["active_e4_v2_digest"]
    root_fix = json.loads((ROOT / "tests/fixtures/thesis_current_technical_root_source_transition_v1.json").read_bytes())
    assert root_fix["previous_e4_v2_digest"] == m1b["active_e4_v2_digest"]
    summary_fp = json.loads((ROOT / "tests/fixtures/tplus_legacy_summary_fingerprint_source_transition_v1.json").read_bytes())
    assert summary_fp["previous_e4_v2_digest"] == root_fix["active_e4_v2_digest"]
    context_fp = json.loads((ROOT / "tests/fixtures/decision_context_premarket_source_transition_v1.json").read_bytes())
    assert context_fp["previous_e4_v2_digest"] == summary_fp["active_e4_v2_digest"]
    feedback_io = json.loads((ROOT / "tests/fixtures/tplus_feedback_io_source_transition_v1.json").read_bytes())
    assert feedback_io["previous_e4_v2_digest"] == context_fp["active_e4_v2_digest"]
    retry = json.loads((ROOT / "tests/fixtures/tplus_retry_integrity_source_transition_v1.json").read_bytes())
    assert retry["previous_e4_v2_digest"] == feedback_io["active_e4_v2_digest"]
    truthfulness = json.loads((ROOT / "tests/fixtures/valuation_output_truthfulness_source_transition_v1.json").read_bytes())
    assert truthfulness["previous_e4_v2_digest"] == retry["active_e4_v2_digest"]
    direction = json.loads((ROOT / "tests/fixtures/tplus_taxonomy_direction_source_transition_v1.json").read_bytes())
    assert direction["previous_e4_v2_digest"] == truthfulness["active_e4_v2_digest"]
    parent_pe = json.loads((ROOT / "tests/fixtures/parent_attributable_pe_source_transition_v1.json").read_bytes())
    assert parent_pe["previous_e4_v2_digest"] == direction["active_e4_v2_digest"]
    d3_rights = json.loads((ROOT / "tests/fixtures/d3_provider_rights_source_transition_v1.json").read_bytes())
    assert d3_rights["previous_e4_v2_digest"] == parent_pe["active_e4_v2_digest"]
    successor = json.loads((ROOT / "tests/fixtures/pe_unblock_provider_ttm_source_transition_v1.json").read_bytes())
    assert successor["previous_e4_v2_digest"] == d3_rights["active_e4_v2_digest"]
    from tools.qualify_e4_infrastructure import source_identity
    assert active_thesis_evidence_identity(ROOT)["active_e4_v2_digest"] == source_identity(ROOT, version="v2")["code_digest"]


@pytest.mark.parametrize("tamper", ["live", "archive", "scope", "forged_prior"])
def test_resident_boundary_refuses_tampering(tmp_path, tamper):
    spec = json.loads((ROOT / RESIDENT_MANIFEST).read_bytes())
    relative = RESIDENT_SOURCES[0]
    for path in (RESIDENT_MANIFEST, relative, spec["sources"][relative]["archive"]):
        target = tmp_path / path
        target.parent.mkdir(parents=True, exist_ok=True)
        copy_pinned(ROOT / path, target)
    if tamper == "live":
        (tmp_path / relative).write_bytes(b"tampered")
    elif tamper in {"archive", "forged_prior"}:
        (tmp_path / spec["sources"][relative]["archive"]).write_bytes(b"tampered")
        if tamper == "forged_prior":
            spec["sources"][relative]["prior_sha256_lf"] = hashlib.sha256(b"tampered").hexdigest()
    else:
        spec["scope"] = "UNBOUNDED"
    (tmp_path / RESIDENT_MANIFEST).write_text(json.dumps(spec), encoding="utf-8")
    with pytest.raises(ValueError, match="RESIDENT_IID_SOURCE_TRANSITION_"):
        _resident_prior_bytes(tmp_path, relative, (tmp_path / relative).read_bytes().replace(b"\r\n", b"\n"))


def test_brief_input_archive_preserves_the_exact_prior_source():
    prior = subprocess.check_output(["git", "show", "dc997714:" + BRIEF_INPUT_SOURCE], cwd=ROOT).replace(b"\r\n", b"\n")
    live = _decision_context_prior_bytes(ROOT, BRIEF_INPUT_SOURCE,
                                         (ROOT / BRIEF_INPUT_SOURCE).read_bytes().replace(b"\r\n", b"\n"))
    assert _brief_input_prior_bytes(ROOT, BRIEF_INPUT_SOURCE, live) == prior != live
    for relative in (RESIDENT_MANIFEST, *(row["archive"] for row in
            json.loads((ROOT / RESIDENT_MANIFEST).read_bytes())["sources"].values())):
        assert (ROOT / relative).read_bytes().replace(b"\r\n", b"\n") == subprocess.check_output(
            ["git", "show", "dc997714:" + relative], cwd=ROOT).replace(b"\r\n", b"\n")


@pytest.mark.parametrize("tamper", ["live", "archive", "scope", "forged_prior", "extra_source"])
def test_brief_input_boundary_refuses_tampering(tmp_path, tamper):
    spec = json.loads((ROOT / BRIEF_INPUT_MANIFEST).read_bytes())
    for path in (BRIEF_INPUT_MANIFEST, BRIEF_INPUT_SOURCE, BRIEF_INPUT_ARCHIVE):
        target = tmp_path / path
        target.parent.mkdir(parents=True, exist_ok=True)
        copy_pinned(ROOT / path, target)
    if tamper == "live":
        (tmp_path / BRIEF_INPUT_SOURCE).write_bytes(b"tampered")
    elif tamper in {"archive", "forged_prior"}:
        (tmp_path / BRIEF_INPUT_ARCHIVE).write_bytes(b"tampered")
        if tamper == "forged_prior":
            spec["sources"][BRIEF_INPUT_SOURCE]["prior_sha256_lf"] = hashlib.sha256(b"tampered").hexdigest()
    elif tamper == "extra_source":
        spec["sources"]["unrelated.py"] = spec["sources"][BRIEF_INPUT_SOURCE]
    else:
        spec["scope"] = "UNBOUNDED"
    (tmp_path / BRIEF_INPUT_MANIFEST).write_text(json.dumps(spec), encoding="utf-8")
    with pytest.raises(ValueError, match="BRIEF_INPUT_SOURCE_TRANSITION_"):
        _brief_input_prior_bytes(tmp_path, BRIEF_INPUT_SOURCE,
                                 (tmp_path / BRIEF_INPUT_SOURCE).read_bytes().replace(b"\r\n", b"\n"))
