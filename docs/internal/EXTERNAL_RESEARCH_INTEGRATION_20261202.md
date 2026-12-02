# External research integration and data correctness — 2 December DEV

## RELIABILITY_RELEASE_CANDIDATE

`fix/daily-pit-reliability-20261202` remains clean at
`ba569d4db5f6454198bfb996af6eb5223fee9351`, independently based on `4e20c640`.
41 bounded acquisition/recovery checks pass. An additional failure injection
exhausts exactly 90 seconds + 2-second retry wait + 88-second remaining transport
allowance, refusing output at the 180-second deadline. Bounded body reads refresh
their socket timeout to the remaining monotonic budget. This is transport/result
deadline enforcement, not an OS scheduling/DNS real-time guarantee.
The two earlier full-engine replay setup failures lacked their evidence-root
binding; they did not execute regression assertions. Existing bounded retained
source/T0 verification remains valid. No reliability source was edited here.

## DATA_CORRECTNESS_FIX_AND_IMPACT

The original eight suspected C3 scale errors are confirmed by direct issuer PDF
text and rendered-page inspection. Two additional FY2025 parent-equity occurrences
have the same defect: TCB and VCB. Ten originals are quarantined by observation
identity, and ten new readings use the printed million-VND operands exactly once.
For parent equity, the source-page total less NCI is explicit. EVF is issuer scope;
TCB/VCB are consolidated. No agreement between AI readers supplies factual proof.

The [source review](../../config/external_research_c3_unit_review.json) binds exact
URLs, SHA-256 values, selectors, scope and arithmetic. Sources:

- TCB FY2025 consolidated statements, PDF pages 9/11, SHA-256
  `d6a7ec29a81fc253c5240ae8fc369ff92bd9ada987d955dc99c147d8677c8903`.
- TCB Q3/9M2026 consolidated statements, PDF pages 6/8, SHA-256
  `d15e74d1cedd61ac7e351cc9de0b00450f53cf8a616d922b94cd6607a5c2c842`.
- VCB FY2025 annual report, PDF pages 76/77 (printed 151/153), SHA-256
  `44c6a9b309b4481db4b253be3cfcb7d3d8585c05da5c8242005cdbdab9b32859`.
- EVF Q3/2026 issuer statement, PDF page 9 (printed 8), SHA-256
  `ace221dd37e1fd6e3036d6d5df431a43902246903b96a88b6a626dfcdf4b8475`.

Retained 2 December private Handoff contains all ten bad occurrences in
`external_research_context.json`; the evaluated valuation's external subtree also
contains them. The Core bundle, brief, decision queue, structured-financial sidecar,
presentation state and financial-analysis product contain neither their identities
nor inflated numeric literals. Code routes statement readings only to descriptive
external context, not TTM/headline/feature operands. All seven retained-ticker
headline/share/authority records remain equal after new consumer attachment.
Historical files are preserved; current candidate context contains zero bad IDs
or inflated values, including resolved-conflict warnings.

Remaining conflicts preserve semantic distinctions: PAN broker publication vintages
are not identical models; VPB issuance/listing/charter dates are not interchangeable;
bank consolidated/separate and approximate ratio claims are not silently reconciled.
No automatic stronger source winner or canonical share update is introduced.

## RESEARCH_ADMISSION_BEFORE_AFTER

| Measure | PR312 baseline | Isolated candidate |
|---|---:|---:|
| Observations | 222 | 620 |
| Tickers | 30 | 52 |
| Bank KPI observations / banks | 103 / 9 | 145 / 14 |
| Dated outstanding-share research tickers | 0 | 31 |
| Price-bound forward cohorts / tickers | 14 / 7 | 16 / 7 |
| Blocked forward estimates | 46 | 59 |

All 369 supplied staged observations are retained, with zero validator rejections
in that set. Exact duplicate IDs are idempotent; different reader occurrences stay
distinct. Ten bad baseline occurrences are replaced, with predecessor bytes kept.
29 of 44 extra comparative readings reuse the statement-reading schema's additional
quarterly field; 15 lack page selectors and remain rejected/staged. Input and output
hashes from the staging provenance manifest all verify. Tier remains
AI_WEB_RESEARCH_UNVERIFIED / PRIVATE_ONLY / NOT_PIT / PUBLIC DENY, nonactionable.

## CONTEXT_CAPACITY_RESULTS

The staging combined 591-row uncompressed diagnostic was 758,337 bytes and failed
the 524,288-byte cap. The final, larger 620-row candidate is 500,576 bytes without
prices and 506,741 bytes with 788 retained exact-session price envelopes; 17,547
bytes of headroom in the latter case. The cap is unchanged.

Projection uses lossless shared document metadata and URL attribution dictionaries.
Full field locators, observation IDs, values, warnings and source provenance survive
round-trip. Existing private consumers hydrate full URLs/provenance. Deterministic
record ordering and collision/reference checks are tested. Coverage explicitly
reports 605 selected and 15 omitted: 11 nonexecutable mapping candidates without a
context consumer and four superseded broker vintages. All remain in the store.
There is no numeric imputation or silent relevance truncation. Public projection
of the complete context remains WITHHELD.

## EARNINGS_QUALITY_AND_VALUATION_IMPACT

Retained-input replay covers HPG/PAN/POW/SSI/EVF/TCB/VCB and all ten corrected
EVF/TCB/VCB fields. Valuation P/E TTM eligibility remains 25/1,683; P/B remains
310 and P/B current research 626 (separate methods). Current-share proxy EPS TTM
remains 24, weighted-average EPS TTM remains zero. TTM earnings and cash-flow
canonical operand availability is unchanged; D3 CFO/parent-profit TTM quality
has 24 AVAILABLE retained cases. Research share coverage is not canonical share
eligibility, and headline source precedence is unchanged.

The ten PR317-compatible leads now produce prospective candidate warnings from
2 December, including HPG, PAN, POW and SSI. Earlier supplied availability dates
are preserved in pointers, not backdated into sealed sessions. Normalized earnings
and normalized P/E remain unavailable without admitted tax/NCI bridges. No engine,
TTM rebuild, threshold change, Earnings Quality V2 or new numerical authority.

## UNSUPPORTED_EVIDENCE_REMAINING

29/682 staged unsupported records now have an existing compatible consumer.
The remaining 653 stay in the unchanged staging evidence:

- 422 earnings-quality records: missing structured period/unit/scope and tax/NCI
  bridge admission for quantitative adjustments; existing pointer warnings cover
  ten tickers but do not admit these amounts. Seven records are CSV artifacts,
  not seven scalar financial observations.
- 201 sector-driver records: 189 bank entries include unsupported absolute lines,
  ROAE/ROAA/credit-cost or multi-year spans; remaining sectors lack compatible
  typed drivers. ROAE is not silently treated as ROE.
- 15 comparative readings: missing exact page selectors, including a search-only
  source in that subset. No selector or direct document URL is invented.
- Nine governance/value-trap dossiers: no compatible qualified status/effective-
  date consumer; an audit warning is not a nonrecurring earnings amount.
- Six issuer AGM/BOD guidance records: not broker estimates; the broker-consensus
  schema and expiry policy are not relabelled to admit them.

No new financial schema families, database, RAG or infrastructure were created.

## TEST_RESULTS

243 focused research/valuation/private-public publication checks pass, with two
full-engine retained tests explicitly deselected for bounded validation. Host
capacity/history suite: 112 passed, one POSIX-only check skipped on Windows.
Reliability branch recheck: 41 passed. Repository layout, roadmap and canonical
entry/offline guards: 90 passed. The final predecessor-pin/immutable-review guard
change was rechecked with 37 research and exact-capacity tests, all passing.
Test groups overlap and are not summed as unique checks.
Lossless round-trip, deterministic ordering,
source/reference tampering, double-scale rejection, all ten corrections, private
feature/headline isolation, prospective-only leads and versioned immutable review
metadata are covered. Native retained 2 December consumer replay and downstream
byte scans are separate real-input checks, not a genuine new Daily.

## EXACT_BRANCH_AND_CHECKPOINT

Branch `fix/external-research-correctness-20261202`, based on exact verified
Production checkpoint `4e20c6407923bd9d6d005d83cd707a56eb88f5da`. A single local
checkpoint follows validation. The local operator report records its exact hash.

## RELEASE_READINESS

Review candidate only; no push, merge, deploy, Daily rerun, Production DB/runtime
or registry write. Exact capacity pins and E4 identity are conserved with a
compatibility successor; 8.25/10.25-GiB admission and the seven-GiB tree remain.
No new whole-Daily capacity measurement is claimed. Research and reliability
candidates are independently reviewable; combining them later requires an exact
merged-head capacity successor, not blind adoption of either branch's receipt.

## MATERIAL_BLOCKERS

No known technical blocker to this bounded candidate. Release needs separate
Owner authorization and normal exact-head review/CI. The 653 staged records and
missing canonical tax/NCI/share/period evidence are explicit product gaps.
No next milestone was started.
