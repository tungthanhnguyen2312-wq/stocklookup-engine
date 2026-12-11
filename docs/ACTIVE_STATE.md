# Stock Lookup — Active State

L9 independent-review follow-up (2026-12-11, LOCAL PREPARATION ONLY): the resolver
refuses a whole future/invalid-dated runtime snapshot as fallback, preserving a valid
snapshot's denominator instead of selecting a historical-looking subset. Resolver and
price presentation share strict calendar-date validation; missing/invalid price dates
are explicitly unavailable. Registry/snapshot identities require nonblank strings.
Existing optional operation artifacts are preserved on failure with explicit manifest
status/refusal; no sealed outputs are deleted. Combined replay, exact-head CI and native
release gates remain pending. Production/Daily remain untouched.

L7 valuation-basis branch follow-up (2026-12-11, LOCAL PREPARATION ONLY): earnings
quality overlay requires a nonempty valid equal V-OWNER snapshot digest and matching
quarter window; missing prior-year seasonal evidence remains insufficient. Compatible
V-OWNER parent-PAT basis and statement scope are required for normalized P/E display.
Both spike/cash observe-only gates and the 14/12 parent-equity alternative session gate
are preserved. Fallback output identity is recomputed. Retained-universe coverage replay,
combined integration and exact-head release gates remain pending; no Production change
or new capacity measurement is claimed.

L8 setup-discovery branch follow-up (2026-12-11, LOCAL PREPARATION ONLY): malformed
OHLCV/duplicate sessions refuse the affected ticker, optional snapshot failures retain
the brief with explicit UNAVAILABLE setup status, and collector memory is released
before feedback. Setup lists must match the requested session. Original evaluated
higher-low windows (T-9..T versus T-20..T-11, excluding T-10), thresholds and ordering
are preserved; changing those windows requires new universe evaluation. Integration,
source-transition/E4 validation and release acceptance remain the Head Leader's gates;
no Production change or new capacity measurement is claimed.

Head Leader and Integration Owner are transferable Owner-appointed roles. Exactly one
Integration Owner is bound by native state at a time; succession uses the existing
`--transfer-integration-owner` mechanism, preserves prior lanes/checkpoints/leases/history,
and binds the successor to the same authority and safety contracts. Claude has held the role since `revision 431` (2026-12-05).

4 December P0 resolves both P0-A (Handoff false-ready refusal, private schema-aware method
validation, isolated retained-session Consumer acceptance) and P0-B on the P0 release
candidate: (1) `resolve_m1_handoff_authority` streams `integrated_investment_decision_product`
and retains compact `_ProjectionDigest` hashes (`3.534 GiB -> 0.706 GiB` commit peak, `-80.0%`,
under `1.5 GiB` guard with exact parity); (2) bounded retained `2026-12-04` (`2,475,560,867 B`)
presentation + restage passed both standalone (`5,036,204,032 B`) and with `2 GiB` held caller
data (`7,189,733,376 B` / `6.696 GiB <= 7 GiB` enforced process/aggregate Job limit) with byte-identical
outputs alongside the retained `2026-12-04` Production guarded Daily; and (3) exact source-transition
compatibility (`p0_handoff_capacity_source_transition_v1.json`) restores `source_matches=True` under
`BOUNDED_RESTAGE_AND_STREAMING_HANDOFF_UNDER_SEVEN_GIB_TREE_20261204` (`8.25 GiB` physical / `10.25 GiB`
commit / `7 GiB` enforced tree ceiling; `+1 B` fails closed to `LEGACY_IID_MODEL`).
Owner authorized governed P0 release, controlled Production fast-forward preserving the `2026-10-26` `PENDING_INPUT_FREEZE`, and recovery of the `2026-12-04` AI Handoff via a corrected immutable successor build (`RELEASED` upon merge, deploy, and Consumer-verified handoff recovery; `LIVE_ACCEPTED` remains pending the next real Owner-launched trading-day Daily run; no weekend Production Daily launch and no `2026-12-02`/`2026-12-03` backfill).
See [P0 checkpoint](internal/P0_HANDOFF_AND_CAPACITY_RECOVERY_20261204.md).

8-9 Dec: scope A; L1/L2 RELEASED (#332/#333, live pending);
[L2](internal/L2_CURRENT_SHARE_BASIS_20261208.md); [L3](internal/L3_VOWNER_DATA_REFRESH_20261209.md).

5 December: Owner appointed Claude Head Leader/Integration Owner (`revision 430 -> 431`) for the
approved Phase 0-4 roadmap. Phase 0-A: T: grew ~17-20 GiB per Daily against the 160 GiB launch floor;
the redundant pre-handoff feedback child is no longer run and sealed sessions older than the newest
two are LZNT1-compressed after verified handoff (bytes/identity unchanged, reversible, no deletion).
See [Phase 0](internal/PHASE0_STORAGE_SURVIVAL_20261205.md).


Phase 0-C: post-handoff feedback after 2026-12-05 publishes immutable row deltas; byte-equal
v3 view ([details](internal/PHASE0C_FEEDBACK_PUBLICATION_20261205.md)).
Phase 0-D: per-session valuation-context copies hardlink the identical primary (~1.1 GB less;
[details](internal/PHASE0D_VALUATION_CONTEXT_DEDUP_20261205.md)). Phase 0 is LIVE_ACCEPTED only on
the next Owner Daily. Program: [note](internal/PROGRAM_20261205_PHASES.md).
Phase 1-B: a LOCAL private Dashboard is refreshed after every Daily
([details](internal/PHASE1B_PRIVATE_DASHBOARD_20261205.md)).


2 December: CORE_AI Daily PASS at #317/`4e20c640`; private handoff remote-verified,
genuine T0 retained; Dashboard NOT_REQUESTED. Research P/E TTM 25/1,683; quality/consistency
live, recurring UNKNOWN; 31 captures DEPTH_PENDING. HOSE recovery released in #318
with exact capacity pins. [Acceptance](internal/DAILY_PIT_RELIABILITY_CLOSEOUT_20261202.md).

Private research candidate #319: 620 observations/52 tickers, ten C3 replacements
and quarantines, ten prospective warning leads. Context 506,741/524,288 bytes;
605 selected, 15 explicit omissions. PUBLIC DENY, NOT_PIT, PRIVATE_ONLY; financial
authority unchanged. Source deployment uses governed release receipts; sealed
Daily/PIT/T0 unchanged. [Validation](internal/EXTERNAL_RESEARCH_INTEGRATION_20261202.md).

December 1 immediate recovery supersedes the insufficient 9.25-GiB profile:
bounded runtime-coherence reads remove a measured 1.004-GiB private peak.
The exact-source finite profile through IID **2,468,596,284 bytes** requires
**8.25 GiB physical / 10.25 GiB commit** and now enforces a **7-GiB aggregate Job**,
with the 7-GiB process maximum and 1/2-GiB physical/commit floors preserved.
No eight-GiB tree may run under that admission budget. Prior measured/ceiling
profiles remain scoped to their original bindings. Fresh Owner-launch READY
remains mandatory; no agent Daily launch.
[Measurements and limits](internal/DAILY_20261201_IMMEDIATE_RESOURCE_RECOVERY.md).

Earnings Quality and Valuation Basis (#317) plus C4/C3 D1-D5 truthfulness updates run beside
K6 P/E TTM (`25/1,683` live research) and private AI handoff; public output is status-only
([lane evidence](internal/EARNINGS_QUALITY_LAYER_20261130.md),
[valuation contract](current_state_relative_valuation_contract.md#earnings-quality-and-valuation-basis--2026-11-30)).

D3 (#310/`d2089f93`, [evidence](internal/D3_PROVIDER_RESEARCH_VALUATION_20261129.md)) allows
VCI/KBS/V-OWNER labeled `PROVIDER_RESEARCH` privately with public status-only; V-AUTO stays OFF
([contract](vietstock_automated_collection_stop_contract.md), [wiring](internal/VOWNER_D3_WIRING_20261129.md)).
Decision 2 (#304, #306) and D4 Valuation B (`POW`/`NVL`/`HAH`) are enabled cleanly without implying
broad P/E coverage or historical PIT.


## 0. Navigation

- Current capabilities: [CAPABILITIES](CAPABILITIES.md).
- Authority: [AUTHORITY](AUTHORITY.md) and its controlling contracts.
- Daily stages: [DAILY_PIPELINE](DAILY_PIPELINE.md).
- Product gaps/next steps: [ROADMAP_CURRENT](ROADMAP_CURRENT.md).
- History: [HISTORICAL_INDEX](HISTORICAL_INDEX.md).

**Authority by domain** (one rule, no ladder and no new authority layer; identical in `AGENTS.md`):
- *Milestone execution state* (current / queued / blocked / startable, checkpoint verification):
  `docs/ROADMAP_STATE.json`, queried with `python tools/stocklookup_roadmap.py` (AI_RULES rule 11).
- *Capability semantics and authority limits*: the controlling contract (`docs/*_contract.md`, cited in
  `AUTHORITY.md`) and the code and tests that implement it.
- *Compact current-state docs* (`ACTIVE_STATE`, `CAPABILITIES`, `AUTHORITY`, `DAILY_PIPELINE`,
  `ROADMAP_CURRENT`): maintained navigation views of the two items above. They add **no** authority; if one
  disagrees with the first two, the first two govern and the view is corrected in the same change.
- *Preserved `STATE.md` / `ROADMAP.md` / `DECISIONS.md`*: history, rationale and recorded invariants; not the
  default current-state source. A compact view never overrides a recorded invariant: surface the conflict
  and obtain an explicit owner decision.

For routine engineering, the recorded 2026-11-29 standing delegation is that explicit
Owner decision: the HL resolves the conflict and updates contracts/code/tests and views
together. Ask the Owner again only for the reserved decisions listed below.

Kinds: **CURRENT FACT**, **HOST-LOCAL** (re-verify), **BLOCKED**, **DEFERRED**, **HISTORICAL**.

## 1. Execution and release (CURRENT FACT)

The Owner's 2026-11-29 standing delegation in [AGENTS](../AGENTS.md) and
[AI_RULES](AI_RULES.md) lets the Owner-appointed Head Leader decide roadmap, sequencing,
architecture, implementation, agents, milestones, code, config, contracts, docs and
dependencies; execute commit/push/PR/merge/release/guarded Production ff-only; and activate
accepted research within granted rights. Claude acts as Head Leader / Integration Owner (native succession, `revision 431`); implementation remains scoped by native admission.
Native admission is required; this DEV checkout is not itself an admitted lane.
The designated coordinator check reports revision 474, `ON_TRACK`, Git `VERIFIED`;
host lane observations are `SKIPPED_NON_COORDINATOR_CLONE`, not live admission proof.

Preserve exact-head review/CI, post-merge CI verified `completed|success` immediately before
native release, protected registries/freezes/WIP, capacity and frozen-identity chains,
full-delta review, ff-only ancestry and valid preflight. No running Daily/PIT/runtime writer
during Production updates; record before/after heads/checks and stop on conflict.
Owner involvement is limited to costs/purchases, licences or Owner-only information,
expanded access/security, investment goal/risk changes, irreversible or out-of-scope actions.
The Owner keeps Daily launch and real trading. Guard refusals are reported, never bypassed.

`git fetch origin main` / `git ls-remote origin refs/heads/main` are live remote verification
methods for an authorized release executor; **local** remote-tracking refs may be stale.

## 2. Daily launch conditions

1. Only the Owner launches Desktop `Stock Lookup Daily.cmd`; no agent, wrapper, scheduler,
   test harness or recovery command may simulate it. No Daily was launched by this task.
2. Launch only with fresh `OWNER_DAILY_HOST_PREFLIGHT_V1` = **READY**.
   **AMBER or BLOCKED must not launch.** See [host contract](owner_daily_host_preflight_contract.md).
   Never lower thresholds or change pagefile policy. Development browser/AI load is normal;
   it does not block offline engineering or justify asking the Owner to free resources.
3. Owner repository preflight checks Producer, Consumer and Dashboard identity, main,
   cleanliness and fast-forwardability. Untracked allowances are **per checkout** in
   `acquisition/checkout_cleanliness_contract.py`: Consumer
   `CONSUMER_APPROVED_UNTRACKED_PREFIXES`; Producer/Dashboard
   `APPROVED_RUNTIME_EVIDENCE_PREFIXES`. These are specific paths, not all `data/`.
   Preserve additive `PENDING_INPUT_FREEZE_AT_ORIGIN_MAIN` registry freezes under the
   [release-sync contract](producer_freeze_release_sync_contract.md); conflicts stop release.
4. No concurrent Daily/Producer writer. Evidence, runtime, session, calendar and window gates
   pass independently of host READY. Credential injection remains local; never expose secrets.

## 3. Capture, marker and T0

`FIRST_REAL_POST_RELEASE_CAPTURE_ACCEPTANCE=RECORDED` for October 5; do not reopen it.
The write-once first marker is published for 2026-10-05 and remains
`CAPTURE_COMPLETENESS_ONLY`. Capture completeness, marker publication and T0 availability
are three separate results. T0 is optional for capture, one-shot per session and fail-soft;
missing T0 stays `UNAVAILABLE`, never backfilled or rebuilt. Seals and snapshots are immutable.
See [capture](prospective_pit_capture_completeness_contract.md) and
[Monday acceptance](monday_live_readiness_closeout_contract.md).

`official_verification` is conditional on later exact retained official ledgers/bodies
and matching names. First capture does not establish RAW, CA or PIT. Without T0, native
T0 volume and leakage evaluation remain unavailable, not vacuously passing.

The Owner's final 2026-11-29 decision keeps the Vnstock runtime **RETIRED**;
no reopening is pending. The three source directions are Vietstock Finance via the
Owner's paid account (V-OWNER) for structured financials, issuer original BCTC for
the Official 9M bridge, and DNSE/Livespeed for market data. This direction preserves
the private-use, official qualification and market-source contracts below.

## 4. Product work in progress

- D3: three use tiers in [AUTHORITY](AUTHORITY.md); provider Current Research extends beyond
  P/E with semantics/provenance/freshness/period/calculation basis and per-surface rights.
  VCI/KBS/V-OWNER private derived metrics are allowed under granted rights; public values
  remain withheld. Historical pins: [P/E-unblock](internal/PE_UNBLOCK_20261129.md),
  [D3 evidence](internal/D3_PROVIDER_RESEARCH_VALUATION_20261129.md).
- D4: Valuation B enabled in [config](../config/dual_reader_ttm_research_config.json);
  POW/NVL/HAH research activation does not imply broad P/E coverage or historical PIT.
- Decision 2: SSI/EVF/PAN runner and admission corrections released (#304, #306); qualified-proof
  admission and usable-output measurement are next. Release is not proof of admitted facts.
- Product measures and next steps are in the nine-capability [roadmap](ROADMAP_CURRENT.md).

## 5. BLOCKED — use-scoped evidence/rights

- Historical RAW is partial; qualified CA factor chain and PIT-adjusted history are absent.
- `ACTIVE_UNIVERSE` remains UNKNOWN without official effective listing/status proof.
- Intrinsic/reverse valuation needs governed evaluator outputs and FCFF/WACC/terminal inputs.
- Execution-grade liquidity, canonical participation/horizon and capital/risk bindings remain
  unavailable. Research posture is separate from real trading and execution authority.
- Current provider research need not wait for historical PIT; only dependent uses withhold.
- Vietstock V-AUTO collection remains OFF. V-OWNER Owner-account structured imports,
  derived metrics and labeled figures are allowed locally and on private Consumer/AI
  Handoff surfaces, with PROVIDER_RESEARCH tier and attribution. No raw/bulk export or
  public values. Official issuer/exchange/VSDC/SSC sources remain independent.
  DEV integration tests still require the canonical publisher/CIM environment; native
  release is pending ([inventory](internal/VIETSTOCK_COLLECTION_STOP_20261129.md)).

## 6. HOST-LOCAL and HISTORICAL

Host capacity/readiness observations must be refreshed at Owner launch, not copied from history.
October 4's first marker is null / zero-capture observation was superseded on October 5.
October 2 T0 remains UNAVAILABLE. Earlier cold/warm resource measurements, receipts and
old local/unreleased labels are retained in
[ACTIVE_STATE history](internal/ACTIVE_STATE_HISTORY_20261125.md) and the
[historical index](HISTORICAL_INDEX.md); they do not describe current release status.

## 7. DEFERRED and next action

Next action: Phase 1 lanes 1-A lean Daily and 1-B private surface ACTIVE under the HL.
Evidence-dependent PIT/backtest and calibration promotion await qualified inputs and samples.
The HL decides bounded product work and native sequencing; no automatic successor is implied.
Complete qualified-proof Decision 2 admission and D3 scoped activation, then measure Current Research
coverage on the next suitable Owner-launched session. Preserve completed session identities.
No new capacity measurement is claimed. The follow-up dependency-pin corrective requires
the released D2 corrective predecessor; integration must preserve the exact receipt chain.
