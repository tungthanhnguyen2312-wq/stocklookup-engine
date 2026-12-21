# Stock Lookup — Active State

## Release chain

The 2026-12-15 Daily accepted the chain through V13. The Owner Daily on 2026-12-16 passed on the Macro A through B3 chain
(a478f968). Wall time grew from 5,480 to 8,093 seconds. Retained T0 verification
accounted for 2,559 seconds versus 39 the day before. Peak private memory rose
from 7.35 to 7.46 GB. The December 17 Owner Daily accepted B4/B5 on 099f85e8
(session f65d72a3, CORE_AI PASS, 5,246.844 s). Feedback timed out and the Volume
V2 interval set the new commit peak. The [local observer correction](observer_bounds_contract.md)
requires independent release review and subsequent live acceptance. The chain through PR #354 is `93ce5a92` (Lean Daily 2B, private
Dashboard, root V7–V8 and FY cash quality) → `be249612` (Research Suite R2) → `373ce17c`
(docs) → `0ea3988f` (V9, succession and dependency corrections, per-share, EV and reverse DCF).
[Root V10](REPOSITORY_LAYOUT_MIGRATION.md#root-consolidation-v10) separates tactical replay
and reuses verified flow and financial inputs; [Consolidation V11](REPOSITORY_LAYOUT_MIGRATION.md#consolidation-v11)
deduplicates shared valuation helper `_num`; [Root V12](REPOSITORY_LAYOUT_MIGRATION.md#root-consolidation-v12)
retires 4 root Python paths and 2 obsolete `.bat` wrappers (`183 → 179`);
[Root V13](REPOSITORY_LAYOUT_MIGRATION.md#root-consolidation-v13) relocates 10 PIT, CA, evidence-promotion, and risk modules (`179 → 169`); the 2026-12-15 Daily accepted that chain live (PASS, 91 min, 7.35 GB peak).
[Macro A](REPOSITORY_LAYOUT_MIGRATION.md#macro-a--scoped-historical-name-resolution) adds scoped historical-name resolution and retires 6 root compatibility interfaces (`169 → 163`). [Macro B](REPOSITORY_LAYOUT_MIGRATION.md#macro-b--domain-packages-and-foundations)
moved 46 implementations and retired six interfaces in #361 (163 → 111). B2 consolidated the
foundations and deferred modules in #362 (111 → 93). B3 moves the feedback and session
sources and retires eleven redundant root interfaces (93 → 65). B4 (#364) moved 22 domain modules (65 → 43).
B5 packages nine session and input projections (43 → 34). The Owner appointed Codex at native revision
659. Verify deployed heads and current ownership directly. Earlier releases are in [history](internal/ACTIVE_STATE_HISTORY_20261215.md).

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

Routine conflicts: the recorded 2026-11-29 delegation makes the HL the deciding Owner voice (see section 1).

Kinds: **CURRENT FACT**, **HOST-LOCAL** (re-verify), **BLOCKED**, **DEFERRED**, **HISTORICAL**.

## 1. Execution and release (CURRENT FACT)

The Owner's 2026-11-29 standing delegation ([AGENTS](../AGENTS.md), [AI_RULES](AI_RULES.md)) lets the
Head Leader decide roadmap, sequencing, architecture, implementation, agents, milestones, code, config,
contracts, docs and dependencies; execute commit/push/PR/merge/release/guarded Production ff-only; and
activate accepted research within granted rights. Native admission is required; this DEV checkout is not
itself an admitted lane. Live milestone/lease state: `python tools/stocklookup_roadmap.py --check --json`.

**Role binding (CURRENT FACT; re-verify).** OWNER sets goals and grants. HEAD_LEADER is a role, not an
agent. ACTIVE_HL is the agent the live coordinator binds as Integration Owner (`integration_agent`, last
`integration_owner_succession` entry); one per coordinated scope. Agent names in DECISIONS, handoffs or
workstation checkpoints are history: releasing the role neither abolishes it nor appoints anyone.
Succession is only `--transfer-integration-owner` with an Owner note; the successor inherits the standing
delegation as recorded, never more and never a revoked grant. EXECUTOR and REVIEWER act within their task
scope and gain no merge, release or Production authority by taking over work. If the binding or its
Owner-note scope is unclear, merge/release/Production ff fail closed until the Owner or ACTIVE_HL
confirms; independent work continues. See [DECISIONS](DECISIONS.md#2026-12-20--head-leader-role-model-owner-corrective).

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
- Product measures and next steps: [roadmap](ROADMAP_CURRENT.md).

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

The HL decides bounded product work and native sequencing; no automatic successor is implied.
Evidence-dependent PIT/backtest and calibration promotion await qualified inputs and samples. Remeasure
Current Research coverage on the next suitable Owner-launched session; preserve completed session identities.
Capacity pin updates claim no new capacity measurement; integration must preserve the exact receipt chain.
Deferred: `pypdf` 6.21.4 upgrade (PR #314).
