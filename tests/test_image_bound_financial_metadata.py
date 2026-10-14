"""Synthetic candidate review fixtures are NOT real independent attestations."""
from copy import deepcopy
import json
from pathlib import Path

import pytest

from tools import replay_image_bound_financial_metadata as route


def fixture():
    period = "Interim consolidated financial statements for six months ended 30 June 2026"
    unit = "Unit: million VND"
    rows = [
        ("issuer", "TEST COMPANY", "TEST COMPANY", 1, [0, 0, 100, 20]),
        ("reporting_period", "2026-H1", period, 1, [0, 30, 200, 80]),
        ("periodicity", "interim", period, 1, [0, 30, 200, 80]),
        ("statement_scope", "consolidated", "Consolidated financial statements", 2, [0, 0, 200, 20]),
        ("currency", "VND", unit, 2, [0, 30, 100, 50]),
        ("unit_scale", 1000000, unit, 2, [0, 30, 100, 50]),
        ("audit_or_review_status", "reviewed", "Bao cao soat xet consolidated 2410", 3, [0, 0, 200, 100]),
    ]
    source = {"ticker": "TEST", "document_id": "synthetic", "source_id": "test",
              "canonical_url": "https://example.test/original.pdf", "observed_at": "2026-09-29T10:00:00Z",
              "knowledge_available_at": "2026-09-29T10:00:00Z", "published_at": None, "sha256": "a" * 64}
    request = {"contract_version": route.CONTRACT, "intended_use": "OFFLINE_CANDIDATE_REVIEW_ONLY",
               "document_sha256": source["sha256"], "issuer_legal_name": "TEST COMPANY", "transcribed_by": "synthetic-author",
               "source": {**{k: source[k] for k in ("ticker", "document_id", "source_id", "observed_at", "knowledge_available_at", "published_at")},
                          "source_locator": source["canonical_url"], "cutoff": "2026-10-14T15:00:00+07:00"},
               "claims": [{"field": field, "value": value, "literal_text": literal, "page": page, "region": box} for field, value, literal, page, box in rows]}
    replay = {"document_sha256": "a" * 64, "profile": {"synthetic": True}, "claims": [
        {"field": c["field"], "page": c["page"], "region": c["region"], "observed_text": c["literal_text"],
         "page_identity": {"rendered_image_sha256": "b" * 64}, "region_sha256": "c" * 64, "raw_tsv_sha256": "d" * 64} for c in request["claims"]]}
    return request, replay, source


def result(request=None, first=None, second=None, source=None, **kwargs):
    r, replay, record = fixture()
    return route.evaluate_candidate(request or r, first or replay, second or deepcopy(first or replay), source or record,
                                    source_admitted=kwargs.pop("source_admitted", True), **kwargs)


def attested():
    request, replay, source = fixture()
    identity = result()["proof_identity"]
    review = {"reviewer_id": "synthetic-independent-reviewer", "method": "ORIGINAL_PDF_REGION_VISUAL_REVIEW",
              "proof_identity": identity, "claims": deepcopy(request["claims"]),
              "review_evidence_locator": "test-owned://review-image", "reviewed_at": "2026-10-15T00:00:00Z"}
    approval = {"attestation_sha256": route.digest(review), "reviewer_id": review["reviewer_id"],
                "approval_record": "SYNTHETIC_TEST_ONLY_NOT_OWNER_APPROVAL"}
    return request, replay, source, review, approval


def test_reproducible_ocr_without_review_is_pending_never_independent_confirmation():
    actual = result()
    assert actual["status"] == "REVIEW_PENDING"
    assert actual["pending"] == ["INDEPENDENT_VISUAL_ATTESTATION_REQUIRED"]
    assert actual["canonical_admission_allowed"] is False and actual["asset_admission_eligible"] is False
    assert actual["source_kind"] == "RENDERED_IMAGE_DERIVED_OCR_NOT_NATIVE_TEXT"


def test_bound_synthetic_independent_review_only_completes_candidate_not_financial_admission():
    _, _, _, review, approval = attested()
    actual = result(attestation=review, review_approval=approval)
    assert actual["status"] == "CANDIDATE_REPLAY_CONFIRMED"
    assert actual["financial_facts_published"] == actual["roa_published"] == 0
    assert actual["authority_effect"] == "NONE" and actual["canonical_admission_allowed"] is False


@pytest.mark.parametrize("mutation,code", [
    ("document", "REPLAY_DOCUMENT_MISMATCH"),
    ("page", "PAGE_REGION_IDENTITY_MISMATCH"),
    ("region", "PAGE_REGION_IDENTITY_MISMATCH"),
    ("page_hash", "PAGE_REGION_IDENTITY_MISMATCH"),
    ("image_hash", "PAGE_REGION_IDENTITY_MISMATCH"),
    ("text", "OCR_LITERAL_DISAGREEMENT"),
])
def test_wrong_document_page_region_or_ocr_is_blocked(mutation, code):
    request, replay, source = fixture()
    if mutation == "document": replay["document_sha256"] = "e" * 64
    elif mutation == "page": replay["claims"][0]["page"] = 4
    elif mutation == "region": replay["claims"][0]["region"] = [0, 1, 100, 20]
    elif mutation == "page_hash": replay["claims"][0]["page_identity"]["rendered_image_sha256"] = "invalid"
    elif mutation == "image_hash": replay["claims"][0]["region_sha256"] = "invalid"
    else: replay["claims"][0]["observed_text"] = "OTHER COMPANY"
    actual = result(first=replay)
    assert actual["status"] == "EVIDENCE_BLOCKED" and any(code in c for c in actual["blockers"])


def test_second_replay_disagreement_cannot_choose_a_winner():
    request, replay, source = fixture(); other = deepcopy(replay)
    other["claims"][0]["observed_text"] = "DIFFERENT"
    assert "INDEPENDENT_REPLAY_DISAGREEMENT" in result(second=other)["blockers"]


@pytest.mark.parametrize("part", ["page", "region", "engine"])
def test_valid_but_different_image_or_profile_digest_fails_replay(part):
    _, replay, _ = fixture(); other = deepcopy(replay)
    if part == "page": other["claims"][0]["page_identity"]["rendered_image_sha256"] = "f" * 64
    elif part == "region": other["claims"][0]["region_sha256"] = "f" * 64
    else: other["profile"]["engine_sha256"] = "f" * 64
    assert "INDEPENDENT_REPLAY_DISAGREEMENT" in result(second=other)["blockers"]


def test_parent_and_consolidated_lines_cannot_be_selected_as_one_scope():
    _, replay, _ = fixture()
    next(c for c in replay["claims"] if c["field"] == "statement_scope")["observed_text"] += "\nStandalone financial statements"
    assert "AMBIGUOUS_STATEMENT_SCOPE" in result(first=replay)["blockers"]


@pytest.mark.parametrize("field,value", [("reporting_period", "2025"), ("periodicity", "annual"),
    ("statement_scope", "standalone"), ("currency", "USD"), ("unit_scale", 1), ("audit_or_review_status", "audited"),
    ("issuer", "OTHER COMPANY")])
def test_incorrect_semantic_claim_refuses(field, value):
    request, _, _ = fixture()
    next(c for c in request["claims"] if c["field"] == field)["value"] = value
    assert "METADATA_SEMANTIC_MISMATCH:" + field in result(request=request)["blockers"]


def test_partial_overlap_refuses_but_exact_unit_and_period_pair_is_explicitly_allowed():
    request, _, _ = fixture(); route.validate_request(request)
    request["claims"][0]["region"] = [0, 20, 100, 60]
    assert any("OVERLAPPING_METADATA_REGIONS" in c for c in result(request=request)["blockers"])


@pytest.mark.parametrize("mutation", ["cutoff", "known", "missing_known", "timezone", "published", "locator", "scope_source"])
def test_unproven_source_publication_or_time_never_qualifies(mutation):
    request, _, source = fixture()
    if mutation == "cutoff": request["source"]["cutoff"] = "2026-09-01T00:00:00Z"
    elif mutation == "known": request["source"]["knowledge_available_at"] = "2026-09-30T00:00:00Z"
    elif mutation == "missing_known": source.pop("knowledge_available_at")
    elif mutation == "timezone": request["source"]["cutoff"] = "2026-10-14T00:00:00"
    elif mutation == "published": request["source"]["published_at"] = "2026-08-27T00:00:00Z"
    elif mutation == "locator": request["source"]["source_locator"] = "https://other.test/document.pdf"
    else: request["source"]["ticker"] = "OTHER"
    assert result(request=request, source=source)["status"] == "EVIDENCE_BLOCKED"


@pytest.mark.parametrize("mutation", ["self", "digest", "proof", "claims", "unapproved", "time"])
def test_unbound_or_self_attestation_does_not_confirm(mutation):
    request, replay, source, review, approval = attested()
    if mutation == "self": review["reviewer_id"] = request["transcribed_by"]
    elif mutation == "digest": approval["attestation_sha256"] = "0" * 64
    elif mutation == "proof": review["proof_identity"] = "0" * 64
    elif mutation == "claims": review["claims"] = []
    elif mutation == "time": review["reviewed_at"] = "2020-01-01T00:00:00Z"; approval["attestation_sha256"] = route.digest(review)
    else: approval = None
    actual = result(attestation=review, review_approval=approval)
    assert actual["status"] == "REVIEW_PENDING"


def test_documentary_numerator_conflict_blocks_but_historical_prose_is_not_an_input():
    observations = [{"evidence_class": "DOCUMENTARY_OBSERVATION", "value_vnd": 3214788000000},
                    {"evidence_class": "DOCUMENTARY_OBSERVATION", "value_vnd": 3214786000000}]
    assert "NUMERICAL_SOURCE_CONFLICT" in result(numerical_observations=observations)["blockers"]
    observations[1]["evidence_class"] = "HISTORICAL_PROSE_ERROR"
    assert "NUMERICAL_SOURCE_CONFLICT" not in result(numerical_observations=observations)["blockers"]


def test_renderer_rejects_wrong_source_before_engine_or_ocr(tmp_path):
    request, _, _ = fixture(); pdf = tmp_path / "wrong.pdf"; pdf.write_bytes(b"WRONG")
    with pytest.raises(ValueError, match="ORIGINAL_DOCUMENT_HASH_MISMATCH"):
        route.capture_regions(pdf, request, tmp_path / "nonexistent-engine")


@pytest.mark.parametrize("mutation,error", [("profile", "RENDER_OCR_PROFILE_MISMATCH"),
    ("page", "PAGE_OUT_OF_RANGE"), ("bounds", "REGION_OUT_OF_PAGE")])
def test_real_render_refuses_profile_page_or_out_of_bounds_before_ocr(tmp_path, monkeypatch, mutation, error):
    fitz = pytest.importorskip("fitz")
    from types import SimpleNamespace
    import hashlib
    document = fitz.open()
    for _ in range(3): document.new_page()
    pdf = tmp_path / "synthetic.pdf"; document.save(pdf); document.close()
    engine = tmp_path / "synthetic-test-engine.exe"; engine.write_bytes(b"TEST_ONLY_NEVER_EXECUTED")
    (tmp_path / "tessdata").mkdir()
    for language in ("vie", "eng"): (tmp_path / "tessdata" / (language + ".traineddata")).write_bytes(b"TEST_MODEL")
    def version_only(args, **kwargs):
        assert args[1] == "--version", "No OCR may execute for an invalid source region/profile"
        return SimpleNamespace(stdout="SYNTHETIC_TEST_VERSION\n")
    monkeypatch.setattr(route.subprocess, "run", version_only)
    request, _, _ = fixture(); request["document_sha256"] = hashlib.sha256(pdf.read_bytes()).hexdigest()
    if mutation == "profile": request["expected_profile"] = {"wrong": True}
    elif mutation == "page": request["claims"][0]["page"] = 99
    else: request["claims"][0]["region"] = [0, 0, 10000, 20]
    with pytest.raises(ValueError, match=error): route.capture_regions(pdf, request, engine)


def test_candidate_output_is_not_a_text_metadata_envelope_or_legacy_fact():
    from official_financial_filing_evidence import qualify_document_metadata, legacy_row_admission_entry
    candidate = result()
    assert qualify_document_metadata(candidate)["qualification_status"] == "DOCUMENT_METADATA_BLOCKED"
    assert legacy_row_admission_entry(candidate) is None


def test_review_title_and_engagement_are_bound_separate_literals_inside_same_crop():
    request, _, _ = fixture()
    claim = next(c for c in request["claims"] if c["field"] == "audit_or_review_status")
    claim["literal_text"] = "Bao cao soat xet consolidated"
    claim["supporting_literal_spans"] = ["2410"]
    assert result(request=request)["status"] == "REVIEW_PENDING"
    claim["supporting_literal_spans"] = ["in our opinion audited"]
    assert "OCR_LITERAL_DISAGREEMENT:audit_or_review_status" in result(request=request)["blockers"]


def test_boolean_scale_and_malformed_support_are_not_numeric_or_literal_proof():
    request, _, _ = fixture()
    next(c for c in request["claims"] if c["field"] == "unit_scale")["value"] = True
    assert result(request=request)["status"] == "EVIDENCE_BLOCKED"
    request, _, _ = fixture(); request["claims"][0]["supporting_literal_spans"] = "not-a-list"
    assert result(request=request)["status"] == "EVIDENCE_BLOCKED"


@pytest.mark.parametrize("mutation", ["native_use", "duplicate", "negative_region", "float_page", "missing_field"])
def test_malformed_or_expanded_scope_fails_closed(mutation):
    request, _, _ = fixture()
    if mutation == "native_use": request["intended_use"] = "CANONICAL_FACT_ADMISSION"
    elif mutation == "duplicate": request["claims"][0]["field"] = "currency"
    elif mutation == "negative_region": request["claims"][0]["region"][0] = -1
    elif mutation == "float_page": request["claims"][0]["page"] = 1.0
    else: request["claims"].pop()
    assert result(request=request)["status"] == "EVIDENCE_BLOCKED"
