from __future__ import annotations

import hashlib
import json
from pathlib import Path

from stocklookup_core.evidence import document_parse_cache as cache
from stocklookup_core.evidence import official_document_qualification as qualification


def _digest(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def test_cache_key_changes_when_any_bound_input_bit_changes():
    inputs = {
        "document_sha256": "0" * 64,
        "parser_version": "6.14.2",
        "extraction_identity": "1" * 64,
        "relevant_config_digest": "2" * 64,
    }
    baseline = cache.build_cache_key(**inputs)
    variants = [
        {**inputs, "document_sha256": "0" * 63 + "1"},
        {**inputs, "parser_version": "6.14.3"},
        {**inputs, "extraction_identity": "1" * 63 + "0"},
        {**inputs, "relevant_config_digest": "2" * 63 + "3"},
    ]
    assert all(cache.build_cache_key(**variant) != baseline for variant in variants)


def test_cold_and_warm_parser_outputs_are_identical_and_entry_is_immutable(tmp_path):
    document = b"%PDF-1.7\nfixture"
    calls = []

    def extract(payload, required_pages):
        calls.append(payload)
        return {page: f"page-{page}" for page in required_pages}

    arguments = {
        "document_bytes": document,
        "document_sha256": _digest(document),
        "required_pages": [1, 3],
        "relevant_config_digest": "3" * 64,
        "cache_root": tmp_path / "cache",
        "parser_version": "6.14.2",
        "extraction_identity": "4" * 64,
        "extractor": extract,
    }
    cold_metrics = {}
    cold = cache.load_or_extract_document_pages(**arguments, metrics=cold_metrics)
    entry = next((tmp_path / "cache").glob("*.json"))
    entry_bytes = entry.read_bytes()
    warm_metrics = {}
    warm = cache.load_or_extract_document_pages(**arguments, metrics=warm_metrics)
    assert cold == warm == {1: "page-1", 3: "page-3"}
    assert len(calls) == 1
    assert cold_metrics == {"misses": 1, "writes": 1}
    assert warm_metrics == {"hits": 1}
    assert entry.read_bytes() == entry_bytes


def test_corrupt_entry_falls_back_to_parser_without_adopting_or_overwriting_it(tmp_path):
    document = b"%PDF-1.7\ncorruption-fixture"
    calls = []

    def extract(_payload, required_pages):
        calls.append(tuple(required_pages))
        return {page: "verified text" for page in required_pages}

    arguments = {
        "document_bytes": document,
        "document_sha256": _digest(document),
        "required_pages": [2],
        "relevant_config_digest": "5" * 64,
        "cache_root": tmp_path / "cache",
        "parser_version": "6.14.2",
        "extraction_identity": "6" * 64,
        "extractor": extract,
    }
    assert cache.load_or_extract_document_pages(**arguments) == {2: "verified text"}
    entry = next((tmp_path / "cache").glob("*.json"))
    entry.write_bytes(b'{"corrupt":true}\n')
    metrics = {}
    assert cache.load_or_extract_document_pages(**arguments, metrics=metrics) == {2: "verified text"}
    assert len(calls) == 2
    assert metrics == {"corrupt_misses": 1, "write_bypasses": 1}
    assert entry.read_bytes() == b'{"corrupt":true}\n'


def test_cached_pages_never_cache_session_cutoff_or_common_admission(monkeypatch, tmp_path):
    document = b"%PDF-1.7\nadmission-fixture"
    sha = _digest(document)
    pages = cache.load_or_extract_document_pages(
        document_bytes=document, document_sha256=sha, required_pages=[1],
        relevant_config_digest="7" * 64, cache_root=tmp_path / "cache",
        parser_version="6.14.2", extraction_identity="8" * 64,
        extractor=lambda _payload, _required: {1: "issuer and period text"})

    landing = tmp_path / "evidence" / "one-document"
    landing.mkdir(parents=True)
    (landing / "document.pdf").write_bytes(document)
    (landing / "official_document_acquisition_manifest.json").write_text(json.dumps({
        "records": [{"sha256": sha, "relative_path": "document.pdf"}]
    }), encoding="utf-8")
    row = {
        "document_sha256": sha,
        "evidence_subdir": "one-document",
        "document_metadata": {"metadata_claims": {
            "reporting_period": {"evidence_span": {"source_page": 1}}
        }},
        "source_span": {"source_page": 1},
    }
    calls = []

    def admit(_row, **kwargs):
        calls.append(kwargs)
        return {"state": "ADMITTED", "cutoff": kwargs["cutoff"]}

    import stocklookup_core.financial.official_financial_filing_evidence as filing
    monkeypatch.setattr(filing, "admit_official_financial_fact", admit)
    first = qualification.admit_retained_financial_fact(
        row, evidence_root=tmp_path / "evidence", registry={},
        cutoff="2026-12-04T15:00:00+07:00", document_pages=pages)
    second = qualification.admit_retained_financial_fact(
        row, evidence_root=tmp_path / "evidence", registry={},
        cutoff="2026-12-05T15:00:00+07:00", document_pages=pages)
    assert first["cutoff"] != second["cutoff"]
    assert len(calls) == 2
    assert all(call["document_pages"] == {1: "issuer and period text"} for call in calls)


def _projection():
    return {"artifact_identity": "native/v1:" + "a" * 64, "fact_candidates_empty": False,
            "p3f13_panel_facts_empty": True, "page_text_by_number": {"1": "Doanh thu", "2": ""}}


def test_native_projection_corrupt_entry_rebuilds_and_never_adopts(tmp_path):
    from stocklookup_core.evidence import document_parse_cache as cache

    payload = b"%PDF-1.7 native"
    sha = hashlib.sha256(payload).hexdigest()
    calls = []

    def builder():
        calls.append(1)
        return _projection()

    kwargs = dict(document_bytes=payload, document_sha256=sha, relevant_config_digest="c" * 64,
                  cache_root=tmp_path, builder=builder, parser_version="6.14.2",
                  extraction_identity="e" * 64)
    metrics = {}
    first = cache.load_or_build_native_projection(metrics=metrics, **kwargs)
    second = cache.load_or_build_native_projection(metrics=metrics, **kwargs)
    assert first == second == _projection() and len(calls) == 1
    assert metrics["native_writes"] == 1 and metrics["native_hits"] == 1
    (entry,) = tmp_path.glob("*.json")
    original = entry.read_bytes()
    entry.write_bytes(original.replace(b"Doanh thu", b"Doanh thx"))
    third = cache.load_or_build_native_projection(metrics=metrics, **kwargs)
    assert third == _projection() and len(calls) == 2
    assert metrics["native_corrupt_misses"] == 1
    assert entry.read_bytes() == original.replace(b"Doanh thu", b"Doanh thx")  # never overwritten


def test_page_and_native_entries_with_distinct_config_digests_do_not_collide(tmp_path):
    from stocklookup_core.evidence import document_parse_cache as cache

    payload = b"%PDF-1.7 both"
    sha = hashlib.sha256(payload).hexdigest()
    pages = cache.load_or_extract_document_pages(
        document_bytes=payload, document_sha256=sha, required_pages=(1,),
        relevant_config_digest="1" * 64, cache_root=tmp_path, parser_version="6.14.2",
        extraction_identity="e" * 64, extractor=lambda _b, _p: {1: "page one"})
    projection = cache.load_or_build_native_projection(
        document_bytes=payload, document_sha256=sha, relevant_config_digest="2" * 64,
        cache_root=tmp_path, builder=_projection, parser_version="6.14.2",
        extraction_identity="e" * 64)
    assert pages == {1: "page one"} and projection == _projection()
    assert len(list(tmp_path.glob("*.json"))) == 2
