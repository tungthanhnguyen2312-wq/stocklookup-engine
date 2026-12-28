# Stock Lookup — Active State

## Now — 2026-12-28 (CURRENT FACT; re-verify heads)

The Owner redirected the product on 2026-12-27: [decision](DECISIONS.md#2026-12-27--owner-strategic-realignment),
[goal](PRODUCT_NORTH_STAR.md), [phases](ROADMAP_CURRENT.md).

- **In Production:** the engine chain through #495 (`d7bd6324`, 28 December 17:54): exchange-move handling, weekly scoring, faster stages, US macro fix.
- **Last manual Daily:** 28 December, PASS, 75 min 42 s, highest single process 4.8 GB, on the code before #495. All 299 moved codes are on HOSE;
  189 traded that day. December: 25 runs, 6 stopped (2 low memory, 2 source not synced, 2 errors).
- **Automatic Daily:** **LIVE** since 28 December 17:55. The starter lives in the private local `owner-desk` repository; the Windows task runs it at 16:15
  whether or not an AI application is open. It observed 28 December correctly. First automatic run: 29 December; read its record in
  `owner-desk/state/daily_autorun_<date>.json` before calling it proven.
- **Weekly scoring (#495):** old judgments are scored on the last session of a week; about 11 minutes less on other days. Between 24 and
  25 December none of 73,538 settled results changed. In Production, first measured by the 29 December Daily. `STOCK_LOOKUP_FEEDBACK_DAILY=1` restores daily.
- **Holdings:** the newest file in `~/.stocklookup/portfolio/owner_statements/` is the record. The September workbook import is reported as
  superseded and no longer read as current holdings. A damaged statement stops the holdings section; it never falls back to old quantities.
- **Private research page:** 15 companies in `owner-desk`, each with a main valuation, a cross-check and its own warnings. HPG was the first, built from real retained results, in `owner-desk`. It also shows dated
  interest-rate, exchange-rate and oil figures as context; no verdict uses them. An independent first reader tested it on 28 December.
  Not yet confirmed in use by the Owner.
- **Host check:** a hidden `-EncodedCommand` helper of an unrelated program used to stop both the capture and Daily with
  `WRITER_STATE_UNKNOWN`. The check now reads that text and applies the same writer rules; unreadable text still blocks.
- **Release rule that bites:** while the October 26 input freeze is pending, Daily does not fast-forward. Production HEAD must
  equal `origin/main` before 16:15 or Daily stops.

Earlier release chain: [history](internal/ACTIVE_STATE_HISTORY_20261215.md).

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
Real trading stays with the Owner. Guard refusals are reported, never bypassed.

`git fetch origin main` / `git ls-remote origin refs/heads/main` are live remote verification
methods for an authorized release executor; **local** remote-tracking refs may be stale.

## 2. Daily launch conditions

1. Daily starts by the Owner's click on Desktop `Stock Lookup Daily.cmd`, or by the one Windows task at 16:15 on trading
   days that calls the same launcher. **Task state: LIVE** since 2026-12-28 17:55 (authorized 2026-12-27). It waits for the capture, starts at most twice a day, retries only passing faults and has an off switch.
   No agent, test harness or recovery command starts Daily otherwise.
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
Current Research coverage on the next suitable real session; preserve completed session identities.
Capacity pin updates claim no new capacity measurement; integration must preserve the exact receipt chain.
Deferred: `pypdf` 6.21.4 upgrade (PR #314).
