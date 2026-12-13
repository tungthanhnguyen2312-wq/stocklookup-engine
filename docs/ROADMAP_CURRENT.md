# Stock Lookup — Current Roadmap

History: [ROADMAP.md](ROADMAP.md); execution: ROADMAP_STATE.json.
Observed base/main 2026-10-14 `f582bfab80dac6d206083a0bd4a0ba57db199691`.
Nothing below auto-starts; native standing admission required (AI_RULES 11).
Facts: [ACTIVE_STATE.md](ACTIVE_STATE.md).

## NOW — STOCKLOOKUP_PRODUCER_DEEP_SIMPLIFICATION (ACTIVE SOURCE LANE)

[Scope](parallel_domain_development_control_plane_v1_contract.md): disjoint native lanes;
Owner merge gate. PR133 released; post-merge CI PASS (38318598892).
2026-10-14: PR145 and all five post-merge CI jobs released; native rev93 financial computation lane ACTIVE. One bounded Codex-owned implementation wave; existing identities and Consumer/Dashboard interfaces preserved. Conditional validated source push/PR/merge authorized; no production/Daily/evidence writes, authority promotion or automatic successor.
V3 PR131 merged `d11b101`; V2 PR130 merged `d53999b`.
E5 PR127 merged `70fbba9`; post-merge CI PASS (38190156979).
E4 PR126 merged `e9ee2fe`; four post-merge jobs PASS (38186488312).
E2/E3 PR125 merged `0061d5f`; four post-merge jobs PASS (38181224017).
E1 PR124 released `e990004`; four post-merge jobs PASS (38148897543).
E0 COMPLETE at PR123 `56cdc36`; four post-merge jobs PASS (38139163689).
Queue empty. Existing evidence and authority remain unchanged.
PR119 COMPLETE at `d1c9c805`; four post-merge jobs PASS (38105025004).
Fiscal mapping lacks issuer calendar/covered-period/provider-label/publication proof;
existing semantics knowledge time is insufficient. No automatic conversion/promotion.
Capacity Phase 1 COMPLETE: PR99 `168e0f7`, CI 37893984528 success;
zero production reclaim/activation. [Contract](capacity_recovery_phase1_contract.md).

Vault V1 COMPLETE (PR97): offline snapshot/SQLite, 77 candidates, zero deletion authority;
C capacity and production/retention approvals gated. [Contract](vault_incremental_snapshot_contract.md).

Economics V1 COMPLETE: PR96; [offline limits](long_term_company_economics_evidence_contract.md).

## PRIOR — `MACRO_REGIME_CANONICAL_DAILY_CONSUMER_AND_TEMPORAL_CORRECTIVE_V1` (COMPLETE)

Macro Daily/AI/cockpit and October 8 live acceptance are recorded in ACTIVE_STATE.
No successor; SBV UNKNOWN. [Contract](macro_market_regime_decision_context_contract.md).

## PRIOR — retained financial evidence checkpoints (COMPLETE)

Retained financial qualification and blockers remain in ACTIVE_STATE and the linked
checkpoint record. Strict shares/valuation remain zero; completed sessions immutable.
The campaign authorizes no Daily; October 8 Owner completion is recorded separately.
[Campaign and exact blockers](internal/STOCK_LOOKUP_AUTONOMOUS_CAMPAIGN_20261008.md).
[Exact prior checkpoint facts](long_term_company_economics_evidence_contract.md#retained-prior-checkpoint-detail).

The prior operational gate `FIRST_REAL_POST_RELEASE_CAPTURE_ACCEPTANCE` remains RECORDED
for October 5; the new analytical checkpoint does not reopen that gate.

Completed research foundations remain non-voting; contracts/measurements are indexed in ACTIVE_STATE.
None starts a successor or supplies capital decisions.

The Forex idea bank is not a roadmap entry.

**2026-10-06 Phase C release:** reviewed candidate `3231616022213aac7f8c75e164c1f403566ee12c`,
`RESIDUAL_PEAK_CORRECTIVE_READY`. Heavy path peaked at 4.03 GiB private; separate Owner
completion/handoff at 5.51 GiB, both under the unchanged 7-GiB guard, with exact semantic
parity and no authority effect. Disk must be READY before Daily. Depth2 stays `DEPTH_PENDING`.
[Whole model and review](internal/PHASE_C_WHOLE_PIPELINE_RESOURCE_CLOSEOUT_20261006.md);
[V1 proof](internal/POST_FIRST_REAL_DAILY_PHASE_C_RESOURCE_SIMPLIFICATION_20261006.md).
October 5 capture/marker/T0 identities and 10.23-GiB historical peak remain unchanged in
ACTIVE_STATE; `official_verification` stays conditional, RAW/CA closed, journal COMPLETE.
[Exact historical release and acceptance detail](long_term_company_economics_evidence_contract.md#retained-prior-checkpoint-detail).

The next ordinary Daily is the next completed market session after a fresh READY host preflight.
It is not a new milestone. `queued_next` stays empty.

## NEXT EVIDENCE GATE — time-driven, not milestones

These advance by accumulating real sessions, not by implementation:
- Contiguous governed capture depth at 20 / 21 / 50 / 60 / 120 / 250 sessions
  (`READY_FOR_BOUNDED_EVALUATION` is an invitation to a separately governed review, never authorization).
- Outcome maturity: T+20 / T+60 decisions mature only after their windows; foreign-flow 10 / 20-session cohorts.
- Calendar forward coverage: `CALENDAR_REFRESH_NEEDED` when known forward coverage drops below the
  60-session maximum outcome horizon (no invented refresh schedule).
- Later official verification of prospective RAW from exact retained ledgers.

## AFTER FIRST-REAL ACCEPTANCE — candidates, bounded admission required

1. **Record the first-real result** — done in this control plane (docs only; no runtime change). Phase C resource architecture is released above.
2. **Control-plane simplification Phase B** (COMPLETE_LOCAL; release gated): trim obsolete agent context,
   use explicit coordinator/lane handoffs and avoid duplicate live audits. Historical files, markers,
   parser fields/errors and native roadmap contracts remain preserved; footprint/time measured.
3. **Simplification Phase C** (released): measured allocation causes and immutable
   session sizes remain in the linked acceptance and
   [host preflight](owner_daily_host_preflight_contract.md) /
   [feedback containment](owner_daily_feedback_resource_containment_contract.md)
   contracts. Further runtime work needs measured justification; historical
   instruction attribution is unavailable.
4. **Capacity-chain / historical source-binding simplification** (candidate, post-Monday release; Owner note 2026-12-13).
   Evidence: the #349 rehearsal failed 25 hermetic tests only because #348 relocated pinned roots — 17 capacity
   `source_matches`, 1 relocation-union contract, then 3 historical "before" byte readers that read relocated paths
   from ROOT. Fixed by one more corrective (`root_consolidation_v7_v8_corrective`, 97 archived predecessor files) and a
   SHA-verified archive fallback (cc3d0fd9). Each file move now costs a corrective + archive + chain test. Scope for a
   bounded proposal: path-independent pins (content identity, not location), one shared historical-bytes resolver, and
   compaction of the exact-chain tests — without weakening receipt immutability or capacity ceilings. Not started.

## LATER — blocked on evidence or an owner decision

- Corporate-action factor qualification → PIT-adjusted history, PIT backtest, execution replay.
- R7 / RAW / PIT / execution authority promotion (`AUTHORITY_PROMOTION_PENDING_EVIDENCE_OR_OWNER_APPROVAL`).
- Intrinsic / reverse valuation (needs governed FCFF/WACC/terminal inputs); official financial statement currency refresh.
- Execution-grade liquidity and canonical participation/horizon policy; capital/risk-budget bindings.
- Any new market-data provider (requires a new owner decision; EODHD rejected; Vnstock retired).
- Calibration use of prospective learning outputs (sample-limited; human review only).
