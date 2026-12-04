# Stock Lookup — Active State

Head Leader and Integration Owner are transferable Owner-appointed roles. Exactly one
Integration Owner is bound by native state at a time; succession uses the existing
`--transfer-integration-owner` mechanism, preserves prior lanes/checkpoints/leases/history,
and binds the successor to the same authority and safety contracts. The Owner appointed Codex to succeed native predecessor Claude on 2026-12-04, and subsequently
appointed Antigravity to succeed Codex (`revision 420 -> 422`) to complete bounded P0-B recovery;
this grants no release or Daily launch authority beyond the current bounded DEV checkpoint.

4 December P0 resolves both P0-A (Handoff false-ready refusal, private schema-aware method
validation, isolated retained-session Consumer acceptance) and P0-B on the local `REVIEW_READY`
DEV candidate: (1) `resolve_m1_handoff_authority` now streams `integrated_investment_decision_product`
and retains compact `_ProjectionDigest` hashes (`3.534 GiB -> 0.706 GiB` commit peak, `-80.0%`,
under `1.5 GiB` guard with exact parity); (2) bounded retained `2026-12-04` (`2,475,560,867 B`)
presentation + restage passed both standalone (`5,036,204,032 B`) and with `2 GiB` held caller
data (`7,189,733,376 B` / `6.696 GiB <= 7 GiB` enforced process/aggregate Job limit) with byte-identical
outputs alongside the retained `2026-12-04` Production guarded Daily; and (3) exact source-transition
compatibility (`p0_handoff_capacity_source_transition_v1.json`) restores `source_matches=True` under
`BOUNDED_RESTAGE_AND_STREAMING_HANDOFF_UNDER_SEVEN_GIB_TREE_20261204` (`8.25 GiB` physical / `10.25 GiB`
commit / `7 GiB` enforced tree ceiling; `+1 B` fails closed to `LEGACY_IID_MODEL`).
No Production change, Daily launch, or release authority yet.
See [P0 checkpoint](internal/P0_HANDOFF_AND_CAPACITY_RECOVERY_20261204.md).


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

The Earnings Quality and Valuation Basis continuation is released in #317 beside
K6 P/E TTM and the private AI handoff. Public output is status-only;
missing quality operands and note-level/cycle conclusions remain unavailable or
unknown. See [lane evidence](internal/EARNINGS_QUALITY_LAYER_20261130.md)
and the [valuation contract](current_state_relative_valuation_contract.md#earnings-quality-and-valuation-basis--2026-11-30).

The 2 December delegated DEV correction folds D1-D5 into existing C4/C3
valuation truthfulness: explicit P/E/EPS TTM windows and consistency reasons;
reported versus research-candidate normalization separation; retained PNJ
price/share tracing; discovery structural-veto flags; and balance-sheet-only
composite labels with quarter lag. No new milestone or Daily measurement.
New delivery fields apply from the 2026-12-02 session; earlier sealed bytes remain
unchanged. HL review and native integration/release remain pending. See the
[valuation invariant](current_state_relative_valuation_contract.md#cross-metric-truthfulness).

The delegated external AI-web research store is implemented in DEV with a pinned
222-observation private snapshot. Unverified forecasts, reported bank KPIs and
share/CA observations remain separate from official, computed and TTM authority.
The 27/11 price/share/CA replay awaits explicit retained inputs; HL staging/review
and native release remain pending. See the [contract](external_research_observations_contract.md)
and [task evidence](internal/EXTERNAL_RESEARCH_STORE_20261129.md).

As of 2026-11-29. The HL's delegated task reports Production `db406cd3`, D3 live,
and Valuation B ON for POW/NVL/HAH research P/E TTM (Owner D4). Production/remote
heads were not independently rechecked by this edit-only DEV task.
This is supplied activation state, not a fresh Daily coverage measurement.
The 2026-11-27 P/E measurement is **0/1,683**; do not mix its date with the activation.
Dashboard truthfulness fix is live (Dashboard PR #42). SSI/EVF/PAN Decision 2 runner
and admission fixes released (#304, #306); qualified-proof admission is next.
D3 is live per the HL: VCI/KBS derived metrics allowed privately; public Dashboard status-only.
Vietstock V-AUTO stays default OFF. V-OWNER manually downloaded Finance files and
structured imports are allowed privately as attributed PROVIDER_RESEARCH; raw/bulk
exports and public values remain denied. DEV integration validation/native release are pending
([contract](vietstock_automated_collection_stop_contract.md)).
The delegated V-OWNER D3 wiring is implemented in DEV: the enabled snapshot pin
loads verified retained Owner exports after Official/D2 and before retained VCI/KBS.
Missing/corrupt snapshots remain absent without breaking Daily. The 27/11 replay
is current research using vendor dates, not historical PIT or a new Daily result.
See [wiring evidence](internal/VOWNER_D3_WIRING_20261129.md); HL staging, review,
retention into Production and native release remain pending.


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
accepted research within granted rights. Codex acts as Head Leader / Integration Owner following the Owner-directed native succession on 4 December; implementation remains scoped by native admission.
Native admission is required; this DEV checkout is not itself an admitted lane.
The designated coordinator check reports revision 415, `ON_TRACK`, Git `VERIFIED`;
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
This edit-only task performs neither remote Git operations nor release/deployment.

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
  VCI/KBS private derived metrics are allowed under the HL's bounded scope; public provider
  values remain withheld. KBS terms remain UNVERIFIED in the supplied rights review.
  DEV grants/public filters and the D3 capacity compatibility chain are encoded.
  Vietstock V-OWNER/V-AUTO compatibility now follows the PE-unblock successor at
  #310 (`d2089f93`), with exact post-PE archives and conserved E4 identity.
  The [P/E-unblock follow-up](internal/PE_UNBLOCK_20261129.md) bridges the already-pinned
  VCI balance-sheet monetary proof and retained acquisition timestamp: 27/11 private P/B
  research coverage 6 -> 327, BVPS 0 -> 415; exact borrowing-operand lineage repair
  raises EV 0 -> 333. The resumed TTM implementation sums four proven standalone
  quarters, selects latest retained vintages, supports proven YTD subtraction and
  emits separate current-share proxy / weighted-average EPS, yield and ROE/ROA TTM.
  P/E/TTM and both EPS variants remain 0/1,683: flow monetary/period/scope/gap/conflict
  proof is missing; no weighted-average share facts are retained. Legacy unimplemented
  sector P/E TTM N/A becomes a specific input blocker; official/D2 and industrial N/A win.
  The seven-pin PE compatibility successor now follows D3 with exact predecessor archives
  and historical E4 conservation; no new capacity measurement or release authority.
  All four prior legacy-failure claims pass on clean D3 main and this branch.
  Focused validation: 419 passed, one Windows/POSIX skip, two explicit exclusions
  (baseline-reproduced sandbox inventory probe and missing September evidence).
  The fresh 27/11 replay is awaiting its retained-evidence root; see the follow-up report. See also [D3 evidence](internal/D3_PROVIDER_RESEARCH_VALUATION_20261129.md).
  These are offline DEV replay measurements, with no release claimed.
- D4: Valuation B enabled in [config](../config/dual_reader_ttm_research_config.json);
  POW/NVL/HAH research activation does not imply broad P/E coverage or historical PIT.
- Decision 2: SSI/EVF/PAN runner and admission corrections released (#304, #306); qualified-proof
  admission and usable-output measurement are next. Release is not proof of admitted facts.
- Product measures and next steps are in the nine-capability [roadmap](ROADMAP_CURRENT.md).
  The HL-supplied executive, RAW/PIT/T+ audit and rights-review copies in `.hl-context/`
  supply the dated measurements: 28 PIT sessions, current run 15; 20-session gate around
  04/12 if none missed; RAW live qualified 0. Matured T+5/T+10/T+20: 19,233/15,357/12,406;
  T+60 missing. These measure 27/11, not new post-activation coverage.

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

Evidence-dependent PIT/backtest and calibration promotion await qualified inputs and samples.
The HL decides bounded product work and native sequencing; no automatic successor is implied.
Complete qualified-proof Decision 2 admission and D3 scoped activation, then measure Current Research
coverage on the next suitable Owner-launched session. Preserve completed session identities.
No new capacity measurement is claimed. The follow-up dependency-pin corrective requires
the released D2 corrective predecessor; integration must preserve the exact receipt chain.
