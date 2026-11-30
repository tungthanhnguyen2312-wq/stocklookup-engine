# Valuation B PDF runtime and coverage reporting

Daily uses the constrained `pypdf==6.14.2` runtime dependency for retained PDF text replay.
When D4 is enabled, an interpreter that cannot import `PdfReader` reports
`VALUATION_B_PDF_PARSER_UNAVAILABLE` in `OWNER_DAILY_HOST_PREFLIGHT`. The reason is advisory
for Daily. Common admission still decides whether the retained operands can feed Valuation B.
The compatibility-only corrective follows `external_research_store_corrective` and
binds nine changed sources. The K6 caller's invocation paths and unresolved argv
sites matched the base commit before refreshing its launcher fingerprint. [Dependency tiers](../CI_AND_DEPENDENCY_TIERS.md)

## Retained replay on 2026-11-30

The acquisition interpreter ran the native materializer at `2026-11-30T15:00:00+07:00`
from a scratch copy of the nine pinned filings, acquisition manifests, OCR proofs, and
dual-reader image and response bytes. The overlay reached `ON` and common admission
accepted **24 of 24** operands, each with an empty rejection-code list.

| Issuer | FY2025 | 2025 H1 | 2026 H1 | Accepted |
|---|---:|---:|---:|---:|
| POW | 2 | 2 | 2 | 6/6 |
| NVL | 3 | 3 | 3 | 9/9 |
| HAH | 3 | 3 | 3 | 9/9 |

Both NVL H1 filings passed the metadata and unit-scale checks with the parser available.
Masking `pypdf` reproduced `DOCUMENT_METADATA_NOT_QUALIFIED`,
`DOCUMENT_UNIT_SCALE_MISMATCH` and `RETAINED_DOCUMENT_TEXT_PROOF_UNAVAILABLE` on all six
NVL H1 operands. The automated retained regression uses the two POW 2025 H1 operands
and their 6.3 MB proof bundle to keep the test smaller than the 96.4 MB full replay.
It verifies common admission with `pypdf` and the missing-parser integrity block.

### P/E TTM and EPS

The three-ticker evaluator replay matched the retained raw valuation, Financial V2
engine and entity input identities and reused the retained calculation-readiness
records. The baseline is the 30 November artifact at
`retained-evidence/operations-review/financial-analysis-product-v2-20261130/current_research_valuation_context_artifact.json`.

| Issuer | Retained D3 P/E TTM | D4 replay P/E TTM | Retained D3 EPS proxy | EPS proxy implied by D4 | Evaluated EPS proxy field after replay |
|---|---:|---:|---:|---:|---:|
| POW | 5.8253× | 6.8528× | 2,283.15 | 1,940.80 | 2,283.15 (D3) |
| NVL | 3.7516× | 5.6326× | 2,636.20 | 1,755.87 | 2,636.20 (D3) |
| HAH | Blocked | 6.6499× | Blocked | 6,691.83 | Blocked |

EPS is in VND per share. The D4 implied figures divide FY2025 plus 2026 H1 minus
2025 H1 parent profit by the admitted lagged issued-share basis. The replay emitted
the D4 P/E TTM for all three issuers. The stored `EPS` and
`EPS_TTM_PROXY_CURRENT_SHARES` fields followed the 2026 Q3 V-OWNER evidence for POW
and NVL, with HAH blocked. POW's separate total `net_income_ttm` was blocked for
missing code-60 operands in all three periods. Its parent-profit inputs use code 61.

## Coverage

K2 labels its existing counters `RAW_METRIC_STATUS_ONLY`. K6 writes the evaluated
method, status, and tier counts to `summary.current_research_valuation_counts` and
prints the same session and denominator in `CURRENT_RESEARCH_VALUATION_COUNTS`.
The 30 November retained artifacts reconcile to these counts.

| Surface | Records | Usable P/E | Usable P/E TTM | Usable P/B |
|---|---:|---:|---:|---:|
| K2 raw metric statuses | 1,507 | 0 | — | 6 |
| K6 evaluated methods | 1,683 | 0 | 24 | 322 |

## Validation

The designated acquisition interpreter ran with an empty `USERPROFILE` and `HOME`.
The installed dependency-tier check and K2 CLI output smoke passed. The PAN header
tests use an explicit synthetic URL to reach the existing verifier cases.

| Suite | Passed | Skipped | Failed |
|---|---:|---:|---:|
| Owner Daily host preflight | 93 | 1 | 1 |
| Dual-reader transcription, including retained POW replay | 362 | 2 | 0 |
| Repository layout, E4/source transitions, external research and dependency tiers | 153 | 0 | 0 |
| Valuation materialization and focused K6 wiring | 21 | 0 | 0 |
| Valuation context and architecture ratchet | 164 | 0 | 0 |

The live Windows inventory test received `CimException: Access denied` on both the
base and edited code. The skips cover the POSIX-only check and two symlink cases on
this host.

## Head Leader provisioning after merge

Set `$Core313Python` to the bound `core-313` executable and run from the merged
checkout with the tracked [constraints](../../constraints.txt).

```powershell
& $Core313Python -m pip install -c constraints.txt pypdf==6.14.2
& $Core313Python -B -c 'import pypdf; from pypdf import PdfReader; print(pypdf.__version__)'
```
