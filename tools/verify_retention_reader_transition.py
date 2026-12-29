"""Offline source conservation for Owner-approved source transitions.

The original manifest/pins stay unchanged. Historical bytes come only from the exact
archived source after both sides have been read and hashed. Active execution always
hashes active source; no digest spoofing or historical receipt adoption is provided.
"""
from __future__ import annotations

import ast
import hashlib
import json
from pathlib import Path

from tools import qualify_e4_infrastructure as e4

READER = "prospective_decision_retention.py"
ARCHIVE = "tests/fixtures/retention_reader_v1.py.txt"
MANIFEST = "tests/fixtures/retention_reader_transition_v2.json"
STORAGE_MANIFEST = "tests/fixtures/storage_portability_source_transition_v1.json"
VALUATION_MANIFEST = "tests/fixtures/evidence_valuation_orchestration_source_transition_v1.json"
VALUATION_CONTRACT = "evidence_valuation_orchestration_source_transition/v1"
VALUATION_BASE = "de90c6b94c7bb2377bedd7e2a1c809498d22926a"
VALUATION_SOURCES = (
    "canonical_daily_operation.py",
    "canonical_post_close_pipeline.py",
)
THESIS_MANIFEST = "tests/fixtures/thesis_evidence_production_source_transition_v1.json"
THESIS_CONTRACT = "thesis_evidence_production_source_transition/v1"
THESIS_BASE = "de90c6b94c7bb2377bedd7e2a1c809498d22926a"
THESIS_SOURCE = "stocklookup_core/research/thesis_evidence_production.py"
THESIS_ARCHIVE = "tests/fixtures/thesis_evidence_v1_sources/thesis_evidence_production.py.txt"
THESIS_SCOPE = "EXACT_ONE_FILE_OWNER_APPROVED_NOT_A_GENERAL_TRANSITION"
_THESIS_FIELDS = frozenset({
    "contract_version", "workstream", "base_commit", "source_path", "archive",
    "prior_sha256_lf", "active_sha256_lf", "historical_e4_v2_digest", "active_e4_v2_digest",
    "rejected_mixed_digest", "exception_scope", "release_authority", "compatibility",
})
FINANCIAL_RESEARCH_MANIFEST = "tests/fixtures/financial_research_source_transition_v1.json"


LAYOUT_MANIFEST = "tests/fixtures/repository_layout_source_transition_v1.json"
LAYOUT_CONTRACT = "repository_layout_source_transition/v1"
LAYOUT_BASE = "92fe761287f08d97ab88602dbe9349ab656a1fe6"
LAYOUT_SCOPE = "EXACT_IMPORT_RETARGET_ONLY_NO_BEHAVIOR_CHANGE"
# Each admitted source and the transition manifest that already governs its live digest.
LAYOUT_SOURCES = {
    "stocklookup.py": FINANCIAL_RESEARCH_MANIFEST,
    "tools/run_owner_daily.py": STORAGE_MANIFEST,
    "canonical_daily_operation.py": VALUATION_MANIFEST,
    "canonical_post_close_pipeline.py": VALUATION_MANIFEST,
}

CAPACITY_SOURCE = "tools/run_owner_daily.py"
CAPACITY_MANIFEST = "tests/fixtures/owner_daily_capacity_source_transition_v1.json"
CAPACITY_ARCHIVE = "tests/fixtures/owner_daily_capacity_v1_sources/tools/run_owner_daily.py.txt"
LAUNCHER_MANIFEST = "tests/fixtures/owner_daily_launcher_source_transition_v1.json"
LAUNCHER_SOURCES = ("tools/run_owner_daily.py", "stocklookup.py")
IID_RUNTIME_MANIFEST = "tests/fixtures/owner_daily_iid_runtime_memory_source_transition_v1.json"
IID_RUNTIME_BASE = "eaaf7c946d54b2f6b0ef41137b8dfa294e3dc77d"
IID_RUNTIME_SCOPE = "EXACT_IID_RUNTIME_MEMORY_CORRECTIVE_ONLY"
IID_RUNTIME_SOURCES = (
    "tools/run_owner_daily.py",
    "canonical_post_close_pipeline.py",
    "stocklookup_core/decision/integrated_investment_decision_product.py",
)
TPLUS_RESUME_MANIFEST = "tests/fixtures/tplus_resumable_feedback_source_transition_v1.json"
TPLUS_RESUME_BASE = "de40f25a6f647b907bc58dff513eb4f7b1bbba0c"
TPLUS_RESUME_SCOPE = "EXACT_TPLUS_RESUMABLE_FEEDBACK_ONLY"
TPLUS_RESUME_SOURCE = "prospective_feedback_streaming.py"
TPLUS_DAILY_MANIFEST = "tests/fixtures/tplus_daily_incremental_source_transition_v1.json"
TPLUS_DAILY_ARCHIVE = "tests/fixtures/tplus_daily_incremental_v1_sources/prospective_feedback_streaming.py.txt"
TPLUS_DAILY_BASE = "53c7d8e8300283e8d6c8386e7281175d3f0f5aba"
TPLUS_REAL_CORPUS_MANIFEST = "tests/fixtures/tplus_real_t0_corpus_source_transition_v1.json"
TPLUS_REAL_CORPUS_BASE = "f56cab5e7c2bd821898cd8bee5a5a90f2ffa3551"
TPLUS_REAL_CORPUS_SCOPE = "EXACT_TPLUS_EVIDENCE_ROOT_AND_EMPTY_CORPUS_REFUSAL_ONLY"
TPLUS_REAL_CORPUS_SOURCES = (TPLUS_RESUME_SOURCE, "canonical_post_close_pipeline.py")
TPLUS_INCREMENTAL_MANIFEST = "tests/fixtures/tplus_incremental_cost_v2_source_transition_v1.json"
TPLUS_INCREMENTAL_BASE = "f43471435403c0de8efc2e6fd800e2b83356b9b6"
TPLUS_INCREMENTAL_SCOPE = "EXACT_TPLUS_INCREMENTAL_COST_ONLY"
TPLUS_INCREMENTAL_ARCHIVE = "tests/fixtures/tplus_incremental_cost_v2_sources/prospective_feedback_streaming.py.txt"
TPLUS_FEEDBACK_IO_MANIFEST = "tests/fixtures/tplus_feedback_io_source_transition_v1.json"
TPLUS_FEEDBACK_IO_ARCHIVE = "tests/fixtures/tplus_feedback_io_v1_sources/prospective_feedback_streaming.py.txt"
TPLUS_FEEDBACK_IO_BASE = "c75cce1ec5d442476a083f4a2e3494464bebd525"
TPLUS_FEEDBACK_IO_SCOPE = "SETTLED_READ_AND_ASSEMBLY_READBACK_ONLY"
TPLUS_M1B_MANIFEST = "tests/fixtures/tplus_incremental_cost_v2_m1b_source_transition_v1.json"
STORAGE_REUSE_D4A_MANIFEST = "tests/fixtures/storage_reuse_d4a_source_transition_v1.json"
STORAGE_REUSE_D4A_BASE = "0258f391bd3e81256a7480dd171062a76af6d9ca"
STORAGE_REUSE_D4A_SCOPE = "EXACT_STORAGE_REUSE_D4A_SWITCHES_AND_IID_VIEW_LINK_ONLY"
STORAGE_REUSE_D4A_SOURCE = "canonical_post_close_pipeline.py"
STORAGE_REUSE_D4A_ARCHIVE = "tests/fixtures/storage_reuse_d4a_sources/canonical_post_close_pipeline.py.txt"
TPLUS_M1B_BASE = "dc220164b6a4eb2b6fbec8175e588d6de9ab5553"
TPLUS_M1B_SCOPE = "EXACT_TPLUS_INCREMENTAL_COST_M1B_ONLY"
TPLUS_M1B_ARCHIVE = "tests/fixtures/tplus_incremental_cost_v2_m1b_sources/prospective_feedback_streaming.py.txt"
THESIS_ROOT_MANIFEST = "tests/fixtures/thesis_current_technical_root_source_transition_v1.json"
THESIS_ROOT_BASE = "83897636e1813ad0b6a016c0a8d50b3f5430ea27"
THESIS_ROOT_SCOPE = "EXACT_THESIS_CURRENT_STAGE_ENRICHMENT_ROOT_ONLY"
THESIS_ROOT_ARCHIVE = "tests/fixtures/thesis_current_technical_root_sources/thesis_evidence_production.py.txt"
TPLUS_RETRY_INTEGRITY_MANIFEST = "tests/fixtures/tplus_retry_integrity_source_transition_v1.json"
TPLUS_RETRY_INTEGRITY_BASE = "2beffc479289be5ea17062ebc883f94da61176a1"
TPLUS_RETRY_INTEGRITY_SCOPE = "EXACT_TPLUS_RETRY_IDENTITY_PRE_HANDOFF_BOUNDARY_AND_INCREMENTAL_REUSE_ONLY"
TPLUS_RETRY_INTEGRITY_SOURCES = ("prospective_feedback_streaming.py", "prospective_decision_retention.py",
                                 "prospective_decision_outcome_feedback.py", "canonical_post_close_pipeline.py",
                                 "integrated_decision_prospective_feedback.py")
TPLUS_RETRY_INTEGRITY_ARCHIVE_DIR = "tests/fixtures/tplus_retry_integrity_v1_sources/"
VALUATION_TRUTHFULNESS_MANIFEST = "tests/fixtures/valuation_output_truthfulness_source_transition_v1.json"
VALUATION_TRUTHFULNESS_BASE = "f24956623666ce1b0e85637d159bd4153d435b02"
VALUATION_TRUTHFULNESS_SCOPE = "EXACT_ADDITIVE_VALUATION_METHOD_BASIS_AND_FUNDAMENTAL_SCOPE_PRESENTATION_ONLY"
VALUATION_TRUTHFULNESS_SOURCES = ("ai_research_session_delivery.py",
                                  "stocklookup_core/decision/daily_integrated_decision_brief.py",
                                  "stocklookup_core/decision/integrated_investment_decision_product.py",
                                  "stocklookup_core/financial/fundamental_signal_consumption_contract.py",
                                  "stocklookup_core/research/asymmetric_dislocation_research.py",
                                  "stocklookup_core/valuation/current_research_valuation_context.py")
VALUATION_TRUTHFULNESS_ARCHIVE_DIR = "tests/fixtures/valuation_output_truthfulness_v1_sources/"
TPLUS_TAXONOMY_DIRECTION_MANIFEST = "tests/fixtures/tplus_taxonomy_direction_source_transition_v1.json"
TPLUS_TAXONOMY_DIRECTION_BASE = "7ea5b514ddc53a8ec8f8fd9630863be5a743f4ff"
TPLUS_TAXONOMY_DIRECTION_SCOPE = "EXACT_TPLUS_TAXONOMY_DOWNSIDE_CONFIRMATION_DIRECTION_ONLY"
TPLUS_TAXONOMY_DIRECTION_SOURCES = ("prospective_decision_outcome_feedback.py",)
TPLUS_TAXONOMY_DIRECTION_ARCHIVE_DIR = "tests/fixtures/tplus_taxonomy_direction_v1_sources/"
LEGACY_SUMMARY_MANIFEST = "tests/fixtures/tplus_legacy_summary_fingerprint_source_transition_v1.json"
LEGACY_SUMMARY_BASE = "58b42b664d8e5008bd1e8e16f7cb167b52b60d21"
LEGACY_SUMMARY_SCOPE = "EXACT_TPLUS_LEGACY_SUMMARY_FINGERPRINT_REUSE_ONLY"
LEGACY_SUMMARY_SOURCE = "prospective_decision_outcome_feedback.py"
LEGACY_SUMMARY_ARCHIVE = "tests/fixtures/tplus_legacy_summary_fingerprint_sources/prospective_decision_outcome_feedback.py.txt"
DECISION_CONTEXT_MANIFEST = "tests/fixtures/decision_context_premarket_source_transition_v1.json"
DECISION_CONTEXT_BASE = "73ab3b7f959eeb13f98bdebc8dc7e2496d6f2f4f"
DECISION_CONTEXT_SCOPE = "EXACT_BRIEF_MATCHED_COHORT_AND_MARKET_GATED_ADDITIVE_FIELDS_ONLY"
DECISION_CONTEXT_SOURCE = "stocklookup_core/decision/daily_integrated_decision_brief.py"
DECISION_CONTEXT_ARCHIVE = "tests/fixtures/decision_context_premarket_sources/daily_integrated_decision_brief.py.txt"
DECISION_CONTEXT_PRIOR_SHA256_LF = "928a8098c3884bc52e1e7db9403f19475fab9823964c71bee2dc7f26dfa86492"
OCR_RECOGNITION_MANIFEST = "tests/fixtures/ocr_unit_period_recognition_source_transition_v1.json"
OCR_RECOGNITION_BASE = "b6c34442db28dfd249680e249ae59fc9494bfd84"
OCR_RECOGNITION_SCOPE = "EXACT_OCR_UNIT_LABEL_AND_H1_OPERATING_PERIOD_RECOGNITION_ONLY"
OCR_RECOGNITION_SOURCES = ("financial_statement_unit_resolution.py", "official_financial_period_identity.py")
ARCHITECTURE_BASELINE_SOURCE = "config/architecture_dependency_baseline.json"
ARCHITECTURE_BASELINE_MANIFEST = "tests/fixtures/architecture_dependency_baseline_source_transition_v1.json"
ARCHITECTURE_BASELINE_ARCHIVE = "tests/fixtures/architecture_dependency_baseline_v1.json.txt"
ARCHITECTURE_BASELINE_BASE = "b83fd916b02e245e0c6b10078060809bb31b971d"
ARCHITECTURE_BASELINE_SCOPE = "EXACT_ONE_FILE_M1B_GRANDFATHERED_EDGES_ONLY"
_ARCHITECTURE_BASELINE_FIELDS = frozenset({
    "contract_version", "base_commit", "source_path", "archive",
    "prior_sha256_lf", "active_sha256_lf", "scope", "release_authority",
})
RESIDENT_MANIFEST = "tests/fixtures/owner_daily_resident_iid_source_transition_v1.json"
RESIDENT_SOURCES = ("canonical_daily_operation.py", "stocklookup_core/decision/daily_integrated_decision_brief.py")
RESIDENT_PRIOR_PINS = ("16172dae8073ebef819022b3bad71ca216c22e6c0ddbaa3ea31535fe5557cc7c",
                       "e39c49ee1e20958617d92aaef51b530f27da18003cab59c592670090fc98c5a1")
BRIEF_INPUT_MANIFEST = "tests/fixtures/owner_daily_brief_inputs_source_transition_v1.json"
BRIEF_INPUT_SOURCE = "stocklookup_core/decision/daily_integrated_decision_brief.py"
BRIEF_INPUT_ARCHIVE = "tests/fixtures/owner_daily_brief_inputs_v1_sources/daily_integrated_decision_brief.py.txt"
EVALUATED_INPUT_MANIFEST = "tests/fixtures/owner_daily_evaluated_input_source_transition_v1.json"
EVALUATED_INPUT_SOURCE = "canonical_daily_operation.py"
EVALUATED_INPUT_ARCHIVE = "tests/fixtures/owner_daily_evaluated_input_v1_sources/canonical_daily_operation.py.txt"
POST_PRODUCER_MANIFEST = "tests/fixtures/owner_daily_post_producer_source_transition_v1.json"
POST_PRODUCER_ARCHIVE = "tests/fixtures/owner_daily_post_producer_v1_sources/canonical_daily_operation.py.txt"


def _post_producer_spec(root: Path) -> dict | None:
    path = root / POST_PRODUCER_MANIFEST
    if not path.is_file():
        return None
    spec = json.loads(path.read_bytes())
    digest = "5f5229a90fc24f8728ce48a6f50f804f2fc8fddc33e473bc7003268092173576"
    if (set(spec) != {"contract_version", "base_commit", "scope", "release_authority", "sources",
                      "previous_e4_v2_digest", "active_e4_v2_digest"}
            or spec.get("contract_version") != "owner_daily_post_producer_source_transition/v1"
            or spec.get("base_commit") != "bcca504efacd70c1cd2a4b4cf107ad867cb05474"
            or spec.get("scope") != "EXACT_POST_PRODUCER_ARGUMENT_LIFETIME_ONLY"
            or spec.get("release_authority") != "NOT_GRANTED"
            or spec.get("previous_e4_v2_digest") != digest or spec.get("active_e4_v2_digest") != digest
            or not isinstance(spec.get("sources"), dict) or tuple(spec["sources"]) != (EVALUATED_INPUT_SOURCE,)):
        raise ValueError("POST_PRODUCER_SOURCE_TRANSITION_SCOPE_INVALID")
    return spec


TACTICAL_SHADOW_MANIFEST = "tests/fixtures/owner_daily_tactical_shadow_source_transition_v1.json"
TACTICAL_SHADOW_SOURCES = ("canonical_daily_operation.py", "tools/run_owner_daily.py", "daily_analysis_pipeline.py")
TACTICAL_SHADOW_PIPELINE = "daily_analysis_pipeline.py"  # E2/E3-pinned; peeled first in historical_bytes.


OBSERVER_RESIDENT_RELEASE_MANIFEST = "tests/fixtures/owner_daily_observer_resident_release_v1.json"
OBSERVER_RESIDENT_RELEASE_SOURCE = "canonical_daily_operation.py"
OBSERVER_RESIDENT_RELEASE_ARCHIVE = (
    "tests/fixtures/owner_daily_observer_resident_release_v1_sources/canonical_daily_operation.py.txt"
)
OBSERVER_RESIDENT_RELEASE_PRIOR = "c03249a02f056136f7d4c0e7cef6e3fd15134251759616da30ab835d52758f0a"
E4_V2_DIGEST = "5f5229a90fc24f8728ce48a6f50f804f2fc8fddc33e473bc7003268092173576"


OFFICIAL_SOURCE_REGISTRY_VSDC_FLAG_MANIFEST = "tests/fixtures/official_source_registry_vsdc_flag_source_transition_v1.json"
OFFICIAL_SOURCE_REGISTRY_VSDC_FLAG_SOURCE = "config/official_source_registry.json"
OFFICIAL_SOURCE_REGISTRY_VSDC_FLAG_ARCHIVE = (
    "tests/fixtures/official_source_registry_vsdc_flag_v1_sources/config/official_source_registry.json.txt"
)
OFFICIAL_SOURCE_REGISTRY_VSDC_FLAG_BASE = "e31e560b12612ae4898f9f6ab3e1cb4a620bc3bc"
OFFICIAL_SOURCE_REGISTRY_VSDC_FLAG_SCOPE = "OFFICIAL_SOURCE_REGISTRY_DEFAULT_OFF_VSDC_PROTOTYPE_FLAG_ONLY"
OFFICIAL_SOURCE_REGISTRY_VSDC_FLAG_LINE = b'  "feature_flags": {"vsdc_hose_share_staleness_prototype": false},\n'


def _official_source_registry_vsdc_flag_prior_bytes(root: Path, relative: str, active: bytes) -> bytes:
    active = _phase0c_feedback_publication_prior_bytes(root, relative, active)
    active = _phase0b_sparse_iid_prior_bytes(root, relative, active)
    """Peel the single default-OFF VSDC prototype flag line from official_source_registry.json."""
    active = _phase0_storage_survival_prior_bytes(root, relative, active)
    manifest = root / OFFICIAL_SOURCE_REGISTRY_VSDC_FLAG_MANIFEST
    if relative != OFFICIAL_SOURCE_REGISTRY_VSDC_FLAG_SOURCE or not manifest.is_file():
        return active
    spec = json.loads(manifest.read_bytes())
    if (set(spec) != {"contract_version", "base_commit", "scope", "release_authority",
                      "source_path", "archive", "prior_sha256_lf", "active_sha256_lf"}
            or spec.get("contract_version") != "official_source_registry_vsdc_flag_source_transition/v1"
            or spec.get("base_commit") != OFFICIAL_SOURCE_REGISTRY_VSDC_FLAG_BASE
            or spec.get("scope") != OFFICIAL_SOURCE_REGISTRY_VSDC_FLAG_SCOPE
            or spec.get("release_authority") != "NOT_GRANTED"
            or spec.get("source_path") != OFFICIAL_SOURCE_REGISTRY_VSDC_FLAG_SOURCE
            or spec.get("archive") != OFFICIAL_SOURCE_REGISTRY_VSDC_FLAG_ARCHIVE):
        raise ValueError("OFFICIAL_SOURCE_REGISTRY_VSDC_FLAG_SOURCE_TRANSITION_SCOPE_INVALID")
    prior = (root / OFFICIAL_SOURCE_REGISTRY_VSDC_FLAG_ARCHIVE).read_bytes().replace(b"\r\n", b"\n")
    prior_sha = hashlib.sha256(prior).hexdigest()
    active_sha = hashlib.sha256(active).hexdigest()
    if (spec.get("prior_sha256_lf") != prior_sha or spec.get("active_sha256_lf") != active_sha
            or prior_sha == active_sha
            or active.count(OFFICIAL_SOURCE_REGISTRY_VSDC_FLAG_LINE) != 1
            or active.replace(OFFICIAL_SOURCE_REGISTRY_VSDC_FLAG_LINE, b"", 1) != prior):
        raise ValueError("OFFICIAL_SOURCE_REGISTRY_VSDC_FLAG_SOURCE_TRANSITION_BINDING_INVALID")
    return prior


VSDC_VALUATION_PARENT_PE_SUCCESSOR_MANIFEST = "tests/fixtures/vsdc_valuation_parent_pe_successor_transition_v1.json"
VSDC_VALUATION_PARENT_PE_SUCCESSOR_SOURCE = "stocklookup_core/valuation/market_wide_current_valuation_input_scaleout.py"
VSDC_VALUATION_PARENT_PE_SUCCESSOR_BASE = "e31e560b12612ae4898f9f6ab3e1cb4a620bc3bc"
VSDC_VALUATION_PARENT_PE_SUCCESSOR_SCOPE = "VSDC_REGISTERED_SHARES_VALUATION_ELIGIBILITY_FLAG_OFF_SUCCESSOR_ONLY"


def _vsdc_valuation_parent_pe_successor_prior_bytes(root: Path, relative: str, active: bytes) -> bytes:
    active = _phase0c_feedback_publication_prior_bytes(root, relative, active)
    active = _phase0b_sparse_iid_prior_bytes(root, relative, active)
    """Peel PR #284's default-OFF VSDC registered-share additions back to e31e560b parent-PE bytes."""
    active = _phase0_storage_survival_prior_bytes(root, relative, active)
    manifest = root / VSDC_VALUATION_PARENT_PE_SUCCESSOR_MANIFEST
    if relative != VSDC_VALUATION_PARENT_PE_SUCCESSOR_SOURCE or not manifest.is_file():
        return active
    spec = json.loads(manifest.read_bytes())
    hunks = spec.get("inserted_hunks_lf")
    if (set(spec) != {"contract_version", "base_commit", "scope", "release_authority",
                      "source_path", "prior_sha256_lf", "active_sha256_lf", "inserted_hunks_lf"}
            or spec.get("contract_version") != "vsdc_valuation_parent_pe_successor_transition/v1"
            or spec.get("base_commit") != VSDC_VALUATION_PARENT_PE_SUCCESSOR_BASE
            or spec.get("scope") != VSDC_VALUATION_PARENT_PE_SUCCESSOR_SCOPE
            or spec.get("release_authority") != "NOT_GRANTED"
            or spec.get("source_path") != VSDC_VALUATION_PARENT_PE_SUCCESSOR_SOURCE
            or not isinstance(hunks, list) or not hunks or not all(isinstance(h, str) and h for h in hunks)):
        raise ValueError("VSDC_VALUATION_PARENT_PE_SUCCESSOR_SCOPE_INVALID")
    if hashlib.sha256(active).hexdigest() != spec["active_sha256_lf"]:
        return active
    peeled = active
    for hunk in hunks:
        hunk_bytes = hunk.encode("utf-8")
        if peeled.count(hunk_bytes) != 1:
            raise ValueError("VSDC_VALUATION_PARENT_PE_SUCCESSOR_BINDING_INVALID")
        peeled = peeled.replace(hunk_bytes, b"", 1)
    if (hashlib.sha256(peeled).hexdigest() != spec["prior_sha256_lf"]
            or spec["prior_sha256_lf"] == spec["active_sha256_lf"]):
        raise ValueError("VSDC_VALUATION_PARENT_PE_SUCCESSOR_BINDING_INVALID")
    return peeled


PARENT_PE_MANIFEST = "tests/fixtures/parent_attributable_pe_source_transition_v1.json"
DUAL_READER_TTM_VALUATION_B_TRANSITION_MANIFEST = "tests/fixtures/dual_reader_ttm_valuation_b_source_transition_v1.json"
DUAL_READER_TTM_VALUATION_B_SOURCES = ("ai_research_session_delivery.py",
    "stocklookup_core/valuation/current_research_valuation_context.py")

VALUATION_B_PDF_RUNTIME_MANIFEST = "tests/fixtures/valuation_b_pdf_runtime_source_transition_v1.json"
VALUATION_B_PDF_RUNTIME_SOURCES = (
    "canonical_daily_financial_v2_materialization.py",
    "canonical_post_close_pipeline.py",
    "config/daily_path_launchers.json",
    "constraints.txt",
    "requirements-test.txt",
    "requirements.txt",
    "tools/check_owner_daily_host_preflight.py",
    "tools/derive_market_wide_current_valuation_input_scaleout.py",
    "tools/verify_retention_reader_transition.py",
)

EARNINGS_QUALITY_MANIFEST = "tests/fixtures/earnings_quality_source_transition_v1.json"
EARNINGS_QUALITY_SOURCES = (
    "ai_research_session_delivery.py",
    "canonical_daily_financial_v2_materialization.py",
    "daily_producer_pipeline.py",
    "daily_research_session_operations.py",
    "stocklookup_core/valuation/current_research_valuation_context.py",
    "stocklookup_core/valuation/current_valuation_denominator_integrity.py",
    "stocklookup_core/valuation/provider_research_valuation.py",
    "tools/verify_retention_reader_transition.py",
)

P0_HANDOFF_CAPACITY_MANIFEST = "tests/fixtures/p0_handoff_capacity_source_transition_v1.json"
P0_HANDOFF_CAPACITY_BASE = "bd6ad4142463ea19bcc1c3cd758bc49c4b47ce9a"
P0_HANDOFF_CAPACITY_SCOPE = "P0_HANDOFF_RIGHTS_AND_CAPACITY_RECOVERY_ONLY"
P0_HANDOFF_CAPACITY_SOURCES = (
    "config/daily_path_launchers.json",
    "stocklookup_core/research/ai_handoff_publication.py",
    "tools/check_owner_daily_host_preflight.py",
    "tools/run_owner_daily.py",
    "tools/verify_retention_reader_transition.py",
)


PHASE0C_FEEDBACK_PUBLICATION_MANIFEST = "tests/fixtures/phase0c_feedback_publication_source_transition_v1.json"
PHASE0C_FEEDBACK_PUBLICATION_SOURCES = (
    "prospective_feedback_streaming.py",
    "tools/run_prospective_decision_outcome_feedback.py",
    "canonical_post_close_pipeline.py",
    "decision_outcome_calibration_review.py",
    "tools/inspect_decision_research.py",
    "tools/verify_retention_reader_transition.py",
    "config/daily_path_launchers.json",
)


def _phase0c_feedback_publication_spec(root: Path) -> dict | None:
    manifest = root / PHASE0C_FEEDBACK_PUBLICATION_MANIFEST
    if not manifest.is_file():
        return None
    spec = json.loads(manifest.read_bytes())
    if (set(spec) != {"contract_version", "base_commit", "scope", "release_authority", "sources",
                      "previous_e4_v2_digest", "active_e4_v2_digest", "added_source_sha256_lf", "publication_source_digest"}
            or spec.get("contract_version") != "phase0c_feedback_publication_source_transition/v1"
            or spec.get("base_commit") != "ce7554ccca904ee43e949dc007a1c233a9f646c1"
            or spec.get("scope") != "EXACT_INCREMENTAL_FEEDBACK_PUBLICATION_ONLY"
            or spec.get("release_authority") != "NOT_GRANTED"
            or spec.get("previous_e4_v2_digest") != "b36692ab39021c6b0f483b2ab4dc66c3ebd3bf3a7d5fe1b3deeaf0a396774a95"
            or not isinstance(spec.get("sources"), dict) or tuple(spec["sources"]) != PHASE0C_FEEDBACK_PUBLICATION_SOURCES
            or set(spec.get("added_source_sha256_lf", {})) != {"stocklookup_core/evidence/feedback_publication.py"}):
        raise ValueError("PHASE0C_FEEDBACK_PUBLICATION_SOURCE_TRANSITION_SCOPE_INVALID")
    return spec


L8_STRUCTURE_SETUP_MANIFEST = "tests/fixtures/l8_structure_setup_e4_source_transition_v1.json"
L8_STRUCTURE_SETUP_SOURCES = (
    "stocklookup_core/decision/daily_integrated_decision_brief.py",
    "tools/verify_retention_reader_transition.py",
)


def _l8_structure_setup_spec(root: Path) -> dict | None:
    manifest = root / L8_STRUCTURE_SETUP_MANIFEST
    if not manifest.is_file():
        return None
    spec = json.loads(manifest.read_bytes())
    if (set(spec) != {"contract_version", "base_commit", "scope", "release_authority", "sources",
                      "previous_e4_v2_digest", "active_e4_v2_digest", "unchanged_e4_v1_digest"}
            or spec.get("contract_version") != "l8_structure_setup_e4_source_transition/v1"
            or spec.get("base_commit") != "bb11d479920fb6fcd86089c58c321b05946c5b0e"
            or spec.get("scope") != "EXACT_ADDITIVE_STRUCTURE_SETUP_BRIEF_AND_OFFLINE_VERIFIER_ONLY"
            or spec.get("release_authority") != "NOT_GRANTED"
            or spec.get("previous_e4_v2_digest") != "2b6ab82dc7ed67a82046e1128593807c26f821a6769c3768e1ac1fd63c5963d9"
            or spec.get("unchanged_e4_v1_digest") != "292137b7606de962273aaf1d266eee03bb68647fe9e70ffc21ee55a4217002c2"
            or not isinstance(spec.get("sources"), dict) or tuple(spec["sources"]) != L8_STRUCTURE_SETUP_SOURCES):
        raise ValueError("L8_STRUCTURE_SETUP_SOURCE_TRANSITION_SCOPE_INVALID")
    return spec


def _l8_structure_setup_prior_bytes(root: Path, relative: str, active: bytes) -> bytes:
    if relative not in L8_STRUCTURE_SETUP_SOURCES:
        return active
    spec = _l8_structure_setup_spec(root)
    if spec is None:
        return active
    row = spec["sources"][relative]
    archive = "tests/fixtures/l8_structure_base_setup_watch_v1_sources/" + relative.replace("/", "__") + ".txt"
    if set(row) != {"archive", "prior_sha256_lf", "active_sha256_lf"} or row.get("archive") != archive:
        raise ValueError("L8_STRUCTURE_SETUP_SOURCE_TRANSITION_SCOPE_INVALID")
    if hashlib.sha256(active).hexdigest() != row["active_sha256_lf"]:
        return active  # A downstream exact binding rejects unknown/mixed live bytes.
    prior = (root / archive).read_bytes().replace(b"\r\n", b"\n")
    if (hashlib.sha256(prior).hexdigest() != row["prior_sha256_lf"]
            or row["prior_sha256_lf"] == row["active_sha256_lf"]):
        raise ValueError("L8_STRUCTURE_SETUP_SOURCE_TRANSITION_BINDING_INVALID")
    return prior


LEAN_DAILY_MANIFEST = "tests/fixtures/lean_daily_phase2b_source_transition_v1.json"
LEAN_DAILY_SOURCES = (
    "daily_session_level2_package.py",
    "stocklookup_core/research/thesis_evidence_production.py",
    "tools/run_market_wide_current_liquidity_research.py",
    "stocklookup_core/evidence/source_verifier_receipts.py",
    "tools/verify_retention_reader_transition.py",
)


def _lean_daily_spec(root: Path) -> dict | None:
    path = root / LEAN_DAILY_MANIFEST
    if not path.is_file():
        return None
    spec = json.loads(path.read_bytes())
    if (set(spec) != {"contract_version", "base_commit", "scope", "release_authority", "sources",
                      "previous_e4_v1_digest", "active_e4_v1_digest", "previous_e4_v2_digest", "active_e4_v2_digest"}
            or spec.get("contract_version") != "lean_daily_phase2b_source_transition/v1"
            or spec.get("base_commit") != "b67682a9250553daee89d6269c00533e4bf748aa"
            or spec.get("scope") != "BOUNDED_TECHNICAL_QUARANTINE_LIQUIDITY_REUSE_AND_T0_REVERIFY"
            or spec.get("release_authority") != "NOT_GRANTED"
            or tuple(spec.get("sources", {})) != LEAN_DAILY_SOURCES):
        raise ValueError("LEAN_DAILY_SOURCE_TRANSITION_SCOPE_INVALID")
    return spec


def _lean_daily_prior_bytes(root: Path, relative: str, live: bytes) -> bytes:
    spec = _lean_daily_spec(root)
    if spec is None or relative not in LEAN_DAILY_SOURCES:
        return live
    row = spec["sources"][relative]
    archive = "tests/fixtures/lean_daily_phase2b_v1_sources/" + relative.replace("/", "__") + ".txt"
    if set(row) != {"archive", "prior_sha256_lf", "active_sha256_lf"} or row["archive"] != archive:
        raise ValueError("LEAN_DAILY_SOURCE_TRANSITION_SCOPE_INVALID")
    # Already-peeled predecessor bytes are legal inside the historical chain.
    digest = hashlib.sha256(live).hexdigest()
    if digest == row["prior_sha256_lf"]:
        return live
    if digest != row["active_sha256_lf"]:
        return live  # Older chain links remain unchanged; current execution is checked separately.
    prior = (root / archive).read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(prior).hexdigest() != row["prior_sha256_lf"] or prior == live:
        raise ValueError("LEAN_DAILY_SOURCE_TRANSITION_BINDING_INVALID")
    return prior


def _verify_lean_daily_live_sources(root: Path, spec: dict) -> None:
    for relative in LEAN_DAILY_SOURCES:
        live = _e4_tail_source_bytes(root, relative).replace(b"\r\n", b"\n")
        if hashlib.sha256(live).hexdigest() != spec["sources"][relative]["active_sha256_lf"]:
            raise ValueError("LEAN_DAILY_SOURCE_TRANSITION_BINDING_INVALID")
        _lean_daily_prior_bytes(root, relative, live)


#: Successors that follow the standard schema, oldest first. Append new successors here.
STANDARD_SUCCESSORS = (
    "phase0d_valuation_context_dedup_corrective",
    "phase1a1_lean_daily_corrective",
    "phase1c_financial_parse_cache_corrective",
    "phase1b_private_surface_corrective",
    "compaction_location_fingerprint_corrective",
    "phase2b_engine_observations_corrective",
    "l1_private_local_valuation_corrective",
    "l2_current_share_basis_corrective",
    "l3_vowner_data_refresh_corrective",
    "l4_vowner_fundamental_trends_corrective",
    "l5_vowner_research_screen_corrective",
    "phase1a2_calendar_identity_corrective",
    "l9_price_freshness_corrective",
    "l6_decision_communication_corrective",
    "l7_valuation_basis_integrity_corrective",
    "l8_structure_base_setup_watch_corrective",
    "w2_bounded_release_snapshot_corrective",
    "w2_registered_share_conflict_corrective",
    "w2_l6_degenerate_invalidation_corrective",
    "phase2_b1b2_d1_workbench_corrective",
    "lean_daily_phase2b_corrective",
    "private_dashboard_independence_corrective",
    "root_consolidation_v7_v8_corrective",
    "private_dashboard_research_corrective",
    "research_suite_valuation_integration_corrective",
    "wave_20261215_consolidation_research_corrective",
    "major_consolidation_20261215_corrective",
    "major_consolidation_v11_20261215_corrective",
    "major_consolidation_v12_20261215_corrective",
    "major_consolidation_v13_pit_ca_20261215_corrective",
    "macro_a_historical_name_resolution_corrective",
    "macro_b_domain_package_consolidation_corrective",
    "macro_b2_foundation_corrective",
    "macro_b3_feedback_corrective",
    "macro_b4_domain_corrective",
    "macro_b5_session_corrective",
    "observer_bounds_corrective",
    "venue_transfer_corrective",
    "public_path_hygiene_corrective",
    "valuation_period_label_corrective",
    "liquidity_rotation_planner_corrective",
    "local_valuation_reasons_presentation_corrective",
    "canonical_json_c_stream_corrective",
    "last_trade_research_price_corrective",
    "sector_rotation_private_surface_corrective",
    "event_calendar_private_surface_corrective",
    "dnse_connection_reuse_corrective",
    "foreign_flow_private_surface_corrective",
    "foreign_flow_enrichment_keepalive_corrective",
    "board_composition_private_surface_corrective",
    "decision_track_record_private_surface_corrective",
    "private_surface_labels_corrective",
    "private_surface_enum_labels_corrective",
    "catalyst_axis_alignment_corrective",
    "ticker_liquidity_display_corrective",
    "algolab_owner_provider_corrective",
    "owner_surface_readability_corrective",
    "operating_context_card_corrective",
    "share_exdate_guard_corrective",
    "one_off_earnings_corrective",
    "pending_rights_registration_corrective",
    "profit_mix_hint_corrective",
    "research_inputs_corrective",
    "bank_cost_company_debt_corrective",
    "auditor_exchange_notice_corrective",
    "company_debt_batch2_corrective",
    "hose_status_debt_batch3_corrective",
    "filing_warnings_corrective",
    "explore_readability_corrective",
    "holdings_exchange_status",
    "upcoming_rights_calendar",
    "rights_debt_batch2",
    "annual_plan_card",
    "bond_watch_card",
    "plan_debt_ttm_batch3",
    "ttm_audit_batch4",
    "oneoff_audit_batch5",
    "ttm_plan_batch6",
    "ttm_confirmed_batch7",
    "ttm_confirmed_batch8",
    "ttm_confirmed_batch9",
    "ttm_confirmed_batch10",
    "ttm_confirmed_batch11",
    "structured_warning_merge_corrective",
    "handoff_algolab_withholding_corrective",
    "algolab_insurance_form_corrective",
    "venue_suspension_label_corrective",
    "debt_outlook_batch13",
    "cash_dividends_batch14",
    "fiscal_years_batch15",
    "reviewed_shares_batch16",
    "reviewed_data_batch17",
    "reviewed_data_batch18",
    "reviewed_data_batch19",
    "reviewed_data_batch20",
    "reviewed_data_batch21",
    "reviewed_data_batch22",
    "reviewed_data_batch23",
    "reviewed_data_batch24",
    "reviewed_data_batch25",
    "reviewed_data_batch26",
    "reviewed_data_batch27",
    "reviewed_data_batch28",
    "reviewed_data_batch29",
    "reviewed_data_batch30",
    "reviewed_data_batch31",
    "reviewed_data_batch32",
    "reviewed_data_batch33",
    "reviewed_data_batch34",
    "reviewed_data_batch35",
    "reviewed_data_batch36",
    "reviewed_data_batch37",
    "reviewed_data_batch38",
    "reviewed_data_batch39",
    "reviewed_data_batch40",
    "reviewed_data_batch41",
    "reviewed_data_batch42",
    "reviewed_data_batch43",
    "reviewed_data_batch44",
    "reviewed_data_batch45",
    "reviewed_data_batch46",
    "reviewed_data_batch47",
    "reviewed_data_batch48",
    "reviewed_data_batch49",
    "reviewed_data_batch50",
    "reviewed_data_batch51",
    "reviewed_data_batch52",
    "reviewed_data_batch53",
    "reviewed_data_batch54",
    "reviewed_data_batch55",
    "reviewed_data_batch56",
    "reviewed_data_batch57",
    "reviewed_data_batch58",
    "reviewed_data_batch59",
    "reviewed_data_batch60",
    "reviewed_data_batch61",
    "reviewed_data_batch62",
    "reviewed_data_batch63",
    "reviewed_data_batch64",
    "reviewed_data_batch65",
    "reviewed_data_batch66",
    "reviewed_data_batch67",
    "reviewed_data_batch68",
    "reviewed_data_batch69",
    "reviewed_data_batch70",
    "reviewed_data_batch71",
    "reviewed_data_batch72",
    "reviewed_data_batch73",
    "reviewed_data_batch74",
    "host_check_encoded_v1",
    "lean_daily_v1",
    "lean_daily_v2",
    "lean_daily_v3",
    "lean_daily_v4",
    "owner_statement_v1",
    "owner_statement_v2",
    "release_stack_20261229_v1",
)


def _sha_lf(data: bytes) -> str:
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


_RECEIPTS: dict = {}


def _receipt(path):
    try:
        stat = path.stat()
    except FileNotFoundError:
        return None
    key = (str(path), stat.st_mtime_ns, stat.st_size)
    if key not in _RECEIPTS:
        _RECEIPTS.clear()
        _RECEIPTS[key] = json.loads(path.read_bytes())
    return _RECEIPTS[key]


def peel_standard_source(root, relative, data: bytes, *, after: str | None = None) -> bytes:
    """Map live source bytes back to the bytes before every standard successor that changed them.

    Uses the successor's own active/prior pins and its archived prior source; any mismatch leaves
    the bytes unchanged, so a tampered or unrelated file is never silently substituted.
    """
    root = Path(root)
    receipt = _receipt(root / "config/owner_daily_capacity_qualification.json")
    if receipt is None:
        return data
    names = STANDARD_SUCCESSORS[STANDARD_SUCCESSORS.index(after) + 1:] if after else STANDARD_SUCCESSORS
    for name in reversed(names):
        corrective = receipt.get(name)
        if not corrective or relative not in corrective.get("prior_source_sha256_lf", {}):
            continue
        if _sha_lf(data) != corrective["active_source_sha256_lf"][relative]:
            continue
        archive = root / corrective["source_archive"] / (relative.replace("/", "__") + ".txt")
        prior = archive.read_bytes().replace(b"\r\n", b"\n")
        if _sha_lf(prior) != corrective["prior_source_sha256_lf"][relative]:
            raise AssertionError(f"CAPACITY_SUCCESSOR_ARCHIVE_INVALID:{name}:{relative}")
        data = prior
    return data


#: Standard successor whose sources are the E4 transition chain head (lean-daily link).
E4_CHAIN_HEAD_SUCCESSOR = "lean_daily_phase2b_corrective"


def removed_source_bytes(root, relative: str) -> bytes:
    """Digest-verified last pinned bytes of a path a standard successor removed."""
    root = Path(root)
    receipt = _receipt(root / "config/owner_daily_capacity_qualification.json") or {}
    corrective = next((receipt[name] for name in reversed(STANDARD_SUCCESSORS)
                       if relative in (receipt.get(name) or {}).get("removed_source_sha256_lf", {})), None)
    if corrective is None:
        raise FileNotFoundError(root / relative)
    archive = root / corrective["source_archive"] / (relative.replace("/", "__") + ".txt")
    prior = archive.read_bytes()
    if _sha_lf(prior) != corrective["removed_source_sha256_lf"][relative]:
        raise AssertionError(f"CAPACITY_RELOCATION_ARCHIVE_INVALID:{relative}")
    return prior


def _live_source_bytes(root: Path, relative: str) -> bytes:
    """A relocated historical path starts at its digest-verified final flat source."""
    path = root / relative
    if path.is_file():
        return path.read_bytes()
    return removed_source_bytes(root, relative)


def _e4_tail_source_bytes(root: Path, relative: str) -> bytes:
    """Reproduce the E4 chain head through later standard source transitions."""
    live = _live_source_bytes(root, relative).replace(b"\r\n", b"\n")
    return peel_standard_source(root, relative, live, after=E4_CHAIN_HEAD_SUCCESSOR)


def _e4_tail_digest(root: Path, version: str) -> str:
    """E4 code digest over ``_e4_tail_source_bytes`` (same algorithm as ``source_identity``)."""
    digest = hashlib.sha256(b"e4_infrastructure_source/v2\0" if version == "v2" else b"")
    sources = list(e4.V1_SOURCES) + ([(p, p) for p in e4.V2_SOURCES] if version == "v2" else [])
    for label, relative in sources:
        digest.update(label.encode() + b"\0" + hashlib.sha256(_e4_tail_source_bytes(root, relative)).digest())
    return digest.hexdigest()


def _lean_daily_predecessor_digest(root: Path, version: str) -> str:
    digest = hashlib.sha256(b"e4_infrastructure_source/v2\0" if version == "v2" else b"")
    sources = list(e4.V1_SOURCES) + ([(p, p) for p in e4.V2_SOURCES] if version == "v2" else [])
    for label, relative in sources:
        live = _e4_tail_source_bytes(root, relative).replace(b"\r\n", b"\n")
        prior = _lean_daily_prior_bytes(root, relative, live)
        digest.update(label.encode() + b"\0" + hashlib.sha256(prior).digest())
    return digest.hexdigest()


def _phase0c_feedback_publication_prior_bytes(root: Path, relative: str, active: bytes) -> bytes:
    active = peel_standard_source(root, relative, active)
    active = _lean_daily_prior_bytes(root, relative, active)
    active = _l8_structure_setup_prior_bytes(root, relative, active)
    if relative not in PHASE0C_FEEDBACK_PUBLICATION_SOURCES:
        return active
    spec = _phase0c_feedback_publication_spec(root)
    if spec is None:
        return active
    row = spec["sources"][relative]
    archive = "tests/fixtures/phase0c_feedback_publication_v1_sources/" + relative.replace("/", "__") + ".txt"
    if set(row) != {"archive", "prior_sha256_lf", "active_sha256_lf"} or row.get("archive") != archive:
        raise ValueError("PHASE0C_FEEDBACK_PUBLICATION_SOURCE_TRANSITION_SCOPE_INVALID")
    if hashlib.sha256(active).hexdigest() != row["active_sha256_lf"]:
        return active
    prior = (root / archive).read_bytes().replace(b"\r\n", b"\n")
    if (hashlib.sha256(prior).hexdigest() != row["prior_sha256_lf"]
            or row["prior_sha256_lf"] == row["active_sha256_lf"]):
        raise ValueError("PHASE0C_FEEDBACK_PUBLICATION_SOURCE_TRANSITION_BINDING_INVALID")
    return prior


PHASE0B_SPARSE_IID_MANIFEST = "tests/fixtures/phase0b_sparse_iid_source_transition_v1.json"
PHASE0B_SPARSE_IID_SOURCES = (
    "ai_research_session_delivery.py",
    "stocklookup_core/decision/current_research_decision_input.py",
    "stocklookup_core/decision/daily_integrated_decision_brief.py",
    "stocklookup_core/decision/integrated_investment_decision_product.py",
    "stocklookup_core/portfolio/action_center_opportunity_cost.py",
    "tools/verify_retention_reader_transition.py",
)


def _phase0b_sparse_iid_spec(root: Path) -> dict | None:
    manifest = root / PHASE0B_SPARSE_IID_MANIFEST
    if not manifest.is_file():
        return None
    spec = json.loads(manifest.read_bytes())
    if (set(spec) != {"contract_version", "base_commit", "scope", "release_authority", "sources",
                      "previous_e4_v2_digest", "active_e4_v2_digest"}
            or spec.get("contract_version") != "phase0b_sparse_iid_source_transition/v1"
            or spec.get("base_commit") != "3c6e6c01eba56c64225859200102ad77559ca1e1"
            or spec.get("scope") != "EXACT_SPARSE_IID_RECORD_REFERENCES_ONLY"
            or spec.get("release_authority") != "NOT_GRANTED"
            or spec.get("previous_e4_v2_digest") != "788006c176614dfd2f927ce35125ba65299a380ff6cfdf289dacc9c0c719c719"
            or not isinstance(spec.get("sources"), dict) or tuple(spec["sources"]) != PHASE0B_SPARSE_IID_SOURCES):
        raise ValueError("PHASE0B_SPARSE_IID_SOURCE_TRANSITION_SCOPE_INVALID")
    return spec


def _phase0b_sparse_iid_prior_bytes(root: Path, relative: str, active: bytes) -> bytes:
    active = _phase0c_feedback_publication_prior_bytes(root, relative, active)
    if relative not in PHASE0B_SPARSE_IID_SOURCES:
        return active
    spec = _phase0b_sparse_iid_spec(root)
    if spec is None:
        return active
    row = spec["sources"][relative]
    archive = "tests/fixtures/phase0b_sparse_iid_v1_sources/" + relative.replace("/", "__") + ".txt"
    if set(row) != {"archive", "prior_sha256_lf", "active_sha256_lf"} or row.get("archive") != archive:
        raise ValueError("PHASE0B_SPARSE_IID_SOURCE_TRANSITION_SCOPE_INVALID")
    if hashlib.sha256(active).hexdigest() != row["active_sha256_lf"]:
        return active
    prior = (root / archive).read_bytes().replace(b"\r\n", b"\n")
    if (hashlib.sha256(prior).hexdigest() != row["prior_sha256_lf"]
            or row["prior_sha256_lf"] == row["active_sha256_lf"]):
        raise ValueError("PHASE0B_SPARSE_IID_SOURCE_TRANSITION_BINDING_INVALID")
    return prior


PHASE0_STORAGE_SURVIVAL_MANIFEST = "tests/fixtures/phase0_storage_survival_source_transition_v1.json"
PHASE0_STORAGE_SURVIVAL_BASE = "f278b54138491fb91128d122d75ea41715869c11"
PHASE0_STORAGE_SURVIVAL_SCOPE = "PHASE0_STORAGE_SURVIVAL_FEEDBACK_DEDUP_AND_SEALED_SESSION_COMPACTION_ONLY"
PHASE0_STORAGE_SURVIVAL_SOURCES = (
    "canonical_post_close_pipeline.py",
    "decision_intelligence_coverage_calibration.py",
    "tools/run_owner_daily.py",
    "tools/verify_retention_reader_transition.py",
    "config/daily_path_launchers.json",
)


def _phase0_storage_survival_spec(root: Path) -> dict | None:
    manifest = root / PHASE0_STORAGE_SURVIVAL_MANIFEST
    if not manifest.is_file():
        return None
    spec = json.loads(manifest.read_bytes())
    if (set(spec) != {"contract_version", "base_commit", "scope", "release_authority", "sources",
                      "previous_e4_v2_digest", "active_e4_v2_digest"}
            or spec.get("contract_version") != "phase0_storage_survival_source_transition/v1"
            or spec.get("base_commit") != PHASE0_STORAGE_SURVIVAL_BASE
            or spec.get("scope") != PHASE0_STORAGE_SURVIVAL_SCOPE
            or spec.get("release_authority") != "NOT_GRANTED"
            or spec.get("active_e4_v2_digest") != spec.get("previous_e4_v2_digest")
            or not isinstance(spec.get("sources"), dict) or tuple(spec["sources"]) != PHASE0_STORAGE_SURVIVAL_SOURCES):
        raise ValueError("PHASE0_STORAGE_SURVIVAL_SOURCE_TRANSITION_SCOPE_INVALID")
    return spec


def _phase0_storage_survival_prior_bytes(root: Path, relative: str, active: bytes) -> bytes:
    active = _phase0c_feedback_publication_prior_bytes(root, relative, active)
    active = _phase0b_sparse_iid_prior_bytes(root, relative, active)
    """Peel the newest successor: its exact live bytes map to the archived P0-era bytes.

    Any other bytes pass through unchanged, so every older layer still fails closed on them.
    """
    if relative not in PHASE0_STORAGE_SURVIVAL_SOURCES:
        return active
    spec = _phase0_storage_survival_spec(root)
    if spec is None:
        return active
    row = spec["sources"][relative]
    archive = "tests/fixtures/phase0_storage_survival_v1_sources/" + relative.replace("/", "__") + ".txt"
    if set(row) != {"archive", "prior_sha256_lf", "active_sha256_lf"} or row.get("archive") != archive:
        raise ValueError("PHASE0_STORAGE_SURVIVAL_SOURCE_TRANSITION_SCOPE_INVALID")
    if hashlib.sha256(active).hexdigest() != row["active_sha256_lf"]:
        return active
    prior = (root / archive).read_bytes().replace(b"\r\n", b"\n")
    prior_sha = hashlib.sha256(prior).hexdigest()
    if prior_sha != row["prior_sha256_lf"] or prior_sha == row["active_sha256_lf"]:
        raise ValueError("PHASE0_STORAGE_SURVIVAL_SOURCE_TRANSITION_BINDING_INVALID")
    return prior


def _p0_handoff_capacity_spec(root: Path) -> dict | None:
    manifest = root / P0_HANDOFF_CAPACITY_MANIFEST
    if not manifest.is_file():
        return None
    spec = json.loads(manifest.read_bytes())
    if (set(spec) != {"contract_version", "base_commit", "scope", "release_authority", "sources",
                      "previous_e4_v2_digest", "active_e4_v2_digest"}
            or spec.get("contract_version") != "p0_handoff_capacity_source_transition/v1"
            or spec.get("base_commit") != P0_HANDOFF_CAPACITY_BASE
            or spec.get("scope") != P0_HANDOFF_CAPACITY_SCOPE
            or spec.get("release_authority") != "NOT_GRANTED"
            or spec.get("previous_e4_v2_digest") != "788006c176614dfd2f927ce35125ba65299a380ff6cfdf289dacc9c0c719c719"
            or spec.get("active_e4_v2_digest") != spec["previous_e4_v2_digest"]
            or not isinstance(spec.get("sources"), dict) or tuple(spec["sources"]) != P0_HANDOFF_CAPACITY_SOURCES):
        raise ValueError("P0_HANDOFF_CAPACITY_SOURCE_TRANSITION_SCOPE_INVALID")
    return spec


def _p0_handoff_capacity_prior_bytes(root: Path, relative: str, active: bytes) -> bytes:
    active = _phase0c_feedback_publication_prior_bytes(root, relative, active)
    active = _phase0b_sparse_iid_prior_bytes(root, relative, active)
    active = _phase0_storage_survival_prior_bytes(root, relative, active)
    if relative not in P0_HANDOFF_CAPACITY_SOURCES:
        return active
    spec = _p0_handoff_capacity_spec(root)
    if spec is None:
        return active
    row = spec["sources"][relative]
    archive = "tests/fixtures/p0_handoff_capacity_v1_sources/" + relative.replace("/", "__") + ".txt"
    if set(row) != {"archive", "prior_sha256_lf", "active_sha256_lf"} or row.get("archive") != archive:
        raise ValueError("P0_HANDOFF_CAPACITY_SOURCE_TRANSITION_SCOPE_INVALID")
    prior = (root / archive).read_bytes().replace(b"\r\n", b"\n")
    prior_sha = hashlib.sha256(prior).hexdigest()
    if (prior_sha != row["prior_sha256_lf"] or prior_sha == row["active_sha256_lf"]
            or hashlib.sha256(active).hexdigest() not in {prior_sha, row["active_sha256_lf"]}):
        raise ValueError("P0_HANDOFF_CAPACITY_SOURCE_TRANSITION_BINDING_INVALID")
    return prior


def _earnings_quality_spec(root: Path) -> dict | None:
    manifest = root / EARNINGS_QUALITY_MANIFEST
    if not manifest.is_file():
        return None
    spec = json.loads(manifest.read_bytes())
    if (set(spec) != {"contract_version", "base_commit", "scope", "release_authority", "sources",
                      "previous_e4_v2_digest", "active_e4_v2_digest"}
            or spec.get("contract_version") != "earnings_quality_source_transition/v1"
            or spec.get("base_commit") != "707ec26f8166dcc30e039d4113d8dc6b4b8b7fe0"
            or spec.get("scope") != "EARNINGS_QUALITY_COMPATIBILITY_PIN_UPDATE_ONLY"
            or spec.get("release_authority") != "NOT_GRANTED"
            or spec.get("previous_e4_v2_digest") != "788006c176614dfd2f927ce35125ba65299a380ff6cfdf289dacc9c0c719c719"
            or spec.get("active_e4_v2_digest") != spec["previous_e4_v2_digest"]
            or not isinstance(spec.get("sources"), dict) or tuple(spec["sources"]) != EARNINGS_QUALITY_SOURCES):
        raise ValueError("EARNINGS_QUALITY_SOURCE_TRANSITION_SCOPE_INVALID")
    return spec


def _earnings_quality_prior_bytes(root: Path, relative: str, active: bytes) -> bytes:
    active = _phase0c_feedback_publication_prior_bytes(root, relative, active)
    active = _phase0b_sparse_iid_prior_bytes(root, relative, active)
    active = _phase0_storage_survival_prior_bytes(root, relative, active)
    if relative in P0_HANDOFF_CAPACITY_SOURCES:
        p0_spec = _p0_handoff_capacity_spec(root)
        if p0_spec is not None and hashlib.sha256(active).hexdigest() == p0_spec["sources"][relative]["active_sha256_lf"]:
            active = _p0_handoff_capacity_prior_bytes(root, relative, active)
    if relative not in EARNINGS_QUALITY_SOURCES:
        return active
    spec = _earnings_quality_spec(root)
    if spec is None:
        return active
    row = spec["sources"][relative]
    archive = "tests/fixtures/earnings_quality_v1_sources/" + relative.replace("/", "__") + ".txt"
    if set(row) != {"archive", "prior_sha256_lf", "active_sha256_lf"} or row.get("archive") != archive:
        raise ValueError("EARNINGS_QUALITY_SOURCE_TRANSITION_SCOPE_INVALID")
    prior = (root / archive).read_bytes().replace(b"\r\n", b"\n")
    prior_sha = hashlib.sha256(prior).hexdigest()
    if (prior_sha != row["prior_sha256_lf"] or prior_sha == row["active_sha256_lf"]
            or hashlib.sha256(active).hexdigest() not in {prior_sha, row["active_sha256_lf"]}):
        raise ValueError("EARNINGS_QUALITY_SOURCE_TRANSITION_BINDING_INVALID")
    return prior


def _source_bytes_before_earnings_quality(root: Path, relative: str) -> bytes:
    live = _p0_handoff_capacity_prior_bytes(root, relative, _live_source_bytes(root, relative).replace(b"\r\n", b"\n"))
    return _earnings_quality_prior_bytes(root, relative, live)


def _valuation_b_pdf_runtime_spec(root: Path) -> dict | None:
    manifest = root / VALUATION_B_PDF_RUNTIME_MANIFEST
    if not manifest.is_file():
        return None
    spec = json.loads(manifest.read_bytes())
    if (set(spec) != {"contract_version", "base_commit", "scope", "release_authority", "sources",
                      "previous_e4_v2_digest", "active_e4_v2_digest"}
            or spec.get("contract_version") != "valuation_b_pdf_runtime_source_transition/v1"
            or spec.get("base_commit") != "64035b59341ab2780e94c18feb6ee59c0b52a10d"
            or spec.get("scope") != "VALUATION_B_PDF_RUNTIME_COMPATIBILITY_PIN_UPDATE_ONLY"
            or spec.get("release_authority") != "NOT_GRANTED"
            or spec.get("previous_e4_v2_digest") != "788006c176614dfd2f927ce35125ba65299a380ff6cfdf289dacc9c0c719c719"
            or spec.get("active_e4_v2_digest") != spec["previous_e4_v2_digest"]
            or not isinstance(spec.get("sources"), dict) or tuple(spec["sources"]) != VALUATION_B_PDF_RUNTIME_SOURCES):
        raise ValueError("VALUATION_B_PDF_RUNTIME_SOURCE_TRANSITION_SCOPE_INVALID")
    return spec


DAILY_RESOURCE_RECOVERY_SOURCES = ("tools/check_owner_daily_host_preflight.py", "tools/verify_retention_reader_transition.py")

DAILY_IMMEDIATE_RESOURCE_SOURCES = (
    "canonical_dashboard_runtime_release.py", "config/daily_path_launchers.json",
    "tools/check_owner_daily_host_preflight.py", "tools/run_owner_daily.py",
    "tools/verify_retention_reader_transition.py",
)


def _daily_immediate_resource_prior_bytes(root: Path, relative: str, active: bytes) -> bytes:
    active = _phase0c_feedback_publication_prior_bytes(root, relative, active)
    active = _phase0b_sparse_iid_prior_bytes(root, relative, active)
    """Exact allocation/containment successor; no older source pin is rewritten."""
    active = _phase0_storage_survival_prior_bytes(root, relative, active)
    active = _earnings_quality_prior_bytes(root, relative, active)
    manifest = root / "tests/fixtures/daily_immediate_resource_source_transition_v1.json"
    if relative not in DAILY_IMMEDIATE_RESOURCE_SOURCES or not manifest.is_file():
        return active
    spec = json.loads(manifest.read_bytes())
    if (spec.get("contract_version") != "daily_immediate_resource_source_transition/v1"
            or spec.get("base_commit") != "e309b28603c832b0d8a7f2abc095d3be982166a3"
            or spec.get("scope") != "BOUNDED_RUNTIME_COHERENCE_AND_SEVEN_GIB_TREE"
            or spec.get("release_authority") != "NOT_GRANTED"
            or tuple(spec.get("sources", {})) != DAILY_IMMEDIATE_RESOURCE_SOURCES):
        raise ValueError("DAILY_IMMEDIATE_RESOURCE_SOURCE_TRANSITION_SCOPE_INVALID")
    row = spec["sources"][relative]
    archive = "tests/fixtures/daily_immediate_resource_v1_sources/" + relative.replace("/", "__") + ".txt"
    if set(row) != {"archive", "prior_sha256_lf", "active_sha256_lf"} or row["archive"] != archive:
        raise ValueError("DAILY_IMMEDIATE_RESOURCE_SOURCE_TRANSITION_SCOPE_INVALID")
    prior = (root / archive).read_bytes().replace(b"\r\n", b"\n")
    digest = hashlib.sha256(prior).hexdigest()
    if (digest != row["prior_sha256_lf"] or digest == row["active_sha256_lf"]
            or hashlib.sha256(active).hexdigest() not in {digest, row["active_sha256_lf"]}):
        raise ValueError("DAILY_IMMEDIATE_RESOURCE_SOURCE_TRANSITION_BINDING_INVALID")
    return prior


def _daily_resource_recovery_prior_bytes(root: Path, relative: str, active: bytes) -> bytes:
    active = _phase0c_feedback_publication_prior_bytes(root, relative, active)
    active = _phase0b_sparse_iid_prior_bytes(root, relative, active)
    """Peel only the reviewed finite admission successor; preserve older pins."""
    active = _phase0_storage_survival_prior_bytes(root, relative, active)
    active = _daily_immediate_resource_prior_bytes(root, relative, active)
    manifest = root / "tests/fixtures/daily_resource_recovery_source_transition_v1.json"
    if relative not in DAILY_RESOURCE_RECOVERY_SOURCES or not manifest.is_file():
        return active
    spec = json.loads(manifest.read_bytes())
    if (spec.get("contract_version") != "daily_resource_recovery_source_transition/v1"
            or spec.get("base_commit") != "331179a8ff35901132e5bf6c81f3e198f55fe095"
            or spec.get("scope") != "FINITE_GUARDED_TREE_CEILING_ADMISSION_ONLY"
            or spec.get("release_authority") != "NOT_GRANTED"
            or tuple(spec.get("sources", {})) != DAILY_RESOURCE_RECOVERY_SOURCES):
        raise ValueError("DAILY_RESOURCE_RECOVERY_SOURCE_TRANSITION_SCOPE_INVALID")
    row = spec["sources"][relative]
    archive = "tests/fixtures/daily_resource_recovery_v1_sources/" + relative.replace("/", "__") + ".txt"
    if set(row) != {"archive", "prior_sha256_lf", "active_sha256_lf"} or row["archive"] != archive:
        raise ValueError("DAILY_RESOURCE_RECOVERY_SOURCE_TRANSITION_SCOPE_INVALID")
    prior = (root / archive).read_bytes().replace(b"\r\n", b"\n")
    digest = hashlib.sha256(prior).hexdigest()
    if (digest != row["prior_sha256_lf"] or digest == row["active_sha256_lf"]
            or hashlib.sha256(active).hexdigest() not in {digest, row["active_sha256_lf"]}):
        raise ValueError("DAILY_RESOURCE_RECOVERY_SOURCE_TRANSITION_BINDING_INVALID")
    return prior


def _valuation_b_pdf_runtime_prior_bytes(root: Path, relative: str, active: bytes) -> bytes:
    active = _phase0c_feedback_publication_prior_bytes(root, relative, active)
    active = _phase0b_sparse_iid_prior_bytes(root, relative, active)
    active = _phase0_storage_survival_prior_bytes(root, relative, active)
    active = _daily_resource_recovery_prior_bytes(root, relative, active)
    if relative not in VALUATION_B_PDF_RUNTIME_SOURCES:
        return active
    spec = _valuation_b_pdf_runtime_spec(root)
    if spec is None:
        return active
    row = spec["sources"][relative]
    archive = "tests/fixtures/valuation_b_pdf_runtime_v1_sources/" + relative.replace("/", "__") + ".txt"
    if set(row) != {"archive", "prior_sha256_lf", "active_sha256_lf"} or row.get("archive") != archive:
        raise ValueError("VALUATION_B_PDF_RUNTIME_SOURCE_TRANSITION_SCOPE_INVALID")
    prior = (root / archive).read_bytes().replace(b"\r\n", b"\n")
    prior_sha = hashlib.sha256(prior).hexdigest()
    if (prior_sha != row["prior_sha256_lf"] or prior_sha == row["active_sha256_lf"]
            or hashlib.sha256(active).hexdigest() not in {prior_sha, row["active_sha256_lf"]}):
        raise ValueError("VALUATION_B_PDF_RUNTIME_SOURCE_TRANSITION_BINDING_INVALID")
    return prior


def _source_bytes_before_valuation_b_pdf_runtime(root: Path, relative: str) -> bytes:
    live = _source_bytes_before_earnings_quality(root, relative)
    return _valuation_b_pdf_runtime_prior_bytes(root, relative, live)


EXTERNAL_RESEARCH_STORE_MANIFEST = "tests/fixtures/external_research_store_source_transition_v1.json"
EXTERNAL_RESEARCH_STORE_SOURCES = (
    'canonical_daily_financial_v2_materialization.py',
    'stocklookup_core/research/ai_handoff_publication.py',
    'stocklookup_core/valuation/current_research_valuation_context.py',
    'stocklookup_core/valuation/provider_research_valuation.py',
    'tools/verify_retention_reader_transition.py',
)

def _external_research_store_spec(root: Path) -> dict | None:
    manifest = root / EXTERNAL_RESEARCH_STORE_MANIFEST
    if not manifest.is_file():
        return None
    spec = json.loads(manifest.read_bytes())
    if (set(spec) != {"contract_version", "base_commit", "scope", "release_authority", "sources",
                      "previous_e4_v2_digest", "active_e4_v2_digest"}
            or spec.get("contract_version") != "external_research_store_source_transition/v1"
            or spec.get("base_commit") != "c9fba8c70c3bf5a51256248dfec72dd6bf04e44c"
            or spec.get("scope") != "AI_WEB_PRIVATE_RESEARCH_NO_HISTORICAL_ADOPTION"
            or spec.get("release_authority") != "NOT_GRANTED"
            or spec.get("previous_e4_v2_digest") != "788006c176614dfd2f927ce35125ba65299a380ff6cfdf289dacc9c0c719c719"
            or spec.get("active_e4_v2_digest") != "788006c176614dfd2f927ce35125ba65299a380ff6cfdf289dacc9c0c719c719"
            or not isinstance(spec.get("sources"), dict) or tuple(spec["sources"]) != EXTERNAL_RESEARCH_STORE_SOURCES):
        raise ValueError("EXTERNAL_RESEARCH_STORE_SOURCE_TRANSITION_SCOPE_INVALID")
    return spec


def _external_research_store_prior_bytes(root: Path, relative: str, active: bytes) -> bytes:
    active = _phase0c_feedback_publication_prior_bytes(root, relative, active)
    active = _phase0b_sparse_iid_prior_bytes(root, relative, active)
    active = _phase0_storage_survival_prior_bytes(root, relative, active)
    if relative not in EXTERNAL_RESEARCH_STORE_SOURCES:
        return active
    spec = _external_research_store_spec(root)
    if spec is None:
        return active
    row = spec["sources"][relative]
    archive = "tests/fixtures/external_research_store_v1_sources/" + relative.replace("/", "__") + ".txt"
    if set(row) != {"archive", "prior_sha256_lf", "active_sha256_lf"} or row.get("archive") != archive:
        raise ValueError("EXTERNAL_RESEARCH_STORE_SOURCE_TRANSITION_SCOPE_INVALID")
    prior = (root / archive).read_bytes().replace(b"\r\n", b"\n")
    prior_sha = hashlib.sha256(prior).hexdigest()
    active_sha = hashlib.sha256(active).hexdigest()
    if (prior_sha != row["prior_sha256_lf"] or prior_sha == row["active_sha256_lf"]
            or active_sha not in {prior_sha, row["active_sha256_lf"]}):
        raise ValueError("EXTERNAL_RESEARCH_STORE_SOURCE_TRANSITION_BINDING_INVALID")
    return prior


VOWNER_D3_WIRING_MANIFEST = "tests/fixtures/vowner_d3_wiring_source_transition_v1.json"
VOWNER_D3_WIRING_SOURCES = (
    'canonical_daily_financial_v2_materialization.py',
    'canonical_post_close_pipeline.py',
    'config/daily_path_launchers.json',
    'config/provider_research_valuation_rights.json',
    'stocklookup_core/acquisition/vietstock_policy.py',
    'stocklookup_core/valuation/provider_research_valuation.py',
    'tools/replay_provider_research_valuation.py',
    'tools/verify_retention_reader_transition.py',
)

def _vowner_d3_wiring_spec(root: Path) -> dict | None:
    manifest = root / VOWNER_D3_WIRING_MANIFEST
    if not manifest.is_file():
        return None
    spec = json.loads(manifest.read_bytes())
    if (set(spec) != {"contract_version", "base_commit", "scope", "release_authority", "sources",
                      "previous_e4_v2_digest", "active_e4_v2_digest"}
            or spec.get("contract_version") != "vowner_d3_wiring_source_transition/v1"
            or spec.get("base_commit") != "5eca21bd72cdaae8235569babbbf7f33d94a0eee"
            or spec.get("scope") != "V_OWNER_D3_PRIVATE_RESEARCH_NO_HISTORICAL_ADOPTION"
            or spec.get("release_authority") != "NOT_GRANTED"
            or spec.get("previous_e4_v2_digest") != "788006c176614dfd2f927ce35125ba65299a380ff6cfdf289dacc9c0c719c719"
            or spec.get("active_e4_v2_digest") != "788006c176614dfd2f927ce35125ba65299a380ff6cfdf289dacc9c0c719c719"
            or not isinstance(spec.get("sources"), dict) or tuple(spec["sources"]) != VOWNER_D3_WIRING_SOURCES):
        raise ValueError("VOWNER_D3_WIRING_SOURCE_TRANSITION_SCOPE_INVALID")
    return spec


def _vowner_d3_wiring_prior_bytes(root: Path, relative: str, active: bytes) -> bytes:
    active = _phase0c_feedback_publication_prior_bytes(root, relative, active)
    active = _phase0b_sparse_iid_prior_bytes(root, relative, active)
    active = _phase0_storage_survival_prior_bytes(root, relative, active)
    successor = _external_research_store_spec(root) if relative in EXTERNAL_RESEARCH_STORE_SOURCES else None
    if successor and hashlib.sha256(active).hexdigest() == successor["sources"][relative]["active_sha256_lf"]:
        active = _external_research_store_prior_bytes(root, relative, active)
    if relative not in VOWNER_D3_WIRING_SOURCES:
        return active
    spec = _vowner_d3_wiring_spec(root)
    if spec is None:
        return active
    row = spec["sources"][relative]
    archive = "tests/fixtures/vowner_d3_wiring_v1_sources/" + relative.replace("/", "__") + ".txt"
    if set(row) != {"archive", "prior_sha256_lf", "active_sha256_lf"} or row.get("archive") != archive:
        raise ValueError("VOWNER_D3_WIRING_SOURCE_TRANSITION_SCOPE_INVALID")
    prior = (root / archive).read_bytes().replace(b"\r\n", b"\n")
    prior_sha = hashlib.sha256(prior).hexdigest()
    active_sha = hashlib.sha256(active).hexdigest()
    if (prior_sha != row["prior_sha256_lf"] or prior_sha == row["active_sha256_lf"]
            or active_sha not in {prior_sha, row["active_sha256_lf"]}):
        raise ValueError("VOWNER_D3_WIRING_SOURCE_TRANSITION_BINDING_INVALID")
    return prior


VIETSTOCK_COLLECTION_STOP_MANIFEST = "tests/fixtures/vietstock_collection_stop_source_transition_v1.json"
VIETSTOCK_COLLECTION_STOP_SOURCES = (
    'ai_analyzer.py',
    'config/provider_research_valuation_rights.json',
    'dashboard_release_publisher.py',
    'export_ai_bundle.py',
    'news_sync.py',
    'news_ticker_mapping.py',
    'publish_dashboard.py',
    'semantic_evidence_bridge.py',
    'stock_analyzer.py',
    'stocklookup_core/evidence/approved_issuer_ir_financial_evidence.py',
    'stocklookup_core/evidence/bounded_official_route_evidence_enrichment.py',
    'stocklookup_core/evidence/hnx_financial_filing_scaleout.py',
    'stocklookup_core/evidence/hnx_official_issuer_profile_multi_gate.py',
    'stocklookup_core/evidence/hose_source_surface_authority_qualification.py',
    'stocklookup_core/evidence/official_document_acquisition.py',
    'stocklookup_core/evidence/official_source_registry.py',
    'stocklookup_core/evidence/official_source_route_coverage.py',
    'stocklookup_core/research/ai_handoff_publication.py',
    'stocklookup_core/valuation/provider_research_valuation.py',
    'tools/run_liquidity_authority_closure.py',
    'tools/run_official_issuer_disclosure_acquisition.py',
    'tools/verify_retention_reader_transition.py',
)


def _vietstock_collection_stop_spec(root: Path) -> dict | None:
    manifest = root / VIETSTOCK_COLLECTION_STOP_MANIFEST
    if not manifest.is_file():
        return None
    spec = json.loads(manifest.read_bytes())
    if (set(spec) != {"contract_version", "base_commit", "scope", "release_authority", "sources",
                      "previous_e4_v2_digest", "active_e4_v2_digest"}
            or spec.get("contract_version") != "vietstock_collection_stop_source_transition/v1"
            or spec.get("base_commit") != "d2089f9399c89ec30ba2f4d38625b7aa6713d61c"
            or spec.get("scope") != "V_AUTO_STOP_V_OWNER_PRIVATE_RESEARCH_NO_HISTORICAL_ADOPTION"
            or spec.get("release_authority") != "NOT_GRANTED"
            or spec.get("previous_e4_v2_digest") != "788006c176614dfd2f927ce35125ba65299a380ff6cfdf289dacc9c0c719c719"
            or spec.get("active_e4_v2_digest") != "788006c176614dfd2f927ce35125ba65299a380ff6cfdf289dacc9c0c719c719"
            or not isinstance(spec.get("sources"), dict) or tuple(spec["sources"]) != VIETSTOCK_COLLECTION_STOP_SOURCES):
        raise ValueError("VIETSTOCK_COLLECTION_STOP_SOURCE_TRANSITION_SCOPE_INVALID")
    return spec


def _vietstock_collection_stop_prior_bytes(root: Path, relative: str, active: bytes) -> bytes:
    active = _phase0c_feedback_publication_prior_bytes(root, relative, active)
    active = _phase0b_sparse_iid_prior_bytes(root, relative, active)
    active = _phase0_storage_survival_prior_bytes(root, relative, active)
    successor = _external_research_store_spec(root) if relative in EXTERNAL_RESEARCH_STORE_SOURCES else None
    if successor and hashlib.sha256(active).hexdigest() == successor["sources"][relative]["active_sha256_lf"]:
        active = _external_research_store_prior_bytes(root, relative, active)
    successor = _vowner_d3_wiring_spec(root) if relative in VOWNER_D3_WIRING_SOURCES else None
    if successor and hashlib.sha256(active).hexdigest() == successor["sources"][relative]["active_sha256_lf"]:
        active = _vowner_d3_wiring_prior_bytes(root, relative, active)
    if relative not in VIETSTOCK_COLLECTION_STOP_SOURCES:
        return active
    spec = _vietstock_collection_stop_spec(root)
    if spec is None:
        return active
    row = spec["sources"][relative]
    archive = "tests/fixtures/vietstock_collection_stop_v1_sources/" + relative.replace("/", "__") + ".txt"
    if set(row) != {"archive", "prior_sha256_lf", "active_sha256_lf"} or row.get("archive") != archive:
        raise ValueError("VIETSTOCK_COLLECTION_STOP_SOURCE_TRANSITION_SCOPE_INVALID")
    prior = (root / archive).read_bytes().replace(b"\r\n", b"\n")
    prior_sha = hashlib.sha256(prior).hexdigest()
    active_sha = hashlib.sha256(active).hexdigest()
    if (prior_sha != row["prior_sha256_lf"] or prior_sha == row["active_sha256_lf"]
            or active_sha not in {prior_sha, row["active_sha256_lf"]}):
        raise ValueError("VIETSTOCK_COLLECTION_STOP_SOURCE_TRANSITION_BINDING_INVALID")
    return prior


D3_PROVIDER_RIGHTS_MANIFEST = "tests/fixtures/d3_provider_rights_source_transition_v1.json"
D3_PROVIDER_RIGHTS_SOURCES = (
    "ai_research_session_delivery.py", "canonical_daily_financial_v2_materialization.py",
    "publish_dashboard.py", "stocklookup_core/decision/integrated_investment_decision_product.py",
    "stocklookup_core/decision/investment_decision_workspace_projection.py",
    "stocklookup_core/decision/workspace_public_read_model.py",
    "stocklookup_core/valuation/current_research_valuation_context.py",
    "stocklookup_core/valuation/market_wide_current_valuation_input_scaleout.py",
)


def _d3_provider_rights_spec(root: Path) -> dict | None:
    manifest = root / D3_PROVIDER_RIGHTS_MANIFEST
    if not manifest.is_file():
        return None
    spec = json.loads(manifest.read_bytes())
    if (set(spec) != {"contract_version", "base_commit", "scope", "release_authority", "sources",
                      "previous_e4_v2_digest", "active_e4_v2_digest"}
            or spec.get("contract_version") != "d3_provider_rights_source_transition/v1"
            or spec.get("base_commit") != "7590ca725c4e515991f8b5610732124cc5553673"
            or spec.get("scope") != "D3_PRIVATE_RESEARCH_PUBLIC_STATUS_ONLY_NO_HISTORICAL_ADOPTION"
            or spec.get("release_authority") != "NOT_GRANTED"
            or spec.get("previous_e4_v2_digest") != "dc3befaed8cd461bcd083104b35f6cc210c3e6b383beecf4672550415533d1d7"
            or spec.get("active_e4_v2_digest") != "4e7498e667d9d078e03697c93a7d0b95ea622419924ea300b5d293e97817adf8"
            or not isinstance(spec.get("sources"), dict) or tuple(spec["sources"]) != D3_PROVIDER_RIGHTS_SOURCES):
        raise ValueError("D3_PROVIDER_RIGHTS_SOURCE_TRANSITION_SCOPE_INVALID")
    return spec


def _d3_provider_rights_prior_bytes(root: Path, relative: str, active: bytes) -> bytes:
    active = _phase0c_feedback_publication_prior_bytes(root, relative, active)
    active = _phase0b_sparse_iid_prior_bytes(root, relative, active)
    active = _phase0_storage_survival_prior_bytes(root, relative, active)
    successor = _external_research_store_spec(root) if relative in EXTERNAL_RESEARCH_STORE_SOURCES else None
    if successor and hashlib.sha256(active).hexdigest() == successor["sources"][relative]["active_sha256_lf"]:
        active = _external_research_store_prior_bytes(root, relative, active)
    if relative not in D3_PROVIDER_RIGHTS_SOURCES:
        return active
    spec = _d3_provider_rights_spec(root)
    if spec is None:
        return active
    row = spec["sources"][relative]
    archive = "tests/fixtures/d3_provider_rights_v1_sources/" + relative.replace("/", "__") + ".txt"
    if set(row) != {"archive", "prior_sha256_lf", "active_sha256_lf"} or row.get("archive") != archive:
        raise ValueError("D3_PROVIDER_RIGHTS_SOURCE_TRANSITION_SCOPE_INVALID")
    prior = (root / archive).read_bytes().replace(b"\r\n", b"\n")
    prior_sha = hashlib.sha256(prior).hexdigest()
    active_sha = hashlib.sha256(active).hexdigest()
    if (prior_sha != row["prior_sha256_lf"] or prior_sha == row["active_sha256_lf"]
            or active_sha not in {prior_sha, row["active_sha256_lf"]}):
        raise ValueError("D3_PROVIDER_RIGHTS_SOURCE_TRANSITION_BINDING_INVALID")
    return prior


PE_UNBLOCK_PROVIDER_TTM_MANIFEST = "tests/fixtures/pe_unblock_provider_ttm_source_transition_v1.json"
PE_UNBLOCK_PROVIDER_TTM_SOURCES = (
    "canonical_daily_financial_v2_materialization.py",
    "stocklookup_core/decision/integrated_investment_decision_product.py",
    "stocklookup_core/decision/investment_decision_workspace_projection.py",
    "stocklookup_core/valuation/current_research_valuation_context.py",
    "stocklookup_core/valuation/provider_research_valuation.py",
    "tools/replay_provider_research_valuation.py",
    "tools/verify_retention_reader_transition.py",
)


def _pe_unblock_provider_ttm_spec(root: Path) -> dict | None:
    manifest = root / PE_UNBLOCK_PROVIDER_TTM_MANIFEST
    if not manifest.is_file():
        return None
    spec = json.loads(manifest.read_bytes())
    if (set(spec) != {"contract_version", "base_commit", "scope", "release_authority", "sources",
                      "previous_e4_v2_digest", "active_e4_v2_digest"}
            or spec.get("contract_version") != "pe_unblock_provider_ttm_source_transition/v1"
            or spec.get("base_commit") != "db406cd35d39bb82bc5fe4ed813dda95c4ff0fd7"
            or spec.get("scope") != "PE_UNBLOCK_PROVIDER_TTM_PRIVATE_RESEARCH_NO_HISTORICAL_ADOPTION"
            or spec.get("release_authority") != "NOT_GRANTED"
            or spec.get("previous_e4_v2_digest") != "4e7498e667d9d078e03697c93a7d0b95ea622419924ea300b5d293e97817adf8"
            or spec.get("active_e4_v2_digest") != "788006c176614dfd2f927ce35125ba65299a380ff6cfdf289dacc9c0c719c719"
            or not isinstance(spec.get("sources"), dict) or tuple(spec["sources"]) != PE_UNBLOCK_PROVIDER_TTM_SOURCES):
        raise ValueError("PE_UNBLOCK_PROVIDER_TTM_SOURCE_TRANSITION_SCOPE_INVALID")
    return spec


def _pe_unblock_provider_ttm_prior_bytes(root: Path, relative: str, active: bytes) -> bytes:
    active = _phase0c_feedback_publication_prior_bytes(root, relative, active)
    active = _phase0b_sparse_iid_prior_bytes(root, relative, active)
    active = _phase0_storage_survival_prior_bytes(root, relative, active)
    successor = _external_research_store_spec(root) if relative in EXTERNAL_RESEARCH_STORE_SOURCES else None
    if successor and hashlib.sha256(active).hexdigest() == successor["sources"][relative]["active_sha256_lf"]:
        active = _external_research_store_prior_bytes(root, relative, active)
    successor = _vowner_d3_wiring_spec(root) if relative in VOWNER_D3_WIRING_SOURCES else None
    if successor and hashlib.sha256(active).hexdigest() == successor["sources"][relative]["active_sha256_lf"]:
        active = _vowner_d3_wiring_prior_bytes(root, relative, active)
    if relative not in PE_UNBLOCK_PROVIDER_TTM_SOURCES:
        return active
    spec = _pe_unblock_provider_ttm_spec(root)
    if spec is None:
        return active
    vietstock = _vietstock_collection_stop_spec(root) if relative in VIETSTOCK_COLLECTION_STOP_SOURCES else None
    if vietstock and hashlib.sha256(active).hexdigest() == vietstock["sources"][relative]["active_sha256_lf"]:
        active = _vietstock_collection_stop_prior_bytes(root, relative, active)
    row = spec["sources"][relative]
    archive = "tests/fixtures/pe_unblock_provider_ttm_v1_sources/" + relative.replace("/", "__") + ".txt"
    if set(row) != {"archive", "prior_sha256_lf", "active_sha256_lf"} or row.get("archive") != archive:
        raise ValueError("PE_UNBLOCK_PROVIDER_TTM_SOURCE_TRANSITION_SCOPE_INVALID")
    prior = (root / archive).read_bytes().replace(b"\r\n", b"\n")
    prior_sha = hashlib.sha256(prior).hexdigest()
    active_sha = hashlib.sha256(active).hexdigest()
    if (prior_sha != row["prior_sha256_lf"] or prior_sha == row["active_sha256_lf"]
            or active_sha not in {prior_sha, row["active_sha256_lf"]}):
        raise ValueError("PE_UNBLOCK_PROVIDER_TTM_SOURCE_TRANSITION_BINDING_INVALID")
    return prior


def _dual_reader_ttm_valuation_b_prior_bytes(root: Path, relative: str, active: bytes) -> bytes:
    active = _phase0c_feedback_publication_prior_bytes(root, relative, active)
    active = _phase0b_sparse_iid_prior_bytes(root, relative, active)
    active = _phase0_storage_survival_prior_bytes(root, relative, active)
    successor = _external_research_store_spec(root) if relative in EXTERNAL_RESEARCH_STORE_SOURCES else None
    if successor and hashlib.sha256(active).hexdigest() == successor["sources"][relative]["active_sha256_lf"]:
        active = _external_research_store_prior_bytes(root, relative, active)
    successor = _vowner_d3_wiring_spec(root) if relative in VOWNER_D3_WIRING_SOURCES else None
    if successor and hashlib.sha256(active).hexdigest() == successor["sources"][relative]["active_sha256_lf"]:
        active = _vowner_d3_wiring_prior_bytes(root, relative, active)
    """Exact default-OFF B successor; peel before every historical layer on these files."""
    # Historical callers may already have peeled deeper predecessors. Only peel
    # D3 here when these are its exact active bytes; entrypoints validate live bytes.
    vietstock = _vietstock_collection_stop_spec(root) if relative in VIETSTOCK_COLLECTION_STOP_SOURCES else None
    if vietstock and hashlib.sha256(active).hexdigest() == vietstock["sources"][relative]["active_sha256_lf"]:
        active = _vietstock_collection_stop_prior_bytes(root, relative, active)
    pe = _pe_unblock_provider_ttm_spec(root) if relative in PE_UNBLOCK_PROVIDER_TTM_SOURCES else None
    if pe and hashlib.sha256(active).hexdigest() == pe["sources"][relative]["active_sha256_lf"]:
        active = _pe_unblock_provider_ttm_prior_bytes(root, relative, active)
    d3_rights = _d3_provider_rights_spec(root) if relative in D3_PROVIDER_RIGHTS_SOURCES else None
    if d3_rights and hashlib.sha256(active).hexdigest() == d3_rights["sources"][relative]["active_sha256_lf"]:
        active = _d3_provider_rights_prior_bytes(root, relative, active)
    manifest = root / DUAL_READER_TTM_VALUATION_B_TRANSITION_MANIFEST
    if relative not in DUAL_READER_TTM_VALUATION_B_SOURCES or not manifest.is_file():
        return active
    spec = json.loads(manifest.read_bytes())
    if (set(spec) != {"contract_version", "base_commit", "scope", "release_authority", "sources", "e4_v2_code_digest"}
            or spec["contract_version"] != "dual_reader_ttm_valuation_b_source_transition/v1"
            or spec["base_commit"] != "1c3b1d1fd1c05186f6660f89085dcf2580f415fb"
            or spec["scope"] != "DUAL_READER_TTM_VALUATION_B_DEFAULT_OFF_RESEARCH_ONLY"
            or spec["release_authority"] != "NOT_GRANTED"
            or spec["e4_v2_code_digest"] != "dc3befaed8cd461bcd083104b35f6cc210c3e6b383beecf4672550415533d1d7"
            or not isinstance(spec["sources"], dict) or tuple(spec["sources"]) != DUAL_READER_TTM_VALUATION_B_SOURCES):
        raise ValueError("DUAL_READER_TTM_VALUATION_B_SOURCE_TRANSITION_SCOPE_INVALID")
    row = spec["sources"][relative]
    expected_archive = "tests/fixtures/dual_reader_ttm_valuation_b_v1_sources/" + relative.replace("/", "__") + ".txt"
    if set(row) != {"archive", "prior_sha256_lf", "active_sha256_lf"} or row["archive"] != expected_archive:
        raise ValueError("DUAL_READER_TTM_VALUATION_B_SOURCE_TRANSITION_SCOPE_INVALID")
    prior = (root / expected_archive).read_bytes().replace(b"\r\n", b"\n")
    if (hashlib.sha256(prior).hexdigest() != row["prior_sha256_lf"]
            or row["prior_sha256_lf"] == row["active_sha256_lf"]):
        raise ValueError("DUAL_READER_TTM_VALUATION_B_SOURCE_TRANSITION_BINDING_INVALID")
    return prior if hashlib.sha256(active).hexdigest() == row["active_sha256_lf"] else active


PARENT_PE_SOURCES = ("stocklookup_core/decision/daily_integrated_decision_brief.py",
                     "stocklookup_core/decision/integrated_investment_decision_product.py",
                     "stocklookup_core/valuation/current_research_valuation_context.py",
                     "stocklookup_core/valuation/market_wide_current_valuation_input_scaleout.py",
                     "stocklookup_core/valuation/p3f_current_market_valuation.py")


def _parent_pe_prior_bytes(root: Path, relative: str, active: bytes) -> bytes:
    active = _phase0c_feedback_publication_prior_bytes(root, relative, active)
    active = _phase0b_sparse_iid_prior_bytes(root, relative, active)
    """Exact Owner Decision 1 source successor; historical receipts remain frozen."""
    active = _phase0_storage_survival_prior_bytes(root, relative, active)
    active = _dual_reader_ttm_valuation_b_prior_bytes(root, relative, active)
    active = _vsdc_valuation_parent_pe_successor_prior_bytes(root, relative, active)
    manifest = root / PARENT_PE_MANIFEST
    if relative not in PARENT_PE_SOURCES or not manifest.is_file():
        return active
    spec = json.loads(manifest.read_bytes())
    if (set(spec) != {"contract_version", "base_commit", "scope", "release_authority", "sources",
                      "previous_e4_v2_digest", "active_e4_v2_digest"}
            or spec.get("contract_version") != "parent_attributable_pe_source_transition/v1"
            or spec.get("base_commit") != "5b09040ef49239dd5e5ca3d41d1f649015e10e16"
            or spec.get("scope") != "OWNER_DECISION_1_20261124_PARENT_HEADLINE_PE"
            or spec.get("release_authority") != "NOT_GRANTED"
            or not isinstance(spec.get("sources"), dict) or tuple(spec["sources"]) != PARENT_PE_SOURCES):
        raise ValueError("PARENT_PE_SOURCE_TRANSITION_SCOPE_INVALID")
    row = spec["sources"][relative]
    archive = "tests/fixtures/parent_attributable_pe_v1_sources/" + relative + ".txt"
    if set(row) != {"archive", "prior_sha256_lf", "active_sha256_lf"} or row.get("archive") != archive:
        raise ValueError("PARENT_PE_SOURCE_TRANSITION_SCOPE_INVALID")
    if hashlib.sha256(active).hexdigest() != row["active_sha256_lf"]:
        return active
    prior = (root / archive).read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(prior).hexdigest() != row["prior_sha256_lf"] or row["prior_sha256_lf"] == row["active_sha256_lf"]:
        raise ValueError("PARENT_PE_SOURCE_TRANSITION_BINDING_INVALID")
    return prior


def _tplus_taxonomy_direction_prior_bytes(root: Path, relative: str, active: bytes) -> bytes:
    active = _phase0c_feedback_publication_prior_bytes(root, relative, active)
    active = _phase0b_sparse_iid_prior_bytes(root, relative, active)
    """Peel the 2026-11-22 T+ taxonomy downside-confirmation successor (newest layer) to its base bytes.

    Same shape and idempotence as the retry-integrity layer it succeeds: only this layer's exact active
    bytes are replaced by the archived base-commit bytes; anything else passes through unchanged.
    """
    active = _phase0_storage_survival_prior_bytes(root, relative, active)
    if relative not in TPLUS_TAXONOMY_DIRECTION_SOURCES:
        return active
    manifest = root / TPLUS_TAXONOMY_DIRECTION_MANIFEST
    if not manifest.is_file():
        return active
    spec = json.loads(manifest.read_bytes())
    sources = spec.get("sources")
    if (set(spec) != {"contract_version", "base_commit", "scope", "release_authority", "sources",
                      "previous_e4_v2_digest", "active_e4_v2_digest"}
            or spec.get("contract_version") != "tplus_taxonomy_direction_source_transition/v1"
            or spec.get("base_commit") != TPLUS_TAXONOMY_DIRECTION_BASE
            or spec.get("scope") != TPLUS_TAXONOMY_DIRECTION_SCOPE
            or spec.get("release_authority") != "NOT_GRANTED"
            or not isinstance(sources, dict) or tuple(sources) != TPLUS_TAXONOMY_DIRECTION_SOURCES):
        raise ValueError("TPLUS_TAXONOMY_DIRECTION_SOURCE_TRANSITION_SCOPE_INVALID")
    row = sources[relative]
    archive = TPLUS_TAXONOMY_DIRECTION_ARCHIVE_DIR + relative + ".txt"
    if (not isinstance(row, dict) or set(row) != {"archive", "prior_sha256_lf", "active_sha256_lf"}
            or row.get("archive") != archive):
        raise ValueError("TPLUS_TAXONOMY_DIRECTION_SOURCE_TRANSITION_SCOPE_INVALID")
    if hashlib.sha256(active).hexdigest() != row["active_sha256_lf"]:
        return active
    prior = (root / archive).read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(prior).hexdigest() != row["prior_sha256_lf"] or row["prior_sha256_lf"] == row["active_sha256_lf"]:
        raise ValueError("TPLUS_TAXONOMY_DIRECTION_SOURCE_TRANSITION_BINDING_INVALID")
    return prior


def _valuation_truthfulness_prior_bytes(root: Path, relative: str, active: bytes) -> bytes:
    active = _phase0c_feedback_publication_prior_bytes(root, relative, active)
    active = _phase0b_sparse_iid_prior_bytes(root, relative, active)
    """Peel the 2026-11-22 valuation output truthfulness successor (newest layer) to its base bytes.

    Same shape and idempotence as the retry-integrity layer it succeeds: only this layer's exact active
    bytes are replaced by the archived base-commit bytes; anything else passes through unchanged.
    """
    active = _phase0_storage_survival_prior_bytes(root, relative, active)
    active = _parent_pe_prior_bytes(root, relative, active)
    if relative not in VALUATION_TRUTHFULNESS_SOURCES:
        return active
    manifest = root / VALUATION_TRUTHFULNESS_MANIFEST
    if not manifest.is_file():
        return active
    spec = json.loads(manifest.read_bytes())
    sources = spec.get("sources")
    if (set(spec) != {"contract_version", "base_commit", "scope", "release_authority", "sources",
                      "previous_e4_v2_digest", "active_e4_v2_digest"}
            or spec.get("contract_version") != "valuation_output_truthfulness_source_transition/v1"
            or spec.get("base_commit") != VALUATION_TRUTHFULNESS_BASE
            or spec.get("scope") != VALUATION_TRUTHFULNESS_SCOPE
            or spec.get("release_authority") != "NOT_GRANTED"
            or not isinstance(sources, dict) or tuple(sources) != VALUATION_TRUTHFULNESS_SOURCES):
        raise ValueError("VALUATION_TRUTHFULNESS_SOURCE_TRANSITION_SCOPE_INVALID")
    row = sources[relative]
    archive = VALUATION_TRUTHFULNESS_ARCHIVE_DIR + relative + ".txt"
    if (not isinstance(row, dict) or set(row) != {"archive", "prior_sha256_lf", "active_sha256_lf"}
            or row.get("archive") != archive):
        raise ValueError("VALUATION_TRUTHFULNESS_SOURCE_TRANSITION_SCOPE_INVALID")
    if hashlib.sha256(active).hexdigest() != row["active_sha256_lf"]:
        return active
    prior = (root / archive).read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(prior).hexdigest() != row["prior_sha256_lf"] or row["prior_sha256_lf"] == row["active_sha256_lf"]:
        raise ValueError("VALUATION_TRUTHFULNESS_SOURCE_TRANSITION_BINDING_INVALID")
    return prior


def _tplus_retry_integrity_prior_bytes(root: Path, relative: str, active: bytes) -> bytes:
    active = _phase0c_feedback_publication_prior_bytes(root, relative, active)
    active = _phase0b_sparse_iid_prior_bytes(root, relative, active)
    """Peel the 2026-11-21 T+ retry-integrity successor back to its base-commit bytes.

    Idempotent and applied at every per-file chain entry: bytes that are not this layer's exact active
    bytes pass through unchanged and are judged by the older layers. A missing manifest keeps older
    checkouts valid. Taxonomy direction is peeled before valuation truthfulness.
    """
    active = _phase0_storage_survival_prior_bytes(root, relative, active)
    active = _tplus_taxonomy_direction_prior_bytes(root, relative, active)
    active = _valuation_truthfulness_prior_bytes(root, relative, active)
    if relative not in TPLUS_RETRY_INTEGRITY_SOURCES:
        return active
    manifest = root / TPLUS_RETRY_INTEGRITY_MANIFEST
    if not manifest.is_file():
        return active
    spec = json.loads(manifest.read_bytes())
    sources = spec.get("sources")
    if (set(spec) != {"contract_version", "base_commit", "scope", "release_authority", "sources",
                      "previous_e4_v2_digest", "active_e4_v2_digest"}
            or spec.get("contract_version") != "tplus_retry_integrity_source_transition/v1"
            or spec.get("base_commit") != TPLUS_RETRY_INTEGRITY_BASE
            or spec.get("scope") != TPLUS_RETRY_INTEGRITY_SCOPE
            or spec.get("release_authority") != "NOT_GRANTED"
            or not isinstance(sources, dict) or tuple(sources) != TPLUS_RETRY_INTEGRITY_SOURCES):
        raise ValueError("TPLUS_RETRY_INTEGRITY_SOURCE_TRANSITION_SCOPE_INVALID")
    row = sources[relative]
    archive = TPLUS_RETRY_INTEGRITY_ARCHIVE_DIR + relative + ".txt"
    if (not isinstance(row, dict) or set(row) != {"archive", "prior_sha256_lf", "active_sha256_lf"}
            or row.get("archive") != archive):
        raise ValueError("TPLUS_RETRY_INTEGRITY_SOURCE_TRANSITION_SCOPE_INVALID")
    if hashlib.sha256(active).hexdigest() != row["active_sha256_lf"]:
        return active
    prior = (root / archive).read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(prior).hexdigest() != row["prior_sha256_lf"] or row["prior_sha256_lf"] == row["active_sha256_lf"]:
        raise ValueError("TPLUS_RETRY_INTEGRITY_SOURCE_TRANSITION_BINDING_INVALID")
    return prior


def _observer_resident_release_prior_bytes(root: Path, relative: str, active: bytes) -> bytes:
    active = _phase0c_feedback_publication_prior_bytes(root, relative, active)
    active = _phase0b_sparse_iid_prior_bytes(root, relative, active)
    active = _phase0_storage_survival_prior_bytes(root, relative, active)
    active = _tplus_retry_integrity_prior_bytes(root, relative, active)
    """Peel the observer-window record release before the velocity source boundary.

    A missing manifest or a hash that is not this successor returns the bytes unchanged,
    so older checkouts and tampered inputs keep the existing fail-closed chain.
    """
    if relative != OBSERVER_RESIDENT_RELEASE_SOURCE:
        return active
    manifest = root / OBSERVER_RESIDENT_RELEASE_MANIFEST
    if not manifest.is_file():
        return active
    spec = json.loads(manifest.read_bytes())
    sources = spec.get("sources")
    if (set(spec) != {"contract_version", "base_commit", "scope", "release_authority", "sources",
                      "previous_e4_v2_digest", "active_e4_v2_digest"}
            or spec.get("contract_version") != "owner_daily_observer_resident_release_source_transition/v1"
            or spec.get("base_commit") != "5c457bb07055d14550c1cb27c2550cea85379eca"
            or spec.get("scope") != "EXACT_OBSERVER_RESIDENT_RECORD_RELEASE_ONLY"
            or spec.get("release_authority") != "NOT_GRANTED"
            or spec.get("previous_e4_v2_digest") != E4_V2_DIGEST
            or spec.get("active_e4_v2_digest") != E4_V2_DIGEST
            or not isinstance(sources, dict) or tuple(sources) != (OBSERVER_RESIDENT_RELEASE_SOURCE,)):
        raise ValueError("OBSERVER_RESIDENT_RELEASE_SOURCE_TRANSITION_SCOPE_INVALID")
    row = sources[relative]
    if (not isinstance(row, dict) or set(row) != {"archive", "prior_sha256_lf", "active_sha256_lf"}
            or row.get("archive") != OBSERVER_RESIDENT_RELEASE_ARCHIVE
            or row.get("prior_sha256_lf") != OBSERVER_RESIDENT_RELEASE_PRIOR):
        raise ValueError("OBSERVER_RESIDENT_RELEASE_SOURCE_TRANSITION_SCOPE_INVALID")
    if hashlib.sha256(active).hexdigest() != row["active_sha256_lf"]:
        return active
    prior = (root / OBSERVER_RESIDENT_RELEASE_ARCHIVE).read_bytes().replace(b"\r\n", b"\n")
    if (hashlib.sha256(prior).hexdigest() != row["prior_sha256_lf"]
            or row["prior_sha256_lf"] == row["active_sha256_lf"]):
        raise ValueError("OBSERVER_RESIDENT_RELEASE_SOURCE_TRANSITION_BINDING_INVALID")
    return prior


def _velocity_projection_prior_bytes(root: Path, relative: str, active: bytes) -> bytes:
    active = _phase0c_feedback_publication_prior_bytes(root, relative, active)
    active = _phase0b_sparse_iid_prior_bytes(root, relative, active)
    """Conserve exact predecessor bytes across the Daily receipt and timing changes."""
    active = _phase0_storage_survival_prior_bytes(root, relative, active)
    active = _observer_resident_release_prior_bytes(root, relative, active)
    name = "velocity_projection_and_producer_timing_v1"
    expected_sources = ("canonical_daily_operation.py", "canonical_post_close_pipeline.py")
    manifest = root / "tests/fixtures" / (name + ".json")
    if relative not in expected_sources or not manifest.is_file():
        return active
    spec = json.loads(manifest.read_bytes())
    if (spec.get("base_commit") != "c75cce1ec5d442476a083f4a2e3494464bebd525"
            or tuple(spec.get("sources", {})) != expected_sources):
        raise ValueError("VELOCITY_PROJECTION_SOURCE_TRANSITION_SCOPE_INVALID")
    row = spec["sources"][relative]
    if hashlib.sha256(active).hexdigest() != row["active_sha256_lf"]:
        return active
    archive = manifest.parent / (name + "_sources") / (relative + ".txt")
    prior = archive.read_bytes().replace(b"\r\n", b"\n")
    if (hashlib.sha256(prior).hexdigest() != row["predecessor_sha256_lf"]
            or row["predecessor_sha256_lf"] == row["active_sha256_lf"]):
        raise ValueError("VELOCITY_PROJECTION_SOURCE_TRANSITION_BINDING_INVALID")
    return prior


D4A_CANONICAL_MANIFEST = "tests/fixtures/storage_reuse_d4a_canonical_source_transition_v1.json"

SUBTREE_CODEC_LAUNCHER_MANIFEST = "tests/fixtures/ndjson_subtree_codec_launcher_source_transition_v1.json"


def _subtree_codec_launcher_prior_bytes(root: Path, relative: str, active: bytes) -> bytes:
    active = _phase0c_feedback_publication_prior_bytes(root, relative, active)
    active = _phase0b_sparse_iid_prior_bytes(root, relative, active)
    """Peel the registry successor, then the conserved M1 decode launcher transition."""
    active = _phase0_storage_survival_prior_bytes(root, relative, active)
    manifest = root / SUBTREE_CODEC_LAUNCHER_MANIFEST
    if relative != "tools/run_owner_daily.py" or not manifest.is_file():
        return active
    spec = json.loads(manifest.read_bytes())
    archive = "tests/fixtures/ndjson_subtree_codec_launcher_sources/tools/run_owner_daily.py.txt"
    if (set(spec) != {"base_commit", "scope", "release_authority", "sources"}
            or spec.get("base_commit") != "6c033c98837b2f816dd041460fbab60cdcf291d4"
            or spec.get("scope") != "M1_FULL_UNIVERSE_SUBTREE_CODEC_DECODE_ONLY"
            or spec.get("release_authority") != "NOT_GRANTED"
            or set(spec.get("sources", {})) != {relative}):
        raise ValueError("SUBTREE_CODEC_LAUNCHER_SOURCE_TRANSITION_SCOPE_INVALID")
    row = spec["sources"][relative]
    if hashlib.sha256(active).hexdigest() != row.get("active_sha256_lf"):
        try:
            active = _p0_handoff_capacity_prior_bytes(root, relative, active)
        except (ValueError, OSError):
            pass
    if hashlib.sha256(active).hexdigest() != row.get("active_sha256_lf"):
        # Direct callers may still supply the registry-gated successor. Verify both
        # sides of that boundary before checking the immutable historical fixture.
        try:
            active = _registry_daily_gate_prior_bytes(root, relative, active)
        except (ValueError, OSError):
            # Keep this historical boundary's refusal when the successor cannot
            # supply verified predecessor bytes. Never substitute an archive.
            pass
    prior = (root / archive).read_bytes().replace(b"\r\n", b"\n")
    if (row.get("archive") != archive
            or hashlib.sha256(prior).hexdigest() != row.get("prior_sha256_lf")
            or hashlib.sha256(active).hexdigest() != row.get("active_sha256_lf")
            or prior == active):
        raise ValueError("SUBTREE_CODEC_LAUNCHER_SOURCE_TRANSITION_BINDING_INVALID")
    return prior


def _d4a_canonical_prior_bytes(root: Path, relative: str, active: bytes) -> bytes:
    active = _phase0c_feedback_publication_prior_bytes(root, relative, active)
    active = _phase0b_sparse_iid_prior_bytes(root, relative, active)
    active = _phase0_storage_survival_prior_bytes(root, relative, active)
    active = _subtree_codec_launcher_prior_bytes(root, relative, active)
    manifest = root / D4A_CANONICAL_MANIFEST
    if relative != "canonical_daily_operation.py" or not manifest.is_file():
        return active
    spec = json.loads(manifest.read_bytes())
    archive = "tests/fixtures/storage_reuse_d4a_canonical_sources/canonical_daily_operation.py.txt"
    if (set(spec) != {"base_commit", "scope", "release_authority", "sources"}
            or spec.get("base_commit") != "337590cdebc8f2a62939e3844d43ee8588e48f73"
            or spec.get("scope") != "CANONICAL_DAILY_D4A_DELIVERY_SWITCH_ONLY"
            or spec.get("release_authority") != "NOT_GRANTED"
            or set(spec.get("sources", {})) != {relative}):
        raise ValueError("D4A_CANONICAL_SOURCE_SCOPE_INVALID")
    row = spec["sources"][relative]
    prior = (root / archive).read_bytes().replace(b"\r\n", b"\n")
    if (row.get("archive") != archive
            or hashlib.sha256(prior).hexdigest() != row.get("prior_sha256_lf")
            or hashlib.sha256(active).hexdigest() != row.get("active_sha256_lf")
            or prior == active):
        raise ValueError("D4A_CANONICAL_SOURCE_BINDING_INVALID")
    return prior


def _tactical_shadow_prior_bytes(root: Path, relative: str, active: bytes) -> bytes:
    active = _phase0c_feedback_publication_prior_bytes(root, relative, active)
    active = _phase0b_sparse_iid_prior_bytes(root, relative, active)
    """Conserve both historical source chains across the optional observer dispatch."""
    active = _phase0_storage_survival_prior_bytes(root, relative, active)
    active = _velocity_projection_prior_bytes(root, relative, active)
    successor_error = None
    try:
        active = _d4a_canonical_prior_bytes(root, relative, active)
    except (ValueError, OSError) as exc:
        if relative != "tools/run_owner_daily.py":
            raise
        # Classify unmatched live bytes through the historical chain's own
        # checks. Retain the successor refusal even if that older layer binds.
        successor_error = exc
    manifest = root / TACTICAL_SHADOW_MANIFEST
    if relative not in TACTICAL_SHADOW_SOURCES or not manifest.is_file():
        if successor_error is not None:
            raise successor_error
        return active
    spec = json.loads(manifest.read_bytes())
    if (spec.get("base_commit") != "7d2c6915a84a9576c5783336ddca13995aaeb13f"
            or spec.get("scope") != "DEFER_TACTICAL_SHADOW_IN_CORE_AI_ONLY"
            or tuple(spec.get("sources", {})) != TACTICAL_SHADOW_SOURCES):
        raise ValueError("TACTICAL_SHADOW_SOURCE_TRANSITION_SCOPE_INVALID")
    row = spec["sources"][relative]
    archive = manifest.with_name(manifest.stem + "_sources") / (relative + ".txt")
    prior = archive.read_bytes().replace(b"\r\n", b"\n")
    if (hashlib.sha256(prior).hexdigest() != row["prior_sha256_lf"]
            or hashlib.sha256(active).hexdigest() != row["active_sha256_lf"]
            or row["prior_sha256_lf"] == row["active_sha256_lf"]):
        raise ValueError("TACTICAL_SHADOW_SOURCE_TRANSITION_BINDING_INVALID")
    if successor_error is not None:
        raise successor_error
    return prior


def _post_producer_prior_bytes(root: Path, relative: str, active: bytes) -> bytes:
    active = _phase0c_feedback_publication_prior_bytes(root, relative, active)
    active = _phase0b_sparse_iid_prior_bytes(root, relative, active)
    active = _phase0_storage_survival_prior_bytes(root, relative, active)
    if relative != EVALUATED_INPUT_SOURCE:
        return active
    active = _tactical_shadow_prior_bytes(root, relative, active)
    spec = _post_producer_spec(root)
    if spec is None:
        return active
    row = spec["sources"][relative]
    if (not isinstance(row, dict) or set(row) != {"archive", "prior_sha256_lf", "active_sha256_lf"}
            or row.get("archive") != POST_PRODUCER_ARCHIVE):
        raise ValueError("POST_PRODUCER_SOURCE_TRANSITION_SCOPE_INVALID")
    prior = (root / POST_PRODUCER_ARCHIVE).read_bytes().replace(b"\r\n", b"\n")
    if (row["prior_sha256_lf"] != "65da460e211b8222b76a73066a92efade27cf6d2d689d7f0239f913292d7533a"
            or hashlib.sha256(prior).hexdigest() != row["prior_sha256_lf"]
            or hashlib.sha256(active).hexdigest() != row["active_sha256_lf"]
            or row["prior_sha256_lf"] == row["active_sha256_lf"]):
        raise ValueError("POST_PRODUCER_SOURCE_TRANSITION_BINDING_INVALID")
    return prior


def _evaluated_input_spec(root: Path) -> dict | None:
    path = root / EVALUATED_INPUT_MANIFEST
    if not path.is_file():
        return None
    spec = json.loads(path.read_bytes())
    if (set(spec) != {"contract_version", "base_commit", "scope", "release_authority", "sources",
                      "previous_e4_v2_digest", "active_e4_v2_digest"}
            or spec.get("contract_version") != "owner_daily_evaluated_input_source_transition/v1"
            or spec.get("base_commit") != "ce188125582fb6fb2cd6c9bb064f83bf0e7ec1a7"
            or spec.get("scope") != "EXACT_DAILY_EVALUATED_VALUATION_ALLOCATION_ONLY"
            or spec.get("release_authority") != "NOT_GRANTED"
            or spec.get("previous_e4_v2_digest") != "5f5229a90fc24f8728ce48a6f50f804f2fc8fddc33e473bc7003268092173576"
            or not isinstance(spec.get("sources"), dict) or tuple(spec["sources"]) != (EVALUATED_INPUT_SOURCE,)):
        raise ValueError("EVALUATED_INPUT_SOURCE_TRANSITION_SCOPE_INVALID")
    return spec


def _evaluated_input_prior_bytes(root: Path, relative: str, active: bytes) -> bytes:
    active = _phase0c_feedback_publication_prior_bytes(root, relative, active)
    active = _phase0b_sparse_iid_prior_bytes(root, relative, active)
    active = _phase0_storage_survival_prior_bytes(root, relative, active)
    active = _post_producer_prior_bytes(root, relative, active)
    if relative != EVALUATED_INPUT_SOURCE:
        return active
    spec = _evaluated_input_spec(root)
    if spec is None:
        return active
    row = spec["sources"][relative]
    if (not isinstance(row, dict) or set(row) != {"archive", "prior_sha256_lf", "active_sha256_lf"}
            or row.get("archive") != EVALUATED_INPUT_ARCHIVE):
        raise ValueError("EVALUATED_INPUT_SOURCE_TRANSITION_SCOPE_INVALID")
    prior = (root / EVALUATED_INPUT_ARCHIVE).read_bytes().replace(b"\r\n", b"\n")
    if (row["prior_sha256_lf"] != "d828e9710d559192dbd4bfd19743fba414851942e0c4ae8bc99a38b1fb0622b8"
            or hashlib.sha256(prior).hexdigest() != row["prior_sha256_lf"]
            or hashlib.sha256(active).hexdigest() != row["active_sha256_lf"]
            or row["prior_sha256_lf"] == row["active_sha256_lf"]):
        raise ValueError("EVALUATED_INPUT_SOURCE_TRANSITION_BINDING_INVALID")
    return prior


def _brief_input_spec(root: Path) -> dict | None:
    path = root / BRIEF_INPUT_MANIFEST
    if not path.is_file():
        return None
    spec = json.loads(path.read_bytes())
    if (set(spec) != {"contract_version", "base_commit", "scope", "release_authority", "sources",
                      "previous_e4_v2_digest", "active_e4_v2_digest"}
            or spec.get("contract_version") != "owner_daily_brief_inputs_source_transition/v1"
            or spec.get("base_commit") != "dc9977141863729a849a2f1fb85be9a27e2b2332"
            or spec.get("scope") != "EXACT_BRIEF_SUPPLEMENTARY_INPUT_ALLOCATION_ONLY"
            or spec.get("release_authority") != "NOT_GRANTED"
            or spec.get("previous_e4_v2_digest") != "1e169a11fec8d571c84595b506f3fa6a5712d0b0a1cc4b6279a44b3d9fd8eb8a"
            or not isinstance(spec.get("sources"), dict) or tuple(spec["sources"]) != (BRIEF_INPUT_SOURCE,)):
        raise ValueError("BRIEF_INPUT_SOURCE_TRANSITION_SCOPE_INVALID")
    return spec


def _brief_input_prior_bytes(root: Path, relative: str, active: bytes) -> bytes:
    active = _phase0c_feedback_publication_prior_bytes(root, relative, active)
    active = _phase0b_sparse_iid_prior_bytes(root, relative, active)
    active = _phase0_storage_survival_prior_bytes(root, relative, active)
    if relative != BRIEF_INPUT_SOURCE:
        return active
    spec = _brief_input_spec(root)
    if spec is None:
        return active
    row = spec["sources"][relative]
    if (not isinstance(row, dict) or set(row) != {"archive", "prior_sha256_lf", "active_sha256_lf"}
            or row.get("archive") != BRIEF_INPUT_ARCHIVE):
        raise ValueError("BRIEF_INPUT_SOURCE_TRANSITION_SCOPE_INVALID")
    prior = (root / BRIEF_INPUT_ARCHIVE).read_bytes().replace(b"\r\n", b"\n")
    if (row["prior_sha256_lf"] != "3badc2ae45005d08dfb983996eb0097b778339278a669fee9c4d6ba0cad6b5f0"
            or hashlib.sha256(prior).hexdigest() != row["prior_sha256_lf"]
            or hashlib.sha256(active).hexdigest() != row["active_sha256_lf"]
            or row["prior_sha256_lf"] == row["active_sha256_lf"]):
        raise ValueError("BRIEF_INPUT_SOURCE_TRANSITION_BINDING_INVALID")
    return prior


def _resident_spec(root: Path) -> dict | None:
    path = root / RESIDENT_MANIFEST
    if not path.is_file():
        return None
    spec = json.loads(path.read_bytes())
    if (set(spec) != {"contract_version", "base_commit", "scope", "release_authority", "sources",
                      "previous_e4_v2_digest", "active_e4_v2_digest"}
            or spec.get("contract_version") != "owner_daily_resident_iid_source_transition/v1"
            or spec.get("base_commit") != "b9c4ff102f74bc41f4cb863f43a875a93e07cd9d"
            or spec.get("scope") != "EXACT_PRESEAL_RESIDENT_IID_ONLY"
            or spec.get("release_authority") != "NOT_GRANTED"
            or spec.get("previous_e4_v2_digest") != "fe053a2098300425851e4184f99552884d251b18acbc0b50511c6948cc64fa45"
            or not isinstance(spec.get("sources"), dict) or tuple(spec["sources"]) != RESIDENT_SOURCES):
        raise ValueError("RESIDENT_IID_SOURCE_TRANSITION_SCOPE_INVALID")
    return spec


def _resident_prior_bytes(root: Path, relative: str, active: bytes) -> bytes:
    active = _phase0c_feedback_publication_prior_bytes(root, relative, active)
    active = _phase0b_sparse_iid_prior_bytes(root, relative, active)
    active = _phase0_storage_survival_prior_bytes(root, relative, active)
    active = _evaluated_input_prior_bytes(root, relative, active)
    active = _brief_input_prior_bytes(root, relative, active)
    if relative not in RESIDENT_SOURCES:
        return active
    spec = _resident_spec(root)
    if spec is None:
        return active
    row = spec["sources"][relative]
    archive = "tests/fixtures/owner_daily_resident_iid_v1_sources/" + relative + ".txt"
    if (not isinstance(row, dict) or set(row) != {"archive", "prior_sha256_lf", "active_sha256_lf"}
            or row.get("archive") != archive):
        raise ValueError("RESIDENT_IID_SOURCE_TRANSITION_SCOPE_INVALID")
    prior = (root / archive).read_bytes().replace(b"\r\n", b"\n")
    if (row["prior_sha256_lf"] != RESIDENT_PRIOR_PINS[RESIDENT_SOURCES.index(relative)]
            or hashlib.sha256(prior).hexdigest() != row["prior_sha256_lf"]
            or hashlib.sha256(active).hexdigest() != row["active_sha256_lf"]
            or row["prior_sha256_lf"] == row["active_sha256_lf"]):
        raise ValueError("RESIDENT_IID_SOURCE_TRANSITION_BINDING_INVALID")
    return prior


def _storage_reuse_d4a_prior_bytes(root: Path, relative: str, active: bytes) -> bytes:
    active = _phase0c_feedback_publication_prior_bytes(root, relative, active)
    active = _phase0b_sparse_iid_prior_bytes(root, relative, active)
    """Peel the D4a storage-reuse successor before the 2026-11-03 evidence-root pin.

    Only ``canonical_post_close_pipeline.py`` changed (Owner switches, IID view link, one
    producer keyword). E4 v2 digest is unchanged. Bytes that are not the D4a active source
    pass through so older layers keep their own fail-closed checks.
    """
    active = _phase0_storage_survival_prior_bytes(root, relative, active)
    active = _tplus_retry_integrity_prior_bytes(root, relative, active)
    if relative != STORAGE_REUSE_D4A_SOURCE:
        return active
    active = _velocity_projection_prior_bytes(root, relative, active)
    manifest = root / STORAGE_REUSE_D4A_MANIFEST
    if not manifest.is_file():
        return active
    spec = json.loads(manifest.read_bytes())
    sources = spec.get("sources")
    if (set(spec) != {"contract_version", "base_commit", "scope", "release_authority", "sources",
                      "previous_e4_v2_digest", "active_e4_v2_digest"}
            or spec.get("contract_version") != "storage_reuse_d4a_source_transition/v1"
            or spec.get("base_commit") != STORAGE_REUSE_D4A_BASE
            or spec.get("scope") != STORAGE_REUSE_D4A_SCOPE
            or spec.get("release_authority") != "NOT_GRANTED"
            or spec.get("previous_e4_v2_digest") != spec.get("active_e4_v2_digest")
            or not isinstance(sources, dict) or tuple(sources) != (STORAGE_REUSE_D4A_SOURCE,)):
        raise ValueError("STORAGE_REUSE_D4A_SOURCE_TRANSITION_SCOPE_INVALID")
    row = sources[relative]
    if (not isinstance(row, dict) or set(row) != {"archive", "prior_sha256_lf", "active_sha256_lf"}
            or row.get("archive") != STORAGE_REUSE_D4A_ARCHIVE):
        raise ValueError("STORAGE_REUSE_D4A_SOURCE_TRANSITION_SCOPE_INVALID")
    if hashlib.sha256(active).hexdigest() != row["active_sha256_lf"]:
        return active
    prior = (root / STORAGE_REUSE_D4A_ARCHIVE).read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(prior).hexdigest() != row["prior_sha256_lf"] or row["prior_sha256_lf"] == row["active_sha256_lf"]:
        raise ValueError("STORAGE_REUSE_D4A_SOURCE_TRANSITION_BINDING_INVALID")
    return prior


def _tplus_real_corpus_prior_bytes(root: Path, relative: str, active: bytes) -> bytes:
    active = _phase0c_feedback_publication_prior_bytes(root, relative, active)
    active = _phase0b_sparse_iid_prior_bytes(root, relative, active)
    """Peel the 2026-11-03 T+ evidence-root successor before every older pin of the same source.

    Only the feedback child's ``--root`` (operation evidence root) and the explicit empty-corpus
    refusal changed. Older manifests stay unchanged; a missing manifest keeps older checkouts valid.
    """
    active = _phase0_storage_survival_prior_bytes(root, relative, active)
    active = _storage_reuse_d4a_prior_bytes(root, relative, active)
    manifest = root / TPLUS_REAL_CORPUS_MANIFEST
    if relative not in TPLUS_REAL_CORPUS_SOURCES or not manifest.is_file():
        return active
    spec = json.loads(manifest.read_bytes())
    sources = spec.get("sources")
    if (set(spec) != {"contract_version", "base_commit", "scope", "release_authority", "sources",
                      "previous_e4_v2_digest", "active_e4_v2_digest"}
            or spec.get("contract_version") != "tplus_real_t0_corpus_source_transition/v1"
            or spec.get("base_commit") != TPLUS_REAL_CORPUS_BASE
            or spec.get("scope") != TPLUS_REAL_CORPUS_SCOPE
            or spec.get("release_authority") != "NOT_GRANTED"
            or not isinstance(sources, dict) or tuple(sources) != TPLUS_REAL_CORPUS_SOURCES):
        raise ValueError("TPLUS_REAL_CORPUS_SOURCE_TRANSITION_SCOPE_INVALID")
    row = sources[relative]
    archive = "tests/fixtures/tplus_real_t0_corpus_v1_sources/" + relative + ".txt"
    if not isinstance(row, dict) or set(row) != {"archive", "prior_sha256_lf", "active_sha256_lf"} or row.get("archive") != archive:
        raise ValueError("TPLUS_REAL_CORPUS_SOURCE_TRANSITION_SCOPE_INVALID")
    prior = (root / archive).read_bytes().replace(b"\r\n", b"\n")
    if (hashlib.sha256(prior).hexdigest() != row["prior_sha256_lf"]
            or hashlib.sha256(active).hexdigest() != row["active_sha256_lf"]
            or row["prior_sha256_lf"] == row["active_sha256_lf"]):
        raise ValueError("TPLUS_REAL_CORPUS_SOURCE_TRANSITION_BINDING_INVALID")
    return prior


def _tplus_feedback_io_prior_bytes(root: Path, relative: str, active: bytes) -> bytes:
    active = _phase0c_feedback_publication_prior_bytes(root, relative, active)
    active = _phase0b_sparse_iid_prior_bytes(root, relative, active)
    """Conserve the released M1b bytes across the offline-verified I/O corrective."""
    active = _phase0_storage_survival_prior_bytes(root, relative, active)
    active = _tplus_retry_integrity_prior_bytes(root, relative, active)
    if relative != TPLUS_RESUME_SOURCE:
        return active
    manifest = root / TPLUS_FEEDBACK_IO_MANIFEST
    if not manifest.is_file():
        return active
    spec = json.loads(manifest.read_bytes())
    sources = spec.get("sources")
    if (set(spec) != {"contract_version", "base_commit", "scope", "release_authority", "sources",
                      "previous_e4_v2_digest", "active_e4_v2_digest"}
            or spec.get("contract_version") != "tplus_feedback_io_source_transition/v1"
            or spec.get("base_commit") != TPLUS_FEEDBACK_IO_BASE
            or spec.get("scope") != TPLUS_FEEDBACK_IO_SCOPE
            or spec.get("release_authority") != "NOT_GRANTED"
            or not isinstance(sources, dict) or tuple(sources) != (TPLUS_RESUME_SOURCE,)):
        raise ValueError("TPLUS_FEEDBACK_IO_SOURCE_TRANSITION_SCOPE_INVALID")
    row = sources[relative]
    if (not isinstance(row, dict) or set(row) != {"archive", "prior_sha256_lf", "active_sha256_lf"}
            or row.get("archive") != TPLUS_FEEDBACK_IO_ARCHIVE):
        raise ValueError("TPLUS_FEEDBACK_IO_SOURCE_TRANSITION_SCOPE_INVALID")
    prior = (root / TPLUS_FEEDBACK_IO_ARCHIVE).read_bytes().replace(b"\r\n", b"\n")
    if (hashlib.sha256(prior).hexdigest() != row["prior_sha256_lf"]
            or hashlib.sha256(active).hexdigest() != row["active_sha256_lf"]
            or row["prior_sha256_lf"] == row["active_sha256_lf"]):
        raise ValueError("TPLUS_FEEDBACK_IO_SOURCE_TRANSITION_BINDING_INVALID")
    return prior


def _tplus_m1b_prior_bytes(root: Path, relative: str, active: bytes) -> bytes:
    active = _phase0c_feedback_publication_prior_bytes(root, relative, active)
    active = _phase0b_sparse_iid_prior_bytes(root, relative, active)
    """Peel the M1b successor before the M1 incremental-cost pin.

    Only ``prospective_feedback_streaming.py`` changed. A missing manifest keeps older checkouts valid.
    """
    active = _phase0_storage_survival_prior_bytes(root, relative, active)
    if relative != TPLUS_RESUME_SOURCE:
        return active
    active = _tplus_feedback_io_prior_bytes(root, relative, active)
    manifest = root / TPLUS_M1B_MANIFEST
    if not manifest.is_file():
        return active
    spec = json.loads(manifest.read_bytes())
    sources = spec.get("sources")
    if (set(spec) != {"contract_version", "base_commit", "scope", "release_authority", "sources",
                      "previous_e4_v2_digest", "active_e4_v2_digest"}
            or spec.get("contract_version") != "tplus_incremental_cost_v2_m1b_source_transition/v1"
            or spec.get("base_commit") != TPLUS_M1B_BASE
            or spec.get("scope") != TPLUS_M1B_SCOPE
            or spec.get("release_authority") != "NOT_GRANTED"
            or not isinstance(sources, dict) or tuple(sources) != (TPLUS_RESUME_SOURCE,)):
        raise ValueError("TPLUS_M1B_SOURCE_TRANSITION_SCOPE_INVALID")
    row = sources[relative]
    if (not isinstance(row, dict) or set(row) != {"archive", "prior_sha256_lf", "active_sha256_lf"}
            or row.get("archive") != TPLUS_M1B_ARCHIVE):
        raise ValueError("TPLUS_M1B_SOURCE_TRANSITION_SCOPE_INVALID")
    prior = (root / TPLUS_M1B_ARCHIVE).read_bytes().replace(b"\r\n", b"\n")
    if (hashlib.sha256(prior).hexdigest() != row["prior_sha256_lf"]
            or hashlib.sha256(active).hexdigest() != row["active_sha256_lf"]
            or row["prior_sha256_lf"] == row["active_sha256_lf"]):
        raise ValueError("TPLUS_M1B_SOURCE_TRANSITION_BINDING_INVALID")
    return prior


def _tplus_incremental_cost_prior_bytes(root: Path, relative: str, active: bytes) -> bytes:
    active = _phase0c_feedback_publication_prior_bytes(root, relative, active)
    active = _phase0b_sparse_iid_prior_bytes(root, relative, active)
    """Peel the fingerprint and sidecar cost successor before the 2026-11-03 evidence-root pin.

    Only ``prospective_feedback_streaming.py`` changed. The pipeline file is not in this layer,
    so it stays on the real-corpus pin. A missing manifest keeps older checkouts valid.
    """
    active = _phase0_storage_survival_prior_bytes(root, relative, active)
    if relative != TPLUS_RESUME_SOURCE:
        return active
    manifest = root / TPLUS_INCREMENTAL_MANIFEST
    if not manifest.is_file():
        return active
    spec = json.loads(manifest.read_bytes())
    sources = spec.get("sources")
    if (set(spec) != {"contract_version", "base_commit", "scope", "release_authority", "sources",
                      "previous_e4_v2_digest", "active_e4_v2_digest"}
            or spec.get("contract_version") != "tplus_incremental_cost_v2_source_transition/v1"
            or spec.get("base_commit") != TPLUS_INCREMENTAL_BASE
            or spec.get("scope") != TPLUS_INCREMENTAL_SCOPE
            or spec.get("release_authority") != "NOT_GRANTED"
            or not isinstance(sources, dict) or tuple(sources) != (TPLUS_RESUME_SOURCE,)):
        raise ValueError("TPLUS_INCREMENTAL_COST_SOURCE_TRANSITION_SCOPE_INVALID")
    row = sources[relative]
    if (not isinstance(row, dict) or set(row) != {"archive", "prior_sha256_lf", "active_sha256_lf"}
            or row.get("archive") != TPLUS_INCREMENTAL_ARCHIVE):
        raise ValueError("TPLUS_INCREMENTAL_COST_SOURCE_TRANSITION_SCOPE_INVALID")
    prior = (root / TPLUS_INCREMENTAL_ARCHIVE).read_bytes().replace(b"\r\n", b"\n")
    if (hashlib.sha256(prior).hexdigest() != row["prior_sha256_lf"]
            or hashlib.sha256(active).hexdigest() != row["active_sha256_lf"]
            or row["prior_sha256_lf"] == row["active_sha256_lf"]):
        raise ValueError("TPLUS_INCREMENTAL_COST_SOURCE_TRANSITION_BINDING_INVALID")
    return prior


def _tplus_daily_spec(root: Path) -> dict | None:
    manifest = root / TPLUS_DAILY_MANIFEST
    if not manifest.is_file():
        return None
    spec = json.loads(manifest.read_bytes())
    if (set(spec) != {"contract_version", "base_commit", "scope", "release_authority", "sources",
                      "previous_e4_v2_digest", "active_e4_v2_digest"}
            or spec.get("contract_version") != "tplus_daily_incremental_source_transition/v1"
            or spec.get("base_commit") != TPLUS_DAILY_BASE
            or spec.get("scope") != "EXACT_TPLUS_DAILY_INCREMENTAL_ONLY"
            or spec.get("release_authority") != "NOT_GRANTED"
            or not isinstance(spec.get("sources"), dict) or tuple(spec["sources"]) != (TPLUS_RESUME_SOURCE,)):
        raise ValueError("TPLUS_DAILY_SOURCE_TRANSITION_SCOPE_INVALID")
    return spec


def _tplus_daily_prior_bytes(root: Path, relative: str, active: bytes) -> bytes:
    active = _phase0c_feedback_publication_prior_bytes(root, relative, active)
    active = _phase0b_sparse_iid_prior_bytes(root, relative, active)
    active = _phase0_storage_survival_prior_bytes(root, relative, active)
    spec = _tplus_daily_spec(root)
    if spec is None or relative != TPLUS_RESUME_SOURCE:
        return active
    row = spec["sources"][relative]
    if (set(row) != {"archive", "prior_sha256_lf", "active_sha256_lf"}
            or row.get("archive") != TPLUS_DAILY_ARCHIVE):
        raise ValueError("TPLUS_DAILY_SOURCE_TRANSITION_SCOPE_INVALID")
    prior = (root / TPLUS_DAILY_ARCHIVE).read_bytes().replace(b"\r\n", b"\n")
    if (hashlib.sha256(prior).hexdigest() != row["prior_sha256_lf"]
            or hashlib.sha256(active).hexdigest() != row["active_sha256_lf"]
            or row["prior_sha256_lf"] == row["active_sha256_lf"]):
        raise ValueError("TPLUS_DAILY_SOURCE_TRANSITION_BINDING_INVALID")
    return prior


def _tplus_resume_spec(root: Path) -> dict | None:
    manifest = root / TPLUS_RESUME_MANIFEST
    if not manifest.is_file():
        return None
    spec = json.loads(manifest.read_bytes())
    sources = spec.get("sources")
    if (set(spec) != {"contract_version", "base_commit", "scope", "release_authority", "sources",
                      "previous_e4_v2_digest", "active_e4_v2_digest"}
            or spec.get("contract_version") != "tplus_resumable_feedback_source_transition/v1"
            or spec.get("base_commit") != TPLUS_RESUME_BASE
            or spec.get("scope") != TPLUS_RESUME_SCOPE
            or spec.get("release_authority") != "NOT_GRANTED"
            or not isinstance(sources, dict) or tuple(sources) != (TPLUS_RESUME_SOURCE,)):
        raise ValueError("TPLUS_RESUME_SOURCE_TRANSITION_SCOPE_INVALID")
    return spec


def _tplus_resume_prior_bytes(root: Path, relative: str, active: bytes) -> bytes:
    active = _phase0c_feedback_publication_prior_bytes(root, relative, active)
    active = _phase0b_sparse_iid_prior_bytes(root, relative, active)
    """Peel the resumable T+ feedback successor before every older source pin.

    The archived bytes are the exact pre-corrective streaming builder. Older manifests
    stay unchanged and still bind those bytes. A missing manifest keeps older checkouts valid.
    """
    active = _phase0_storage_survival_prior_bytes(root, relative, active)
    spec = _tplus_resume_spec(root)
    if spec is None or relative != TPLUS_RESUME_SOURCE:
        return active
    row = spec["sources"][relative]
    archive = "tests/fixtures/tplus_resumable_feedback_v1_sources/" + relative + ".txt"
    if set(row) != {"archive", "prior_sha256_lf", "active_sha256_lf"} or row.get("archive") != archive:
        raise ValueError("TPLUS_RESUME_SOURCE_TRANSITION_SCOPE_INVALID")
    prior = (root / archive).read_bytes().replace(b"\r\n", b"\n")
    if (hashlib.sha256(prior).hexdigest() != row["prior_sha256_lf"]
            or hashlib.sha256(active).hexdigest() != row["active_sha256_lf"]
            or row["prior_sha256_lf"] == row["active_sha256_lf"]):
        raise ValueError("TPLUS_RESUME_SOURCE_TRANSITION_BINDING_INVALID")
    return prior


def _iid_runtime_prior_bytes(root: Path, relative: str, active: bytes) -> bytes:
    active = _phase0c_feedback_publication_prior_bytes(root, relative, active)
    active = _phase0b_sparse_iid_prior_bytes(root, relative, active)
    """Peel the IID runtime-memory successor before every older source pin.

    The archived bytes are the exact pre-corrective sources. Older manifests stay
    unchanged and still bind those bytes. A missing manifest keeps older checkouts valid.
    """
    active = _phase0_storage_survival_prior_bytes(root, relative, active)
    if relative == "canonical_post_close_pipeline.py":
        active = _tplus_real_corpus_prior_bytes(root, relative, active)
    manifest = root / IID_RUNTIME_MANIFEST
    if not manifest.is_file():
        return active
    spec = json.loads(manifest.read_bytes())
    sources = spec.get("sources")
    if (set(spec) != {"contract_version", "base_commit", "scope", "release_authority", "sources",
                      "previous_e4_v2_digest", "active_e4_v2_digest"}
            or spec.get("contract_version") != "owner_daily_iid_runtime_memory_source_transition/v1"
            or spec.get("base_commit") != IID_RUNTIME_BASE
            or spec.get("scope") != IID_RUNTIME_SCOPE
            or spec.get("release_authority") != "NOT_GRANTED"
            or spec.get("previous_e4_v2_digest") != "ebb592d0ceddc67f9186184c6e13f093c18ff0ddb749ccfc4e6b6cb49599a693"
            or not isinstance(sources, dict) or tuple(sources) != IID_RUNTIME_SOURCES):
        raise ValueError("IID_RUNTIME_MEMORY_SOURCE_TRANSITION_SCOPE_INVALID")
    row = sources.get(relative)
    if row is None:
        return active
    archive = "tests/fixtures/owner_daily_iid_runtime_memory_v1_sources/" + relative + ".txt"
    if set(row) != {"archive", "prior_sha256_lf", "active_sha256_lf"} or row.get("archive") != archive:
        raise ValueError("IID_RUNTIME_MEMORY_SOURCE_TRANSITION_SCOPE_INVALID")
    prior = (root / archive).read_bytes().replace(b"\r\n", b"\n")
    if (hashlib.sha256(prior).hexdigest() != row["prior_sha256_lf"]
            or hashlib.sha256(active).hexdigest() != row["active_sha256_lf"]
            or row["prior_sha256_lf"] == row["active_sha256_lf"]):
        raise ValueError("IID_RUNTIME_MEMORY_SOURCE_TRANSITION_BINDING_INVALID")
    return prior


def _capture_only_prior_bytes(root: Path, relative: str, active: bytes) -> bytes:
    active = _phase0c_feedback_publication_prior_bytes(root, relative, active)
    active = _phase0b_sparse_iid_prior_bytes(root, relative, active)
    active = _phase0_storage_survival_prior_bytes(root, relative, active)
    manifest = root / "tests/fixtures/owner_daily_capture_only_source_transition_v1.json"
    if relative != "tools/run_owner_daily.py" or not manifest.exists():
        return active
    spec = json.loads(manifest.read_bytes())
    archive = "tests/fixtures/owner_daily_capture_only_v1_sources/tools/run_owner_daily.py.txt"
    if (set(spec) != {"contract_version", "base_commit", "scope", "release_authority", "archive", "prior_sha256_lf", "active_sha256_lf"}
            or spec["contract_version"] != "owner_daily_capture_only_source_transition/v1"
            or spec["base_commit"] != "a46bc5606cdbeb083f251c7418168e500205142a"
            or spec["scope"] != "SHARED_CAPTURE_WRITER_LEASE_ONLY" or spec["release_authority"] != "NOT_GRANTED"
            or spec["archive"] != archive):
        raise ValueError("CAPTURE_WRITER_SOURCE_TRANSITION_SCOPE_INVALID")
    prior = (root / archive).read_bytes().replace(b"\r\n", b"\n")
    addition = b"from tools.capture_writer_lease import exclusive_writer\n\n\n@exclusive_writer\n"
    if (hashlib.sha256(prior).hexdigest() != spec["prior_sha256_lf"]
            or hashlib.sha256(active).hexdigest() != spec["active_sha256_lf"]
            or active.count(addition) != 1 or active.replace(addition, b"") != prior):
        raise ValueError("CAPTURE_WRITER_SOURCE_TRANSITION_BINDING_INVALID")
    return prior


def _multi_freeze_prior_bytes(root: Path, relative: str, active: bytes) -> bytes:
    active = _phase0c_feedback_publication_prior_bytes(root, relative, active)
    active = _phase0b_sparse_iid_prior_bytes(root, relative, active)
    """Peel the 2026-11-02 sealed-row registry commit successor before the capture-only pin."""
    active = _phase0_storage_survival_prior_bytes(root, relative, active)
    manifest = root / "tests/fixtures/owner_daily_multi_freeze_source_transition_v1.json"
    if relative != "tools/run_owner_daily.py" or not manifest.exists():
        return active
    spec = json.loads(manifest.read_bytes())
    archive = "tests/fixtures/owner_daily_multi_freeze_v1_sources/tools/run_owner_daily.py.txt"
    if (set(spec) != {"contract_version", "base_commit", "scope", "release_authority", "archive", "prior_sha256_lf", "active_sha256_lf"}
            or spec["contract_version"] != "owner_daily_multi_freeze_source_transition/v1"
            or spec["base_commit"] != "db496b390606b09eab3a9f9d5f6b977150d3ad00"
            or spec["scope"] != "SEALED_SESSION_REGISTRY_COMMIT_ONLY" or spec["release_authority"] != "NOT_GRANTED"
            or spec["archive"] != archive):
        raise ValueError("MULTI_FREEZE_SOURCE_TRANSITION_SCOPE_INVALID")
    prior = (root / archive).read_bytes().replace(b"\r\n", b"\n")
    if (hashlib.sha256(prior).hexdigest() != spec["prior_sha256_lf"]
            or hashlib.sha256(active).hexdigest() != spec["active_sha256_lf"]
            or spec["prior_sha256_lf"] == spec["active_sha256_lf"]):
        raise ValueError("MULTI_FREEZE_SOURCE_TRANSITION_BINDING_INVALID")
    return prior


def _core_ai_fast_path_prior_bytes(root: Path, relative: str, active: bytes) -> bytes:
    active = _phase0c_feedback_publication_prior_bytes(root, relative, active)
    active = _phase0b_sparse_iid_prior_bytes(root, relative, active)
    """Peel the Owner workflow-mode successor before the publication-conclusion pin."""
    active = _phase0_storage_survival_prior_bytes(root, relative, active)
    manifest = root / "tests/fixtures/owner_daily_core_ai_fast_path_source_transition_v1.json"
    if relative != "tools/run_owner_daily.py" or not manifest.exists():
        return active
    active = _tactical_shadow_prior_bytes(root, relative, active)
    spec = json.loads(manifest.read_bytes())
    archive = "tests/fixtures/owner_daily_core_ai_fast_path_v1_sources/tools/run_owner_daily.py.txt"
    if (set(spec) != {"contract_version", "base_commit", "scope", "release_authority", "archive", "prior_sha256_lf", "active_sha256_lf"}
            or spec["contract_version"] != "owner_daily_core_ai_fast_path_source_transition/v1"
            or spec["base_commit"] != "cfa53162efa236a2b27ed421b159743f5451375d"
            or spec["scope"] != "OWNER_WORKFLOW_MODE_CORE_AI_DEFAULT_AND_EXPLICIT_FULL_PUBLISH_ONLY"
            or spec["release_authority"] != "NOT_GRANTED"
            or spec["archive"] != archive):
        raise ValueError("CORE_AI_FAST_PATH_SOURCE_TRANSITION_SCOPE_INVALID")
    prior = (root / archive).read_bytes().replace(b"\r\n", b"\n")
    if (hashlib.sha256(prior).hexdigest() != spec["prior_sha256_lf"]
            or hashlib.sha256(active).hexdigest() != spec["active_sha256_lf"]
            or spec["prior_sha256_lf"] == spec["active_sha256_lf"]):
        raise ValueError("CORE_AI_FAST_PATH_SOURCE_TRANSITION_BINDING_INVALID")
    return prior


def _publication_conclusion_prior_bytes(root: Path, relative: str, active: bytes) -> bytes:
    active = _phase0c_feedback_publication_prior_bytes(root, relative, active)
    active = _phase0b_sparse_iid_prior_bytes(root, relative, active)
    """Peel the Dashboard CI conclusion classifier before the pending-commit pin."""
    active = _phase0_storage_survival_prior_bytes(root, relative, active)
    manifest = root / "tests/fixtures/owner_daily_publication_conclusion_source_transition_v1.json"
    if relative != "tools/run_owner_daily.py" or not manifest.exists():
        return active
    spec = json.loads(manifest.read_bytes())
    archive = "tests/fixtures/owner_daily_publication_conclusion_v1_sources/tools/run_owner_daily.py.txt"
    if (set(spec) != {"contract_version", "base_commit", "scope", "release_authority", "archive", "prior_sha256_lf", "active_sha256_lf"}
            or spec["contract_version"] != "owner_daily_publication_conclusion_source_transition/v1"
            or spec["base_commit"] != "f5fdbec888c971165065786e8221d67cc420a611"
            or spec["scope"] != "DASHBOARD_PUBLICATION_CONCLUSION_CLASSIFICATION_ONLY"
            or spec["release_authority"] != "NOT_GRANTED"
            or spec["archive"] != archive):
        raise ValueError("PUBLICATION_CONCLUSION_SOURCE_TRANSITION_SCOPE_INVALID")
    prior = (root / archive).read_bytes().replace(b"\r\n", b"\n")
    if (hashlib.sha256(prior).hexdigest() != spec["prior_sha256_lf"]
            or hashlib.sha256(active).hexdigest() != spec["active_sha256_lf"]
            or spec["prior_sha256_lf"] == spec["active_sha256_lf"]):
        raise ValueError("PUBLICATION_CONCLUSION_SOURCE_TRANSITION_BINDING_INVALID")
    return prior


def _pending_commit_prior_bytes(root: Path, relative: str, active: bytes) -> bytes:
    active = _phase0c_feedback_publication_prior_bytes(root, relative, active)
    active = _phase0b_sparse_iid_prior_bytes(root, relative, active)
    """Peel the 2026-11-04 exact pending commit recovery successor before the capture-only pin."""
    active = _phase0_storage_survival_prior_bytes(root, relative, active)
    manifest = root / "tests/fixtures/owner_daily_pending_commit_source_transition_v1.json"
    if relative != "tools/run_owner_daily.py" or not manifest.exists():
        return active
    spec = json.loads(manifest.read_bytes())
    archive = "tests/fixtures/owner_daily_pending_commit_v1_sources/tools/run_owner_daily.py.txt"
    if (set(spec) != {"contract_version", "base_commit", "scope", "release_authority", "archive", "prior_sha256_lf", "active_sha256_lf"}
            or spec["contract_version"] != "owner_daily_pending_commit_source_transition/v1"
            or spec["base_commit"] != "d999d847ee3730931ea14909053950e4ac1cf5b6"
            or spec["scope"] != "EXACT_COMPLETED_SESSION_PENDING_COMMIT_RECOVERY_ONLY" or spec["release_authority"] != "NOT_GRANTED"
            or spec["archive"] != archive):
        raise ValueError("PENDING_COMMIT_SOURCE_TRANSITION_SCOPE_INVALID")
    prior = (root / archive).read_bytes().replace(b"\r\n", b"\n")
    if (hashlib.sha256(prior).hexdigest() != spec["prior_sha256_lf"]
            or hashlib.sha256(active).hexdigest() != spec["active_sha256_lf"]
            or spec["prior_sha256_lf"] == spec["active_sha256_lf"]):
        raise ValueError("PENDING_COMMIT_SOURCE_TRANSITION_BINDING_INVALID")
    return prior


def _launcher_prior_bytes(root: Path, relative: str, active: bytes) -> bytes:
    active = _phase0c_feedback_publication_prior_bytes(root, relative, active)
    active = _phase0b_sparse_iid_prior_bytes(root, relative, active)
    """Exact lifecycle/import successor; no earlier manifest or source pin changes."""
    active = _phase0_storage_survival_prior_bytes(root, relative, active)
    active = _core_ai_fast_path_prior_bytes(root, relative, active)
    active = _publication_conclusion_prior_bytes(root, relative, active)
    active = _pending_commit_prior_bytes(root, relative, active)
    active = _multi_freeze_prior_bytes(root, relative, active)
    active = _iid_runtime_prior_bytes(root, relative, _capture_only_prior_bytes(root, relative, active))
    if relative not in LAUNCHER_SOURCES or not (root / LAUNCHER_MANIFEST).exists():
        return active
    spec = json.loads((root / LAUNCHER_MANIFEST).read_bytes())
    if (set(spec) != {"contract_version", "base_commit", "scope", "release_authority", "sources"}
            or spec["contract_version"] != "owner_daily_launcher_source_transition/v1"
            or spec["base_commit"] != "bff837a9f11fd127eb9326f5411fb6dee8c116f5"
            or spec["scope"] != "SEQUENTIAL_RELAUNCH_AND_DEFERRED_PUBLICATION_IMPORTS_ONLY"
            or spec["release_authority"] != "NOT_GRANTED"
            or tuple(spec["sources"]) != LAUNCHER_SOURCES):
        raise ValueError("LAUNCHER_SOURCE_TRANSITION_SCOPE_INVALID")
    row = spec["sources"][relative]
    archive = "tests/fixtures/owner_daily_launcher_v1_sources/" + relative + ".txt"
    if set(row) != {"archive", "prior_sha256_lf", "active_sha256_lf"} or row["archive"] != archive:
        raise ValueError("LAUNCHER_SOURCE_TRANSITION_SCOPE_INVALID")
    prior = (root / archive).read_bytes().replace(b"\r\n", b"\n")
    if (hashlib.sha256(prior).hexdigest() != row["prior_sha256_lf"]
            or hashlib.sha256(active).hexdigest() != row["active_sha256_lf"]
            or row["prior_sha256_lf"] == row["active_sha256_lf"]):
        raise ValueError("LAUNCHER_SOURCE_TRANSITION_BINDING_INVALID")
    return prior


def _capacity_prior_bytes(root: Path, relative: str, active: bytes) -> bytes:
    active = _phase0c_feedback_publication_prior_bytes(root, relative, active)
    active = _phase0b_sparse_iid_prior_bytes(root, relative, active)
    """Verify the one-file capacity successor while conserving all earlier pins.

    Only historical verification consumes the archive. Execution receipts still
    require the actual live bytes, never the pre-capacity launcher digest.
    """
    active = _phase0_storage_survival_prior_bytes(root, relative, active)
    active = _launcher_prior_bytes(root, relative, active)
    if relative != CAPACITY_SOURCE or not (root / CAPACITY_MANIFEST).exists():
        return active
    spec = json.loads((root / CAPACITY_MANIFEST).read_bytes())
    if (set(spec) != {"contract_version", "base_commit", "source_path", "archive",
                      "prior_sha256_lf", "active_sha256_lf", "scope", "release_authority"}
            or spec.get("contract_version") != "owner_daily_capacity_source_transition/v1"
            or spec.get("base_commit") != "c19f72d794dccdeb34ecfe23a40e9ad7dbeef676"
            or spec.get("source_path") != CAPACITY_SOURCE or spec.get("archive") != CAPACITY_ARCHIVE
            or spec.get("scope") != "EXACT_ONE_FILE_CAPACITY_LAUNCH_CONTROL_ONLY"
            or spec.get("release_authority") != "NOT_GRANTED"):
        raise ValueError("CAPACITY_SOURCE_TRANSITION_SCOPE_INVALID")
    prior = (root / CAPACITY_ARCHIVE).read_bytes().replace(b"\r\n", b"\n")
    layout = json.loads((root / LAYOUT_MANIFEST).read_bytes())["sources"][relative]
    if (hashlib.sha256(prior).hexdigest() != spec["prior_sha256_lf"]
            or spec["prior_sha256_lf"] != layout["active_sha256_lf"]
            or hashlib.sha256(active).hexdigest() != spec["active_sha256_lf"]
            or spec["active_sha256_lf"] == spec["prior_sha256_lf"]):
        raise ValueError("CAPACITY_SOURCE_TRANSITION_BINDING_INVALID")
    return prior


def _financial_research_prior_bytes(root: Path, relative: str, active: bytes) -> bytes:
    active = _phase0c_feedback_publication_prior_bytes(root, relative, active)
    active = _phase0b_sparse_iid_prior_bytes(root, relative, active)
    """Same conservation rule as the storage transition, for the divergence pipeline leg."""
    active = _phase0_storage_survival_prior_bytes(root, relative, active)
    manifest = root / FINANCIAL_RESEARCH_MANIFEST
    if not manifest.exists():
        return active
    spec = json.loads(manifest.read_bytes())
    if spec.get("contract_version") != "financial_research_source_transition/v1":
        raise ValueError("FINANCIAL_RESEARCH_SOURCE_TRANSITION_INVALID")
    row = spec["sources"].get(relative)
    if row is None:
        return active
    expected_archive = "tests/fixtures/financial_research_v1_sources/" + relative + ".txt"
    if row["archive"] != expected_archive:
        raise ValueError("FINANCIAL_RESEARCH_SOURCE_ARCHIVE_PATH_INVALID")
    prior = (root / expected_archive).read_bytes().replace(b"\r\n", b"\n")
    pins = json.loads((root / "tests/fixtures/e2e3_frozen_sources.json").read_bytes())["source_sha256_lf"]
    # E2/E3-pinned files must reproduce their pin; E4 V2-only files bind to the archived
    # prior-release bytes (their own digest test then reproduces the historical code digest).
    expected = pins.get(relative, row["prior_sha256_lf"])
    if (row["prior_sha256_lf"] != expected or hashlib.sha256(prior).hexdigest() != expected
            or hashlib.sha256(active).hexdigest() != row["active_sha256_lf"]):
        raise ValueError("FINANCIAL_RESEARCH_SOURCE_TRANSITION_BINDING_INVALID")
    return prior


def _storage_prior_bytes(root: Path, relative: str, active: bytes) -> bytes:
    active = _phase0c_feedback_publication_prior_bytes(root, relative, active)
    active = _phase0b_sparse_iid_prior_bytes(root, relative, active)
    """Conserve exact pre-storage sources without repinning either historical domain."""
    active = _phase0_storage_survival_prior_bytes(root, relative, active)
    active = _tplus_retry_integrity_prior_bytes(root, relative, active)
    if relative == TPLUS_RESUME_SOURCE:
        active = _tplus_m1b_prior_bytes(root, relative, active)
        active = _tplus_incremental_cost_prior_bytes(root, relative, active)
        active = _tplus_real_corpus_prior_bytes(root, relative, active)
    active = _tplus_daily_prior_bytes(root, relative, active)
    active = _tplus_resume_prior_bytes(root, relative, active)
    manifest = root / STORAGE_MANIFEST
    if not manifest.exists():
        return active  # Released pre-storage checkout compatibility.
    spec = json.loads(manifest.read_bytes())
    if spec.get("contract_version") != "storage_portability_source_transition/v1":
        raise ValueError("STORAGE_SOURCE_TRANSITION_INVALID")
    row = spec["sources"].get(relative)
    if row is None:
        return active
    expected_archive = "tests/fixtures/storage_portability_v1_sources/" + relative + ".txt"
    if row["archive"] != expected_archive:
        raise ValueError("STORAGE_SOURCE_ARCHIVE_PATH_INVALID")
    prior = (root / expected_archive).read_bytes().replace(b"\r\n", b"\n")
    pins = json.loads((root / "tests/fixtures/e2e3_frozen_sources.json").read_bytes())["source_sha256_lf"]
    expected = (json.loads((root / MANIFEST).read_bytes())["active_sha256_lf"]
                if relative == READER else pins[relative])
    if (row["prior_sha256_lf"] != expected or hashlib.sha256(prior).hexdigest() != expected
            or hashlib.sha256(active).hexdigest() != row["active_sha256_lf"]):
        raise ValueError("STORAGE_SOURCE_TRANSITION_BINDING_INVALID")
    return prior


def _valuation_orchestration_prior_bytes(root: Path, relative: str) -> bytes:
    """Return archived origin/main bytes for the two approved orchestration sources.

    The closed set is the code constant above. A manifest that names any other
    file, or omits either approved file, is refused. Both the archive and the
    live file are hashed on every call.
    """
    if relative not in VALUATION_SOURCES:
        raise ValueError("VALUATION_SOURCE_TRANSITION_SCOPE_INVALID")
    manifest = root / VALUATION_MANIFEST
    if not manifest.is_file():
        raise ValueError("VALUATION_SOURCE_TRANSITION_INVALID")
    spec = json.loads(manifest.read_bytes())
    sources = spec.get("sources")
    admitted = spec.get("admitted_sources")
    if (spec.get("contract_version") != VALUATION_CONTRACT or spec.get("base_commit") != VALUATION_BASE
            or spec.get("exception_scope") != "EXACT_TWO_FILE_OWNER_APPROVED_NOT_A_GENERAL_TRANSITION"
            or spec.get("release_authority") != "NOT_GRANTED"
            or not isinstance(sources, dict) or not isinstance(admitted, list)
            or admitted != list(VALUATION_SOURCES) or list(sources) != list(VALUATION_SOURCES)):
        raise ValueError("VALUATION_SOURCE_TRANSITION_SCOPE_INVALID")
    row = sources[relative]
    expected_archive = "tests/fixtures/evidence_valuation_v1_sources/" + relative + ".txt"
    if not isinstance(row, dict) or row.get("archive") != expected_archive:
        raise ValueError("VALUATION_SOURCE_ARCHIVE_PATH_INVALID")
    if row.get("base_commit") != VALUATION_BASE:
        raise ValueError("VALUATION_SOURCE_TRANSITION_BASE_INVALID")
    active = _iid_runtime_prior_bytes(
        root, relative, _resident_prior_bytes(root, relative, _source_bytes_before_valuation_b_pdf_runtime(root, relative)))
    prior = (root / expected_archive).read_bytes().replace(b"\r\n", b"\n")
    pins = json.loads((root / "tests/fixtures/e2e3_frozen_sources.json").read_bytes())["source_sha256_lf"]
    prior_sha = hashlib.sha256(prior).hexdigest()
    active_sha = hashlib.sha256(active).hexdigest()
    if (row.get("prior_sha256_lf") != pins[relative] or prior_sha != pins[relative]
            or row.get("active_sha256_lf") != active_sha or active_sha == prior_sha):
        raise ValueError("VALUATION_SOURCE_TRANSITION_BINDING_INVALID")
    return prior


def _thesis_root_spec(root: Path) -> dict | None:
    """Successor of the M1b pin: current-stage enrichment batch under governed roots.

    Only ``thesis_evidence_production.py`` changed (exact relative path searched under the
    checkout, the build output root and the governed evidence roots; differing copies refuse).
    T0 semantics are unchanged. A missing manifest keeps older checkouts valid.
    """
    manifest = root / THESIS_ROOT_MANIFEST
    if not manifest.is_file():
        return None
    spec = json.loads(manifest.read_bytes())
    sources = spec.get("sources")
    if (set(spec) != {"contract_version", "base_commit", "scope", "release_authority", "sources",
                      "previous_e4_v2_digest", "active_e4_v2_digest"}
            or spec.get("contract_version") != "thesis_current_technical_root_source_transition/v1"
            or spec.get("base_commit") != THESIS_ROOT_BASE
            or spec.get("scope") != THESIS_ROOT_SCOPE
            or spec.get("release_authority") != "NOT_GRANTED"
            or spec.get("previous_e4_v2_digest") == spec.get("active_e4_v2_digest")
            or not isinstance(sources, dict) or tuple(sources) != (THESIS_SOURCE,)):
        raise ValueError("THESIS_ROOT_SOURCE_TRANSITION_SCOPE_INVALID")
    row = sources[THESIS_SOURCE]
    if (not isinstance(row, dict) or set(row) != {"archive", "prior_sha256_lf", "active_sha256_lf"}
            or row.get("archive") != THESIS_ROOT_ARCHIVE):
        raise ValueError("THESIS_ROOT_SOURCE_TRANSITION_SCOPE_INVALID")
    return spec


def _thesis_root_prior_bytes(root: Path, active: bytes) -> bytes:
    active = peel_standard_source(root, THESIS_SOURCE, active, after=E4_CHAIN_HEAD_SUCCESSOR)
    active = _lean_daily_prior_bytes(root, THESIS_SOURCE, active)
    spec = _thesis_root_spec(root)
    if spec is None:
        return active
    row = spec["sources"][THESIS_SOURCE]
    prior = (root / THESIS_ROOT_ARCHIVE).read_bytes().replace(b"\r\n", b"\n")
    if (hashlib.sha256(prior).hexdigest() != row["prior_sha256_lf"]
            or hashlib.sha256(active).hexdigest() != row["active_sha256_lf"]
            or row["prior_sha256_lf"] == row["active_sha256_lf"]):
        raise ValueError("THESIS_ROOT_SOURCE_TRANSITION_BINDING_INVALID")
    return prior


def _thesis_production_prior_bytes(root: Path, relative: str) -> bytes:
    """Return archived origin/main bytes for the one approved Thesis source.

    The admitted path is the code constant above. A manifest that names another
    file, adds a field, or omits this file is refused. The archive and the live
    file are hashed on every call.
    """
    if relative != THESIS_SOURCE:
        raise ValueError("THESIS_SOURCE_TRANSITION_SCOPE_INVALID")
    manifest = root / THESIS_MANIFEST
    if not manifest.is_file():
        raise ValueError("THESIS_SOURCE_TRANSITION_INVALID")
    spec = json.loads(manifest.read_bytes())
    if set(spec) != _THESIS_FIELDS:
        raise ValueError("THESIS_SOURCE_TRANSITION_SCOPE_INVALID")
    if (spec.get("contract_version") != THESIS_CONTRACT or spec.get("base_commit") != THESIS_BASE
            or spec.get("exception_scope") != THESIS_SCOPE or spec.get("release_authority") != "NOT_GRANTED"
            or spec.get("source_path") != THESIS_SOURCE or spec.get("archive") != THESIS_ARCHIVE):
        raise ValueError("THESIS_SOURCE_TRANSITION_SCOPE_INVALID")
    active = _thesis_root_prior_bytes(root, _live_source_bytes(root, THESIS_SOURCE).replace(b"\r\n", b"\n"))
    prior = (root / THESIS_ARCHIVE).read_bytes().replace(b"\r\n", b"\n")
    prior_sha = hashlib.sha256(prior).hexdigest()
    active_sha = hashlib.sha256(active).hexdigest()
    pins = json.loads((root / "tests/fixtures/e2e3_frozen_sources.json").read_bytes())["source_sha256_lf"]
    pinned = pins.get(THESIS_SOURCE)
    if (spec.get("prior_sha256_lf") != prior_sha or spec.get("active_sha256_lf") != active_sha
            or active_sha == prior_sha or (pinned is not None and pinned != prior_sha)):
        raise ValueError("THESIS_SOURCE_TRANSITION_BINDING_INVALID")
    return prior


def _architecture_baseline_prior_bytes(root: Path, active: bytes) -> bytes:
    """Peel the M1b grandfathered edges back to the frozen baseline pin.

    A missing manifest keeps older checkouts valid. The archive is the baseline
    at ARCHITECTURE_BASELINE_BASE. Historical readers keep that pin; the live
    file is the requalified ratchet surface.
    """
    manifest = root / ARCHITECTURE_BASELINE_MANIFEST
    if not manifest.is_file():
        return active
    spec = json.loads(manifest.read_bytes())
    if set(spec) != _ARCHITECTURE_BASELINE_FIELDS:
        raise ValueError("ARCHITECTURE_BASELINE_SOURCE_TRANSITION_SCOPE_INVALID")
    if (spec.get("contract_version") != "architecture_dependency_baseline_source_transition/v1"
            or spec.get("base_commit") != ARCHITECTURE_BASELINE_BASE
            or spec.get("source_path") != ARCHITECTURE_BASELINE_SOURCE
            or spec.get("archive") != ARCHITECTURE_BASELINE_ARCHIVE
            or spec.get("scope") != ARCHITECTURE_BASELINE_SCOPE
            or spec.get("release_authority") != "NOT_GRANTED"):
        raise ValueError("ARCHITECTURE_BASELINE_SOURCE_TRANSITION_SCOPE_INVALID")
    prior = (root / ARCHITECTURE_BASELINE_ARCHIVE).read_bytes().replace(b"\r\n", b"\n")
    pins = json.loads((root / "tests/fixtures/e2e3_frozen_sources.json").read_bytes())["source_sha256_lf"]
    prior_sha = hashlib.sha256(prior).hexdigest()
    active_sha = hashlib.sha256(active).hexdigest()
    if (spec.get("prior_sha256_lf") != prior_sha or prior_sha != pins.get(ARCHITECTURE_BASELINE_SOURCE)
            or spec.get("active_sha256_lf") != active_sha or active_sha == prior_sha):
        raise ValueError("ARCHITECTURE_BASELINE_SOURCE_TRANSITION_BINDING_INVALID")
    return prior


def _ocr_recognition_prior_bytes(root: Path, relative: str, active: bytes) -> bytes:
    active = _phase0c_feedback_publication_prior_bytes(root, relative, active)
    active = _phase0b_sparse_iid_prior_bytes(root, relative, active)
    """Peel the 2026-11-07 OCR recognition successor (Owner approved "fix the parser").

    Only two recognizers changed: an OCR glyph variant of a bare unit-label line ("Bon vi:" /
    "Don vj:" + one explicit currency) and the VAS phrase "ká»³ hoáº¡t Ä‘á»™ng 6 thÃ¡ng káº¿t thÃºc ngÃ y
    30 thÃ¡ng 6 nÄƒm YYYY". A missing manifest keeps older checkouts valid; other bytes pass through.
    """
    active = _phase0_storage_survival_prior_bytes(root, relative, active)
    if relative not in OCR_RECOGNITION_SOURCES:
        return active
    manifest = root / OCR_RECOGNITION_MANIFEST
    if not manifest.is_file():
        return active
    spec = json.loads(manifest.read_bytes())
    sources = spec.get("sources")
    if (set(spec) != {"contract_version", "base_commit", "scope", "release_authority", "sources"}
            or spec.get("contract_version") != "ocr_unit_period_recognition_source_transition/v1"
            or spec.get("base_commit") != OCR_RECOGNITION_BASE
            or spec.get("scope") != OCR_RECOGNITION_SCOPE
            or spec.get("release_authority") != "NOT_GRANTED"
            or not isinstance(sources, dict) or tuple(sources) != OCR_RECOGNITION_SOURCES):
        raise ValueError("OCR_RECOGNITION_SOURCE_TRANSITION_SCOPE_INVALID")
    row = sources[relative]
    archive = "tests/fixtures/ocr_unit_period_recognition_sources/" + relative + ".txt"
    if not isinstance(row, dict) or set(row) != {"archive", "prior_sha256_lf", "active_sha256_lf"} or row.get("archive") != archive:
        raise ValueError("OCR_RECOGNITION_SOURCE_TRANSITION_SCOPE_INVALID")
    prior = (root / archive).read_bytes().replace(b"\r\n", b"\n")
    if (hashlib.sha256(prior).hexdigest() != row["prior_sha256_lf"]
            or hashlib.sha256(active).hexdigest() != row["active_sha256_lf"]
            or row["prior_sha256_lf"] == row["active_sha256_lf"]):
        raise ValueError("OCR_RECOGNITION_SOURCE_TRANSITION_BINDING_INVALID")
    return prior


def _legacy_summary_fingerprint_prior_bytes(root: Path, relative: str, active: bytes) -> bytes:
    active = _phase0c_feedback_publication_prior_bytes(root, relative, active)
    active = _phase0b_sparse_iid_prior_bytes(root, relative, active)
    """Peel the legacy summary-fingerprint reuse before the frozen storage pin.

    Only ``prospective_decision_outcome_feedback.py`` changed. A missing manifest keeps older checkouts valid.
    """
    active = _phase0_storage_survival_prior_bytes(root, relative, active)
    active = _tplus_retry_integrity_prior_bytes(root, relative, active)
    if relative != LEGACY_SUMMARY_SOURCE:
        return active
    manifest = root / LEGACY_SUMMARY_MANIFEST
    if not manifest.is_file():
        return active
    spec = json.loads(manifest.read_bytes())
    sources = spec.get("sources")
    if (set(spec) != {"contract_version", "base_commit", "scope", "release_authority", "sources",
                      "previous_e4_v2_digest", "active_e4_v2_digest"}
            or spec.get("contract_version") != "tplus_legacy_summary_fingerprint_source_transition/v1"
            or spec.get("base_commit") != LEGACY_SUMMARY_BASE
            or spec.get("scope") != LEGACY_SUMMARY_SCOPE
            or spec.get("release_authority") != "NOT_GRANTED"
            or not isinstance(sources, dict) or tuple(sources) != (LEGACY_SUMMARY_SOURCE,)):
        raise ValueError("TPLUS_LEGACY_SUMMARY_FINGERPRINT_SOURCE_TRANSITION_SCOPE_INVALID")
    row = sources[relative]
    if (not isinstance(row, dict) or set(row) != {"archive", "prior_sha256_lf", "active_sha256_lf"}
            or row.get("archive") != LEGACY_SUMMARY_ARCHIVE):
        raise ValueError("TPLUS_LEGACY_SUMMARY_FINGERPRINT_SOURCE_TRANSITION_SCOPE_INVALID")
    prior = (root / LEGACY_SUMMARY_ARCHIVE).read_bytes().replace(b"\r\n", b"\n")
    if (hashlib.sha256(prior).hexdigest() != row["prior_sha256_lf"]
            or hashlib.sha256(active).hexdigest() != row["active_sha256_lf"]
            or row["prior_sha256_lf"] == row["active_sha256_lf"]):
        raise ValueError("TPLUS_LEGACY_SUMMARY_FINGERPRINT_SOURCE_TRANSITION_BINDING_INVALID")
    return prior


def _decision_context_prior_bytes(root: Path, relative: str, active: bytes) -> bytes:
    active = _phase0c_feedback_publication_prior_bytes(root, relative, active)
    active = _phase0b_sparse_iid_prior_bytes(root, relative, active)
    """Peel the 2026-11-08 additive brief fields (matched-cohort change, market-gated set).

    Only ``daily_integrated_decision_brief.py`` changed; the new fields are emitted only when they carry
    evidence, so a session without them keeps its exact prior brief bytes. A missing manifest keeps older
    checkouts valid.
    """
    active = _phase0_storage_survival_prior_bytes(root, relative, active)
    active = _valuation_truthfulness_prior_bytes(root, relative, active)
    if relative != DECISION_CONTEXT_SOURCE:
        return active
    manifest = root / DECISION_CONTEXT_MANIFEST
    if not manifest.is_file():
        return active
    spec = json.loads(manifest.read_bytes())
    sources = spec.get("sources")
    if (set(spec) != {"contract_version", "base_commit", "scope", "release_authority", "sources",
                      "previous_e4_v2_digest", "active_e4_v2_digest"}
            or spec.get("contract_version") != "decision_context_premarket_source_transition/v1"
            or spec.get("base_commit") != DECISION_CONTEXT_BASE
            or spec.get("scope") != DECISION_CONTEXT_SCOPE
            or spec.get("release_authority") != "NOT_GRANTED"
            or not isinstance(sources, dict) or tuple(sources) != (DECISION_CONTEXT_SOURCE,)):
        raise ValueError("DECISION_CONTEXT_SOURCE_TRANSITION_SCOPE_INVALID")
    row = sources[relative]
    if (not isinstance(row, dict) or set(row) != {"archive", "prior_sha256_lf", "active_sha256_lf"}
            or row.get("archive") != DECISION_CONTEXT_ARCHIVE):
        raise ValueError("DECISION_CONTEXT_SOURCE_TRANSITION_SCOPE_INVALID")
    prior = (root / DECISION_CONTEXT_ARCHIVE).read_bytes().replace(b"\r\n", b"\n")
    if (row["prior_sha256_lf"] != DECISION_CONTEXT_PRIOR_SHA256_LF
            or hashlib.sha256(prior).hexdigest() != row["prior_sha256_lf"]
            or hashlib.sha256(active).hexdigest() != row["active_sha256_lf"]
            or row["prior_sha256_lf"] == row["active_sha256_lf"]):
        raise ValueError("DECISION_CONTEXT_SOURCE_TRANSITION_BINDING_INVALID")
    return prior


OFFICIAL_FINANCIAL_PERIOD_IDENTITY_MANIFEST = "tests/fixtures/official_financial_period_identity_source_transition_v1.json"
OFFICIAL_FINANCIAL_PERIOD_IDENTITY_SOURCE = "official_financial_period_identity.py"
OFFICIAL_FINANCIAL_PERIOD_IDENTITY_ARCHIVE = "tests/fixtures/official_financial_period_identity_v1_sources/official_financial_period_identity.py.txt"


def _official_financial_period_identity_prior_bytes(root: Path, relative: str, active: bytes) -> bytes:
    active = _phase0c_feedback_publication_prior_bytes(root, relative, active)
    active = _phase0b_sparse_iid_prior_bytes(root, relative, active)
    """Bind the exact Decision 2 successor to the protected E6 baseline; fail closed."""
    active = _phase0_storage_survival_prior_bytes(root, relative, active)
    if relative != OFFICIAL_FINANCIAL_PERIOD_IDENTITY_SOURCE:
        return active
    spec = json.loads((root / OFFICIAL_FINANCIAL_PERIOD_IDENTITY_MANIFEST).read_bytes())
    expected = {'contract_version': 'official_financial_period_identity_source_transition/v1',
     'base_commit': '70fbba96d02369e0f02a5a15dd264bad780fe6ce',
     'scope': 'RETAINED_PERIOD_IDENTITY_EXACT_E6_BASELINE_ONLY',
     'release_authority': 'NOT_GRANTED',
     'source_path': 'official_financial_period_identity.py',
     'archive': 'tests/fixtures/official_financial_period_identity_v1_sources/official_financial_period_identity.py.txt',
     'prior_sha256_lf': '87c727c12aea86d180abd924d9660d1b2c626f8c0c08cc713c1a0c3c92d25f26',
     'active_sha256_lf': 'da8a9d1cbdf31f1057a322413c91049af138878a72f9ffc47b03bc5a81c59da0'}
    if spec != expected:
        raise ValueError("OFFICIAL_FINANCIAL_PERIOD_IDENTITY_SOURCE_TRANSITION_SCOPE_INVALID")
    prior = (root / OFFICIAL_FINANCIAL_PERIOD_IDENTITY_ARCHIVE).read_bytes().replace(b"\r\n", b"\n")
    if (hashlib.sha256(prior).hexdigest() != spec["prior_sha256_lf"]
            or hashlib.sha256(active).hexdigest() != spec["active_sha256_lf"]
            or prior == active):
        raise ValueError("OFFICIAL_FINANCIAL_PERIOD_IDENTITY_SOURCE_TRANSITION_BINDING_INVALID")
    return prior


OFFICIAL_FINANCIAL_ASSURANCE_EVIDENCE_MANIFEST = "tests/fixtures/official_financial_assurance_evidence_source_transition_v1.json"
OFFICIAL_FINANCIAL_ASSURANCE_EVIDENCE_SOURCE = "official_financial_assurance_evidence.py"
OFFICIAL_FINANCIAL_ASSURANCE_EVIDENCE_ARCHIVE = "tests/fixtures/official_financial_assurance_evidence_v1_sources/official_financial_assurance_evidence.py.txt"


def _official_financial_assurance_evidence_prior_bytes(root: Path, relative: str, active: bytes) -> bytes:
    active = _phase0c_feedback_publication_prior_bytes(root, relative, active)
    active = _phase0b_sparse_iid_prior_bytes(root, relative, active)
    """Bind the exact Decision 2 successor to the protected E6 baseline; fail closed."""
    active = _phase0_storage_survival_prior_bytes(root, relative, active)
    if relative != OFFICIAL_FINANCIAL_ASSURANCE_EVIDENCE_SOURCE:
        return active
    spec = json.loads((root / OFFICIAL_FINANCIAL_ASSURANCE_EVIDENCE_MANIFEST).read_bytes())
    expected = {'contract_version': 'official_financial_assurance_evidence_source_transition/v1',
     'base_commit': '70fbba96d02369e0f02a5a15dd264bad780fe6ce',
     'scope': 'DECISION2_ENGLISH_ASSURANCE_EXACT_E6_BASELINE_ONLY',
     'release_authority': 'NOT_GRANTED',
     'source_path': 'official_financial_assurance_evidence.py',
     'archive': 'tests/fixtures/official_financial_assurance_evidence_v1_sources/official_financial_assurance_evidence.py.txt',
     'prior_sha256_lf': '4b362d3a731beaabf2233fde60a9b78444ccdc1e6ca24ce6fc9cac53c9a8c9c2',
     'active_sha256_lf': '4b0c4c6f997b627d2907d30303d0d2c958dcf6fdc12b2dc5c9dac10187d7fda8'}
    if spec != expected:
        raise ValueError("OFFICIAL_FINANCIAL_ASSURANCE_EVIDENCE_SOURCE_TRANSITION_SCOPE_INVALID")
    prior = (root / OFFICIAL_FINANCIAL_ASSURANCE_EVIDENCE_ARCHIVE).read_bytes().replace(b"\r\n", b"\n")
    if (hashlib.sha256(prior).hexdigest() != spec["prior_sha256_lf"]
            or hashlib.sha256(active).hexdigest() != spec["active_sha256_lf"]
            or prior == active):
        raise ValueError("OFFICIAL_FINANCIAL_ASSURANCE_EVIDENCE_SOURCE_TRANSITION_BINDING_INVALID")
    return prior


FINANCIAL_EVIDENCE_CURRENCY_CONTRACT_MANIFEST = "tests/fixtures/financial_evidence_currency_contract_source_transition_v1.json"
FINANCIAL_EVIDENCE_CURRENCY_CONTRACT_SOURCE = "financial_evidence_currency_contract.py"
FINANCIAL_EVIDENCE_CURRENCY_CONTRACT_ARCHIVE = "tests/fixtures/financial_evidence_currency_contract_v1_sources/financial_evidence_currency_contract.py.txt"
FINANCIAL_EVIDENCE_CURRENCY_CONTRACT_ADDED_LOCATORS = (
    {
        "ticker": "HAH", "period": "2025",
        "url": "https://haiants.vn/files/Quan_he_co_dong/Bao_cao_tai_chinh/2026-0223-HAH-Bao-cao-tai-chinh-hop-nhat-da-duoc-kiem-toan-cho-nam-tai-chinh-ket-thuc-ngay-31-12-2025.pdf",
        "document_class": "audited_annual_financial_statements",
    },
    {
        "ticker": "HAH", "period": "2025-H1",
        "url": "https://haiants.vn/files/Quan_he_co_dong/Bao_cao_tai_chinh/HAH-Bao-cao-tai-chinh-hop-nhat-ban-nien-nam-2025-sau-soat-xet-giai-trinh.pdf",
        "document_class": "reviewed_interim_financial_statements",
    },
    {
        "ticker": "HAH", "period": "2026-H1",
        "url": "https://haiants.vn/files/Quan_he_co_dong/Bao_cao_tai_chinh/20260817-HAH-Bao-cao-tai-chinh-hop-nhat-giua-nien-do-da-duoc-soat-xet-cho-ky-hoat-dong-6-thang-ket-thuc-ngay-30-06-2026-giai-trinh.pdf",
        "document_class": "reviewed_interim_financial_statements",
    },
)


def _financial_evidence_currency_entity_family_structure_valid(prior: bytes, active: bytes) -> bool:
    """Allow HAH=corporate and three exact HAH locators; compare the rest to E6."""
    try:
        prior_tree, active_tree = ast.parse(prior), ast.parse(active)
    except (SyntaxError, ValueError):
        return False

    def family_dict(tree: ast.Module) -> ast.Dict | None:
        declarations = [node for node in tree.body
                        if (isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name)
                            and node.target.id == "ENTITY_FAMILY")
                        or (isinstance(node, ast.Assign) and any(
                            isinstance(target, ast.Name) and target.id == "ENTITY_FAMILY"
                            for target in node.targets))]
        if len(declarations) != 1 or not isinstance(declarations[0].value, ast.Dict):
            return None
        value = declarations[0].value
        if any(not isinstance(key, ast.Constant) or not isinstance(key.value, str)
               for key in value.keys):
            return None
        if len({key.value for key in value.keys}) != len(value.keys):
            return None
        return value

    prior_family, active_family = family_dict(prior_tree), family_dict(active_tree)
    if prior_family is None or active_family is None:
        return False
    prior_keys = {key.value for key in prior_family.keys}
    active_keys = {key.value for key in active_family.keys}
    if "HAH" in prior_keys or active_keys != prior_keys | {"HAH"}:
        return False
    index = next(i for i, key in enumerate(active_family.keys) if key.value == "HAH")
    value = active_family.values[index]
    if not isinstance(value, ast.Constant) or value.value != "corporate":
        return False
    del active_family.keys[index]
    del active_family.values[index]

    declarations = [node for node in active_tree.body
                    if (isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name)
                        and node.target.id == "DIRECT_TARGET_LOCATORS")
                    or (isinstance(node, ast.Assign) and any(
                        isinstance(target, ast.Name) and target.id == "DIRECT_TARGET_LOCATORS"
                        for target in node.targets))]
    if len(declarations) != 1 or not isinstance(declarations[0].value, ast.Tuple):
        return False
    active_locators = declarations[0].value
    for locator in FINANCIAL_EVIDENCE_CURRENCY_CONTRACT_ADDED_LOCATORS:
        expected = ast.dump(ast.parse(repr(locator), mode="eval").body, include_attributes=False)
        matches = [i for i, node in enumerate(active_locators.elts)
                   if ast.dump(node, include_attributes=False) == expected]
        if len(matches) != 1:
            return False
        del active_locators.elts[matches[0]]
    return ast.dump(prior_tree, include_attributes=False) == ast.dump(active_tree, include_attributes=False)


D2_ADMISSION_ENABLEMENT_TRANSITIONS = {'financial_evidence_currency_contract.py': {'contract_version': 'd2_admission_enablement_source_transition/v1', 'base_commit': '6fbcd52f3b61dc4501632682c69e9ff2cdda28cd', 'scope': 'SSI_EVF_PAN_RESEARCH_ADMISSION_ENABLEMENT_ONLY', 'release_authority': 'NOT_GRANTED', 'source_path': 'financial_evidence_currency_contract.py', 'prior_sha256_lf': '242c24374d9370ff5232bea291bb9382d7369c846ac35eee770d5584333b9c79', 'active_sha256_lf': 'a88756cdaaf67d7e555914d4b60ad44a1af99fb6efd5d318adc9e9e01ab58715'}, 'stocklookup_core/evidence/official_ocr_layout_proof.py': {'contract_version': 'd2_admission_enablement_source_transition/v1', 'base_commit': '6fbcd52f3b61dc4501632682c69e9ff2cdda28cd', 'scope': 'SSI_EVF_PAN_RESEARCH_ADMISSION_ENABLEMENT_ONLY', 'release_authority': 'NOT_GRANTED', 'source_path': 'stocklookup_core/evidence/official_ocr_layout_proof.py', 'prior_sha256_lf': '83261355404193d7bc3eb20508b9ca85de07874eafe5557bb7a84e5943978035', 'active_sha256_lf': 'c87ad045a9f31ddd33045e3508fed3a4a993afa9821beaac80c8ef51cd62f25e'}}


def _d2_admission_enablement_prior_bytes(relative, active, spec):
    expected = D2_ADMISSION_ENABLEMENT_TRANSITIONS[relative]
    successor = spec.pop("admission_enablement_transition", None)
    if (type(successor) is not dict or set(successor) != set(expected) | {"prior_source_lf"}
            or {k: v for k, v in successor.items() if k != "prior_source_lf"} != expected
            or type(successor["prior_source_lf"]) is not str):
        raise ValueError("D2_ADMISSION_ENABLEMENT_TRANSITION_SCOPE_INVALID")
    prior = successor["prior_source_lf"].encode("utf-8")
    if (hashlib.sha256(active).hexdigest() != expected["active_sha256_lf"]
            or hashlib.sha256(prior).hexdigest() != expected["prior_sha256_lf"]):
        raise ValueError("D2_ADMISSION_ENABLEMENT_TRANSITION_BINDING_INVALID")
    return prior


def _financial_evidence_currency_contract_prior_bytes(root: Path, relative: str, active: bytes) -> bytes:
    active = _phase0c_feedback_publication_prior_bytes(root, relative, active)
    active = _phase0b_sparse_iid_prior_bytes(root, relative, active)
    """Bind the HAH family/locator additions to protected E6 bytes; fail closed."""
    active = _phase0_storage_survival_prior_bytes(root, relative, active)
    if relative != FINANCIAL_EVIDENCE_CURRENCY_CONTRACT_SOURCE:
        return active
    spec = json.loads((root / FINANCIAL_EVIDENCE_CURRENCY_CONTRACT_MANIFEST).read_bytes())
    active = _d2_admission_enablement_prior_bytes(relative, active, spec)
    successor = spec.pop("registry_snapshot_transition", None)
    if (type(successor) is not dict or set(successor) != set(REGISTRY_CURRENCY_SUCCESSOR) | {"prior_source_lf"}
            or {k: v for k, v in successor.items() if k != "prior_source_lf"} != REGISTRY_CURRENCY_SUCCESSOR
            or type(successor["prior_source_lf"]) is not str):
        raise ValueError("FINANCIAL_EVIDENCE_CURRENCY_CONTRACT_SOURCE_TRANSITION_SCOPE_INVALID")
    predecessor = successor["prior_source_lf"].encode("utf-8")
    if (hashlib.sha256(active).hexdigest() != successor["active_sha256_lf"]
            or hashlib.sha256(predecessor).hexdigest() != successor["prior_sha256_lf"]):
        raise ValueError("FINANCIAL_EVIDENCE_CURRENCY_CONTRACT_SOURCE_TRANSITION_BINDING_INVALID")
    active = predecessor
    expected = {'contract_version': 'financial_evidence_currency_contract_source_transition/v1',
     'base_commit': '70fbba96d02369e0f02a5a15dd264bad780fe6ce',
     'scope': 'DECISION2_HAH_CORPORATE_ENTITY_FAMILY_AND_EXACT_ISSUER_LOCATORS',
     'release_authority': 'NOT_GRANTED',
     'source_path': 'financial_evidence_currency_contract.py',
     'archive': 'tests/fixtures/financial_evidence_currency_contract_v1_sources/financial_evidence_currency_contract.py.txt',
     'prior_sha256_lf': '591bd160ac2e13c5f17954db3e35dd8e6a6bdeb187037ad8c48cf607b391ef5d',
     'active_sha256_lf': '2e68914bd7d83a235695983e68fe49c1dc54efb4bf67fc80358819361d109838',
     'added_tickers': ['HAH'],
     'added_locators': list(FINANCIAL_EVIDENCE_CURRENCY_CONTRACT_ADDED_LOCATORS),
     'host_evidence_refs': [
         {
             'path': 'data-landing/gemini-research-20261126/host-ownership-evidence/HAH_hsx_profile.md',
             'sha256': '026201e4f2ee817ee571b186a47d44ed1fe4a2d97b07530edf4b60e9dfd8db00',
             'source_url': 'https://www.hsx.vn/en/quan-ly-niem-yet/co-phieu/HAH/2649',
             'declared_website': 'www.haiants.vn',
         },
         {
             'path': 'data-landing/official-financial-filings-v1/acquisition-batch3-20261126/official_document_acquisition_manifest.json',
             'sha256': '882204b02bb7932aa7e10e5c8f06e9696621eabce9417d7d61c365e6978955aa',
         },
     ],
     'classification_basis': 'Dual-reader agreed corporate statement form B 02-DN/HN or B 02a-DN/HN; '
                             'classification only, no page admission or release authority.',
     'reader_evidence_root': 'data-landing/reader-transcriptions-20261124',
     'evidence_refs': [{'spec_ref': 'tools/run_dual_reader_transcription_admission.py:HAH_2025_P13',
                        'reporting_period': '2025',
                        'source_page': 13,
                        'document_sha256': '2648374e2e6c60403a353f36456a88f4c34675f1cb4ff3cd6a5adc5d0b90f1b1',
                        'readers': [{'path': 'blind-input-hah-fy2025-p13/claude/claude-reader.raw.json',
                                     'sha256': '6c1a076eab659c46d8b4f99917d66b8faca035a6eba55148cd3b2401b06f047d',
                                     'form_reference_literal': 'MẪU SỐ B 02-DN/HN'},
                                    {'path': 'blind-input-hah-fy2025-p13/chatgpt/chatgpt-reader.raw.json',
                                     'sha256': 'c98c12f150b0568cadc47d537f558a20bc69526501cafb44257ce1dbfeb7c145',
                                     'form_reference_literal': 'MẪU SỐ B 02-DN/HN'}]},
                       {'spec_ref': 'tools/run_dual_reader_transcription_admission.py:HAH_2025_H1_P12',
                        'reporting_period': '2025-H1',
                        'source_page': 12,
                        'document_sha256': 'a36ae93c0c3434d3e47c36f5d6de07ca6623db880b01c850a0bdd9855a45837b',
                        'readers': [{'path': 'blind-input-hah-2025h1-p12/claude/claude-reader.raw.json',
                                     'sha256': '9417ba392697766847d29872315fa128c68e04408608ca5d782bdfa40c1919a6',
                                     'form_reference_literal': 'MẪU SỐ B 02a-DN/HN'},
                                    {'path': 'blind-input-hah-2025h1-p12/chatgpt-r2/chatgpt-reader.raw.json',
                                     'sha256': '7cdc2915f5065a8ab22e46510d14fe60c5a48e3dcc4ce42bbe346fad353baaeb',
                                     'form_reference_literal': 'MẪU SỐ B 02a-DN/HN'}]},
                       {'spec_ref': 'tools/run_dual_reader_transcription_admission.py:HAH_2026_H1_P13',
                        'reporting_period': '2026-H1',
                        'source_page': 13,
                        'document_sha256': '913d92bec2564ad9efa15db114e34419d21e4b466bf51964ddca941682cf7291',
                        'readers': [{'path': 'blind-input-hah-2026h1-p13/claude/claude-reader.raw.json',
                                     'sha256': 'd6e89317797626b68fe095eb44af9f38d630cd0e081bcbc8976c7d3f73bdbad0',
                                     'form_reference_literal': 'MẪU SỐ B 02a-DN/HN'},
                                    {'path': 'blind-input-hah-2026h1-p13/chatgpt/chatgpt-reader.raw.json',
                                     'sha256': 'a8f0a08ead429e90caeabad413af1dc17744d303f2e4e6cb747bca544059ca71',
                                     'form_reference_literal': 'MẪU SỐ B 02a-DN/HN'}]}]}
    if spec != expected:
        raise ValueError("FINANCIAL_EVIDENCE_CURRENCY_CONTRACT_SOURCE_TRANSITION_SCOPE_INVALID")
    prior = (root / FINANCIAL_EVIDENCE_CURRENCY_CONTRACT_ARCHIVE).read_bytes().replace(b"\r\n", b"\n")
    if not _financial_evidence_currency_entity_family_structure_valid(prior, active):
        raise ValueError("FINANCIAL_EVIDENCE_CURRENCY_CONTRACT_SOURCE_TRANSITION_STRUCTURE_INVALID")
    if (hashlib.sha256(prior).hexdigest() != spec["prior_sha256_lf"]
            or hashlib.sha256(active).hexdigest() != spec["active_sha256_lf"]
            or prior == active):
        raise ValueError("FINANCIAL_EVIDENCE_CURRENCY_CONTRACT_SOURCE_TRANSITION_BINDING_INVALID")
    return prior


def issuer_registry_coverage_prior_manifest_bytes(root: Path, relative: str, active: bytes) -> bytes:
    """Peel only the exact issuer-registry pin addition; preserve all earlier amendments."""
    if relative != "tests/fixtures/e2e3_frozen_sources.json":
        return active
    expected = {
        "contract_version": "official_source_registry_issuer_coverage_manifest_transition/v1",
        "base_commit": "ab3b50727d68ae48493077a763c9e14d5ceaa187",
        "scope": "EXACT_E2E3_ISSUER_REGISTRY_PIN_ADDITION_ONLY",
        "release_authority": "NOT_GRANTED",
        "manifest_path": "tests/fixtures/e2e3_frozen_sources.json",
        "archive": "tests/fixtures/official_source_registry_issuer_coverage_e2e3_prior.json",
        "added_source_path": "config/official_source_registry.json",
        "added_source_sha256_lf": "1c792bd9517a54551225ac20f9e568e21e26faf15a808cf43485d234e8091881",
        "prior_sha256_lf": "9cd7a7192bb35cd7863a1300ae5b46fa2dfcfa132a9254886c2ed462775c1e49",
        "active_sha256_lf": "42e435533c2081838f026bf13558348d65c954fd137e4bef36bc18fa6b428f61"
    }
    spec = json.loads((root / "tests/fixtures/official_source_registry_issuer_coverage_manifest_transition_v1.json").read_bytes())
    if spec != expected:
        raise ValueError("ISSUER_REGISTRY_COVERAGE_MANIFEST_SCOPE_INVALID")
    prior = (root / spec["archive"]).read_bytes().replace(b"\r\n", b"\n")
    marker = (f'    "{spec["added_source_path"]}": "{spec["added_source_sha256_lf"]}",\n').encode()
    if (hashlib.sha256(active).hexdigest() != spec["active_sha256_lf"]
            or hashlib.sha256(prior).hexdigest() != spec["prior_sha256_lf"]
            or active.count(marker) != 1 or active.replace(marker, b"", 1) != prior):
        raise ValueError("ISSUER_REGISTRY_COVERAGE_MANIFEST_BINDING_INVALID")
    return prior


# Exact reviewed EVF successor; predecessor pins remain independently literal below.
EVF_REGISTRY_AMENDMENT = {'contract_version': 'official_source_registry_evf_reviewed_amendment/v1', 'milestone': 'EVF_OFFICIAL_SOURCE_REGISTRY_20261128', 'base_commit': 'a7e399fa459a3b118809193ae7dcf1971ca2ef00', 'scope': 'EXACT_EVF_ISSUER_HOST_STATEMENT_TYPES_AND_ADMISSION_RULE_APPEND_ONLY', 'release_authority': 'NOT_GRANTED', 'source_path': 'config/official_source_registry.json', 'archive': 'tests/fixtures/official_source_registry_evf_prior.json', 'added_host': 'www.evnfc.vn', 'added_document_types': ['audited_annual_financial_statements', 'reviewed_interim_financial_statements'], 'host_admission_rule_append': ' Owner standing RESEARCH & DATA ACQUISITION authorization dated 2026-11-27, lane HL-20261127-EVF-REGISTRY, admits only `www.evnfc.vn` (EVF, EVNFinance) for byte acquisition of audited_annual_financial_statements and reviewed_interim_financial_statements via host_document_types. Head Leader verified on 2026-11-27 that the official IR disclosure index https://www.evnfc.vn/bao-cao-tai-chinh directly links these filing attachments: (1) FY2025 audited: https://www.evnfc.vn/storage/app/media/uploaded-files/20260213%20-%20EVF%20-%20Bao%20cao%20tai%20chinh%20kiem%20toan%202025.pdf (sha256 78b8a73a59a7d216430b9b789f8496dd2c62a62c041e1a3b40833b59b5414080); (2) H1-2026 reviewed: https://www.evnfc.vn/storage/app/media/uploaded-files/B%C3%A1o%20c%C3%A1o%20so%C3%A1t%20x%C3%A9t%20BCTC%20Q2.2026-%20VN-%C4%91%C3%A3%20n%C3%A9n.pdf (sha256 a287b37ec881950e84d70b7e4de584c4b2613b20fcd176b296ef0c8ddad9ed56); (3) 9M-2026 reviewed: https://www.evnfc.vn/storage/app/media/anh_ban_lanh_dao/20261026%20-%20EVF%20-%20Bao%20cao%20tai%20chinh%20Q3%202026%20soat%20xet%201.pdf (sha256 ace221dd37e1fd6e3036d6d5df431a43902246903b96a88b6a626dfcdf4b8475); (4) H1-2025 reviewed: https://www.evnfc.vn/storage/app/media/BCTC/20250725%20-%20EVF%20-%20Bao%20cao%20tai%20chinh%20ban%20nien%20soat%20xet%202025.pdf (sha256 b9e0ab87da988b0238ee0d69b0c27b8970ab3ec86b35d57c62ef63c6cf3793e5). Retained research copies and provenance: EVF/PROVENANCE.json relative to the research-acquisition-20261127 landing root; these research copies carry no governed admission by themselves. No wildcard, parent-domain or sibling-host admission, financial-fact qualification, PIT or execution authority is granted.', 'prior_sha256_lf': '1c792bd9517a54551225ac20f9e568e21e26faf15a808cf43485d234e8091881', 'active_sha256_lf': '2d4852b70ca341ee1ca52ec1867504e9cf5a8c44c8c405e4b1d34d7bf7de02d0'}
EVF_REGISTRY_MANIFEST_TRANSITION = {'contract_version': 'official_source_registry_evf_manifest_transition/v1', 'milestone': 'EVF_OFFICIAL_SOURCE_REGISTRY_20261128', 'base_commit': 'a7e399fa459a3b118809193ae7dcf1971ca2ef00', 'scope': 'EXACT_E2E3_EVF_REGISTRY_PIN_REPLACEMENT_ONLY', 'release_authority': 'NOT_GRANTED', 'manifest_path': 'tests/fixtures/e2e3_frozen_sources.json', 'archive': 'tests/fixtures/official_source_registry_evf_e2e3_prior.json', 'changed_source_path': 'config/official_source_registry.json', 'prior_source_sha256_lf': '1c792bd9517a54551225ac20f9e568e21e26faf15a808cf43485d234e8091881', 'active_source_sha256_lf': '2d4852b70ca341ee1ca52ec1867504e9cf5a8c44c8c405e4b1d34d7bf7de02d0', 'prior_sha256_lf': '42e435533c2081838f026bf13558348d65c954fd137e4bef36bc18fa6b428f61', 'active_sha256_lf': '230c03e35fe205d6234646bb6d4f68d715b396a488021d5631b30038439af015'}


def _evf_registry_structure_valid(prior: bytes, active: bytes) -> bool:
    expected = json.loads(prior)
    issuers = [s for s in expected["sources"] if s["source_id"] == "issuer_ir"]
    if len(issuers) != 1:
        return False
    issuer = issuers[0]
    host = EVF_REGISTRY_AMENDMENT["added_host"]
    if host in issuer["allowed_hosts"] or host in issuer["host_document_types"]:
        return False
    issuer["allowed_hosts"].append(host)
    issuer["host_document_types"][host] = EVF_REGISTRY_AMENDMENT["added_document_types"]
    issuer["host_admission_rule"] += EVF_REGISTRY_AMENDMENT["host_admission_rule_append"]
    return json.loads(active) == expected


def evf_source_registry_prior_bytes(root: Path, relative: str, active: bytes) -> bytes:
    active = _phase0c_feedback_publication_prior_bytes(root, relative, active)
    active = _phase0b_sparse_iid_prior_bytes(root, relative, active)
    """Peel only the exact EVF acquisition delta, without granting downstream authority."""
    if relative != EVF_REGISTRY_AMENDMENT["source_path"]:
        return active
    spec = _registry_transition_spec(root, "tests/fixtures/official_source_registry_evf_reviewed_amendment_v1.json",
                                     "EVF_REGISTRY_REVIEWED_AMENDMENT_")
    if spec != EVF_REGISTRY_AMENDMENT:
        raise ValueError("EVF_REGISTRY_REVIEWED_AMENDMENT_SCOPE_INVALID")
    prior = (root / spec["archive"]).read_bytes().replace(b"\r\n", b"\n")
    if (hashlib.sha256(prior).hexdigest() != spec["prior_sha256_lf"]
            or hashlib.sha256(active).hexdigest() != spec["active_sha256_lf"]):
        raise ValueError("EVF_REGISTRY_REVIEWED_AMENDMENT_BINDING_INVALID")
    if not _evf_registry_structure_valid(prior, active):
        raise ValueError("EVF_REGISTRY_REVIEWED_AMENDMENT_STRUCTURE_INVALID")
    return prior


def evf_registry_prior_manifest_bytes(root: Path, relative: str, active: bytes) -> bytes:
    """Peel only the EVF pin replacement before the issuer-coverage pin addition."""
    if relative != EVF_REGISTRY_MANIFEST_TRANSITION["manifest_path"]:
        return active
    spec = _registry_transition_spec(root, "tests/fixtures/official_source_registry_evf_manifest_transition_v1.json",
                                     "EVF_REGISTRY_MANIFEST_")
    if spec != EVF_REGISTRY_MANIFEST_TRANSITION:
        raise ValueError("EVF_REGISTRY_MANIFEST_SCOPE_INVALID")
    # Peel only the exact B3 append, then the two B2 owners. Reconstruct
    # the original EVF head before checking the single-pin substitution.
    b3 = (b',\n'
          b'    "bounded_artifact_stream.py": "stocklookup_core/evidence/bounded_artifact_stream.py",\n'
          b'    "session_bar_integrity.py": "stocklookup_core/evidence/session_bar_integrity.py",\n'
          b'    "governed_session_chain.py": "stocklookup_core/evidence/governed_session_chain.py",\n'
          b'    "prospective_pit_capture_retention.py": "stocklookup_core/evidence/prospective_pit_capture_retention.py",\n'
          b'    "prospective_decision_retention.py": "stocklookup_core/evidence/prospective_decision_retention.py",\n'
          b'    "daily_session_level2_package.py": "stocklookup_core/decision/daily_session_level2_package.py",\n'
          b'    "prospective_feedback_streaming.py": "stocklookup_core/decision/prospective_feedback_streaming.py",\n'
          b'    "prospective_decision_outcome_feedback.py": "stocklookup_core/decision/prospective_decision_outcome_feedback.py",\n'
          b'    "integrated_decision_prospective_feedback.py": "stocklookup_core/decision/integrated_decision_prospective_feedback.py",\n'
          b'    "prospective_decision_outcome_measurement.py": "stocklookup_core/decision/prospective_decision_outcome_measurement.py"\n'
          b'  }\n'
          b'}')
    if active.endswith(b3):
        active = active[:-len(b3)] + b"\n  }\n}"
    if hashlib.sha256(active).hexdigest() != spec["active_sha256_lf"]:
        suffix = (b',\n    "vn_time.py": "stocklookup_core/acquisition/vn_time.py",'
                  b'\n    "runtime_paths.py": "stocklookup_core/evidence/runtime_paths.py"\n  }\n}')
        if not active.endswith(suffix):
            raise ValueError("EVF_REGISTRY_MANIFEST_BINDING_INVALID")
        active = active[:-len(suffix)] + b"\n  }\n}"
    prior = (root / spec["archive"]).read_bytes().replace(b"\r\n", b"\n")
    old = ('"' + spec["changed_source_path"] + '": "' + spec["prior_source_sha256_lf"] + '"').encode()
    new = ('"' + spec["changed_source_path"] + '": "' + spec["active_source_sha256_lf"] + '"').encode()
    if (hashlib.sha256(prior).hexdigest() != spec["prior_sha256_lf"]
            or hashlib.sha256(active).hexdigest() != spec["active_sha256_lf"]
            or active.count(new) != 1 or active.replace(new, old, 1) != prior):
        raise ValueError("EVF_REGISTRY_MANIFEST_BINDING_INVALID")
    return prior


def _official_source_registry_reviewed_amendment_bytes(root: Path, active: bytes) -> bytes:
    """Verify EVF, then the acquisition amendment and its original VSDC predecessor."""
    prior = evf_source_registry_prior_bytes(root, OFFICIAL_SOURCE_REGISTRY_VSDC_FLAG_SOURCE, active)
    manifest = "tests/fixtures/e2e3_frozen_sources.json"
    frozen_prior = evf_registry_prior_manifest_bytes(root, manifest, (root / manifest).read_bytes().replace(b"\r\n", b"\n"))
    if _official_source_registry_acquisition_amendment_bytes(root, prior, frozen_prior) != prior:
        raise ValueError("OFFICIAL_SOURCE_REGISTRY_REVIEWED_AMENDMENT_BINDING_INVALID")
    return active


def _official_source_registry_acquisition_amendment_bytes(root: Path, active: bytes, frozen_manifest: bytes) -> bytes | None:
    """Verify the exact acquisition successor and its unchanged VSDC predecessor."""
    relative = OFFICIAL_SOURCE_REGISTRY_VSDC_FLAG_SOURCE
    amendments = json.loads((root / "tests/fixtures/frozen_source_reviewed_amendments.json").read_bytes())["amendments"]
    spec = amendments.get(relative)
    if spec is None:
        return None
    base_sha = "422f3a805242d377f7f4faf03d26e6f49d55c4cba0185e49c069203219180ba4"
    prior_sha = "2645eac76e3c99533a131c622a473d98cd895f536518aeab4f98f10bee441ed4"
    active_sha = "1c792bd9517a54551225ac20f9e568e21e26faf15a808cf43485d234e8091881"
    if (set(spec) != {"milestone", "reason", "base_sha256_lf", "prior_sha256_lf", "sha256_lf"}
            or spec.get("milestone") != "ACQUISITION_REGISTRY_COVERAGE_EXPANSION_20261125"
            or not isinstance(spec.get("reason"), str) or not spec["reason"].strip()
            or spec.get("base_sha256_lf") != base_sha
            or spec.get("prior_sha256_lf") != prior_sha
            or spec.get("sha256_lf") != active_sha):
        raise ValueError("OFFICIAL_SOURCE_REGISTRY_REVIEWED_AMENDMENT_SCOPE_INVALID")
    pins = json.loads(frozen_manifest)["source_sha256_lf"]
    base = (root / OFFICIAL_SOURCE_REGISTRY_VSDC_FLAG_ARCHIVE).read_bytes().replace(b"\r\n", b"\n")
    # Reconstruct the exact post-flag predecessor from its retained pre-flag archive.
    prior = base[:2] + OFFICIAL_SOURCE_REGISTRY_VSDC_FLAG_LINE + base[2:]
    if (not base.startswith(b"{\n") or hashlib.sha256(base).hexdigest() != base_sha
            or hashlib.sha256(prior).hexdigest() != prior_sha
            or hashlib.sha256(active).hexdigest() != active_sha
            or pins.get(relative) != active_sha
            or active.count(OFFICIAL_SOURCE_REGISTRY_VSDC_FLAG_LINE) != 1):
        raise ValueError("OFFICIAL_SOURCE_REGISTRY_REVIEWED_AMENDMENT_BINDING_INVALID")
    # Missing/tampered VSDC metadata or archive must still fail the original check.
    if _official_source_registry_vsdc_flag_prior_bytes(root, relative, prior) != base:
        raise ValueError("OFFICIAL_SOURCE_REGISTRY_REVIEWED_AMENDMENT_BINDING_INVALID")
    return active


REGISTRY_LAYOUT_TRANSITION = "tests/fixtures/registry_migration_v1/official_ocr_layout_proof_source_transition_v1.json"
REGISTRY_SNAPSHOT_TRANSITIONS = {'stocklookup_core/evidence/official_ocr_layout_proof.py': {'contract_version': 'financial_registry_snapshot_source_transition/v1', 'base_commit': '74017553c7a17c33a5464ec735f3700df669bbd5', 'scope': 'REGISTRY_MIGRATION_A_SNAPSHOTS_ONLY', 'release_authority': 'NOT_GRANTED', 'source_path': 'stocklookup_core/evidence/official_ocr_layout_proof.py', 'archive': 'tests/fixtures/registry_migration_v1/official_ocr_layout_proof.py.txt', 'prior_sha256_lf': 'e0ca67d98028d3bd87af7ac272d6df7ea2d36131f2d4b9ea0e17d6958b533350', 'active_sha256_lf': 'aae4182cc194e494c903585c24dcd218332c9d911ff9994835fb08ac33a62ecc'}}
REGISTRY_CURRENCY_SUCCESSOR = {'contract_version': 'financial_registry_snapshot_source_transition/v1', 'base_commit': '74017553c7a17c33a5464ec735f3700df669bbd5', 'scope': 'REGISTRY_MIGRATION_A_SNAPSHOTS_ONLY', 'release_authority': 'NOT_GRANTED', 'source_path': 'financial_evidence_currency_contract.py', 'prior_sha256_lf': '2e68914bd7d83a235695983e68fe49c1dc54efb4bf67fc80358819361d109838', 'active_sha256_lf': '242c24374d9370ff5232bea291bb9382d7369c846ac35eee770d5584333b9c79'}


def _registry_snapshot_prior_bytes(root: Path, relative: str, active: bytes) -> bytes:
    active = _phase0c_feedback_publication_prior_bytes(root, relative, active)
    active = _phase0b_sparse_iid_prior_bytes(root, relative, active)
    active = _phase0_storage_survival_prior_bytes(root, relative, active)
    if relative not in REGISTRY_SNAPSHOT_TRANSITIONS:
        return active
    expected = REGISTRY_SNAPSHOT_TRANSITIONS[relative]
    spec = _registry_transition_spec(root, REGISTRY_LAYOUT_TRANSITION, "REGISTRY_SNAPSHOT_SOURCE_TRANSITION_")
    active = _d2_admission_enablement_prior_bytes(relative, active, spec)
    successor = spec.pop("daily_gate_transition", None)
    if (type(successor) is not dict
            or set(successor) != set(REGISTRY_LAYOUT_DAILY_GATE_SUCCESSOR) | {"prior_source_lf"}
            or {k: v for k, v in successor.items() if k != "prior_source_lf"} != REGISTRY_LAYOUT_DAILY_GATE_SUCCESSOR):
        raise ValueError("REGISTRY_SNAPSHOT_SOURCE_TRANSITION_SCOPE_INVALID")
    if type(successor["prior_source_lf"]) is not str:
        raise ValueError("REGISTRY_SNAPSHOT_SOURCE_TRANSITION_SCOPE_INVALID")
    prior = successor["prior_source_lf"].encode("utf-8")
    if (hashlib.sha256(prior).hexdigest() != successor["prior_sha256_lf"]
            or hashlib.sha256(active).hexdigest() != successor["active_sha256_lf"]):
        raise ValueError("REGISTRY_SNAPSHOT_SOURCE_TRANSITION_BINDING_INVALID")
    active = prior
    if spec != expected:
        raise ValueError("REGISTRY_SNAPSHOT_SOURCE_TRANSITION_SCOPE_INVALID")
    prior = (root / spec["archive"]).read_bytes().replace(b"\r\n", b"\n")
    if (hashlib.sha256(prior).hexdigest() != spec["prior_sha256_lf"]
            or hashlib.sha256(active).hexdigest() != spec["active_sha256_lf"]):
        raise ValueError("REGISTRY_SNAPSHOT_SOURCE_TRANSITION_BINDING_INVALID")
    return prior


REGISTRY_DAILY_GATE_TRANSITION = "tests/fixtures/registry_migration_v1/run_owner_daily_source_transition_v1.json"
# Exact reviewed successors are bound here independently of the fixture's claims.
REGISTRY_LAYOUT_DAILY_GATE_SUCCESSOR = {'contract_version': 'financial_registry_daily_gate_source_transition/v1', 'base_commit': '19c4846e783559c349715b3a799f47c275e929fb', 'scope': 'REGISTRY_MIGRATION_A_DAILY_GATE_AND_BINDINGS_ONLY', 'release_authority': 'NOT_GRANTED', 'source_path': 'stocklookup_core/evidence/official_ocr_layout_proof.py', 'prior_sha256_lf': 'aae4182cc194e494c903585c24dcd218332c9d911ff9994835fb08ac33a62ecc', 'active_sha256_lf': '83261355404193d7bc3eb20508b9ca85de07874eafe5557bb7a84e5943978035'}
REGISTRY_DAILY_GATE_SUCCESSOR = {'contract_version': 'financial_registry_daily_gate_source_transition/v1', 'base_commit': '19c4846e783559c349715b3a799f47c275e929fb', 'scope': 'REGISTRY_MIGRATION_A_DAILY_GATE_AND_BINDINGS_ONLY', 'release_authority': 'NOT_GRANTED', 'source_path': 'tools/run_owner_daily.py', 'archive': 'tests/fixtures/registry_migration_v1/run_owner_daily.py.txt', 'prior_sha256_lf': '41f688c7294314a87680f89e2c1c29bf67ed9bd57040b2c1c1271782de2739c9', 'active_sha256_lf': '0e712d65704ea2646b9c32968c5cf0a4a1c88f24c2098184d7aa565ded096b8e'}


def _registry_transition_spec(root: Path, relative: str, prefix: str):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError(prefix + "SCOPE_INVALID")
            result[key] = value
        return result
    def invalid_number(value):
        raise ValueError(prefix + "SCOPE_INVALID")
    spec = json.loads((root / relative).read_bytes(), object_pairs_hook=pairs, parse_constant=invalid_number)
    if type(spec) is not dict:
        raise ValueError(prefix + "SCOPE_INVALID")
    return spec


def _registry_daily_gate_prior_bytes(root: Path, relative: str, active: bytes) -> bytes:
    active = _phase0c_feedback_publication_prior_bytes(root, relative, active)
    active = _phase0b_sparse_iid_prior_bytes(root, relative, active)
    active = _phase0_storage_survival_prior_bytes(root, relative, active)
    if relative != "tools/run_owner_daily.py":
        return active
    spec = _registry_transition_spec(root, REGISTRY_DAILY_GATE_TRANSITION, "REGISTRY_DAILY_GATE_SOURCE_TRANSITION_")
    if spec != REGISTRY_DAILY_GATE_SUCCESSOR:
        raise ValueError("REGISTRY_DAILY_GATE_SOURCE_TRANSITION_SCOPE_INVALID")
    prior = (root / spec["archive"]).read_bytes().replace(b"\r\n", b"\n")
    if (hashlib.sha256(prior).hexdigest() != spec["prior_sha256_lf"]
            or hashlib.sha256(active).hexdigest() != spec["active_sha256_lf"]):
        raise ValueError("REGISTRY_DAILY_GATE_SOURCE_TRANSITION_BINDING_INVALID")
    return prior


def historical_bytes(root: Path, relative: str) -> bytes:
    """Verify both sides of an approved boundary before supplying legacy bytes."""
    content = _source_bytes_before_valuation_b_pdf_runtime(root, relative)
    content = _external_research_store_prior_bytes(root, relative, content)
    content = _vowner_d3_wiring_prior_bytes(root, relative, content)
    content = _vietstock_collection_stop_prior_bytes(root, relative, content)
    content = _pe_unblock_provider_ttm_prior_bytes(root, relative, content)
    content = _d3_provider_rights_prior_bytes(root, relative, content)
    content = _dual_reader_ttm_valuation_b_prior_bytes(root, relative, content)
    content = _registry_daily_gate_prior_bytes(root, relative, content)
    content = _registry_snapshot_prior_bytes(root, relative, content)
    if relative == OFFICIAL_SOURCE_REGISTRY_VSDC_FLAG_SOURCE:
        amended = _official_source_registry_reviewed_amendment_bytes(root, content)
        if amended is not None:
            return amended
    if relative == OFFICIAL_FINANCIAL_PERIOD_IDENTITY_SOURCE:
        # This archive is already the protected E6 baseline, before OCR recognition.
        return _official_financial_period_identity_prior_bytes(root, relative, content)
    if relative == OFFICIAL_FINANCIAL_ASSURANCE_EVIDENCE_SOURCE:
        # This archive is already the exact protected E6 assurance baseline.
        return _official_financial_assurance_evidence_prior_bytes(root, relative, content)
    if relative == FINANCIAL_EVIDENCE_CURRENCY_CONTRACT_SOURCE:
        # The archive is the exact E6 baseline; no earlier transition must be peeled.
        return _financial_evidence_currency_contract_prior_bytes(root, relative, content)
    content = _official_source_registry_vsdc_flag_prior_bytes(root, relative, content)
    content = _tplus_retry_integrity_prior_bytes(root, relative, content)
    if relative == TACTICAL_SHADOW_PIPELINE:
        content = _tactical_shadow_prior_bytes(root, relative, content)
    content = _decision_context_prior_bytes(root, relative, content)
    content = _legacy_summary_fingerprint_prior_bytes(root, relative, content)
    content = _ocr_recognition_prior_bytes(root, relative, content)
    if relative == ARCHITECTURE_BASELINE_SOURCE:
        content = _architecture_baseline_prior_bytes(root, content)
    content = _capacity_prior_bytes(root, relative, content)
    content = _storage_prior_bytes(root, relative, content)
    if relative in VALUATION_SOURCES:
        return _valuation_orchestration_prior_bytes(root, relative)
    if relative == THESIS_SOURCE:
        return _thesis_production_prior_bytes(root, relative)
    content = _resident_prior_bytes(root, relative, content)
    content = _financial_research_prior_bytes(root, relative, content)
    if relative != READER:
        return content
    spec = json.loads((root / MANIFEST).read_bytes())
    pins = json.loads((root / "tests/fixtures/e2e3_frozen_sources.json").read_bytes())["source_sha256_lf"]
    archive = (root / ARCHIVE).read_bytes().replace(b"\r\n", b"\n")
    if (spec["contract_version"] != "retention_reader_source_transition/v2" or
        spec["reader_path"] != READER or spec["legacy_archive"] != ARCHIVE or
        hashlib.sha256(archive).hexdigest() != pins[READER] or
        spec["legacy_sha256_lf"] != pins[READER] or
        hashlib.sha256(content).hexdigest() != spec["active_sha256_lf"] or
        spec["reader_version"] != "prospective_t0_origination_lineage/v2"):
        raise ValueError("RETENTION_READER_VERSION_BOUNDARY_INVALID")
    return archive


def legacy_source_identity(root: Path, *, version: str) -> dict:
    """Recompute the original closed hash domain; never return a historical constant."""
    if version not in {"v1", "v2"}:
        raise ValueError("E4_SOURCE_VERSION_UNSUPPORTED")
    digest = hashlib.sha256(b"e4_infrastructure_source/v2\0" if version == "v2" else b"")
    sources = list(e4.V1_SOURCES)
    if version == "v2":
        sources.extend((p, p) for p in e4.V2_SOURCES)
    for label, relative in sources:
        digest.update(label.encode() + b"\0" + hashlib.sha256(historical_bytes(root, relative)).digest())
    return {"source_version": version, "code_digest": digest.hexdigest(), "verification_scope": "HISTORICAL_SOURCE_ONLY"}


def active_valuation_orchestration_identity(root: Path) -> dict:
    """Attest the live orchestration sources without adopting their historical digest."""
    spec = json.loads((root / VALUATION_MANIFEST).read_bytes())
    execution = e4.source_identity(root, version="v1")
    execution_paths = {row["path"] for row in execution["sources"].values()}
    if set(VALUATION_SOURCES) & execution_paths:
        raise ValueError("VALUATION_SOURCE_EXECUTION_DOMAIN_INVALID")
    rows = {}
    for relative in VALUATION_SOURCES:
        historical = historical_bytes(root, relative)
        active = _iid_runtime_prior_bytes(
            root, relative, _resident_prior_bytes(root, relative, _source_bytes_before_valuation_b_pdf_runtime(root, relative)))
        historical_sha = hashlib.sha256(historical).hexdigest()
        active_sha = hashlib.sha256(active).hexdigest()
        declared = spec["sources"][relative]
        if (historical_sha != declared["prior_sha256_lf"] or active_sha != declared["active_sha256_lf"]
                or active_sha == historical_sha):
            raise ValueError("VALUATION_SOURCE_TRANSITION_BINDING_INVALID")
        rows[relative] = {"historical_sha256_lf": historical_sha, "active_sha256_lf": active_sha}
    return {
        "contract_version": VALUATION_CONTRACT,
        "base_commit": VALUATION_BASE,
        "sources": rows,
        "execution_code_digest": execution["code_digest"],
        "execution_source_version": execution["source_version"],
        "historical_receipt_adoption": False,
        "cache_policy": "EXACT_ACTIVE_BYTES_REQUIRED_NO_HISTORICAL_RECEIPT_ADOPTION",
        "release_authority": "NOT_GRANTED",
    }


def active_thesis_evidence_identity(root: Path) -> dict:
    """Attest the live Thesis source without adopting its historical or mixed digest."""
    spec = json.loads((root / THESIS_MANIFEST).read_bytes())
    historical_file = historical_bytes(root, THESIS_SOURCE)
    live_file = _live_source_bytes(root, THESIS_SOURCE).replace(b"\r\n", b"\n")
    active_file = _thesis_root_prior_bytes(root, live_file)
    historical_sha = hashlib.sha256(historical_file).hexdigest()
    active_sha = hashlib.sha256(active_file).hexdigest()
    if (historical_sha != spec["prior_sha256_lf"] or active_sha != spec["active_sha256_lf"]
            or active_sha == historical_sha):
        raise ValueError("THESIS_SOURCE_TRANSITION_BINDING_INVALID")
    execution = e4.source_identity(root, version="v2")
    historical = legacy_source_identity(root, version="v2")
    if THESIS_SOURCE not in {row["path"] for row in execution["sources"].values()}:
        raise ValueError("THESIS_SOURCE_EXECUTION_DOMAIN_INVALID")
    if historical["code_digest"] != spec["historical_e4_v2_digest"]:
        raise ValueError("THESIS_SOURCE_HISTORICAL_DIGEST_MISMATCH")
    expected_execution = spec["active_e4_v2_digest"]
    successor = _tplus_resume_spec(root)
    if successor is not None:
        if successor["previous_e4_v2_digest"] != expected_execution:
            raise ValueError("THESIS_SOURCE_ACTIVE_DIGEST_MISMATCH")
        expected_execution = successor["active_e4_v2_digest"]
    daily = _tplus_daily_spec(root)
    if daily is not None:
        if daily["previous_e4_v2_digest"] != expected_execution:
            raise ValueError("THESIS_SOURCE_ACTIVE_DIGEST_MISMATCH")
        expected_execution = daily["active_e4_v2_digest"]
    resident = _resident_spec(root)
    if resident is not None:
        if resident["previous_e4_v2_digest"] != expected_execution:
            raise ValueError("THESIS_SOURCE_ACTIVE_DIGEST_MISMATCH")
        expected_execution = resident["active_e4_v2_digest"]
    brief_inputs = _brief_input_spec(root)
    if brief_inputs is not None:
        if brief_inputs["previous_e4_v2_digest"] != expected_execution:
            raise ValueError("THESIS_SOURCE_ACTIVE_DIGEST_MISMATCH")
        expected_execution = brief_inputs["active_e4_v2_digest"]
    evaluated_input = _evaluated_input_spec(root)
    if evaluated_input is not None:
        if evaluated_input["previous_e4_v2_digest"] != expected_execution:
            raise ValueError("THESIS_SOURCE_ACTIVE_DIGEST_MISMATCH")
        expected_execution = evaluated_input["active_e4_v2_digest"]
    post_producer = _post_producer_spec(root)
    if post_producer is not None:
        if post_producer["previous_e4_v2_digest"] != expected_execution:
            raise ValueError("THESIS_SOURCE_ACTIVE_DIGEST_MISMATCH")
        expected_execution = post_producer["active_e4_v2_digest"]
    streaming_bytes = _live_source_bytes(root, TPLUS_RESUME_SOURCE).replace(b"\r\n", b"\n")
    if (root / TPLUS_M1B_MANIFEST).is_file():
        streaming_bytes = _tplus_m1b_prior_bytes(root, TPLUS_RESUME_SOURCE, streaming_bytes)
    if (root / TPLUS_INCREMENTAL_MANIFEST).is_file():
        streaming_bytes = _tplus_incremental_cost_prior_bytes(root, TPLUS_RESUME_SOURCE, streaming_bytes)
    if (root / TPLUS_REAL_CORPUS_MANIFEST).is_file():
        real_corpus = json.loads((root / TPLUS_REAL_CORPUS_MANIFEST).read_bytes())
        _tplus_real_corpus_prior_bytes(root, TPLUS_RESUME_SOURCE, streaming_bytes)
        if real_corpus["previous_e4_v2_digest"] != expected_execution:
            raise ValueError("THESIS_SOURCE_ACTIVE_DIGEST_MISMATCH")
        expected_execution = real_corpus["active_e4_v2_digest"]
    if (root / TPLUS_INCREMENTAL_MANIFEST).is_file():
        incremental = json.loads((root / TPLUS_INCREMENTAL_MANIFEST).read_bytes())
        if incremental["previous_e4_v2_digest"] != expected_execution:
            raise ValueError("THESIS_SOURCE_ACTIVE_DIGEST_MISMATCH")
        expected_execution = incremental["active_e4_v2_digest"]
    if (root / TPLUS_M1B_MANIFEST).is_file():
        m1b = json.loads((root / TPLUS_M1B_MANIFEST).read_bytes())
        if m1b["previous_e4_v2_digest"] != expected_execution:
            raise ValueError("THESIS_SOURCE_ACTIVE_DIGEST_MISMATCH")
        expected_execution = m1b["active_e4_v2_digest"]
    thesis_root = _thesis_root_spec(root)
    if thesis_root is not None:
        if thesis_root["previous_e4_v2_digest"] != expected_execution:
            raise ValueError("THESIS_SOURCE_ACTIVE_DIGEST_MISMATCH")
        expected_execution = thesis_root["active_e4_v2_digest"]
    summary_manifest = root / LEGACY_SUMMARY_MANIFEST
    if summary_manifest.is_file():
        live_feedback = _live_source_bytes(root, LEGACY_SUMMARY_SOURCE).replace(b"\r\n", b"\n")
        _legacy_summary_fingerprint_prior_bytes(root, LEGACY_SUMMARY_SOURCE, live_feedback)
        summary_fp = json.loads(summary_manifest.read_bytes())
        if summary_fp["previous_e4_v2_digest"] != expected_execution:
            raise ValueError("THESIS_SOURCE_ACTIVE_DIGEST_MISMATCH")
        expected_execution = summary_fp["active_e4_v2_digest"]
    context_manifest = root / DECISION_CONTEXT_MANIFEST
    if context_manifest.is_file():
        live_brief = _live_source_bytes(root, DECISION_CONTEXT_SOURCE).replace(b"\r\n", b"\n")
        _decision_context_prior_bytes(root, DECISION_CONTEXT_SOURCE, live_brief)
        context = json.loads(context_manifest.read_bytes())
        if context["previous_e4_v2_digest"] != expected_execution:
            raise ValueError("THESIS_SOURCE_ACTIVE_DIGEST_MISMATCH")
        expected_execution = context["active_e4_v2_digest"]
    feedback_io_manifest = root / TPLUS_FEEDBACK_IO_MANIFEST
    if feedback_io_manifest.is_file():
        feedback_io = json.loads(feedback_io_manifest.read_bytes())
        if feedback_io["previous_e4_v2_digest"] != expected_execution:
            raise ValueError("THESIS_SOURCE_ACTIVE_DIGEST_MISMATCH")
        expected_execution = feedback_io["active_e4_v2_digest"]
    retry_manifest = root / TPLUS_RETRY_INTEGRITY_MANIFEST
    if retry_manifest.is_file():
        for relative in TPLUS_RETRY_INTEGRITY_SOURCES:
            live = _source_bytes_before_valuation_b_pdf_runtime(root, relative)
            live = _dual_reader_ttm_valuation_b_prior_bytes(root, relative, live)
            live = _tplus_taxonomy_direction_prior_bytes(root, relative, live)
            live = _valuation_truthfulness_prior_bytes(root, relative, live)
            row = json.loads(retry_manifest.read_bytes())["sources"][relative]
            if hashlib.sha256(live).hexdigest() != row["active_sha256_lf"]:
                raise ValueError("TPLUS_RETRY_INTEGRITY_SOURCE_TRANSITION_BINDING_INVALID")
            _tplus_retry_integrity_prior_bytes(root, relative, live)
        retry = json.loads(retry_manifest.read_bytes())
        if retry["previous_e4_v2_digest"] != expected_execution:
            raise ValueError("THESIS_SOURCE_ACTIVE_DIGEST_MISMATCH")
        expected_execution = retry["active_e4_v2_digest"]
    truthfulness_manifest = root / VALUATION_TRUTHFULNESS_MANIFEST
    if truthfulness_manifest.is_file():
        truthfulness = json.loads(truthfulness_manifest.read_bytes())
        for relative in VALUATION_TRUTHFULNESS_SOURCES:
            live = _source_bytes_before_earnings_quality(root, relative)
            live = _dual_reader_ttm_valuation_b_prior_bytes(root, relative, live)
            live = _parent_pe_prior_bytes(root, relative, live)
            if hashlib.sha256(live).hexdigest() != truthfulness["sources"][relative]["active_sha256_lf"]:
                raise ValueError("VALUATION_TRUTHFULNESS_SOURCE_TRANSITION_BINDING_INVALID")
            _valuation_truthfulness_prior_bytes(root, relative, live)
        if truthfulness["previous_e4_v2_digest"] != expected_execution:
            raise ValueError("THESIS_SOURCE_ACTIVE_DIGEST_MISMATCH")
        expected_execution = truthfulness["active_e4_v2_digest"]
    direction_manifest = root / TPLUS_TAXONOMY_DIRECTION_MANIFEST
    if direction_manifest.is_file():
        direction = json.loads(direction_manifest.read_bytes())
        for relative in TPLUS_TAXONOMY_DIRECTION_SOURCES:
            live = _source_bytes_before_earnings_quality(root, relative)
            live = _dual_reader_ttm_valuation_b_prior_bytes(root, relative, live)
            if hashlib.sha256(live).hexdigest() != direction["sources"][relative]["active_sha256_lf"]:
                raise ValueError("TPLUS_TAXONOMY_DIRECTION_SOURCE_TRANSITION_BINDING_INVALID")
            _tplus_taxonomy_direction_prior_bytes(root, relative, live)
        if direction["previous_e4_v2_digest"] != expected_execution:
            raise ValueError("THESIS_SOURCE_ACTIVE_DIGEST_MISMATCH")
        expected_execution = direction["active_e4_v2_digest"]
    parent_pe_manifest = root / PARENT_PE_MANIFEST
    if parent_pe_manifest.is_file():
        parent_pe = json.loads(parent_pe_manifest.read_bytes())
        for relative in PARENT_PE_SOURCES:
            live = _source_bytes_before_earnings_quality(root, relative)
            live = _dual_reader_ttm_valuation_b_prior_bytes(root, relative, live)
            live = _vsdc_valuation_parent_pe_successor_prior_bytes(root, relative, live)
            if hashlib.sha256(live).hexdigest() != parent_pe["sources"][relative]["active_sha256_lf"]:
                raise ValueError("PARENT_PE_SOURCE_TRANSITION_BINDING_INVALID")
            _parent_pe_prior_bytes(root, relative, live)
        if parent_pe["previous_e4_v2_digest"] != expected_execution:
            raise ValueError("THESIS_SOURCE_ACTIVE_DIGEST_MISMATCH")
        expected_execution = parent_pe["active_e4_v2_digest"]
    d3_rights = _d3_provider_rights_spec(root)
    if d3_rights is not None:
        for relative in D3_PROVIDER_RIGHTS_SOURCES:
            live = _source_bytes_before_valuation_b_pdf_runtime(root, relative)
            live = _external_research_store_prior_bytes(root, relative, live)
            live = _vowner_d3_wiring_prior_bytes(root, relative, live)
            live = _vietstock_collection_stop_prior_bytes(root, relative, live)
            live = _pe_unblock_provider_ttm_prior_bytes(root, relative, live)
            if hashlib.sha256(live).hexdigest() != d3_rights["sources"][relative]["active_sha256_lf"]:
                raise ValueError("D3_PROVIDER_RIGHTS_SOURCE_TRANSITION_BINDING_INVALID")
            _d3_provider_rights_prior_bytes(root, relative, live)
        if d3_rights["previous_e4_v2_digest"] != expected_execution:
            raise ValueError("THESIS_SOURCE_ACTIVE_DIGEST_MISMATCH")
        expected_execution = d3_rights["active_e4_v2_digest"]
    pe = _pe_unblock_provider_ttm_spec(root)
    if pe is not None:
        for relative in PE_UNBLOCK_PROVIDER_TTM_SOURCES:
            live = _source_bytes_before_valuation_b_pdf_runtime(root, relative)
            live = _external_research_store_prior_bytes(root, relative, live)
            live = _vowner_d3_wiring_prior_bytes(root, relative, live)
            live = _vietstock_collection_stop_prior_bytes(root, relative, live)
            if hashlib.sha256(live).hexdigest() != pe["sources"][relative]["active_sha256_lf"]:
                raise ValueError("PE_UNBLOCK_PROVIDER_TTM_SOURCE_TRANSITION_BINDING_INVALID")
            _pe_unblock_provider_ttm_prior_bytes(root, relative, live)
        if pe["previous_e4_v2_digest"] != expected_execution:
            raise ValueError("THESIS_SOURCE_ACTIVE_DIGEST_MISMATCH")
        expected_execution = pe["active_e4_v2_digest"]
    vietstock = _vietstock_collection_stop_spec(root)
    if vietstock is not None:
        for relative in VIETSTOCK_COLLECTION_STOP_SOURCES:
            live = _source_bytes_before_valuation_b_pdf_runtime(root, relative)
            live = _external_research_store_prior_bytes(root, relative, live)
            live = _vowner_d3_wiring_prior_bytes(root, relative, live)
            if hashlib.sha256(live).hexdigest() != vietstock["sources"][relative]["active_sha256_lf"]:
                raise ValueError("VIETSTOCK_COLLECTION_STOP_SOURCE_TRANSITION_BINDING_INVALID")
            _vietstock_collection_stop_prior_bytes(root, relative, live)
        if vietstock["previous_e4_v2_digest"] != expected_execution:
            raise ValueError("THESIS_SOURCE_ACTIVE_DIGEST_MISMATCH")
        expected_execution = vietstock["active_e4_v2_digest"]
    owner = _vowner_d3_wiring_spec(root)
    if owner is not None:
        for relative in VOWNER_D3_WIRING_SOURCES:
            live = _source_bytes_before_valuation_b_pdf_runtime(root, relative)
            live = _external_research_store_prior_bytes(root, relative, live)
            if hashlib.sha256(live).hexdigest() != owner["sources"][relative]["active_sha256_lf"]:
                raise ValueError("VOWNER_D3_WIRING_SOURCE_TRANSITION_BINDING_INVALID")
            _vowner_d3_wiring_prior_bytes(root, relative, live)
        if owner["previous_e4_v2_digest"] != expected_execution:
            raise ValueError("THESIS_SOURCE_ACTIVE_DIGEST_MISMATCH")
        expected_execution = owner["active_e4_v2_digest"]
    external = _external_research_store_spec(root)
    if external is not None:
        for relative in EXTERNAL_RESEARCH_STORE_SOURCES:
            live = _source_bytes_before_valuation_b_pdf_runtime(root, relative)
            if hashlib.sha256(live).hexdigest() != external["sources"][relative]["active_sha256_lf"]:
                raise ValueError("EXTERNAL_RESEARCH_STORE_SOURCE_TRANSITION_BINDING_INVALID")
            _external_research_store_prior_bytes(root, relative, live)
        if external["previous_e4_v2_digest"] != expected_execution:
            raise ValueError("THESIS_SOURCE_ACTIVE_DIGEST_MISMATCH")
        expected_execution = external["active_e4_v2_digest"]
    pdf_runtime = _valuation_b_pdf_runtime_spec(root)
    if pdf_runtime is not None:
        for relative in VALUATION_B_PDF_RUNTIME_SOURCES:
            raw_live = _source_bytes_before_earnings_quality(root, relative)
            live = _daily_resource_recovery_prior_bytes(root, relative, raw_live)
            if hashlib.sha256(live).hexdigest() != pdf_runtime["sources"][relative]["active_sha256_lf"]:
                raise ValueError("VALUATION_B_PDF_RUNTIME_SOURCE_TRANSITION_BINDING_INVALID")
            _valuation_b_pdf_runtime_prior_bytes(root, relative, raw_live)
        if pdf_runtime["previous_e4_v2_digest"] != expected_execution:
            raise ValueError("THESIS_SOURCE_ACTIVE_DIGEST_MISMATCH")
        expected_execution = pdf_runtime["active_e4_v2_digest"]
    earnings_quality = _earnings_quality_spec(root)
    if earnings_quality is not None:
        for relative in EARNINGS_QUALITY_SOURCES:
            live = _p0_handoff_capacity_prior_bytes(root, relative, _live_source_bytes(root, relative).replace(b"\r\n", b"\n"))
            if hashlib.sha256(live).hexdigest() != earnings_quality["sources"][relative]["active_sha256_lf"]:
                raise ValueError("EARNINGS_QUALITY_SOURCE_TRANSITION_BINDING_INVALID")
            _earnings_quality_prior_bytes(root, relative, live)
        if earnings_quality["previous_e4_v2_digest"] != expected_execution:
            raise ValueError("THESIS_SOURCE_ACTIVE_DIGEST_MISMATCH")
        expected_execution = earnings_quality["active_e4_v2_digest"]
    p0_handoff = _p0_handoff_capacity_spec(root)
    if p0_handoff is not None:
        for relative in P0_HANDOFF_CAPACITY_SOURCES:
            live = _phase0_storage_survival_prior_bytes(
                root, relative, _live_source_bytes(root, relative).replace(b"\r\n", b"\n"))
            if hashlib.sha256(live).hexdigest() != p0_handoff["sources"][relative]["active_sha256_lf"]:
                raise ValueError("P0_HANDOFF_CAPACITY_SOURCE_TRANSITION_BINDING_INVALID")
            _p0_handoff_capacity_prior_bytes(root, relative, live)
        if p0_handoff["previous_e4_v2_digest"] != expected_execution:
            raise ValueError("THESIS_SOURCE_ACTIVE_DIGEST_MISMATCH")
        expected_execution = p0_handoff["active_e4_v2_digest"]
    phase0_storage = _phase0_storage_survival_spec(root)
    if phase0_storage is not None:
        for relative in PHASE0_STORAGE_SURVIVAL_SOURCES:
            live = _phase0b_sparse_iid_prior_bytes(root, relative, _live_source_bytes(root, relative).replace(b"\r\n", b"\n"))
            if hashlib.sha256(live).hexdigest() != phase0_storage["sources"][relative]["active_sha256_lf"]:
                raise ValueError("PHASE0_STORAGE_SURVIVAL_SOURCE_TRANSITION_BINDING_INVALID")
            _phase0_storage_survival_prior_bytes(root, relative, live)
        if phase0_storage["previous_e4_v2_digest"] != expected_execution:
            raise ValueError("THESIS_SOURCE_ACTIVE_DIGEST_MISMATCH")
        expected_execution = phase0_storage["active_e4_v2_digest"]
    sparse = _phase0b_sparse_iid_spec(root)
    if sparse is not None:
        for relative in PHASE0B_SPARSE_IID_SOURCES:
            live = _phase0c_feedback_publication_prior_bytes(
                root, relative, _live_source_bytes(root, relative).replace(b"\r\n", b"\n"))
            if hashlib.sha256(live).hexdigest() != sparse["sources"][relative]["active_sha256_lf"]:
                raise ValueError("PHASE0B_SPARSE_IID_SOURCE_TRANSITION_BINDING_INVALID")
            _phase0b_sparse_iid_prior_bytes(root, relative, live)
        if sparse["previous_e4_v2_digest"] != expected_execution:
            raise ValueError("THESIS_SOURCE_ACTIVE_DIGEST_MISMATCH")
        expected_execution = sparse["active_e4_v2_digest"]
    feedback_publication = _phase0c_feedback_publication_spec(root)
    if feedback_publication is not None:
        for relative in PHASE0C_FEEDBACK_PUBLICATION_SOURCES:
            live = peel_standard_source(
                root, relative, _live_source_bytes(root, relative).replace(b"\r\n", b"\n"))
            if hashlib.sha256(live).hexdigest() != feedback_publication["sources"][relative]["active_sha256_lf"]:
                raise ValueError("PHASE0C_FEEDBACK_PUBLICATION_SOURCE_TRANSITION_BINDING_INVALID")
            _phase0c_feedback_publication_prior_bytes(root, relative, live)
        if feedback_publication["previous_e4_v2_digest"] != expected_execution:
            raise ValueError("THESIS_SOURCE_ACTIVE_DIGEST_MISMATCH")
        expected_execution = feedback_publication["active_e4_v2_digest"]
    structure_setup = _l8_structure_setup_spec(root)
    if structure_setup is not None:
        prior_sources = {}
        for relative in L8_STRUCTURE_SETUP_SOURCES:
            live = _lean_daily_prior_bytes(root, relative, _e4_tail_source_bytes(root, relative).replace(b"\r\n", b"\n"))
            row = structure_setup["sources"][relative]
            prior = _l8_structure_setup_prior_bytes(root, relative, live)
            if (hashlib.sha256(live).hexdigest() != row["active_sha256_lf"]
                    or hashlib.sha256(prior).hexdigest() != row["prior_sha256_lf"]):
                raise ValueError("L8_STRUCTURE_SETUP_SOURCE_TRANSITION_BINDING_INVALID")
            prior_sources[relative] = prior
        predecessor = hashlib.sha256(b"e4_infrastructure_source/v2\0")
        for label, relative in list(e4.V1_SOURCES) + [(p, p) for p in e4.V2_SOURCES]:
            payload = prior_sources.get(relative)
            if payload is None:
                payload = _lean_daily_prior_bytes(root, relative, _e4_tail_source_bytes(root, relative).replace(b"\r\n", b"\n"))
            predecessor.update(label.encode() + b"\0" + hashlib.sha256(payload).digest())
        if (structure_setup["previous_e4_v2_digest"] != expected_execution
                or predecessor.hexdigest() != expected_execution
                or _lean_daily_predecessor_digest(root, "v1") != structure_setup["unchanged_e4_v1_digest"]):
            raise ValueError("L8_STRUCTURE_SETUP_SOURCE_PREDECESSOR_DIGEST_MISMATCH")
        previous = {**execution, "code_digest": expected_execution, "input_digest": "same-input"}
        current = {**execution, "input_digest": "same-input"}
        if (e4.candidate_reuse_eligible(previous, current, input_digest="same-input")
                or e4.candidate_reuse_eligible(current, previous, input_digest="same-input")):
            raise ValueError("L8_STRUCTURE_SETUP_CROSS_VERSION_RECEIPT_ADOPTED")
        expected_execution = structure_setup["active_e4_v2_digest"]
    lean_daily = _lean_daily_spec(root)
    if lean_daily is not None:
        _verify_lean_daily_live_sources(root, lean_daily)
        if (lean_daily["previous_e4_v2_digest"] != expected_execution
                or _lean_daily_predecessor_digest(root, "v2") != expected_execution
                or _lean_daily_predecessor_digest(root, "v1") != lean_daily["previous_e4_v1_digest"]
                or _e4_tail_digest(root, "v1") != lean_daily["active_e4_v1_digest"]):
            raise ValueError("LEAN_DAILY_SOURCE_PREDECESSOR_DIGEST_MISMATCH")
        expected_execution = lean_daily["active_e4_v2_digest"]
    # Later standard source successors may change E4 inputs; each change is bound to the
    # successor's archived prior bytes, so the peeled tail digest must still be the chain head.
    if (_e4_tail_digest(root, "v2") != expected_execution
            or execution["code_digest"] == historical["code_digest"]):
        raise ValueError("THESIS_SOURCE_ACTIVE_DIGEST_MISMATCH")
    if spec["rejected_mixed_digest"] in {execution["code_digest"], historical["code_digest"]}:
        raise ValueError("THESIS_SOURCE_MIXED_DIGEST_REJECTED")
    historical_receipt = {
        "source_version": "v2", "contract_version": "e4_infrastructure_source/v2",
        "code_digest": historical["code_digest"], "input_digest": "historical-receipt",
    }
    mixed_receipt = {**historical_receipt, "code_digest": spec["rejected_mixed_digest"]}
    if (e4.candidate_reuse_eligible(historical_receipt, execution, input_digest="historical-receipt")
            or e4.candidate_reuse_eligible(mixed_receipt, execution, input_digest="historical-receipt")):
        raise ValueError("THESIS_SOURCE_HISTORICAL_RECEIPT_ADOPTED")
    return {
        "contract_version": THESIS_CONTRACT,
        "base_commit": THESIS_BASE,
        "source_path": THESIS_SOURCE,
        "historical_sha256_lf": historical_sha,
        "active_sha256_lf": active_sha,
        "historical_e4_v2_digest": historical["code_digest"],
        "active_e4_v2_digest": execution["code_digest"],
        "historical_receipt_adoption": False,
        "cache_policy": "EXACT_ACTIVE_BYTES_REQUIRED_NO_HISTORICAL_RECEIPT_ADOPTION",
        "release_authority": "NOT_GRANTED",
    }


def active_reader_identity(root: Path) -> dict:
    historical_bytes(root, READER)
    spec = json.loads((root / MANIFEST).read_bytes())
    active = e4.source_identity(root, version="v1")
    return {"reader_version": spec["reader_version"], "execution_code_digest": active["code_digest"],
            "source_version": "retention_reader_source/v2", "legacy_receipt_adoption": False,
            "cache_policy": "EXACT_EXECUTION_AND_VERIFIER_DIGEST_REQUIRED_NO_CROSS_VERSION_ADOPTION"}


def layout_transition_identity(root: Path) -> dict:
    """Bind the layout import-retarget transition to archived base bytes and the live files.

    The archived base bytes reproduce the digest each governing manifest declared before
    this transition; the governing manifest now declares the live digest; the original
    E2/E3 pin is still reproduced only through ``historical_bytes``. Nothing is adopted
    across versions, and every file is hashed on every call.
    """
    spec = json.loads((root / LAYOUT_MANIFEST).read_bytes())
    if (spec.get("contract_version") != LAYOUT_CONTRACT or spec.get("base_commit") != LAYOUT_BASE
            or spec.get("exception_scope") != LAYOUT_SCOPE or spec.get("release_authority") != "NOT_GRANTED"
            or not isinstance(spec.get("sources"), dict) or list(spec["sources"]) != list(LAYOUT_SOURCES)):
        raise ValueError("LAYOUT_SOURCE_TRANSITION_SCOPE_INVALID")
    pins = json.loads((root / "tests/fixtures/e2e3_frozen_sources.json").read_bytes())["source_sha256_lf"]
    rows = {}
    for relative, governing in LAYOUT_SOURCES.items():
        row = spec["sources"][relative]
        expected_archive = "tests/fixtures/repository_layout_v1_sources/" + relative + ".txt"
        if not isinstance(row, dict) or row.get("archive") != expected_archive or row.get("governing_manifest") != governing:
            raise ValueError("LAYOUT_SOURCE_ARCHIVE_PATH_INVALID")
        prior_sha = hashlib.sha256((root / expected_archive).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
        live = _live_source_bytes(root, relative).replace(b"\r\n", b"\n")
        prior_live = _valuation_b_pdf_runtime_prior_bytes(
            root, relative, _p0_handoff_capacity_prior_bytes(root, relative, live),
        )
        active_sha = hashlib.sha256(_capacity_prior_bytes(root, relative, _resident_prior_bytes(root, relative, prior_live))).hexdigest()
        declared = json.loads((root / governing).read_bytes())["sources"][relative]["active_sha256_lf"]
        if (row.get("prior_sha256_lf") != prior_sha or row.get("active_sha256_lf") != active_sha
                or prior_sha == active_sha or declared != active_sha
                or row.get("historical_pin_sha256_lf") != pins[relative]
                or hashlib.sha256(historical_bytes(root, relative)).hexdigest() != pins[relative]):
            raise ValueError("LAYOUT_SOURCE_TRANSITION_BINDING_INVALID")
        rows[relative] = {"historical_pin_sha256_lf": pins[relative], "prior_sha256_lf": prior_sha,
                          "active_sha256_lf": hashlib.sha256(live).hexdigest()}
    return {
        "contract_version": LAYOUT_CONTRACT,
        "base_commit": LAYOUT_BASE,
        "sources": rows,
        "historical_receipt_adoption": False,
        "cache_policy": "EXACT_ACTIVE_BYTES_REQUIRED_NO_HISTORICAL_RECEIPT_ADOPTION",
        "release_authority": "NOT_GRANTED",
    }


def layout_source_receipt_admissible(root: Path, relative: str, receipt_sha256_lf: str) -> bool:
    """A source receipt proves only the exact live bytes; base and original digests never qualify."""
    return receipt_sha256_lf == layout_transition_identity(root)["sources"][relative]["active_sha256_lf"]
