# D3 provider research valuation - 2026-11-29

Task: `HL-20261129-CODEX-D3-RIGHTS-ACTIVATION`. Resumed from committed WIP after governance rebaseline `7590ca72`; edit-only DEV work. No commit, remote Git, branch switch, agent delegation, Daily launch, production/runtime write, deployment or publication occurred.

## Grants and evidence access

The Owner D3 approval and the standing HL contract were read. Main already supplies the three-tier rule in AUTHORITY.md; this change adds only one compact implementation paragraph there. The explicit HL D5 decision supplied with this task is encoded in the [rights registry](../../config/provider_research_valuation_rights.json).

| Source | LOCAL / PRIVATE_AI_HANDOFF / PRIVATE_CONSUMER | PUBLIC_DASHBOARD | Verification |
|---|---|---|---|
| VCI / Vietcap via vnstock | ALLOWED derived personal research | STATUS_ONLY | HL_REVIEWED_PERSONAL_RESEARCH_USE |
| KBS via vnstock | ALLOWED derived personal research | STATUS_ONLY | UNVERIFIED_CONSERVATIVE_PERSONAL_USE |
| Vietstock | DENY | DENY | HL_REVIEWED_PROHIBITED; valuation_use=CLOSED |

Every grant records the provider/source, canonical input fields, review decision, target surfaces, retrieval date **2026-11-29** and the supplied `DATA_RIGHTS_REVIEW_20261129.md` reference. Private methods retain attribution **Data via vnstock (personal/research licence)**. The private grants are not bulk raw redistribution licences. No price-input public grant is recorded.

**Unresolved evidence access:** reading the task-cited review file returned sandbox **Access denied**. Its quotes, URLs and underlying terms were not independently read or verified, and none are invented here. The registry transparently retains `executor_review_access=ACCESS_DENIED_PENDING_HL_VERIFICATION` on VCI/KBS grants. Implementation follows the explicit HL decision; independent review acceptance remains blocked. No alternate access route or security change was attempted.

## Method and output boundary

The existing valuation owner applies a field-scoped provider fallback after official/D2 methods. It never replaces usable official/D2 or nonmeaningful earnings results. Required gates cover provider/hash/fact identity, statement scope, currency/scale, reporting duration, observation time, freshness, compatible operands, sector applicability and share/market-cap basis. Missing scope or units are not inferred. Annual/TTM require their actual duration; reported interim context is not annualized. EBITDA needs operating profit plus D&A; debt cannot be inferred from liabilities. ROE/ROA use labelled ending balances; EPS/BVPS use labelled current shares.

Private methods carry PROVIDER_RESEARCH, provider, period, freshness, basis, units, scope, share caveats, fact refs, rights grant IDs, verification and attribution. The Integrated Decision summary now retains all requested methods, including legacy current-research P/B, so private Consumer/AI transport does not reduce them to bare multiples. Synthetic surface tests cover numeric retention and target-surface denial. No provider body is copied.

Public filtering is applied at workspace construction, public read-model splitting, cockpit construction and publisher boundaries. The publisher also reprojects copied JSON/CSV/JS and screener fallback rows; free-text AI reports without field-level distribution proof become status-only. Legacy P/B, scalar aliases, nested operands, peer statistics and formatted numeric summaries are withheld. Static metric labels, availability/check states, counts and freshness survive. Official/D2 price-dependent results also require an exact source-linked public price grant; absent proof yields explicit price/legacy-valuation-rights reasons. Original private source objects and retained bytes are preserved.

This work prepares future publication; it does **not** alter numbers already deployed on the public site. The HL must release/publish the filtered projections through the existing guarded workflow. Vnstock acquisition/runtime remains retired; Vietstock closed evidence is not joined. VALUE, authoritative ranking, PIT/backtests and execution authority are unchanged.

## Offline 2026-11-27 replay

The runner [tools/replay_provider_research_valuation.py](../../tools/replay_provider_research_valuation.py) applies only the D3 tail to the exact retained evaluated baseline. The local result is `.stocklookup/scratch/d3-provider-valuation/rights-replay.json`. This is **not** a full Daily, D4 activation replay, new source qualification or historical/PIT result.

Evaluated denominator **1,683**; raw denominator **1,507**; **176** evaluated-only names receive no fabricated raw input. All four input byte hashes match before/after; raw/evaluated content identities, their exact source binding, the semantic artifact identity and the 261,360-row decompressed facts payload binding/count pass. No usable official/D2 baseline method changes. **2,323** existing blocked methods replace obsolete blanket bans with actual field-level failures.

**No numeric coverage gain is observed.** The rights gate opens for VCI/KBS but retained statement scope/monetary basis and required-field gaps still block the new calculations. The existing 691 current-research P/B numbers remain available privately.

| Metric | Before usable / research / blocked / N/A | After usable / research / blocked / N/A | Public status-only | Numeric values withheld |
|---|---:|---:|---:|---:|
| market_cap | 0 / 818 / 865 / 0 | 0 / 818 / 865 / 0 | 1,683 | 818 |
| P/E | 0 / 0 / 1,683 / 0 | 0 / 0 / 1,683 / 0 | 1,683 | 0 |
| P/E_TTM | 0 / 0 / 1,669 / 14 | 0 / 0 / 1,669 / 14 | 1,683 | 0 |
| P/B | 0 / 6 / 1,663 / 14 | 0 / 6 / 1,663 / 14 | 1,683 | 6 |
| P/B_CURRENT_RESEARCH | 0 / 691 / 978 / 14 | 0 / 691 / 978 / 14 | 1,683 | 691 |
| P/S | 0 / 6 / 1,594 / 83 | 0 / 6 / 1,594 / 83 | 1,683 | 6 |
| P/S_TTM | 0 / 0 / 1,600 / 83 | 0 / 0 / 1,600 / 83 | 1,683 | 0 |
| EPS | 0 / 0 / 1,683 / 0 | 0 / 0 / 1,683 / 0 | 1,683 | 0 |
| BVPS | 0 / 0 / 1,683 / 0 | 0 / 0 / 1,683 / 0 | 1,683 | 0 |
| EBITDA | 0 / 0 / 1,683 / 0 | 0 / 0 / 1,600 / 83 | 1,683 | 0 |
| EV | 0 / 0 / 1,683 / 0 | 0 / 0 / 1,600 / 83 | 1,683 | 0 |
| EV/EBITDA | 0 / 0 / 1,600 / 83 | 0 / 0 / 1,600 / 83 | 1,683 | 0 |
| EV/Sales | 0 / 6 / 1,594 / 83 | 0 / 6 / 1,594 / 83 | 1,683 | 6 |
| earnings_yield | 0 / 0 / 1,683 / 0 | 0 / 0 / 1,683 / 0 | 1,683 | 0 |
| ROE | 0 / 0 / 1,683 / 0 | 0 / 0 / 1,683 / 0 | 1,683 | 0 |
| ROA | 0 / 0 / 1,683 / 0 | 0 / 0 / 1,683 / 0 | 1,683 | 0 |

Usable means READY; research means RESEARCH_USABLE. Public status-only counts include already blocked/N/A methods: they are availability records, not additional formerly usable values. There are **zero displayed numeric method values** in this replay public view. Blocked reason counts below overlap within each metric; they must not be summed as disjoint ticker counts.

### Exact blocked reasons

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
| P/E | `PROVIDER_FIELD_NOT_AVAILABLE:attributable_net_income/net_income_attributable_to_parent/net_income_parent/net_profit_parent/profit_after_tax_parent` | 0 | 3 |
| P/E | `PROVIDER_MONETARY_BASIS_UNRESOLVED` | 0 | 281 |
| P/E | `PROVIDER_RESEARCH_NOT_AUTHORIZED_FOR_ABSOLUTE_VALUATION_INPUTS` | 500 | 0 |
| P/E | `PROVIDER_STATEMENT_SCOPE_UNRESOLVED` | 0 | 244 |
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
| P/B | `PROVIDER_FIELD_NOT_AVAILABLE:shareholders_equity/total_equity` | 0 | 6 |
| P/B | `PROVIDER_MONETARY_BASIS_UNRESOLVED` | 0 | 288 |
| P/B | `PROVIDER_RESEARCH_NOT_AUTHORIZED_FOR_ABSOLUTE_VALUATION_INPUTS` | 500 | 0 |
| P/B | `PROVIDER_STATEMENT_SCOPE_UNRESOLVED` | 0 | 238 |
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
| P/S | `PROVIDER_FIELD_NOT_AVAILABLE:revenue` | 0 | 6 |
| P/S | `PROVIDER_MONETARY_BASIS_UNRESOLVED` | 0 | 278 |
| P/S | `PROVIDER_RESEARCH_NOT_AUTHORIZED_FOR_ABSOLUTE_VALUATION_INPUTS` | 441 | 0 |
| P/S | `PROVIDER_STATEMENT_SCOPE_UNRESOLVED` | 0 | 183 |
| P/S | `STALE_SHARE_FAIL_CLOSED_CORPORATE_ACTION_OR_UNVERIFIABLE_FRESHNESS` | 50 | 50 |
| P/S | `VALUATION_INPUT_BLOCKED` | 176 | 176 |
| P/S | `contradicted_by_official_exchange_share_observation` | 37 | 37 |
| P/S | `invalidated_by_share_changing_event_after_observation` | 13 | 13 |
| P/S_TTM | `TTM_INPUT_UNAVAILABLE` | 1,600 | 1,600 |
| EPS | `ENTITY_CLASS_UNRESOLVED` | 0 | 214 |
| EPS | `NOT_MATERIALIZED` | 1,683 | 0 |
| EPS | `PROVIDER_FIELD_NOT_AVAILABLE:attributable_net_income/net_income_attributable_to_parent/net_income_parent/net_profit_parent/profit_after_tax_parent` | 0 | 37 |
| EPS | `PROVIDER_FIELD_SEMANTIC_BLOCKED` | 0 | 40 |
| EPS | `PROVIDER_MONETARY_BASIS_UNRESOLVED` | 0 | 490 |
| EPS | `PROVIDER_SHARE_BASIS_UNAVAILABLE` | 0 | 285 |
| EPS | `PROVIDER_STATEMENT_SCOPE_UNRESOLVED` | 0 | 955 |
| BVPS | `ENTITY_CLASS_UNRESOLVED` | 0 | 214 |
| BVPS | `NOT_MATERIALIZED` | 1,683 | 0 |
| BVPS | `PROVIDER_FIELD_NOT_AVAILABLE:shareholders_equity/total_equity` | 0 | 110 |
| BVPS | `PROVIDER_MONETARY_BASIS_UNRESOLVED` | 0 | 509 |
| BVPS | `PROVIDER_SHARE_BASIS_UNAVAILABLE` | 0 | 285 |
| BVPS | `PROVIDER_STATEMENT_SCOPE_UNRESOLVED` | 0 | 912 |
| EBITDA | `ENTITY_CLASS_UNRESOLVED` | 0 | 214 |
| EBITDA | `NOT_MATERIALIZED` | 1,683 | 0 |
| EBITDA | `PROVIDER_FIELD_NOT_AVAILABLE:depreciation_and_amortization` | 0 | 1,058 |
| EBITDA | `PROVIDER_FIELD_NOT_AVAILABLE:operating_profit` | 0 | 1,386 |
| EBITDA | `PROVIDER_FIELD_SEMANTIC_BLOCKED` | 0 | 12 |
| EBITDA | `PROVIDER_MONETARY_BASIS_UNRESOLVED` | 0 | 54 |
| EBITDA | `PROVIDER_STATEMENT_SCOPE_UNRESOLVED` | 0 | 277 |
| EV | `ENTITY_CLASS_UNRESOLVED` | 0 | 214 |
| EV | `MARKET_CAP_MONETARY_BASIS_UNAVAILABLE` | 0 | 837 |
| EV | `NOT_MATERIALIZED` | 1,683 | 0 |
| EV | `PROVIDER_DERIVED_RESEARCH_DISTRIBUTION_RIGHTS_NOT_ESTABLISHED` | 0 | 1,276 |
| EV | `PROVIDER_FIELD_NOT_AVAILABLE:cash_and_cash_equivalents` | 0 | 110 |
| EV | `PROVIDER_FIELD_NOT_AVAILABLE:total_interest_bearing_debt` | 0 | 110 |
| EV | `PROVIDER_MONETARY_BASIS_UNRESOLVED` | 0 | 499 |
| EV | `PROVIDER_STATEMENT_SCOPE_UNRESOLVED` | 0 | 839 |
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
| EV/EBITDA | `PROVIDER_FIELD_SEMANTIC_BLOCKED` | 0 | 2 |
| EV/EBITDA | `PROVIDER_MONETARY_BASIS_UNRESOLVED` | 0 | 285 |
| EV/EBITDA | `PROVIDER_RESEARCH_NOT_AUTHORIZED_FOR_ABSOLUTE_VALUATION_INPUTS` | 441 | 0 |
| EV/EBITDA | `PROVIDER_STATEMENT_SCOPE_UNRESOLVED` | 0 | 182 |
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
| EV/Sales | `PROVIDER_DERIVED_RESEARCH_DISTRIBUTION_RIGHTS_NOT_ESTABLISHED` | 0 | 435 |
| EV/Sales | `PROVIDER_FIELD_NOT_AVAILABLE:cash_and_cash_equivalents` | 0 | 6 |
| EV/Sales | `PROVIDER_FIELD_NOT_AVAILABLE:revenue` | 0 | 6 |
| EV/Sales | `PROVIDER_FIELD_NOT_AVAILABLE:total_interest_bearing_debt` | 0 | 6 |
| EV/Sales | `PROVIDER_MONETARY_BASIS_UNRESOLVED` | 0 | 285 |
| EV/Sales | `PROVIDER_RESEARCH_NOT_AUTHORIZED_FOR_ABSOLUTE_VALUATION_INPUTS` | 441 | 0 |
| EV/Sales | `PROVIDER_STATEMENT_SCOPE_UNRESOLVED` | 0 | 197 |
| EV/Sales | `STALE_SHARE_FAIL_CLOSED_CORPORATE_ACTION_OR_UNVERIFIABLE_FRESHNESS` | 50 | 50 |
| EV/Sales | `VALUATION_INPUT_BLOCKED` | 176 | 176 |
| EV/Sales | `contradicted_by_official_exchange_share_observation` | 37 | 37 |
| EV/Sales | `invalidated_by_share_changing_event_after_observation` | 13 | 13 |
| earnings_yield | `ENTITY_CLASS_UNRESOLVED` | 0 | 214 |
| earnings_yield | `MARKET_CAP_MONETARY_BASIS_UNAVAILABLE` | 0 | 865 |
| earnings_yield | `NOT_MATERIALIZED` | 1,683 | 0 |
| earnings_yield | `PROVIDER_FIELD_NOT_AVAILABLE:attributable_net_income/net_income_attributable_to_parent/net_income_parent/net_profit_parent/profit_after_tax_parent` | 0 | 37 |
| earnings_yield | `PROVIDER_FIELD_SEMANTIC_BLOCKED` | 0 | 40 |
| earnings_yield | `PROVIDER_MONETARY_BASIS_UNRESOLVED` | 0 | 490 |
| earnings_yield | `PROVIDER_STATEMENT_SCOPE_UNRESOLVED` | 0 | 955 |
| ROE | `ENTITY_CLASS_UNRESOLVED` | 0 | 214 |
| ROE | `NOT_MATERIALIZED` | 1,683 | 0 |
| ROE | `PROVIDER_FIELD_NOT_AVAILABLE:attributable_net_income/net_income_attributable_to_parent/net_income_parent/net_profit_parent/profit_after_tax_parent` | 0 | 37 |
| ROE | `PROVIDER_FIELD_NOT_AVAILABLE:shareholders_equity/total_equity` | 0 | 110 |
| ROE | `PROVIDER_FIELD_SEMANTIC_BLOCKED` | 0 | 40 |
| ROE | `PROVIDER_MONETARY_BASIS_UNRESOLVED` | 0 | 509 |
| ROE | `PROVIDER_STATEMENT_SCOPE_UNRESOLVED` | 0 | 1,040 |
| ROA | `ENTITY_CLASS_UNRESOLVED` | 0 | 214 |
| ROA | `NOT_MATERIALIZED` | 1,683 | 0 |
| ROA | `PROVIDER_FIELD_NOT_AVAILABLE:attributable_net_income/net_income_attributable_to_parent/net_income_parent/net_profit_parent/profit_after_tax_parent` | 0 | 37 |
| ROA | `PROVIDER_FIELD_NOT_AVAILABLE:total_assets` | 0 | 110 |
| ROA | `PROVIDER_FIELD_SEMANTIC_BLOCKED` | 0 | 40 |
| ROA | `PROVIDER_MONETARY_BASIS_UNRESOLVED` | 0 | 509 |
| ROA | `PROVIDER_STATEMENT_SCOPE_UNRESOLVED` | 0 | 1,040 |

### Cohort values

Each cell is **before -> after** on the private surface; B = blocked. Monetary values are VND; ratios are unannualized unless their stated method/period qualifies otherwise. The legacy P/B, P/S and EV/Sales use FY2024 denominators; P/B_CURRENT_RESEARCH is separate. Every numeric cell below becomes **STATUS_ONLY / value=null** publicly; blocked/N/A states remain visible.

| Metric | HPG | SSI | PAN | POW | EVF |
|---|---:|---:|---:|---:|---:|
| market_cap | 1.68014993948e+14 -> 1.68014993948e+14 | B -> B | 3.7726311483e+12 -> 3.7726311483e+12 | 4.04955630816e+13 -> 4.04955630816e+13 | 8.0239692111e+12 -> 8.0239692111e+12 |
| P/E | B -> B | B -> B | B -> B | B -> B | B -> B |
| P/E_TTM | B -> B | B -> B | B -> B | B -> B | N/A -> N/A |
| P/B | 1.46549253601 -> 1.46549253601 | B -> B | 0.425831279431 -> 0.425831279431 | 1.16767075303 -> 1.16767075303 | N/A -> N/A |
| P/B_CURRENT_RESEARCH | 1.20198053907 -> 1.20198053907 | B -> B | 0.391602679172 -> 0.391602679172 | 0.980631627088 -> 0.980631627088 | N/A -> N/A |
| P/S | 1.21000222008 -> 1.21000222008 | N/A -> N/A | 0.233142803646 -> 0.233142803646 | 1.33623875754 -> 1.33623875754 | N/A -> N/A |
| P/S_TTM | B -> B | N/A -> N/A | B -> B | B -> B | N/A -> N/A |
| EPS | B -> B | B -> B | B -> B | B -> B | B -> B |
| BVPS | B -> B | B -> B | B -> B | B -> B | B -> B |
| EBITDA | B -> B | B -> N/A | B -> B | B -> B | B -> N/A |
| EV | B -> B | B -> N/A | B -> B | B -> B | B -> N/A |
| EV/EBITDA | B -> B | N/A -> N/A | B -> B | B -> B | N/A -> N/A |
| EV/Sales | 1.75787893964 -> 1.75787893964 | N/A -> N/A | 0.773311065669 -> 0.773311065669 | 1.70234410324 -> 1.70234410324 | N/A -> N/A |
| earnings_yield | B -> B | B -> B | B -> B | B -> B | B -> B |
| ROE | B -> B | B -> B | B -> B | B -> B | B -> B |
| ROA | B -> B | B -> B | B -> B | B -> B | B -> B |

### Input digests

| Retained-root relative path | SHA-256 |
|---|---|
| `operations-review/market-wide-current-valuation-v1-20261127-session20261127/market_wide_current_valuation_artifact.json` | `26714e51e69abcdf1a460ce0e6906de53af37db077f9286f3f6acebf7ca0f2a8` |
| `operations-review/financial-analysis-product-v2-20261127/current_research_valuation_context_artifact.json` | `dcbc49c55319463d2364a9017542739b4d42cb382cdfe83c337891ab9ae99b16` |
| `operations-review/market-wide-structured-financial-period-semantics-v1-20260905/structured_financial_period_semantics_artifact.json` | `8da0ceb342635cbc3836915c1898bec912a41212b87e08626fda5d55bfa7a178` |
| `operations-review/market-wide-structured-financial-period-semantics-v1-20260905/structured_financial_period_semantics_facts.jsonl.gz` | `47a4e6d11df339267ba9d4107b34efc1c4c1f563f5fd08e8a2edda23cc5c2e5f` |

## Capacity compatibility chain

The corrective `d3_provider_rights_corrective` follows `governance_rebaseline_corrective`, with exact base `7590ca725c4e515991f8b5610732124cc5553673`. It covers **9 changed pinned files and 3 added files**. Peel helpers restore prior pins and remove only the new entries; historical successor lists include D3. The [source transition](../../tests/fixtures/d3_provider_rights_source_transition_v1.json) records eight exact Git source archives; its verifier peels only the bounded D3 successor before older transitions and verifies the active E4 chain. Authored tests reject modified archives, live bytes and scope. The authored exact-chain test checks predecessor bytes, LF/CRLF restoration, complete path coverage, source hashes, unchanged selectors, exact archived E4 predecessor and current E4 identity.

Static verification confirms all **1,323** live capacity source pins match and literal peeling recovers the exact governance receipt under LF and CRLF. Historical measurements, source-member order, IID bounds, physical/commit thresholds, financial registry selectors and guards remain unchanged. Historical source archives preserve the old E4 identity; the active E4 digest advances through an exact new source transition, without historical receipt adoption. This is **compatibility only**, with new_capacity_measurement=false, whole_daily_requalification=false and release_authority=NOT_GRANTED.

| Capacity source | Prior LF SHA-256 | Active LF SHA-256 |
|---|---|---|
| `ai_research_session_delivery.py` | `b8e5ccefa798898bb73c44103cf5fad315c5d72998bb359d309833b0023b8817` | `a79c87a96c77f88a0c16ecba117d095c4e11ca0fbd00f209bf10e5c7c29e8589` |
| `canonical_daily_financial_v2_materialization.py` | `c458021284f7e106cfab56e685d4120537e26f9239eaea2b4109399bc2567835` | `71b8768edbaceb55bea21925830daeb9fae2a4b65190209e311c51d9d38331c2` |
| `config/provider_research_valuation_rights.json` | `ADDED` | `5242980c914d9e88e035faca47effeabed08a89102cbd7631a3e71f93648b113` |
| `publish_dashboard.py` | `2ec29568fbaffc08aa059735bfb4917da71110d12e8b3e83617dccf1bab9af78` | `ff4b08ca2a77584ac6a0ecf0eb7f44b719f180be50067956ff1e08320a7efb9a` |
| `stocklookup_core/decision/integrated_investment_decision_product.py` | `896f5d11874d7061765ff7030379949e9a26eddfadc54b1e6c31325a62f7035c` | `27ef14776ed32fb89510397effef49ddee0b7cbf3ec5d3c4b4e99bb4d930cc4f` |
| `stocklookup_core/decision/investment_decision_workspace_projection.py` | `95c27b00b90aad8cedd0f2fb2808d0217297890082ecf24dccc8074afea73379` | `faa9fc042a2095c8dc235a0f3dbf301db2b9bc00afdfc96054e21903f816788f` |
| `stocklookup_core/decision/workspace_public_read_model.py` | `53fbb6e150ec9681379d2eded462b0c5c67e71d19a07986257ea3e728f5b8075` | `38b4ccfb16080c3f6e2bd6996461a5853a15b963a7083c51861571d2e4c88d70` |
| `stocklookup_core/valuation/current_research_valuation_context.py` | `e143849fdcad561f80cf65d6f7da23ed1fd334f0bf0e966fa57c1edb7d092c57` | `8c33551f6a2560616f470084521060e2e1187ac25c3eeeea5ec2373ecc268411` |
| `stocklookup_core/valuation/market_wide_current_valuation_input_scaleout.py` | `9b3c3ec415d58c6ab8e5d84b57cc44ff71d1d503fcf7602de6eae01be7c5e4dc` | `8933c04b1c39cd8dea3d62b2dc9f5ed7b775755d41e7af2a6986c9af285d371c` |
| `stocklookup_core/valuation/provider_research_valuation.py` | `ADDED` | `55a7d359d140fc5648570ffecdd6aa4ed4a8b63a794fdcc0041a9859061fa041` |
| `tools/replay_provider_research_valuation.py` | `ADDED` | `2c12bd112ec84ab445aff2aca35209f0e5b930a18d0ccc7f52e25a6d95d59256` |
| `tools/verify_retention_reader_transition.py` | `12383b7ef37494aa588abc3f4cc4fdf2a3a070b69f7c0abea5d0ba3acb59defc` | `3e282f9b75a605881ad342f3c6cfc58245066f348db1853253758c064ce74e85` |

Capacity receipt LF SHA-256: `a8910b6a1b403c0369ee59c75e952e8aea447774327e4c4e2616d985d9f3e978`.
Active E4 v2 code digest: `4e7498e667d9d078e03697c93a7d0b95ea622419924ea300b5d293e97817adf8`.

Additional LF-normalized digests:

| Artifact | SHA-256 |
|---|---|
| `config/provider_research_valuation_rights.json` | `5242980c914d9e88e035faca47effeabed08a89102cbd7631a3e71f93648b113` |
| `tests/fixtures/d3_provider_rights_source_transition_v1.json` | `1da23e06b0564371bee734c93cf2ac130dcbdd6413379935ca766f33088a33c5` |
| Scratch replay JSON (exact bytes) | `73854bd9709851e5114d25e7b24df86ad533f3b7ee13744171be265b59ca954d` |

## Validation and remaining acceptance

- The designated acquisition venv interpreter was used for pytest/replay. Affected pytest invocation was refused during collection by tools/run_owner_daily.py: `ACTIVE_WORKSPACE_REFUSED:checkout is not the active production writer`. No test bodies executed; no fixture, guard or workspace registration was altered.
- Collection-only succeeds for **379 tests** across provider valuation, valuation owner, input scaleout, P3F, workspace, read model, AI delivery, publisher, active-doc guards and historical source transitions. Collection is not a passing test run. The host-preflight test module remains collection-blocked by its protected import.
- Python AST/JSON checks, complete source-pin comparison, literal capacity restoration, source archive checks and active/historical E4 chain attestations, retained replay identities/bindings and git diff --check pass. Static active-set byte budget is **87,296 / 102,400 bytes**. The final AST/JSON check covers 23 Python and three JSON files. Executable surface and end-to-end projection tests still need the HL-authorized test environment.
- Native roadmap check against the designated coordinator: ON_TRACK, Git VERIFIED, revision 410; host lane observations SKIPPED_NON_COORDINATOR_CLONE, not live lane admission. This DEV task creates no native milestone or admission.

Added evaluated method-map bytes: **4,151,003 total**, **3,635 max/ticker**, **2466.43 mean/ticker**. This excludes the complete IID/private delivery/public projection process footprint and is not a capacity qualification.

Independent acceptance remains blocked by the inaccessible cited rights review and the production-writer test guard. The explicit HL grants are encoded without claiming their underlying quotes/URLs were independently reviewed. No new licence or rights proof is fabricated.

BLOCKED:RIGHTS_REVIEW_ACCESS_DENIED_AND_ACTIVE_WORKSPACE_TEST_GUARD

## PR 308 CI corrective — HL-20261129-CODEX-D3-CI-FIX

The following edit-only corrective addresses the 14 failures in CI run
46227361775 (10 focused, four extended). Locations below are the original CI
locations, before this corrective added test lines. This section supersedes the
active source hashes above; it does not change rights, release state, capacity
measurements or the earlier task's acceptance evidence.

| Failure | Classification, cause and fix |
|---|---|
| `test_macro_canonical_daily_consumer.py::test_real_daily_to_packet_handoff_and_cockpit[False]` and `[True]`; `daily_producer_pipeline.py:403`, `canonical_daily_operation.py:1247` | Product regression: public projection treated the manifest's `valuation` identity reference as a valuation body. `provider_research_valuation.project_surface` now preserves only exact identity-reference metadata shapes in lineage maps. Numeric bodies under those keys still undergo redaction. Daily's existing identity/session/product/hash checks are unchanged. Added a cockpit-to-private-delivery lineage parity regression test. |
| `test_current_research_valuation_context.py:154` | Product regression: the materializer supplies an empty provider-row list, which added blocked D3 methods and changed legacy output bytes/identity even with no provider input. The valuation owner skips D3 application for empty or omitted rows. Existing pre-B byte equality remains unchanged; the D3 empty-input test now asserts whole-record equality. |
| `test_ai_research_session_delivery.py:414`, sessions 2026-10-13, 2026-10-14 and 2026-10-15 | Intended public change: this loop incorrectly required private numbers in the public cockpit. Private primary/owner-focus/companion values and accounting epoch assertions remain. Public checks now require withheld values, exact status-only reason/surface, preserved accounting labels/limitations and no target/fair-value/probability fields. |
| `test_current_research_book_value_valuation.py:100` | Intended D3 isolation: provider P/B remains usable for absolute research, but cannot supply peer ranking. Require NOT_COMPARABLE, the exact isolation reason, zero peers and absent percentile/median, including after changing a compatibility class. |
| `test_financial_v2_analysis_input_integrity.py:331` | Intended D3 isolation: parameterize synthetic tier variants to assert provider isolation while retaining the original independent unknown-statement-scope safety assertions for the qualified-official variant. No source authority is promoted. |
| `test_integrated_opportunity_comparison.py:118` | Intended public change: the public workspace embeds a redacted comparison rather than private numeric evidence. Assert that public projection exactly, retain the private Action Center equality, and require unchanged source-artifact references. |
| `test_investment_decision_workspace_projection.py:211` | Intended public change: method availability survives; the public legacy numeric multiple is withheld without public rights. Assert the exact distribution fields and that the upstream private multiple remains 10.0. |
| `test_investment_decision_workspace_projection.py:405` | Intended additive fields: assert the precise public distribution metadata shape only for affected numeric slots; preserve the compact shape for other slots. Also close the adjacent `ps_ttm` public alias omission and cover it in the provider alias test. |
| `test_owner_daily_host_preflight.py:738` | Historical expectation: compare the older materializer pin to its exact pre-D3 source bytes rather than today's D3 source. The separate D3 exact-chain test still binds the current file to its active pin. |
| `test_owner_daily_host_preflight.py:2293` | Test helper regression: the newest D3 predecessor was chosen before earlier migration/B transitions, reconstructing history with too-new AI/valuation pins. Consult D3 after those earlier successors. Full historical receipt equality remains required. |
| `test_owner_daily_host_preflight.py:2773` | Historical expectation: remove exactly D3's declared added paths before comparing the older D2 path set. Require those additions to exist; retain missing-path, registry and current D3 path-set checks. |

Changed implementation files are
`stocklookup_core/valuation/provider_research_valuation.py` and
`stocklookup_core/valuation/current_research_valuation_context.py`.
Changed tests are the seven `tests/test_*.py` files named above, including
`tests/test_provider_research_valuation.py`. The capacity receipt and D3 transition
fixture carry the new active source pins. No threshold, guard, registry selector,
private rights grant, VALUE/PIT eligibility or Daily launcher was changed.

### Corrective verification

- The designated interpreter attempted pytest on the macro Daily consumer,
  financial input integrity and provider valuation modules. All 92 collected
  cases stopped at setup with
  `ACTIVE_WORKSPACE_REFUSED:checkout is not the active production writer` from
  the existing autouse fixture's import of `tools/run_owner_daily.py`. This is
  **not a test pass**. No guard, HOME, workspace binding or production setting
  was changed, and the refused test run was not retried through a workaround.
- Independent pure offline checks passed for the actual cockpit builder's
  input/output lineage preservation and source immutability, public numeric
  withholding (including `ps_ttm`), malformed numeric identity-body withholding,
  projection idempotence, and whole-record empty-provider-input equality.
- AST/JSON checks and `git diff --check` passed. All **1,323** capacity pins and
  the exact source-path set match. The pre-D3 receipt restores byte-for-byte
  under LF and CRLF; every historical measurement/member byte is preserved.
  All eight D3 source archives match the recorded Git base, and active source
  transitions and the active E4 digest validate. No new capacity measurement
  or executable focused/extended suite pass is claimed.
- The HL must rerun the affected suites/CI in an authorized test environment.
  No Owner Daily, production/runtime write, commit, push or deployment occurred.

| Updated pinned artifact | Active LF SHA-256 |
|---|---|
| `stocklookup_core/valuation/current_research_valuation_context.py` | `a6364bfab101125353656025064254a6337a958f7085c1cbd5e8c1ce817ca682` |
| `stocklookup_core/valuation/provider_research_valuation.py` | `e3c0c64e4758ce253326dd4e0b6ae4e9383bf5722dded1ad494d406ce88a6e5d` |
| `config/owner_daily_capacity_qualification.json` | `3f4984f9d052c2e28c694a61a1199751f7356837f46ab9fdfedfaa52f1e26c32` |
| `tests/fixtures/d3_provider_rights_source_transition_v1.json` | `6d9bf8801fe3f70f3128a46eb8752c7fccf3a848edaadd3a987b387965af68d1` |

The active E4 v2 digest remains
`4e7498e667d9d078e03697c93a7d0b95ea622419924ea300b5d293e97817adf8`.

READY_FOR_COMMIT (edit-only corrective; executable CI rerun remains required).
