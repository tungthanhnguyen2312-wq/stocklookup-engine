# ACTIVE_STATE history relocated 2026-11-25

Verbatim lines moved out of `docs/ACTIVE_STATE.md` when the PR #287 main integration brought
the file under its 320-line cap and the ACTIVE_SET byte budget (base `c058c7dd`). Nothing here
was rewritten; each block keeps the section heading it had in `docs/ACTIVE_STATE.md`.
These are historical/completed records; the live state remains in `docs/ACTIVE_STATE.md`.


## From: Stock Lookup — Active State

11-20 Daily PASS; [T+](tplus_incremental_cost_v2_contract.md) retry fix local (unpushed); seed before deploy; warm gate open.

## From: 0. How this file relates to the others

## 0. How this file relates to the others
| What is authoritative? | [AUTHORITY.md](AUTHORITY.md) + the controlling contract it cites |
| What happened historically? | [HISTORICAL_INDEX.md](HISTORICAL_INDEX.md) → legacy STATE / ROADMAP / DECISIONS / `internal/` |
Kinds: **CURRENT FACT** (verified), **HOST-LOCAL** (untracked; re-verify), **BLOCKED**, **DEFERRED**, **HISTORICAL**.

## From: 1. The operational gate

## 1. The operational gate
- **LOCAL PR #284 (`HL-20261124-HOL-01`, `HL-20261124-HOL-04`, `HL-20261124-HOL-05`, `HL-20261124-HOL-09`):** retained official share events require explicit aware `known_by` (live CLI: recorded run clock; replay: historical cutoff), excluding only proven-late rows; untimed rows stay admitted for withholding with `KNOWN_AT_UNPROVEN_ADMITTED_FOR_WITHHOLDING_ONLY` (excluding them is fail-open; 2026-11-23 output matches main). Owner decision 2026-11-24 admits VSDC registered-securities counts and share-changing events market-wide where supported; `official_source_registry.json` prototype flag stays OFF. Record-date upper bounds (BMI fixture `tests/fixtures/vsdc_notices/bmi_202076_retained_20261124.html`) are withholding-only; registration-change notices (`corporate_action_notice`, 4 fixture hashes verified, absent venue `UNKNOWN`) parse `ISSUED_SHARES` with literal reason and second-precision `Asia/Ho_Chi_Minh` publication time, supplying `official_registered_shares` when enabled with exact ticker/ISIN link to a retained VSDC HOSE notice and known by cutoff after provider observation. [Finite operator notice retention](official_document_acquisition_pilot.md#vsdc-finite-operator-notice-scope-hl-20261124-hol-05) supports exact VSDC URLs beyond the financial cohort (registry gates/manifest fixed; offline OFF/ON replay may show `BLOCKED` without a registered-share valuation tier; real downloads/full-market replay pending). [Body completeness/repair](official_document_acquisition_pilot.md#body-completeness-and-append-only-repair-hl-20261124-hol-09) refuses body-less HTTP 200 shells, appends superseding receipts, selects latest complete linked version and diagnoses preserved shells (re-fetch/replay of 3 reported shells pending). No outstanding-ex-treasury, continuity, effective-date, valuation-use, PIT, price-factor, Daily, source-admission or production promotion; no production evidence changed.
- **LOCAL / OFFLINE - HOL-11 exact header provenance (partial; no new admissions):**
  The existing year-band recognizer now retains exact positioned year token identities;
  complete dotted dates such as PNJ's printed `30.6.2025` / `30.6.2024` use the
  existing date owner without character repair. PNJ FY2025 header-proof blockers
  clear; prior-H1 revenue and total profit become table-qualified, not admitted.
  The unchanged unit-above-header and physical same-row code gates reject PNJ's
  below-year `VND` headings and amounts on wrapped second baselines. FY2025 revenue
  still has a competing comparative token, FY2025 parent profit is split, and H1
  parent label/period evidence remains damaged or unavailable. No absent code 62
  is inferred. HPG page 10 native text is damaged: total profit includes `s2L`,
  parent profit ends `.752` instead of a usable literal; the direct owner yields
  zero candidates. HPG operand investigation stops there under HOL-11 instructions.
  Zero new facts; November 23/25 TTM statuses remain HOL-10's (only HPG P/S at
  November 25 is research usable). No admission gate, Daily or production change.
  Contract: [HOL-11 corrective](official_financial_source_qualification_integrity_corrective_v1_contract.md#hol-11-exact-year-and-dotted-date-header-provenance).
- **LOCAL / OFFLINE — HOL-10 retained operand metadata and form identity:**
  Common-owner replay admits seven income rows: HPG FY2025 10/60/61,
  HPG H1/2025 10, and VRE H1/2025 10/60/61. Exact manifest root routing,
  literal mixed-accent period headings, registered legal issuer names and the
  existing assurance owner are used; nonempty unusable native text requires
  replay of the retained zero-candidate artifact and page hashes. No gate is waived.
  At November 25 cutoff HPG revenue TTM is 190,643,650,555,249 VND and
  research P/S TTM is 0.9034472205413704 using the retained market-cap snapshot.
  November 23 remains blocked. Both P/E codes remain blocked: prior-H1 code 60
  has overlapping comparative glyph boxes; code 61 has a damaged label.
  PNJ annual layout proof and VRE annual assurance remain blocked. Printed
  TT200/202 versus TT99/43 form references govern financial income/expense,
  borrowing costs and JV rows; absent references use the fiscal start date.
  No overlay, headline, Daily or production change.
  Contract: [HOL-10 corrective](official_financial_source_qualification_integrity_corrective_v1_contract.md#hol-10-retained-metadata-and-form-aware-identity).
- **LOCAL / OFFLINE — HOL-08 retained numeric proof and H1 TTM replay:**
  U+00B2 may be interpreted as 2 only with same-render character boxes whose top,
  bottom and height match ASCII digit medians within 10% of median digit height.
  Raw tokens and full proof remain retained; other numeric characters and damaged
  parent labels are not repaired. The explicit offline V2 H1 bridge replays all
  three operands through common admission at the decision cutoff. Table-qualified
  values remain unusable where document metadata, issuer, period or assurance
  admission fails. The 17 requested operands improve from 5 to 8 table-qualified;
  zero new facts were admitted by HOL-08. Its November 23/25 cutoff replays kept P/E TTM
  blocked for all 13 names; P/S TTM was blocked (SSI/VCB not applicable).
  HOL-10 above supersedes the metadata and HPG P/S subset of this diagnosis.
  No overlay, Daily inputs or headline selection change.
  Contract: [source integrity corrective](official_financial_source_qualification_integrity_corrective_v1_contract.md#hol-08-retained-baseline-digit-proof-and-offline-h1-bridge).
- **LOCAL / OFFLINE — retained income operand corrective (HL-20261124-HOL-02C):**
  parent-label admission now shares the existing joined-word rule; TT43 parent labels
  and JV code 27 are recognized, industrial interest is code 23 and JV share code 24.
  Crossed 60/61 and NCI guards remain. Annual replay keeps its conservative
  qualification-time knowledge floor (never backdated). Retained HPG H1/2026 layout-proof
  replay admits parent profit; no overlay was published. HOL-02F completed offline
  PNJ/VRE FY2025 OCR replay with the supplied dependencies. PNJ income is page 10;
  code-row overlap resolves off-row gutter label competition, but revenue has a
  competing comparative token, total profit has superscript digits and parent
  profit has a split amount and damaged label. VRE is registered for explicit annual
  subset replay; its assurance wording, code 60 geometry and code 61 damaged label
  remain blocked. No new income fact was admitted or published. Owner approval
  2026-11-24 adds only 2025-H1/2025-Q3/2026-Q3 to the bounded acquisition period list;
  no downloads were run. HOL-08 above supersedes the numeric-blocker subset of
  this earlier diagnosis; canonical admission and VRE H1/2026 damaged parent-label
  letter remain blocked.
- **CURRENT FACT — HPG common-share observation:** audited FY2025 page 41 states 7,675,465,855 at December 31, 2025; later-known historical context only. July-2 quantity is listed shares. January 1–October 7 common-share continuity remains unproven; strict shares/valuation stay zero. [Campaign](internal/STOCK_LOOKUP_AUTONOMOUS_CAMPAIGN_20261008.md).
- **CURRENT FACT — retained-evidence projection integration.** Owner-selected
  `CURRENT_OFFICIAL_EVIDENCE_PROJECTION_INTEGRATION_V1` was released in PR #76.
  Reviewed H1 context includes eight income fields across PNJ/VRE/PVD and one VRE
  reported disposal component. PVD's three USD fields remain source-currency context only,
  excluded from VND canonical citations and valuation inputs. PNJ parent profit is now
  source-qualified. VRE's component flags possible non-recurring earnings; recurrence stays
  UNKNOWN and normalized EPS is absent. Two HPG FY2025 fields add after-close historical
  context only; completed cutoff, annual metrics, shares and valuation eligibility stay fixed.
  Owner campaign delegation authorizes continued bounded evidence milestones; `queued_next=[]`.
  [Campaign results and remaining blockers](internal/STOCK_LOOKUP_AUTONOMOUS_CAMPAIGN_20261007.md).
- **HOST-LOCAL — October 7 Daily completed.** Read-only owner journal verification records
  session `2026-10-07`, run `30e060d6e0f74ccb826e6f4bf5adba1e`, stage `COMPLETE`, no failure.
  This predates the later Phase-2 corrective. Campaign work ran no Daily, accessed no T0
  body and changed no genuine session/seal or Dashboard output.
- **CURRENT FACT — Owner Daily Phase 2 (2026-10-07):** owner operational override
  `OWNER_DAILY_PHASE2_TRUTHFUL_PROGRESS_AND_TERMINAL_CLEANUP_V2` (not a native milestone).
  Thirteen checkpoints and Vietnamese progress have no analytical authority; no
  Daily/rebuild/successor. [Acceptance](internal/owner_daily_progress_post_merge_acceptance.md#phase-2-v2-corrective--2026-10-07).
- **CURRENT FACT — decision-intelligence closure.** `DECISION_INTELLIGENCE_COVERAGE_AND_CALIBRATION_CLOSURE_V1`
  joins the 1,683-name coverage index, historical panel, outcome review, v2 evidence packet and portfolio workbench. Authority effect
  `NONE / DECISION_INTELLIGENCE_RESEARCH_COVERAGE_AND_CALIBRATION_ONLY`. The optional
  CLI was deferred in that closure; the admitted inspection extends it offline. That closure job ran no 2026-10-07 Daily and created no new T0;
  the actual subsequent Daily completion is recorded above.
  [Closure](internal/DECISION_INTELLIGENCE_COVERAGE_AND_CALIBRATION_CLOSURE_20261007.md).
- **CURRENT FACT — portfolio research workbench.** `PORTFOLIO_RESEARCH_DECISION_WORKBENCH_FOUNDATION_V1`
  counts opportunities (not owner exposure), overlap, and correlation comparable only on
  shared dates. [Opportunity-cost cases](portfolio_opportunity_cost_research_contract.md)
  add four independent lenses; no allocation, size, leverage, or order.
  [Workbench](internal/PORTFOLIO_RESEARCH_DECISION_WORKBENCH_FOUNDATION_20261006.md).
- **CURRENT FACT — human/AI evidence packet.** `HUMAN_AI_DECISION_EVIDENCE_PACKET_CONVERGENCE_V2`
  adds a sectioned packet that points at the existing decision-packet identity. Measurements
  stay named. There is no buy score. AI narration does not receive numerical authority, and
  the capital decision stays human. No CLI was added.
  [Packet contract](internal/HUMAN_AI_DECISION_EVIDENCE_PACKET_CONVERGENCE_V2_20261006.md).
- **CURRENT FACT — outcome calibration review.** `DECISION_OUTCOME_CALIBRATION_AND_FALSE_NEGATIVE_REVIEW_V1`
  reads retained forward feedback without mixing populations and without rewriting thresholds.
  A streamed recount of the 2026-10-06 feedback artifact found T5 9,590 mature rows,
  T10 5,823, and T20 16. Those figures differ from the earlier 10,338 / 6,544 / 16 reference
  where the status filter and session membership differ. October 5 and October 6 are not
  decision sessions in that artifact. Authority effect none.
  [Review and recount](internal/DECISION_OUTCOME_CALIBRATION_AND_FALSE_NEGATIVE_REVIEW_20261006.md).
- **CURRENT FACT — historical temporal research panel.** `HISTORICAL_TEMPORAL_RESEARCH_PANEL_FOUNDATION_V1`
  projects retained post-close handoff and opportunity bundles into research memory.
  A read-only host index of 28 session directories produced 2,445 reconstructed rows
  across 26 indexed sessions. PIT rows are 0. NVL and PNJ have no retained cohort
  evidence in that slice. The panel is not persisted and is not PIT backtest authority.
  [Panel contract and measured slice](internal/HISTORICAL_TEMPORAL_RESEARCH_PANEL_FOUNDATION_20261006.md).
- **CURRENT FACT — current-research freshness contract.** `CURRENT_RESEARCH_FUNDAMENTAL_CI_VALUATION_FRESHNESS_CONVERGENCE_V1`
  adds denominator-integrity diagnostics, an earnings-quality flag, and a corporate-event
  binding projection on the existing valuation and decision-packet path. Provider multiples
  are not replaced. Authority effect none. The 2026-10-06 retained valuation artifact still
  shows 13 official-qualified financial inputs, 5 research-usable P/E rows, and 0 records
  with both price and qualified shares ready, on its own 1,507-record denominator.
  [Contract and retained counts](internal/CURRENT_RESEARCH_FUNDAMENTAL_CI_VALUATION_FRESHNESS_20261006.md).
- **CURRENT FACT — 2026-10-06 Phase C resource architecture released.** Owner-authorized
  `POST_FIRST_REAL_DAILY_PHASE_C_RESOURCE_ARCHITECTURE_RELEASE_V1` releases reviewed candidate
  `3231616022213aac7f8c75e164c1f403566ee12c`
  (`POST_FIRST_REAL_DAILY_PHASE_C_WHOLE_PIPELINE_RESOURCE_ARCHITECTURE_CLOSEOUT_V2`,
  disposition `RESIDUAL_PEAK_CORRECTIVE_READY`). The record-streamed T0 observer replaces the
  residual overread. Held-live Canonical heavy-path rehearsal peaked at 4.03 GiB private;
  separate Owner completion/handoff peaked at 5.51 GiB; both completed below the unchanged
  7-GiB Job ceiling. This is retained-only qualification, not a production Daily and not
  authorization to launch the next Daily. Host-local disk was AMBER after diagnostic scratch;
  fresh READY preflight remains mandatory before any Daily. Original marker/T0/seals/captures
  unchanged, depth2 `DEPTH_PENDING`. Authority effect none. `queued_next = []`.
  [Whole-pipeline model, exact parity and limits](internal/PHASE_C_WHOLE_PIPELINE_RESOURCE_CLOSEOUT_20261006.md).
- **CURRENT FACT — active operational gate:** `FIRST_REAL_POST_RELEASE_CAPTURE_ACCEPTANCE` = **RECORDED**
  for session **2026-10-05**. The read-only harness (cutoff `2026-10-05T16:00:00Z`, report under
  `operations-review/first-real-session-acceptance-v1/2026-10-05/`, not in git) returned
  `capture_session` OPEN (`prospective_capture_complete_session:661a12b7fd0bbbde2a747e660b88f7b1eb33b57ad6d96fc3db4ddef844327d5d`,
  658 capture-complete tickers), `first_marker` OPEN, and `t0_snapshot_availability` OPEN
  (`prospective_decision_snapshot:1c496e3f7a2df9770e269ef20821805ef0cb8c76d34ebb2869d72fbb61e319f9`).
  Readiness `complete_session_count` advanced 0 → 1 and stays `DEPTH_PENDING`. `representation_tier`
  is OPEN (853 `SOURCE_NATIVE_SCALE_CONSISTENT`). `positive_listing` stays `STILL_BLOCKED`
  (HOSE 364, UPCOM 294, UNKNOWN 195). `official_verification`, `raw_as_traded`, and `ca` stay
  `STILL_BLOCKED`, which this gate does not treat as failure. Contract:
  [monday_live_readiness_closeout_contract.md](monday_live_readiness_closeout_contract.md),
  [prospective_pit_capture_completeness_contract.md](prospective_pit_capture_completeness_contract.md).
- **CURRENT FACT — Owner Daily 2026-10-05 is complete.** Journal stage `COMPLETE`, run
  `e244385f2a7441d697679d08826c88f9`, failure null, Producer `317118c788bdd46bd6de55dbff3888b92de1172d`.
  The 2026-10-02 Daily remains a prior session whose T0 failed with `MemoryError` and stays
  permanently `UNAVAILABLE` (a 0-byte file is retained; never rebuilt). `ROADMAP_STATE.json`:
  `current = POST_FIRST_REAL_DAILY_PHASE_C_RESOURCE_ARCHITECTURE_RELEASE_V1 / COMPLETE`,
  `queued_next = []`,
  `successor_disposition = PHASE_C_RELEASED_NO_AUTOMATIC_SUCCESSOR`.
- **CURRENT FACT — Owner source-only program (2026-10-13):** admitted lanes/merges need native receipts and exact-head CI.
  New source/runtime activation, sealed-session edits and authority promotion need specific Owner approval.

## From: Launch conditions (all must hold immediately before the live Daily)

1. **Fresh `OWNER_DAILY_HOST_PREFLIGHT_V1` = READY** (exit code 0). **AMBER (2) or BLOCKED (3) must
   not launch.** There is no override flag; the Owner launcher re-runs it in phase 1, before
   Canonical Daily is shown as started. Run `python -B tools/check_owner_daily_host_preflight.py` in the canonical main
   checkout. Bands: [owner_daily_host_preflight_contract.md](owner_daily_host_preflight_contract.md).
4. Existing evidence/runtime/session/window gates pass (they are not bypassed by a READY host).
5. DNSE credential injection available through the existing local source (the Daily raises
   `DNSE_CREDENTIAL_INJECTION_REQUIRED` otherwise). Never print or commit credentials.

## From: 2. CURRENT FACT — release state of the Monday-critical work

## 2. CURRENT FACT — release state of the Monday-critical work
| Host preflight | **COMPLETE** (PR #59), wired into the Owner launcher. Read-only, point-in-time, not a lease. | [owner_daily_host_preflight_contract.md](owner_daily_host_preflight_contract.md) |
| Thesis Stage 2 | **COMPLETE**; automatic Monday hook **ENABLED**, fail-soft (`thesis_production_runtime.AUTOMATIC_HOOK_ENABLED = True`). Non-voting. | [thesis_evidence_stage_2_production_contract.md](thesis_evidence_stage_2_production_contract.md) |
| Technical V2 + Volume & Flow V2 | **COMPLETE**. Production selects V2 for sessions ≥ **2026-10-03**, so **2026-10-05 is the first production V2 session**. October 2 V2 is `REPLAY_DIAGNOSTIC / NON_AUTHORITATIVE`. V1 is frozen. | [contextual_technical_features_v2_contract.md](contextual_technical_features_v2_contract.md), [volume_and_flow_context_v2_contract.md](volume_and_flow_context_v2_contract.md) |

## From: 3. Capture, marker and T0 on the first real session

## 3. Capture, marker and T0 on the first real session
- **CURRENT FACT — the write-once first marker is published for 2026-10-05.** Identity
- **CURRENT FACT — marker semantics are `CAPTURE_COMPLETENESS_ONLY`.** `first_complete_capture_session`
  is write-once and does **not** require T0: the contract lists its preconditions (Phase-B `READY`,
  supported calendar, exact market/listing/binding batches, ≥1 capture-complete ticker) and binds
  "any genuine T0" optionally. `t0_snapshot_identity=None` is accepted; a later non-`None` T0 that
- **CURRENT FACT — T0 availability is independent.** The T0 snapshot (`prospective_decision_retention`)
  expected from the first-real run. The terminal
  owner screen does **not** print T0 status; read the acceptance report and the journal `t0_snapshot`
  attestation.

## From: 4. HOST-LOCAL facts (verified 2026-10-04; not tracked by git)

## 4. HOST-LOCAL facts (verified 2026-10-04; not tracked by git)
- **Calendar registration: COMPLETE (local).** The original October-2 DNSE `working_dates` response (257 forward dates, 2026-10-02 … 2027-10-01, raw SHA-256
  `fce46fe3…33d6d`) was registered once via `tools/register_working_dates_receipt.py`, offline, `network_requests = 0`, `historical_extension = false`,
  `authority_effect = NONE`. Registration `governed_calendar_registration:5cceff48f1f72934b856cc2cede8f959a276ce9f39f431057f0d27a2baf54941`, receipt
  `dnse_working_dates_calendar_receipt:c324eb2a9825b965db63eabf5dd4fd213290351fb9f7b91442cf56ab10143ca3`, stored under git-ignored
  `operations-review/prospective-calendar-evidence-v1/`. The resolver returns `2026-10-02 → 2026-10-05` governed continuity = `TRUE` solely because of that
  receipt, and `UNKNOWN` for cutoffs before its documentation knowledge time (2026-10-02T03:40:02Z). The September 5 – October 1 gap stays
  `UNSUPPORTED_CALENDAR_GAP`. It did not create capture, T0, foreign maturity or backfill. Re-verify (run from the production checkout root, read-only): `python
  -c "import prospective_pit_capture_retention as s,governed_session_chain as g;from pathlib import
  Path;c=s.calendar_evidence_at_cutoff(Path('.'),cutoff='2026-10-05T12:10:00Z');print(g.are_consecutive_governed_sessions('2026-10-02','2026-10-05','2026-10-05T12:10:00Z',c)['state'])"`.
  Monday's own Daily also retains its own `working_dates` probe; registration is **not** required for first capture or marker, it affects continuity rows only.
- **Rehearsal scratch (15.24 GiB) deleted**; C: free was 35.61 GiB afterwards. Other `Temp\claude\*` and `Temp\codex-*` directories were classified UNCERTAIN
  and left alone.
- **Last observed host preflight (2026-10-04, after the above): `BLOCKED`** — available commit 9.11 GiB (<9.2), physical 3.22 GiB (AMBER), C: free 35.61 GiB
  (READY), writers none. An observation, not a permit: re-run immediately before launch. Close browsers/IDEs until READY; do not alter thresholds or kill
  processes from the tool.
- **2026-10-05 Owner Daily attempts (16:08, 16:35): refused by host preflight `BLOCKED`** (commit 1.74 GiB, physical 1.02 GiB, C: 17.29 GiB). Cause: an orphaned
  Git-Bash `find / -name …` left by an agent session (started 05:46) held ~12.6M handles → ~8 GB kernel paged pool, and kept deleted files delete-pending. After
  it was stopped: commit 6.51 GiB (BLOCKED), physical 2.27 GiB (BLOCKED), C: 27.1 GiB (READY). Remaining load is ordinary owner apps; the gate and thresholds
  are unchanged. Agents must never run root-wide `find /` (or other unbounded scans) on this host.
- **2026-10-05 Owner Daily 18:00 (run `ad670e74…`, main `f2721f4`): host READY, Canonical Daily exit 1** in `build_tiered_bundle` (`AttributeError: 'str' object
  has no attribute 'resolve'`). First trading session at/after `PRODUCTION_V2_START_SESSION`, so the first production RETAINED T0 seal index, whose serialized
  `{"path": str}` reached `_rel` (which assumed `Path`). Already sealed before the crash and verified read-only: T0 `prospective_decision_snapshot:1c496e3f…`
  (seal index, write receipt, file hash), capture session, first-complete-capture marker (2026-10-05), Thesis T0. No tier bundle, operation record, journal
  completion, state commit or publication; local `dashboard-runtime` was promoted at 18:26. Corrective (branch `fix/owner-daily-20261005-recovery-v1`): `_rel`
  accepts `Path | str`; a V2 session reuses its verified original sealed T0 instead of re-minting one (the operation identity embeds producer HEAD, so any rerun
  after a merge would otherwise seal a conflicting second T0). Child peak ~10 GB was reached in the telemetry-silent enrichment→Producer→T0 window; attribution
  is a separate resource milestone.
- **2026-10-05 Owner Daily rerun 19:56 (main `c7362dd`): Canonical Daily `LOCAL_COMPLETE`** (operation `daily_research_session_operation:140adc8a…`, original T0
  reused), Producer state and Dashboard published, then AI handoff `AI_HANDOFF_REQUIRED_FILE_MISSING`. The first attempt's own after-close rollforward had
  retained a post-cutoff event context (`…-20261005`), which hid the eligible `29f3a1bc…` (`…-20261002`) from the rerun; the completed lock therefore has no
  `event_context`, so the operation built no opportunity decision queue — while the handoff required it unconditionally. Corrective (branch
  `fix/owner-daily-final-recovery-20261005`): the event context is the newest candidate known by the unchanged 15:00 cutoff; the handoff requires the queue
  exactly when the sealed operation declares it (identity-checked) and otherwise publishes an explicit `NOT_DECLARED_BY_SEALED_OPERATION`. The completed
  2026-10-05 lock is kept as recorded.
- **2026-10-05 Owner Daily completion (resume on `317118c`): PASS.** Canonical Daily was not rerun. Dashboard `origin/main`
  `5a050b46b2092e2d5bac2c0af216624447800c83`, `market_session` 2026-10-05, attestation
  `governed_publication_attestation:6daf0b708354b0384286a5c331c1765011602e446ffcd1ecd2322b3570955808`, Dashboard CI `37335772813` and Deploy Pages `37335959559`
  both success, public-byte identity PASS. AI handoff `origin/main` `9f379cc2b6f1655806ed42d63161c17479e79951`, `READY_FOR_AI`, queue
  `NOT_DECLARED_BY_SEALED_OPERATION`. Action Center
  `personal_investment_decision_action_center/v1:37ec23f5d430ce11b89520f171d8c4d8d0011c26b2b0feb59752e0efa435514a`. First real Canonical-child `peak_rss_bytes`
  = `10985897984` (~10.23 GiB), above the 6.5–8.0 GiB band. Later publication-only resumes peaked at `6840815616` and `2057273344` because they skipped
  Canonical Daily. Merged before that PASS: PR #64 `c316458` (companion run binding), PR #65 `cc8f548` (hermetic host fixture; dashboard failure reason kept),
  PR #66 `317118c` (`gh run watch` conclusion). Producer CI `37335518993` on `317118c` succeeded. Volume-and-flow context and the Thesis T0 sidecar for this
  session stayed `UNAVAILABLE` (no `event_context` on the frozen lock; reused T0 source IID differs from the later IID). Both are fail-soft. The lock and the T0
  were not rewritten.

## From: 6. HISTORICAL — do not treat as current

## 6. HISTORICAL — do not treat as current

## From: 8. Actual blockers right now

## 8. Actual blockers right now
2. Launch Daily only with fresh `OWNER_DAILY_HOST_PREFLIGHT_V1` = **READY**.
   **AMBER or BLOCKED must not launch.**

## From: 9. Next action

A retained structured financial context can attach to a future Daily handoff as post-session current research.
A missing file does not fail Daily. Official admission, PIT and valuation stay closed.

## From: 10. Owner approvals that remain open

## 10. Owner approvals that remain open

## Superseded compact views retained 2026-11-29

The following are historical snapshots, superseded by the 2026-11-29 Owner standing
delegation and current views. Their per-item routine engineering approval instructions
are historical only; evidence identities and recorded safety limits remain preserved.

### Prior ACTIVE_STATE snapshot

# Stock Lookup — Active State

11-20 Daily PASS; local/unpushed [T+ retry](../tplus_incremental_cost_v2_contract.md); seed before deploy; warm gate open.
[Sync](../producer_freeze_release_sync_contract.md) preserves the 10-26 freeze. Fresh preflight required.

Release `a9c799397a74641a0e16c8ea84454d2dc4d0745b`: PR146; post-merge CI38512024681 5/5 PASS; Codex native96.
`git fetch origin main` / `git ls-remote origin refs/heads/main`; **local** remote-tracking refs may be stale.
## 0. Navigation
| Question | Answer lives in |
|---|---|
| What is active? | this file + [CAPABILITIES.md](../CAPABILITIES.md) |
| Authority? | [AUTHORITY.md](../AUTHORITY.md) + the controlling contract it cites |
| What runs Daily? | [DAILY_PIPELINE.md](../DAILY_PIPELINE.md) |
| What happens next? | [ROADMAP_CURRENT.md](../ROADMAP_CURRENT.md) |
| History? | [HISTORICAL_INDEX.md](../HISTORICAL_INDEX.md) → legacy STATE / ROADMAP / DECISIONS / `internal/` |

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

Kinds: **CURRENT FACT** verified; **HOST-LOCAL** untracked/re-verify; **BLOCKED**, **DEFERRED**, **HISTORICAL**.

## 1. The operational gate (CURRENT FACT unless marked otherwise)
- **B activation (2026-11-29):** [Config](../../config/dual_reader_ttm_research_config.json) ON / `OWNER_D4_APPROVED_2026-11-29`; entries unchanged; [capacity](../../config/owner_daily_capacity_qualification.json) corrective after D2 at `81076ed4`; release pending.
- **2026-11-28:** B `rows=` fix (#300); EVF host (#301); Monday + non-official turnover proxy (#302); SSI/EVF [forms](../dual_reader_evf_ssi_form_support_design.md).
- **LOCAL, unreleased — Owner Decision 1 (2026-11-24), `HL-20261124-HOL-06`:** [parent-attributable headline P/E](../current_state_relative_valuation_contract.md) implementation with total-profit supplementary context. Supplied November 23 retained-input replay: 5 headlines → 0 of 1,683 evaluated names; upstream annual parent panel absent locally. [Evidence and gaps](../internal/PARENT_ATTRIBUTABLE_HEADLINE_PE_20261124.md).
- **LOCAL PR #284 (`HL-20261124-HOL-01`, `HL-20261124-HOL-04`, `HL-20261124-HOL-05`, `HL-20261124-HOL-09`):** retained share events require aware `known_by` (live recorded run clock/replay historical cutoff); exclude only proven-late rows. Untimed rows retain `KNOWN_AT_UNPROVEN_ADMITTED_FOR_WITHHOLDING_ONLY`; exclusion is fail-open; 2026-11-23 matches main. Owner 2026-11-24 admits supported VSDC registered counts/share-changing events market-wide; `official_source_registry.json` prototype OFF. Record-date upper bounds (BMI `tests/fixtures/vsdc_notices/bmi_202076_retained_20261124.html`) withhold only. Registration-change `corporate_action_notice` (4 fixture hashes verified, absent venue UNKNOWN) parses `ISSUED_SHARES`, literal reason, second-precision `Asia/Ho_Chi_Minh` publication; enabled `official_registered_shares` needs exact ticker/ISIN link to retained VSDC HOSE notice, known by cutoff after provider observation. [Finite retention](../official_document_acquisition_pilot.md#vsdc-finite-operator-notice-scope-hl-20261124-hol-05): exact VSDC URLs beyond financial cohort, fixed registry gates/manifest; offline OFF/ON replay may BLOCK without registered-share valuation tier; downloads/full-market replay pending. [Body repair](../official_document_acquisition_pilot.md#body-completeness-and-append-only-repair-hl-20261124-hol-09): reject body-less HTTP200 shells, append superseding receipts, select latest complete linked version, diagnose preserved shells; re-fetch/replay3 shells pending. No outstanding-ex-treasury/continuity/effective-date/valuation-use/PIT/price-factor/Daily/source-admission/production promotion or production evidence change.
- **LOCAL / OFFLINE - PR #287: HL-20261124-HOL-02C, HOL-02F, HOL-08, HOL-10, HOL-11** ([HOL-08](../official_financial_source_qualification_integrity_corrective_v1_contract.md#hol-08-retained-baseline-digit-proof-and-offline-h1-bridge), [HOL-10](../official_financial_source_qualification_integrity_corrective_v1_contract.md#hol-10-retained-metadata-and-form-aware-identity), [HOL-11](../official_financial_source_qualification_integrity_corrective_v1_contract.md#hol-11-exact-year-and-dotted-date-header-provenance)).
  HOL-02C shares joined-word parent-label admission, recognizes TT43 parent labels/JV 27 and industrial interest 23/JV 24; crossed 60/61 and NCI guards persist. Annual qualification-time knowledge floor is never backdated. Retained HPG H1/2026 layout replay admits parent profit; no overlay published. HOL-02F completed offline PNJ/VRE FY2025 OCR replay with supplied dependencies: PNJ income page 10, code-row overlap resolves off-row gutter competition; VRE registered for explicit annual subset replay. Owner approval 2026-11-24 adds only 2025-H1/2025-Q3/2026-Q3 acquisition periods; no downloads.
  HOL-08 permits U+00B2 as 2 only when same-render character-box top/bottom/height match ASCII digit medians within 10% of median digit height; raw tokens/full proof retained. No other numeric or damaged-parent-label repair. Offline V2 H1 bridge replays all three operands through common cutoff admission; document metadata/issuer/period/assurance failure still withholds table-qualified values. Of 17 requested operands, table-qualified rose 5 to 8; zero HOL-08 admissions. November23/25 P/E TTM blocked for all 13 names; P/S blocked (SSI/VCB not applicable), superseded only by HOL-10's metadata/HPG P/S results below.
  HOL-10 common-owner replay admits seven income rows: HPG FY2025 10/60/61, HPG H1/2025 10, VRE H1/2025 10/60/61. Exact manifest roots, literal mixed-accent period headings, registered legal issuer names and existing assurance owner apply; unusable nonempty native text needs retained zero-candidate artifact/page-hash replay. Printed TT200/202 versus TT99/43 governs income/expense, borrowing costs and JV rows; absent form references use fiscal start. November25 HPG revenue TTM 190,643,650,555,249 VND and research P/S TTM 0.9034472205413704 use retained market cap; November23 remains blocked. Both P/E codes remain blocked: prior-H1 code60 comparative glyph boxes overlap, code61 label damaged. PNJ annual layout proof, VRE annual assurance/code60 geometry/code61 label and VRE H1/2026 parent-label letter remain blocked.
  HOL-11 retains exact positioned year identities and literal complete dotted dates (PNJ `30.6.2025`/`30.6.2024`), without repair: PNJ FY2025 header blockers clear, prior-H1 revenue/total profit become table-qualified only. Unchanged unit-above-header/physical same-row code gates reject below-year `VND` and wrapped second-baseline amounts. PNJ FY2025 revenue still has a competing comparative token, total profit superscript digits (HOL-08 supersedes numeric diagnosis), parent profit split/damaged; H1 parent label/period damaged or unavailable. No absent code 62 inferred. HPG page 10 native total profit includes `s2L`, parent ends `.752`; direct owner yields zero candidates, ending HOL-11 investigation. HOL-02F/08/11 admit/publish zero new income facts; November23/25 TTM statuses remain HOL-10's (only HPG P/S November25 research usable). No gate waiver, unit/physical-row/comparative-numeric/damaged-label change, overlay, headline selection, Daily input/launch or production change.
- [Shareholder/dilution](../corporate_shareholder_economics_research_v1_contract.md): share-note scaleout LOCAL COMPLETE; OFFLINE/NON_VOTING; strict gates unchanged.
- **Non-voting prior-period research:** [pairing contract](../official_prior_period_pairing_daily_frozen_source_transition_v1_contract.md) and [reviewed HPG, PNJ and FPT comparisons](../internal/FABLE_FULL_SYSTEM_TRANSFORMATION_HANDOFF_20261115.md).
- **[Native releases](../parallel_domain_development_control_plane_v1_contract.md):** declaration correction; explicit coupled source review.
- **RELEASED:** PR145/146 source wave; exact historical acceptance remains in [SYSTEM_MAP](../SYSTEM_MAP.md). No new source authority or production admission follows.
- **RELEASED — [financial intake](../official_financial_quarterly_intake_contract.md):** PR137; candidates; source admission gated.
- **RELEASED — [Wave 1 replay](../SYSTEM_MAP.md#wave-1-historical-replay-relocation--2026-10-13):** PR139; `tools/replay/`: 34 modules; root 325 → 291; replay unchanged.
- **RELEASED — [unlock/transport](../current_financial_valuation_input_unlock_v1_contract.md):** PR133: six H1 ratios/proxy shares; PR140: present labels (bound AI session ≥2026-10-14), no new facts/ratios.
- **COMPLETE — [root hub V3](../root_hub_dependency_reduction_v3_contract.md):** PR131 merged `d11b101`.
- **COMPLETE — [E6 financial seams](../e6_financial_extraction_admission_boundary_contract.md):** row/envelope/status owners.
- **COMPLETE — [E4](../e4_versioned_identity_safe_infrastructure_extraction_contract.md):** frozen V1; V2 offline.
- **COMPLETE — [E2/E3](../e2_e3_foundation_seams_and_dependency_untangling_contract.md):** registry/temporal seams.
- **COMPLETE — [E1 evidence move](../e1_official_exchange_evidence_package_migration_contract.md):** 13 modules to `stocklookup_core/evidence/`; no shim, Daily or authority change.
- **COMPLETE — [E0](../stocklookup_architecture_dependency_ratchet_and_daily_launch_guard_v1_contract.md):** PR123 `56cdc36`. [CI extension](../CI_AND_DEPENDENCY_TIERS.md): G2/business/quarterly mandatory; 367 files nonblocking; release via native lanes.
- **COMPLETE — [Action Center cases](../action_center_opportunity_cost_cases_consumer_v1_contract.md):** PR119, four post-merge jobs PASS (38105025004); offline/non-voting.
- **COMPLETE — [capacity Phase 1](../capacity_recovery_phase1_contract.md):** PR99 merged `168e0f7`, post-merge CI 37893984528 success; zero production reclaim/activation.
- **COMPLETE — Vault V1:** PR97 merged `3f3d4fe`; offline/opt-in, 77 candidates, zero deletion authority; C retention/runtime recovery still gated. Queue empty. [Contract](../vault_incremental_snapshot_contract.md); session emitter offline/opt-in.
- **Economics research:** PR96 matrix / PR117 [packet](../company_economics_research_packet_consumer_v1_contract.md). Quality bridge LOCAL COMPLETE: offline/opt-in/non-voting; profit vs cash/components, denominator limits and thesis tests. No normalized EPS, strict valuation or Daily change.
- **HOST-LOCAL — October 8 Owner Daily completed; Macro live acceptance independently verified:**
  `MACRO_REGIME_20261008_LIVE_ACCEPTED`. Operation
  `daily_research_session_operation:537cda6b2e7085d1461d925c7f342cf5e870feca41abb6d5ecaccd71f7262a98`,
  Macro `current_macro_regime:e2a1a64e1a41dd50b5aa66016fa72bfff9fd7da049528d77003cba117447b541`,
  context `macro_market_regime_decision_context:f02a0ee3f7fbcfcf79c7119a9d151437cb7302c84f4a4c4a95fc0e1d4d4b70b0`,
  packet `current_research_decision_packet:c4fc0700eddfa04d281722ddb15ba0e6f10a8e15b0eaf460a48c9be1952908f0`.
  Macro authority and completed records unchanged; no further corrective or Daily here.
- **COMPLETE — opportunity cost:** `PORTFOLIO_OPPORTUNITY_COST_COMPARATIVE_RESEARCH_V1`; offline hold/add/trim/alternative/cash cases; no winner, score, size, return or successor. **Closed VNM/QNS/POW triad and QNS detail resolver:** reviewed consolidated H1/2026, fixed OCR; known October 8, excluded October 7. VNM cash 4,535,672,366,831 VND (retained, zero network, page 7/110); QNS equity 10,647,823,148,609 VND (page 7/400), its only qualified H1 fact. One authorized detail request rebound the same `www.qns.com.vn` PDF (`5a06a40f…`); no download/OCR. Other fields: damaged headers (`²0²6`, dash artefact, 2026 rows); no earnings component. POW `APPROVED_ROUTE_BLOCKED` (index 404); 5/12 HTTP requests. Loans require literal labels; strict share/valuation 0. SBV UNKNOWN. [Campaign](../internal/STOCK_LOOKUP_AUTONOMOUS_CAMPAIGN_20261008.md).
- **COMPLETE — FPT FY2025 earnings-quality context:** audited cash-flow 03 Provisions 651,406,282,654 VND, known October 8; no H1/normalized-EPS/valuation use. Superscripts: `SOURCE_FAITHFUL_NORMALIZATION_NOT_YET_PROVABLE`. Qualified H1 provisions: PNJ 2,667,248,523,366 VND; VRE −7,066 million VND; VRE cash/equity/OCF retained. Total assets need literal labels. PR87 `2b6208a`, PR88 `559ff7a`; NVL assurance PR86. PNJ FY2025 OCF, PVD assets/equity and auditor-backed English FPT revenue/equity qualified; annual overlay10. FPT Q2 assurance absent; PNJ H1/PVD cash-flow numeric ambiguity blocked. Annual baseline94, current official fields9, strict share/valuation0. [Campaign](../internal/STOCK_LOOKUP_AUTONOMOUS_CAMPAIGN_20261008.md).

- **HPG common-share observation:** audited FY2025 page 41 states 7,675,465,855 at December 31, 2025; later-known historical context only. July-2 quantity is listed shares. January 1–October 7 common-share continuity remains unproven; strict shares/valuation stay zero. [Campaign](../internal/STOCK_LOOKUP_AUTONOMOUS_CAMPAIGN_20261008.md).
- **retained projection:** Owner-selected `CURRENT_OFFICIAL_EVIDENCE_PROJECTION_INTEGRATION_V1`, PR76: eight reviewed H1 income fields PNJ/VRE/PVD, one VRE disposal component; three PVD USD fields excluded from VND canonical citations/valuation. PNJ parent profit source-qualified; VRE possible non-recurring component, recurrence UNKNOWN, no normalized EPS. Two HPG FY2025 fields are after-close historical context; completed cutoff/annual metrics/shares/valuation eligibility fixed. Bounded evidence campaign delegated, `queued_next=[]`. [Results/blockers](../internal/STOCK_LOOKUP_AUTONOMOUS_CAMPAIGN_20261007.md).
- **HOST-LOCAL - October7 Daily:** read-only journal: session2026-10-07, run `30e060d6e0f74ccb826e6f4bf5adba1e`, `COMPLETE`, no failure; before Phase2. Campaign ran no Daily, accessed no T0 body, changed no genuine session/seal/Dashboard output.
- **October7 operational override:** `OWNER_DAILY_PHASE2_TRUTHFUL_PROGRESS_AND_TERMINAL_CLEANUP_V2`, not native milestone; thirteen checkpoints/Vietnamese progress, no analytical authority/Daily/rebuild/successor. [Acceptance](../internal/owner_daily_progress_post_merge_acceptance.md#phase-2-v2-corrective--2026-10-07).
- **`DECISION_INTELLIGENCE_COVERAGE_AND_CALIBRATION_CLOSURE_V1`:** joins 1,683-name index, historical panel, outcome review, v2 packet/workbench. Effect `NONE / DECISION_INTELLIGENCE_RESEARCH_COVERAGE_AND_CALIBRATION_ONLY`; deferred optional CLI, admitted offline inspection. No October7 Daily/new T0 in closure job; later completion above. [Closure](../internal/DECISION_INTELLIGENCE_COVERAGE_AND_CALIBRATION_CLOSURE_20261007.md).
- **`PORTFOLIO_RESEARCH_DECISION_WORKBENCH_FOUNDATION_V1`:** opportunity counts (not owner exposure), overlap/shared-date correlations; [opportunity-cost cases](../portfolio_opportunity_cost_research_contract.md), four independent lenses, no allocation/size/leverage/order. [Workbench](../internal/PORTFOLIO_RESEARCH_DECISION_WORKBENCH_FOUNDATION_20261006.md).
- **`HUMAN_AI_DECISION_EVIDENCE_PACKET_CONVERGENCE_V2`:** sectioned pointer to existing packet identity, named measurements, no buy score/numerical AI authority/CLI; human capital decision. [Contract](../internal/HUMAN_AI_DECISION_EVIDENCE_PACKET_CONVERGENCE_V2_20261006.md).
- **`DECISION_OUTCOME_CALIBRATION_AND_FALSE_NEGATIVE_REVIEW_V1`:** retained forward feedback, separate populations/unchanged thresholds, no authority effect. October6 streamed recount T5/T10/T20 mature rows9,590/5,823/16 versus prior10,338/6,544/16 (different status filters/session membership); October5/6 are not decision sessions in artifact. [Recount](../internal/DECISION_OUTCOME_CALIBRATION_AND_FALSE_NEGATIVE_REVIEW_20261006.md).
- **`HISTORICAL_TEMPORAL_RESEARCH_PANEL_FOUNDATION_V1`:** retained post-close handoff/opportunity bundles to research memory; read-only host index28 session dirs, 2,445 reconstructed rows/26 sessions/PIT0; no NVL/PNJ cohort evidence in slice. Unpersisted, no PIT backtest authority. [Slice/contract](../internal/HISTORICAL_TEMPORAL_RESEARCH_PANEL_FOUNDATION_20261006.md).
- **`CURRENT_RESEARCH_FUNDAMENTAL_CI_VALUATION_FRESHNESS_CONVERGENCE_V1`:** denominator diagnostics, earnings-quality flag/event binding on existing valuation/packet path; provider multiples unchanged, no authority effect. October6 artifact:13 official-qualified financial inputs,5 research-usable P/E rows,0 price-and-qualified-shares-ready records; denominator1,507. [Counts/contract](../internal/CURRENT_RESEARCH_FUNDAMENTAL_CI_VALUATION_FRESHNESS_20261006.md).
- **October6 Phase C release:** Owner-authorized `POST_FIRST_REAL_DAILY_PHASE_C_RESOURCE_ARCHITECTURE_RELEASE_V1`, candidate `3231616022213aac7f8c75e164c1f403566ee12c`, `POST_FIRST_REAL_DAILY_PHASE_C_WHOLE_PIPELINE_RESOURCE_ARCHITECTURE_CLOSEOUT_V2`, `RESIDUAL_PEAK_CORRECTIVE_READY`. Record-streamed T0 observer removes residual overread; held-live Canonical4.03 GiB private, separate Owner completion/handoff5.51 GiB, both below unchanged7-GiB Job ceiling. Retained-only qualification, no production Daily/launch authorization/authority effect; marker/T0/seals/captures unchanged, depth2 `DEPTH_PENDING`, `queued_next=[]`. Diagnostic scratch left disk AMBER; fresh READY preflight mandatory. [Parity/model/limits](../internal/PHASE_C_WHOLE_PIPELINE_RESOURCE_CLOSEOUT_20261006.md).
- **`FIRST_REAL_POST_RELEASE_CAPTURE_ACCEPTANCE=RECORDED`, October5:** read-only harness cutoff `2026-10-05T16:00:00Z`, untracked `operations-review/first-real-session-acceptance-v1/2026-10-05/`: `capture_session` OPEN (`prospective_capture_complete_session:661a12b7fd0bbbde2a747e660b88f7b1eb33b57ad6d96fc3db4ddef844327d5d`,658 complete tickers), `first_marker` OPEN, `t0_snapshot_availability` OPEN (`prospective_decision_snapshot:1c496e3f7a2df9770e269ef20821805ef0cb8c76d34ebb2869d72fbb61e319f9`). `complete_session_count`0 to1, `DEPTH_PENDING`; `representation_tier` OPEN (853 `SOURCE_NATIVE_SCALE_CONSISTENT`); `positive_listing` STILL_BLOCKED (HOSE364/UPCOM294/UNKNOWN195); `official_verification`/`raw_as_traded`/`ca` STILL_BLOCKED, not gate failures. [Monday](../monday_live_readiness_closeout_contract.md), [capture contract](../prospective_pit_capture_completeness_contract.md).
- **October5 Daily complete:** journal `COMPLETE`, run `e244385f2a7441d697679d08826c88f9`, failure null, Producer `317118c788bdd46bd6de55dbff3888b92de1172d`. October2 T0 failed `MemoryError`, permanently `UNAVAILABLE`, retained0-byte file never rebuilt. Recorded `ROADMAP_STATE.json`: `current=POST_FIRST_REAL_DAILY_PHASE_C_RESOURCE_ARCHITECTURE_RELEASE_V1 / COMPLETE`, `queued_next=[]`, `successor_disposition=PHASE_C_RELEASED_NO_AUTOMATIC_SUCCESSOR`.
- **October13 source-only program:** native receipts/exact-head CI for admitted lanes/merges; specific Owner approval for source/runtime activation, sealed-session edits or authority promotion.

### Launch conditions (all must hold immediately before the live Daily)

1. Fresh `OWNER_DAILY_HOST_PREFLIGHT_V1` READY (0) required; AMBER (2)/BLOCKED (3) refuse, no override. Owner phase1 rechecks before Canonical BEGIN. Canonical main: `python -B tools/check_owner_daily_host_preflight.py`. Bands: [owner_daily_host_preflight_contract.md](../owner_daily_host_preflight_contract.md).
2. Producer, Consumer (`ai-core-private`) and Dashboard (`market-dashboard`) folders (GitHub `stocklookup-engine`/`-ai-research`/`-dashboard` since 2026-10-24, [identity](../../release_checkout_identity.py)) pass the Owner
   repository preflight (`tools/run_owner_daily.py`): right repo/origin, on `main`, clean, fast-forwardable.
   Untracked-path allowances are **per checkout** and defined by `acquisition/checkout_cleanliness_contract.py` as applied
   there: the Consumer allows only `.worktrees/` (`CONSUMER_APPROVED_UNTRACKED_PREFIXES`); Producer and
   Dashboard checks use the default `APPROVED_RUNTIME_EVIDENCE_PREFIXES` (specific `data/<store>/` evidence
   subdirectories, not all of `data/`). Tracked changes block, except additive pre-Producer registry freezes (`PENDING_INPUT_FREEZE_AT_ORIGIN_MAIN`,
   not completion; several may pend; only a sealed row is committed). Any other tracked or untracked file blocks.
3. No other Daily/Producer writer is running; launch the Daily alone, with ordinary browsers/IDEs/
   unrelated Python workloads closed.
4. Evidence/runtime/session/window gates pass independently of host READY.
5. Existing local DNSE credential injection required (`DNSE_CREDENTIAL_INJECTION_REQUIRED` otherwise); never print/commit credentials.

## 2. Monday-critical releases

| Item | State | Contract / evidence |
|---|---|---|
| Feedback resource containment | **COMPLETE** (PR #58). Streaming proof/projection, 1,200 s total deadline, Windows Job Object, whole-tree reap accounting, single-winner COMPLETE-last publication, `FEEDBACK_CALL_RELATION = INCREMENTAL`. Fail-soft; never gates capture/marker/T0. | [owner_daily_feedback_resource_containment_contract.md](../owner_daily_feedback_resource_containment_contract.md) |
| Host preflight | **COMPLETE** PR59; Owner launcher; read-only observation, not a lease. | [owner_daily_host_preflight_contract.md](../owner_daily_host_preflight_contract.md) |
| First-real capture final guardrails | **COMPLETE** (PR #60). Commit bands tightened to READY ≥12.0 / AMBER 9.2–12.0 / BLOCKED <9.2 GiB; acceptance now exposes `t0_snapshot_availability` and never reports T0 leakage as vacuously OPEN. | `first_real_session_acceptance.py`, Monday contract |
| Thesis Stage 2 | **COMPLETE**; Monday hook `thesis_production_runtime.AUTOMATIC_HOOK_ENABLED = True`; fail-soft/non-voting. | [thesis_evidence_stage_2_production_contract.md](../thesis_evidence_stage_2_production_contract.md) |
| Technical V2 + Volume & Flow V2 | **COMPLETE**; V2 from **2026-10-03**, first production session **2026-10-05**; October2 `REPLAY_DIAGNOSTIC / NON_AUTHORITATIVE`; V1 frozen. | [contextual_technical_features_v2_contract.md](../contextual_technical_features_v2_contract.md), [volume_and_flow_context_v2_contract.md](../volume_and_flow_context_v2_contract.md) |
| Prospective capture completeness | **COMPLETE (code)**; first real session pending. | capture contract above |
| Provider runtime | Vnstock/VNAI/KBS/VCI runtime **retired**; DNSE/Livespeed is the provider direction; EODHD rejected. | `ROADMAP_STATE.json` blocked_capabilities, AI_RULES rule 8 |

## 3. First-session capture, marker and T0

- **the write-once first marker is published for 2026-10-05.** Identity
  `first_complete_capture_session:48a52e9458f361aa50bbaf5297ab98d5ccb9d5d6f76a1522cb8290bc7c7028c3`,
  bound capture `prospective_capture_complete_session:661a12b7fd0bbbde2a747e660b88f7b1eb33b57ad6d96fc3db4ddef844327d5d`,
  `written_at` `2026-10-05T11:31:02.861384+00:00`. Exactly one original T0 directory:
  `operations-review/prospective-decision-retention-v1/2026-10-05/1c496e3f7a2df9770e269ef20821805ef0cb8c76d34ebb2869d72fbb61e319f9/`.
  Do not replace the marker, the capture record, the seal index, the write receipt, or that T0.
- **marker: `CAPTURE_COMPLETENESS_ONLY`.** `first_complete_capture_session`
  is write-once; T0 optional. Preconditions: Phase-B `READY`,
  supported calendar, exact market/listing/binding batches, ≥1 capture-complete ticker. `t0_snapshot_identity=None` is accepted; a later non-`None` T0 that
  differs from the recorded value raises `RECOVERY_T0_BINDING_MISMATCH` (expected immutability).
- **T0 availability is independent.** The T0 snapshot (`prospective_decision_retention`)
  is streamed, content-addressed and fail-soft: a failure becomes `UNAVAILABLE` and the Daily
  continues. T0 is **one-shot per session** — no later rebuild. The seal index
  (`prospective_t0_seal_index/v1`) is derived from the snapshot and also fail-soft.
- **Reporting rule for Monday:** report capture, marker and T0 as three separate lines. "Capture yes,
  marker yes, T0 unavailable" is a legal outcome; it must never be labelled T0/PIT-ready. Rows that
  stay blocked/unknown without T0: `t0_snapshot_availability`, `exact_t0_v2_seal_index`,
  `t0_native_volume`, `post_to_t0_leakage` (NOT_EVALUABLE), all `thesis_t0_*` rows. Separately, first capture
  alone does not open `pit_continuous_price`, `raw_as_traded` or `ca` (evidence-blocked today; their opening
  predicates are conjunctions over qualified evidence). `official_verification` is conditional and
  use-dependent: it opens only when exact retained official ledgers/bodies have been verified later and every
  current name is `VERIFIED_MATCH`; the contract keeps that verification a separate later step, so it is not
  expected from the first-real run. Read T0 in acceptance/journal `t0_snapshot` attestation; terminal screen omits it.
- **Streaming T0 write at real scale** (scratch benchmark, `PERFORMANCE_ONLY_NON_AUTHORITATIVE`,
  2026-10-04): 1,683 records, 1.30 GiB output, +~6 MB working set over a 1.93 GiB resident decision
  graph, ≈326 s for build + write + seal index.

## 4. HOST-LOCAL (verified 2026-10-04; untracked, re-verify)

- **Calendar registered locally:** October-2 DNSE `working_dates`, 257 dates (2026-10-02 to 2027-10-01), raw SHA-256 `fce46fe3...33d6d`; one offline `tools/register_working_dates_receipt.py` registration, `network_requests=0`, `historical_extension=false`, `authority_effect=NONE`. Registration `governed_calendar_registration:5cceff48f1f72934b856cc2cede8f959a276ce9f39f431057f0d27a2baf54941`; receipt `dnse_working_dates_calendar_receipt:c324eb2a9825b965db63eabf5dd4fd213290351fb9f7b91442cf56ab10143ca3`, git-ignored `operations-review/prospective-calendar-evidence-v1/`. Receipt alone proves 2026-10-02 to 2026-10-05 continuity `TRUE`; before knowledge time `2026-10-02T03:40:02Z`, `UNKNOWN`. September5-October1 remains `UNSUPPORTED_CALENDAR_GAP`; no capture/T0/foreign maturity/backfill. Re-verify read-only from production checkout: `python -c "import prospective_pit_capture_retention as s,governed_session_chain as g;from pathlib import Path;c=s.calendar_evidence_at_cutoff(Path('.'),cutoff='2026-10-05T12:10:00Z');print(g.are_consecutive_governed_sessions('2026-10-02','2026-10-05','2026-10-05T12:10:00Z',c)['state'])"`. Monday Daily retains its own probe; registration affects continuity, not first capture/marker.
- Rehearsal scratch 15.24 GiB deleted; C: free 35.61 GiB. Other `Temp\claude\*`/`Temp\codex-*` UNCERTAIN, untouched. October4 preflight: `BLOCKED`, commit9.11 GiB (<9.2), physical3.22 GiB AMBER, disk35.61 GiB READY, no writers. Observation only: fresh READY required; close browsers/IDEs, never alter thresholds or kill processes from tool.
- October5 16:08/16:35 launches refused: commit1.74/physical1.02/disk17.29 GiB. Agent's orphan Git-Bash `find / -name ...` (05:46) held ~12.6M handles/~8 GB kernel paged pool and delete-pending files; after stop: commit6.51 BLOCKED/physical2.27 BLOCKED/disk27.1 READY. Remaining load ordinary apps; thresholds unchanged. Agents must never run root-wide `find /` or unbounded scans.
- October5 18:00, run `ad670e74...`, main `f2721f4`: READY, Canonical exit1, `build_tiered_bundle` raised `AttributeError: 'str' object has no attribute 'resolve'`. First session at/after `PRODUCTION_V2_START_SESSION`: serialized seal `{"path": str}` reached Path-only `_rel`. Read-only verified original T0 `prospective_decision_snapshot:1c496e3f...` (seal/receipt/hash), capture/first marker/Thesis T0 already sealed. No tier bundle/operation/journal completion/state commit/publication; local `dashboard-runtime` promoted18:26. `fix/owner-daily-20261005-recovery-v1`: `_rel` accepts `Path | str`, reuses verified original V2 T0 (HEAD-bound operation identity otherwise conflicts after merge). Telemetry-silent enrichment/Producer/T0 child peak ~10 GB; attribution separate milestone.
- October5 19:56, main `c7362dd`: `LOCAL_COMPLETE`, operation `daily_research_session_operation:140adc8a...`, original T0 reused; Producer/Dashboard published, then `AI_HANDOFF_REQUIRED_FILE_MISSING`. First attempt's post-cutoff `...-20261005` context hid eligible `29f3a1bc...` (`...-20261002`); completed lock has no `event_context`/queue, handoff required queue unconditionally. `fix/owner-daily-final-recovery-20261005`: newest context known by unchanged15:00 cutoff; require identity-checked queue only if sealed operation declares it, otherwise `NOT_DECLARED_BY_SEALED_OPERATION`. Lock preserved.
- October5 completion resumed on `317118c`: **PASS**, no Canonical rerun. Dashboard `origin/main` `5a050b46b2092e2d5bac2c0af216624447800c83`, session2026-10-05; `governed_publication_attestation:6daf0b708354b0384286a5c331c1765011602e446ffcd1ecd2322b3570955808`; CI37335772813/Deploy Pages37335959559 success, public-byte identity PASS. AI `origin/main` `9f379cc2b6f1655806ed42d63161c17479e79951`, `READY_FOR_AI`, queue `NOT_DECLARED_BY_SEALED_OPERATION`; `personal_investment_decision_action_center/v1:37ec23f5d430ce11b89520f171d8c4d8d0011c26b2b0feb59752e0efa435514a`. First real child peak_rss_bytes10985897984 (~10.23 GiB), above6.5-8.0 band; publication-only resumes6840815616/2057273344 skipped Canonical. Merged PR64 `c316458` companion run binding, PR65 `cc8f548` hermetic fixture/dashboard failure reason, PR66 `317118c` `gh run watch` conclusion; Producer CI37335518993 success. Volume/flow and Thesis T0 sidecar `UNAVAILABLE`: frozen lock lacks event context, reused T0 IID differs from later IID; fail-soft. Lock/T0 unchanged.

## 5. BLOCKED (evidence-blocked; do not work around)

- [CA](../official_ssi_pow_corporate_action_evidence_qualification_v1_contract.md): SSI/POW facts qualified offline; mixed factors/PIT blocked.
  HPG/PVD unchanged, known from Oct25 receipts only. Historical raw PARTIAL; prospective raw needs HOSE parity.
- `ACTIVE_UNIVERSE` authority: `UNKNOWN` for all instruments (no official listing-status proof from DNSE).
- Reverse / intrinsic valuation outputs: no governed intrinsic evaluator output or FCFF inputs.
- Execution-grade liquidity, canonical participation/horizon policy, position sizing authority.
- Continuous-price and standing-signal PIT readiness. Official verification of prospective RAW is conditional
  on later exact retained official ledgers (a separate step), not blocked by design.
- Foreign-flow 10/20-session maturity and Friday-governed continuity beyond the registered receipt.

## 6. HISTORICAL (not current)

- Historical STATE calendar-registration gate is superseded by §4 (host-local 2026-10-04).
- The 9,853,145,088-byte (~9.18 GiB) peak is STALE: whole-string T0 write removed.
  Band stays **6.5–8.0 GiB; 8.0 is a floor**, first real child `10985897984` bytes (§4).
  Do not lower host thresholds.
- October 4's first marker is null / 0 captures were superseded October 5 (§3); October 2 T0 stays UNAVAILABLE.
  October 4's no-live-Daily-since-October-2 statement is superseded by §1.
- OWNER_DAILY_ONE_CLICK's ~16:30 is historical: Monday contract targets ~16:00,
  attempt floor15:30; use that contract for October 5.

- M1 live acceptance (2026-09-28, `DNSE_PRIMARY_UNCORROBORATED`), Thesis Stage 1 (offline, frozen),
  the R1–R7 program closeouts, Vnstock operation and every dated section of the giant narrative files.

## 7. DEFERRED

- Further control-plane/runtime work is **not authorized, not started**. Phase B's bounded source improvements
  are admitted in the current closeout; historical files stay preserved and Phase C's release scope is unchanged.
- R7 authority promotion (`AUTHORITY_PROMOTION_PENDING_EVIDENCE_OR_OWNER_APPROVAL`).
- Any later analytical milestone, new provider, new authority, or calibration use of learning outputs.
- Worktree/scratch cleanup beyond the Owner-approved 2026-10-24 retirement.

## 8. Blockers

1. Daily 20/11 complete; retry T+ conflict fixed locally. Needs Owner merge, seed, genuine warm session.
   HPG/PAN Q3 stays non-voting; [official intake gaps](../internal/Q3_FINANCIAL_EVIDENCE_RECOVERY_20261118.md) remain.
2. Launch only with fresh `OWNER_DAILY_HOST_PREFLIGHT_V1` = **READY**. **AMBER or BLOCKED must not launch.**

## 9. Next action

Future Daily handoffs may attach retained structured financial context as post-session research; missing files are fail-soft. Official admission/PIT/valuation stay closed.

## 10. Open Owner approvals

- Work outside the source-only program; admitted in-scope merges are delegated with native receipts/exact-head CI. Source/runtime approvals stay separate.
- Further host scratch / `Temp\*` / worktree cleanup beyond the 2026-10-24 approval.
- R7 / RAW / PIT / execution authority promotion; any new provider; any threshold change to the host preflight.

Historical entries removed during the 2026-11-25 compaction are kept verbatim in [`docs/internal/ACTIVE_STATE_HISTORY_20261125.md`](../internal/ACTIVE_STATE_HISTORY_20261125.md).

### Prior ROADMAP_CURRENT snapshot

# Stock Lookup — Current Roadmap

History: [ROADMAP.md](../ROADMAP.md); execution: ROADMAP_STATE.json.
Verified analytical baseline 2026-10-14 `a9c799397a74641a0e16c8ea84454d2dc4d0745b`.
Nothing below auto-starts; native standing admission required (AI_RULES 11).
Facts: [ACTIVE_STATE.md](../ACTIVE_STATE.md).

## NOW — TPLUS_INCREMENTAL_COST_V2 (ACTIVE)

[Scope](../tplus_incremental_cost_v2_contract.md). PR267/258 released; 11-18 bootstrap
completed in 1,561.522 s. 11-21 local retry fix: re-enactment 188/224 s; ACTIVE.
[Health/Q3 evidence](../internal/Q3_FINANCIAL_EVIDENCE_RECOVERY_20261118.md).

## PRIOR — [16-GiB recovery](../owner_daily_16gb_host_and_pipeline_memory_recovery_v1_contract.md) COMPLETE `f4347143`

## PRIOR — STOCKLOOKUP_PRODUCER_DEEP_SIMPLIFICATION (RELEASED PR146)

[Scope](../parallel_domain_development_control_plane_v1_contract.md): disjoint native lanes
and Owner merge gate. E0–E5, V2/V3 and the source waves are released. See
[History](../HISTORICAL_INDEX.md) for exact source-wave checkpoints and CI receipts.
Fiscal mapping lacks issuer calendar/covered-period/provider-label/publication proof;
existing semantics knowledge time is insufficient. No automatic conversion/promotion.
Completed [Capacity Phase 1](../capacity_recovery_phase1_contract.md), [Vault V1](../vault_incremental_snapshot_contract.md) and [Economics V1](../long_term_company_economics_evidence_contract.md): checkpoints/counts/CI in ACTIVE_STATE; offline limits and production/retention gates unchanged.

## PRIOR — `MACRO_REGIME_CANONICAL_DAILY_CONSUMER_AND_TEMPORAL_CORRECTIVE_V1` (COMPLETE)

Macro Daily/AI/cockpit and October 8 live acceptance are recorded in ACTIVE_STATE.
No successor; SBV UNKNOWN. [Contract](../macro_market_regime_decision_context_contract.md).

## PRIOR — retained financial evidence checkpoints (COMPLETE)

Qualification/blockers: ACTIVE_STATE and [campaign record](../internal/STOCK_LOOKUP_AUTONOMOUS_CAMPAIGN_20261008.md) ([prior checkpoint](../long_term_company_economics_evidence_contract.md#retained-prior-checkpoint-detail)). Strict shares/valuation zero; completed sessions immutable; campaign authorizes no Daily (Oct 8 Owner completion separate).

`FIRST_REAL_POST_RELEASE_CAPTURE_ACCEPTANCE` stays RECORDED for Oct 5 (not reopened). Non-voting research foundations (decision-intelligence closure, portfolio workbench, evidence packet V2, outcome review, historical panel, freshness) are in ACTIVE_STATE; none starts a successor or supplies capital decisions. Forex idea bank is not a roadmap entry.

**October6 Phase C:** released; measurements, candidate identity, parity/limits and October5 journal/10.23-GiB peak in [ACTIVE_STATE](../ACTIVE_STATE.md). Disk READY required; Depth2 `DEPTH_PENDING`; conditional `official_verification`, RAW/CA closed. [Whole model](../internal/PHASE_C_WHOLE_PIPELINE_RESOURCE_CLOSEOUT_20261006.md); [V1 proof](../internal/POST_FIRST_REAL_DAILY_PHASE_C_RESOURCE_SIMPLIFICATION_20261006.md).

Next ordinary Daily = next completed session after fresh READY preflight (not a milestone; `queued_next` empty).

## NEXT EVIDENCE GATE — time-driven, not milestones

Advance via real sessions only:
- First live DNSE VN-Index capture + Market Close publication after 2026-11-09 close (fresh READY preflight; [Active State](../ACTIVE_STATE.md)).
- Contiguous capture depth at 20 / 21 / 50 / 60 / 120 / 250 sessions (`READY_FOR_BOUNDED_EVALUATION` invites governed review, never authorizes).
- Outcome maturity: T+20 / T+60; foreign-flow 10 / 20-session cohorts.
- Calendar: `CALENDAR_REFRESH_NEEDED` when forward coverage < 60-session max outcome horizon (no invented schedule).
- Later official verification of prospective RAW from exact retained ledgers.

## AFTER FIRST-REAL ACCEPTANCE — candidates, bounded admission required

1. **Record first-real result** — done in control plane (docs only; Phase C released above).
2. **Control-plane simplification Phase B** (admitted in Codex source closeout): cut obsolete bootstrap context/duplicate audits; explicit coordinator/lane handoffs. Preserve historical files, markers, parser output/error shape and native roadmap contracts; measure reading footprint.
3. **Simplification Phase C** (released): allocation causes and immutable session sizes remain in acceptance, [host preflight](../owner_daily_host_preflight_contract.md) and [feedback containment](../owner_daily_feedback_resource_containment_contract.md) contracts. Further runtime work needs measured justification; historical instruction attribution unavailable.

## LATER — blocked on evidence or an owner decision

- Corporate-action factor qualification → PIT-adjusted history, PIT backtest, execution replay.
- R7 / RAW / PIT / execution authority promotion (`AUTHORITY_PROMOTION_PENDING_EVIDENCE_OR_OWNER_APPROVAL`).
- Intrinsic / reverse valuation (needs governed FCFF/WACC/terminal inputs); official financial statement currency refresh.
- Execution-grade liquidity and canonical participation/horizon policy; capital/risk-budget bindings.
- Any new market-data provider (requires a new owner decision; EODHD rejected; Vnstock retired).
- Calibration use of prospective learning outputs (sample-limited; human review only).
