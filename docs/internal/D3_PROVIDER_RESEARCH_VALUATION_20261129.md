# D3 provider research valuation — 2026-11-29

Task: `HL-20261129-CODEX-D3-PROVIDER-VALUATION`; DEV edits only, no commit,
lane admission, Daily, production write or publication. Owner D3 decision permits
eligible provider financials for current research, conditional on semantics and rights.

## Design (written before implementation)

Use a valuation-local provider fallback, after existing official and D2 methods.
Keep `PROVIDER_RESEARCH`, `QUALIFIED_OFFICIAL` and `PIT_HISTORICAL` distinct;
this fallback can produce only `RESEARCH_USABLE`. It never supplies VALUE,
authoritative ranking, intrinsic inputs or historical backtests. Preserve the
existing official/PIT evaluators and the financial engine.

Qualify each retained semantic field separately: explicit canonical identity,
provider/source hash/fact ID, reporting period/end, scope, known monetary basis,
known observation time and freshness. Parent profit must be attributable to
parent shareholders; total group earnings cannot substitute. Annual and TTM
methods require their actual duration; reported interim values stay reported
period context, never annualized. EBITDA requires reported operating profit
plus D&A, compatible in provider/scope/period/basis. EV requires explicit cash
and interest-bearing debt; liabilities cannot substitute. ROE/ROA use an
explicitly labelled ending-balance proxy, not an invented average balance.
Unknown entity remains blocked; financial intermediaries do not receive
industrial EV/EBITDA, EV/Sales or P/S.

Rights are a separate, mandatory per-field use gate. A checked-in reviewed
grant must bind provider, retained source hash and canonical fields, and
expressly cover derived research, AI handoff and dashboard distribution.
No grants are inferred from HTTP access, an MIT code licence or the Owner's
analytical approval. Store no provider bodies in new projections; carry only
needed method values, basis and compact provenance. Propagate method labels
through the existing valuation axis and cockpit method diagnostics.

## Rights findings before implementation

* [README](../../README.md) explicitly separates the MIT source-code licence
  from third-party data rights.
* [Provider policy](../../config/provider_runtime_policy.json) allows reading
  retained KBS/VCI research evidence and retires acquisition. This establishes
  neither derived-metric distribution nor a data licence.
* [Build manifest](../../config/provider_build_manifest.json),
  `terms_acceptance`: `UNRESOLVED_LAUNCH_BLOCKED`, custom personal/research/
  non-commercial terms requiring owner review; decision ID and terms hash null.
  Exclude newly distributed KBS/VCI absolute financial metrics until an exact
  reviewed grant covers their source/fields/uses.
* [Structured financial research](STRUCTURED_FINANCIAL_AI_RESEARCH_20261119.md)
  says licensed remote disclosure is not established; the controlling
  [research builder](../../stocklookup_core/research/conditional_investment_case.py)
  retains `valuation_use=CLOSED`, remote disclosure blocked and historical PIT
  unknown. Vietstock export fields, including usable 9M parent profit, remain
  excluded from this valuation fallback. Never weaken that restriction.
* [Official source registry](../../config/official_source_registry.json)
  describes retention for provenance, not redistribution. It is not a provider
  financial distribution grant.

No positive provider financial distribution grant was found in the scoped
repository records. Thus coverage gains cannot be promised. Missing dedicated
Vietstock compliance documents and the task-named Head Leader contract are
recorded as unavailable, not reconstructed from memory. The standing rules
supplied with the task govern this DEV work.

## Validation and retained-input replay

**Outcome: BLOCKED for acceptance** by unestablished provider distribution rights and the active-workspace pytest guard. DEV edits remain uncommitted. No new provider amount was admitted.

The authorized read-only replay used the supplied retained-evidence root and session `2026-11-27`. The reusable runner is [tools/replay_provider_research_valuation.py](../../tools/replay_provider_research_valuation.py). Its local result is `.stocklookup/scratch/d3-provider-valuation/replay.json`.

This is the new D3 materialization tail applied to the retained evaluated baseline; it is **not** a complete Daily/Financial V2/official extraction replay. The evaluated denominator is **1,683**, the raw denominator **1,507**; **176** evaluated-only names retain their baseline and receive no fabricated raw input. No official/D2 ready or research-usable method changed. **2,323 blocked method records** had only their obsolete blanket-ban reasons replaced with actual field-level failures.

All four source byte hashes were checked before and after replay. Raw/evaluated artifact content hashes, their exact source binding, semantic artifact identity and the 261,360-row decompressed facts payload hash/count were verified. These are retained evidence checks, not pytest results.

| Input (relative to retained-evidence root) | SHA-256 |
|---|---|
| `operations-review/market-wide-current-valuation-v1-20261127-session20261127/market_wide_current_valuation_artifact.json` | `26714e51e69abcdf1a460ce0e6906de53af37db077f9286f3f6acebf7ca0f2a8` |
| `operations-review/financial-analysis-product-v2-20261127/current_research_valuation_context_artifact.json` | `dcbc49c55319463d2364a9017542739b4d42cb382cdfe83c337891ab9ae99b16` |
| `operations-review/market-wide-structured-financial-period-semantics-v1-20260905/structured_financial_period_semantics_artifact.json` | `8da0ceb342635cbc3836915c1898bec912a41212b87e08626fda5d55bfa7a178` |
| `operations-review/market-wide-structured-financial-period-semantics-v1-20260905/structured_financial_period_semantics_facts.jsonl.gz` | `47a4e6d11df339267ba9d4107b34efc1c4c1f563f5fd08e8a2edda23cc5c2e5f` |

### Coverage before ? after

`Usable` means authoritative `READY`; `Research` means `RESEARCH_USABLE`. New absent fields are counted as blocked (`NOT_MATERIALIZED`) before. Every row reconciles to 1,683. Existing research values are preserved, including the pre-D3 P/B route; no claim that its existing permissions extend to new D3 derivatives is made.

| Metric | Usable | Research | Blocked | N/A |
|---|---:|---:|---:|---:|
| market_cap | 0 ? 0 | 818 ? 818 | 865 ? 865 | 0 ? 0 |
| P/E | 0 ? 0 | 0 ? 0 | 1,683 ? 1,683 | 0 ? 0 |
| P/E_TTM | 0 ? 0 | 0 ? 0 | 1,669 ? 1,669 | 14 ? 14 |
| P/B | 0 ? 0 | 6 ? 6 | 1,663 ? 1,663 | 14 ? 14 |
| P/B_CURRENT_RESEARCH | 0 ? 0 | 691 ? 691 | 978 ? 978 | 14 ? 14 |
| P/S | 0 ? 0 | 6 ? 6 | 1,594 ? 1,594 | 83 ? 83 |
| P/S_TTM | 0 ? 0 | 0 ? 0 | 1,600 ? 1,600 | 83 ? 83 |
| EPS | 0 ? 0 | 0 ? 0 | 1,683 ? 1,683 | 0 ? 0 |
| BVPS | 0 ? 0 | 0 ? 0 | 1,683 ? 1,683 | 0 ? 0 |
| EBITDA | 0 ? 0 | 0 ? 0 | 1,683 ? 1,600 | 0 ? 83 |
| EV | 0 ? 0 | 0 ? 0 | 1,683 ? 1,600 | 0 ? 83 |
| EV/EBITDA | 0 ? 0 | 0 ? 0 | 1,600 ? 1,600 | 83 ? 83 |
| EV/Sales | 0 ? 0 | 6 ? 6 | 1,594 ? 1,594 | 83 ? 83 |
| earnings_yield | 0 ? 0 | 0 ? 0 | 1,683 ? 1,683 | 0 ? 0 |
| ROE | 0 ? 0 | 0 ? 0 | 1,683 ? 1,683 | 0 ? 0 |
| ROA | 0 ? 0 | 0 ? 0 | 1,683 ? 1,683 | 0 ? 0 |

### Blocked by reason

Counts below are **overlapping reason counts**, restricted to blocked records; they do not sum to the blocked population. Unchanged reasons appear once as `n ? n`. N/A sector reasons are excluded.

| Metric | Reason | Before | After |
|---|---|---:|---:|
| market_cap | `CURRENT_COMMON_OUTSTANDING_COVERAGE_NOT_PROVEN_THROUGH_PRICE_SESSION` | 86 | 86 |
| market_cap | `PRICE_PROVIDER_REJECTED` | 11 | 11 |
| market_cap | `PRICE_SESSION_MISSING` | 592 | 592 |
| market_cap | `STALE_SHARE_FAIL_CLOSED_CORPORATE_ACTION_OR_UNVERIFIABLE_FRESHNESS` | 86 | 86 |
| market_cap | `VALUATION_INPUT_BLOCKED` | 176 | 176 |
| market_cap | `contradicted_by_official_exchange_share_observation` | 63 | 63 |
| market_cap | `invalidated_by_share_changing_event_after_observation` | 20 | 20 |
| market_cap | `missing_explicit_official_ex_date_on_share_relevant_event` | 3 | 3 |
| P/E | `CURRENT_COMMON_OUTSTANDING_COVERAGE_NOT_PROVEN_THROUGH_PRICE_SESSION` | 69 | 69 |
| P/E | `ENTITY_CLASS_UNRESOLVED` | 986 | 986 |
| P/E | `FINANCIAL_VALUE_SCALE_NOT_CANONICAL_FOR_CURRENT_VALUATION` | 1 | 1 |
| P/E | `MARKET_CAP_MONETARY_BASIS_UNAVAILABLE` | 0 | 74 |
| P/E | `OFFICIAL_QUALIFIED_FINANCIAL_INPUT_UNAVAILABLE` | 2 | 2 |
| P/E | `PARENT_PROFIT_NOT_QUALIFIED` | 1,681 | 1,681 |
| P/E | `PRICE_SESSION_MISSING` | 8 | 8 |
| P/E | `PROVIDER_DERIVED_RESEARCH_DISTRIBUTION_RIGHTS_NOT_ESTABLISHED` | 0 | 497 |
| P/E | `PROVIDER_FIELD_NOT_AVAILABLE:attributable_net_income/net_income_attributable_to_parent/net_income_parent/net_profit_parent/profit_after_tax_parent` | 0 | 3 |
| P/E | `PROVIDER_RESEARCH_NOT_AUTHORIZED_FOR_ABSOLUTE_VALUATION_INPUTS` | 500 | 0 |
| P/E | `SECTOR_ENTITY_METHOD_NOT_SUPPORTED` | 8 | 8 |
| P/E | `STALE_SHARE_FAIL_CLOSED_CORPORATE_ACTION_OR_UNVERIFIABLE_FRESHNESS` | 69 | 69 |
| P/E | `VALUATION_INPUT_BLOCKED` | 176 | 176 |
| P/E | `contradicted_by_official_exchange_share_observation` | 53 | 53 |
| P/E | `invalidated_by_share_changing_event_after_observation` | 14 | 14 |
| P/E | `missing_explicit_official_ex_date_on_share_relevant_event` | 2 | 2 |
| P/E_TTM | `PARENT_PROFIT_NOT_QUALIFIED` | 1,669 | 1,669 |
| P/E_TTM | `TTM_INPUT_UNAVAILABLE` | 1,669 | 1,669 |
| P/B | `CURRENT_COMMON_OUTSTANDING_COVERAGE_NOT_PROVEN_THROUGH_PRICE_SESSION` | 69 | 69 |
| P/B | `ENTITY_CLASS_UNRESOLVED` | 980 | 980 |
| P/B | `FINANCIAL_VALUE_SCALE_NOT_CANONICAL_FOR_CURRENT_VALUATION` | 2 | 2 |
| P/B | `MARKET_CAP_MONETARY_BASIS_UNAVAILABLE` | 0 | 74 |
| P/B | `OFFICIAL_QUALIFIED_FINANCIAL_INPUT_UNAVAILABLE` | 2 | 2 |
| P/B | `PRICE_FINANCIAL_CURRENCY_MISMATCH_NO_FX_CONVERSION_CONTRACT` | 1 | 1 |
| P/B | `PRICE_SESSION_MISSING` | 8 | 8 |
| P/B | `PROVIDER_DERIVED_RESEARCH_DISTRIBUTION_RIGHTS_NOT_ESTABLISHED` | 0 | 494 |
| P/B | `PROVIDER_FIELD_NOT_AVAILABLE:shareholders_equity/total_equity` | 0 | 6 |
| P/B | `PROVIDER_RESEARCH_NOT_AUTHORIZED_FOR_ABSOLUTE_VALUATION_INPUTS` | 500 | 0 |
| P/B | `STALE_SHARE_FAIL_CLOSED_CORPORATE_ACTION_OR_UNVERIFIABLE_FRESHNESS` | 69 | 69 |
| P/B | `VALUATION_INPUT_BLOCKED` | 176 | 176 |
| P/B | `contradicted_by_official_exchange_share_observation` | 53 | 53 |
| P/B | `invalidated_by_share_changing_event_after_observation` | 14 | 14 |
| P/B | `missing_explicit_official_ex_date_on_share_relevant_event` | 2 | 2 |
| P/B_CURRENT_RESEARCH | `BOOK_EQUITY_PERIOD_STALE` | 30 | 30 |
| P/B_CURRENT_RESEARCH | `BOOK_EQUITY_UNAVAILABLE` | 28 | 28 |
| P/B_CURRENT_RESEARCH | `ENTITY_CLASS_UNRESOLVED` | 214 | 214 |
| P/B_CURRENT_RESEARCH | `MARKET_CAP_RESEARCH_INPUT_UNAVAILABLE` | 682 | 682 |
| P/B_CURRENT_RESEARCH | `NON_POSITIVE_BOOK_EQUITY` | 24 | 24 |
| P/S | `CURRENT_COMMON_OUTSTANDING_COVERAGE_NOT_PROVEN_THROUGH_PRICE_SESSION` | 50 | 50 |
| P/S | `ENTITY_CLASS_UNRESOLVED` | 972 | 972 |
| P/S | `FINANCIAL_VALUE_SCALE_NOT_CANONICAL_FOR_CURRENT_VALUATION` | 2 | 2 |
| P/S | `MARKET_CAP_MONETARY_BASIS_UNAVAILABLE` | 0 | 57 |
| P/S | `OFFICIAL_QUALIFIED_FINANCIAL_INPUT_UNAVAILABLE` | 2 | 2 |
| P/S | `PRICE_FINANCIAL_CURRENCY_MISMATCH_NO_FX_CONVERSION_CONTRACT` | 1 | 1 |
| P/S | `PRICE_SESSION_MISSING` | 8 | 8 |
| P/S | `PROVIDER_DERIVED_RESEARCH_DISTRIBUTION_RIGHTS_NOT_ESTABLISHED` | 0 | 435 |
| P/S | `PROVIDER_FIELD_NOT_AVAILABLE:revenue` | 0 | 6 |
| P/S | `PROVIDER_RESEARCH_NOT_AUTHORIZED_FOR_ABSOLUTE_VALUATION_INPUTS` | 441 | 0 |
| P/S | `STALE_SHARE_FAIL_CLOSED_CORPORATE_ACTION_OR_UNVERIFIABLE_FRESHNESS` | 50 | 50 |
| P/S | `VALUATION_INPUT_BLOCKED` | 176 | 176 |
| P/S | `contradicted_by_official_exchange_share_observation` | 37 | 37 |
| P/S | `invalidated_by_share_changing_event_after_observation` | 13 | 13 |
| P/S_TTM | `TTM_INPUT_UNAVAILABLE` | 1,600 | 1,600 |
| EPS | `ENTITY_CLASS_UNRESOLVED` | 0 | 214 |
| EPS | `NOT_MATERIALIZED` | 1,683 | 0 |
| EPS | `PROVIDER_DERIVED_RESEARCH_DISTRIBUTION_RIGHTS_NOT_ESTABLISHED` | 0 | 1,432 |
| EPS | `PROVIDER_FIELD_NOT_AVAILABLE:attributable_net_income/net_income_attributable_to_parent/net_income_parent/net_profit_parent/profit_after_tax_parent` | 0 | 37 |
| EPS | `PROVIDER_SHARE_BASIS_UNAVAILABLE` | 0 | 285 |
| BVPS | `ENTITY_CLASS_UNRESOLVED` | 0 | 214 |
| BVPS | `NOT_MATERIALIZED` | 1,683 | 0 |
| BVPS | `PROVIDER_DERIVED_RESEARCH_DISTRIBUTION_RIGHTS_NOT_ESTABLISHED` | 0 | 1,359 |
| BVPS | `PROVIDER_FIELD_NOT_AVAILABLE:shareholders_equity/total_equity` | 0 | 110 |
| BVPS | `PROVIDER_SHARE_BASIS_UNAVAILABLE` | 0 | 285 |
| EBITDA | `ENTITY_CLASS_UNRESOLVED` | 0 | 214 |
| EBITDA | `NOT_MATERIALIZED` | 1,683 | 0 |
| EBITDA | `PROVIDER_DERIVED_RESEARCH_DISTRIBUTION_RIGHTS_NOT_ESTABLISHED` | 0 | 328 |
| EBITDA | `PROVIDER_FIELD_NOT_AVAILABLE:depreciation_and_amortization` | 0 | 1,058 |
| EBITDA | `PROVIDER_FIELD_NOT_AVAILABLE:operating_profit` | 0 | 1,386 |
| EV | `ENTITY_CLASS_UNRESOLVED` | 0 | 214 |
| EV | `MARKET_CAP_MONETARY_BASIS_UNAVAILABLE` | 0 | 837 |
| EV | `NOT_MATERIALIZED` | 1,683 | 0 |
| EV | `PROVIDER_DERIVED_RESEARCH_DISTRIBUTION_RIGHTS_NOT_ESTABLISHED` | 0 | 1,276 |
| EV | `PROVIDER_FIELD_NOT_AVAILABLE:cash_and_cash_equivalents` | 0 | 110 |
| EV | `PROVIDER_FIELD_NOT_AVAILABLE:total_interest_bearing_debt` | 0 | 110 |
| EV/EBITDA | `CURRENT_COMMON_OUTSTANDING_COVERAGE_NOT_PROVEN_THROUGH_PRICE_SESSION` | 50 | 50 |
| EV/EBITDA | `ENTITY_CLASS_UNRESOLVED` | 972 | 972 |
| EV/EBITDA | `EXACT_EBITDA_COMPARABILITY_NOT_RETAINED` | 1,600 | 1,600 |
| EV/EBITDA | `MARKET_CAP_MONETARY_BASIS_UNAVAILABLE` | 0 | 57 |
| EV/EBITDA | `PRICE_SESSION_MISSING` | 8 | 8 |
| EV/EBITDA | `PROVIDER_DERIVED_RESEARCH_DISTRIBUTION_RIGHTS_NOT_ESTABLISHED` | 0 | 435 |
| EV/EBITDA | `PROVIDER_FIELD_NOT_AVAILABLE:cash_and_cash_equivalents` | 0 | 6 |
| EV/EBITDA | `PROVIDER_FIELD_NOT_AVAILABLE:depreciation_and_amortization` | 0 | 377 |
| EV/EBITDA | `PROVIDER_FIELD_NOT_AVAILABLE:operating_profit` | 0 | 441 |
| EV/EBITDA | `PROVIDER_FIELD_NOT_AVAILABLE:total_interest_bearing_debt` | 0 | 6 |
| EV/EBITDA | `PROVIDER_RESEARCH_NOT_AUTHORIZED_FOR_ABSOLUTE_VALUATION_INPUTS` | 441 | 0 |
| EV/EBITDA | `STALE_SHARE_FAIL_CLOSED_CORPORATE_ACTION_OR_UNVERIFIABLE_FRESHNESS` | 50 | 50 |
| EV/EBITDA | `contradicted_by_official_exchange_share_observation` | 37 | 37 |
| EV/EBITDA | `invalidated_by_share_changing_event_after_observation` | 13 | 13 |
| EV/Sales | `CURRENT_COMMON_OUTSTANDING_COVERAGE_NOT_PROVEN_THROUGH_PRICE_SESSION` | 50 | 50 |
| EV/Sales | `ENTITY_CLASS_UNRESOLVED` | 972 | 972 |
| EV/Sales | `FINANCIAL_VALUE_SCALE_NOT_CANONICAL_FOR_CURRENT_VALUATION` | 2 | 2 |
| EV/Sales | `MARKET_CAP_MONETARY_BASIS_UNAVAILABLE` | 0 | 57 |
| EV/Sales | `OFFICIAL_QUALIFIED_FINANCIAL_INPUT_UNAVAILABLE` | 2 | 2 |
| EV/Sales | `PRICE_FINANCIAL_CURRENCY_MISMATCH_NO_FX_CONVERSION_CONTRACT` | 1 | 1 |
| EV/Sales | `PRICE_SESSION_MISSING` | 8 | 8 |
| EV/Sales | `PROVIDER_DERIVED_RESEARCH_DISTRIBUTION_RIGHTS_NOT_ESTABLISHED` | 0 | 438 |
| EV/Sales | `PROVIDER_FIELD_NOT_AVAILABLE:cash_and_cash_equivalents` | 0 | 6 |
| EV/Sales | `PROVIDER_FIELD_NOT_AVAILABLE:revenue` | 0 | 6 |
| EV/Sales | `PROVIDER_FIELD_NOT_AVAILABLE:total_interest_bearing_debt` | 0 | 6 |
| EV/Sales | `PROVIDER_RESEARCH_NOT_AUTHORIZED_FOR_ABSOLUTE_VALUATION_INPUTS` | 441 | 0 |
| EV/Sales | `STALE_SHARE_FAIL_CLOSED_CORPORATE_ACTION_OR_UNVERIFIABLE_FRESHNESS` | 50 | 50 |
| EV/Sales | `VALUATION_INPUT_BLOCKED` | 176 | 176 |
| EV/Sales | `contradicted_by_official_exchange_share_observation` | 37 | 37 |
| EV/Sales | `invalidated_by_share_changing_event_after_observation` | 13 | 13 |
| earnings_yield | `ENTITY_CLASS_UNRESOLVED` | 0 | 214 |
| earnings_yield | `MARKET_CAP_MONETARY_BASIS_UNAVAILABLE` | 0 | 865 |
| earnings_yield | `NOT_MATERIALIZED` | 1,683 | 0 |
| earnings_yield | `PROVIDER_DERIVED_RESEARCH_DISTRIBUTION_RIGHTS_NOT_ESTABLISHED` | 0 | 1,432 |
| earnings_yield | `PROVIDER_FIELD_NOT_AVAILABLE:attributable_net_income/net_income_attributable_to_parent/net_income_parent/net_profit_parent/profit_after_tax_parent` | 0 | 37 |
| ROE | `ENTITY_CLASS_UNRESOLVED` | 0 | 214 |
| ROE | `NOT_MATERIALIZED` | 1,683 | 0 |
| ROE | `PROVIDER_DERIVED_RESEARCH_DISTRIBUTION_RIGHTS_NOT_ESTABLISHED` | 0 | 1,464 |
| ROE | `PROVIDER_FIELD_NOT_AVAILABLE:attributable_net_income/net_income_attributable_to_parent/net_income_parent/net_profit_parent/profit_after_tax_parent` | 0 | 37 |
| ROE | `PROVIDER_FIELD_NOT_AVAILABLE:shareholders_equity/total_equity` | 0 | 110 |
| ROA | `ENTITY_CLASS_UNRESOLVED` | 0 | 214 |
| ROA | `NOT_MATERIALIZED` | 1,683 | 0 |
| ROA | `PROVIDER_DERIVED_RESEARCH_DISTRIBUTION_RIGHTS_NOT_ESTABLISHED` | 0 | 1,464 |
| ROA | `PROVIDER_FIELD_NOT_AVAILABLE:attributable_net_income/net_income_attributable_to_parent/net_income_parent/net_profit_parent/profit_after_tax_parent` | 0 | 37 |
| ROA | `PROVIDER_FIELD_NOT_AVAILABLE:total_assets` | 0 | 110 |

### Per-field rights exclusions

Zero grants qualify. The following retained candidate rows fail the rights gate before semantic qualification; this does not assert that their semantics would otherwise pass. `None` provider is a retained missing-lineage state, not an identified provider. Operating profit was not present among the eligible-status candidate rows. No EBITDA is inferred from PBT/interest or a provider multiple.

| Provider | Field | Candidate rows excluded | Exact reason |
|---|---|---:|---|
| KBS | `attributable_net_income` | 3,133 | `PROVIDER_DERIVED_RESEARCH_DISTRIBUTION_RIGHTS_NOT_ESTABLISHED` |
| KBS | `revenue` | 2,932 | `PROVIDER_DERIVED_RESEARCH_DISTRIBUTION_RIGHTS_NOT_ESTABLISHED` |
| None | `total_interest_bearing_debt` | 9,936 | `PROVIDER_DERIVED_RESEARCH_DISTRIBUTION_RIGHTS_NOT_ESTABLISHED` |
| VCI | `attributable_net_income` | 319 | `PROVIDER_DERIVED_RESEARCH_DISTRIBUTION_RIGHTS_NOT_ESTABLISHED` |
| VCI | `cash_and_cash_equivalents` | 10,040 | `PROVIDER_DERIVED_RESEARCH_DISTRIBUTION_RIGHTS_NOT_ESTABLISHED` |
| VCI | `depreciation_and_amortization` | 2,369 | `PROVIDER_DERIVED_RESEARCH_DISTRIBUTION_RIGHTS_NOT_ESTABLISHED` |
| VCI | `revenue` | 319 | `PROVIDER_DERIVED_RESEARCH_DISTRIBUTION_RIGHTS_NOT_ESTABLISHED` |
| VCI | `shareholders_equity` | 10,272 | `PROVIDER_DERIVED_RESEARCH_DISTRIBUTION_RIGHTS_NOT_ESTABLISHED` |
| VCI | `total_assets` | 10,272 | `PROVIDER_DERIVED_RESEARCH_DISTRIBUTION_RIGHTS_NOT_ESTABLISHED` |

Vietstock Finance Standard export fields are excluded as a source route, including 9M parent profit; they are not joined by this runner. The exact route reason is `VIETSTOCK_VALUATION_USE_CLOSED_REMOTE_DISCLOSURE_NOT_ESTABLISHED`. The independent official issuer D2 route is unchanged.

### HPG / SSI / PAN / POW / EVF

All values below are **unchanged before/after research context**, not official or PIT claims. Market cap is in VND, not a valuation judgement. `B` = blocked, `N/A` = sector not applicable. Legacy P/B, P/S and EV/Sales shown here retain FY2024 denominators; P/B current research remains a separate method.

| Ticker | Entity | Market cap | P/B FY | P/B current research | P/S FY | EV/Sales FY | P/E / P/E TTM |
|---|---|---:|---:|---:|---:|---:|---|
| HPG | corporate | 1.68014993948e+14 | 1.46549253601 | 1.20198053907 | 1.21000222008 | 1.75787893964 | B / B |
| SSI | securities | B | B | B | N/A | N/A | B / B |
| PAN | corporate | 3.7726311483e+12 | 0.425831279431 | 0.391602679172 | 0.233142803646 | 0.773311065669 | B / B |
| POW | corporate | 4.04955630816e+13 | 1.16767075303 | 0.980631627088 | 1.33623875754 | 1.70234410324 | B / B |
| EVF | finance_company | 8.0239692111e+12 | N/A | N/A | N/A | N/A | B / N/A |

| New metric | HPG | SSI | PAN | POW | EVF |
|---|---|---|---|---|---|
| EPS | B | B | B | B | B |
| BVPS | B | B | B | B | B |
| EBITDA | B | N/A | B | B | N/A |
| EV | B | N/A | B | B | N/A |
| earnings_yield | B | B | B | B | B |
| ROE | B | B | B | B | B |
| ROA | B | B | B | B | B |

### Size and boundaries

Added compact method bytes: **4,281,194 total**, **3,635 maximum/ticker**, **2543.79 mean/ticker**. No source body is projected. This measures the evaluated method map, not complete IID/handoff/Dashboard RSS, compressed publication size or a new capacity qualification. Existing size limits are unchanged; no capacity acceptance is claimed.

VALUE still consumes the unchanged strict raw `READY` gate. D3 never writes strict raw READY, financial engine features, authoritative peer ranks or historical/PIT artifacts. The full-universe summary carries one compact set of requested fields; the existing valuation axis and cockpit diagnostics carry source labels/basis. Production serialization and positive-rights label propagation await executable tests.

### Tests and static checks

* Owner-supplied interpreter: pytest attempted on `test_provider_research_valuation.py`, `test_current_research_valuation_context.py`, `test_market_wide_current_valuation_input_scaleout.py`, `test_p3f_current_market_valuation.py`. **119 setup errors, zero test bodies executed**. The autouse fixture in `tests/conftest.py:66` imports `tools/run_owner_daily.py`; `bind_active_workspace` refuses this DEV checkout with `ACTIVE_WORKSPACE_REFUSED:checkout is not the active production writer`. No guard, fixture or production registration was bypassed or changed.
* Final collection: **120 tests collected**, including one additional retained-ban migration test authored after the blocked attempt. Collection is not a passing test run.
* New synthetic cases cover rights/field exclusions, Vietstock closure, tier/PIT/VALUE separation, official/D2 precedence, sector N/A, unresolved entity, missing/unknown/contradictory inputs, parent identity, incompatible periods and label propagation. Synthetic grants are explicitly test-only and were not entered in the rights registry.
* Python AST parsing of all changed/new Python files and JSON parsing of the empty rights registry: PASS. `git diff --check`: PASS. Read-only retained replay/bindings: PASS. Positive-grant formulas and end-to-end publication are **not test-accepted**.

### Files and capacity handoff

The task-prohibited capacity receipt and host-preflight test were not edited. Every prior LF hash below matches the existing capacity pin. Normalization is CRLF ? LF; prior bytes are from the DEV worktree HEAD (`81076ed4`). HL must reconcile these pins in its separate capacity lane. The new production module and rights registry are additional dependencies to review/pin; this lane does not modify capacity qualification.

| Capacity-pinned file changed | Prior LF SHA-256 | New LF SHA-256 |
|---|---|---|
| `canonical_daily_financial_v2_materialization.py` | `c458021284f7e106cfab56e685d4120537e26f9239eaea2b4109399bc2567835` | `71b8768edbaceb55bea21925830daeb9fae2a4b65190209e311c51d9d38331c2` |
| `stocklookup_core/decision/integrated_investment_decision_product.py` | `896f5d11874d7061765ff7030379949e9a26eddfadc54b1e6c31325a62f7035c` | `582f7d85b3407667d97e47695dbf96be1a3152ca067d74f70a6f156de4bdaf1a` |
| `stocklookup_core/decision/investment_decision_workspace_projection.py` | `95c27b00b90aad8cedd0f2fb2808d0217297890082ecf24dccc8074afea73379` | `f4fdb49f2c79ed57aa069c0b54df35835a0bea37e36b056fb59f85dc37b6d300` |
| `stocklookup_core/valuation/current_research_valuation_context.py` | `e143849fdcad561f80cf65d6f7da23ed1fd334f0bf0e966fa57c1edb7d092c57` | `338551d2c3c509114fb77cbab1ce6c6aa6a4db0d96e60421f6ef82571147583c` |
| `stocklookup_core/valuation/market_wide_current_valuation_input_scaleout.py` | `9b3c3ec415d58c6ab8e5d84b57cc44ff71d1d503fcf7602de6eae01be7c5e4dc` | `8933c04b1c39cd8dea3d62b2dc9f5ed7b775755d41e7af2a6986c9af285d371c` |

All edited/added files:

* [canonical_daily_financial_v2_materialization.py](../../canonical_daily_financial_v2_materialization.py)
* [config/provider_research_valuation_rights.json](../../config/provider_research_valuation_rights.json)
* [docs/ACTIVE_STATE.md](../../docs/ACTIVE_STATE.md)
* [docs/AUTHORITY.md](../../docs/AUTHORITY.md)
* [docs/CAPABILITIES.md](../../docs/CAPABILITIES.md)
* [docs/current_state_relative_valuation_contract.md](../../docs/current_state_relative_valuation_contract.md)
* [docs/internal/D3_PROVIDER_RESEARCH_VALUATION_20261129.md](../../docs/internal/D3_PROVIDER_RESEARCH_VALUATION_20261129.md)
* [stocklookup_core/decision/integrated_investment_decision_product.py](../../stocklookup_core/decision/integrated_investment_decision_product.py)
* [stocklookup_core/decision/investment_decision_workspace_projection.py](../../stocklookup_core/decision/investment_decision_workspace_projection.py)
* [stocklookup_core/valuation/current_research_valuation_context.py](../../stocklookup_core/valuation/current_research_valuation_context.py)
* [stocklookup_core/valuation/market_wide_current_valuation_input_scaleout.py](../../stocklookup_core/valuation/market_wide_current_valuation_input_scaleout.py)
* [stocklookup_core/valuation/provider_research_valuation.py](../../stocklookup_core/valuation/provider_research_valuation.py)
* [tests/test_market_wide_current_valuation_input_scaleout.py](../../tests/test_market_wide_current_valuation_input_scaleout.py)
* [tests/test_provider_research_valuation.py](../../tests/test_provider_research_valuation.py)
* [tools/replay_provider_research_valuation.py](../../tools/replay_provider_research_valuation.py)

Remaining acceptance gates: exact reviewed provider field/use distribution grants; execution of the collected tests in an authorized workspace without weakening its guard; full materialization/projection and capacity validation by HL. The full Daily was not run.

BLOCKED:PROVIDER_DISTRIBUTION_RIGHTS_UNESTABLISHED_AND_ACTIVE_WORKSPACE_TEST_GUARD
