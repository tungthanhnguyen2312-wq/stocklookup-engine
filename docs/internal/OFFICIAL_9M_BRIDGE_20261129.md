# Official 9M parent-profit bridge - 2026-11-29

Task `HL-20261129-CODEX-OFFICIAL-9M-BRIDGE`, delegated by the Head Leader.
This is an edit-only, offline development result. No source admission, Daily integration,
production/runtime writes, network access or Git mutation was performed.

The reusable implementation is
[`official_income_bridge_extraction.py`](../../stocklookup_core/evidence/official_income_bridge_extraction.py),
with the [CLI](../../tools/extract_official_income_bridge.py) and
[tests](../../tests/test_official_income_bridge_extraction.py).
Its tier is `OFFICIAL_DOCUMENT_DETERMINISTIC_EXTRACT_RESEARCH`, authority `NOT_ADMITTED`,
`pit=false`, `is_actionable=false`. The method is `OFFICIAL_FY_PLUS_9M_BRIDGE`:

`TTM_2026Q3 = FY2025_audited_parent_PAT + 9M2026_parent_PAT - latest_9M2025_parent_PAT`.

The supplied W2 research specification has unverified citations. Only its arithmetic
identities are used. No filing deadline, circular interpretation, EPS/BWF rule or licence
claim from that research is implemented.

## Evidence and deterministic extraction contract

The task classifies the retained attachments as `OFFICIAL_ISSUER_DOCUMENT` bytes fetched
from a mirror. The extractor records the actual `source_url` and `retrieval_host`
(`static2.vietstock.vn`) from `fetch_log.txt`, verifies both size and SHA-256 before parsing,
and records `MIRROR_HOST` separately from issuer-document classification. This is not
independent issuer-route qualification or a redistribution grant. The explicit delegation
permits this local task; it does not change the repository's Vietstock acquisition or
distribution restrictions. Inputs are read-only and no external AI upload is performed.

Family selection uses printed form/statement/row labels, never tickers. Corporate code 61
is parent PAT. When printed, codes 60 and 62 independently check its allocation identity.
Bank parent PAT is read directly with its printed code; if absent, XIII minus XIV is used.
When both components accompany a direct parent line, the allocation identity is checked.
Securities uses code 200 minus code 203; code 201 is never treated as parent PAT.

PyMuPDF's sorted text layer supplies each cell's document SHA, one-based PDF page,
printed line code, exact label/row text, column header text, column index and semantic key,
raw token, integer value in the printed unit, currency/scale, consolidated scope and
`TEXT_LAYER` method. Derived bank/securities parent amounts retain their component cells
and `TOTAL_PAT_MINUS_NCI` method; no fabricated printed parent cell is created.

Units must be printed in the statement header: VND/dong, nghin/ngan or trieu. A currency
word elsewhere in the statement cannot establish scale. Numbers support ungrouped
integers, complete dot/comma thousands groups, parentheses for losses and an explicit
printed dash for nil. Missing cells never become zero. Unsupported decimals or broken
number groups require a reader rather than separator repair.

Q3 requires explicitly ordered quarter and YTD column groups and their current/prior
year headers. All four columns are extracted. FY and H1 require their own period headers.
Printed non-January starts are rejected by this calendar-only adapter; a future non-calendar
adapter must validate actual period endpoints. Split-page rows/tables, unreadable labels,
unrecognised group layouts and ambiguous duplicates are deliberately unsupported.
They remain `NEEDS_SECOND_READER`, with empty cells and no parent-profit value.

Each unreadable document gets rendered candidate pages, or a labelled contact sheet of
PDF pages 1-16 when the statement cannot be located. The report explicitly lists unrendered
pages; front matter is not claimed to be the statement. The CLI can render any exact page
for the reader. Images live under the document SHA, without modifying the source PDF.

## Cross-checks and vintage selection

The current 2025-Q3 column is compared with the prior-year 2026-Q3 column. Any difference
is recorded as `RESTATED`, with both values, their delta and explicit latest-column
selection. Restatement alone is not a failed identity. A missing comparison is `UNAVAILABLE`.

For each original reporting year, `H1 + standalone Q3 = 9M` must reconcile. The latest
2025 comparative also checks the 2026-H1 prior-year column against the 2026-Q3 prior-year
standalone and YTD columns. Inconsistent vintages block computation pending reconciliation.
Allocation and cross-filing identities are exact in VND; for rounded thousand/million
statements, a residual of at most one printed unit is allowed. There is no percentage or
materiality tolerance. Original and latest FY-minus-9M Q4 remainders are recorded separately.

An implied Q4 is a sanity remainder, not independent identity evidence. No retained Q4
report was supplied and no arbitrary growth/sign threshold is imposed: losses and seasonal
profits are possible. Its plausibility is `UNASSESSED_NO_INDEPENDENT_Q4`, never a fabricated
PASS. Missing mandatory FY/Q3/H1 reports, unreadable inputs, family conflicts and failed
identities produce ticker `BLOCKED` with a NULL TTM. Readable observations remain preserved.

## Retained-input coverage

Coverage is populated below from the content-addressed batch, without manual transcription.

<!-- COVERAGE_START -->
The supplied list and directory contain **29 distinct tickers**, although the task says 30.
All named tickers are included; no unnamed 30th issuer is invented. The outstanding count discrepancy was reported to the delegator.
Of 131 retained PDFs, 2 extract successfully and 129 require a reader.
There are 14 missing reports relative to the five-period matrix. **0/29 complete TTM bridges; all TTM amounts are NULL.**

Legend: **E** = extracted; **S** = missing statement text/scan or front matter only; **G** = garbled text or unsupported layout; **M** = missing PDF. S/G both mean `NEEDS_SECOND_READER`.

| Ticker | FY25 | H1/25 | H1/26 | Q3/25 | Q3/26 | TTM parent PAT (VND) | Status / reasons |
|---|---|---|---|---|---|---:|---|
| ACB | S | S | S | S | S | NULL | BLOCKED: Needs reader |
| BID | S | S | S | M | S | NULL | BLOCKED: Needs reader; missing 2025-Q3 |
| CTG | S | S | S | M | S | NULL | BLOCKED: Needs reader; missing 2025-Q3 |
| DGC | S | S | S | S | S | NULL | BLOCKED: Needs reader |
| FPT | S | S | S | S | S | NULL | BLOCKED: Needs reader |
| GAS | G | S | S | G | G | NULL | BLOCKED: Needs reader |
| GEX | S | S | S | S | S | NULL | BLOCKED: Needs reader |
| GVR | G | G | S | E | E | NULL | BLOCKED: Needs reader; 9M2025 vintage MATCH; FY/H1 unreadable |
| HDB | G | G | G | G | M | NULL | BLOCKED: Needs reader; missing 2026-Q3 |
| HPG | S | G | G | M | G | NULL | BLOCKED: Needs reader; missing 2025-Q3 |
| KBC | S | S | S | S | S | NULL | BLOCKED: Needs reader |
| MBB | S | S | S | G | G | NULL | BLOCKED: Needs reader |
| MSN | S | S | S | S | S | NULL | BLOCKED: Needs reader |
| MWG | S | S | G | S | S | NULL | BLOCKED: Needs reader |
| NVL | G | G | G | S | G | NULL | BLOCKED: Needs reader |
| PAN | S | S | S | S | S | NULL | BLOCKED: Needs reader |
| PNJ | S | S | S | S | S | NULL | BLOCKED: Needs reader |
| POW | M | S | S | S | G | NULL | BLOCKED: Needs reader; missing 2025 |
| PVD | S | S | S | S | S | NULL | BLOCKED: Needs reader |
| REE | G | G | G | G | G | NULL | BLOCKED: Needs reader |
| SSI | M | S | M | S | M | NULL | BLOCKED: Needs reader; missing 2025, 2026-H1, 2026-Q3 |
| TCB | S | S | S | S | S | NULL | BLOCKED: Needs reader |
| VCB | S | S | S | S | S | NULL | BLOCKED: Needs reader |
| VCG | S | S | S | S | S | NULL | BLOCKED: Needs reader |
| VHM | S | S | S | S | S | NULL | BLOCKED: Needs reader |
| VIC | S | S | S | S | S | NULL | BLOCKED: Needs reader |
| VNM | S | M | M | M | M | NULL | BLOCKED: Needs reader; missing 2025-H1, 2026-H1, 2025-Q3, 2026-Q3 |
| VPB | S | S | S | M | M | NULL | BLOCKED: Needs reader; missing 2025-Q3, 2026-Q3 |
| VRE | S | S | S | S | S | NULL | BLOCKED: Needs reader |

Every named ticker needs a second reader for at least one retained report. Scan/front-matter-only cases and text/layout failures are distinguished per period above.

Missing retained files: `BID_2025-Q3.pdf`, `CTG_2025-Q3.pdf`, `HDB_2026-Q3.pdf`, `HPG_2025-Q3.pdf`, `POW_2025.pdf`, `SSI_2025.pdf`, `SSI_2026-H1.pdf`, `SSI_2026-Q3.pdf`, `VNM_2025-H1.pdf`, `VNM_2026-H1.pdf`, `VNM_2025-Q3.pdf`, `VNM_2026-Q3.pdf`, `VPB_2025-Q3.pdf`, `VPB_2026-Q3.pdf`.

The only readable extractions are GVR 2025-Q3 and 2026-Q3, both PDF page 10. Their 9M2025 parent PAT is exactly 4,624,151,129,152 VND in both vintages (`MATCH`, delta 0).
All other required cross-checks are unavailable because their operands cannot be extracted. No restatement or failed numerical identity is claimed for unreadable documents.

Rows SHA-256: `6657a368a9039677a736e456b3369610d5401641399ee57b90adcd791135f858`.
Manifest SHA-256: `d37e9a7bf9b3af830c285b5a413e24d65381630b767b3c4a7a4576322b465bd6`.
Extractor source SHA-256: `2bc676d4c3b1846fbe2af41dabf1ca7a4659e6e37ab48794f56bec49e72dec9d`.

Validation: **43 focused tests pass**, including generated readable PDFs through a complete persisted bridge and audited annual mode. The preceding focused/layout run passed **73 tests** (42 focused + 31 layout).
Tests used new empty HOME/USERPROFILE directories with TEMP/TMP inside the worktree. The first run exposed the inaccessible default pytest temp root; the documented isolation directs it to writable scratch.
Manifest/JSONL hashes, every image reference, all 131 document hashes and source-file identity were independently rechecked after the batch.

<!-- COVERAGE_END -->

The full per-document reasons, checks, all extracted cells, vintage lineage and image paths
are in the [local manifest](../../.stocklookup/scratch/official-9m-bridge/manifest.json) and
its named content-addressed JSONL. The [coverage table](../../.stocklookup/scratch/official-9m-bridge/coverage.md)
contains unabbreviated ticker reasons. These scratch artifacts are local evidence and are
not added to Git. Both JSONL and manifests have content-addressed copies; `manifest.json`
is only the convenience pointer to the latest run. The manifest binds the rows hash,
all present input hashes, fetch-log hash, extractor version and extractor-source hash.

## HPG numeric golden blocker and supported real-PDF regression

The retained HPG FY2025 PDF has no statement text layer; its FY income statement is visible
on PDF page 10. Its document SHA is
`f38c5f75becf7d3f145d27183eec81f119fd4f75e378b983a2763ddc3f7e0c07`.
HPG 2026-Q3 PDF page 6 has readable pixels but a garbled text layer, including the parent
label and numeric glyphs. Its SHA is
`2ad37ccd3812a3bc021b61da1ef50df8d63dc065b08e2a8e0c32cb4bc9a6675e`.
HPG 2025-Q3 is absent. Therefore the requested HPG text-layer numeric golden/TTM identity
cannot truthfully be asserted from this input set. The pinned HPG regression instead
asserts withholding, empty values and image handoff. It skips when retained bytes are absent.
No image-read number is relabelled as a deterministic text extraction.

The additional pinned GVR 2026-Q3 golden uses readable PDF page 10, SHA
`6ddd91b52009a674270b7bcedc4385b0db6d1f4e657fcff2e91583f710367ba9`.
It asserts current/prior standalone parent PAT of 3,335,908,976,179 / 1,897,263,225,431 VND
and current/prior YTD parent PAT of 7,749,816,750,974 / 4,624,151,129,152 VND, plus all four
independent total = parent + NCI identities. These observations do not fill unreadable FY/H1.

## Rerun and next period

Run from the worktree root. Set `OFFICIAL_BRIDGE_PYTHON` to the HL-approved extraction
environment's Python and `OFFICIAL_BRIDGE_INPUT` to the retained read-only PDF directory.
That environment needs PyMuPDF and Pillow; pdfplumber is neither used nor installed.
Keep the established `<TICKER>_<YYYY>[-H1|-Q3].pdf` naming and a matching `fetch_log.txt`.
Do not relabel a period or substitute bytes without recording a new hash/log observation.

Exact PowerShell extraction commands using those operator-supplied paths:

```powershell
& $env:OFFICIAL_BRIDGE_PYTHON tools/extract_official_income_bridge.py --input-dir $env:OFFICIAL_BRIDGE_INPUT --year 2026
```

At FY2026 audited release, TTM equals audited FY2026 directly. Supply the new retained
`<TICKER>_2026.pdf` files and their matching log; the annual mode does not require the old
H1/Q3 inputs and does not add a second 9M bridge to the annual number:

```powershell
& $env:OFFICIAL_BRIDGE_PYTHON tools/extract_official_income_bridge.py --input-dir $env:OFFICIAL_BRIDGE_INPUT --annual-year 2026 --output-dir .stocklookup/scratch/official-9m-bridge/fy2026
```

For the next Q3 cycle, use FY2026 audited + 9M2027 - latest comparative 9M2026:

```powershell
& $env:OFFICIAL_BRIDGE_PYTHON tools/extract_official_income_bridge.py --input-dir $env:OFFICIAL_BRIDGE_INPUT --year 2027 --output-dir .stocklookup/scratch/official-9m-bridge/q3-2027
```

Render a specific retained page without extracting/repairing its numbers:

```powershell
& $env:OFFICIAL_BRIDGE_PYTHON tools/extract_official_income_bridge.py --render-document (Join-Path $env:OFFICIAL_BRIDGE_INPUT 'HPG_2026-Q3.pdf') --render-page 6
```

The local scratch `LOCAL_RERUN.ps1` records this run's exact host paths. Portable repo docs
use environment inputs rather than hard-coded workstation paths. Test isolation matching
the approved workflow (new empty HOME/USERPROFILE and a writable temp directory):

```powershell
$testHome = Join-Path (Get-Location) ('.stocklookup/scratch/pytest-home-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $testHome | Out-Null
$env:USERPROFILE = $testHome
$env:HOME = $testHome
$env:TEMP = $testHome
$env:TMP = $testHome
& $env:OFFICIAL_BRIDGE_PYTHON -m pytest tests/test_official_income_bridge_extraction.py tests/test_repository_layout.py -q --tb=short
```

## Integration proposal only: Valuation B and D3

Follow the existing [valuation contract](../current_state_relative_valuation_contract.md):
qualified official parent TTM remains preferred to qualified FY. Valuation B/D2's admitted
parent TTM and its nonpositive/nonmeaningful outcomes cannot be replaced by a positive
research fallback. Keep the current provider lane's rights and freshness checks.

After HL acceptance, propose a separately labelled document-extraction research candidate
after existing usable/nonmeaningful official and Valuation B outcomes, and before a D3
provider financial fallback for the same compatible period/metric. Do not automatically
rename this tier `QUALIFIED_OFFICIAL`. Admission, verified issuer route/rights, assurance,
currentness, compatible scope, vintage reconciliation and price/share input qualification
remain separate prerequisites. A conflict between usable official/B and these candidates
should be surfaced with both lineages, never silently override an admitted number.

Use parent PAT only; never total group PAT or securities code 201. Parent PAT is a numerator,
not EPS: weighted-average shares, BWF, preferred dividends and corporate-action adjustments
are not supplied here. No P/E, share count, investment ranking, PIT or execution authority
is created. Public output remains withheld unless the applicable document, derived-data,
price and share rights explicitly permit that surface. Mirror provenance does not remove
the existing restriction by changing a label. No Daily import, config switch or consumer
wiring is included in this task, and neither concurrent valuation module was edited.

## Validation and delivery limits

The synthetic tests cover all three families, two/four-column layouts, monetary headers,
loss/nil parsing, missing/garbled cells, ambiguous/reversed columns, allocation failure,
restatement precedence, original and latest-comparative H1 identities, missing periods,
content addressing, fetch-log tampering and rendered handoffs. W2 T1/T2/T3/T6/T7/T8 are
covered to the extent they concern this numerator/arithmetic adapter. T4/T5 concern EPS,
shares and BWF and are out of scope. T6's identity is tested; non-calendar document
extraction is explicitly unsupported rather than inferred from a ticker.

Validation counts and final artifact identity are recorded with coverage above. No pinned
existing file was changed: capacity qualification, host-preflight tests, registries and
the two concurrently owned valuation modules are untouched. New HPG/GVR document hashes
are test fixtures, not source admission or edits to protected registry pins.

BLOCKED:HPG_NUMERIC_GOLDEN_REQUIRES_READABLE_TEXT_OR_SECOND_READER;RETAINED_REPORT_GAPS_AND_UNREADABLE_STATEMENTS
