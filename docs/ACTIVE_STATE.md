# Stock Lookup — Active State

## Release chain (as of 2026-12-15; all `LIVE_ACCEPTANCE_PENDING` until the Owner's next Daily, 2026-12-15 16:00)

`main` = `373ce17c`. Chain: `93ce5a92` Wave 1 (#350: Lean Daily 2B, private Dashboard, root V7+V8, FY cash
quality, mapping benchmark; Production ff) -> `be249612` #353 Research Suite (research cards/conditions/desk,
private view R2, audit overlay, Value Trap diagnostics, valuation integrity; offline private only) ->
`373ce17c` #351 docs. Earlier waves (L1-L9, Phase 0-1, P0 handoff/capacity, D3/D4, Decision 2) are
`LIVE_ACCEPTED` pending or accepted per [history](internal/ACTIVE_STATE_HISTORY_20261215.md); exact heads
live in native state, not here.

Wave 2026-12-15 (PR from `integ/wave-20261215`, Production ff with it): Root Consolidation V9 (17 root modules moved:
15 retired legacy provider-sync modules to `tools/replay/legacy_provider_sync/`, `evidence_registry` to
`tools/replay/pilots/`, `pit_price_reconstruction_contract` to `stocklookup_core/evidence/`), roadmap transitive
interface-dependency and native-succession legacy-lease correctives, research per-share/dilution, EBITDA/EV and
reverse-DCF wiring (no Daily-path change); `LIVE_ACCEPTED` pending next Owner Daily.
Deferred: `pypdf` 6.21.4 security upgrade (extraction parity differences; PR #314).

Roles: Claude is Head Leader and Integration Owner (native revision 585+, Owner reappointed 2026-12-14,
succeeding Codex). Roles are transferable Owner-appointed roles; exactly one Integration Owner is bound by
native state; succession uses `--transfer-integration-owner` and preserves lanes, checkpoints, leases and history.
Daily/PIT launch is Owner-only.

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

Next action: the Owner's Daily (2026-12-15 16:00) is the live acceptance event for Wave 1, #353 and #351;
including the 2026-12-15 wave (V9, roadmap correctives, research fields).
The HL decides bounded product work and native sequencing; no automatic successor is implied.
Evidence-dependent PIT/backtest and calibration promotion await qualified inputs and samples. Remeasure
Current Research coverage on the next suitable Owner-launched session; preserve completed session identities.
Capacity pin updates claim no new capacity measurement; integration must preserve the exact receipt chain.
Deferred: `pypdf` 6.21.4 upgrade (PR #314).
