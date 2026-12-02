# Stock Lookup — Current Roadmap

## 2 December retained update

This measured update supersedes the older release/coverage snapshot below; its
27 November table remains dated history. Production is `4e20c640` (completed-session
commit after #317 `ba6199d6`). Owner Daily PASS / CORE_AI, handoff remote-verified,
genuine T0 retained. B/D3 and Earnings Quality/Consistency are live: P/E TTM 25/1,683,
P/B 310 and current-research P/B 626 (separate methods), current-share EPS TTM 24,
weighted-average EPS TTM 0. POW/NVL's differing TTM windows remain explicit.
Dashboard was NOT_REQUESTED; last locally observed public session remains 27 November.
Capture has 31 complete sessions, zero tickers at depth 20, DEPTH_PENDING.
T+ remains ACTIVE: today's two completed stages do not alone prove governed paired
warm acceptance. No new governance milestone or successor is opened. The bounded
HOSE corrective is validated in DEV and awaits separate release authorization.
[Evidence and limitations](internal/DAILY_PIT_RELIABILITY_CLOSEOUT_20261202.md).

As of **2026-11-29**. Native milestone state is queried through
`tools/stocklookup_roadmap.py --check --json`. Nothing below grants auto-start authority;
the HL decides sequencing and records native admission under [AI_RULES](AI_RULES.md).
Historical completions remain in [HISTORICAL_INDEX](HISTORICAL_INDEX.md).

Measurement basis: HL-provided `STOCKLOOKUP_EXECUTIVE_STATUS_20261128.md` and
`AUDIT_RAW_PIT_TPLUS_20261128.md` measure the **2026-11-27 Daily**, not a new Daily.
`DATA_RIGHTS_REVIEW_20261129.md` supplies the per-surface review. The HL's 2026-11-29
follow-up supplies the later Production/release/activation state below, superseding the
reports' earlier B-OFF, runner-pending and rights-pending snapshots. Review copies are
in local `.hl-context/`; these are evidence references, not another authority layer.

## NOW — finish the analytical product

Production is **40789bde**, **Valuation B ON** for POW/NVL/HAH research P/E TTM (D4).
Measured P/E coverage on **2026-11-27 remains 0/1,683**; later activation is not a fresh
coverage measurement. SSI/EVF/PAN Decision 2 runner and admission fixes are released
(Producer PRs #304, #306); **qualified-proof admission is next**, not already accepted.
Dashboard truthfulness fix is **live** (Dashboard PR #42).

**D3 is being activated**, with surface-specific rights: VCI and KBS derived metrics are
allowed for local/private research, private Consumer and private AI Handoff; the **public
Dashboard is status-only**, withholding provider raw and derived values. KBS scope follows
the HL's bounded decision over the review's UNVERIFIED finding; it is not a licence or a
general redistribution grant. **Vietstock V-AUTO stays OFF in DEV**; V-OWNER manually downloaded Finance files and
structured imports support private personal research with attribution, no raw/bulk export
and no public values. Native release remains pending. Vnstock runtime remains retired; DNSE stays primary.

The table separates completed foundations from partial coverage and blocked uses. Counts
are the dated measurements above; no completion percentage is inferred.
`FIRST_REAL_POST_RELEASE_CAPTURE_ACCEPTANCE` was recorded on October 5, not reopened.

| Capability | Done / measured available | Partial / in progress / blocked (why) | Next measurable result |
|---|---|---|---|
| **C1 Data & acquisition** | **Done foundations:** DNSE-first retention/provenance and governed extraction. **Measured:** 1,683 candidates; 904 session-priced tickers; 1,398 proxy share counts, none official. | **Partial:** valuation funnel records 592 missing same-session prices; provider shares dated 14/08 are 105 days old. **In progress:** D3 scoped activation and Vietstock automation shutdown. | Refresh qualified shares through VSDC; recover supported missing prices; measure coverage by field/source/surface with provenance. |
| **C2 Market / sector / technical** | **Done / operational:** breadth, moving averages, sector and tactical/Technical V2 context for 904 session-priced tickers. Liquidity proxy released (#302). | **Partial:** proxy not yet displayed on Dashboard; native volume semantics and comparable history constrain dependent measures. Technical structure is deterministic inference, not institutional-flow proof. | Keep the working engines; display the labelled proxy and measure coverage. Close product-critical semantic gaps. |
| **C3 Fundamental analysis** | **Done foundations:** structured financial evidence in Handoff for 13 companies, 2,282 records, 278 metrics, with `valuation_use=CLOSED`. D2 SSI/EVF/PAN runner/fixes released (#304, #306). | **Partial:** 986 companies unclassified; financial funnel: official 13, provider research 507, missing 984. **In progress:** qualified-proof D2 admission; runner release proves no new admitted facts. | D2/D5 join existing C4/C3: preserve reported earnings, candidate-only normalization warnings and explicit balance-sheet direction/lag labels. Admit source-bound SSI/EVF/PAN proof; measure accepted and research-usable facts by entity/period. Expand classification, TTM and sector-specific metrics. |
| **C4 Current & relative valuation** | **Done:** engines and B activation for POW/NVL/HAH research P/E TTM. **Measured 27/11:** market-cap proxy 818/1,683 (0 READY), P/B research 691, standard P/B 6. | **Partial:** P/E 0/1,683; 1,681 parent-profit qualifications missing. EV/EBITDA: 0 standard, 57 calculation-ready but unpublished. **In progress:** D3 private derived metrics; public values withheld. | D1-D5 are included in existing C4/C3 valuation truthfulness (2 December DEV): explicit TTM-window/PE/EPS/price/cap/share checks, reported/candidate separation, PNJ retained-input tracing, discovery structural-veto flags and lagged balance-sheet composite labels; HL review pending. First priority: remeasure P/E / TTM / earnings yield after B/D3; retain tier, method, freshness and provenance. Complete and measure EPS/BVPS/EV fields; compare compatible peers/scopes. |
| **C5 Forecasting & intrinsic valuation** | **Partial foundations:** scenario/driver research contracts; existing reverse-valuation path blocked. No measured forecasting/DCF product coverage. | **Blocked outputs:** no qualified intrinsic/reverse evaluator outputs or FCFF/WACC/terminal inputs; forward EPS/P/E and forecasting/DCF engines absent in the 27/11 report. Contracts alone are not an implemented forecast engine. | After C4, bind sourced assumptions/scenarios for a bounded cohort; implement and qualify missing forecast/DCF paths; measure usable outputs. |
| **C6 Investment decision & portfolio** | **Done foundations:** integrated research decision/posture engine and private portfolio/risk context. | **Partial:** decision usefulness depends on C4. **Blocked stronger uses:** capital/risk-budget and execution-policy bindings unavailable; research posture grants no live sizing/trading authority. | Feed qualified valuation into integrated decisions; measure evidence-backed cohort usefulness. Owner retains real trading and goal/risk changes. |
| **C7 RAW / PIT / CA / backtest** | **Done foundations:** prospective capture/T0. **Measured:** 28 complete PIT sessions (05/10–27/11); current run 15, with 423 tickers at depth 15. Two offline forward-only CA factors (HPG/PVD). | **Partial / blocked exact uses:** **RAW live 0 qualified**, 25,076 pending independent verification; Production CA factors 0. CA observations lack terms, publication knowledge time and executed lifecycle. Historical raw probe is not live qualification. PIT membership/factor chains block dependent backtests. | Independently qualify live HOSE bars and governed CA chains; verify capture/T0 linkage anomalies without rewriting sessions. **20-session depth gate around 04/12**, if none missed; 28 aggregate sessions do not satisfy continuous ticker depth. |
| **C8 Learning & calibration** | **Done descriptive outputs:** 49 genuine T0 snapshots, 87,516 decisions. Matured **T+5 19,233 / T+10 15,357 / T+20 12,406**; close-only MFE/MAE, 52 false negatives, 877 failed setups. | **Partial:** **T+60 missing (0)** because builder computes only 1/3/5/10/20. **Blocked calibration:** `EMPIRICAL_SAMPLE_INSUFFICIENT`; trigger/invalidation evaluation lacks conditions retained at T0. | Add T+60; retain trigger/invalidation conditions prospectively. Review sample-qualified calibration after the projected 20-session gate (~04/12); elapsed time grants nothing. |
| **C9 Daily / Dashboard / AI** | **Done / operational:** 27/11 Daily 13/13 stages, remote-verified Handoff; Dashboard truthfulness fix live (#42): Producer-backed coverage, explicit missing values, no fabricated RSI. | **In progress:** valuation/coverage display and labelled liquidity proxy. **Pending evidence:** next-session acceptance and refreshed coverage after releases/activation. Public D3 output stays status-only. | Verify surface filtering and real coverage on the next suitable Owner-launched Daily after fresh READY preflight. Preserve capacity/freeze chains; replay is not a genuine launch. |

Contracts, runtime/status vocabulary and authority limits: [CAPABILITIES](CAPABILITIES.md)
and [AUTHORITY](AUTHORITY.md). These nine areas are not nine new milestones or a replacement
state registry. Current Research progresses while missing audit authority blocks dependent exact uses.

## NEXT EVIDENCE GATE — measured progress

- Qualified-proof SSI/EVF/PAN admission after released #304/#306; distinguish extracted,
  admitted and research-usable facts. Preserve independent readers and source bindings.
- Complete D3 private activation with semantics, freshness and provenance; enforce public
  status-only output and validate/release the DEV
  [Vietstock V-AUTO stop + V-OWNER private use](vietstock_automated_collection_stop_contract.md).
  Tests use the HL-approved empty HOME/USERPROFILE isolation. Rights are per
  surface; keep unrelated permitted work moving.
- Remeasure valuation after B/D3; never relabel 27/11's 0/1,683 as a post-activation count.
- Grow genuine PIT depth toward 20 sessions around **2026-12-04**, if none missed; qualify
  calibration on compatible samples and retained T0 conditions, not the calendar.
- Next suitable ordinary Owner Daily after fresh READY preflight supplies coverage/acceptance.
  No agent launch, rerun, synthetic T0 or historical-session rewrite.
- `official_verification` is conditional on later exact official retained evidence, not first capture.

## AFTER FIRST-REAL ACCEPTANCE — build on completed foundations

First-real capture acceptance is complete. Prioritize C4 valuation and C3 fundamentals,
with C1 coverage/rights and C9 truthful delivery supporting them; then improve C6 decisions
and C5 forecasts/intrinsic inputs. Advance C8 learning and C7 exact uses as evidence permits;
keep operational C2 engines. This is product sequencing, not native lane admission.

Exact-head CI, successful post-merge CI verified immediately before native release, protected
registry/freeze/WIP, capacity pins, frozen-identity chains and no running Daily writer remain
release conditions. Guarded Production ff-only is delegated to the HL; Daily and real trading
remain the Owner's decisions. Compatibility pin updates claim no new capacity measurement.

## LATER — evidence, rights or Owner-reserved decisions

- PIT-adjusted history/backtest/execution replay needs qualified CA/price/volume/membership
  and knowledge-time chains. Historical probes do not qualify live capture automatically.
- Intrinsic valuation needs governed inputs/evaluator outputs; calibration needs compatible
  matured samples, including the currently missing T+60 path.
- Risk-budget/goal changes, costs/licences, expanded access, irreversible or out-of-scope actions
  need the Owner. Routine engineering, dependencies and accepted research activation are HL decisions.
- Preserve DNSE-primary routing, EODHD rejection, retired Vnstock runtime and Vietstock V-AUTO stop/public-value denial.
