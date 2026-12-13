# P3 financial mapping generalization • 2026-12-12

## Design and boundary

Golden v1 is the development set. The [manifest](../../tests/fixtures/financial_mapping_holdout/heldout_manifest.json)
freezes ten other issuers and ten other PDF SHA-256 digests. Raw bytes matched all ten hashes.
This establishes disjointness from Golden only. DN is a cohort hypothesis. The observer uses
the recognized family, never that hypothesis. Neither TT200 applicability nor industry-wide
generalization follows from membership.

The offline wrapper calls the pinned runner once per PDF with only record IDs, fields,
periods and source bindings. It temporarily substitutes the page reader, period adapter and
line observer within a single sequential process. Do not run concurrent calls in one interpreter.
Both engines use the same native reader and OCR overlay. H1 flows use year-to-date queries.
Document and source-image hashes and page numbers must agree. Image-only caches also require
the official materialization hash. Five legacy native-fallback Golden caches omit that hash.
Compare the reported cache byte digests across runs. A matching source binding alone cannot
authenticate a legacy transcription.

The DN variant reuses the corporate LineSpecs for B01 equity 400, B02 net revenue 10 and
profit after tax 60, and B03 operating cash flow 20. It checks title, form conflicts,
period cues and page unit. Explicit method words or characteristic operating rows identify
direct and indirect cash flow. Both use the same CFO total. Two-column OCR recovery groups
words by vertical center, then aligns right edges to period headers. A reversed pair without
usable geometry stays unknown. Ordinary rows and four-column interim layouts retain the
existing positional parser. These heuristics cannot qualify arbitrary periods or layouts.
Missing observations represent UNKNOWN. No new canonical, PIT or trading authority follows.

## Page selection and labeling

One-based native text from pdftotext -enc UTF-8 -layout shows BMP equity on 9, both
income targets on 11 and CFO on 12. These are candidate pages only. PVS has a recurring
e-office watermark over the scan. Other scan files have blank statement text even where
cover signatures are readable. No matching statement pages were located in the baseline
annual OCR materializations or layout proofs. The nine scan entries are unresolved.
The [OCR list](../../tests/fixtures/financial_mapping_holdout/PAGES_TO_OCR.txt) therefore
has zero executable rows. Never substitute presumed page offsets. Use an independently
evidenced copy with one manifest-relative PDF path, a tab and one page number per line.
Freeze a single plan before scoring, maximum three per PDF and 24 total. The existing
OCR tool may route watermarked pages to native text. Record this as a gap.

Keep engine output away from labelers. Independently read page images, confirm period,
scope, form, line, unit, scale and signs, and reconcile the two readings. Complete a copy
of labels_TEMPLATE.json with Golden verification statuses, source citations, printed
and normalized values, base units and summary counts. Follow Golden absence rules for
dashes and confirmed absences. An unlocated page is pending, never proof of absence.
The template deliberately fails validation. The scorer rejects pending labels and changed
holdout queries. Keep labels and generated reports outside the checkout.

## Reproduction

Run from the repository root in PowerShell. Set GOLDEN_EVIDENCE to the evidence directory
containing sources and engine_ocr_v1, FILINGS to the manifest source root and P3_OUTPUT
to an existing offline evaluation directory. Place the verified page list and completed
labels there. OCR needs the existing configured Tesseract installation and PDF dependencies.

```powershell
$g = $env:GOLDEN_EVIDENCE
$s = $env:FILINGS
$o = $env:P3_OUTPUT
$t = 'tools/financial_mapping_holdout_benchmark.py'
python -m pytest -q tests/test_financial_mapping_holdout.py tests/test_statement_line_generalization.py tests/test_golden_benchmark.py tests/test_golden_benchmark_engine_observations.py tests/test_statement_line_observations.py
python -B $t --prepare-ocr "$o/PAGES_TO_OCR.txt" --sources $s --ocr-cache "$o/cache"
foreach ($engine in 'baseline','generalized') {
    python -B $t --engine $engine --sources "$g/sources" --ocr-cache "$g/engine_ocr_v1" --report "$o/golden-$engine.json"
    python -B $t --engine $engine --benchmark "$o/labels.json" --sources $s --ocr-cache "$o/cache" --report "$o/heldout-$engine.json"
}
```

## Interpretation

Report per-record transitions including every lost Golden PASS. Require more correct
held-out fields with no increase in wrong or fabricated values and preservation of
Golden passes. Golden PASS includes accepted absences. All-pass document counts include
those absences too. Wrong includes source-binding failures. Review share is the fraction
of PDFs with any non-PASS, a retrospective triage proxy. Actual AI and human shares are
unmeasured. Layout refers to original statement text availability, including unusable native
layers in Golden's text group. For unlisted files the cache route or presence of native
text is a proxy. Timings include cache verification, native read and overlay, runner checks
and observation, and comparison. Nearest-rank p95 and throughput exclude offline OCR,
page selection, labeling and report serialization.

A development replay of the retained Golden cache with empty native pages substituted
preserved the 276 protected PASS IDs, with 35 missing and zero wrong or fabricated.
This is a cache-only diagnostic. Full PDF timings, independent accuracy, automatic
page discovery, sector transfer and improvement on the held-out set remain unverified.

## Results 2026-12-12 (Claude HL, measured)

Pre-registered held-out query set: 10 non-Golden issuers × 4 fields = 40 cells.

- **Page location (stage 2 prerequisite):** title OCR of the first 40 pages (110 dpi, top 35%, Tesseract vie,
  ~35–75 s/PDF) located statement pages for 7/9 scans; PC1 and KBC not located → 8 cells excluded as
  `STATEMENT_PAGES_NOT_LOCATED_BY_TITLE_OCR_FIRST_40_PAGES`. GMD equity not on located pages (1 cell).
- **Labels:** 31 cells, two independent image reads by different models (no engine access) agree 31/31;
  HL spot-check (GEX CFO) agrees. Status `DUAL_READ_AGREE`. OCR: 20 pages, 2m52s, one sequential process.

| Set | Engine | Correct | Missing | Wrong | Fabricated |
|---|---|---:|---:|---:|---:|
| Golden v1 (dev) | baseline | 276/311 | 35 | 0 | 0 |
| Golden v1 (dev) | generalized | 276/311 | 35 | 0 | 0 |
| Held-out (unseen issuers) | baseline | 18/31 | 13 | 0 | 0 |
| Held-out (unseen issuers) | generalized | 17/31 | 14 | 0 | 0 |

- When the form family is recognized (DN: BWE, DGW, GEX, GMD, PDR), the existing engine reads **18/19 cells
  correctly with 0 wrong** on issuers it never saw. All other misses come from **form-family recognition
  returning UNKNOWN** (DIG, PVS scans; BMP text interim): 12 cells.
- The generalized variant does **not** improve held-out accuracy (−1 cell on BWE) → not promoted.
- Median engine time on cached pages 0.23 s/PDF; the cost is OCR (~8.6 s/page) and page location.

**Conclusion / next step:** the highest-leverage generalization target is the form-family/statement
recognizer (printed form code "B 01-DN/HN", title variants, interim forms), not line mapping. Promotion into the
capacity-pinned engine requires a capacity corrective and must keep Golden 276/311, 0 wrong.

## Results — form-family recognition (2026-12-12, second iteration)

The generalized observer now recognizes DN statements whose code is not printed by noisy spacing/Unicode dashes, interim/consolidated suffixes, statement headings and ordered line-code corroboration. A contents page that lists each statement with its own printed code is skipped instead of being read as a conflict (this had turned NVL Q3/2026 to UNKNOWN in the first run of the iteration).

| Set | Engine | Correct | Missing | Wrong | Fabricated | Docs all pass |
|---|---|---:|---:|---:|---:|---:|
| Held-out (31 dual-read cells, 10 issuers) | baseline | 18 | 13 | 0 | 0 | 4 |
| Held-out | generalized | **21** | 10 | 0 | 0 | 5 |
| Golden (311 cells) | baseline | 276 | 35 | 0 | 0 | 3 |
| Golden | generalized | 276 | 35 | 0 | 0 | 3 (per-document counts identical) |

Gain: DIG and BMP now recognized as DN without any ticker rule. Remaining held-out misses: PVS (watermarked e-office text layer hides the statement; needs OCR materialization of those pages), PC1/KBC (statement pages not located), and fields whose layout the band reader does not yet resolve. Share of held-out documents still needing AI or human review: 0.375. This is an offline benchmark, not production promotion; the generalized engine is not wired into any Daily or Owner path.

## Residual fixes (12-12 evening)

Generic fixes, no ticker-specific rules: damaged unit declarations ("Đom vị tính", trailing OCR noise after "Đồng Việt Nam") normalized only when currency and scale are printed; stray table-rule tokens no longer split rows; attached underscores no longer hide CFO currency headers; native text with no financial anchors (watermark only) is reported as `NATIVE_TEXT_UNUSABLE_OCR_REQUIRED`.

| Set | Before | After | Wrong / fabricated |
|---|---:|---:|---:|
| Held-out v1 (31 cells, 10 issuers) | 21 | **25** | 0 / 0 |
| Golden (311 cells) | 276 | **276**, per-document identical | 0 / 0 |

Caveat: held-out v1 has now been used for development; it is no longer an unseen test. Held-out v2 (truly unseen documents) is not frozen: the retained corpus lacks unused FY2021–2023 DN text filings and non-DN controls (see the v2 planning note). Remaining v1 misses: PVS (4, scanned with watermark-only text layer; needs qualified OCR) and BMP (2).

## Held-out v2 (13/12/2026)

Cohort (frozen before scoring, hashes in data-landing/owner-downloads-20261213/p3-holdout-v2/COHORT_FREEZE_20261213.json +
SLOT_COMPLETION_20261213.json): DGC FY2022, DPM FY2022, GMD FY2023 (scan, corporate), REE FY2021 (scanner-OCR text layer,
garbled), MBB FY2023 (bank, scan), VND FY2023 (securities, scan, **separate FS: the issuer prepared no consolidated FY2023
statements after divesting its only subsidiary on 28/11/2023**), BVH FY2022 (insurance, issuer integrated-report
reproduction). 25 pre-registered queries; reference labels by two blind readers from different vendors (Codex GPT,
Antigravity Gemini 4 Neon High) agree 25/25; HL image spot-check of MBB and GMD CFO. Frozen labels sha d4d5223e…
(v2/REFERENCE_LABELS_V2_FROZEN.json).

| Run | correct | missing | wrong | fabricated |
|---|---|---|---|---|
| Untouched checkpoint 57d542ed (generalized = baseline) | 12 | 12 | 1 | 0 |
| After generic fixes (this commit) | 17 | 8 | 0 | 0 |

**v2 is no longer an untouched holdout**: the post-fix row used v2 diagnostics. The untouched score above is the
independent generalization measurement. Post-fix: Golden 276/311 and held-out v1 25/31, both per-cell identical to before.

By entity (post-fix): corporate 11/16 (REE 4 abstain: unusable native text, OCR required; GMD equity abstain: no unit on
page), bank 3/3, securities 3/3, insurance 0/3 (explicit UNSUPPORTED_INSURANCE abstention). By layout: scan 17/18,
text 0/3 (BVH insurance), embedded garbled OCR text 0/4.

Generic fixes: combined liabilities+equity total never accepted as equity; OCR-tolerant code-confirmed equity row as an
additional path; wrapped income captions joined only with printed code; bank CFO "sử dụng vào" caption with printed sign;
garbled native text routed to OCR-required; insurance family recognized and abstained. One narrow OCR normalization
("trieu deng" column header) is proven on one document only.

## TT99 readiness (13/12/2026)

Accounting-basis recognition: corporate (DN) statements are classified TT200 or TT99 from printed title ("Báo cáo tình hình
tài chính"), circular references (99/2025, 43/2026) and fiscal start; TCTD/CTCK are NOT_APPLICABLE (not the enterprise
regime); unknown or conflicting evidence stays UNKNOWN and changes no extraction. Golden: all five Q3/2026 corporates TT99,
all FY2025 corporates TT200 (POW supplementary file UNKNOWN). Line codes are unchanged: the available MOF training extract
(data-landing/official-reference-tt99-20261213, mirror of MOF material) does not prove any code change for the extracted
fields, so all nine mappings stay UNVERIFIED (docs/internal/TT99_FIELD_IDENTITY_20261213.md). All 12 non-form misses on
Golden Q3/2026 trace to OCR/layout or note-only parent equity, not to TT99. Regression: Golden 276/311, v1 25/31, v2 17/25,
per-cell identical.

Remaining gap: the official Appendix IV templates (B01/B02/B03-DN under TT99) are needed to verify parent-equity and NCI
codes before FY2026 annual statements (Q1/2027). No mapping was manufactured.
