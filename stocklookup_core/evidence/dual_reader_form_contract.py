"""Bounded non-corporate Decision 2 identities; no independent admission path.

Printed CTCK identities and Owner-approved EVF derived identity are separate.
EVF never supplies a printed form code, corporate revenue or EPS.
"""
from __future__ import annotations

import hashlib
import json
from types import MappingProxyType

CONTRACT_VERSION = "dual_reader_form_identity/v1"

# Both sealed EVF readers record form/scope null. Scope remains a separate gate.
# The total operating-income row has no printed code; no code is invented.
EVF_CANDIDATE_ROWS = (
    ("I", "Thu nhập lãi thuần", "credit_net_interest_income"),
    ("IX", "Lợi nhuận thuần từ hoạt động kinh doanh trước chi phí dự phòng rủi ro tín dụng",
     "credit_operating_profit_before_provisions"),
    ("X", "Chi phí dự phòng rủi ro tín dụng", "credit_provision_expense"),
    ("XI", "Tổng lợi nhuận trước thuế", "credit_profit_before_tax"),
    ("XIII", "Lợi nhuận sau thuế", "credit_profit_after_tax"),
)
EVF_FORM_LITERALS = ()
DERIVED_FORM_BASIS = "DERIVED_FROM_STRUCTURE"
PRINTED_FORM_BASIS = "PRINTED_FORM_CODE"
EVF_STRUCTURE_TEMPLATE = "EVF_TCTD_INCOME_ROMAN_I_IX_X_XI_XIII/v1"
# Explicit ticker + exact legal-name binding, including the retained older name.
# Registry family and manifest-selected source binding must independently agree.
EVF_ISSUER_ALLOWLIST = MappingProxyType({"EVF": frozenset({
    "CÔNG TY TÀI CHÍNH TỔNG HỢP CỔ PHẦN ĐIỆN LỰC",
    "CÔNG TY TÀI CHÍNH CỔ PHẦN ĐIỆN LỰC",
})})
EVF_PERIOD_LITERALS = MappingProxyType({
    "2025": ("BÁO CÁO KẾT QUẢ HOẠT ĐỘNG",
             "Cho năm tài chính kết thúc ngày 31 tháng 12 năm 2025", "Năm 2025"),
    "2025-H1": ("BÁO CÁO KẾT QUẢ HOẠT ĐỘNG GIỮA NIÊN ĐỘ",
                "6 tháng đầu năm của năm tài chính kết thúc ngày 31 tháng 12 năm 2025", "Kỳ này"),
    "2026-H1": ("BÁO CÁO KẾT QUẢ HOẠT ĐỘNG GIỮA NIÊN ĐỘ",
                "6 tháng đầu của năm tài chính kết thúc ngày 31 tháng 12 năm 2026", "6 tháng năm 2026"),
})


def evf_structure_matches(table, period):
    """Exact printed anchors in template order; no amount/arithmetic inference."""
    rule = EVF_PERIOD_LITERALS.get(period)
    if not rule or table.get("statement_title_literal") != rule[0]:
        return False
    positions = []
    for code, label, _ in EVF_CANDIDATE_ROWS:
        matches = [(i, r) for i, r in enumerate(table["rows"]) if r.get("line_code_literal") == code]
        if len(matches) != 1 or matches[0][1].get("row_label_literal") != label:
            return False
        positions.append(matches[0][0])
    return positions == sorted(positions)


def verify_evf_derived_identity(row, tables, *, source_record, proof):
    """Called only within full D2 replay; source/metadata qualification still runs."""
    from stocklookup_core.evidence.official_ocr_layout_proof import issuer_registry_values, load_registry_snapshot
    entity_families = issuer_registry_values()[2]
    def fail(code):
        return {"valid": False, "reason_codes": ["DUAL_READER_" + code]}
    ticker, issuer = row.get("ticker"), row.get("issuer_literal")
    metadata = row.get("document_metadata") or {}
    if (issuer not in EVF_ISSUER_ALLOWLIST.get(ticker, ())
            or entity_families.get(ticker) != "finance_company"
            or source_record.get("ticker") != ticker or source_record.get("issuer_name") != issuer
            or metadata.get("issuer_identity") != ticker or metadata.get("entity_type") != "finance_company"):
        return fail("DERIVED_FORM_ISSUER_NOT_ALLOWLISTED")
    if (row.get("form_identity_basis") != DERIVED_FORM_BASIS
            or row.get("form_reference_literal") is not None
            or any(t.get("form_reference_literal") is not None for t in tables)):
        return fail("DERIVED_FORM_PRINTED_CODE_FORBIDDEN")
    if (row.get("statement_family") != "income_statement" or len(tables) != 2
            or not all(evf_structure_matches(t, row.get("reporting_period")) for t in tables)
            or row.get("statement_title_literal") != EVF_PERIOD_LITERALS[row["reporting_period"]][0]
            or any(t.get("issuer_literal") != issuer for t in tables)):
        return fail("DERIVED_FORM_STRUCTURE_UNPROVEN")
    if (str(row.get("line_code")), row.get("raw_row_label"), row.get("canonical_metric")) not in EVF_CANDIDATE_ROWS:
        return fail("ACCOUNTING_FORM_OR_ROW_IDENTITY_UNSUPPORTED")
    return {"valid": True, "reason_codes": [],
        "form_identity_contract": CONTRACT_VERSION, "form_identity_basis": DERIVED_FORM_BASIS,
        "form_family": "credit_institution_income_statement",
        "valuation_applicability": {"P/S": "NOT_APPLICABLE", "EV/EBITDA": "NOT_APPLICABLE"},
        "form_identity_provenance": {
            "template": EVF_STRUCTURE_TEMPLATE, "statement_title_literal": row["statement_title_literal"],
            "chart_structure_literals": [{"line_code_literal": c, "row_label_literal": l}
                                         for c, l, _ in EVF_CANDIDATE_ROWS],
            "document_sha256": row["document_sha256"], "page_image": proof["page_image"],
            "proof_sha256": row["dual_reader_transcription"]["proof_sha256"],
            "raw_sha256": [r["sha256"] for r in proof["readings"]],
            "issuer_proof": {"ticker": ticker, "issuer_literal": issuer,
                "registry": "config/official_financial_issuers/r%04d.json:EVF" % load_registry_snapshot("issuers")["revision"],
                "registry_family": entity_families[ticker],
                "document_id": source_record["document_id"], "source_sha256": source_record["sha256"],
                "source_locator": source_record.get("canonical_url"),
                "metadata_evidence_id": metadata.get("evidence_envelope_id")}}}

# Numeric outline prefixes have already been split by the existing verifier.
# Roman section prefixes are part of the literal and remain significant.
FORM_ROWS = MappingProxyType({
    "B02-CTCK/HN": (
        ("90", "IX. TỔNG LỢI NHUẬN KẾ TOÁN TRƯỚC THUẾ", "securities_profit_before_tax"),
        ("200", "XI. LỢI NHUẬN KẾ TOÁN SAU THUẾ TNDN", "securities_profit_after_tax"),
        ("201", "Lợi nhuận sau thuế phân bổ cho chủ sở hữu", "securities_profit_allocated_to_owners"),
        ("202", "Lợi nhuận sau thuế trích các Quỹ", "securities_profit_appropriated_to_funds"),
    ),
    "B02a-CTCK/HN": (
        ("90", "VIII. TỔNG LỢI NHUẬN KẾ TOÁN TRƯỚC THUẾ", "securities_profit_before_tax"),
        ("200", "X. LỢI NHUẬN KẾ TOÁN SAU THUẾ TNDN", "securities_profit_after_tax"),
        ("201", "Lợi nhuận sau thuế phân bổ cho chủ sở hữu", "securities_profit_allocated_to_owners"),
        ("202", "Lợi nhuận sau thuế trích các Quỹ", "securities_profit_appropriated_to_funds"),
    ),
})

# These exact note literals establish only the original current-column basis.
# No approved rate/amount, post-appropriation basis or comparative is inferred.
_BASIS_NOTES = MappingProxyType({
    ("B02-CTCK/HN", "2025"): (
        "B05-CTCK/HN", "Năm nay",
        "Lợi nhuận sau thuế phân bổ cho cổ đông sở hữu cổ phiếu phổ thông - VND",
        "Báo cáo năm 2025 được tính trên cơ sở chưa gồm tỷ lệ trích lập các quỹ do chưa có đủ thông tin.",
        "tại ngày 31 tháng 12 năm 2025 và cho năm tài chính kết thúc cùng ngày"),
    ("B02a-CTCK/HN", "2026-H1"): (
        "B05a-CTCK/HN", "Cho giai đoạn tài chính sáu tháng kết thúc ngày 30 tháng 6 năm 2026",
        "Lợi nhuận sau thuế phân bổ cho cổ đông sở hữu cổ phiếu phổ thông – VND",
        "Báo cáo cho giai đoạn tài chính kết thúc ngày 30 tháng 6 năm 2026 được tính trên cơ sở chưa gồm tỷ lệ trích lập các quỹ do chưa có đủ thông tin.",
        "tại ngày 30 tháng 6 năm 2026 và cho giai đoạn tài chính sáu tháng kết thúc cùng ngày"),
})


def row_identity(form_literal, statement_family, period, line_code, label, metric):
    """Exact family/code/label/metric match. This is not fact qualification."""
    if statement_family != "income_statement" or not isinstance(period, str):
        return False
    if form_literal == "B02-CTCK/HN" and period != "2025":
        return False
    if form_literal == "B02a-CTCK/HN" and period not in {"2025-H1", "2026-H1"}:
        return False
    return (str(line_code), label, metric) in FORM_ROWS.get(form_literal, ())


def current_column_identity(form_literal, period, label):
    """Exact retained CTCK interim heading; no corporate/header normalization."""
    return (form_literal == "B02a-CTCK/HN" and period in {"2025-H1", "2026-H1"}
            and label == "Cho giai đoạn tài chính sáu tháng kết thúc ngày 30 tháng 6 năm " + period[:4])


def income_period_literal(form_literal, literal):
    """Exact retained CTCK caption/column spellings, scoped to two H1 periods."""
    if form_literal == "B02a-CTCK/HN":
        for year in ("2025", "2026"):
            for prefix in ("Cho", "cho"):
                if literal == prefix + " giai đoạn tài chính sáu tháng kết thúc ngày 30 tháng 6 năm " + year:
                    return year + "-H1"
    return None


# Exact retained governed EVF identities. This exception cannot widen to another
# issuer or a replacement PDF merely because it has a similar title.
EVF_SCOPE_DOCUMENTS = {
    "78b8a73a59a7d216430b9b789f8496dd2c62a62c041e1a3b40833b59b5414080": "bea83352b1a68181eadfb0c54042236bba7fd7d5502f778f442f7fd8b8219e60",
    "b9e0ab87da988b0238ee0d69b0c27b8970ab3ec86b35d57c62ef63c6cf3793e5": "8efe2085c20c7aedb16392868600f52f0cca9bd927611b0bbd241524190a58bf",
    "a287b37ec881950e84d70b7e4de584c4b2613b20fcd176b296ef0c8ddad9ed56": "fc7f25d38eb81aa772dea55134ac6ed381c33dc17ef4baf9c320b6c2e51284f7",
}


def verify_evf_document_scope(row, evidence, *, proof, source_record, families,
                              family_aliases, time, input_binding_matches, recognize_scope):
    """Replay an explicit same-PDF cover/report scope quote from both income families.

    No absence-of-subsidiaries inference, name-only scope or caller-only claim.
    Statement-page nulls remain null in retained readings and in the agreement.
    """
    def fail():
        return {"valid": False, "reason_codes": ["DUAL_READER_DOCUMENT_SCOPE_UNPROVEN"]}
    try:
        sha = row["document_sha256"]
        if (row["ticker"] != "EVF" or row.get("form_identity_basis") != DERIVED_FORM_BASIS
                or EVF_SCOPE_DOCUMENTS.get(sha) != proof["document_id"]
                or source_record["sha256"] != sha or source_record["document_id"] != proof["document_id"]):
            return fail()
        ref = proof["document_scope"]
        image, literal = ref["page_image"], ref["literal"]
        scope = recognize_scope(literal)["statement_scope"]
        if (not literal or scope not in {"consolidated", "standalone"} or scope != row["statement_scope"]
                or type(image["source_page"]) is not int or not 1 <= image["source_page"] <= 8
                or not image.get("printed_page") or image not in source_record["page_image_bindings"]
                or hashlib.sha256(evidence["image_bytes"]).hexdigest() != image["sha256"]):
            return fail()
        claim = row["document_metadata"]["metadata_claims"]["statement_scope"]
        span = claim["evidence_span"]
        if (claim["value"] != scope or span["source_page"] != image["source_page"]
                or span["text"] != literal or span["document_sha256"] != sha):
            return fail()
        refs, payloads = ref["readings"], evidence["raw_reader_bytes"]
        if (len(refs) != 2 or len(payloads) != 2 or refs[0]["sha256"] == refs[1]["sha256"]
                or refs[0]["relative_path"] == refs[1]["relative_path"]):
            return fail()
        seen, ids = [], []
        for entry, payload in zip(refs, payloads):
            raw = json.loads(payload)
            family = family_aliases.get(str(raw["model_family"]).lower())
            if (hashlib.sha256(payload).hexdigest() != entry["sha256"] or not family
                    or raw["contract_version"] != "independent_image_reading/v1"
                    or raw["method"] != "DIRECT_PAGE_IMAGE" or raw["independent_input"] is not True
                    or raw["saw_other_reader_output"] is not False or not raw["reader_id"]
                    or not input_binding_matches(raw["input"], {
                        "document_sha256": sha, "document_id": proof["document_id"],
                        "image_sha256": image["sha256"], "source_page": image["source_page"],
                        "printed_page": image["printed_page"]})):
                return fail()
            quotes = [q for q in raw["prose_observations"] if q["quote_literal"] == literal]
            if (len(quotes) != 1 or quotes[0]["uncertainty"] != []
                    or not (time(source_record["observed_at"]) <= time(raw["recorded_at"])
                            <= time(entry["retained_at"]) < time(proof["comparison_started_at"])
                            <= time(proof["admission_completed_at"]))):
                return fail()
            seen.append(family); ids.append(raw["reader_id"])
        if sorted(seen) != sorted(families) or len(set(seen)) != 2 or len(set(ids)) != 2:
            return fail()
        return {"valid": True, "reason_codes": [], "document_scope_evidence": {
            "basis": "EXPLICIT_SAME_DOCUMENT_COVER_OR_REPORT", "literal": literal,
            "document_sha256": sha, "document_id": proof["document_id"], "page_image": image,
            "raw_sha256": [r["sha256"] for r in refs], "statement_scope": scope}}
    except (ValueError, TypeError, KeyError, AttributeError, OverflowError):
        return fail()


def verify_appropriation_basis(row, note, *, proof, source_record, families,
                               family_aliases, time, input_binding_matches,
                               signed_cell_literal, recognize_scope):
    """Replay a same-PDF note solely to classify code 201's basis.

    No note fact, EPS or share count is admitted. The exact unestimated-funds
    disclosure and identical numerator must be read by both income families.
    Missing timestamps, unknown families and caller-only basis claims refuse.
    """
    def fail(code):
        return {"valid": False, "reason_codes": ["DUAL_READER_" + code]}
    rule = _BASIS_NOTES.get((row.get("form_reference_literal"), row.get("reporting_period")))
    if not rule or not note or not row.get("appropriation_basis"):
        return fail("APPROPRIATION_BASIS_UNPROVEN")
    try:
        ref = proof["appropriation_note"]
        image = ref["page_image"]
        sha = row["document_sha256"]
        if (hashlib.sha256(note["image_bytes"]).hexdigest() != image["sha256"]
                or image not in source_record.get("page_image_bindings", [])
                or type(image["source_page"]) is not int or image["source_page"] < 1
                or not str(image["printed_page"])):
            return fail("APPROPRIATION_NOTE_BINDING_MISMATCH")
        refs, payloads = ref["readings"], note["raw_reader_bytes"]
        if (len(refs) != 2 or len(payloads) != 2
                or refs[0]["sha256"] == refs[1]["sha256"]
                or refs[0]["relative_path"] == refs[1]["relative_path"]):
            return fail("APPROPRIATION_BASIS_UNPROVEN")
        seen_families, ids, selections = [], [], []
        for entry, payload in zip(refs, payloads):
            if hashlib.sha256(payload).hexdigest() != entry["sha256"]:
                return fail("APPROPRIATION_NOTE_HASH_MISMATCH")
            raw = json.loads(payload)
            family = family_aliases.get(str(raw["model_family"]).lower())
            if (not family or raw["contract_version"] != "independent_image_reading/v1"
                    or raw["method"] != "DIRECT_PAGE_IMAGE" or raw["independent_input"] is not True
                    or raw["saw_other_reader_output"] is not False or not raw["reader_id"]):
                return fail("APPROPRIATION_BASIS_UNPROVEN")
            if not input_binding_matches(raw["input"], {
                    "document_sha256": sha, "document_id": proof["document_id"],
                    "image_sha256": image["sha256"], "source_page": image["source_page"],
                    "printed_page": image["printed_page"]}):
                return fail("APPROPRIATION_NOTE_BINDING_MISMATCH")
            if not (time(source_record["observed_at"]) <= time(raw["recorded_at"])
                    <= time(entry["retained_at"]) < time(proof["comparison_started_at"])
                    <= time(proof["admission_completed_at"])):
                return fail("APPROPRIATION_NOTE_TIME_ORDER_INVALID")
            table = raw["table"]
            columns = [c for c in table["columns"] if c["label_literal"] == rule[1]]
            rows = [r for r in table["rows"] if r["row_label_literal"] == rule[2]]
            quotes = [q for q in raw["prose_observations"] if q["quote_literal"] == rule[3]]
            if (table["form_reference_literal"] != rule[0]
                    or table["issuer_literal"] != row["issuer_literal"]
                    or table["period_caption_literal"] != rule[4]
                    or recognize_scope(table["scope_literal"])["statement_scope"] != row["statement_scope"]
                    or len(columns) != 1 or columns[0]["role"] != "current"
                    or len(rows) != 1 or len(quotes) != 1 or quotes[0]["uncertainty"] != []):
                return fail("APPROPRIATION_BASIS_UNPROVEN")
            cells = [c for c in rows[0]["cells"] if c["column_id"] == columns[0]["column_id"]]
            if (len(cells) != 1 or cells[0]["uncertainty"] != []
                    or signed_cell_literal(cells[0]["raw_value_literal"], cells[0]["sign_literal"])
                    != row["raw_value_text"]):
                return fail("APPROPRIATION_NOTE_NUMERATOR_MISMATCH")
            selections.append((table["scope_literal"], table["period_caption_literal"],
                               columns[0], rows[0]["line_code_literal"], cells[0]))
            seen_families.append(family)
            ids.append(raw["reader_id"])
        if (sorted(seen_families) != sorted(families) or len(set(ids)) != 2
                or len(set(seen_families)) != 2):
            return fail("APPROPRIATION_BASIS_UNPROVEN")
        if selections[0] != selections[1]:
            return fail("APPROPRIATION_NOTE_LITERAL_DISAGREEMENT")
        basis = "PRE_FUND_APPROPRIATION_UNESTIMATED"
        if row["appropriation_basis"] != basis:
            return fail("APPROPRIATION_BASIS_MISMATCH")
        return {"valid": True, "reason_codes": [], "appropriation_basis": {
            "basis": basis, "reporting_vintage": "ORIGINAL_CURRENT_COLUMN",
            "document_sha256": sha, "reporting_period": row["reporting_period"],
            "column_id": row["column_id"], "column_label_literal": row["current_period_label"],
            "note_page_image": image, "note_literal": rule[3],
            "raw_sha256": [r["sha256"] for r in refs]}}
    except (ValueError, TypeError, KeyError, AttributeError, OverflowError):
        return fail("APPROPRIATION_BASIS_UNPROVEN")
