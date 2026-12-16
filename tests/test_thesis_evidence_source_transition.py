"""Closed historical transition for the one approved Thesis production source."""
from _capacity_receipt_chain import copy_pinned  # noqa: E402
import hashlib
import json
from pathlib import Path
import shutil

import pytest

from tools import qualify_e4_infrastructure as e4
from tools.verify_retention_reader_transition import (
    THESIS_ARCHIVE, THESIS_MANIFEST, THESIS_SOURCE, VALUATION_MANIFEST, VALUATION_SOURCES,
    DECISION_CONTEXT_ARCHIVE, DECISION_CONTEXT_MANIFEST, LEGACY_SUMMARY_ARCHIVE, LEGACY_SUMMARY_MANIFEST,
    TPLUS_FEEDBACK_IO_ARCHIVE, TPLUS_FEEDBACK_IO_MANIFEST,
    active_thesis_evidence_identity, historical_bytes, legacy_source_identity,
)

ROOT = Path(__file__).resolve().parents[1]
PRIOR = "10aea634a50e83d5e8db4951155c5a7b6f753e3f091305bf7bee1ecadc463367"
ACTIVE = "9f384915d23661497e9132091a2aaac0030e5d54bc5060caeda89094b33901c7"
HISTORICAL_V2 = "07c2a363df0e91a1dee230f0316a081249b247f7aa74bd67e04e45b1d1886567"
ACTIVE_V2 = "20e68ede0e489af6408ee8f6aa93037e7167a4b11ed308dca899d373bbfd1d78"  # thesis manifest; T+ successor follows
TPLUS_ACTIVE_V2 = "9c6cbd5def1b496b94304bb8751d5f64dae108cf1e3b30634c50f6cdff71c062"
MIXED_V2 = "c705b386c927a49adaf97be0a711cda5b27b2432cae2aaaa098a087a58b88698"
HISTORICAL_V1 = "fa79baadcca197493b9ca70067fbd153f5e8bb7f50dfb6dbc6da53f253483d46"
EMPTY = hashlib.sha256(b"").hexdigest()
ROOT_FIX = "115c68452e84cc466eceaa355f982b427d0a2be5a8f0c2dbadce92a1ed4028ec"  # 2026-11-06 current-stage enrichment root successor
THESIS_ROOT = "tests/fixtures/thesis_current_technical_root_source_transition_v1.json"


def _lf(path: Path) -> bytes:
    return path.read_bytes().replace(b"\r\n", b"\n")


def _copy_file(root: Path, relative: str) -> None:
    target = root / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    copy_pinned(ROOT / relative, target)


def _copy_boundary(tmp_path: Path) -> None:
    for relative in (THESIS_SOURCE, THESIS_ARCHIVE, THESIS_MANIFEST, "tests/fixtures/e2e3_frozen_sources.json",
                     THESIS_ROOT, "tests/fixtures/thesis_current_technical_root_sources/thesis_evidence_production.py.txt"):
        _copy_file(tmp_path, relative)


def _copy_domain(tmp_path: Path) -> None:
    storage = json.loads((ROOT / "tests/fixtures/storage_portability_source_transition_v1.json").read_bytes())
    relatives = [path for _, path in e4.V1_SOURCES]
    relatives.extend(e4.V2_SOURCES)
    # The E4 identity reads the feedback modules at their current package paths.
    from stocklookup_core.evidence.source_verifier import FEEDBACK_MODULES
    relatives.extend(name.replace(".", "/") + ".py" for name in FEEDBACK_MODULES)
    relatives.extend([
        THESIS_MANIFEST, THESIS_ARCHIVE, VALUATION_MANIFEST,
        "tests/fixtures/e2e3_frozen_sources.json",
        "tests/fixtures/retention_reader_transition_v2.json",
        "tests/fixtures/retention_reader_v1.py.txt",
        "tests/fixtures/storage_portability_source_transition_v1.json",
        "tests/fixtures/vsdc_valuation_parent_pe_successor_transition_v1.json",
    ])
    relatives.extend(row["archive"] for row in storage["sources"].values())
    relatives.extend(
        row["archive"] for row in json.loads((ROOT / VALUATION_MANIFEST).read_bytes())["sources"].values()
    )
    research = "tests/fixtures/financial_research_source_transition_v1.json"
    relatives.append(research)
    relatives.extend(row["archive"] for row in json.loads((ROOT / research).read_bytes())["sources"].values())
    iid = "tests/fixtures/owner_daily_iid_runtime_memory_source_transition_v1.json"
    relatives.append(iid)
    relatives.extend(row["archive"] for row in json.loads((ROOT / iid).read_bytes())["sources"].values())
    tplus = "tests/fixtures/tplus_resumable_feedback_source_transition_v1.json"
    relatives.append(tplus)
    relatives.extend(row["archive"] for row in json.loads((ROOT / tplus).read_bytes())["sources"].values())
    daily = "tests/fixtures/tplus_daily_incremental_source_transition_v1.json"
    relatives.append(daily)
    relatives.extend(row["archive"] for row in json.loads((ROOT / daily).read_bytes())["sources"].values())
    resident = "tests/fixtures/owner_daily_resident_iid_source_transition_v1.json"
    relatives.append(resident)
    relatives.extend(row["archive"] for row in json.loads((ROOT / resident).read_bytes())["sources"].values())
    brief_inputs = "tests/fixtures/owner_daily_brief_inputs_source_transition_v1.json"
    relatives.append(brief_inputs)
    relatives.extend(row["archive"] for row in json.loads((ROOT / brief_inputs).read_bytes())["sources"].values())
    evaluated = "tests/fixtures/owner_daily_evaluated_input_source_transition_v1.json"
    relatives.append(evaluated)
    relatives.extend(row["archive"] for row in json.loads((ROOT / evaluated).read_bytes())["sources"].values())
    post_producer = "tests/fixtures/owner_daily_post_producer_source_transition_v1.json"
    relatives.append(post_producer)
    relatives.extend(row["archive"] for row in json.loads((ROOT / post_producer).read_bytes())["sources"].values())
    real_corpus = "tests/fixtures/tplus_real_t0_corpus_source_transition_v1.json"
    relatives.append(real_corpus)
    relatives.extend(row["archive"] for row in json.loads((ROOT / real_corpus).read_bytes())["sources"].values())
    incremental = "tests/fixtures/tplus_incremental_cost_v2_source_transition_v1.json"
    relatives.append(incremental)
    relatives.extend(row["archive"] for row in json.loads((ROOT / incremental).read_bytes())["sources"].values())
    m1b = "tests/fixtures/tplus_incremental_cost_v2_m1b_source_transition_v1.json"
    relatives.append(m1b)
    relatives.extend(row["archive"] for row in json.loads((ROOT / m1b).read_bytes())["sources"].values())
    relatives.extend([THESIS_ROOT, "tests/fixtures/thesis_current_technical_root_sources/thesis_evidence_production.py.txt",
                      DECISION_CONTEXT_MANIFEST, DECISION_CONTEXT_ARCHIVE,
                      LEGACY_SUMMARY_MANIFEST, LEGACY_SUMMARY_ARCHIVE,
                      TPLUS_FEEDBACK_IO_MANIFEST, TPLUS_FEEDBACK_IO_ARCHIVE])
    retry = "tests/fixtures/tplus_retry_integrity_source_transition_v1.json"
    relatives.append(retry)
    relatives.extend(row["archive"] for row in json.loads((ROOT / retry).read_bytes())["sources"].values())
    truthfulness = "tests/fixtures/valuation_output_truthfulness_source_transition_v1.json"
    relatives.append(truthfulness)
    relatives.extend(json.loads((ROOT / truthfulness).read_bytes())["sources"])
    relatives.extend(row["archive"] for row in json.loads((ROOT / truthfulness).read_bytes())["sources"].values())
    direction = "tests/fixtures/tplus_taxonomy_direction_source_transition_v1.json"
    relatives.append(direction)
    relatives.extend(row["archive"] for row in json.loads((ROOT / direction).read_bytes())["sources"].values())
    parent_pe = "tests/fixtures/parent_attributable_pe_source_transition_v1.json"
    relatives.append(parent_pe)
    relatives.extend(json.loads((ROOT / parent_pe).read_bytes())["sources"])
    relatives.extend(row["archive"] for row in json.loads((ROOT / parent_pe).read_bytes())["sources"].values())
    d3_manifest = "tests/fixtures/d3_provider_rights_source_transition_v1.json"
    d3_spec = json.loads((ROOT / d3_manifest).read_bytes())
    relatives.append(d3_manifest)
    relatives.extend(d3_spec["sources"])
    relatives.extend(row["archive"] for row in d3_spec["sources"].values())
    sparse = "tests/fixtures/phase0b_sparse_iid_source_transition_v1.json"
    publication = "tests/fixtures/phase0c_feedback_publication_source_transition_v1.json"
    relatives.append(publication)
    publication_spec = json.loads((ROOT / publication).read_bytes())
    relatives.extend(publication_spec["sources"])
    relatives.extend(row["archive"] for row in publication_spec["sources"].values())
    relatives.append(sparse)
    sparse_spec = json.loads((ROOT / sparse).read_bytes())
    relatives.extend(sparse_spec["sources"])
    relatives.extend(row["archive"] for row in sparse_spec["sources"].values())
    for name in (
        "pe_unblock_provider_ttm", "vietstock_collection_stop", "vowner_d3_wiring",
        "external_research_store", "valuation_b_pdf_runtime", "daily_resource_recovery",
        "daily_immediate_resource", "earnings_quality", "p0_handoff_capacity", "phase0_storage_survival",
        "dual_reader_ttm_valuation_b",
    ):
        manifest = "tests/fixtures/" + name + "_source_transition_v1.json"
        relatives.append(manifest)
        modern = json.loads((ROOT / manifest).read_bytes())
        relatives.extend(modern["sources"])
        relatives.extend(row["archive"] for row in modern["sources"].values())
    from _capacity_receipt_chain import standard_successor_files
    for relative in set(relatives) | standard_successor_files(ROOT):
        _copy_file(tmp_path, relative)


def test_exact_thesis_transition_keeps_historical_v2_and_hashes_active_bytes():
    spec = json.loads((ROOT / THESIS_MANIFEST).read_bytes())
    valuation = json.loads((ROOT / VALUATION_MANIFEST).read_bytes())
    assert spec["source_path"] == THESIS_SOURCE
    assert spec["base_commit"] == "de90c6b94c7bb2377bedd7e2a1c809498d22926a"
    assert spec["release_authority"] == "NOT_GRANTED"
    assert THESIS_SOURCE not in valuation["sources"]
    assert valuation["admitted_sources"] == list(VALUATION_SOURCES)
    archive = _lf(ROOT / THESIS_ARCHIVE)
    from tools import verify_retention_reader_transition as transition
    active = transition._e4_tail_source_bytes(ROOT, THESIS_SOURCE)
    assert historical_bytes(ROOT, THESIS_SOURCE) == archive
    assert hashlib.sha256(archive).hexdigest() == PRIOR
    assert hashlib.sha256(transition._lean_daily_prior_bytes(ROOT, THESIS_SOURCE, active)).hexdigest() == ROOT_FIX
    assert hashlib.sha256(active).hexdigest() == transition._lean_daily_spec(ROOT)["sources"][THESIS_SOURCE]["active_sha256_lf"]
    root_fix = json.loads((ROOT / THESIS_ROOT).read_bytes())
    assert root_fix["sources"][THESIS_SOURCE]["prior_sha256_lf"] == ACTIVE
    assert hashlib.sha256(_lf(ROOT / root_fix["sources"][THESIS_SOURCE]["archive"])).hexdigest() == ACTIVE
    assert PRIOR != ACTIVE
    identity = active_thesis_evidence_identity(ROOT)
    assert identity["historical_sha256_lf"] == PRIOR
    assert identity["active_sha256_lf"] == ACTIVE
    assert identity["historical_e4_v2_digest"] == HISTORICAL_V2 == legacy_source_identity(ROOT, version="v2")["code_digest"]
    successor = json.loads((ROOT / "tests/fixtures/tplus_resumable_feedback_source_transition_v1.json").read_bytes())
    assert successor["previous_e4_v2_digest"] == ACTIVE_V2 == json.loads((ROOT / THESIS_MANIFEST).read_bytes())["active_e4_v2_digest"]
    daily = json.loads((ROOT / "tests/fixtures/tplus_daily_incremental_source_transition_v1.json").read_bytes())
    assert daily["previous_e4_v2_digest"] == TPLUS_ACTIVE_V2 == successor["active_e4_v2_digest"]
    resident = json.loads((ROOT / "tests/fixtures/owner_daily_resident_iid_source_transition_v1.json").read_bytes())
    assert resident["previous_e4_v2_digest"] == daily["active_e4_v2_digest"]
    brief_inputs = json.loads((ROOT / "tests/fixtures/owner_daily_brief_inputs_source_transition_v1.json").read_bytes())
    assert brief_inputs["previous_e4_v2_digest"] == resident["active_e4_v2_digest"]
    real_corpus = json.loads((ROOT / "tests/fixtures/tplus_real_t0_corpus_source_transition_v1.json").read_bytes())
    assert real_corpus["previous_e4_v2_digest"] == brief_inputs["active_e4_v2_digest"]
    incremental = json.loads((ROOT / "tests/fixtures/tplus_incremental_cost_v2_source_transition_v1.json").read_bytes())
    assert incremental["previous_e4_v2_digest"] == real_corpus["active_e4_v2_digest"]
    m1b = json.loads((ROOT / "tests/fixtures/tplus_incremental_cost_v2_m1b_source_transition_v1.json").read_bytes())
    assert m1b["previous_e4_v2_digest"] == incremental["active_e4_v2_digest"]
    assert root_fix["previous_e4_v2_digest"] == m1b["active_e4_v2_digest"]
    summary_fp = json.loads((ROOT / "tests/fixtures/tplus_legacy_summary_fingerprint_source_transition_v1.json").read_bytes())
    assert summary_fp["previous_e4_v2_digest"] == root_fix["active_e4_v2_digest"]
    context_fp = json.loads((ROOT / "tests/fixtures/decision_context_premarket_source_transition_v1.json").read_bytes())
    assert context_fp["previous_e4_v2_digest"] == summary_fp["active_e4_v2_digest"]
    feedback_io = json.loads((ROOT / TPLUS_FEEDBACK_IO_MANIFEST).read_bytes())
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
    sparse = json.loads((ROOT / "tests/fixtures/phase0b_sparse_iid_source_transition_v1.json").read_bytes())
    predecessor = json.loads((ROOT / "tests/fixtures/phase0_storage_survival_source_transition_v1.json").read_bytes())
    assert sparse["previous_e4_v2_digest"] == predecessor["active_e4_v2_digest"]
    publication = json.loads((ROOT / "tests/fixtures/phase0c_feedback_publication_source_transition_v1.json").read_bytes())
    assert publication["previous_e4_v2_digest"] == sparse["active_e4_v2_digest"]
    structure_setup = json.loads((ROOT / "tests/fixtures/l8_structure_setup_e4_source_transition_v1.json").read_bytes())
    lean_daily = json.loads((ROOT / "tests/fixtures/lean_daily_phase2b_source_transition_v1.json").read_bytes())
    assert lean_daily["previous_e4_v2_digest"] == structure_setup["active_e4_v2_digest"]
    assert structure_setup["previous_e4_v2_digest"] == publication["active_e4_v2_digest"]
    # Later standard successors may change E4 inputs; the chain head is their peeled digest.
    assert identity["active_e4_v2_digest"] == e4.source_identity(ROOT, version="v2")["code_digest"]
    assert transition._e4_tail_digest(ROOT, "v2") == lean_daily["active_e4_v2_digest"]
    assert identity["active_e4_v2_digest"] not in {HISTORICAL_V2, MIXED_V2}
    assert identity["historical_receipt_adoption"] is False
    assert identity["release_authority"] == "NOT_GRANTED"
    assert legacy_source_identity(ROOT, version="v1")["code_digest"] == HISTORICAL_V1
    execution = e4.source_identity(ROOT, version="v2")
    historical_receipt = {
        "source_version": "v2", "contract_version": "e4_infrastructure_source/v2",
        "code_digest": HISTORICAL_V2, "input_digest": "historical-receipt",
    }
    mixed_receipt = {**historical_receipt, "code_digest": MIXED_V2}
    assert not e4.candidate_reuse_eligible(historical_receipt, execution, input_digest="historical-receipt")
    assert not e4.candidate_reuse_eligible(mixed_receipt, execution, input_digest="historical-receipt")
    current = {**execution, "input_digest": "current-execution"}
    assert e4.candidate_reuse_eligible(current, execution, input_digest="current-execution")


def test_changed_archive_byte_fails(tmp_path):
    _copy_boundary(tmp_path)
    archive = tmp_path / THESIS_ARCHIVE
    archive.write_bytes(archive.read_bytes() + b"\n")
    with pytest.raises(ValueError, match="BINDING_INVALID"):
        historical_bytes(tmp_path, THESIS_SOURCE)


def test_changed_active_byte_fails(tmp_path):
    _copy_boundary(tmp_path)
    target = tmp_path / THESIS_SOURCE
    target.write_bytes(target.read_bytes() + b"\n# tamper\n")
    with pytest.raises(ValueError, match="BINDING_INVALID"):
        historical_bytes(tmp_path, THESIS_SOURCE)


def test_another_source_is_outside_the_allowlist(tmp_path):
    _copy_boundary(tmp_path)
    manifest = tmp_path / THESIS_MANIFEST
    spec = json.loads(manifest.read_bytes())
    spec["source_path"] = "runtime_paths.py"
    manifest.write_text(json.dumps(spec), encoding="utf-8")
    with pytest.raises(ValueError, match="SCOPE_INVALID"):
        historical_bytes(tmp_path, THESIS_SOURCE)
    spec = json.loads((ROOT / THESIS_MANIFEST).read_bytes())
    spec["extra_source"] = "runtime_paths.py"
    manifest.write_text(json.dumps(spec), encoding="utf-8")
    with pytest.raises(ValueError, match="SCOPE_INVALID"):
        historical_bytes(tmp_path, THESIS_SOURCE)


def test_historical_domain_digest_mismatch_fails(tmp_path):
    _copy_domain(tmp_path)
    manifest = tmp_path / THESIS_MANIFEST
    spec = json.loads(manifest.read_bytes())
    spec["historical_e4_v2_digest"] = "0" * 64
    manifest.write_text(json.dumps(spec), encoding="utf-8")
    with pytest.raises(ValueError, match="HISTORICAL_DIGEST_MISMATCH"):
        active_thesis_evidence_identity(tmp_path)


def test_active_domain_digest_mismatch_fails(tmp_path):
    _copy_domain(tmp_path)
    manifest = tmp_path / THESIS_MANIFEST
    spec = json.loads(manifest.read_bytes())
    spec["active_e4_v2_digest"] = "0" * 64
    manifest.write_text(json.dumps(spec), encoding="utf-8")
    with pytest.raises(ValueError, match="ACTIVE_DIGEST_MISMATCH"):
        active_thesis_evidence_identity(tmp_path)


def test_t0_does_not_read_post_enrichment(tmp_path):
    import stocklookup_core.research.thesis_evidence_production as engine
    from test_thesis_evidence_stage2 import fixture, records
    from test_thesis_technical_v2_lineage import _write_batch
    args, _row, context, _bound, _path, _flow = fixture(tmp_path)
    _write_batch(tmp_path, {"VNM": context})
    current = engine.build(**args, stage="current")
    current_manifest = json.loads((tmp_path / current["path"]).read_bytes())
    assert current_manifest["inputs"]["sources"]["technical"]["post_t0_not_admitted_to_t0"] is True
    t0 = engine.build(**args, stage="t0", origin="SEAL_TIME")
    manifest = json.loads((tmp_path / t0["path"]).read_bytes())
    assert "technical" not in manifest["inputs"]["sources"]
    assert manifest["inputs"]["technical_context_digest"] == EMPTY
    view = records(t0, tmp_path)["VNM"]
    assert "technical" not in view["source_pointers"]
    assert view["post_items_in_t0"] == 0
