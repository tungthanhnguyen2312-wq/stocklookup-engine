# Stock Lookup — Authority Map

External AI-web observations are private **NON_VOTING** unverified research,
not an additional factual authority. Forecasts are ESTIMATE_NOT_FACT; reported
KPIs/actions remain THIRD_PARTY_REPORTED. No TTM, official/share/CA or PIT promotion.
See the [contract](external_research_observations_contract.md).

[Historical income pairing](official_prior_period_pairing_daily_frozen_source_transition_v1_contract.md): NON_VOTING; no current earnings, valuation, TTM or D-1 effect.

Who may speak for what. This file **summarizes** authority; it promotes nothing. The controlling
contract named in each row decides disputes. Rebaselined 2026-11-29 under the recorded Owner delegation, extended 2026-12-07 to full program authority (see [DECISIONS.md](DECISIONS.md) 2026-12-07; Codex removed from the team; evidence gates unchanged). Current-state
facts live in [ACTIVE_STATE.md](ACTIVE_STATE.md); capabilities in [CAPABILITIES.md](CAPABILITIES.md).

**Status vocabulary:** `AUTHORITATIVE` (may speak for its stated scope) · `SCOPED` (valid only for
the named use/window/source) · `NON_VOTING` (descriptive; never a decision input, action, rank or
verdict) · `BLOCKED` (not available; fail closed for dependent use) · `DEFERRED` (not started).

Governing rules that apply to every row: `UNKNOWN` is not rejection — keep raw data and provenance,
mark the semantic unknown, fail closed only where required; a fallback is a separately named
`DERIVED_PROXY`; consumers pass Producer verdicts through and may narrow but never widen them;
`is_actionable=false` everywhere; qualification is field/feature/use-case level, never a global
ticker verdict ([AI_RULES.md](AI_RULES.md) rules 5–10, [DATA_FIRST_DOCTRINE.md](DATA_FIRST_DOCTRINE.md)).

## 1. Fact, number and AI boundaries

| Area | Status | Meaning | Controlling source |
|---|---|---|---|
| Factual authority | `AUTHORITATIVE` | Only retained first-party raw evidence with provenance and knowledge time speaks as fact; AI-generated text never does. A source speaks only at its `documented_verified` tier; `empirically_deduced` is provider/field/ticker/window-scoped. | [DATA_FIRST_DOCTRINE.md](DATA_FIRST_DOCTRINE.md), [AI_RULES.md](AI_RULES.md) |
| Numerical authority | `AUTHORITATIVE` | Deterministic Python engines own every formalizable calculation and eligibility rule; strategy owns thresholds. A ratio constrains only the ratio; no absolute scale without an independent anchor. | AI_RULES rule 7; [prospective_pit_capture_completeness_contract.md](prospective_pit_capture_completeness_contract.md) (scale tiers) |
| AI authority boundary | `SCOPED` | AI may research semantics, extract candidate evidence, explain deterministic outputs, surface counter-theses and anomalies. AI may not invent facts, turn `UNKNOWN` into `QUALIFIED`, fabricate values/targets/probabilities, infer semantics from labels, or override risk gates. Normal Daily publication adds no generated verdict. | [AI_RULES.md](AI_RULES.md) "AI boundary"; [thesis_evidence_stage_2_production_contract.md](thesis_evidence_stage_2_production_contract.md) |
| Current session vs historical / PIT | `SCOPED` | Current Research / Product Mode (provider and research proxies allowed with explicit method, provenance, fitness) is separate from Audit / PIT / Exact Mode. Missing audit-grade authority blocks only the dependent exact use. Historical artifacts are never recomputed or reinterpreted as PIT. | [AGENTS.md](../AGENTS.md), [market_pit_foundation_contract.md](market_pit_foundation_contract.md) |

## 2. Prospective evidence chain

| Area | Status | Meaning | Controlling source |
|---|---|---|---|
| Capture completeness | `SCOPED` | `CAPTURE_COMPLETENESS_ONLY`. A complete-session record and the write-once `first_complete_capture_session` marker attest that exact immutable market/listing/binding batches existed inside the 15:00 → 09:00 window under a Phase-B `READY` gate. Grants no signal evaluation, backtest, execution, source promotion or PIT. T0 is **not** a precondition. | [prospective_pit_capture_completeness_contract.md](prospective_pit_capture_completeness_contract.md) |
| T0 snapshot | `AUTHORITATIVE` | The immutable content-addressed snapshot is the sole authority for what the Integrated Decision knew at T0 for that session. One-shot per session; never rebuilt, backfilled or reinterpreted. Its absence (`UNAVAILABLE`) is a legal state and says nothing about capture or the decision. The seal index is a derived `SCOPED` pointer. | `prospective_decision_retention.py`; [monday_live_readiness_closeout_contract.md](monday_live_readiness_closeout_contract.md) |
| Listing | `SCOPED` | Official HNX equity / HOSE stock-master same-session presence (`LISTED_PRESENT_AT_SESSION`) with source-row identity and knowledge time. `ACTIVE_UNIVERSE` / effective ACTIVE intervals remain `UNKNOWN`. | capture contract "Positive listing presence"; `ROADMAP_STATE.json` blocked_capabilities |
| Calendar | `SCOPED` | Forward DNSE working-date identity known at the cutoff; no exchange-specific proof, no session-completion proof, no weekday inference, no stitching across the 2026-09-05 → 2026-10-01 gap. | Monday contract (`governed_calendar_evidence_at_cutoff/v1`) |
| RAW as traded | `SCOPED` | Prospective raw-as-traded only for bars equal to the official HOSE series; historical raw is `PARTIAL` (HOSE, research grade). RAW dimensions stay independent (capture fitness, representation tier, basis claim, official match, empirical unadjusted finding, CA comparability). Stable native scale never establishes global RAW or VND economics. | [prospective_raw_pit_authority.md](prospective_raw_pit_authority.md), capture contract |
| Corporate actions (CA) | `BLOCKED` | 0 qualified executed factor events; no factor chain, no PIT-adjusted history. Source-record identity alone never establishes event identity, terms, lifecycle or knowledge time. | [portfolio_pit_execution_authority_contract.md](portfolio_pit_execution_authority_contract.md), [corporate_currency_daily_rollforward_contract.md](corporate_currency_daily_rollforward_contract.md) |

## 3. Analytical context and D3 tiers

The Owner's D3 approval is implemented through the controlling
[current valuation contract](current_state_relative_valuation_contract.md#d3-provider-research-policy--2026-11-29)
and [AI_RULES](AI_RULES.md). These tiers describe evidence fitness, not a new authority system:

- `PROVIDER_RESEARCH`: labelled provider financial data may feed Current Research valuation
  and analysis, beyond P/E, when semantics, provenance, freshness, reporting period and
  calculation basis satisfy the method. Retain source, retrieval/knowledge time, units,
  scope, denominator/share basis and limitations. No official or PIT claim follows.
- `QUALIFIED_OFFICIAL`: exact source-linked official observations qualified under their
  field/period/assurance contracts. Official status alone does not prove present-day freshness,
  compatible units, share continuity or historical knowledge at a prior cutoff.
- `PIT_HISTORICAL`: exact retained knowledge-time, universe, price/share/CA and method chains
  qualify for the named historical use. Missing PIT blocks only dependent historical uses;
  it must not block current research that does not depend on PIT.

Every tier also needs **DATA RIGHTS** for its target surface: local research, private Consumer,
private AI Handoff or public Dashboard. The HL verifies terms and records each scope; retention
is not distribution. Unknown rights withhold that surface; keep permitted surfaces and
unrestricted sources working. Ask the Owner only for contracts, accounts, licences, purchase
decisions or information only they hold. As of 2026-11-29, the HL reports D3 being activated:
VCI/KBS derived metrics allowed for local research, private Consumer and private AI Handoff;
public Dashboard status-only (no provider raw or derived values). KBS scope is the HL's
bounded decision over the supplied review's UNVERIFIED terms finding, not a licence or
general redistribution grant. This summary claims neither completed D3 release nor new coverage.

The D3 DEV implementation enforces these scopes at public cockpit, workspace/read-model and publisher boundaries, including legacy P/B and numeric aliases; private outputs retain labelled methods. Official/D2 valuation also withholds numbers when public price-input rights lack exact proof. The grants and dated review reference live in [config](../config/provider_research_valuation_rights.json); [implementation/replay evidence](internal/D3_PROVIDER_RESEARCH_VALUATION_20261129.md) records remaining review-access and test-workspace guards. This is no release or capacity-measurement claim.

The Owner's final 2026-11-29 decision keeps the Vnstock runtime **RETIRED**;
no reopening is pending. The three source directions are Vietstock Finance via the
Owner's paid account (V-OWNER) for structured financials, issuer original BCTC for
the Official 9M bridge, and DNSE/Livespeed for market data. This direction preserves
the private-use, official qualification and market-source contracts below.

Vietstock is split under the Owner's 2026-11-29 directive into V-AUTO and V-OWNER.
The [controlling contract](vietstock_automated_collection_stop_contract.md) keeps
V-AUTO collection disabled. V-OWNER manually downloaded Finance files and existing
structured imports are allowed for local personal research, private Consumer and
private AI Handoff derived metrics/labeled figures, with attribution "Vietstock
Finance (Owner personal account)" and tier `PROVIDER_RESEARCH`. Raw files and bulk
statement tables are not exported. PUBLIC_DASHBOARD denies values (status/coverage
only). External AI/status mirrors receive no raw files or bulk tables. This private
scope supplies no official/PIT promotion, automated collection or public licence.
Official issuer/exchange/VSDC/SSC acquisition remains independent; official/D2 values
retain precedence. Retained evidence is preserved. The old CafeF restrictions remain.
HL review/native release remain pending; this DEV change claims no release.

Existing official financial context, currency, component, annual and share-continuity limits
remain in their controlling contracts; see [CAPABILITIES](CAPABILITIES.md) and
[historical context](internal/STOCK_LOOKUP_AUTONOMOUS_CAMPAIGN_20261008.md).

| Area | Status | Meaning | Controlling source |
|---|---|---|---|
| Technical (contextual V1/V2) | `NON_VOTING` | Deterministic descriptive context; tactical owner (BOS/CHoCH, pivots, breakouts, posture, triggers, invalidations) unchanged. V1 frozen; V2 production from 2026-10-03; Oct-2 V2 is replay-diagnostic. Retrospective-adjusted evidence stays POST. | [contextual_technical_features_v2_contract.md](contextual_technical_features_v2_contract.md) |
| Volume / Flow | `NON_VOTING` | Facts-only research reference; every item POST unless an exact V2 seal binds T0 native volume. Native volume unit is source-undocumented; foreign flow is FACTS_ONLY and never directional. | [volume_and_flow_context_v2_contract.md](volume_and_flow_context_v2_contract.md) |
| Thesis (Stage 1/2) | `NON_VOTING` | Independent LONG/SHORT lens states with conflicts and blockers; no action, ranking, overall verdict, second posture or decision input. `origin=SEAL_TIME` is the only potentially learning-eligible origin. | [thesis_evidence_stage_2_production_contract.md](thesis_evidence_stage_2_production_contract.md), [thesis_evidence_matrix_stage_1_contract.md](thesis_evidence_matrix_stage_1_contract.md) |
| Posture / action | `SCOPED` | Integrated Decision owns research posture; no order, target, probability, stop or size. Tactical entry labels remain research states. | [Posture V2](conditional_research_posture_v2_contract.md); [tactical contract](watchlist_tactical_entry_decision_contract.md) |
| Valuation | `SCOPED` | Current-state relative valuation as research context (market cap is size, not valuation). Intrinsic / reverse-valuation outputs are `BLOCKED` until a governed evaluator output and FCFF inputs are retained. | [current_state_relative_valuation_contract.md](current_state_relative_valuation_contract.md), [intrinsic_sector_valuation_contract.md](intrinsic_sector_valuation_contract.md) |
| Outcomes / learning | `NON_VOTING` | Outcomes matured from genuine T0 over the governed completed-session chain; resource/defect statuses are never feedback evidence; calibration candidates are human-review-only and sample-limited. Neither a missing outcome nor an unavailable T0 is negative or neutral evidence. | [owner_daily_feedback_resource_containment_contract.md](owner_daily_feedback_resource_containment_contract.md), [empirical_setup_outcome_calibration_contract.md](empirical_setup_outcome_calibration_contract.md) |

## 4. Execution, portfolio and promotion

[Optional Action Center cases](action_center_opportunity_cost_cases_consumer_v1_contract.md): NON_VOTING, offline only.

| Area | Status | Meaning | Controlling source |
|---|---|---|---|
| Portfolio / risk | `SCOPED` | Strict research sizing, exposure aggregation and risk-window readiness only; private portfolio inputs are explicit and never committed. | [portfolio_aware_decision_and_risk_contract.md](portfolio_aware_decision_and_risk_contract.md), [private_portfolio_context_contract.md](private_portfolio_context_contract.md) |
| Execution / liquidity / sizing | `BLOCKED` | No execution-grade liquidity, canonical participation/horizon policy, capital binding, theoretical or execution size. | [portfolio_pit_execution_authority_contract.md](portfolio_pit_execution_authority_contract.md), [liquidity_execution_capacity_and_sizing.md](liquidity_execution_capacity_and_sizing.md) |
| PIT backtest / replay / live eligibility | `BLOCKED` | Needs the exact use-scoped CA, volume, membership and knowledge-time evidence; software release or research activation never supplies it. | same, [market_only_pit_eligibility_contract.md](market_only_pit_eligibility_contract.md) |
| Authority promotion / research activation | `SCOPED` | The HL may activate accepted research within verified rights after contract qualification. Stronger authority needs exact evidence per contract; registry presence, release, markers or host READY never supply it. | [AI_RULES.md](AI_RULES.md) rules 4, 10, 11; STATE Invariant 6 |
| Operator host gate | `SCOPED` | `NONE / OWNER_DAILY_HOST_PREFLIGHT_ONLY`: a point-in-time observation that gates launch; no analytical authority. | [owner_daily_host_preflight_contract.md](owner_daily_host_preflight_contract.md) |
