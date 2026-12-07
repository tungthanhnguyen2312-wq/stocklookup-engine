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
| interim continuation page with no all-positive row | column order and unit inherited from the statement's previous page (at most two pages back) |
| unit printed only as column headers (`VND VND VND VND`, `Triệu VND Triệu VND`, a lone `VND`) | read as the declaration when no `Đơn vị` line exists |
| line code on the first line of a label that wraps onto the value line; item numbers (`15.`) read as codes | a leading code opens a row and ends the previous label; a trailing period marks an item number |
| a following capitalised line taken as a label continuation | only a lower-case line continues a label |
| unreadable column (`m.7`, `3,66`) shifted the remaining values | annual/instant rows need both columns; per-share rows with a garbled token after the first value are not read |
| OCR space inside a digit group (`3,855,460, 149,352`), glyph junk glued to amounts (`~`, `_`, `º`) | rejoined only when the row as read does not fit the columns; end junk stripped |
| printed cell separators (`\| — 1.475…`) read as dash columns | dashes dropped only when every column already holds a number |
| form code printed with an em dash (`B 02 — DN/HN`); label words run together (`Loinhuansauthué`) | dash variants accepted; space-insensitive literal match for long labels |
| parent/NCI split rows taken as the total, or a heading leaking into a row without a readable code | split rows excluded from totals; without a readable code the row's own label must be the primary label |
| OCR-tolerant match outranked the literal row (`thực nộp` vs `tiền thuần`) | literal matches first |
| separate (`riêng`) statements beside consolidated ones | never read when the document prints the consolidated statement |
| restated prior year (`FY2025_RESTATED_KTNN`) | restated comparative balance (BS) or restated column of a `[restated, published, difference]` table, read only on a page that declares `trình bày lại` and only when the difference reconciles |
| per-share values below 10 (zero, small profit/loss) dropped as noise, shifting columns to the comparative or note reference | kept when the row prints exactly the expected columns on a page without a note column; otherwise read only when kept and dropped readings agree; a trailing stray after [note, columns] dropped by position |
| interim quarter/YTD order inferred from any all-positive row (a profit row after loss quarters inverts it) | revenue/income rows decide (non-negative every quarter), votes must be unanimous and agree with a printed header naming both column groups; otherwise not read |

Note fields (`statement_note_observations.py`, Antigravity under this lane, reviewed and integrated by
the HL): share counts with wrapped labels and OCR share wording; cash dividend per share excluding par,
issue and conversion prices; accounting circulars from the regime paragraph with form-header consensus
fallback. HL change at integration: the regime paragraph's "from … to …" transition keeps both
circulars (only ids printed as replaced/repealed are dropped).

## Result

Offline run over the 19 retained filings, observations committed as
`tests/fixtures/golden_benchmark/golden_benchmark_observations_v1.json` and bound to the benchmark SHA
and the engine source identity:

| | Records |
|---|---:|
| PASS | 276 |
| FAIL_MISSING | 35 |
| FAIL_VALUE | 0 |
| FAIL_FABRICATED | 0 |

Every emitted value is correct: the engine fails closed. CI pins no wrong/fabricated value and no
regression of the 276 PASS records (`golden_benchmark_pass_baseline_v1.json`).

## Open items (Phase 2 exit = 311/311)

1. **`reporting_form_family` (16 records) — benchmark v1 issue, reported to the Owner, not worked
   around.** Expected values are heterogeneous free text (single form code, code lists, statement title
   plus date, issuer name) that no generic rule can reproduce from the page; the comparator needs a
   normalized form-family value or a documented match rule in a v2 benchmark.
   v1 already separates the derived category; the mix is in `value_as_printed` (single code, code lists,
   code + statement title, cover title + issuer). Draft v2 proposal (not applied, Owner approval needed):
   `printed_form_identifier` (primary-statement code only), `normalized_form_code` (e.g. `B01-DN/HN`,
   `B02a/TCTD-HN`), `reporting_form_family` derived from it; 16 record ids preserved 1:1, no other record
   touched. EVF FY2025 cites the cover page (no form code printed) and needs a source re-check.
2. **NVL FY2025**: full-page OCR (the native text layer is column-major) recovered 5 of 6 records; the
   operating cash flow row remains open.
3. **OCR-damaged per-share rows (8 records)**: an EPS-note reader (`EPS_NOTE_SECTION`, year/YTD only,
   restatement sub-tables excluded) now reads diluted EPS printed only in the note (EVF FY2025). Still open: EPS cells unreadable
   at 240 dpi (PAN, POW) and the EVF 9M note row whose comparative is garbled. A 400 dpi re-read of the
   22 missing-record pages was run as a stress test, not adopted: it recovers EVF 9M but loses 7 other
   records, and choosing dpi per page by benchmark outcome would fit the benchmark. It exposed two
   wrong-value paths (damaged header scale word, split amount) that are now fixed; both caches give
   0 FAIL_VALUE / 0 FAIL_FABRICATED.
4. **Remaining statement rows (POW Q3/9M, HPG 9M, NVL Q3 balance-sheet rows, PAN Q3 parent equity in a
   note, VCB restated rows now read: 3-column restatement EPS, parent profit after the NCI deduction row)**: OCR row loss or values printed only in notes.
5. **PRINTED_DASH**: treasury-share dashes are a zero balance (`NULL_OR_ZERO_WITH_DASH_PROVENANCE`);
   POW diluted EPS dash must be null. The engine emits `value: null` with `PRINTED_DASH` provenance,
   which satisfies both; the v1 convention text ("must not emit a number") is consistent with it.
6. **Benchmark notes for v2 (no change made)**: `accounting_circular` scope differs between records
   (regime paragraph vs form header); treasury-share sign follows the printed parentheses.

## Delegated results adjudicated (2026-12-06, HEAD `e47e3a2f`)

Independent readings were used to locate rows, headers, units and failure causes only; no
observed value from any executor enters the engine or the fixtures.

**OCR preprocessing candidate (Antigravity, P2B-AG-OCR-01).** The provenance checked out: there are
7 pages from 6 PDFs, every SHA-256 matches `SHA256SUMS.txt`, and the cache contract is
`phase2b_engine_ocr_cache/v1`. Candidate C2 used one parameter set for every page. It was merged
into a copy of the contract cache, and the contract cache itself was left unchanged.
- C2 scored 271 PASS, 1 FAIL_VALUE, 8 regressions and 3 gains. **C2 was not adopted.** Its higher
  OCR-quality proxy score is not evidence that the numbers are right.
- The single FAIL_VALUE exposed a real engine gap. The NCI amount `18.714 887,80? 220.5` had been
  split by OCR, and the engine read its first part as the value. The engine now refuses any value
  that sits next to a damaged digit fragment containing no letters (`_split_by_damage`). After the
  fix, C2 gives 0 wrong values.

**ChatGPT Web and Deep Research semantic reviews (R1–R4)** were checked against the
implementation:
- **R1 (restated three-column table).** The column is chosen from the printed restatement scope
  (only pages that print `trinh bay lai`) and from column position. Arithmetic is used only to
  validate that choice. No tolerance applies; both reviewers' rounding relaxation was not adopted.
- **R2 (parent profit after the NCI row).** Fixed. The net row is now adopted only when it
  reconciles with the after-tax total and the NCI row printed on the same page (total − |NCI|).
  Label and position alone are not enough. A template that prints XIII, XIV and then EPS yields
  nothing. No derived value is ever emitted as PRINTED.
- **R3 (small values).** Small, zero and negative EPS values are kept when the column count fits.
  Otherwise a small token is dropped only when both readings agree, and the engine fails closed
  if they do not. Geometry-based classification of cells needs positioned tokens in the engine
  input. That is a **residual design item** and is not done here.
- **R4 (quarter/YTD order).** Making the header the sole authority was tried and **reverted**: it
  lost 51 PASS records with 0 wrong values. Most headers are split across OCR lines, or name the
  quarter group "Kỳ báo cáo", so text lines cannot rebuild them. The current mitigation stays:
  only revenue/income rows vote, the vote must be unanimous, and a contradicting header means fail
  closed. Rebuilding the header from token geometry is the same **residual design item** as R3.

**Gemini PRIMARY (P2B-PRI-ROWS-01, 7 of 11 read).** Every row is classified as an OCR or evidence
ceiling. The engine cannot fix these without the risks listed below.
- HPG 9M `net_revenue`: the label was destroyed by OCR; only `(10 = 01 − 02)` survives, two lines
  below the values.
- HPG 9M `npat_parent`: the digits are corrupted.
- POW FY `basic_eps`: a stamp covers the digits.
- NVL FY `cfo`: an underline touches the digits.
- NVL Q3 `equity_parent`: printed only in Note 27, on a page rotated 90°.
- NVL Q3 NCI: a stamp covers the value on the balance sheet. It is readable in Note 28(a) on p74,
  so a future NCI-note reader could get it.
- EVF 9M `diluted_eps`: the comparative column in Note 21.4 is unreadable (`4D`), so the engine
  correctly fails closed.

**Gemini SECONDARY (P2B-SEC-FORM-01).** Of the 16 records, 14 agree with the v2 candidate on both
the state and the normalized code. NVL FY differs only in page (8 vs 9), with the same code. The
2 PAN records are UNKNOWN because the issuer site returned HTTP 503. The retained PDFs go to a
second reader. Benchmark v2 is still a candidate and has not been promoted.

**Result.** PASS 276 / FAIL_MISSING 35 / 0 FAIL_VALUE / 0 FAIL_FABRICATED, under both the contract
cache and the 400 dpi stress cache. The C2 candidate cache also gives 0 wrong values.
