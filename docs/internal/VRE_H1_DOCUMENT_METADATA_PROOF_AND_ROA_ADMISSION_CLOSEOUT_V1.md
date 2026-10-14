# VRE H1 metadata proof and ROA admission closeout

Result: **EVIDENCE_BLOCKED**. Review-only local checkpoint; no financial method, input or metric publication.

Owner milestone: VRE_H1_DOCUMENT_METADATA_PROOF_AND_ROA_ADMISSION_CLOSEOUT_V1. Baseline main416c3083a7547039386c330f550ed2dbf7eed324. Preserve completed source releases.

Controlling boundaries: [financial canonical contract](../financial_statement_canonical_contract.md), [E6 metadata/admission boundary](../e6_financial_extraction_admission_boundary_contract.md), [existing research contract](../vn30_financial_valuation_research_scaleout_v1_contract.md). No governing semantics changed.

# Field-by-field original VRE proof review

All page numbers are physical PDF pages; printed page numbers are separate.

| Field | Exact value | PDF / printed page | Literal span / receipt | Qualification |
|---|---|---|---|---|
| original_bytes | {'sha256': '7e9b9e39901a028972fff80bc1a4f9f5cab4c1526ce4029f9b853ccff6aeaac0', 'bytes': 10135389, 'pages': 48} | None / None | None | SHA256_VERIFIED |
| issuer_legal_name | Công ty Cổ phần Vincom Retail | 1 / None | CÔNG TY CỔ PHẦN VINCOM RETAIL | VISUALLY_VERIFIED_NOT_CANONICALLY_REPLAYABLE |
| official_locator | https://ir.vincom.com.vn/wp-content/uploads/2026/08/Bao-cao-tai-chinh-hop-nhat-ban-nien-soat-xet-2026.pdf | None / None | https://ir.vincom.com.vn/wp-content/uploads/2026/08/Bao-cao-tai-chinh-hop-nhat-ban-nien-soat-xet-2026.pdf | RETAINED_SOURCE_LOCATOR_VERIFIED |
| reporting_period | 2026-H1 | 1 / None | Cho kỳ hoạt động 6 tháng kết thúc ngày 30 tháng 6 năm 2026 | VISUALLY_VERIFIED_NOT_CANONICALLY_REPLAYABLE |
| periodicity | interim | 1 / None | Cho kỳ hoạt động 6 tháng kết thúc ngày 30 tháng 6 năm 2026 | VISUALLY_VERIFIED_NOT_CANONICALLY_REPLAYABLE |
| statement_scope | consolidated | 8 / 6 | BÁO CÁO TÌNH HÌNH TÀI CHÍNH HỢP NHẤT GIỮA NIÊN ĐỘ (Tiếp theo) | VISUALLY_VERIFIED_NOT_CANONICALLY_REPLAYABLE |
| currency | VND | 8 / 6 | Đơn vị: Triệu VND | VISUALLY_VERIFIED_NOT_CANONICALLY_REPLAYABLE |
| unit_scale | 1000000 | 8 / 6 | Đơn vị: Triệu VND | VISUALLY_VERIFIED_NOT_CANONICALLY_REPLAYABLE |
| audit_or_review_status | reviewed | 5 / 3 | BÁO CÁO SOÁT XÉT BÁO CÁO TÀI CHÍNH HỢP NHẤT GIỮA NIÊN ĐỘ | VISUALLY_VERIFIED_NOT_CANONICALLY_REPLAYABLE |
| balance_instant | 2026-06-30 | 8 / 6 | Tại ngày 30 tháng 6 năm 2026 | VISUALLY_VERIFIED_NOT_CANONICALLY_REPLAYABLE |
| total_assets | 62806214000000 | 8 / 6 | TỔNG CỘNG TÀI SẢN (280=100+200)  /  280  /  62.806.214  /  61.279.149 | VISUALLY_VERIFIED_NOT_CANONICALLY_REPLAYABLE |
| same_filing_total_net_income | 3214788000000 | 11 / 9 | Lợi nhuận sau thuế thu nhập doanh nghiệp (60=50-51-52)  /  60  /  3.214.788  /  2.410.658 | VISUALLY_VERIFIED_NOT_CANONICALLY_REPLAYABLE |
| income_period | 2026-H1 | 11 / 9 | Cho kỳ hoạt động 6 tháng kết thúc ngày 30 tháng 6 năm 2026 | VISUALLY_VERIFIED_NOT_CANONICALLY_REPLAYABLE |
| review_conclusion | negative_assurance_review | 6 / 4 | Căn cứ trên kết quả soát xét của chúng tôi, chúng tôi không thấy có vấn đề gì khiến chúng tôi cho rằng báo cáo tài chính hợp nhất giữa niên độ kèm theo không phản ánh trung thực và hợp lý | VISUALLY_VERIFIED_NOT_CANONICALLY_REPLAYABLE |
| report_signature_date | 2026-08-27 | 6 / 4 | Ngày 27 tháng 8 năm 2026 | VISUALLY_VERIFIED_NOT_CANONICALLY_REPLAYABLE |
| publication_date | None | None / None | None | NOT_EVIDENCED_DO_NOT_INFER_FROM_SIGNATURE_OR_URL |
| first_observed_at | 2026-09-29T11:31:14.408633Z | None / None | retained record.observed_at = 2026-09-29T11:31:14.408633Z | RETAINED_OBSERVATION_RECEIPT_VERIFIED |
| knowledge_available_at | 2026-09-29T11:31:14.408633Z | None / None | FIRST_OBSERVED_CONSERVATIVE | FIRST_OBSERVED_FORWARD_ONLY_NOT_HISTORICAL_PIT |

Every row is bound to document SHA256: 7e9b9e39901a028972fff80bc1a4f9f5cab4c1526ce4029f9b853ccff6aeaac0.

The pure envelope accepts complete hash-bound visual citations. This does not qualify a canonical fact. Actual source-native replay and persisted document qualification refuse it; no caller transcription was inserted into source pages.

{
  "without_metadata": {
    "admission": {
      "state": "BLOCKED",
      "reason_codes": [
        "DOCUMENT_METADATA_PROOF_MISSING",
        "LITERAL_VALUE_NORMALIZATION_NOT_BOUND",
        "VALUE_SPAN_NOT_IN_RETAINED_DOCUMENT"
      ],
      "intended_use": "CURRENT_RESEARCH_FACTUAL_AUTHORITY",
      "document_sha256": "7e9b9e39901a028972fff80bc1a4f9f5cab4c1526ce4029f9b853ccff6aeaac0",
      "metadata_evidence_id": null,
      "admission_id": "13f2aa7438b17330e3e7baf8ae55af88f81085a5d998c5997c250e204ab3622d"
    },
    "qualification_state": "UNQUALIFIED",
    "is_positive_authority": false
  },
  "actual_native_metadata": {
    "admission": {
      "state": "BLOCKED",
      "reason_codes": [
        "DOCUMENT_CURRENCY_MISMATCH",
        "DOCUMENT_METADATA_NOT_QUALIFIED",
        "DOCUMENT_REPORTING_PERIOD_MISMATCH",
        "DOCUMENT_STATEMENT_SCOPE_MISMATCH",
        "DOCUMENT_UNIT_SCALE_MISMATCH",
        "LITERAL_VALUE_NORMALIZATION_NOT_BOUND",
        "METADATA_LITERAL_NOT_IN_RETAINED_DOCUMENT",
        "RETAINED_ASSURANCE_TEXT_NOT_EXPLICIT",
        "RETAINED_ISSUER_LITERAL_PROOF_UNAVAILABLE",
        "RETAINED_STATEMENT_PERIOD_MISMATCH",
        "STATEMENT_PERIOD_NOT_EXPLICIT",
        "VALUE_SPAN_NOT_IN_RETAINED_DOCUMENT"
      ],
      "intended_use": "CURRENT_RESEARCH_FACTUAL_AUTHORITY",
      "document_sha256": "7e9b9e39901a028972fff80bc1a4f9f5cab4c1526ce4029f9b853ccff6aeaac0",
      "metadata_evidence_id": "ff8e86ab26e4b8e287ac800e189f7d9d2ae177f4bc0a2e649e9ad5e956ff24d0",
      "admission_id": "298ae5cbdf3e8e6657f4c1509041d56b1fd5357e236c44edb4b7d4bf71e28a6a"
    },
    "qualification_state": "UNQUALIFIED",
    "is_positive_authority": false
  },
  "reviewed_image_envelope_with_actual_native_replay": {
    "admission": {
      "state": "BLOCKED",
      "reason_codes": [
        "LITERAL_VALUE_NORMALIZATION_NOT_BOUND",
        "METADATA_LITERAL_NOT_IN_RETAINED_DOCUMENT",
        "RETAINED_ASSURANCE_TEXT_NOT_EXPLICIT",
        "RETAINED_CURRENCY_NOT_EXPLICIT",
        "RETAINED_ISSUER_LITERAL_PROOF_UNAVAILABLE",
        "RETAINED_STATEMENT_PERIOD_MISMATCH",
        "RETAINED_STATEMENT_SCOPE_NOT_EXPLICIT",
        "RETAINED_UNIT_SCALE_NOT_EXPLICIT",
        "STATEMENT_PERIOD_NOT_EXPLICIT",
        "VALUE_SPAN_NOT_IN_RETAINED_DOCUMENT"
      ],
      "intended_use": "CURRENT_RESEARCH_FACTUAL_AUTHORITY",
      "document_sha256": "7e9b9e39901a028972fff80bc1a4f9f5cab4c1526ce4029f9b853ccff6aeaac0",
      "metadata_evidence_id": "b3a948aa30740fec6b28e34aa894d746da52c9ab5721ddc750c8b19fd16e7003",
      "admission_id": "ac889764d721b24bb031af28187460777c6c65d05dae1e5baf2d905d17fd0070"
    },
    "qualification_state": "UNQUALIFIED",
    "is_positive_authority": false
  }
}

## Disposition and validation

The original48page PDF hash matches the retained record. Every native text page is empty. Only9relevant original pages were visually rendered/read; no new OCR or acquisition was run. Existing qualified TSV assets geometry was deterministically replayed. All required metadata is visibly present, but visibility and the pure envelope do not supply the currently required independently replayable document text. Persisted document qualification returns DISQUALIFIED_RETAINED_DOCUMENT / DOCUMENT_METADATA_OR_ASSURANCE_PROOF_UNAVAILABLE.

Five native metadata fields remain CURRENCY_MISSING, PERIODICITY_MISSING, REPORTING_PERIOD_MISSING, STATEMENT_SCOPE_MISSING, UNIT_SCALE_MISSING. Supplying complete original-image review citations makes the pure envelope DOCUMENT_METADATA_QUALIFIED, but actual native-page source replay still refuses metadata, issuer literal, assurance, period, currency, scope, scale and value spans. No transcription was inserted as native source text. Original metadata-absent probe with actual empty page context also adds value replay blockers. These additional refusals refine the prior DOCUMENT_METADATA_PROOF_MISSING diagnosis; they were not waived.

Source issuer host is admitted; image assurance report is a review, not an audit. Signature27August2026 is not a publication timestamp. First observation29September2026 is conservative forward-only knowledge, not historical PIT evidence. Existing income row has an exact legacy admission; the new assets row does not. No old pin was changed or reused.

**Correction of prior campaign prose:** PDF11/printed9 total net-income line60 is3,214,788millionVND =3,214,788,000,000VND. Retained income row already has that correct value. The prior prose3,214,786,000,000VND was wrong; no retained fact, sealed artifact or numerical method was changed. Total net income and parent income happen to have equal numbers here; identity remains total line60, not substituted line61.

Canonical assets admission:BLOCKED / UNQUALIFIED / positive authority false. New inputs0; new metrics0. Reported-H1 ending-assets ROA coverage0before/0after. Existing VRE reported-H1 ending-equity ROE0.06519456751279788 and source identity stay unchanged. No annualization, average balance, share, TTM, EBITDA, historical PIT or other authority promotion. No new ROA method is activated when its input is not admitted.

Focused existing tests:167metadata/source-identity/numerical/temporal/research-output/Daily journal PASS. Released Consumer21c8cfa43c2d083c03bd3ededeed2482e55aa8b0 compatibility:22PASS plus19subtests; repository not edited. Full17method retained before/after inventory unchanged. Protected51artifact hashes/sizes and financial source inputs remain exact.

The native lane completes only this evidence review and documentation subset locally. Overall financial milestone remains EVIDENCE_BLOCKED. No source push, PR, merge, runtime write, Daily, substitute source, broad OCR or authority extension.

Next evidence action: independently replayable, versioned image-only metadata/issuer/assurance/value proof under the existing financial owner, or an independently qualified native-text original. Any source-admission contract extension requires exact Owner-reviewed scope and native path admission; do not manufacture a text layer or widen legacy pins. Stop this gate rather than probe more issuers or launch a cohort.
