# Financial valuation integrity contract v1

Research-only, private/local. No target price, no PIT or audit authority, no new provider.
Applies to three existing-framework changes; none creates a competing valuation engine.

## 1. Enterprise value bridge (`provider_research_valuation.evaluate`)

`EV = market_cap + interest_bearing_debt (incl. finance leases) + non_controlling_interests - cash`
`[- investments_in_associates, only when associate income is excluded from the earnings denominator]`

* Consolidated EBITDA/revenue contain 100% of subsidiaries, so the minority claim is part of EV.
* NCI is a `BOOK_VALUE_APPROXIMATION`: a printed NCI row, else `total_equity - parent_equity` read
  from the same provider, statement scope and balance date. A single ambiguous equity row never
  yields NCI: EV is `INPUT_BLOCKED` with `EV_NCI_UNRESOLVED` (other methods are unaffected).
* Associates follow the denominator: `associate_income_treatment` INCLUDED (no deduction),
  EXCLUDED (deduct book value; the balance must be retained or EV is blocked) or UNRESOLVED
  (no deduction, label `ASSOCIATES_TREATMENT_UNRESOLVED`, and the bridge reports
  `sensitivity_if_deducted`). Only an explicit retained flag on the operating-profit row decides.
* Banks/securities/finance companies/insurers never receive an industrial EV bridge.
* Unavailable: operating-lease liabilities (VAS has none), non-operating investments,
  market value of NCI. They are named in `ev_bridge`, never assumed.
* `EV/EBITDA` and `EV/Sales` inherit the corrected numerator.

Consumer interface: `metrics["EV"]["ev_bridge"] = {components[], nci_basis, associate_income_treatment,
debt_basis, non_operating_investments, consolidation_scope}`. Each component carries `component`, `sign`,
`value`, `status` (`QUALIFIED_INPUT | BOOK_VALUE_APPROXIMATION | NOT_DEDUCTED_<treatment> | UNAVAILABLE`),
`blocker_reason_codes`, `period_end`. The key is private-surface only and is stripped by `project_surface`.

## 2. Financial institution P/B-ROE (`financial_institution_valuation.evaluate_financial_institution`)

Banks, securities, finance companies. Methods evaluated independently: `justified_pb_gordon`,
`residual_income` (ROE fading linearly to the cost of equity, clean-surplus book), `market_implied`.
Cost of equity, growth, payout and fade years are **user-controlled assumptions** and are never
defaulted; absent inputs give `ASSUMPTIONS_REQUIRED` for that method only. Sensitivity grids are
centred on the user's values (spacing is a grid step, not an estimate). Capital adequacy, credit
quality and earnings composition are context items reported as provided or `*_NOT_ASSESSED`; they
never gate a method and are never assumed. `target_price` is always `None`.

Integrity rules (v1.1):
* Economic validity. Justified P/B requires COE > 0, g > -1 and COE > g, and a nonpositive result is
  `NOT_MEANINGFUL_NONPOSITIVE_VALUE`. Reverse solutions (implied g given COE, implied COE given g) are
  `AVAILABLE` only when -1 < g < COE (and COE > 0); otherwise the method is `ECONOMICALLY_INVALID`, the
  headline field is `None` and the algebraic number appears only as `algebraic_diagnostic` with a reason.
  P/B == 1 gives `NOT_DEFINED` for implied growth. g above ROE x (1 - payout) is `INCONSISTENT_ASSUMPTION`.
  Payout outside [0,1], non-integer or out-of-bound fade years, COE <= 0: `INVALID_ASSUMPTION_SET`.
* Residual income stops with `BOOK_VALUE_NONPOSITIVE_PATH_STOPPED` when book turns nonpositive; it
  never raises and never emits inf/nan. Invalid sensitivity cells carry `status: INVALID_CELL`,
  `value: None`, a reason and the algebraic diagnostic.
* Limitation propagation. A PROXY sustainable ROE (unseparated one-offs, closing instead of average
  equity) makes each consuming method and grid cell `AVAILABLE_PROXY`, never `AVAILABLE`; each method
  carries `input_quality` and `limitations` (including `SECTOR_CAPITAL_CONSTRAINT_NOT_MODELLED`: growth
  is not capped by capital adequacy or leverage).
* Identity. Panel records and `market` may declare `unit` (VND vs BILLION_VND), `fiscal_scope`
  (CONSOLIDATED vs SEPARATE), `equity_basis` (must be PARENT), `evidence_id`, `use_scope` (private only).
  Declared mismatches give `INPUT_MISMATCH` with `mismatches[]`; undeclared fields are flagged in
  `input_identity.flags`. Outputs carry `use_restriction = PRIVATE_RESEARCH_ONLY_NOT_FOR_PUBLIC_SURFACE`.

## 3. Long-term earnings and capital productivity (`long_term_earnings_productivity`)

Pure functions over a caller-supplied annual panel: ROE on average parent equity (closing-equity
proxy is labelled), cycle-normalized recurring earnings (median), abnormal-item separation (caller
supplied estimates; unseparated years demote the result to `PROXY`), incremental equity
productivity (lagged, issuance included and stated), and an investment-pattern *diagnostic*
(`investment_pattern`, `evidence_status`, `limitations`; `diagnostic_only`). Capex above positive CFO
with non-falling profit is `INVESTMENT_EXPANSION_WATCH`, never "productive": it can only become
`INVESTMENT_EXPANSION_RETURNS_SUPPORTED` when incremental parent ROE over a window of at least
`incremental_window_years` (default 3) exceeds a caller-supplied hurdle. The single authoritative
descriptive Value Trap classification belongs to `decision/historical_evidence_utilization.py`, which
consumes these diagnostics as inputs; this module issues no competing verdict. Latest-restated history, `LATEST_RESTATED_NOT_PIT`. Algolab-sourced
panels may be passed only through the existing research-only contracts; this module grants no PIT authority.
