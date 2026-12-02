# Daily / PIT reliability — retained 2 December verification

## DAILY_20261202_VERIFIED_STATE

Owner run `stock_lookup_daily_20261202_165204` is PASS / COMPLETED, CORE_AI,
16:52:21–18:23:21 ICT, 5,459.938 seconds; canonical checkpoint completion is
13/13. Source head was `ba6199d6f868e39bc13f1703b4dcc95e49edce5a` (#317).
Production now retains `4e20c6407923bd9d6d005d83cd707a56eb88f5da`, the subsequent
completed-session registry commit. Its pre-existing registry diff remains untouched.
DEV work is based on that exact commit, on `fix/daily-pit-reliability-20261202`.

Evidence uses the deployed workspace roles: logs `run-logs/stock_lookup_daily_20261202_165204.result.json`
and `.progress.jsonl`; retained `operations-review/canonical-post-close-v1/2026-12-02/session_handoff_bundle.json`;
Producer `operations-review/owner-daily-journal-v1/journal.json`. The earlier incident
report predates this genuine Daily and correctly described T0 as unavailable then.

Private handoff is PUBLISHED_REMOTE_VERIFIED / READY_FOR_AI, commit
`4a38cfb27a71970d8f411c110052ed4eb08b77cb`, build `handoff_build_6667fcf370d9bc96594b45cc8eddcf57b60d335c2535960b889b9a4158cddc72`.
Retained parity reports 1,683 full-universe rows, 70 scoped and 10 Owner-focus contexts.
Dashboard publication was NOT_REQUESTED by CORE_AI. The last locally observed public
session is 27 November, explicitly stale and not remotely verified by this run.
This is the selected workflow behavior, not a failed Dashboard publication.

## PIT_AND_T0_STATUS

Capture COMPLETE: 788 tickers at 16:45:09.749602 ICT, identity
`prospective_capture_complete_session:70a086ee28eb2d247a664f55904e3ccc4f70d99b68f177816024dfad193392b0`.
It remains CAPTURE_COMPLETENESS_ONLY / CAPTURE_ONLY_ORIGIN; Daily does not rewrite it.
Readiness reports 31 complete sessions, DEPTH_PENDING, zero tickers at depth 20,
788 pending official verification. Historical gaps remain explicit; no RAW/CA/PIT
evaluation promotion follows. Projection dates are not achieved depth.

Genuine Daily T0 is RETAINED, identity
`prospective_decision_snapshot:185e5a73e234dc33f59ebc3a830796512a0ecb24757dd1a6556579664f006656`.
Seal index created 17:39:07.342879 ICT. Independently streamed SHA-256 of its
2,624,396,277 bytes equals write receipt `56e70a794f82affc99a8a14b15d57169b00d2e54df006e9e593fc14817cd29c4`;
index and bundle bind operation `7677a0d96a2cc90a557ddaf6f243604e1cea70824ce5792badab1029c4cc108b`.

Both pre/post feedback have COMPLETE markers and COMPLETED status, 92,565 / 94,248
records, 289.066 / 308.521 builder seconds (597.587 combined). Post-handoff adds
1,683 records. Cohort, velocity, thesis and post-handoff context identities remain
retained/collected. These genuine observations support continuity; they do not
close the separately governed paired-warm T+ cost acceptance or authorize calibration.

## ROOT_CAUSE_AND_PERMANENT_FIX

Incident retained evidence shows HOSE market_disclosures waiting 41–50 seconds
for headers, beyond the default 30 seconds. Successful recovered body SHA-256:
`fe19ed62f7c901037ed15be857b1d08c64897b616270399e44b0850a20e2433f`.
The underlying HOSE/network cause is unobserved; #317 did not change this path.
Native `verify_successful_acquisition` replays the retained 2 December HNX/HOSE
sources successfully, read-only, using candidate code.

The existing HOSE build now requests a 90-second transport timeout only for
market_disclosures. A timeout or connection reset permits one serial retry after
2 seconds, inside the same caller budget and writer lease. Both attempts retain
their own budget receipts, timestamps, transport outcomes, hashes and byte counts.
Other HTTP failures, including 429/503, certificate/redirect errors, parser/schema
failures, immutable conflicts and source-integrity errors receive no retry.
No retry bypasses retention or qualification. Partial failed HTTP-200 bodies are refused.

All requests still share 180 seconds overall, 64 requests, 16 pages/surface,
8 MiB/response and 32 MiB total. Retry dispatch rechecks time and the shared limits.
Headers and each bounded body read use the remaining overall deadline. Other
routes/providers retain the 30-second default. No parallel request or new launcher.
Capacity pins name the exact two-file successor, preserve the predecessor receipt,
E4 identity and the same bounds; no new whole-Daily capacity measurement is claimed.

## VALUATION_AND_EARNINGS_QUALITY_LIVE_STATUS

Measured from the canonical evaluated valuation artifact carried by the retained
Daily operation (1,683 records), rather than the intermediate raw acquisition
report (1,507 records). These denominators describe different pipeline stages.

| Method | Research usable | Basis |
|---|---:|---|
| P/E TTM | 25 | 3 D4 dual-reader + 22 D3 provider research |
| P/E reported period | 24 | Separate from TTM |
| P/B | 310 | 304 provider + 6 other; not authoritative READY |
| P/B current research | 626 | Separate method, not additive to preceding row |
| EPS / EPS TTM current-share proxy | 24 / 24 | Not weighted-average EPS |
| EPS TTM weighted-average | 0 | Required share facts absent |
| P/S TTM | 20 | 3 dual-reader + 17 provider |
| ROE TTM / ROA TTM | 31 / 31 | Current research only |

Valuation B is ON for POW/NVL/HAH. Headline P/E TTM values are respectively
6.69827 / 5.75215 / 6.67232, through 30 June. Provider alternatives for POW/NVL
run through 30 September. The consistency layer truthfully reports these two
window mismatches as INCONSISTENT; 22 pairs are COHERENT and 1,659 NOT_CHECKABLE.
No tier winner is changed. Shares observed 14 August remain lagged (110 days),
explicitly labelled; a coherent arithmetic pair proves no upstream price authority.
PNJ is arithmetically coherent on retained inputs; independent price correctness
remains unproven. HAH lacks a comparable EPS TTM pair.

Quality diagnostics are live beside the method families: D3 CFO/parent-profit TTM
is POW 0.20258248, NVL -0.38324787, HPG 1.07484327 and PNJ -1.52570061.
D4-compatible cash-flow quality operands remain unavailable. Top-level recurring
earnings quality remains UNKNOWN for all 1,683; normalized P/E is unavailable
without an admitted tax/NCI bridge. This distinguishes live diagnostics from a
recurring-earnings conclusion. Public provider values stay withheld by existing policy.

## RESOURCE_TELEMETRY

Genuine launch preflight READY: available physical 10,127,224,832 bytes and commit
headroom 31,265,038,336 bytes. Thresholds remain 8.25 / 10.25 GiB; aggregate Job
and process ceilings remain 7 GiB. Run peak observed single-process RSS is
6,802,259,968 bytes (6.34 GiB), telemetry healthy, no warnings. Successful Daily's
aggregate Job commit peak is not retained in its result/log: the enforced ceiling
must not be reported as a measurement or RSS summed as private commit.

Feedback builder peaks are 1,455,263,744 / 1,500,442,624 bytes. Incident source
recovery Job peaked at 471,863,296 bytes; capture Job 1,507,459,072, no limit events
and reaping confirmed. These capture measurements are separate from Daily.
Total Daily 90m59.938s is not a speed improvement claim. Current DEV headroom was
about 2.24 GiB initially; validation uses bounded records, streamed hashes and
small offline fixtures. No Daily rerun, resource-policy reduction or monitoring framework.

## TEST_RESULTS

Failure injection covers measured 50-second latency, one recovered retry, exhausted
retry, remaining deadline after headers, request/byte/page limits, rate limits,
certificate/redirect failure, invalid JSON/semantic responses and immutable conflicts.
Native retained acquisition and T0 raw-hash checks pass independently.
Capture record and both original market snapshots remain byte-identical to the
incident receipts. All seven immutable private handoff files match their package
SHA-256 values. These are local byte checks; remote proof is the retained genuine
publication receipt, not a new network publication/verification.

Validation groups overlap; do not sum as unique tests:

| Check | Result |
|---|---|
| Capture/scheduler, acquisition, feedback guard, AI publication, valuation/provider tests | 374 passed; two retained-tier setup errors described below |
| Final acquisition, budget, transport, repository layout, roadmap tests | 166 passed |
| Final HOSE recovery failure injection and native fixture replay | 15 passed |
| Final host preflight/capacity/history suite | 112 passed, one POSIX-only check skipped on Windows |
| Candidate capacity source equality | true; seven-GiB profile conserved |
| Working diff whitespace | PASS |

Native roadmap check is ON_TRACK / Git VERIFIED; current T+ stays ACTIVE.
The current worktree warning before checkpoint is a tracked-WIP observation.
Two November-30 full-engine retained tests were not run successfully: initial
selection lacked an evidence-root binding; their multi-artifact/full-engine replay
is outside this headroom-bounded validation. No missing-evidence result is a PASS.

## CHECKPOINT

One local checkpoint after focused validation; no push, merge, deploy, Production
runtime write, historical evidence change, fabricated T0 or next milestone launch.

## RELEASE_READINESS

Candidate is for review and the separately authorized native release process.
Exact-head review/CI and release preflight remain required. The durable timeout fix
is not active in Production until released; today's recovered session stays valid.

## MATERIAL_BLOCKERS

No known blocker to the bounded corrective. Release authorization is outside this
job. Dashboard is stale by workflow choice; aggregate successful-Daily Job peak is
unavailable. Historical RAW/CA authority, weighted-average shares and note-level
quality operands remain evidence limitations, not reliability regressions.

## RECOMMENDED_NEXT_PRODUCT_PRIORITY

After release review, prioritize C3/C4 compatible quarterly/TTM earnings, cash-flow
and share-basis coverage, with explicit method/window/caveats in private outputs.
Preserve source precedence and rights; do not begin Earnings Quality V2 or a new
engine here. T+ remains ACTIVE until its existing paired acceptance is evidenced.
