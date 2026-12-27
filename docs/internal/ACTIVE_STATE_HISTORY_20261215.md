# ACTIVE_STATE history relocated 2026-12-15

Verbatim blocks moved out of `docs/ACTIVE_STATE.md` (docs navigation simplification, base `fc540125`) so the
active set is read quickly. Nothing is rewritten; these are dated, completed or superseded records.
Live state stays in `docs/ACTIVE_STATE.md`. Earlier relocations: [2026-11-25](../ACTIVE_STATE_HISTORY_20261125.md).

## From: header (release and phase notes, 2026-12-01 .. 2026-12-14)

Wave 1 release 2026-12-14 (#350, main `93ce5a92`, Production ff): #344 Lean Daily 2B, #345 private Dashboard,
#346 README, #348 root V7+V8, P2/P5 FY cash quality, P3 mapping benchmark; `LIVE_ACCEPTED` pending next Owner Daily.
Research Suite (#353, main `be249612`): research cards/conditions/desk, view R2, audit overlay, Value Trap
diagnostics, valuation integrity; offline private only. [Lean Daily](../lean_daily_phase2b_contract.md).

Wave 1+2 (2026-12-11): Phase 1-A.2a calendar reuse, L9 price freshness, L6 communication truthfulness, L7 parent-equity P/B + earnings-quality gate, L8 base setup watch + E4 V2 transition, W2-RAM bounded reader, W2-SHARES VSDC conflict guard (`LIVE_ACCEPTED` pending next Owner Daily).

Head Leader and Integration Owner are transferable Owner-appointed roles. Exactly one
Integration Owner is bound by native state at a time; succession uses the existing
`--transfer-integration-owner` mechanism, preserves prior lanes/checkpoints/leases/history,
and binds the successor to the same authority and safety contracts. Claude holds the role (native state; earlier Antigravity tenure from `revision 484`).

4 December P0 resolves P0-A (Handoff false-ready refusal, private validation, isolated replay) and P0-B (`resolve_m1_handoff_authority` streaming, `3.534 -> 0.706 GiB`; `7 GiB` enforced Job ceiling; `p0_handoff_capacity_source_transition_v1.json`); `LIVE_ACCEPTED` pending next Owner trading-day Daily. See [P0 checkpoint](P0_HANDOFF_AND_CAPACITY_RECOVERY_20261204.md).

8-9 Dec: scope A; L1/L2 RELEASED (#332/#333, live pending);
[L2](L2_CURRENT_SHARE_BASIS_20261208.md); [L3](L3_VOWNER_DATA_REFRESH_20261209.md).

5 December: Owner appointed Claude Head Leader/Integration Owner (`revision 430 -> 431`) for the
approved Phase 0-4 roadmap. Phase 0-A: T: grew ~17-20 GiB per Daily against the 160 GiB launch floor;
the redundant pre-handoff feedback child is no longer run and sealed sessions older than the newest
two are LZNT1-compressed after verified handoff (bytes/identity unchanged, reversible, no deletion).
See [Phase 0](PHASE0_STORAGE_SURVIVAL_20261205.md).


Phase 0-C: post-handoff feedback after 2026-12-05 publishes immutable row deltas; byte-equal
v3 view ([details](PHASE0C_FEEDBACK_PUBLICATION_20261205.md)).
Phase 0-D: per-session valuation-context copies hardlink the identical primary (~1.1 GB less;
[details](PHASE0D_VALUATION_CONTEXT_DEDUP_20261205.md)). Phase 0 is LIVE_ACCEPTED only on
the next Owner Daily. Program: [note](PROGRAM_20261205_PHASES.md).
Phase 1-B: a LOCAL private Dashboard is refreshed after every Daily
([details](PHASE1B_PRIVATE_DASHBOARD_20261205.md)).


2 December: CORE_AI Daily PASS at #317/`4e20c640`; private handoff remote-verified,
genuine T0 retained; Dashboard NOT_REQUESTED. Research P/E TTM 25/1,683; quality/consistency
live, recurring UNKNOWN; 31 captures DEPTH_PENDING. HOSE recovery released in #318
with exact capacity pins. [Acceptance](DAILY_PIT_RELIABILITY_CLOSEOUT_20261202.md).

Private research candidate #319: 620 observations/52 tickers, ten C3 replacements
and quarantines, ten prospective warning leads. Context 506,741/524,288 bytes;
605 selected, 15 explicit omissions. PUBLIC DENY, NOT_PIT, PRIVATE_ONLY; financial
authority unchanged. Source deployment uses governed release receipts; sealed
Daily/PIT/T0 unchanged. [Validation](EXTERNAL_RESEARCH_INTEGRATION_20261202.md).

December 1 immediate recovery supersedes the insufficient 9.25-GiB profile:
bounded runtime-coherence reads remove a measured 1.004-GiB private peak.
The exact-source finite profile through IID **2,468,596,284 bytes** requires
**8.25 GiB physical / 10.25 GiB commit** and now enforces a **7-GiB aggregate Job**,
with the 7-GiB process maximum and 1/2-GiB physical/commit floors preserved.
No eight-GiB tree may run under that admission budget. Prior measured/ceiling
profiles remain scoped to their original bindings. Fresh Owner-launch READY
remains mandatory; no agent Daily launch.
[Measurements and limits](DAILY_20261201_IMMEDIATE_RESOURCE_RECOVERY.md).

Earnings Quality and Valuation Basis (#317) plus C4/C3 D1-D5 truthfulness updates run beside
K6 P/E TTM (`25/1,683` live research) and private AI handoff; public output is status-only
([lane evidence](EARNINGS_QUALITY_LAYER_20261130.md),
[valuation contract](../current_state_relative_valuation_contract.md#earnings-quality-and-valuation-basis--2026-11-30)).

D3 (#310/`d2089f93`, [evidence](D3_PROVIDER_RESEARCH_VALUATION_20261129.md)) allows
VCI/KBS/V-OWNER labeled `PROVIDER_RESEARCH` privately with public status-only; V-AUTO stays OFF
([contract](../vietstock_automated_collection_stop_contract.md), [wiring](VOWNER_D3_WIRING_20261129.md)).
Decision 2 (#304, #306) and D4 Valuation B (`POW`/`NVL`/`HAH`) are enabled cleanly without implying
broad P/E coverage or historical PIT.



## From: 1. Execution and release (stale role/revision statements, superseded 2026-12-14)

The Owner's 2026-11-29 standing delegation in [AGENTS](../AGENTS.md) and
[AI_RULES](../AI_RULES.md) lets the Owner-appointed Head Leader decide roadmap, sequencing,
architecture, implementation, agents, milestones, code, config, contracts, docs and
dependencies; execute commit/push/PR/merge/release/guarded Production ff-only; and activate
accepted research within granted rights. Antigravity acts as Head Leader / Integration Owner (native succession, `revision 484`); implementation remains scoped by native admission.

The designated coordinator check reports revision 474, `ON_TRACK`, Git `VERIFIED`;
host lane observations are `SKIPPED_NON_COORDINATOR_CLONE`, not live admission proof.


## From: docs/ROADMAP_CURRENT.md (dated notes, relocated 2026-12-15)

**8-9 Dec:** scope A; L1/L2 RELEASED (#332/#333);
[L2](L2_CURRENT_SHARE_BASIS_20261208.md); [L3](L3_VOWNER_DATA_REFRESH_20261209.md).

## 2 December retained update

Dated history: 2 December CORE_AI Daily PASS at `4e20c640`; research P/E TTM 25/1,683; Dashboard
NOT_REQUESTED (last public session 27/11); 31 capture sessions DEPTH_PENDING
([closeout](DAILY_PIT_RELIABILITY_CLOSEOUT_20261202.md)).


## From: docs/CAPABILITIES.md preamble (dated release notes, relocated 2026-12-15)

2 December: Earnings Quality/consistency released in #317; HOSE recovery in #318.
Research P/E TTM 25/1,683; weighted EPS TTM 0; recurring UNKNOWN.
[Acceptance](DAILY_PIT_RELIABILITY_CLOSEOUT_20261202.md).

External research #319: **EXPERIMENTAL / NON_VOTING**, 620 observations/52 tickers,
ten scale corrections and ten warning leads; lossless bounded private context.
PUBLIC DENY, NOT_PIT, PRIVATE_ONLY; no financial authority promotion. Governed
release receipts record source deployment. [Contract](../external_research_observations_contract.md),
[validation](EXTERNAL_RESEARCH_INTEGRATION_20261202.md).

[Historical pairing](../official_prior_period_pairing_daily_frozen_source_transition_v1_contract.md):
local Daily integration/card validation; non-voting, gate/authority unchanged.

C4/C3 valuation truthfulness (2 December DEV, HL review pending): P/E/EPS
window and price/cap/share consistency diagnostics, candidate-only one-off
warnings with normalized P/E unavailable, structural discovery contradiction
flags and balance-sheet direction/lag labels. Private new-session delivery only;
no new numerical authority or Daily measurement. [Contract](../current_state_relative_valuation_contract.md#cross-metric-truthfulness).

Local PR167 [comparison](../integrated_investment_opportunity_comparison_v1_contract.md)/[discovery](../thesis_opportunity_discovery_v1_contract.md): ratio, divergence and trajectory research;
`action-center --compare` / `--thesis-discovery`. Non-voting; no score or posture change.

[Development lanes](../parallel_domain_development_control_plane_v1_contract.md): PR134; native admission only; no runtime authority.
[Wave 1 replay](../SYSTEM_MAP.md#wave-1-historical-replay-relocation--2026-10-13): PR139; 34 `tools/replay/` modules; `FROZEN_HISTORICAL / NON_VOTING / OFFLINE_ONLY`; identity/evidence unchanged.
Decision-intelligence closure (2026-10-07, `decision_intelligence_coverage_calibration/v1`): coverage/calibration context only; non-voting, no sizing/recommendation. Read-only inspection PR116 ([scope](../research_inspection_integrity_v1_contract.md)); [evidence](DECISION_INTELLIGENCE_COVERAGE_AND_CALIBRATION_CLOSURE_20261007.md).
Macro V1: Daily/AI/cockpit wired; Oct 8 live acceptance verified (`MACRO_REGIME_20261008_LIVE_ACCEPTED`; identities in ACTIVE_STATE); source authority unchanged.

# Moved from ACTIVE_STATE on 2026-12-27

## Release chain

The 2026-12-15 Daily accepted the chain through V13. The Owner Daily on 2026-12-16 passed on the Macro A through B3 chain
(a478f968). Wall time grew from 5,480 to 8,093 seconds. Retained T0 verification
accounted for 2,559 seconds versus 39 the day before. Peak private memory rose
from 7.35 to 7.46 GB. The December 17 Owner Daily accepted B4/B5 on 099f85e8
(session f65d72a3, CORE_AI PASS, 5,246.844 s). Feedback timed out and the Volume
V2 interval set the new commit peak. The [local observer correction](../observer_bounds_contract.md)
requires independent release review and subsequent live acceptance. The chain through PR #354 is `93ce5a92` (Lean Daily 2B, private
Dashboard, root V7–V8 and FY cash quality) → `be249612` (Research Suite R2) → `373ce17c`
(docs) → `0ea3988f` (V9, succession and dependency corrections, per-share, EV and reverse DCF).
[Root V10](../REPOSITORY_LAYOUT_MIGRATION.md#root-consolidation-v10) separates tactical replay
and reuses verified flow and financial inputs; [Consolidation V11](../REPOSITORY_LAYOUT_MIGRATION.md#consolidation-v11)
deduplicates shared valuation helper `_num`; [Root V12](../REPOSITORY_LAYOUT_MIGRATION.md#root-consolidation-v12)
retires 4 root Python paths and 2 obsolete `.bat` wrappers (`183 → 179`);
[Root V13](../REPOSITORY_LAYOUT_MIGRATION.md#root-consolidation-v13) relocates 10 PIT, CA, evidence-promotion, and risk modules (`179 → 169`); the 2026-12-15 Daily accepted that chain live (PASS, 91 min, 7.35 GB peak).
[Macro A](../REPOSITORY_LAYOUT_MIGRATION.md#macro-a--scoped-historical-name-resolution) adds scoped historical-name resolution and retires 6 root compatibility interfaces (`169 → 163`). [Macro B](../REPOSITORY_LAYOUT_MIGRATION.md#macro-b--domain-packages-and-foundations)
moved 46 implementations and retired six interfaces in #361 (163 → 111). B2 consolidated the
foundations and deferred modules in #362 (111 → 93). B3 moves the feedback and session
sources and retires eleven redundant root interfaces (93 → 65). B4 (#364) moved 22 domain modules (65 → 43).
B5 packages nine session and input projections (43 → 34). The Owner appointed Codex at native revision
659. Verify deployed heads and current ownership directly. Earlier releases are in [history](ACTIVE_STATE_HISTORY_20261215.md).
