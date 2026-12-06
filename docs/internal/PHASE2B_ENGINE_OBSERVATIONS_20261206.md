# Phase 2-B — Engine observations against the golden benchmark (2026-12-06)

Lane `STOCKLOOKUP_PHASE2B_ENGINE_OBSERVATIONS_20261206`. Offline engine work and CI tests only: no Daily
source, E4 v2 source, capacity pin or analytical authority change.

## What runs

- `tools/golden_benchmark_engine_runner.py` reads each retained filing named by the benchmark, verifies
  its SHA-256, builds page text from the document itself and writes `golden_benchmark_observations/v1`.
  Expected values are never engine input: the benchmark supplies only the query (document, field, period).
- Page text: positioned Tesseract TSV OCR under the existing `official_financial_ocr_table_evidence`
  render contract (240 dpi gray, `vie+eng`, psm 6, OSD orientation) for image-only pages and for native
  text layers that are unusable (broken font maps, column-major text: HPG Q3, POW x3, NVL FY). The OCR
  cache lives outside the repo with the program evidence (`golden_benchmark_evidence/engine_ocr_v1`).
- `stocklookup_core/financial/statement_line_observations.py`: statement rows by printed line code plus a
  supporting label, keyed by printed form family (`DN`, `CTCK`, `TCTD`), never by ticker or document.
- `stocklookup_core/financial/statement_note_observations.py`: note fields (share counts, cash dividend per
  share, accounting regime), implemented by Antigravity under this lane, integrated by the HL.

## Baseline before this lane

The existing extraction path produced **0 of 311** observations on these filings: 14 of 19 are scanned
(no text layer) and the 5 with a text layer were blocked by period/scope recognition (column-major text).

## Defects found and fixed (each pinned by `tests/test_statement_line_observations.py`)

| Defect | Fix |
|---|---|
| OCR reads "2" as U+00B2 inside amounts and codes (`10.²10.7²3`, code `²0`) | glyph-to-digit only inside a well-formed grouped amount or a line-code token |
| U+00B2 counted as a letter, so values were taken as label text | label detection reads OCR digit glyphs as digits |
| OCR horn apostrophe and `º` for `o` (`LU'U`, `dºanh`) broke statement titles and labels | folded away before matching |
| `Đơn vị` read as `Bon vj` / `Den vi`, `triệu` as `trigu`: scale unresolved | tolerant explicit unit-declaration line parser (currency required) |
| fuzzy label could accept `trước thuế` for `sau thuế` | every word of 3+ letters must stay recognisable |
| CFO picked the pre-working-capital subtotal (credit institutions) | sub-total exclusion |
| interim column order differs between filings (YTD first vs quarter first) | order read from the page (YTD of a year never below its last quarter on a positive line); two-column pages by header |
| leader dash before the values read as a printed dash | leading dash dropped when it makes the column count odd |
| ungrouped year (`2025`) accepted as a VND amount | values of 1,000 or more must be digit-grouped |
| stray single digit after EPS values | per-share values below 10 ignored |
| owners' share for an entity without NCI | single owner class: the printed total is the owners' share; never substituted when a split is printed on that statement |
| summary pages and notes ranked before the statement itself | statement pages ranked by heading title, unit declaration and form code |

## Result

(filled at checkpoint)

## Open items

(filled at checkpoint)
