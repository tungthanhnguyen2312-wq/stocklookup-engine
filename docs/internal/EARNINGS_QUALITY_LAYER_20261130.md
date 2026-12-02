# Earnings Quality and Valuation Basis — 30 November lane, 1 December continuation

## Scope and status

Continuation of `HL-20261130-CODEX-EARNINGS-QUALITY`, based on PR #313 merge
`331179a8ff35901132e5bf6c81f3e198f55fe095`. DEV implementation only; no release,
Production change, Daily launch or historical/PIT rewrite. The original thirteen
modified files and untracked source-transition fixtures were retained. Existing
valuation, evidence admission, provider rights and headline-selection gates remain
the numerical authority.

The implementation extends the existing denominator-integrity module, K6
valuation composition and private session delivery. It adds no framework. It
describes every usable retained P/E TTM candidate independently, compares basis
fields without selecting a winner, and calculates only compatible admitted
quality operands. Public delivery projects status only.

## Evidence-bound measurements

* CFO/net-profit TTM labels whether total PAT or parent PAT supplies the denominator.
* Accruals are `(PAT-CFO)/average(beginning,end total assets)` at exact TTM boundaries.
* Receivables/revenue growth compares matched current/prior TTM windows and balances.
* Admitted other income, disposal results, FX gains or provision reversals strictly
  above 10% of absolute matched parent PAT set `NON_RECURRING_CANDIDATE`. Screening
  covers retained lines only; it does not sum overlapping gains or adjust earnings.
  FY/current-interim component screens show their own reporting period; they do
  not assert that the whole component falls inside the TTM window.
* Qualified dated outstanding-share points support dilution; a matched weighted
  average versus outstanding gap is flagged strictly above 2%.

Missing, conflicting, mismatched, nonfinite or invalid operands remain
`UNAVAILABLE` with a reason. Cycle position, accounting-policy changes,
restatement consistency and recurring earnings remain `UNKNOWN`. A pinned filing
set is not proof that no restatement exists. No normalized earnings, tax/NCI
adjustment, cheapness classification or recommendation is manufactured.

## Retained 30 November replay

The golden test verifies retained K2/K6/entity identities, reconstructs the pinned
Financial V2 engine, and evaluates POW/NVL/HAH twice with byte-identical results.
This is an offline replay of retained inputs, not another Daily.

| Ticker | D3 V-OWNER P/E TTM | D4 Valuation B P/E TTM | D3 CFO / parent PAT TTM | Symmetric earnings gap |
|---|---:|---:|---:|---:|
| POW | 5.8253 | 6.8528 | 0.20258248 | 16.210% |
| NVL | 3.7516 | 5.6326 | -0.38324787 | 40.087% |
| HAH | INPUT_BLOCKED | 6.6499 | UNAVAILABLE | UNAVAILABLE |

The measured values above are checked by the retained golden assertions within
their declared tolerances; final validation status is recorded below. D3 ends on 30 September 2026, using the
vendor FY/YTD bridge and vendor dates (`VENDOR_DATES_ONLY_NOT_PIT`). D4 ends on
30 June 2026, using `FY2025 + H1/2026 - H1/2025` and pinned admitted filing
operands. Both report parent earnings and describe their own filing vintage and
knowledge clock. Differences in reporting windows/vintage are directly observable;
accounting-policy, restatement and one-off explanations require further evidence.
The differing `restatement_resolution` metadata describes the import/operand
resolution policy; it does not establish that an actual restatement occurred.

For POW/NVL, both methods use the same retained K2 share/market-cap input, labelled
`ISSUED_SHARES_PROXY` from `VCI.overview.issue_share`, observed on 14 August 2026,
at the 30 November price session. Its effective-as-of date is unavailable. Therefore their valuation
share-operand gap is zero. This does not establish the vendor's separately
published EPS share basis, current outstanding shares, or a completed CA chain.
All D4 quality metrics and share flags are unavailable on these retained inputs.
D3 accruals and non-recurring screening are also unavailable. HAH has no usable
D3 comparison and is never filled from a Web research candidate.

The earnings gap uses `200*abs(a-b)/(a+b)`, a symmetric comparison with no preferred
source. It is different from a percentage measured relative to D4 (approximately
18% for POW and 50% for NVL). R1's 9M/2026 CFO ratios and one-offs describe a
different research basis and remain candidates, not substitutes for this replay.

## Capacity and delivery

The original lane appended `earnings_quality_corrective` after
`valuation_b_pdf_runtime_corrective`. The 2 December delegated integration on
`707ec26f` instead appends it after `daily_immediate_resource_corrective`,
preserving both December 1 resource fixes and retained session history. The
eight exact predecessor archives and hashes are regenerated from that base and
verified with the repository transition/capacity tools and tamper tests. This
adds no measurement, capacity bound or release authority.
The predecessor receipt is reconstructed byte for byte; old source archives,
historical receipt rejection and E4 v2 identity remain intact. Compatibility pins
do not constitute a new capacity measurement or a whole-Daily qualification.
Tamper tests cover active bytes and archived predecessors.

K6 binds the contexts to its source K2 identity and session. Session operations
include the evaluated valuation identity in the manifest; private delivery checks
each method's rights grant. Denying V-OWNER does not suppress independently
eligible official methods. Public output retains only context availability.

## Independent research

R1 and G3A/G3B/G4/C4 already existed and were not resubmitted. On 1 December,
Codex submitted an independent Gemini Task for public POW/NVL/HAH note-level
earnings quality, accounting policies, cash flow, cycle and share changes:
[Gemini research task](https://gemini.google.com/app/100a5c84324a4a8a).
The full prompt and receipt are retained in the existing workstation task folder.
Gemini showed three research subagents, then `All subagents completed`. It had
not exposed a final report/JSON before Google blocked the saved conversation
with an unusual-traffic CAPTCHA. Harvesting is `BLOCKED_GOOGLE_CAPTCHA`; the
challenge was not solved or bypassed. Resume this conversation rather than
creating a duplicate. Any eventual output remains `RESEARCH_CANDIDATE`, not an
admitted operand. PAN/PNJ/VPB tasks belong to the Owner and were untouched.

## Validation — completed locally on 1 December

* Full retained golden: 21 passed, including the pinned engine identity and two
  byte-identical evaluations. Bounded D3/D4 replay with explicitly absent legacy
  engine: 1 passed, two byte-identical evaluations and actual output JSON retained.
* Final architecture/layout/valuation regressions: 233 passed; component and
  exact capacity-history/tamper checks: 2 passed; existing delivery checks: 53 passed.
* Both focused CI selections and the extended hermetic selection were run from
  the workflow, with empty HOME/USERPROFILE, temporary runtime and provider import
  blocking. Extended selection: 4,432 regular tests pass after rerunning the
  affected Git-fixture modules with isolated process configuration (140 + 12 pass).
  No user/global Git configuration was changed.
* All eleven `tests/*_source_transition.py` modules: 88 passed, 8 failures identical
  by test identity to exact base `331179a8`. Final-source comparison adds zero failures.
* Remaining focused-selection failures were reproduced on that same base: the
  eight historical source-transition assertions, one native-lane fixture, two
  old HPG corpus fixtures whose PDF is absent, and two real Windows containment
  checks. These thirteen unique baseline/environment failures are not hidden,
  waived, or reported as a fully green suite. The two new architecture failures
  were repaired without changing the guard and are covered by the 233-pass rerun.
* `git diff --check`, all eight active source pins, unchanged E4 v2 identity,
  byte-exact predecessor receipt and historical-receipt/tamper rejection verified.

WIP fixes include the accidental shareholder-economics import, missing capacity
peels, nonfinite operand rejection and eliminating the new package-to-root
dependency. The existing composition root supplies the existing component
admitter; both that gate and retained-document admission remain required.

This is a local implementation checkpoint. HL review, native integration and
exact-head PR/CI/release remain pending; no Production acceptance is implied.
The existing workstation task/HL checkpoint identifies exact paths, interpreter,
raw logs, XML and baseline comparison. No new Daily was run.
