# Portfolio-Aware Decision And Risk Sizing V1 — Contract

`PORTFOLIO_AWARE_DECISION_AND_RISK_SIZING_V1`. Successor scope explicitly named by
`private_portfolio_context.py`'s `_effective_policy()` (`authority_boundary.
decision_and_risk_sizing_are_successor_scope`) and by
`docs/DECISIONS.md`'s `2026-09-08 - Private Portfolio Context Foundation V1` entry.
Implemented in `portfolio_aware_investment_decision.py`
(`CONTRACT_VERSION = "portfolio_aware_investment_decision/v1"`).

## Why this module, not another engine

`integrated_investment_decision_product.py` already owns security attractiveness
(`research_action_posture`, `trigger`, `invalidation`, evidence axes, thesis/
counter-thesis). This module never recomputes any of that; it consumes the finished
per-ticker record and joins it against portfolio state and policy. Guiding Principle 5
of that module ("security attractiveness kept strictly separate from portfolio fit")
is preserved: this module's output never mutates `research_action_posture`, and a
security-level `AVOID`/`REDUCE` never becomes a portfolio-level sell instruction.

`current_portfolio_risk_envelope.py` and `research_liquidity_portfolio.py` were
reviewed as reuse candidates. Both require whole market-wide raw evidence artifacts
(descriptive/tactical/peer_relative/fundamental/valuation/scenario/strategy/
corporate_intelligence, or a joint-risk artifact) at exact session match to compute
concentration — inputs the Integrated Decision has *already synthesized* per ticker.
Calling them here would mean re-deriving evidence the Integrated Decision already
owns, which is exactly the "another security recommendation engine" anti-pattern the
program brief prohibits. Instead this module reuses their *vocabulary and patterns*
directly: weight = exposure / total, `LIMIT_BREACH` / `WITHIN_LIMIT` status pairs, a
permanently fail-closed `position_sizing_status` boundary field for anything this V1
does not compute, and the same sha256-of-canonical-JSON identity pattern used across
`private_portfolio_context.py` and `research_liquidity_portfolio.py`. `feature/
portfolio-risk-foundation-v1` (unmerged, commit `19bff05`) was inspected and found
architecturally incompatible (parquet strategy-store era, no longer present) —
noted as prior art, not extended.

`private_portfolio_context.py` is consumed read-only, as its own doc says it must be:
this module never writes to the workbook-derived portion of
`%USERPROFILE%\.stocklookup\portfolio\` (the ledger/snapshot/policy/manifest
directories `import_workbook()` owns), never re-parses a workbook, and never
fabricates an owner value it does not have. This module's own generated output
(`portfolio_aware_investment_decision/v1` artifacts) reuses that same approved private
root under its own `portfolio_aware_decisions\` subdirectory -- see "Private/public
architecture boundary" below -- never `operations-review/` or any tracked path.

## Architecture

```
PRIVATE PORTFOLIO STATE (private_portfolio_context.portfolio_snapshot/v1,
  read-only; embeds account_snapshot/v1 + effective portfolio_policy/v1)
        +
CURRENT SECURITY DECISION (integrated_investment_decision_product per-ticker record:
  research_action_posture, trigger, invalidation, evidence_axes, thesis)
        +
PORTFOLIO POLICY (effective_fields from the snapshot's embedded portfolio_policy,
  which already merges owner override -> SYSTEM_DEFAULT_POLICY_V1 per field)
        +
CURRENT MARKET CONTEXT (optional public current_price per ticker, optional governed
  sector_by_ticker map -- both supplied by the caller; this module never fetches data)
        v
portfolio_state_context.derive_portfolio_state()  ->  portfolio_state/v1
        v
portfolio_aware_investment_decision.build_ticker_portfolio_aware_decision()
        v
PORTFOLIO-AWARE DECISION + PORTFOLIO RISK CEILING + FUNDING/CONCENTRATION/MARGIN CONTEXT
```

`build_artifact(...)` wraps the per-ticker builder over every ticker present in a
supplied `integrated_investment_decision_product/v1` artifact's `records`, joined
against `portfolio_state`.

## Input contracts

### `portfolio_state/v1` (derived by `derive_portfolio_state()`)

Built once per session from a `portfolio_snapshot_v1` artifact (private,
local-only; the caller loads it via `private_portfolio_context.portfolio_status()` /
`import_workbook()` -- this module never touches the filesystem or the workbook
itself) plus optional public market context:

| Argument | Source | Notes |
|---|---|---|
| `portfolio_snapshot` | `private_portfolio_context.portfolio_snapshot/v1` | Required. `status: "NOT_IMPORTED"` (or `None`) is the honest `OWNER_INPUT_NOT_PRESENT` case -- `derive_portfolio_state` returns `{"status": "NOT_PROVIDED", ...}` rather than raising, so a caller with no workbook still gets a well-formed, explicitly-unavailable state. |
| `prices` | Optional `{ticker: Decimal-like}` public current price | Used only for mark-to-market weight/exposure and as an `entry_reference_price` fallback. Never sourced from `private_portfolio_context`. |
| `sector_by_ticker` | Optional explicit `{ticker: sector}` governed map, highest precedence | Missing/partial coverage degrades only the `sector_constraint` for the affected tickers (feature-local fail-closed), never the whole state. See "Sector resolution" below for the full precedence order and why missing sector is never treated as unconstrained. |
| `governed_sector_snapshot` | Optional already-loaded `exchange_industry_classification` snapshot (`records`/`records_fingerprint`) | Second-precedence sector source, read only through that module's own `industry_index()` -- reuses the market-wide ICB level-2 sector sync Financial V2 already consumes (`canonical_daily_financial_v2_materialization.load_industry_by_ticker`); never a second sector-classification engine. |
| `position_lanes` | Optional `{ticker: {"CORE": qty, "TACTICAL": qty, ...}}` | A caller-supplied research label splitting one ticker's single tracked `current_quantity` into lanes for thesis/horizon purposes. `private_portfolio_context` has no lane concept in its data model (one quantity, one weighted-average cost per ticker); this module never invents a split. Omitted tickers default entirely to `UNSPECIFIED`. Lane quantities that do not sum to `current_quantity` are recorded with `lane_reconciliation: "PARTIAL_OR_INCONSISTENT"` and the unexplained remainder is folded into `UNSPECIFIED`, never dropped. |
| `excluded_tickers` | Optional set of tickers | Explicitly marks a held ticker `EXCLUDED_INACTIVE` -- no active-portfolio constraint or sizing considers it, per the Foundation's "excluded inactive assets do not participate in active portfolio decisions" invariant. |

`effective_nav` resolution (both may coexist, matching the Foundation invariant):
1. `NAV_BROKER_REPORTED`: `account_snapshot.fields.net_asset_value` when present.
2. `NAV_COMPUTED_FROM_CASH_AND_MARKED_POSITIONS`: `cash_available + sum(quantity *
   current_price over positions with a known price) - margin_debt`, only when
   `cash_available` is present (unpriced positions are flagged, not zero-filled).
3. `UNAVAILABLE` when neither resolves.

When both resolve, `nav_reconciliation` reports the absolute and relative
difference and `status: "RECONCILED"` (within 1%) or `"WARNING"` (else); the
broker-reported value is always `effective_nav` when present -- computed NAV never
silently overrides it.

### Security decision input

One `integrated_investment_decision_product/v1` per-ticker record (or the whole
artifact for `build_artifact`). Read fields only: `research_action_posture`,
`trigger.trigger_level`, `invalidation.invalidation_level`, `counter_thesis`,
`material_uncertainties`, `decision_identity`, `as_of_session`. Nothing here is
recomputed.

### Portfolio policy

Read from `portfolio_state.effective_policy` (itself `portfolio_snapshot.
portfolio_policy.effective_fields`, i.e. owner override merged with
`SYSTEM_DEFAULT_POLICY_V1` field-by-field, exactly as `private_portfolio_context.py`
already resolves it). This module never re-applies or re-invents a default; a field
absent from `effective_policy` (owner did not supply it and no system default
exists -- e.g. `max_ticker_financing_cost`) makes the one constraint that depends on
it `UNAVAILABLE`, not zero.

## Output contract: `portfolio_aware_investment_decision/v1`

One record per ticker (market-wide artifact keys by ticker under `records`, mirroring
`integrated_investment_decision_product.py`'s own shape):

```
ticker, as_of_session
security_research_action_posture        # verbatim pass-through, never mutated
portfolio_action_research                # this module's own taxonomy, see below
position_state                           # NOT_HELD | HELD | HELD_ABOVE_POLICY_CAP | EXCLUDED_INACTIVE
position_lane                            # CORE | TACTICAL | UNSPECIFIED -- lane of the CONTEMPLATED action
existing_position_lane_context           # {lane: quantity} for currently-held quantity, from caller input
current_quantity, current_weight, current_weight_status
incremental_action_state                 # NOT_APPLICABLE | ELIGIBLE_TO_SIZE | BLOCKED_BY_CONSTRAINT | SIZING_UNAVAILABLE
entry_reference_price, entry_reference_price_basis    # TRIGGER_LEVEL | CURRENT_MARKET_PRICE_FALLBACK | UNAVAILABLE
portfolio_risk_quantity_ceiling, portfolio_risk_notional_ceiling, risk_sizing_status
execution_qualified_quantity, execution_qualified_quantity_status   # always NOT_EVALUATED / NOT_AUTHORIZED in V1
cash_funding_capacity                    # {status, cash_available, cash_reserve_floor, deployable_cash, max_cash_fundable_quantity}
margin_capacity_minimum, margin_capacity_maximum, margin_capacity_status
new_margin_economic_status               # see taxonomy below -- never "JUSTIFIED" in V1
single_position_constraint, sector_constraint, gross_exposure_constraint,
  cash_reserve_constraint, margin_debt_constraint, risk_budget_constraint
  # sector_constraint additionally carries sector_source: CALLER_SUPPLIED_GOVERNED_SECTOR |
  # EXCHANGE_INDUSTRY_CLASSIFICATION_SNAPSHOT | NOT_EVALUATED_MISSING_SECTOR
binding_constraint
portfolio_constraint_completeness        # FULL | PARTIAL | INSUFFICIENT | NOT_APPLICABLE -- see below
constraints_evaluated, constraints_not_evaluated   # lists drawn from {SINGLE_POSITION, SECTOR, GROSS_EXPOSURE, CASH_RESERVE, RISK_BUDGET}
trigger, invalidation                    # verbatim pass-through from the security decision
security_counter_thesis                  # verbatim pass-through (security-level)
portfolio_thesis_support, portfolio_counter_thesis, material_uncertainties, what_would_change_view
evidence_lineage                         # {portfolio_state_identity, security_decision_identity, governed_sector_snapshot_identity}
authority_boundary
portfolio_decision_identity
```

`build_artifact(...)` additionally emits `coverage` (counts by `portfolio_action_
research`, `binding_constraint`, and `portfolio_constraint_completeness`) and its own
`content_identity`.

## Taxonomy: `PORTFOLIO_ACTION_RESEARCH`

Deterministic, priority-ordered (first match wins) in
`decide_portfolio_action_research()`:

1. `portfolio_state.status != "AVAILABLE"` -> **`NOT_EVALUATED`**
   (`PRIVATE_PORTFOLIO_STATE_NOT_PROVIDED` -- the honest `OWNER_INPUT_NOT_PRESENT`
   path; every downstream field is `NOT_EVALUATED` / `None`, nothing is invented).
2. `position_state == EXCLUDED_INACTIVE` -> **`EXCLUDED_FROM_ACTIVE_PORTFOLIO`**.
3. `security_research_action_posture == INSUFFICIENT_CURRENT_RESEARCH` ->
   **`INSUFFICIENT_FOR_PORTFOLIO_DECISION`**.
4. Posture not add-eligible (add-eligible = `INITIATE_ON_BREAKOUT` or
   `ACCUMULATE_ON_RETEST`):
   - `position_state in {HELD, HELD_ABOVE_POLICY_CAP}` and
     `position_state == HELD_ABOVE_POLICY_CAP` -> **`OVER_LIMIT_REVIEW`** (never a
     sell instruction -- see Foundation invariant preserved below).
   - `position_state in {HELD, HELD_ABOVE_POLICY_CAP}` otherwise -> **`HOLD_
     EXISTING_NO_ACTION`**.
   - Not held, posture in `{AVOID, REDUCE}` -> **`AVOID_NO_PORTFOLIO_ACTION`**.
   - Not held, otherwise (`EARLY_WATCH`, `WAIT_FOR_CONFIRMATION`, `HOLD`,
     `HOLD_DO_NOT_ADD` while never held) -> **`NO_ADD`**
     (`POSTURE_NOT_ADD_ELIGIBLE`).
5. Posture add-eligible:
   - `position_state == HELD_ABOVE_POLICY_CAP` -> **`OVER_LIMIT_REVIEW`** (already
     over cap; an attractive add-eligible posture still cannot add more).
   - Any of `single_position_constraint` / `sector_constraint` /
     `gross_exposure_constraint` / `risk_budget_constraint` is `LIMIT_BREACH` or the
     ceiling resolves to `<= 0` -> **`NO_ADD`** (`binding_constraint` names the
     first, in priority `RISK_BUDGET > SINGLE_POSITION > SECTOR > GROSS_EXPOSURE`).
   - `risk_sizing_status != AVAILABLE` (most commonly: invalidation missing) ->
     **`ADD_ELIGIBLE_SIZING_UNAVAILABLE`** -- distinct from `NO_ADD`: nothing
     *blocks* the add, the ceiling is simply not computable. Never a stop price is
     invented to force a number here.
   - Otherwise, everything evaluable clears and `portfolio_risk_quantity_ceiling > 0`:
     - `constraints_not_evaluated` is empty (every gating constraint -- `SINGLE_
       POSITION`, `SECTOR`, `GROSS_EXPOSURE`, `CASH_RESERVE`, `RISK_BUDGET` --
       actually resolved) -> **`ADD_WITHIN_RISK_CEILING`**.
     - `constraints_not_evaluated` is non-empty (most commonly: `SECTOR`, when no
       explicit or governed sector classification resolved) -> **`ADD_WITHIN_
       EVALUATED_CONSTRAINTS`** -- the add is allowed by everything that *could* be
       evaluated, but the result is never described as fully constraint-qualified
       when it was not. See "Sector resolution and constraint completeness" below.

No forced-liquidation state exists anywhere in this taxonomy. An existing position
above a policy cap always resolves to `OVER_LIMIT_REVIEW`, never a sell/reduce
instruction, per the explicit program requirement and the Foundation's own retained
`policy_cap_excess_is_not_an_automatic_sell_instruction` boundary.

## Sector resolution and constraint completeness

Missing sector evidence is never treated as evidence of zero sector exposure, and it
is never described as `UNCONSTRAINED`. `resolve_sector_by_ticker()` (called inside
`derive_portfolio_state()`) resolves each ticker's governed sector in this order,
recording the winning source as `sector_source` on every position and on the
resulting `sector_constraint`:

1. `sector_by_ticker` -- an explicit, caller-supplied governed sector
   (`CALLER_SUPPLIED_GOVERNED_SECTOR`).
2. `governed_sector_snapshot` -- an already-loaded `exchange_industry_classification`
   snapshot, read only through that module's own `industry_index()`
   (`EXCHANGE_INDUSTRY_CLASSIFICATION_SNAPSHOT`). This reuses the same market-wide ICB
   level-2 sector sync Financial V2 already consumes
   (`canonical_daily_financial_v2_materialization.load_industry_by_ticker`) -- not a
   second sector-classification engine, no ticker hard-coding, no fuzzy name
   inference, and no stale mtime/latest-file scan: the caller (e.g.
   `tools/run_portfolio_aware_decision.py --use-financial-v2-sector-snapshot`) resolves
   exactly which pinned, identity-verified session artifact to read via
   `financial_v2_current_input_authority.resolve()`, never a directory scan.
3. Neither resolves -> `sector_constraint.status = "NOT_EVALUATED_MISSING_SECTOR"`
   (`sector_source = "NOT_EVALUATED_MISSING_SECTOR"`), distinct from the pre-existing
   `"UNAVAILABLE"` status a *known* sector with no policy cap field would produce.
   `remaining_quantity` stays `None` either way, so a not-evaluated sector never
   narrows `portfolio_risk_quantity_ceiling` merely because it could not be evaluated,
   and it never fabricates a `LIMIT_BREACH` either.

`portfolio_constraint_completeness` (`FULL` / `PARTIAL` / `INSUFFICIENT` /
`NOT_APPLICABLE`) and the paired `constraints_evaluated` / `constraints_not_evaluated`
lists are computed by `_constraint_completeness()` over the five constraints capable
of gating or sizing a specific add: `SINGLE_POSITION`, `SECTOR`, `GROSS_EXPOSURE`,
`CASH_RESERVE`, `RISK_BUDGET`. A constraint counts as evaluated when its status is one
of `WITHIN_LIMIT` / `AT_LIMIT` / `LIMIT_BREACH` / `AVAILABLE`. `MARGIN_DEBT` is
deliberately excluded from this set -- it is always descriptive-only (see "Funding:
cash vs. margin" below) and never gates a specific add by itself, so its own
availability does not bear on completeness. `FULL` means every one of the five
resolved; `PARTIAL` means some did and some did not; `INSUFFICIENT` means none did
(cannot occur on the `ADD_WITHIN_*` path, since that path is only reached once
`RISK_BUDGET` itself resolved to `AVAILABLE`); `NOT_APPLICABLE` is the placeholder
value used only when `portfolio_state.status != "AVAILABLE"` (the whole-portfolio
`NOT_EVALUATED` case, mirroring `incremental_action_state`'s own `NOT_APPLICABLE`
convention there). These fields are computed for every ticker once portfolio state is
available, regardless of `portfolio_action_research` -- including
`EXCLUDED_INACTIVE`, `HOLD_EXISTING_NO_ACTION`, and `OVER_LIMIT_REVIEW` records, whose
underlying constraint dicts are still populated even though completeness is not the
deciding factor for those particular states -- so every record reports which
constraints were actually evaluated for diagnostic transparency, not only the
`ADD_WITHIN_*` ones.

## Risk sizing (deterministic, per ticker)

Only computed when `security_research_action_posture` is add-eligible and
`portfolio_state.status == "AVAILABLE"`.

**`portfolio_risk_quantity_ceiling` is the maximum INCREMENTAL quantity for the
proposed add, never a total target position quantity**, unless a future contract
version says otherwise explicitly. For an existing `HELD` position
(`CORE_LONG_TERM_WITH_TACTICAL_OVERLAY` and similar), the ceiling bounds only the new
quantity this decision could add; the existing quantity is not re-sized, re-stopped,
or folded into the ceiling itself. Total post-add exposure (existing quantity plus the
incremental add) is still bounded separately by `single_position_constraint`,
`sector_constraint` (when evaluated), `gross_exposure_constraint`, and
`cash_reserve_constraint`/margin capacity -- every one of those is computed against
the ticker's and portfolio's full **current** state (`current_weight`,
`gross_exposure_weight`, etc. all already include the existing holding), so an
existing core position's size still counts toward concentration/gross limits even
though its own thesis and any tactical add's invalidation level are represented
separately (`position_lane` / `existing_position_lane_context`; see "Core / tactical
overlay" below). The tactical add's own risk sizing never forces the pre-existing core
quantity to adopt the tactical stop, and a tactical invalidation level never redefines
or removes the core holding's own lane label.

```
entry_price      = trigger.trigger_level, else caller-supplied current_price
                    (entry_reference_price_basis records which)
invalidation_price = invalidation.invalidation_level

risk_sizing_status:
  UNAVAILABLE_MISSING_INVALIDATION  if invalidation_price is None   # never invented
  UNAVAILABLE_MISSING_ENTRY_PRICE   if entry_price is None
  UNAVAILABLE_MISSING_NAV           if effective_nav is None
  UNAVAILABLE_DEGENERATE_DOWNSIDE   if entry_price == invalidation_price
  AVAILABLE                         otherwise

per_share_downside          = abs(entry_price - invalidation_price)
risk_budget_amount          = effective_nav * effective_policy.risk_budget_per_investment_decision_to_nav
risk_budget_quantity        = floor(risk_budget_amount / per_share_downside)

single_position_remaining_quantity = floor(max(0, max_single_position_weight * NAV
                                       - current_position_notional) / entry_price)
sector_remaining_quantity          = same shape, sector cap and sector current weight
                                      (None -- not a fabricated 0 or an unbounded
                                      value -- when the sector itself is genuinely
                                      unresolved: status NOT_EVALUATED_MISSING_SECTOR,
                                      never UNCONSTRAINED. It does not narrow the
                                      ceiling merely because it cannot be evaluated;
                                      see "Sector resolution and constraint
                                      completeness" above)
gross_exposure_remaining_quantity  = same shape, gross exposure cap and current
                                      total exposure weight

portfolio_risk_quantity_ceiling =
  min(risk_budget_quantity, single_position_remaining_quantity,
      sector_remaining_quantity, gross_exposure_remaining_quantity)
  when risk_sizing_status == AVAILABLE, floored at 0; else None.
portfolio_risk_notional_ceiling = portfolio_risk_quantity_ceiling * entry_price
```

`execution_qualified_quantity` / `execution_qualified_quantity_status` are always
`None` / `"NOT_EVALUATED"` in V1 (`"NOT_AUTHORIZED"` reason code
`EXACT_LIQUIDITY_INPUTS_NOT_QUALIFIED`, citing `docs/STATE.md`'s standing
`QUALIFIED_LIQUIDITY_INPUTS = NO` / `POSITION_SIZING_IS_SAFE = NO` invariant). A
portfolio risk ceiling is a risk-policy boundary, never an execution instruction;
this module does not read any liquidity/ADTV/execution-capacity artifact.

## Concentration constraints

`single_position_constraint`, `sector_constraint`, `gross_exposure_constraint` each
report `{status: WITHIN_LIMIT | AT_LIMIT | LIMIT_BREACH | UNAVAILABLE, observed_weight,
limit, remaining_weight, remaining_notional}`, evaluated against **current** state
(not a hypothetical post-add state) -- consistent with `current_portfolio_risk_
envelope.py`'s existing breach-checking pattern. `cash_reserve_constraint` and
`margin_debt_constraint` follow the same shape against `cash_available` and
`margin_debt` respectively. All five are computed independently; a missing input
(e.g. no sector map) makes only that one constraint `UNAVAILABLE`, never the whole
record -- the feature-local fail-closed requirement.

`binding_constraint` is set only when `portfolio_action_research` is `NO_ADD` or
`OVER_LIMIT_REVIEW`, naming the tightest breached/exhausted constraint by the fixed
priority `RISK_BUDGET > SINGLE_POSITION > SECTOR > GROSS_EXPOSURE > CASH_RESERVE`;
otherwise `"NONE"`. `MARGIN_DEBT` is never a `binding_constraint` value in V1 -- see
"Funding: cash vs. margin" below for why an existing margin-debt breach stays
descriptive-only rather than blocking a specific add.

## Funding: cash vs. margin

`cash_funding_capacity = {status, cash_available, cash_reserve_floor,
deployable_cash = max(0, cash_available - cash_reserve_floor), max_cash_fundable_
quantity = floor(deployable_cash / entry_price)}`. Computed independently of margin;
cash-funded action is never blocked merely because margin economics are unqualified
(explicit program requirement).

`margin_capacity_minimum` / `margin_capacity_maximum` are a direct, distinctly
labeled pass-through of `account_snapshot.fields.margin_available_minimum` /
`margin_available_maximum` -- the Foundation's two-bound fact is preserved exactly;
this module never collapses them into one number and never treats availability as
absence-of-debt.

### `NEW_MARGIN_ECONOMIC_STATUS` (never `MARGIN_JUSTIFIED` in V1)

```
NOT_APPLICABLE_NO_MARGIN_CAPACITY   margin_capacity_maximum missing or <= 0
UNQUALIFIED_NO_RATE_BASIS           capacity > 0 but annual_margin_rate_percent missing
RATE_EXCEEDS_POLICY_NOT_JUSTIFIED   rate present and > max_margin_rate_percent_for_new_leveraged_exposure
UNQUALIFIED_NO_REWARD_BASIS         capacity present, rate within policy -- terminal state
```

There is deliberately no `MARGIN_ECONOMICALLY_JUSTIFIED` value. Concluding that
new leverage is justified requires a quantified reward/upside basis to weigh against
a quantified financing cost; nothing upstream in this repository (no target price,
no expected-return, no probability contract -- `AI_RULES.md`'s explicit prohibition)
supplies one. `UNQUALIFIED_NO_REWARD_BASIS` is therefore the honest terminal state
every economically-eligible ticker reaches in V1, exactly matching the program
requirement: "If economics cannot be qualified, return an explicit research state
rather than pretending margin is justified." `financing_cost_context` separately
reports a purely descriptive `estimated_annual_financing_cost_for_ceiling_quantity`
(`ceiling_quantity * entry_price * rate / 100`, tagged
`DESCRIPTIVE_ONLY_NOT_ECONOMIC_JUSTIFICATION`) when computable -- a fact, not a
verdict.

## Core / tactical overlay

`position_lane` on the output record is the lane of the *contemplated* action
(defaults to `TACTICAL` for an add-eligible posture when the caller does not name
one, `UNSPECIFIED` otherwise). `existing_position_lane_context` reports the caller-
supplied lane breakdown of currently-held quantity (see `position_lanes` above).
Both a core holding and a tactical add on the same ticker are represented without
collapsing them into one label, while `current_weight`, every concentration
constraint, and the risk ceiling all still count the ticker's full current quantity
plus the contemplated incremental quantity -- the lane distinction is descriptive
only and never exempts exposure from a portfolio limit.

## Determinism

Identity follows the established pattern (`_canonical` = `json.dumps(..., sort_keys=
True, separators=(",", ":"), allow_nan=False)`, sha256 hex digest,
`f"{kind}:{digest}"`), excluding `artifact_sha256`, `artifact_identity`, and
`requested_at` from the hashed payload. `records` is a plain dict keyed by ticker;
`sort_keys=True` makes iteration/insertion order of the input artifacts' own
`records` dicts non-semantic to the resulting identity, verified directly by test
(`test_determinism_ignores_input_record_ordering`). Changing any field of
`portfolio_state` or of one ticker's security decision changes that ticker's
`portfolio_decision_identity` and the artifact's `content_identity`; unrelated
tickers' identities are unaffected.

## Isolated Daily-path adapter (demonstration only, not wired)

`project_portfolio_fit_for_integrated_decision(portfolio_state, ticker)` shapes one
ticker's portfolio state into the ad hoc `portfolio_record` shape
`build_ticker_integrated_decision()` already accepts (`is_held`, `concentration_
flag`, `sector_overlap`, `status`) -- the same shape that feeds the existing
`PORTFOLIO_FIT` evidence axis. `canonical_post_close_pipeline.py`'s automatic
`_integrated_investment_decision_product()` closure never passes `portfolio_
record=` today (confirmed by inspection: zero `portfolio` references in that file),
so `PORTFOLIO_FIT` is always `NOT_PROVIDED` in production. This adapter is exercised
only by `tests/test_portfolio_aware_investment_decision.py`'s isolated-integration
test, which calls `build_ticker_integrated_decision(..., portfolio_record=project_
portfolio_fit_for_integrated_decision(...))` directly -- it demonstrates the join is
possible and correct without editing `canonical_post_close_pipeline.py` or any
frozen `main` file. Wiring it into the automatic pipeline is a separate, explicitly
out-of-scope decision for this V1.

## Private/public architecture boundary

Portfolio state is PRIVATE OWNER DATA (real holdings, quantities, weights, NAV, cash,
margin balances, policy overrides, private cost basis). `integrated_investment_
decision_product/v1` is a research product that can flow to the Daily Brief, AI
handoff, Git-backed artifacts, and Dashboard/publication paths -- so this boundary is
mandatory, not stylistic:

```
PUBLIC / RESEARCH SIDE                    PRIVATE OWNER SIDE
integrated_investment_decision_product    private_portfolio_context.portfolio_snapshot/v1
  -> security posture, trigger/               +
     invalidation, evidence axes           public integrated_investment_decision_product
                                                v
                                          portfolio_aware_investment_decision
                                                v
                                          private local artifact/surface only
```

- **The public security decision's identity never depends on real portfolio state.**
  `build_ticker_portfolio_aware_decision()` and `build_artifact()` only ever *read*
  `integrated_decision_artifact` / its per-ticker records; nothing in this module
  writes back into that object or recomputes any of its fields. A change in owner
  cash/holdings changes `portfolio_decision_identity` (this module's own identity) and
  never `integrated_investment_decision_product`'s `decision_identity`
  (`test_owner_portfolio_change_does_not_alter_public_integrated_decision_identity`).
- **The existing `PORTFOLIO_FIT` axis stays a placeholder, not a private-data channel.**
  `project_portfolio_fit_for_integrated_decision()` -- the only bridge back toward the
  public side -- emits exactly `{status, is_held, concentration_flag, sector_overlap}`:
  three booleans plus a status string, drawn from a fixed vocabulary. No quantity,
  weight, NAV, cash, margin, or policy value is ever included
  (`test_private_values_never_appear_in_the_public_portfolio_fit_projection`). Allowed
  public state is `PORTFOLIO_CONTEXT_NOT_PROVIDED` (i.e. `status: "NOT_PROVIDED"`) or
  the three-boolean `AVAILABLE` shape above -- nothing else.
- **Private output storage.** `default_private_output_root()` returns
  `private_portfolio_context.default_portfolio_root() / "portfolio_aware_decisions"`
  (`%USERPROFILE%\.stocklookup\portfolio\portfolio_aware_decisions\`) -- reusing the
  Foundation's own approved private boundary rather than inventing a second one.
  `tools/run_portfolio_aware_decision.py` defaults its `--output` there; it never
  writes under `operations-review/` (gitignored but already carries hundreds of
  force-tracked files -- not a safe default for real owner figures), the repository
  source tree, or the AI-handoff/Dashboard publication repositories. No raw private
  value is embedded in a filename either way (the default filename is the session date
  plus a fixed suffix only).

## Optional Daily integration boundary (demonstration only, not wired)

`build_private_overlay_or_skip(...)` shows the intended shape of a future local Daily
integration -- PUBLIC Current Research Daily -> Integrated Investment Decision -> *if*
private portfolio context exists, build a PRIVATE overlay locally; *else* skip
cleanly:

```
if portfolio_snapshot is None (or has no "positions"):
    return None                          # OWNER_INPUT_NOT_PRESENT -- skip cleanly
else:
    derive_portfolio_state(...) -> build_artifact(...)   # private overlay, new object
```

`integrated_decision_artifact` is only ever read; the returned overlay is always a
*separate* object, so the public Daily operation, AI handoff, and Dashboard artifact
are provably byte-identical whether or not this function is called at all
(`test_private_overlay_boundary_never_mutates_the_public_artifact_either_way`,
`test_private_overlay_boundary_skips_cleanly_when_owner_input_absent`). Not wired into
`canonical_post_close_pipeline.py` or any other frozen production path in this
milestone -- a real future local Daily wiring decision remains separately scoped.

## Explicitly not built

- No execution engine, no order routing, no changed `research_action_posture`.
- No forced liquidation / automatic sell/reduce instruction.
- No fabricated stop price when `invalidation_level` is absent.
- No numeric expected-return, target price, or probability anywhere.
- No permanent choice of `margin_available_minimum` or `_maximum` as sizing
  authority -- both are always reported.
- No mutation of `canonical_post_close_pipeline.py` or any other frozen `main` file.
- No Daily run, no Dashboard/AI-handoff publication, no registry change.
- No second sector-classification engine -- missing sector resolves through existing
  authority (`sector_by_ticker`, then `exchange_industry_classification` via a
  caller-supplied snapshot) or is left `NOT_EVALUATED_MISSING_SECTOR`, never guessed
  and never treated as `UNCONSTRAINED`.
- No writing of real private portfolio-aware output under `operations-review/`, Git,
  the Dashboard publication repository, or the AI-handoff repository by default.
