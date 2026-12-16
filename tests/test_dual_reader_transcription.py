"""Owned synthetic image evidence through the common admission and H1 consumer.

Synthetic unit cases and a bounded offline replay of one retained POW filing.
"""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import shutil
import sys
import unicodedata

import pytest
from stocklookup_core.financial.official_financial_filing_evidence import admit_official_financial_fact, qualify_document_metadata
from stocklookup_core.evidence import dual_reader_transcription as dual
from stocklookup_core.evidence.official_document_qualification import admit_retained_financial_fact

POW_H1_2025 = "h1-2025-dual-reader-pow-r2-20261125"
OFFICIAL_LANDING = "data-landing/official-financial-filings-v1"


@pytest.mark.retained_evidence(f"{OFFICIAL_LANDING}/{POW_H1_2025}")
def test_pow_retained_pdf_replay_uses_runtime_parser_and_fails_closed_without_it(tmp_path, monkeypatch):
    from _test_tiers import retained_evidence_root
    from stocklookup_core.research.canonical_daily_financial_v2_materialization import _load_dual_reader_ttm_research_overlay
    from stocklookup_core.financial import official_financial_ocr_table_evidence  # noqa: F401 - registers the native artifact builder

    repo = Path(__file__).resolve().parents[1]
    config = dual.load_dual_reader_ttm_research_config(repo)
    entry, = [row for row in config["evidence_subdirs"] if row["subdir"] == POW_H1_2025]
    retained = retained_evidence_root() / OFFICIAL_LANDING
    source = (retained / POW_H1_2025).resolve()
    rows = dual.load_admitted_rows(retained, [entry])
    manifest_name = "official_document_acquisition_manifest.json"
    manifest = json.loads((source / manifest_name).read_bytes())
    document, = [item for item in manifest["records"] if item["sha256"] == entry["document_sha256"]]
    relative_paths = {manifest_name, entry["rows_file"], document["relative_path"]}
    for row in rows:
        proof_path = row["dual_reader_transcription"]["relative_path"]
        proof = json.loads((source / proof_path).read_bytes())
        relative_paths.update({row["ocr_layout_proof"]["relative_path"], proof_path, proof["page_image"]["relative_path"]})
        relative_paths.update(item["relative_path"] for item in proof["readings"])
    for relative in relative_paths:
        original = (source / relative).resolve()
        copy = tmp_path / POW_H1_2025 / original.relative_to(source)
        copy.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(original, copy)

    rows = dual.load_admitted_rows(tmp_path, [entry])
    assert sorted(row["canonical_metric"] for row in rows) == ["attributable_net_income", "revenue"]
    cutoff = "2026-11-30T15:00:00+07:00"
    for row in rows:
        result = admit_retained_financial_fact(row, evidence_root=tmp_path, cutoff=cutoff)
        assert result["state"] == "ADMITTED", result["reason_codes"]
        assert result["reason_codes"] == []

    monkeypatch.setitem(sys.modules, "pypdf", None)
    result = _load_dual_reader_ttm_research_overlay(
        repo_root=repo, decision_session="2026-11-30", product_tickers=("POW",), official_financial_facts=None,
        config={**config, "enabled": True, "evidence_subdirs": [entry]}, evidence_root=tmp_path,
    )
    assert result["state"] == "INTEGRITY_BLOCKED"
    assert result["reason"] == (
        "DUAL_READER_TTM_RESEARCH_INTEGRITY_BLOCKED:OPERAND_REJECTED:RETAINED_DOCUMENT_TEXT_PROOF_UNAVAILABLE"
    )
    assert result["features_by_ticker"] == {}


def _research_config(*, before_activation=False):
    from pathlib import Path
    import subprocess
    root = Path(__file__).resolve().parents[1]
    if before_activation:
        receipt = json.loads((root / "config/owner_daily_capacity_qualification.json").read_bytes())
        base = receipt["valuation_b_activation_corrective"]["base_commit"]
        return json.loads(subprocess.check_output(
            ["git", "show", f"{base}:{dual.DUAL_READER_TTM_CONFIG_REL}"], cwd=root))
    return json.loads((root / dual.DUAL_READER_TTM_CONFIG_REL).read_bytes())


def _write_research_config(tmp_path, config):
    path = tmp_path / dual.DUAL_READER_TTM_CONFIG_REL
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(config, ensure_ascii=False).encode()
    path.write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


@pytest.mark.parametrize("mutation", ["missing", "json", "duplicate", "nan", "overflow", "size", "utf8", "enabled", "unknown", "digest", "timestamp", "nested_unknown"])
def test_research_config_corrupt_never_becomes_off(tmp_path, mutation):
    config = _research_config()
    if mutation == "enabled": config["enabled"] = 0
    if mutation == "unknown": config["extra"] = True
    if mutation == "timestamp": config["approved_at"] = "2026-11-26T15:00:00"
    if mutation == "nested_unknown": config["evidence_subdirs"][0]["extra"] = 1
    digest = _write_research_config(tmp_path, config)
    path = tmp_path / dual.DUAL_READER_TTM_CONFIG_REL
    if mutation == "missing": path.unlink()
    if mutation == "json": path.write_bytes(b"{")
    if mutation == "duplicate": path.write_bytes(b'{"enabled":false,"enabled":true}')
    if mutation == "nan": path.write_bytes(b'{"enabled":NaN}')
    if mutation == "overflow": path.write_bytes(b'{"enabled":1e999}')
    if mutation == "size": path.write_bytes(b" " * (1024 * 1024 + 1))
    if mutation == "utf8": path.write_bytes(b"\xff")
    if mutation == "digest": digest = "0" * 64
    with pytest.raises(dual.DualReaderTtmConfigCorruptError):
        dual.load_dual_reader_ttm_research_config(tmp_path, expected_sha256=digest)


def test_research_off_validates_frozen_rows_and_caveat_schema(tmp_path):
    config = _research_config(before_activation=True)
    digest = _write_research_config(tmp_path, config)
    assert dual.load_dual_reader_ttm_research_config(tmp_path, expected_sha256=digest) == config
    assert config["enabled"] is False
    assert len(config["evidence_subdirs"]) == 9
    assert {e["ticker"] for e in config["evidence_subdirs"]} == {"POW", "NVL", "HAH"}


def test_research_active_config_is_owner_approved_and_capacity_pinned():
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    config = dual.load_dual_reader_ttm_research_config(root)
    assert config["enabled"] is True
    assert config["approved_by"] == "OWNER_D4_APPROVED_2026-11-29"
    assert config["approved_at"] == "2026-11-29T06:34:48+07:00"
    prior = _research_config(before_activation=True)
    assert prior["enabled"] is False
    assert prior["approved_by"] == "OWNER_PENDING_ACTIVATION"
    assert dual.research_timestamp(config["approved_at"]) > dual.research_timestamp(prior["approved_at"])
    changed = {key for key in config if config[key] != prior[key]}
    assert changed == {"enabled", "approved_by", "approved_at"}


def test_research_config_symlink_is_corrupt(tmp_path):
    raw = json.dumps(_research_config()).encode()
    outside = tmp_path / "outside.json"
    outside.write_bytes(raw)
    root = tmp_path / "repo"
    target = root / dual.DUAL_READER_TTM_CONFIG_REL
    target.parent.mkdir(parents=True)
    try:
        target.symlink_to(outside)
    except OSError:
        pytest.skip("host does not permit test symlinks")
    with pytest.raises(dual.DualReaderTtmConfigCorruptError, match="CONFIG_PATH_ESCAPE"):
        dual.load_dual_reader_ttm_research_config(root, expected_sha256=hashlib.sha256(raw).hexdigest())


def test_research_landing_symlink_is_integrity_blocked(tmp_path):
    entry = _research_config()["evidence_subdirs"][0]
    outside = tmp_path / "outside"
    outside.mkdir()
    target = tmp_path / entry["subdir"]
    try:
        target.symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip("host does not permit test symlinks")
    with pytest.raises(dual.DualReaderTtmIntegrityError, match="EVIDENCE_PATH_ESCAPE"):
        dual.load_admitted_rows(tmp_path, [entry])


def test_research_caveats_exact_sha_vintage_cutoff_and_lead_preserved():
    config = _research_config()
    entry = next(c for c in config["research_caveats"] if c["verification_status"] == "LEAD" and c["document_sha256"])
    operands = [{"reporting_period": entry["reporting_period"], "document_sha256": entry["document_sha256"]}]
    bound = dual.bind_sha_caveats(ticker=entry["ticker"], operands=operands, config=config)
    assert any(c["verification_status"] == "LEAD" and c["never_adjust_multiples"] is True for c in bound)
    assert not dual.bind_sha_caveats(ticker=entry["ticker"], operands=operands, config=config, cutoff="2026-11-25T15:00:00+07:00")
    operands[0]["document_sha256"] = "0" * 64
    assert dual.bind_sha_caveats(ticker=entry["ticker"], operands=operands, config=config) == []
    assert dual.bind_sha_caveats(ticker="PAN", operands=[{"reporting_period": "2026-H1", "document_sha256": None}], config=config) == []


def test_research_share_gate_distinguishes_pb_from_ttm_and_cutoff():
    config = _research_config()
    risk = next(c for c in config["research_caveats"] if c["code"].startswith("SHARE_COUNT_"))
    gate = dual.evaluate_share_basis_caveat_gate(ticker="NVL", config=config, bound_caveats=[risk],
        share_basis_input={"authority": "provider_reported_lagged", "observation_date": "2026-11-25", "observation_lag_days": 103},
        cutoff="2026-11-26T15:00:00+07:00")
    assert gate["pb_blocked"] is True and gate["ttm_blocked"] is False
    assert gate["share_basis_caveats"][0]["code"] == "SHARE_BASIS_LAGGED_PROVIDER_ISSUED"
    future = dual.evaluate_share_basis_caveat_gate(ticker="NVL", config=config, bound_caveats=[],
        share_basis_input={"observation_date": "2026-11-27"}, cutoff="2026-11-26T15:00:00+07:00")
    assert future["pb_blocked"] and future["ttm_blocked"] and future["share_basis_cutoff_blocked"]


@pytest.mark.parametrize("tamper", ["missing", "rows", "proof", "document", "escape"])
def test_research_retained_integrity_no_fallback(tmp_path, tamper):
    entry = deepcopy(_research_config()["evidence_subdirs"][0])
    landing = tmp_path / entry["subdir"]
    landing.mkdir()
    proof = landing / "proof.json"
    proof.write_bytes(b"{}")
    entry["proof_sha256"] = hashlib.sha256(proof.read_bytes()).hexdigest()
    row = {"ticker": entry["ticker"], "reporting_period": entry["reporting_period"],
        "document_sha256": entry["document_sha256"], "evidence_subdir": entry["subdir"],
        "dual_reader_transcription": {"relative_path": "proof.json", "proof_sha256": entry["proof_sha256"]}}
    if tamper == "document": row["document_sha256"] = "0" * 64
    if tamper == "escape": row["dual_reader_transcription"]["relative_path"] = "../../outside.json"
    path = landing / entry["rows_file"]
    path.write_text(json.dumps(row) + "\n", encoding="utf-8")
    entry["rows_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    if tamper == "missing": path.unlink()
    if tamper == "rows": path.write_bytes(b"tampered")
    if tamper == "proof": proof.write_bytes(b"tampered")
    with pytest.raises(dual.DualReaderTtmIntegrityError):
        dual.load_admitted_rows(tmp_path, [entry])


@pytest.mark.parametrize("literal,expected", [("10", "10"), ("Trang 10", "10"),
    ("Trang 010", "010"), ("trang 10", "trang 10"), ("Trang  10", "Trang  10"),
    ("Trang Trang 10", "Trang Trang 10"), ("Trang 10 ", "Trang 10 "),
    ("Trang ١٠", "Trang ١٠"), ("Trang +10", "Trang +10")])
def test_exact_printed_page_identity(literal, expected):
    assert dual.printed_page_identity(literal) == expected


@pytest.mark.parametrize("suffix,accepted", [("\nThông tư số 43/2026/TT-BTC", True),
    (" Thông tư số 43/2026/TT-BTC", True), ("\nThông tư số 99/2025/TT-BTC", True),
    ("\nThông tư số 43/26/TT-BTC", False), ("\nThông tư số 43/2026/TT-BTC ", False),
    ("\nThông tư số 43/2026/TT-BTC\nextra", False), ("\nthông tư số 43/2026/TT-BTC", False),
    ("\tThông tư số 43/2026/TT-BTC", False)])
def test_exact_form_circular_suffix(suffix, accepted):
    form = "Mẫu số B 02a - DN/HN"
    assert (dual.form_code_literal(form + suffix) == form) is accepted


def test_agreed_unit_requires_two_identical_explicit_vnd_literals():
    from stocklookup_core.evidence.financial_statement_unit_resolution import parse_explicit_unit_declaration as parse
    literal = "Đơn vị tính: Đồng Việt Nam"
    tables = [{"currency_unit_literal": literal}, {"currency_unit_literal": literal}]
    assert dual.agreed_vnd_unit(tables, parse)["unit_scale"] == 1
    for other in (literal + " ", "Đơn vị tính: USD", None, "UNREADABLE"):
        assert dual.agreed_vnd_unit([tables[0], {"currency_unit_literal": other}], parse) is None
    assert dual.agreed_vnd_unit(tables[:1], parse) is None
    for literal in ("USD", "Đơn vị tính: USD", "UNREADABLE", ""):
        assert dual.agreed_vnd_unit([{"currency_unit_literal": literal}] * 2, parse) is None

def _sha(payload):
    return hashlib.sha256(payload).hexdigest()


def _bytes(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True).encode("utf-8")


def _pdf(text, *, image_only=False):
    # Owned, single-page ASCII PDF; the accounting value is deliberately absent
    # from its text layer. It is supplied only by the separately retained image readings.
    lines = [line.replace('\\', '\\\\').replace('(', '\\(').replace(')', '\\)') for line in text.splitlines()]
    stream = ('BT /F1 10 Tf 40 760 Td ' + ' 0 -14 Td '.join('(' + line + ') Tj' for line in lines) + ' ET').encode('ascii')
    objects = [b'<< /Type /Catalog /Pages 2 0 R >>', b'<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
        b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>',
        b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>',
        b'<< /Length ' + str(len(stream)).encode() + b' >>\nstream\n' + stream + b'\nendstream']
    if image_only:
        # Owned raster-only PDF: no font or text operators for the loader to extract.
        objects[2] = (b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] '
                      b'/Resources << /XObject << /Im0 6 0 R >> >> /Contents 5 0 R >>')
        image_stream = b'q 612 0 0 792 0 0 cm /Im0 Do Q'
        objects[4] = (b'<< /Length ' + str(len(image_stream)).encode() + b' >>\nstream\n'
                      + image_stream + b'\nendstream')
        objects.append(b'<< /Type /XObject /Subtype /Image /Width 1 /Height 1 '
                       b'/ColorSpace /DeviceGray /BitsPerComponent 8 /Length 1 >>\nstream\n'
                       b'\xff\nendstream')
    output = b'%PDF-1.4\n'; offsets = []
    for n, obj in enumerate(objects, 1):
        offsets.append(len(output)); output += str(n).encode() + b' 0 obj\n' + obj + b'\nendobj\n'
    xref = len(output)
    output += b'xref\n0 ' + str(len(objects) + 1).encode() + b'\n0000000000 65535 f \n' + b''.join(f'{n:010d} 00000 n \n'.encode() for n in offsets)
    return output + b'trailer\n<< /Size ' + str(len(objects) + 1).encode() + b' /Root 1 0 R >>\nstartxref\n' + str(xref).encode() + b'\n%%EOF\n'


def _fixture(tmp_path, period="2026-H1", value=123, metric="attributable_net_income", *, image_only=False,
             native_text_override=None, ticker="PNJ", source_url=None):
    from stocklookup_core.evidence.official_financial_assurance_evidence import resolve_native_document_assurance
    from stocklookup_core.evidence.official_financial_period_identity import period_bounds
    from official_source_registry import load_registry
    from stocklookup_core.financial.financial_statement_template_recognizer import GENERIC_METRIC_RULES
    from stocklookup_core.evidence.financial_evidence_currency_contract import ISSUER_IR_INDEX_SEEDS, ENTITY_FAMILY
    from urllib.parse import urlsplit

    directory = tmp_path / (period + '-' + metric)
    directory.mkdir()
    proof_dir = directory / dual.PROOF_DIR; proof_dir.mkdir()
    annual = period == "2025"
    period_text = {"2025": "financial year ended 31 December 2025",
        "2026-H1": "six months ended 30 June 2026", "2025-H1": "six months ended 30 June 2025"}[period]
    status = "audited" if annual else "reviewed"
    assurance_title = ("BAO CAO KIEM TOAN DOC LAP chung toi da kiem toan hop nhat" if annual else
        "BAO CAO SOAT XET hop dong dich vu soat xet so 2410 hop nhat giua nien do")
    issuer = ticker + " synthetic fixture"
    native_text = '\n'.join([issuer, period_text, assurance_title, "consolidated", "Unit: VND"])
    payload = _pdf(native_text if native_text_override is None else native_text_override,
                   image_only=image_only); sha = _sha(payload)
    (directory / 'fixture.pdf').write_bytes(payload)
    label = GENERIC_METRIC_RULES[metric]["source_label"]
    label = ''.join(c for c in unicodedata.normalize('NFD', label.replace('đ', 'd').replace('Đ', 'D')) if not unicodedata.combining(c))
    code = {"revenue": "10", "net_income": "60", "attributable_net_income": "61"}[metric]
    raw = str(value) if value >= 0 else '(' + str(-value) + ')'
    url = source_url or "https://" + urlsplit(ISSUER_IR_INDEX_SEEDS[ticker]).hostname + "/test-only-synthetic-fixture.pdf"
    image_bytes = b'owned synthetic page image fixture ' + period.encode()
    (proof_dir / 'page.png').write_bytes(image_bytes)
    image = {"relative_path": dual.PROOF_DIR + '/page.png', "sha256": _sha(image_bytes),
             "source_page": 1, "printed_page": "1"}
    source = {"ticker": ticker, "issuer_name": issuer, "sha256": sha, "document_id": "synthetic-" + period,
        "source_id": "issuer_ir", "canonical_url": url, "final_url": url,
        "document_class": "audited_annual_financial_statements" if annual else "reviewed_interim_financial_statements",
        "acquisition_status": "retained", "observed_at": "2026-11-24T08:00:00+00:00",
        "reporting_period": period, "relative_path": "fixture.pdf", "rights_route": dual.RIGHTS_ROUTE,
        "acquisition_route": "INDEPENDENT_OFFICIAL_SOURCE", "rights_status": "RESEARCH_AND_AI_READING_APPROVED",
        "page_image_bindings": [image]}
    def span(text):
        return {"citation_id": "synthetic", "document_sha256": sha, "source_page": 1, "text": text}
    claims = {name: {"value": val, "evidence_span": span(text)} for name, val, text in (
        ("reporting_period", period, period_text), ("periodicity", "annual" if annual else "interim", period_text),
        ("statement_scope", "consolidated", "consolidated"), ("currency", "VND", "VND"),
        ("unit_scale", 1, "Unit: VND"))}
    metadata = qualify_document_metadata({"issuer_identity": ticker, "entity_type": ENTITY_FAMILY[ticker],
        "document": {"document_id": source["document_id"], "sha256": sha, "source_locator": url,
            "source_id": "issuer_ir", "observed_at": source["observed_at"], "immutable_bytes_verified": True}, "metadata": claims})
    start, end = period_bounds(period)
    row = {"ticker": ticker, "canonical_metric": metric, "line_code": code, "reporting_period": period,
        "period_start": start, "period_end": end, "period_type": "annual" if annual else "interim",
        "statement_family": "income_statement", "statement_scope": "consolidated", "currency": "VND",
        "unit_scale": 1, "source_unit_scale": 1, "raw_row_label": label, "raw_value_text": raw,
        "normalized_value": value, "source_span": span(label + ' ' + raw), "citation_id": "synthetic",
        "source_page": 1, "document_sha256": sha, "document_metadata": metadata,
        "audit_or_review_status": status, "assurance_evidence": resolve_native_document_assurance(sha, {1: native_text}),
        "observed_at": source["observed_at"], "knowledge_available_at": "2026-11-24T09:03:00+00:00",
        "qualification_state": "QUALIFIED", "issuer_literal": issuer, "column_id": "current",
        "current_period_label": "Current period", "form_reference_literal": "B 02a-DN/HN",
        "statement_title_literal": "Consolidated income statement", "evidence_subdir": directory.name}
    table = {"issuer_literal": issuer, "statement_title_literal": row["statement_title_literal"],
        "scope_literal": "consolidated", "form_reference_literal": row["form_reference_literal"],
        "currency_unit_literal": "Unit: VND", "period_caption_literal": period_text,
        "columns": [{"column_id": "current", "label_literal": "Current period", "reporting_period": period, "role": "current"}],
        "rows": [{"line_code_literal": code, "row_label_literal": label, "cells": [{"column_id": "current",
            "raw_value_literal": raw, "sign_literal": "parentheses" if value < 0 else "unsigned", "uncertainty": []}]}]}
    refs = []
    for i, family in enumerate(("openai-gpt", "google-gemini")):
        reading = {"contract_version": dual.RAW_VERSION, "model_family": family, "reader_id": family,
            "recorded_at": f"2026-11-24T09:0{i}:00+00:00", "method": "DIRECT_PAGE_IMAGE",
            "independent_input": True, "saw_other_reader_output": False,
            "input": {"document_sha256": sha, "document_id": source["document_id"],
                "image_sha256": image["sha256"], "source_page": 1, "printed_page": "1"}, "table": deepcopy(table)}
        content = _bytes(reading); name = f'reader-{i}.raw.json'
        (proof_dir / name).write_bytes(content)
        refs.append({"relative_path": dual.PROOF_DIR + '/' + name, "sha256": _sha(content),
                     "retained_at": f"2026-11-24T09:0{i}:01+00:00"})
    proof = {"contract_version": dual.CONTRACT_VERSION, "document_sha256": sha,
        "document_id": source["document_id"], "page_image": image, "readings": refs,
        "comparison_started_at": "2026-11-24T09:02:00+00:00", "admission_completed_at": "2026-11-24T09:03:00+00:00"}
    row["dual_reader_transcription"] = {"relative_path": dual.PROOF_DIR + '/agreement.json'}
    _seal(directory, row, proof)
    (directory / 'official_document_acquisition_manifest.json').write_bytes(_bytes({"records": [source]}))
    context = {"source_record": source, "retained_bytes": payload, "registry": load_registry(), "document_pages": {1: native_text}}
    return row, context, directory, proof


def _seal(directory, row, proof):
    content = _bytes(proof)
    (directory / row["dual_reader_transcription"]["relative_path"]).write_bytes(content)
    row["dual_reader_transcription"]["proof_sha256"] = _sha(content)


def _change_reader(directory, row, proof, change, index=1):
    path = directory / proof["readings"][index]["relative_path"]
    raw = json.loads(path.read_bytes()); change(raw)
    content = _bytes(raw); path.write_bytes(content)
    proof["readings"][index]["sha256"] = _sha(content)
    _seal(directory, row, proof)


def _pure(row, context, directory):
    return admit_official_financial_fact(row, dual_reader_proof=dual.load_retained_dual_reader_proof(row, directory), **context)


@pytest.mark.parametrize("metric,literal,value", [
    ("revenue", "6.965.748.286.065", 6965748286065),
    ("net_income", "1.861.407.508.211", 1861407508211),
    ("attributable_net_income", "1.743.741.158.759", 1743741158759),
])
def test_explicit_annual_header_repeated_as_column_period(tmp_path, metric, literal, value):
    row, context, directory, proof = _fixture(tmp_path, period="2025", metric=metric, value=value)
    row.update(current_period_label="Năm 2025", raw_value_text=literal)
    row["source_span"]["text"] = row["raw_row_label"] + " " + literal
    def change(raw):
        raw["table"]["columns"][0].update(label_literal="Năm 2025", reporting_period="Năm 2025")
        raw["table"]["rows"][0]["cells"][0]["raw_value_literal"] = literal
    for index in (0, 1):
        _change_reader(directory, row, proof, change, index=index)
    # The owned PDF contains none of these amounts. Admission must therefore
    # verify the dual proof, including sign/scale, to waive text presence.
    result = _pure(row, context, directory)
    assert result["state"] == "ADMITTED", result["reason_codes"]


@pytest.mark.parametrize("period,column_period,caption", [
    ("2025", "Năm 2024", None),
    ("2025", "Năm 2025", "financial year ended 31 December 2024"),
    ("2026-H1", "Năm 2026", None),
])
def test_annual_header_binding_preserves_period_conflicts(tmp_path, period, column_period, caption):
    row, context, directory, proof = _fixture(tmp_path, period=period)
    row["current_period_label"] = "Năm " + period[:4]
    def change(raw):
        raw["table"]["columns"][0].update(label_literal=row["current_period_label"], reporting_period=column_period)
        if caption is not None:
            raw["table"]["period_caption_literal"] = caption
    for index in (0, 1):
        _change_reader(directory, row, proof, change, index=index)
    assert "DUAL_READER_SEMANTIC_BINDING_MISMATCH" in _pure(row, context, directory)["reason_codes"]


@pytest.mark.parametrize("metric", ["revenue", "net_income", "attributable_net_income"])
@pytest.mark.parametrize("difference", ["missing_scope", "form_suffix"])
def test_h1_scope_and_form_literal_differences_still_block(tmp_path, metric, difference):
    row, context, directory, proof = _fixture(tmp_path, metric=metric)
    if difference == "missing_scope":
        _change_reader(directory, row, proof, lambda raw: raw["table"].update(scope_literal=None), index=0)
    else:
        _change_reader(directory, row, proof, lambda raw: raw["table"].update(
            # HL rule 2026-11-25: an exact trailing "Thông tư số N/YYYY/TT-BTC" line is excluded
            # (admitted in test_form_circular_suffix_admits_and_preserves_raw); any other suffix still disagrees.
            form_reference_literal=row["form_reference_literal"] + " Thông tư 43/2026/TT-BTC"))
    assert "DUAL_READER_LITERAL_DISAGREEMENT" in _pure(row, context, directory)["reason_codes"]


def test_same_common_pipeline_requires_raw_replay_and_labels_research(tmp_path):
    row, context, directory, _ = _fixture(tmp_path)
    no_proof = admit_official_financial_fact(row, **context)
    assert no_proof['state'] == 'BLOCKED'
    assert 'DUAL_READER_RETAINED_PROOF_UNAVAILABLE' in no_proof['reason_codes']
    pure = _pure(row, context, directory)
    retained = admit_retained_financial_fact(row, evidence_root=tmp_path, registry=context['registry'])
    assert pure['state'] == retained['state'] == 'ADMITTED', (pure, retained)
    assert retained['admission_basis'] == dual.EVIDENCE_TIER
    assert retained['evidence_classification']['authority_effect'] == 'OFFLINE_RESEARCH_ONLY'
    assert retained['evidence_classification']['knowledge_floor'] == row['knowledge_available_at']
    assert retained['evidence_classification']['pit_backtest_eligible'] is False
    native = deepcopy(row); native.pop('dual_reader_transcription')
    assert admit_official_financial_fact(native, **context)['state'] != 'ADMITTED'


@pytest.mark.parametrize('family', ['openai-gpt', 'gpt', 'codex'])
def test_same_family_account_or_product_is_not_independent(tmp_path, family):
    row, context, directory, proof = _fixture(tmp_path)
    _change_reader(directory, row, proof, lambda r: r.update(model_family=family))
    assert 'DUAL_READER_DIFFERENT_MODEL_FAMILIES_REQUIRED' in _pure(row, context, directory)['reason_codes']


def test_two_gemini_accounts_are_one_family(tmp_path):
    row, context, directory, proof = _fixture(tmp_path)
    _change_reader(directory, row, proof, lambda r: r.update(model_family='gemini'), index=0)
    assert 'DUAL_READER_DIFFERENT_MODEL_FAMILIES_REQUIRED' in _pure(row, context, directory)['reason_codes']


def test_overlay_success_flags_never_replace_retained_files(tmp_path):
    row, context, directory, _ = _fixture(tmp_path)
    row['dual_reader_transcription'] = {'valid': True, 'state': 'ADMITTED', 'model_families': ['gpt', 'gemini']}
    assert admit_retained_financial_fact(row, evidence_root=tmp_path, registry=context['registry'])['state'] == 'BLOCKED'
    assert admit_official_financial_fact(row, dual_reader_proof={'valid': True}, **context)['state'] == 'BLOCKED'


@pytest.mark.parametrize('key', ['issuer_literal', 'scope_literal', 'form_reference_literal',
    'statement_title_literal', 'currency_unit_literal', 'period_caption_literal'])
def test_header_disagreement_cannot_be_normalized_away(tmp_path, key):
    row, context, directory, proof = _fixture(tmp_path)
    _change_reader(directory, row, proof, lambda r: r['table'].update({key: 'different literal'}))
    assert 'DUAL_READER_LITERAL_DISAGREEMENT' in _pure(row, context, directory)['reason_codes']


@pytest.mark.parametrize('key,value', [('document_sha256', 'f'*64), ('image_sha256', 'e'*64),
    ('source_page', 2), ('printed_page', '2'), ('document_id', 'other document')])
def test_reader_input_is_exact_document_image_and_page(tmp_path, key, value):
    row, context, directory, proof = _fixture(tmp_path)
    _change_reader(directory, row, proof, lambda r: r['input'].update({key: value}))
    assert 'DUAL_READER_INPUT_BINDING_MISMATCH' in _pure(row, context, directory)['reason_codes']


@pytest.mark.parametrize('case,reason', [
    ('comparative', 'DUAL_READER_CURRENT_COLUMN_NOT_EXPLICIT'),
    ('unit', 'DUAL_READER_CURRENCY_UNIT_MISMATCH'),
    ('sign', 'DUAL_READER_VALUE_OR_SIGN_MISMATCH'),
    ('unknown', 'DUAL_READER_UNREADABLE_OR_MISSING_LITERAL'),
    ('uncertainty', 'DUAL_READER_UNRESOLVED_CELL_UNCERTAINTY'),
])
def test_agreement_alone_cannot_prove_false_semantics(tmp_path, case, reason):
    row, context, directory, proof = _fixture(tmp_path)
    def change(raw):
        table = raw['table']
        if case == 'comparative': table['columns'][0]['label_literal'] = 'Kỳ trước'
        if case == 'unit': table['currency_unit_literal'] = 'Unit: thousand VND'
        if case == 'sign': table['rows'][0]['cells'][0]['sign_literal'] = 'parentheses'
        if case == 'unknown': table['rows'][0]['row_label_literal'] = 'UNREADABLE'
        if case == 'uncertainty': table['rows'][0]['cells'][0]['uncertainty'] = ['uncertain digit']
    for index in (0, 1): _change_reader(directory, row, proof, change, index=index)
    if case == 'comparative': row['current_period_label'] = 'Kỳ trước'
    assert reason in _pure(row, context, directory)['reason_codes']


@pytest.mark.parametrize('independence', [True, None])
def test_reader_who_saw_other_output_is_rejected(tmp_path, independence):
    row, context, directory, proof = _fixture(tmp_path)
    _change_reader(directory, row, proof, lambda r: r.update(saw_other_reader_output=independence))
    assert 'DUAL_READER_INDEPENDENCE_NOT_PROVEN' in _pure(row, context, directory)['reason_codes']


@pytest.mark.parametrize('field,value', [('raw_value_literal', '124'), ('sign_literal', 'parentheses'), ('uncertainty', ['UNREADABLE'])])
def test_literal_sign_and_uncertainty_disagreement_blocks(tmp_path, field, value):
    row, context, directory, proof = _fixture(tmp_path)
    _change_reader(directory, row, proof, lambda r: r['table']['rows'][0]['cells'][0].update({field: value}))
    assert 'DUAL_READER_LITERAL_DISAGREEMENT' in _pure(row, context, directory)['reason_codes']


@pytest.mark.parametrize('target', ['raw', 'image', 'proof', 'source', 'escape'])
def test_retained_loader_refuses_tampered_bytes_and_path_escape(tmp_path, target):
    row, context, directory, proof = _fixture(tmp_path)
    if target == 'raw':
        (directory / proof['readings'][1]['relative_path']).write_bytes(b'{"forged":true}')
    elif target == 'image':
        (directory / proof['page_image']['relative_path']).write_bytes(b'changed')
    elif target == 'proof':
        (directory / row['dual_reader_transcription']['relative_path']).write_bytes(b'{"valid":true}')
    elif target == 'source':
        (directory / 'fixture.pdf').write_bytes(b'%PDF changed')
    else:
        row['dual_reader_transcription']['relative_path'] = '../agreement.json'
    result = admit_retained_financial_fact(row, evidence_root=tmp_path, registry=context['registry'])
    assert result['state'] != 'ADMITTED', result


@pytest.mark.parametrize('field', ['rights_route', 'rights_status', 'acquisition_route', 'page_image_bindings'])
def test_source_rights_unknown_or_image_unbound_is_not_admission(tmp_path, field):
    row, context, directory, _ = _fixture(tmp_path)
    context['source_record'].pop(field)
    (directory / 'official_document_acquisition_manifest.json').write_bytes(_bytes({'records': [context['source_record']]}))
    result = admit_retained_financial_fact(row, evidence_root=tmp_path, registry=context['registry'])
    assert result['state'] == 'BLOCKED'
    assert any(r.startswith('DUAL_READER_') for r in result['reason_codes'])


def test_knowledge_floor_and_cutoff_never_backdate(tmp_path):
    row, context, directory, proof = _fixture(tmp_path)
    old = deepcopy(row); old['knowledge_available_at'] = '2026-11-24T09:01:00+00:00'
    assert 'DUAL_READER_KNOWLEDGE_PRECEDES_COMPLETION' in _pure(old, context, directory)['reason_codes']
    early = admit_retained_financial_fact(row, evidence_root=tmp_path, registry=context['registry'], cutoff='2026-11-24T09:02:00+00:00')
    assert early['state'] == 'BLOCKED' and 'AFTER_KNOWLEDGE_CUTOFF' in early['reason_codes']
    proof['readings'][1]['retained_at'] = proof['comparison_started_at']; _seal(directory, row, proof)
    assert 'DUAL_READER_RAW_NOT_RETAINED_BEFORE_COMPARISON' in _pure(row, context, directory)['reason_codes']


@pytest.mark.parametrize('change,reason', [
    ({'blockers': ['unresolved restatement']}, 'FACT_QUALIFICATION_BLOCKED'),
    ({'conflicts': ['other fact value']}, 'FACT_QUALIFICATION_BLOCKED'),
    ({'normalized_value': 999}, 'LITERAL_VALUE_NORMALIZATION_NOT_BOUND'),
    ({'currency': 'USD'}, 'DOCUMENT_CURRENCY_MISMATCH'),
    ({'statement_scope': 'separate'}, 'FACT_SEMANTIC_IDENTITY_INCOMPLETE'),
    ({'line_code': '60'}, 'METRIC_LINE_CODE_IDENTITY_CONFLICT'),
])
def test_dual_reading_never_removes_other_admission_gates(tmp_path, change, reason):
    row, context, directory, _ = _fixture(tmp_path); row.update(change)
    result = _pure(row, context, directory)
    assert result['state'] == 'BLOCKED' and reason in result['reason_codes'], result


def test_metadata_and_assurance_are_still_independently_required(tmp_path):
    row, context, directory, _ = _fixture(tmp_path)
    no_metadata = deepcopy(context); no_metadata['document_pages'] = {1: ''}
    result = _pure(row, no_metadata, directory)
    assert result['state'] == 'BLOCKED' and 'METADATA_LITERAL_NOT_IN_RETAINED_DOCUMENT' in result['reason_codes']
    row['assurance_evidence'] = None
    assert _pure(row, context, directory)['state'] != 'ADMITTED'


def test_unrelated_row_conflict_does_not_block_this_fact(tmp_path):
    row, context, directory, proof = _fixture(tmp_path)
    for index in (0, 1):
        _change_reader(directory, row, proof, lambda r, i=index: r['table']['rows'].append({
            'line_code_literal': '60', 'row_label_literal': 'Other metric',
            'cells': [{'column_id': 'current', 'raw_value_literal': str(999+i), 'sign_literal': 'unsigned', 'uncertainty': []}]}), index=index)
    assert _pure(row, context, directory)['state'] == 'ADMITTED'


def test_real_common_admission_supplies_h1_bridge_and_fact_local_conflict(tmp_path, monkeypatch):
    from stocklookup_core.financial.financial_analysis_engine_v2 import official_h1_ttm_features
    import stocklookup_core.evidence.official_document_qualification as owner
    rows = []
    registry = None
    for period, value in (('2025', 100), ('2026-H1', 60), ('2025-H1', 40)):
        row, context, directory, proof = _fixture(tmp_path, period, value)
        rows.append(row); registry = context['registry']
    # Only supply an existing registry fixture. The retained loader and pure
    # admission are real and are never replaced with a success stub.
    monkeypatch.setattr(owner, 'load_registry', lambda: registry)
    result = official_h1_ttm_features(ticker='PNJ', rows=rows, cutoff='2026-11-24T09:04:00+00:00', evidence_root=tmp_path)
    feature = result['attributable_net_income_ttm']
    assert feature['fitness'] == 'READY' and feature['value'] == 120, feature
    assert all(p['evidence_tier'] == dual.EVIDENCE_TIER for p in feature['provider_source_provenance'])
    assert all(not p['evidence_classification']['pit_backtest_eligible'] for p in feature['provider_source_provenance'])
    early = official_h1_ttm_features(ticker='PNJ', rows=rows, cutoff='2026-11-24T09:02:00+00:00', evidence_root=tmp_path)
    assert early['attributable_net_income_ttm']['fitness'] == 'BLOCKED_BY_EVIDENCE'
    # A second, independently admitted source for the same fact conflicts.
    other_root = tmp_path / 'other'; other_root.mkdir()
    other, _, _, _ = _fixture(other_root, '2025-H1', 41)
    other['evidence_subdir'] = 'other/' + other['evidence_subdir']
    conflicted = official_h1_ttm_features(ticker='PNJ', rows=rows + [other], cutoff='2026-11-24T09:04:00+00:00', evidence_root=tmp_path)
    assert 'OFFICIAL_H1_OPERAND_CONFLICT:2025-H1' in conflicted['attributable_net_income_ttm']['reason_codes']


# --- Real-shaped (still synthetic) retained readings: HPG-like page layout -------------
# Two columns read as printed (current/comparative), the current column's period stated by
# the shared caption (one reader leaves it null, the other copies the caption), and the
# outline enumerator from the numbering column included by only one reader.
_ENUMERATORS = {"10": "3.", "60": "17.", "61": "17.1"}


def _real_shape(directory, row, proof, *, enumerators=("", None), periods=(None, "caption"), labels=(None, None)):
    for index in (0, 1):
        def change(raw, i=index):
            table = raw['table']
            base = table['rows'][0]
            code = base['line_code_literal']
            prefix = {None: _ENUMERATORS[code] + ' ', '': ''}.get(enumerators[i], (enumerators[i] or '') + ' ')
            current = {'caption': table['period_caption_literal']}.get(periods[i], periods[i])
            table['columns'] = [
                {'column_id': 'c1', 'label_literal': 'Kỳ này', 'reporting_period': current, 'role': 'current'},
                {'column_id': 'c2', 'label_literal': 'Kỳ trước', 'reporting_period': None, 'role': 'comparative'}]
            table['rows'] = [
                {'line_code_literal': code, 'row_label_literal': prefix + (labels[i] or base['row_label_literal']),
                 'cells': [{**base['cells'][0], 'column_id': 'c1'},
                           {'column_id': 'c2', 'raw_value_literal': '6.189.851.834.853', 'sign_literal': 'unsigned', 'uncertainty': []}]},
                {'line_code_literal': '62', 'row_label_literal': '17.2 Lợi nhuận/(Lỗ) sau thuế của cổ đông không kiểm soát',
                 'cells': [{'column_id': 'c1', 'raw_value_literal': '1.094.513.836', 'sign_literal': 'parentheses', 'uncertainty': []},
                           {'column_id': 'c2', 'raw_value_literal': '13.557.615.464', 'sign_literal': 'unsigned', 'uncertainty': []}]}]
        _change_reader(directory, row, proof, change, index=index)
    row.update(column_id='c1', current_period_label='Kỳ này')


@pytest.mark.parametrize('metric', ['revenue', 'net_income', 'attributable_net_income'])
def test_real_shaped_retained_proof_replays_through_common_admission(tmp_path, metric):
    row, context, directory, proof = _fixture(tmp_path, '2025-H1', 7600771906152, metric)
    _real_shape(directory, row, proof)
    retained = admit_retained_financial_fact(row, evidence_root=tmp_path, registry=context['registry'])
    assert retained['state'] == 'ADMITTED', retained
    assert retained['admission_basis'] == dual.EVIDENCE_TIER
    assert retained['evidence_classification']['pit_backtest_eligible'] is False
    assert retained['evidence_classification']['authority_effect'] == 'OFFLINE_RESEARCH_ONLY'


def test_outline_enumerator_split_keeps_text_verbatim():
    assert dual.split_outline_enumerator('17.1 Lợi nhuận sau thuế') == ('17.1', 'Lợi nhuận sau thuế')
    assert dual.split_outline_enumerator('18 Lãi cơ bản') == ('18', 'Lãi cơ bản')
    assert dual.split_outline_enumerator('3. Doanh thu') == ('3.', 'Doanh thu')
    assert dual.split_outline_enumerator('2025 revenue') == (None, '2025 revenue')
    assert dual.split_outline_enumerator('Doanh thu 10') == (None, 'Doanh thu 10')


@pytest.mark.parametrize('kwargs', [
    {'enumerators': ('17.1', '17.2')},                               # both printed, disagree
    {'labels': (None, 'Lợi nhuận khác')},                            # line item text differs
    {'periods': (None, 'Cho kỳ hoạt động 6 tháng kết thúc ngày 30 tháng 6 năm 2024')},  # one non-caption period
])
def test_real_shaped_literal_disagreement_still_blocks(tmp_path, kwargs):
    row, context, directory, proof = _fixture(tmp_path, '2025-H1', 7600771906152)
    _real_shape(directory, row, proof, **kwargs)
    assert 'DUAL_READER_LITERAL_DISAGREEMENT' in _pure(row, context, directory)['reason_codes']


def test_agreed_column_period_must_still_be_the_fact_period(tmp_path):
    row, context, directory, proof = _fixture(tmp_path, '2025-H1', 7600771906152)
    other = 'Cho kỳ hoạt động 6 tháng kết thúc ngày 30 tháng 6 năm 2024'
    _real_shape(directory, row, proof, periods=(other, other))
    assert 'DUAL_READER_SEMANTIC_BINDING_MISMATCH' in _pure(row, context, directory)['reason_codes']


def test_row_label_with_enumerator_is_not_the_bound_label(tmp_path):
    row, context, directory, proof = _fixture(tmp_path, '2025-H1', 7600771906152)
    _real_shape(directory, row, proof)
    row['raw_row_label'] = '17.1 ' + row['raw_row_label']
    row['source_span']['text'] = row['raw_row_label'] + ' ' + row['raw_value_text']
    assert 'DUAL_READER_SEMANTIC_BINDING_MISMATCH' in _pure(row, context, directory)['reason_codes']


def _ocr_page_proof(monkeypatch, row):
    from stocklookup_core.evidence import official_ocr_layout_proof as ocr
    sha = row['document_sha256']
    monkeypatch.setitem(ocr.LAYOUT_PROOFS, sha, {'ticker': row['ticker'], 'reporting_period': row['reporting_period'],
        'statement_scope': 'consolidated', 'layout': 'SYNTHETIC_TEST_ONLY', 'statement_pages': (1,)})
    body = {'contract_version': ocr.CONTRACT_VERSION, 'document_sha256': sha, 'layout': 'SYNTHETIC_TEST_ONLY',
            'engine_version': 'synthetic', 'ocr_config': {}, 'pages': {}}
    proof = {**body, 'proof_sha256': _sha(ocr.canonical_json(body).encode('utf-8'))}
    row['ocr_layout_proof'] = {'contract_version': ocr.CONTRACT_VERSION, 'proof_sha256': proof['proof_sha256'],
                               'relative_path': ocr.PROOF_DIR + '/synthetic.json'}
    return proof


def test_dual_row_reuses_ocr_page_proof_only_for_document_text(tmp_path, monkeypatch):
    row, context, directory, proof = _fixture(tmp_path, '2025-H1', 7600771906152)
    _real_shape(directory, row, proof)
    ocr_proof = _ocr_page_proof(monkeypatch, row)
    loaded = dual.load_retained_dual_reader_proof(row, directory)
    admitted = admit_official_financial_fact(row, dual_reader_proof=loaded, ocr_layout_proof=ocr_proof, **context)
    assert admitted['state'] == 'ADMITTED' and admitted['admission_basis'] == dual.EVIDENCE_TIER, admitted
    # The reused page proof keeps its own identity and scope gates.
    forged = {**ocr_proof, 'engine_version': 'changed'}
    result = admit_official_financial_fact(row, dual_reader_proof=loaded, ocr_layout_proof=forged, **context)
    assert result['state'] == 'BLOCKED' and 'OCR_PROOF_HASH_MISMATCH' in result['reason_codes']
    missing = admit_official_financial_fact(row, dual_reader_proof=loaded, **context)
    assert missing['state'] != 'ADMITTED' and 'OCR_LAYOUT_PROOF_UNAVAILABLE' in missing['reason_codes']
    # Without a valid dual reading the OCR row proof is required again.
    invalid = admit_official_financial_fact(row, ocr_layout_proof=ocr_proof, **context)
    assert invalid['state'] == 'BLOCKED' and 'ROW_PROOF_MISSING' in invalid['reason_codes'], invalid


def test_real_shaped_rows_feed_h1_bridge_for_codes_60_and_61(tmp_path, monkeypatch):
    from stocklookup_core.financial.financial_analysis_engine_v2 import official_h1_ttm_features
    import stocklookup_core.evidence.official_document_qualification as owner
    rows, registry = [], None
    values = {('2025', 'net_income'): 100, ('2026-H1', 'net_income'): 60, ('2025-H1', 'net_income'): 40,
              ('2025', 'attributable_net_income'): 90, ('2026-H1', 'attributable_net_income'): 55,
              ('2025-H1', 'attributable_net_income'): 35}
    for (period, metric), value in values.items():
        row, context, directory, proof = _fixture(tmp_path, period, value, metric)
        if period == '2025-H1':
            _real_shape(directory, row, proof)
        rows.append(row); registry = context['registry']
    monkeypatch.setattr(owner, 'load_registry', lambda: registry)
    result = official_h1_ttm_features(ticker='PNJ', rows=rows, cutoff='2026-11-24T09:04:00+00:00', evidence_root=tmp_path)
    for fid, expected, attribution in (('net_income_ttm', 120, 'TOTAL_PROFIT_AFTER_TAX_INCLUDING_NCI'),
                                       ('attributable_net_income_ttm', 110, 'PARENT_ATTRIBUTABLE')):
        feature = result[fid]
        assert feature['fitness'] == 'READY' and feature['value'] == expected, feature
        assert feature['earnings_attribution'] == attribution
        assert feature['authority_effect'] == 'OFFLINE_RESEARCH_ONLY' and feature['pit_backtest_eligible'] is False
        prior = [p for p in feature['provider_source_provenance'] if p['reporting_period'] == '2025-H1']
        assert prior and prior[0]['evidence_tier'] == dual.EVIDENCE_TIER


# --- Annual B 02 - DN/HN shape (PNJ-like, still synthetic): owner-approved rules 1-3 ----------
_YEARLESS_CAPTION = 'Năm tài chính kết thúc ngày 31 tháng 12 năm'
_COLUMN_PERIOD = 'Năm tài chính kết thúc ngày 31 tháng 12 năm 2025'


def _annual_shape(directory, row, proof, *, labels=('2025', '2025 VND'), unit='VND', caption=_YEARLESS_CAPTION,
                  periods=(_COLUMN_PERIOD, _COLUMN_PERIOD), roles=('current', 'current')):
    for index in (0, 1):
        def change(raw, i=index):
            table = raw['table']
            table.update(currency_unit_literal=unit, period_caption_literal=caption)
            table['columns'] = [
                {'column_id': 'c1', 'label_literal': labels[i], 'reporting_period': periods[i], 'role': roles[i]},
                {'column_id': 'c2', 'label_literal': labels[i].replace('2025', '2024'),
                 'reporting_period': _COLUMN_PERIOD.replace('2025', '2024'), 'role': 'comparative'}]
            base = table['rows'][0]
            base['cells'] = [{**base['cells'][0], 'column_id': 'c1'},
                             {'column_id': 'c2', 'raw_value_literal': '2.112.916.282.946', 'sign_literal': 'unsigned', 'uncertainty': []}]
        _change_reader(directory, row, proof, change, index=index)
    row.update(column_id='c1', current_period_label=min(labels, key=len))


@pytest.mark.parametrize('metric', ['revenue', 'net_income', 'attributable_net_income'])
def test_annual_trailing_unit_label_yearless_caption_and_bare_vnd_admit(tmp_path, metric):
    row, context, directory, proof = _fixture(tmp_path, '2025', 2828497462890, metric)
    _annual_shape(directory, row, proof)
    retained = admit_retained_financial_fact(row, evidence_root=tmp_path, registry=context['registry'])
    assert retained['state'] == 'ADMITTED' and retained['admission_basis'] == dual.EVIDENCE_TIER, retained
    assert retained['evidence_classification']['literal_normalizations'] == [{
        'field': 'column.label_literal', 'column_id': 'c1', 'reader_literals': ['2025', '2025 VND'],
        'agreed': '2025', 'rule': 'TRAILING_CURRENCY_UNIT_TOKEN'}]


def test_identical_annual_labels_record_no_normalization(tmp_path):
    row, context, directory, proof = _fixture(tmp_path, '2025', 2828497462890)
    _annual_shape(directory, row, proof, labels=('2025', '2025'))
    result = _pure(row, context, directory)
    assert result['state'] == 'ADMITTED', result
    assert 'literal_normalizations' not in result['evidence_classification']


@pytest.mark.parametrize('labels', [('2025', '2025 USD'), ('2025', '2024'), ('2025', 'VND 2025'),
                                    ('2025', '2025 VND VND'), ('2025', '2025VND'), ('2025', '2025 vnd')])
def test_column_label_rule_one_only_accepts_trailing_agreed_unit(tmp_path, labels):
    row, context, directory, proof = _fixture(tmp_path, '2025', 2828497462890)
    _annual_shape(directory, row, proof, labels=labels)
    assert 'DUAL_READER_LITERAL_DISAGREEMENT' in _pure(row, context, directory)['reason_codes']


@pytest.mark.parametrize('case', ['column_year_mismatch', 'metadata_period_mismatch', 'role_not_current',
                                  'no_period_anywhere'])
def test_yearless_caption_needs_current_column_period_matching_fact_and_metadata(tmp_path, case):
    row, context, directory, proof = _fixture(tmp_path, '2025', 2828497462890)
    if case == 'column_year_mismatch':
        _annual_shape(directory, row, proof, labels=('2024', '2024 VND'), periods=(None, None))
        row['current_period_label'] = '2024'
    elif case == 'metadata_period_mismatch':
        _annual_shape(directory, row, proof, periods=(None, None))
        row['document_metadata']['metadata_claims']['reporting_period']['value'] = '2024'
    elif case == 'role_not_current':
        _annual_shape(directory, row, proof, roles=('unknown', 'unknown'))
    else:
        _annual_shape(directory, row, proof, labels=('Năm nay', 'Năm nay VND'), periods=(None, None))
        row['current_period_label'] = 'Năm nay'
    result = _pure(row, context, directory)
    assert result['state'] == 'BLOCKED'
    assert ('DUAL_READER_SEMANTIC_BINDING_MISMATCH' in result['reason_codes']
            or 'DUAL_READER_CURRENT_COLUMN_NOT_EXPLICIT' in result['reason_codes']), result


@pytest.mark.parametrize('unit', ['VNĐ triệu', 'Triệu VND', 'Nghìn VND', 'vnd', 'VND ', 'USD', 'VND/USD'])
def test_only_whole_bare_vnd_is_added_other_units_keep_existing_handling(tmp_path, unit):
    row, context, directory, proof = _fixture(tmp_path, '2025', 2828497462890)
    _annual_shape(directory, row, proof, labels=('2025', '2025'), unit=unit)
    assert 'DUAL_READER_CURRENCY_UNIT_MISMATCH' in _pure(row, context, directory)['reason_codes']


def test_bare_vnd_mapping_is_single_and_delegates_otherwise():
    from stocklookup_core.evidence.financial_statement_unit_resolution import parse_explicit_unit_declaration as parse
    assert dual._unit('VND', parse)['currency'] == 'VND' and dual._unit('VND', parse)['unit_scale'] == 1
    for literal in ('Đơn vị: VND', 'Đơn vị: Triệu VND', 'Nghìn VND', 'VNĐ triệu', 'vnd'):
        assert dual._unit(literal, parse) == parse(literal)
    assert dual._unit('Đơn vị: VND', parse)['unit_scale'] == 1


# --- Form reference dash variants (Head Leader decision): identity matching only ----------------
def _set_form(directory, row, proof, forms):
    for index in (0, 1):
        _change_reader(directory, row, proof,
                       lambda raw, i=index: raw['table'].update(form_reference_literal=forms[i]), index=index)
    row['form_reference_literal'] = forms[0]


@pytest.mark.parametrize('form', ['Mẫu số B 02 – DN/HN', 'Mẫu số B 02 — DN/HN', 'Mẫu số B 02a‐DN/HN',
                                  'MẪU SỐ B 02a ‑ DN/HN'])
def test_form_reference_dash_variants_match_and_are_recorded(tmp_path, form):
    row, context, directory, proof = _fixture(tmp_path, '2025', 2828497462890)
    _annual_shape(directory, row, proof)
    _set_form(directory, row, proof, (form, form))
    result = admit_retained_financial_fact(row, evidence_root=tmp_path, registry=context['registry'])
    assert result['state'] == 'ADMITTED', result
    recorded = [n for n in result['evidence_classification']['literal_normalizations']
                if n['rule'] == 'FORM_REFERENCE_DASH_VARIANT']
    assert recorded == [{'field': 'form_reference_literal', 'agreed': form,
                         'matched_as': recorded[0]['matched_as'], 'rule': 'FORM_REFERENCE_DASH_VARIANT'}]
    assert '-DN/HN' in recorded[0]['matched_as']


def test_ascii_form_records_no_dash_normalization(tmp_path):
    row, context, directory, proof = _fixture(tmp_path, '2025', 2828497462890)
    _annual_shape(directory, row, proof, labels=('2025', '2025'))
    _set_form(directory, row, proof, ('Mẫu số B 02 - DN/HN', 'Mẫu số B 02 - DN/HN'))
    result = _pure(row, context, directory)
    assert result['state'] == 'ADMITTED' and 'literal_normalizations' not in result['evidence_classification'], result


@pytest.mark.parametrize('form', ['Mẫu số B 03 – DN/HN', 'Mẫu số B 02 – DN', 'Mẫu số B 02 – TCTD/HN',
                                  'Mẫu số B 02b – DN/HN', 'Mẫu số B 02 ~ DN/HN', 'Mẫu số B 02 − DN/HN',
                                  'Mẫu số B 02 DN/HN'])
def test_wrong_form_letters_codes_or_other_marks_stay_blocked(tmp_path, form):
    row, context, directory, proof = _fixture(tmp_path, '2025', 2828497462890)
    _annual_shape(directory, row, proof, labels=('2025', '2025'))
    _set_form(directory, row, proof, (form, form))
    assert 'DUAL_READER_ACCOUNTING_FORM_OR_ROW_IDENTITY_UNSUPPORTED' in _pure(row, context, directory)['reason_codes']


def test_reader_form_literals_must_still_agree_exactly(tmp_path):
    row, context, directory, proof = _fixture(tmp_path, '2025', 2828497462890)
    _annual_shape(directory, row, proof, labels=('2025', '2025'))
    _set_form(directory, row, proof, ('Mẫu số B 02 – DN/HN', 'Mẫu số B 02 - DN/HN'))
    assert 'DUAL_READER_LITERAL_DISAGREEMENT' in _pure(row, context, directory)['reason_codes']


@pytest.mark.parametrize('periods', [(None, None), (_YEARLESS_CAPTION, _YEARLESS_CAPTION)])
def test_yearless_caption_resolved_period_is_reused_for_caption_bound_column(tmp_path, periods):
    row, context, directory, proof = _fixture(tmp_path, '2025', 123)
    _annual_shape(directory, row, proof, labels=('2025', '2025'), periods=periods)
    result = _pure(row, context, directory)
    assert result['state'] == 'ADMITTED', result


def test_explicit_contradictory_column_period_still_blocks_after_caption_resolution(tmp_path):
    row, context, directory, proof = _fixture(tmp_path, '2025', 123)
    _annual_shape(directory, row, proof, labels=('2025', '2025'), periods=('2024', '2024'))
    assert 'DUAL_READER_SEMANTIC_BINDING_MISMATCH' in _pure(row, context, directory)['reason_codes']


def test_printed_page_exact_trang_prefix_admits(tmp_path):
    row, context, directory, proof = _fixture(tmp_path)
    _change_reader(directory, row, proof, lambda raw: raw['input'].update(printed_page='Trang 1'))
    result = _pure(row, context, directory)
    assert result['state'] == 'ADMITTED', result
    assert result['evidence_classification']['literal_normalizations'][0]['rule'] == 'LEADING_TRANG_PAGE_PREFIX'


@pytest.mark.parametrize('literal', ['trang 1', 'Trang  1', 'Trang 01', 'Trang 2', 'Trang 1 ', 'Trang Trang 1'])
def test_printed_page_near_miss_still_refused(tmp_path, literal):
    row, context, directory, proof = _fixture(tmp_path)
    _change_reader(directory, row, proof, lambda raw: raw['input'].update(printed_page=literal))
    assert 'DUAL_READER_INPUT_BINDING_MISMATCH' in _pure(row, context, directory)['reason_codes']


@pytest.mark.parametrize('reader', [0, 1])
def test_form_circular_suffix_admits_and_preserves_raw(tmp_path, reader):
    row, context, directory, proof = _fixture(tmp_path)
    form = row['form_reference_literal']
    _change_reader(directory, row, proof, lambda raw: raw['table'].update(
        form_reference_literal=form + '\nThông tư số 43/2026/TT-BTC'), index=reader)
    result = _pure(row, context, directory)
    assert result['state'] == 'ADMITTED', result
    assert result['evidence_classification']['literal_normalizations'][0]['rule'] == 'TRAILING_CIRCULAR_REFERENCE_LINE'


def test_missing_scope_against_explicit_scope_remains_literal_disagreement(tmp_path):
    row, context, directory, proof = _fixture(tmp_path)
    _change_reader(directory, row, proof, lambda raw: raw['table'].update(scope_literal=None))
    assert 'DUAL_READER_LITERAL_DISAGREEMENT' in _pure(row, context, directory)['reason_codes']


def _replay_metadata(row):
    metadata = row['document_metadata']
    document = metadata['document']
    row['document_metadata'] = qualify_document_metadata({
        'issuer_identity': metadata['issuer_identity'], 'entity_type': metadata['entity_type'],
        'document': {**document, 'sha256': document['document_sha256']},
        'metadata': {**metadata['metadata_claims'], **metadata['optional_metadata_claims']}})


def _unit_gap_fixture(tmp_path, period='2026-H1', *, missing_units=True, image_only=False):
    row, context, directory, proof = _fixture(tmp_path, period, image_only=image_only)
    for index in (0, 1):
        _change_reader(directory, row, proof, lambda raw: raw['table'].update(
            currency_unit_literal='Đơn vị tính: Đồng Việt Nam'), index=index)
    context['document_pages'][1] = context['document_pages'][1].replace('Unit: VND', 'garbled')
    from stocklookup_core.evidence.official_financial_assurance_evidence import resolve_native_document_assurance
    row['assurance_evidence'] = resolve_native_document_assurance(
        row['document_sha256'], context['document_pages'])
    if missing_units:
        for name in ('currency', 'unit_scale'):
            row['document_metadata']['metadata_claims'].pop(name)
        _replay_metadata(row)
    return row, context, directory, proof


@pytest.mark.parametrize('period', ['2025-H1', '2026-H1'])
@pytest.mark.parametrize('missing_units', [True, False])
def test_identical_reader_unit_waives_common_metadata_text_gate_only_after_full_verification(
        tmp_path, period, missing_units):
    row, context, directory, _ = _unit_gap_fixture(tmp_path, period, missing_units=missing_units)
    before = deepcopy(row), deepcopy(context)
    metadata = row['document_metadata']
    if missing_units:
        assert metadata['qualification_status'] == 'DOCUMENT_METADATA_BLOCKED'
        assert set(metadata['blockers']) == {'CURRENCY_MISSING', 'UNIT_SCALE_MISSING'}
    else:
        assert metadata['qualification_status'] == 'DOCUMENT_METADATA_QUALIFIED'
    result = _pure(row, context, directory)
    assert result['state'] == 'ADMITTED', result
    assert row['source_unit_scale'] == row['unit_scale'] == 1
    assert result['admission_basis'] == result['evidence_tier'] == dual.EVIDENCE_TIER
    assert result['evidence_classification']['authority_effect'] == 'OFFLINE_RESEARCH_ONLY'
    assert result['evidence_classification']['pit_backtest_eligible'] is False
    effective = deepcopy(row)
    for name, value in (('currency', 'VND'), ('unit_scale', 1)):
        effective['document_metadata']['metadata_claims'][name] = {'value': value, 'evidence_span': {
            'citation_id': 'effective', 'document_sha256': row['document_sha256'],
            'source_page': 1, 'text': 'Đơn vị tính: Đồng Việt Nam'}}
    _replay_metadata(effective)
    assert result['metadata_evidence_id'] == effective['document_metadata']['evidence_envelope_id']
    if missing_units:
        assert result['metadata_evidence_id'] != metadata['evidence_envelope_id']
    assert (row, context) == before


@pytest.mark.parametrize('case', ['reader_disagreement', 'non_vnd', 'fact_page', 'span_page',
    'reader_page', 'document_sha', 'proof_reference', 'no_dual', 'no_ocr_dual',
    'missing_scope', 'missing_period', 'stale_id', 'forged_status',
    'assurance', 'rights', 'source', 'cutoff', 'knowledge_floor'])
def test_statement_unit_waiver_refused_without_all_other_proofs(tmp_path, monkeypatch, case):
    row, context, directory, proof = _unit_gap_fixture(tmp_path)
    if case == 'reader_disagreement':
        _change_reader(directory, row, proof, lambda raw: raw['table'].update(
            currency_unit_literal='Đơn vị tính: Đồng Việt Nam '))
    elif case == 'non_vnd':
        for index in (0, 1):
            _change_reader(directory, row, proof, lambda raw: raw['table'].update(
                currency_unit_literal='Đơn vị tính: USD'), index=index)
    elif case == 'fact_page':
        row['source_page'] = 2
    elif case == 'span_page':
        row['source_span']['source_page'] = 2
    elif case == 'reader_page':
        _change_reader(directory, row, proof, lambda raw: raw['input'].update(source_page=2))
    elif case == 'document_sha':
        row['document_sha256'] = '0' * 64
    elif case == 'proof_reference':
        row['dual_reader_transcription']['proof_sha256'] = '0' * 64
    elif case in ('no_dual', 'no_ocr_dual'):
        row.pop('dual_reader_transcription')
        if case == 'no_ocr_dual':
            context['ocr_layout_proof'] = _ocr_page_proof(monkeypatch, row)
    elif case in ('missing_scope', 'missing_period'):
        name = 'statement_scope' if case == 'missing_scope' else 'reporting_period'
        row['document_metadata']['metadata_claims'].pop(name)
        _replay_metadata(row)
    elif case == 'stale_id':
        row['document_metadata']['evidence_envelope_id'] = '0' * 64
    elif case == 'forged_status':
        row['document_metadata']['qualification_status'] = 'DOCUMENT_METADATA_QUALIFIED'
    elif case == 'assurance':
        row['assurance_evidence'] = None
    elif case == 'rights':
        context['source_record']['rights_status'] = 'UNKNOWN'
    elif case == 'source':
        context['source_record']['canonical_url'] = context['source_record']['final_url'] = 'https://invalid.example/test.pdf'
    elif case == 'cutoff':
        context['cutoff'] = '2026-11-24T09:02:00+00:00'
    elif case == 'knowledge_floor':
        row['knowledge_available_at'] = '2026-11-24T09:01:00+00:00'
    result = _pure(row, context, directory)
    assert result['state'] != 'ADMITTED', (case, result)
    if case in ('reader_disagreement', 'non_vnd', 'reader_page', 'document_sha',
                'proof_reference', 'rights', 'knowledge_floor'):
        assert any(reason.startswith('DUAL_READER_') for reason in result['reason_codes']), result
    if case in ('no_dual', 'no_ocr_dual', 'stale_id', 'forged_status', 'missing_scope', 'missing_period'):
        assert 'DOCUMENT_METADATA_NOT_QUALIFIED' in result['reason_codes'], result


@pytest.mark.parametrize('text', ['Unit: USD', 'Unit: million VND'])
@pytest.mark.parametrize('location', ['selected_page', 'outside_selected_ocr_page'])
def test_statement_unit_waiver_rejects_contrary_retained_declarations(tmp_path, monkeypatch, text, location):
    row, context, directory, _ = _unit_gap_fixture(tmp_path)
    if location == 'selected_page':
        context['document_pages'][1] += '\n' + text
    else:
        proof = _ocr_page_proof(monkeypatch, row)
        _seal_ocr_pages(row, proof, {9: text})
        context['ocr_layout_proof'] = proof
        assert 9 not in context['document_pages']
    result = _pure(row, context, directory)
    assert result['state'] == 'BLOCKED', result
    assert 'DUAL_READER_STATEMENT_UNIT_CONFLICT' in result['reason_codes'], result


def test_statement_unit_waiver_rejects_contrary_metadata_value(tmp_path):
    row, context, directory, _ = _unit_gap_fixture(tmp_path, missing_units=False)
    row['document_metadata']['metadata_claims']['unit_scale']['value'] = 1000000
    _replay_metadata(row)
    result = _pure(row, context, directory)
    assert result['state'] == 'BLOCKED', result
    assert 'DUAL_READER_STATEMENT_UNIT_CONFLICT' in result['reason_codes'], result


def _seal_ocr_pages(row, proof, pages):
    from stocklookup_core.evidence import official_ocr_layout_proof as ocr
    proof['pages'] = {str(number): {'tokens': [
        {'text': line, 'raw_token_order': index, 'tsv_hierarchy': {'line_num': index}}
        for index, line in enumerate(text.splitlines(), 1)]} for number, text in pages.items()}
    body = {key: value for key, value in proof.items() if key != 'proof_sha256'}
    proof['proof_sha256'] = _sha(ocr.canonical_json(body).encode('utf-8'))
    row['ocr_layout_proof']['proof_sha256'] = proof['proof_sha256']


@pytest.mark.parametrize('metric', ['revenue', 'attributable_net_income'])
@pytest.mark.parametrize('case', ['ready', 'cutoff', 'wrong_root', 'pdf_hash', 'row_value',
                                  'missing_operand', 'native_proof_hash'])
def test_dual_h1_engine_replays_zero_native_proof_only_with_registered_builder(tmp_path, monkeypatch, metric, case):
    from stocklookup_core.financial.official_financial_pdf_page_evidence import build_artifact
    from stocklookup_core.evidence import official_document_qualification as owner
    from stocklookup_core.evidence import official_ocr_layout_proof as ocr
    from stocklookup_core.financial.financial_analysis_engine_v2 import official_h1_ttm_features
    from stocklookup_core.valuation import current_research_valuation_context as valuation

    rows, directories = [], []
    for period, value in [('2025', 100), ('2026-H1', 60), ('2025-H1', 40)]:
        row, context, directory, _ = _fixture(
            tmp_path, period, value, metric, native_text_override='unusable native text layer ' + period)
        proof = _ocr_page_proof(monkeypatch, row)
        _seal_ocr_pages(row, proof, context['document_pages'])
        source = context['source_record']
        native = build_artifact(document={**source, 'entity_type': 'corporate',
            'official_url': source['canonical_url'], 'retrieved_at': source['observed_at']},
            path=directory / 'fixture.pdf')
        assert not native['fact_candidates'] and not native['p3f13_panel_facts']
        proof['pages']['1']['native_failure_evidence'] = {
            'document_sha256': row['document_sha256'], 'candidate_count': 0,
            'trigger': 'EXPLICIT_OPT_IN_AFTER_NATIVE_ZERO_CANDIDATES',
            'native_artifact_identity': native['artifact_identity'],
            'native_page_text_sha256': {str(p['page_number']): owner._native_page_text_sha256(p['page_text'])
                                        for p in native['page_evidence']}}
        if case == 'native_proof_hash' and period == '2026-H1':
            proof['pages']['1']['native_failure_evidence']['native_artifact_identity'] = 'tampered'
        proof['proof_sha256'] = _sha(ocr.canonical_json(
            {k: v for k, v in proof.items() if k != 'proof_sha256'}).encode('utf8'))
        row['ocr_layout_proof']['proof_sha256'] = proof['proof_sha256']
        target = directory / row['ocr_layout_proof']['relative_path']
        target.parent.mkdir(exist_ok=True)
        target.write_bytes(_bytes(proof))
        rows.append(row)
        directories.append(directory)

    # Reproduce a fresh engine process, even if other tests imported the OCR runner.
    monkeypatch.setattr(owner, '_NATIVE_ARTIFACT_BUILDER', None)
    monkeypatch.setattr(owner, 'load_registry', lambda: context['registry'])
    controls = []
    for keep_ocr in (True, False):
        control = deepcopy(rows[0])
        control.pop('dual_reader_transcription')
        if not keep_ocr:
            control.pop('ocr_layout_proof')
        controls.append((control, owner.admit_retained_financial_fact(control, evidence_root=tmp_path)))
    if case == 'ready':
        # Same row, bytes and cutoff: only supplying the existing builder differs.
        assert owner.admit_retained_financial_fact(rows[0], evidence_root=tmp_path)['state'] == 'BLOCKED'
        assert owner.admit_retained_financial_fact(rows[0], evidence_root=tmp_path,
            native_artifact_builder=build_artifact)['state'] == 'ADMITTED'
    cutoff = '2026-11-24T09:02:00+00:00' if case == 'cutoff' else '2026-11-24T09:04:00+00:00'
    root = tmp_path / 'absent' if case == 'wrong_root' else tmp_path
    if case == 'pdf_hash':
        with (directories[1] / 'fixture.pdf').open('ab') as stream:
            stream.write(b'\n% tampered retained bytes\n')
    elif case == 'row_value':
        rows[1]['normalized_value'] += 1
    elif case == 'missing_operand':
        rows.pop(1)
    before = deepcopy(rows)
    fid = metric + '_ttm'
    # Core never imports the root builder: without the composition root's registration the
    # engine fails closed on the zero-native-candidate replay.
    unregistered = official_h1_ttm_features(ticker='PNJ', rows=rows, cutoff=cutoff, evidence_root=root)
    assert unregistered[fid]['fitness'] == 'BLOCKED_BY_EVIDENCE' and unregistered[fid]['value'] is None
    # The composition root (admission runner, Daily) registers the existing builder by importing
    # official_financial_ocr_table_evidence; reproduce exactly that registration.
    monkeypatch.setattr(owner, '_NATIVE_ARTIFACT_BUILDER', build_artifact)
    features = official_h1_ttm_features(ticker='PNJ', rows=rows, cutoff=cutoff, evidence_root=root)
    feature = features[fid]
    assert rows == before
    monkeypatch.setattr(owner, '_NATIVE_ARTIFACT_BUILDER', None)
    for control, original in controls:
        assert owner.admit_retained_financial_fact(control, evidence_root=tmp_path) == original
    selected = valuation._qualified_ttm(fid, {'features': features}, 'SYNTHETIC_DUAL_REPLAY')
    if case == 'ready':
        assert feature['fitness'] == 'READY' and feature['value'] == 120, feature
        assert selected['value'] == 120
        method = valuation._ttm_method(method_id='P/S_TTM' if metric == 'revenue' else 'P/E_TTM',
            metric=fid, ttm=selected, market_cap={'status': 'RESEARCH_USABLE', 'value': 1200,
                'currency': 'VND', 'scale': 'units'},
            share_class=valuation.share_basis_class({'research_proxy_eligible': True}),
            entity='corporate', earnings_state=None)
        assert method['value'] == 10, method
        assert method['status'] == 'RESEARCH_USABLE', method
    else:
        assert feature['fitness'] == 'BLOCKED_BY_EVIDENCE' and feature['value'] is None, feature
        assert selected is None


@pytest.mark.parametrize('period', ['2025-H1', '2026-H1'])
@pytest.mark.parametrize('contrary', [False, True])
def test_retained_loader_replays_dual_statement_unit_with_unreadable_ocr(tmp_path, monkeypatch, period, contrary):
    from stocklookup_core.evidence import official_ocr_layout_proof as ocr
    row, context, directory, _ = _unit_gap_fixture(tmp_path, period, image_only=True)
    proof = _ocr_page_proof(monkeypatch, row)
    # Register only this owned fixture; the loader and both verifiers run normally.
    monkeypatch.setitem(ocr.LAYOUT_PROOFS[row['document_sha256']], 'text_layer_verification', {
        'state': 'NONE_VERIFIED'})
    pages = {1: context['document_pages'][1]}
    if contrary:
        pages[9] = 'Unit: USD'  # retained proof page outside the loader's required set
    _seal_ocr_pages(row, proof, pages)
    target = directory / row['ocr_layout_proof']['relative_path']
    target.parent.mkdir(exist_ok=True)
    target.write_bytes(_bytes(proof))
    before = deepcopy(row)
    retained_paths = [directory / 'fixture.pdf', directory / 'official_document_acquisition_manifest.json',
                      target, *[path for path in (directory / dual.PROOF_DIR).iterdir() if path.is_file()]]
    retained_bytes = {path: path.read_bytes() for path in retained_paths}
    result = admit_retained_financial_fact(row, evidence_root=tmp_path, registry=context['registry'])
    if contrary:
        assert result['state'] == 'BLOCKED', result
        assert 'DUAL_READER_STATEMENT_UNIT_CONFLICT' in result['reason_codes'], result
    else:
        assert result['state'] == 'ADMITTED', result
        assert result['admission_basis'] == dual.EVIDENCE_TIER
        assert result['evidence_classification']['authority_effect'] == 'OFFLINE_RESEARCH_ONLY'
        assert result['evidence_classification']['pit_backtest_eligible'] is False
    assert row == before
    assert {path: path.read_bytes() for path in retained_paths} == retained_bytes


@pytest.mark.parametrize("label", ["06 tháng đầu năm 2026", "6 tháng đầu năm 2026"])
def test_h1_explicit_half_year_current_header_admits(tmp_path, label):
    row, context, directory, proof = _fixture(tmp_path, period="2026-H1")
    row["current_period_label"] = label
    def change(raw):
        raw["table"]["columns"][0].update(label_literal=label, reporting_period=label)
    for index in (0, 1):
        _change_reader(directory, row, proof, change, index=index)
    result = _pure(row, context, directory)
    assert result["state"] == "ADMITTED", result["reason_codes"]


@pytest.mark.parametrize("period,label", [
    ("2026-H1", "06 tháng đầu năm 2025"),   # another year's half-year header
    ("2026-H1", "06 tháng cuối năm 2026"),  # not the first half
    ("2026-H1", "9 tháng đầu năm 2026"),    # not a half year
    ("2025", "06 tháng đầu năm 2025"),      # annual fact never takes an H1 header
])
def test_h1_half_year_header_rule_is_exact(tmp_path, period, label):
    row, context, directory, proof = _fixture(tmp_path, period=period)
    row["current_period_label"] = label
    def change(raw):
        raw["table"]["columns"][0].update(label_literal=label, reporting_period=label)
    for index in (0, 1):
        _change_reader(directory, row, proof, change, index=index)
    result = _pure(row, context, directory)
    assert result["state"] != "ADMITTED"
    assert set(result["reason_codes"]) & {"DUAL_READER_CURRENT_COLUMN_NOT_EXPLICIT",
                                          "DUAL_READER_SEMANTIC_BINDING_MISMATCH"}, result["reason_codes"]


@pytest.mark.parametrize("literal,expected", [
    ("06 tháng đầu năm 2026", "2026-H1"), ("6 tháng đầu năm 2025", "2025-H1"),
    ("Cho kỳ kế toán 06 tháng đầu năm 2025", "2025-H1"),
    ("06 tháng cuối năm 2026", None), ("9 tháng đầu năm 2026", None),
    ("06 tháng đầu năm 2025 (Trình bày lại)", None), ("Cho kỳ 06 tháng đầu năm 2025", None), (None, None),
    ("For the 6-month period ended 30 June 2025", "2025-H1"), ("6-month period ended 30 June 2026", "2026-H1"),
    ("For the 6-month period ended 30 September 2025", None), ("For the 9-month period ended 30 June 2025", None),
    ("For the 6-month period ended 30 June 2025 (restated)", None),
])
def test_vn_first_half_period_literal_is_exact(literal, expected):
    assert dual.vn_first_half_period(literal) == expected


@pytest.mark.parametrize("metric,label,supported", [
    ("attributable_net_income", "Net profit after tax attributable to the parent entity", True),
    ("attributable_net_income", "Profit after tax attributable to Parent Company", True),
    ("attributable_net_income", "Net profit after tax attributable to non-controlling interests", False),
    ("attributable_net_income", "Net profit after tax attributable to the parent's non-controlling interests", False),
    ("net_income", "Net profit after tax attributable to the parent entity", False),
])
def test_english_parent_attributable_row_label_is_exact(metric, label, supported):
    from stocklookup_core.evidence.financial_row_identity import row_label_supports_metric
    assert row_label_supports_metric(metric, label) is supported


def test_h1_vietnamese_caption_and_header_bind_the_same_half_year(tmp_path):
    row, context, directory, proof = _fixture(tmp_path, period="2026-H1")
    label = "06 tháng đầu năm 2026"
    row["current_period_label"] = label
    def change(raw):
        raw["table"]["period_caption_literal"] = "Cho kỳ kế toán 06 tháng đầu năm 2026"
        raw["table"]["columns"][0].update(label_literal=label, reporting_period=label)
    for index in (0, 1):
        _change_reader(directory, row, proof, change, index=index)
    assert _pure(row, context, directory)["state"] == "ADMITTED"
    def contrary(raw):
        raw["table"]["period_caption_literal"] = "Cho kỳ kế toán 06 tháng đầu năm 2025"
    for index in (0, 1):
        _change_reader(directory, row, proof, contrary, index=index)
    assert "DUAL_READER_SEMANTIC_BINDING_MISMATCH" in _pure(row, context, directory)["reason_codes"]


@pytest.mark.parametrize("raw,sign,expected", [
    ("603.917.668.121", "parentheses", "(603.917.668.121)"),
    ("(603.917.668.121)", "parentheses", "(603.917.668.121)"),
    ("603.917.668.121", "unsigned", "603.917.668.121"),
    ("(603.917.668.121)", "unsigned", None),
    ("603.917.668.121)", "parentheses", None),
    ("-603.917.668.121", "minus", None),
    ("603.917.668.121", None, None),
    ("", "parentheses", None),
])
def test_signed_cell_literal_is_exact(raw, sign, expected):
    assert dual.signed_cell_literal(raw, sign) == expected


def test_parenthesized_loss_admits_only_when_both_readers_record_it(tmp_path):
    row, context, directory, proof = _fixture(tmp_path, metric="attributable_net_income")
    digits = row["raw_value_text"].strip("()")
    row.update(raw_value_text="(" + digits + ")", normalized_value=-abs(row["normalized_value"]))
    if "value" in row:
        row["value"] = -abs(row["value"])
    row["source_span"]["text"] = row["raw_row_label"] + " " + row["raw_value_text"]
    def loss(raw):
        raw["table"]["rows"][0]["cells"][0].update(raw_value_literal=digits, sign_literal="parentheses")
    for index in (0, 1):
        _change_reader(directory, row, proof, loss, index=index)
    result = _pure(row, context, directory)
    assert result["state"] == "ADMITTED", result["reason_codes"]
    def unsigned(raw):
        raw["table"]["rows"][0]["cells"][0].update(sign_literal="unsigned")
    _change_reader(directory, row, proof, unsigned, index=1)
    assert _pure(row, context, directory)["state"] != "ADMITTED"


def test_chatgpt_alias_and_exact_reader_filename_replay(tmp_path):
    row, context, directory, proof = _fixture(tmp_path)
    _change_reader(directory, row, proof, lambda r: r.update(model_family="anthropic-claude"), index=0)
    _change_reader(directory, row, proof, lambda r: r.update(model_family="openai-chatgpt"))
    old = directory / proof["readings"][1]["relative_path"]
    relative = dual.PROOF_DIR + "/chatgpt/chatgpt-reader.raw.json"
    new = directory / relative
    new.parent.mkdir(parents=True)
    new.write_bytes(old.read_bytes())
    proof["readings"][1]["relative_path"] = relative
    _seal(directory, row, proof)
    assert _pure(row, context, directory)["state"] == "ADMITTED"
    # ChatGPT and Codex are the same GPT family, not independent families.
    _change_reader(directory, row, proof, lambda r: r.update(model_family="codex"), index=0)
    assert "DUAL_READER_DIFFERENT_MODEL_FAMILIES_REQUIRED" in _pure(row, context, directory)["reason_codes"]
    _change_reader(directory, row, proof, lambda r: r.update(model_family="openai-chatgpt-other"))
    assert "DUAL_READER_READER_CONTRACT_OR_FAMILY_UNKNOWN" in _pure(row, context, directory)["reason_codes"]


def test_extra_unselected_notes_column_does_not_disagree_with_selected_fact(tmp_path):
    row, context, directory, proof = _fixture(tmp_path)
    def extra(raw):
        raw["table"]["columns"].append({"column_id": "c3", "label_literal": "Thuyết minh",
                                          "reporting_period": None, "role": "unknown"})
        raw["table"]["rows"][0]["cells"].append({"column_id": "c3", "raw_value_literal": "",
                                                   "sign_literal": "unsigned", "uncertainty": []})
    _change_reader(directory, row, proof, extra)
    assert _pure(row, context, directory)["state"] == "ADMITTED"
    # Selected-column duplicates still fail even if empty.
    def duplicate(raw):
        raw["table"]["rows"][0]["cells"].append({"column_id": row["column_id"],
            "raw_value_literal": "", "sign_literal": "unsigned", "uncertainty": []})
    _change_reader(directory, row, proof, duplicate)
    assert "DUAL_READER_CELL_AMBIGUOUS" in _pure(row, context, directory)["reason_codes"]


def test_scope_literal_and_independent_column_period_remain_exact(tmp_path):
    row, context, directory, proof = _fixture(tmp_path)
    _change_reader(directory, row, proof, lambda r: r["table"].update(scope_literal="interim consolidated"))
    assert "DUAL_READER_LITERAL_DISAGREEMENT" in _pure(row, context, directory)["reason_codes"]
    def column_disagreement(raw):
        raw["table"]["scope_literal"] = "consolidated"
        raw["table"]["columns"][0]["reporting_period"] = "six months ended 30 June 2025"
    _change_reader(directory, row, proof, column_disagreement)
    assert "DUAL_READER_LITERAL_DISAGREEMENT" in _pure(row, context, directory)["reason_codes"]


def test_absent_form_reference_never_inferred_from_agreed_numbers(tmp_path):
    row, context, directory, proof = _fixture(tmp_path)
    for index in (0, 1):
        _change_reader(directory, row, proof, lambda r: r["table"].update(form_reference_literal=None), index=index)
    result = _pure(row, context, directory)
    assert result["state"] == "BLOCKED"
    assert "DUAL_READER_MALFORMED_RETAINED_PROOF" in result["reason_codes"]


def _form_fixture(tmp_path, code="200", form="B02-CTCK/HN", period="2025"):
    from stocklookup_core.evidence.dual_reader_form_contract import FORM_ROWS
    row, context, directory, proof = _fixture(tmp_path, period=period)
    _, label, metric = next(r for r in FORM_ROWS[form] if r[0] == code)
    row.update(canonical_metric=metric, line_code=code, raw_row_label=label,
               form_reference_literal=form)
    row["source_span"]["text"] = label + " " + row["raw_value_text"]
    def change(raw):
        raw["table"]["form_reference_literal"] = form
        raw["table"]["rows"][0].update(line_code_literal=code, row_label_literal=label)
    for index in (0, 1):
        _change_reader(directory, row, proof, change, index=index)
    return row, context, directory, proof


def _verify_form(row, context, directory):
    from stocklookup_core.evidence.official_financial_period_identity import recognize_statement_period, recognize_scope
    from stocklookup_core.evidence.official_financial_value_evidence import parse_accounting_integer
    from stocklookup_core.evidence.financial_statement_unit_resolution import parse_explicit_unit_declaration
    return dual.verify_dual_reader_transcription(row, dual.load_retained_dual_reader_proof(row, directory),
        source_record=context["source_record"], retained_bytes=context["retained_bytes"],
        parse_amount=parse_accounting_integer, parse_unit=parse_explicit_unit_declaration,
        recognize_period=recognize_statement_period, recognize_scope=recognize_scope)


@pytest.mark.parametrize("case", ["valid", "pdf", "page", "image", "reader_hash", "literal", "other_ticker", "value", "pre_registration"])
def test_pan_exact_registered_headers_replay_without_arbitration(tmp_path, monkeypatch, case):
    from stocklookup_core.evidence import official_ocr_layout_proof as registry
    row, context, directory, proof = _fixture(tmp_path, ticker="PAN", source_url="https://pan-fixture.invalid/statement.pdf")
    literals = ["THE PAN GROUP JOINT STOCK COMPANY exact printed address",
                "THE PAN GROUP JOINT STOCK COMPANY"]
    row["issuer_literal"] = context["source_record"]["issuer_name"] = literals[0]
    for index, family in enumerate(("claude", "gpt")):
        def change(raw):
            raw.update(model_family=family, reader_id=family)
            raw["table"]["issuer_literal"] = literals[index]
        _change_reader(directory, row, proof, change, index=index)
    names = [{"literal": literal, "provenance": {
        "document_sha256": row["document_sha256"], "source_page": row["source_page"],
        "image_sha256": proof["page_image"]["sha256"],
        "reader_files": [{"relative_path": proof["readings"][i]["relative_path"],
                          "sha256": proof["readings"][i]["sha256"]}]}}
        for i, literal in enumerate(literals)]
    if case in {"pdf", "page", "image", "reader_hash", "literal"}:
        p = names[1]["provenance"]
        if case == "pdf": p["document_sha256"] = "0" * 64
        elif case == "page": p["source_page"] += 1
        elif case == "image": p["image_sha256"] = "0" * 64
        elif case == "reader_hash": p["reader_files"][0]["sha256"] = "0" * 64
        else: names[1]["literal"] += " unprinted"
    if case == "other_ticker": row["ticker"] = "PNJ"
    if case == "value":
        _change_reader(directory, row, proof,
            lambda raw: raw["table"]["rows"][0]["cells"][0].update(raw_value_literal="999"))
        names[1]["provenance"]["reader_files"][0]["sha256"] = proof["readings"][1]["sha256"]
    def load(role, **kwargs):
        assert role == "issuers" and kwargs["relative"] == "config/official_financial_issuers/r0003.json"
        return {"issuer_legal_names": {"PAN": {"exact": names}}, "review": {
            "recorded_at": "2026-11-25T00:00:00Z" if case == "pre_registration" else "2026-11-24T08:00:00Z"}}
    monkeypatch.setattr(registry, "load_registry_snapshot", load)
    result = _verify_form(row, context, directory)
    assert result["valid"] is (case == "valid")
    if case == "valid":
        assert result["issuer_identity_evidence"]["reader_literals"] == literals
        assert row["issuer_literal"] == literals[0]
    else:
        assert result["reason_codes"] == ["DUAL_READER_LITERAL_DISAGREEMENT"]


def _basis_note(row, context, directory, proof):
    from stocklookup_core.evidence.dual_reader_form_contract import _BASIS_NOTES
    note_form, header, label, quote, caption = _BASIS_NOTES[(row["form_reference_literal"], row["reporting_period"])]
    image = {**proof["page_image"], "source_page": 2, "printed_page": "2"}
    context["source_record"]["page_image_bindings"].append(image)
    refs = []
    for index in (0, 1):
        raw = json.loads((directory / proof["readings"][index]["relative_path"]).read_bytes())
        raw["input"].update(source_page=2, printed_page="2")
        raw["table"]["form_reference_literal"] = note_form
        raw["table"]["period_caption_literal"] = caption
        raw["table"]["columns"][0]["label_literal"] = header
        raw["table"]["rows"][0].update(line_code_literal=None, row_label_literal=label)
        raw["prose_observations"] = [{"quote_literal": quote, "uncertainty": []}]
        payload = _bytes(raw)
        relative = dual.PROOF_DIR + f"/note-reader-{index}.json"
        (directory / relative).write_bytes(payload)
        refs.append({**proof["readings"][index], "relative_path": relative, "sha256": _sha(payload)})
    proof["appropriation_note"] = {"page_image": image, "readings": refs}
    row["appropriation_basis"] = "PRE_FUND_APPROPRIATION_UNESTIMATED"
    _seal(directory, row, proof)


@pytest.mark.parametrize("form,period", [("B02-CTCK/HN", "2025"), ("B02a-CTCK/HN", "2026-H1")])
@pytest.mark.parametrize("code", ["90", "200", "202"])
def test_securities_exact_sealed_row_identities_at_verifier(tmp_path, form, period, code):
    row, context, directory, _ = _form_fixture(tmp_path, code, form, period)
    result = _verify_form(row, context, directory)
    assert result["valid"], result
    assert result["authority_effect"] == "OFFLINE_RESEARCH_ONLY"
    assert result["pit_backtest_eligible"] is False
    assert result["valuation_applicability"] == {"P/S": "NOT_APPLICABLE", "EV/EBITDA": "NOT_APPLICABLE"}
    # The common extension is bounded to SSI; this PNJ synthetic form fixture
    # cannot use it even with a valid form verifier result.
    common = _pure(row, context, directory)
    assert common["state"] != "ADMITTED"
    assert "METRIC_SOURCE_TEMPLATE_PROOF_UNAVAILABLE" in common["reason_codes"]


@pytest.mark.parametrize("case", ["missing", "claim_only", "mismatched", "note_value", "note_family",
                                   "note_time", "note_hash", "note_path", "restated", "note_image", "note_period", "note_scope"])
def test_ssi_201_basis_fail_closed(tmp_path, case):
    row, context, directory, proof = _form_fixture(tmp_path, "201")
    if case == "claim_only":
        row["appropriation_basis"] = "PRE_FUND_APPROPRIATION_UNESTIMATED"
    elif case != "missing":
        _basis_note(row, context, directory, proof)
        if case == "mismatched":
            row["appropriation_basis"] = "POST_FUND_APPROPRIATION"
        elif case == "note_image":
            context["source_record"]["page_image_bindings"].pop()
        elif case == "note_hash":
            (directory / proof["appropriation_note"]["readings"][0]["relative_path"]).write_bytes(b"tampered")
        elif case == "note_path":
            proof["appropriation_note"]["readings"][0]["relative_path"] = "../escape.json"
            _seal(directory, row, proof)
        else:
            ref = proof["appropriation_note"]["readings"][1]
            path = directory / ref["relative_path"]
            raw = json.loads(path.read_bytes())
            if case == "note_value":
                raw["table"]["rows"][0]["cells"][0]["raw_value_literal"] = "999"
            elif case == "note_family":
                raw["model_family"] = "openai-gpt"
            elif case == "note_time":
                raw["recorded_at"] = None
            elif case == "restated":
                raw["table"]["columns"][0]["label_literal"] += " (trình bày lại)"
            elif case == "note_period":
                raw["table"]["period_caption_literal"] = "financial year ended 31 December 2024"
            elif case == "note_scope":
                raw["table"]["scope_literal"] = "separate"
            payload = _bytes(raw)
            path.write_bytes(payload)
            ref["sha256"] = _sha(payload)
            _seal(directory, row, proof)
    result = _verify_form(row, context, directory)
    assert result["valid"] is False, result
    if case in {"missing", "claim_only"}:
        assert result["reason_codes"] == ["DUAL_READER_APPROPRIATION_BASIS_UNPROVEN"]
    elif case == "mismatched":
        assert result["reason_codes"] == ["DUAL_READER_APPROPRIATION_BASIS_MISMATCH"]


def test_ssi_201_source_bound_basis_is_returned_without_mutating_row(tmp_path):
    row, context, directory, proof = _form_fixture(tmp_path, "201")
    _basis_note(row, context, directory, proof)
    before = deepcopy(row)
    result = _verify_form(row, context, directory)
    assert result["valid"], result
    assert row == before
    basis = result["appropriation_basis"]
    assert basis["basis"] == row["appropriation_basis"]
    assert basis["document_sha256"] == row["document_sha256"]
    assert basis["reporting_vintage"] == "ORIGINAL_CURRENT_COLUMN"
    assert basis["raw_sha256"] == [r["sha256"] for r in proof["appropriation_note"]["readings"]]


@pytest.mark.parametrize("case", ["revenue", "corporate_code", "wrong_label", "single_family", "unit",
                                   "balance_sheet", "nine_month", "comparative", "wrong_form", "eps"])
def test_noncorporate_gate_retains_existing_restrictions(tmp_path, case):
    row, context, directory, proof = _form_fixture(tmp_path)
    if case == "revenue":
        row["canonical_metric"] = "revenue"
    elif case == "corporate_code":
        row.update(canonical_metric="net_income", line_code="60")
    elif case == "balance_sheet":
        row["statement_family"] = "balance_sheet"
    elif case == "nine_month":
        row["reporting_period"] = "2026-9M"
    def change(raw):
        if case == "corporate_code":
            raw["table"]["rows"][0]["line_code_literal"] = "60"
        elif case == "wrong_label":
            raw["table"]["rows"][0]["row_label_literal"] = "Lợi nhuận sau thuế"
        elif case == "single_family":
            raw["model_family"] = "openai-gpt"
        elif case == "unit":
            raw["table"]["currency_unit_literal"] = "Unit: million VND"
        elif case == "comparative":
            raw["table"]["columns"][0]["role"] = "comparative"
        elif case == "wrong_form":
            raw["table"]["form_reference_literal"] = "B02-CTCK"
        elif case == "eps":
            raw["table"]["rows"][0]["row_label_literal"] = "Lãi cơ bản trên mỗi cổ phiếu"
    for index in ((1,) if case == "single_family" else (0, 1)):
        _change_reader(directory, row, proof, change, index=index)
    assert _verify_form(row, context, directory)["valid"] is False


def test_evf_candidates_never_invent_a_form_code_or_parent_profit():
    from stocklookup_core.evidence.dual_reader_form_contract import EVF_CANDIDATE_ROWS, row_identity
    for code, label, metric in EVF_CANDIDATE_ROWS:
        assert metric.startswith("credit_")
        for form in (None, "B02-TCTD", "B02a-TCTD", "B02-CTCK/HN"):
            assert not row_identity(form, "income_statement", "2025", code, label, metric)
            assert not row_identity(form, "income_statement", "2025", code, label, "revenue")


def test_form_contract_rows_are_literal_extracts_from_the_sealed_readings():
    from pathlib import Path
    from stocklookup_core.evidence.dual_reader_form_contract import FORM_ROWS, EVF_CANDIDATE_ROWS
    extracts = json.loads((Path(__file__).parent / "fixtures/dual_reader_form_sealed_literals.json").read_bytes())
    for form, identities in FORM_ROWS.items():
        tables = [r["table"] for r in extracts["records"] if r["table"]["form_reference_literal"] == form]
        for code, label, _ in identities:
            assert all(any(r["line_code_literal"] == code and
                dual.split_outline_enumerator(r["row_label_literal"])[1] == label for r in t["rows"]) for t in tables)
            assert tables
    evf = [r["table"] for r in extracts["records"] if "EVF" in r["source_relative_path"]]
    assert len(evf) == 3
    for table in evf:
        assert table["form_reference_literal"] is None and table["scope_literal"] is None
        for code, label, _ in EVF_CANDIDATE_ROWS:
            assert any((r["line_code_literal"], r["row_label_literal"]) == (code, label) for r in table["rows"])


@pytest.mark.parametrize("period", ["2025", "2025-H1", "2026-H1"])
@pytest.mark.parametrize("metric", ["revenue", "net_income", "attributable_net_income"])
def test_corporate_admission_bytes_match_preextension_golden(tmp_path, period, metric):
    from pathlib import Path
    golden = json.loads((Path(__file__).parent / "fixtures/dual_reader_form_corporate_golden.json").read_bytes())
    row, context, directory, _ = _fixture(tmp_path, period=period, metric=metric)
    actual = {"verifier": _verify_form(row, context, directory), "common": _pure(row, context, directory)}
    assert _sha(_bytes(actual)) == golden["sha256"][period + ":" + metric]


def _ssi_common_fixture(tmp_path, period="2025", code="200", *, numeric_funds=False):
    """Sealed literals in OWNED synthetic proofs; never convert a cold raw file.

    PDF/image identities, provenance and timestamps below belong to the test,
    not to the issuer's actual documents or to the original cold readers.
    """
    from pathlib import Path
    from stocklookup_core.evidence.dual_reader_form_contract import FORM_ROWS
    key = {"2025": "SSI_2025_", "2025-H1": "SSI_2025H1_", "2026-H1": "SSI_2026H1_"}[period]
    extracts = json.loads((Path(__file__).parent / "fixtures/dual_reader_form_sealed_literals.json").read_bytes())
    table = deepcopy(next(r["table"] for r in extracts["records"] if key in r["source_relative_path"]))
    selected_row = next(r for r in table["rows"] if r["line_code_literal"] == code)
    column = next(c for c in table["columns"] if c["role"] == "current_period")
    cell = next(c for c in selected_row["cells"] if c["column_id"] == column["column_id"])
    if numeric_funds:
        # Current code 202 is a dash in the sealed extracts. This is an owned
        # numeric test value, never a conversion of that dash or an issuer fact.
        assert code == "202" and cell["raw_value_literal"] == "-"
        cell.update(raw_value_literal="123", sign_literal="unsigned", uncertainty=[])
    # Owned fixtures deliberately use the D2 schema. Original cold bytes stay immutable.
    column.update(role="current", reporting_period=None)
    raw = dual.signed_cell_literal(cell["raw_value_literal"], cell["sign_literal"])
    from stocklookup_core.evidence.official_financial_value_evidence import parse_accounting_integer
    row, context, directory, proof = _fixture(tmp_path, period=period, ticker="SSI")
    label = dual.split_outline_enumerator(selected_row["row_label_literal"])[1]
    metric = next(m for c, _, m in FORM_ROWS[table["form_reference_literal"]] if c == code)
    row.update(canonical_metric=metric, line_code=code, raw_row_label=label,
        raw_value_text=raw, normalized_value=123 if raw == "-" else parse_accounting_integer(raw),
        issuer_literal=table["issuer_literal"], form_reference_literal=table["form_reference_literal"],
        statement_title_literal=table["statement_title_literal"], column_id=column["column_id"],
        current_period_label=column["label_literal"])
    row["source_span"]["text"] = label + " " + raw
    context["source_record"]["issuer_name"] = row["issuer_literal"]
    table["columns"], table["rows"] = [column], [selected_row]
    selected_row["cells"] = [cell]
    for index in (0, 1):
        _change_reader(directory, row, proof, lambda r: r.update(table=deepcopy(table)), index=index)
    if code == "201" and period != "2025-H1":
        _basis_note(row, context, directory, proof)
    return row, context, directory, proof


@pytest.mark.parametrize("period,code", [(p, c) for p in ("2025", "2025-H1", "2026-H1")
    for c in ("90", "200", "202")] + [("2025", "201"), ("2026-H1", "201")])
def test_ssi_sealed_literals_common_admission(tmp_path, period, code):
    from types import SimpleNamespace
    from unittest.mock import patch
    row, context, directory, _ = _ssi_common_fixture(tmp_path, period, code, numeric_funds=code == "202")
    before = deepcopy(row)
    result = _pure(row, context, directory)
    assert result["state"] == "ADMITTED", result
    assert row == before
    classification = result["evidence_classification"]
    assert classification["authority_effect"] == "OFFLINE_RESEARCH_ONLY"
    assert classification["pit_backtest_eligible"] is False
    assert classification["form_identity_contract"] == "dual_reader_form_identity/v1"
    assert classification["valuation_applicability"]["P/S"] == "NOT_APPLICABLE"
    if code == "201":
        assert result["appropriation_basis"] == _verify_form(row, context, directory)["appropriation_basis"]
        assert classification["appropriation_basis"] == result["appropriation_basis"]
    else:
        assert "appropriation_basis" not in result
    # Exercise the retained entrypoint too. Only PDF text loading is stubbed;
    # hashes, manifest, raw/proof loading and every admission gate run normally.
    (directory / "official_document_acquisition_manifest.json").write_bytes(
        _bytes({"records": [context["source_record"]]}))
    pages = [SimpleNamespace(extract_text=lambda: context["document_pages"][1])]
    with patch.dict("sys.modules", {"pypdf": SimpleNamespace(PdfReader=lambda _: SimpleNamespace(pages=pages))}):
        retained = admit_retained_financial_fact(row, evidence_root=directory.parent, registry=context["registry"])
    assert retained == result


@pytest.mark.parametrize("case,reason", [
    ("missing_basis", "DUAL_READER_APPROPRIATION_BASIS_UNPROVEN"),
    ("mismatched_basis", "DUAL_READER_APPROPRIATION_BASIS_MISMATCH"),
    ("corporate_code", "DUAL_READER_ACCOUNTING_FORM_OR_ROW_IDENTITY_UNSUPPORTED"),
    ("single_family", "DUAL_READER_DIFFERENT_MODEL_FAMILIES_REQUIRED"),
    ("missing_proof", "DUAL_READER_RETAINED_PROOF_UNAVAILABLE"),
    ("prior_h1_basis", "DUAL_READER_APPROPRIATION_BASIS_UNPROVEN"),
    ("cutoff", "AFTER_KNOWLEDGE_CUTOFF"),
    ("assurance", "DOCUMENT_ASSURANCE_PROOF_MISSING"),
    ("conflict", "FACT_QUALIFICATION_BLOCKED"),
    ("rights", "DUAL_READER_RIGHTS_OR_INDEPENDENT_SOURCE_NOT_PROVEN"),
])
def test_ssi_common_admission_refuses_ineligible_proofs(tmp_path, case, reason):
    row, context, directory, proof = _ssi_common_fixture(tmp_path,
        "2025-H1" if case == "prior_h1_basis" else "2025", "201")
    if case == "missing_basis": row.pop("appropriation_basis")
    elif case == "mismatched_basis": row["appropriation_basis"] = "POST_FUND_APPROPRIATION"
    elif case == "prior_h1_basis": row["appropriation_basis"] = "PRE_FUND_APPROPRIATION_UNESTIMATED"
    elif case == "corporate_code":
        row.update(canonical_metric="net_income", line_code="60")
        for index in (0, 1):
            _change_reader(directory, row, proof,
                lambda r: r["table"]["rows"][0].update(line_code_literal="60"), index=index)
    elif case == "single_family":
        _change_reader(directory, row, proof, lambda r: r.update(model_family="openai-gpt"))
    elif case == "missing_proof":
        (directory / row["dual_reader_transcription"]["relative_path"]).unlink()
    elif case == "cutoff": context["cutoff"] = "2026-11-24T09:02:00+00:00"
    elif case == "assurance": row.pop("assurance_evidence")
    elif case == "conflict": row["conflicts"] = ["original/restated unresolved"]
    elif case == "rights": context["source_record"]["rights_status"] = "UNKNOWN"
    result = _pure(row, context, directory)
    assert result["state"] != "ADMITTED", result
    assert reason in result["reason_codes"], result
    assert "appropriation_basis" not in result


@pytest.mark.parametrize("intended_use", ["CANONICAL_CITATION", "VALUATION_INPUT_WHERE_METRIC_PERMITS", "PIT_BACKTEST", "PRODUCTION"])
def test_ssi_form_admission_is_research_only(tmp_path, intended_use):
    row, context, directory, _ = _ssi_common_fixture(tmp_path)
    result = _pure(row, {**context, "intended_use": intended_use}, directory)
    assert result["state"] != "ADMITTED"


@pytest.mark.parametrize("period", ["2025", "2025-H1", "2026-H1"])
def test_ssi_printed_fund_dash_is_never_zero(tmp_path, period):
    row, context, directory, _ = _ssi_common_fixture(tmp_path, period, "202")
    result = _pure(row, context, directory)
    assert result["state"] != "ADMITTED"
    assert "DUAL_READER_UNRESOLVED_CELL_UNCERTAINTY" in result["reason_codes"]
    assert "LITERAL_VALUE_NORMALIZATION_NOT_BOUND" in result["reason_codes"]


@pytest.mark.parametrize("case", ["wrong_year", "restated", "corporate", "wrong_form"])
def test_ssi_full_interim_header_extension_is_exact(tmp_path, case):
    row, context, directory, proof = _ssi_common_fixture(tmp_path, "2026-H1")
    if case == "wrong_year": row["current_period_label"] = row["current_period_label"].replace("2026", "2025")
    elif case == "restated": row["current_period_label"] += " (trình bày lại)"
    elif case == "corporate": row["form_reference_literal"] = "B02a-DN/HN"
    elif case == "wrong_form": row["form_reference_literal"] = "B02-CTCK/HN"
    for index in (0, 1):
        def change(raw):
            raw["table"]["columns"][0]["label_literal"] = row["current_period_label"]
            raw["table"]["form_reference_literal"] = row["form_reference_literal"]
        _change_reader(directory, row, proof, change, index=index)
    result = _pure(row, context, directory)
    assert "DUAL_READER_CURRENT_COLUMN_NOT_EXPLICIT" in result["reason_codes"], result


def _evf_derived_fixture(tmp_path, period="2025", code="XI"):
    """Sealed literals in OWNED conforming proofs, never converted sealed records.

    The explicit scope, recording times, source bindings and document/image bytes
    are synthetic prerequisites. Actual sealed EVF scope is null and stays blocked.
    """
    from pathlib import Path
    from stocklookup_core.evidence.dual_reader_form_contract import EVF_CANDIDATE_ROWS
    from stocklookup_core.evidence.official_financial_value_evidence import parse_accounting_integer
    extracts = json.loads((Path(__file__).parent / "fixtures/dual_reader_form_sealed_literals.json").read_bytes())
    key = {"2025": "EVF_2025_", "2025-H1": "EVF_2025H1_", "2026-H1": "EVF_2026H1_"}[period]
    table = deepcopy(next(r["table"] for r in extracts["records"] if key in r["source_relative_path"]))
    selected = next(r for r in table["rows"] if r["line_code_literal"] == code)
    column = next(c for c in table["columns"] if c["role"] == "current_period")
    cell = next(c for c in selected["cells"] if c["column_id"] == column["column_id"])
    row, context, directory, proof = _fixture(tmp_path, period=period)
    raw_value = dual.signed_cell_literal(cell["raw_value_literal"], cell["sign_literal"])
    row.update(ticker="EVF", canonical_metric=next(m for c, _, m in EVF_CANDIDATE_ROWS if c == code),
        line_code=code, raw_row_label=selected["row_label_literal"], raw_value_text=raw_value,
        normalized_value=parse_accounting_integer(raw_value) * 1000000, source_unit_scale=1000000,
        issuer_literal=table["issuer_literal"], statement_title_literal=table["statement_title_literal"],
        column_id=column["column_id"], current_period_label=column["label_literal"],
        form_reference_literal=None, form_identity_basis="DERIVED_FROM_STRUCTURE")
    row["source_span"]["text"] = row["raw_row_label"] + " " + raw_value
    row["document_metadata"].update(issuer_identity="EVF", entity_type="finance_company")
    _replay_metadata(row)
    context["source_record"].update(ticker="EVF", issuer_name=row["issuer_literal"])
    table["scope_literal"] = "consolidated"  # Owned prerequisite, not a sealed EVF observation.
    column.update(role="current", reporting_period=None)
    for i in (0, 1):
        _change_reader(directory, row, proof, lambda r: r.update(table=deepcopy(table)), index=i)
    return row, context, directory, proof


@pytest.mark.parametrize("period", ["2025", "2025-H1", "2026-H1"])
@pytest.mark.parametrize("code", ["I", "IX", "X", "XI", "XIII"])
def test_evf_derived_identity_from_sealed_literals(tmp_path, period, code):
    row, context, directory, _ = _evf_derived_fixture(tmp_path, period, code)
    before = deepcopy(row)
    result = _verify_form(row, context, directory)
    assert result["valid"], result
    assert row == before and row["form_reference_literal"] is None
    assert result["form_identity_basis"] == "DERIVED_FROM_STRUCTURE"
    provenance = result["form_identity_provenance"]
    assert len(provenance["chart_structure_literals"]) == 5
    assert provenance["issuer_proof"]["ticker"] == "EVF"
    assert provenance["page_image"]["sha256"]
    assert provenance["raw_sha256"] == result["raw_sha256"]
    assert result["authority_effect"] == "OFFLINE_RESEARCH_ONLY"
    # The fixture uses a different issuer host; exact governed EVF locators cannot waive it.
    common = _pure(row, context, directory)
    assert common["state"] != "ADMITTED"
    assert "ISSUER_SOURCE_DOMAIN_MISMATCH" in common["reason_codes"]
    assert "METRIC_SOURCE_TEMPLATE_PROOF_UNAVAILABLE" not in common["reason_codes"]


@pytest.mark.parametrize("case", ["structure", "order", "duplicate", "non_evf_finance", "corporate",
    "title", "issuer", "source_issuer", "printed_code", "reader_printed_code", "scope", "period",
    "column", "unit", "value", "sign", "time", "knowledge", "family", "unnumbered", "revenue"])
def test_evf_derived_identity_fail_closed_per_condition(tmp_path, case):
    row, context, directory, proof = _evf_derived_fixture(tmp_path)
    if case == "non_evf_finance": row["ticker"] = "OTHER_FINANCE"
    elif case == "corporate": row["ticker"] = "PNJ"
    elif case == "source_issuer": context["source_record"]["ticker"] = "PNJ"
    elif case == "printed_code": row["form_reference_literal"] = "B02/TCTD"
    elif case == "knowledge": row["knowledge_available_at"] = "2026-11-24T08:00:00+00:00"
    elif case == "revenue": row["canonical_metric"] = "revenue"
    elif case == "unnumbered": row.update(line_code=None, raw_row_label="Tổng thu nhập hoạt động")
    def change(raw):
        table = raw["table"]
        if case == "structure": table["rows"] = [r for r in table["rows"] if r["line_code_literal"] != "I"]
        elif case == "order": table["rows"].reverse()
        elif case == "duplicate": table["rows"].append(deepcopy(table["rows"][0]))
        elif case == "title": table["statement_title_literal"] = row["statement_title_literal"] = "Other income statement"
        elif case == "issuer": table["issuer_literal"] = row["issuer_literal"] = "Other issuer"
        elif case == "reader_printed_code": table["form_reference_literal"] = "B02/TCTD"
        elif case == "scope": table["scope_literal"] = None
        elif case == "period": table["period_caption_literal"] = "Cho năm tài chính kết thúc ngày 31 tháng 12 năm 2024"
        elif case == "column": next(c for c in table["columns"] if c["column_id"] == row["column_id"])["role"] = "comparative"
        elif case == "unit": table["currency_unit_literal"] = "Unit: USD"
        elif case in {"value", "sign"}:
            selected = next(r for r in table["rows"] if r["line_code_literal"] == "XI")
            cell = next(c for c in selected["cells"] if c["column_id"] == row["column_id"])
            cell["raw_value_literal" if case == "value" else "sign_literal"] = "999" if case == "value" else "parentheses"
        elif case == "time": raw["recorded_at"] = None
        elif case == "family": raw["model_family"] = "openai-gpt"
    for i in ((1,) if case == "family" else (0, 1)):
        _change_reader(directory, row, proof, change, index=i)
    assert not _verify_form(row, context, directory)["valid"], case


def test_evf_other_row_disagreement_does_not_withhold_identified_item(tmp_path):
    row, context, directory, proof = _evf_derived_fixture(tmp_path)
    def change(raw):
        # The template uses code/label structure, not other items' amounts.
        raw["table"]["rows"][0]["cells"][0]["raw_value_literal"] = "other-row disagreement"
    _change_reader(directory, row, proof, change)
    assert _verify_form(row, context, directory)["valid"]


def test_evf_absent_printed_code_stays_absent(tmp_path):
    row, context, directory, proof = _evf_derived_fixture(tmp_path)
    row.pop("form_reference_literal")
    for i in (0, 1):
        _change_reader(directory, row, proof, lambda r: r["table"].pop("form_reference_literal"), index=i)
    assert _verify_form(row, context, directory)["valid"]
    assert "form_reference_literal" not in row


@pytest.mark.parametrize("family", [None, "corporate", "securities"])
def test_evf_derived_identity_requires_manifest_selected_registry_family(tmp_path, monkeypatch, family):
    from stocklookup_core.evidence import official_ocr_layout_proof as layout

    row, context, directory, _ = _evf_derived_fixture(tmp_path)
    names, folded, families = layout.issuer_registry_values()
    families = dict(families, EVF=family)
    monkeypatch.setattr(layout, "issuer_registry_values", lambda: (names, folded, families))
    result = _verify_form(row, context, directory)
    assert result["valid"] is False
    assert result["reason_codes"] == ["DUAL_READER_DERIVED_FORM_ISSUER_NOT_ALLOWLISTED"]
