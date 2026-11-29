# Private valuation TTM and EPS follow-up - 2026-11-29

Task `HL-20261129-CODEX-PE-TTM-r2`, resumed from the partial edit under Head Leader delegation. The deterministic implementation is complete in DEV. **Retained-input P/E/TTM and both EPS TTM variants remain 0/1,683.** Existing private research P/B **327**, BVPS **415** and EV **333** are preserved. Missing evidence is not imputed.

Edit-only: no Git writes, branch changes, agents, other agent CLIs, Daily launch, Production/runtime writes, deployment or credential access. The prior PE-TTM-r2 task left the capacity receipt and preflight test untouched; the release-readiness follow-up below supplies their exact successor chain. The HL reports D3 live at Production `db406cd3`; that supplied release state was not independently rechecked here. This report measures the frozen 27/11 inputs, not a post-activation Daily.

## Implemented calculation and boundaries

- TTM parent profit is the sum of the four most recent consecutive **standalone calendar quarters**, with the same provider, canonical parent line, statement scope and monetary basis. A quarter label alone proves neither dates nor duration. Latest-quarter freshness is explicitly **session quarter index minus latest source quarter index <= 4**; the earlier three operands may be older. No partial period is annualized.
- Every successful TTM metric carries `PROVIDER_RESEARCH`, `PROVIDER_TTM_SUM_OF_4_STANDALONE_QUARTERS`, the quarters used, acquisition vintages, source fact references, private rights and every D3 limitation. Later blocked/conflicted parent vintages remain visible through both the canonical materializer and replay. Latest retained acquisition vintage wins; unresolved/equal-vintage conflict blocks. Acquisition vintage is not provider publication time or historical PIT.
- YTD subtraction requires explicit cumulative-YTD state, dated same-year identity, semantic evidence and the exact same payload/scope/monetary/parent identity. Qn subtracts preceding YTD; Q1 is already standalone. A window beginning after Q1 requires its preceding operand. Period length, fiscal-year changes, merger/demerger and corporate-action conflict flags are checked; total parent earnings do not require a per-share back-adjustment. Current-share EPS retains the existing share/CA eligibility veto.
- Banks, securities firms and finance companies require their own mapped parent lines, including retained bank spelling variants. Unmapped forms return `PROVIDER_SECTOR_PARENT_PROFIT_LINE_UNMAPPED:<entity>`. The 14 old generic unimplemented sector P/E TTM N/A outcomes become input-blocked; qualified official/D2 results and industrial-sector N/A remain preserved.
- `P/E_TTM` is current market cap / parent TTM and explicitly implies `EPS_TTM_PROXY_CURRENT_SHARES`. `earnings_yield_TTM` is parent TTM / market cap. `ROE_TTM` and `ROA_TTM` use proven compatible **ending** equity/assets and retain proxy formulas.
- `EPS_TTM_PROXY_CURRENT_SHARES` is labelled **earnings per current share proxy**, uses eligible current/lagged provider shares, and includes their basis and observation date. `EPS_TTM_WEIGHTED_AVG` is distinct: four explicit standalone-quarter weighted-average basic share facts in shares, compatible adjustment basis and reconciled basic earnings are required. The calendar-day weighted mean supplies the denominator. Current shares and YTD share averages cannot substitute. Upstream qualified official/D2 EPS wins; this fallback does not create official facts.
- Legacy `EPS`, yield, ROE and ROA retain reported-period formulas. No ambiguous `EPS_TTM` alias is emitted. Private cockpit/integrated summaries carry the new metadata; public projection withholds values, operands and numeric aliases. Blocked fallback methods always have a status, including empty-provider materialization.

## Flow monetary basis: why 281 cannot be resolved

The original D3 headline diagnosis counted **281** monetary-blocked tickers. The saved PE-unblock baseline already broadened diagnostics to the unavailable/raw cohorts: its P/E monetary reason is **490**, unchanged at **490** here. The new four-quarter P/E TTM operand check reports **479**; these are different method populations, not 281 newly resolved facts.

The immutable accepted verdict is `provider_financial_monetary_basis_verdict/v1:d6bc37cab1c835d5d34dd2c4e6321d01994eca2601131de61473fa22fbc6492c`, qualified only for **VCI:balance_sheet**. Its 16 retained provider anchors still match, including all 13 accepted exact/display-rounded agreements. The existing bridge and 9,864 exact debt-component lineage repairs remain in place. No flow shape is promoted.

The [two-leg semantic-basis contract](../provider_financial_semantic_basis_qualification.md) requires provider schema/library evidence **and** zero-disagreement same-period official reconciliation across at least two issuers and a fivefold magnitude spread. KBS flow library/request scaling evidence alone does not meet the second leg. VCI income/cash-flow does not have the accepted balance-sheet shape proof. Retained official annual flow anchors cannot be aliased to Q4 flows, and the supplied semantic payload has no provider annual/TTM parent observations or raw annual DataFrames to bridge that gap. Many quarter parent rows also lack period starts, have unknown duration/scope or a conflicted Q4. A matching magnitude or existing balance-sheet VND contract cannot establish a flow unit.

The bounded full semantic-payload inspection found **zero canonical weighted-average share facts**. This is a statement about retained calculation evidence, not a claim that live providers never expose them. No network acquisition, retired-provider runtime restart, new rights or fabricated scale/date/scope evidence was used.

## Exact replay and determinism

BEFORE is the **after** measurement from `.stocklookup/scratch/pe-unblock/after.json`, not a reconstructed D3 baseline. The runner checks matching source byte hashes, session and raw/evaluated denominators before accepting it. New metrics absent there are shown as not materialized (zero research, 1,683 blocked). Diagnostic-group reconstructed-before fields remain separately labelled and are not used for this table.

```text
<delegated-python> tools/replay_provider_research_valuation.py --evidence-root <read-only-retained-evidence-root> --session 2026-11-27 --unblock --baseline .stocklookup/scratch/pe-unblock/after.json --output .stocklookup/scratch/pe-ttm/final-1.json
# Repeat the identical command with output final-2.json.
```

Both final runs exited successfully. Raw **1,507**, evaluated **1,683**, semantic payload **261,360** records; 176 evaluated-only names receive no fabricated raw inputs. Input hashes/identities/payload binding, official/D2 precedence and public withholding are checked. The two output files are **byte-identical**, 5,220,659 bytes each, SHA-256 **`1af80b697449f302db8e8fa5e3e12718c3dcfcbf47bc331b703ca8eca793bac8`**. No LLM performs the replay.

The exact comparison-baseline SHA-256 is `d168f2b9d948c1a726bdb76af974dee7179014ed10c6fb019cc2092618b3b5e3`. All 21 reported metrics have 1,683 public status-only entries and **zero public numerical values**. The serialized method-map delta versus the reconstructed D3 tail is 3,161,319 total bytes, 6,869 maximum per ticker; this is not a process-memory/capacity qualification.

## Per-metric coverage

Tuples are **READY / research / blocked / N/A**; research is `RESEARCH_USABLE`. No new strict READY values or usable TTM values appear.

| Metric | PE-unblock before | TTM follow-up after |
|---|---:|---:|
| market_cap | 0 / 818 / 865 / 0 | 0 / 818 / 865 / 0 |
| P/E | 0 / 0 / 1,683 / 0 | 0 / 0 / 1,683 / 0 |
| P/E_TTM | 0 / 0 / 1,669 / 14 | 0 / 0 / 1,683 / 0 |
| P/B | 0 / 327 / 1,342 / 14 | 0 / 327 / 1,342 / 14 |
| P/B_CURRENT_RESEARCH | 0 / 691 / 978 / 14 | 0 / 691 / 978 / 14 |
| P/S | 0 / 6 / 1,594 / 83 | 0 / 6 / 1,594 / 83 |
| P/S_TTM | 0 / 0 / 1,600 / 83 | 0 / 0 / 1,600 / 83 |
| EPS | 0 / 0 / 1,683 / 0 | 0 / 0 / 1,683 / 0 |
| EPS_TTM_PROXY_CURRENT_SHARES | 0 / 0 / 1,683 / 0 | 0 / 0 / 1,683 / 0 |
| EPS_TTM_WEIGHTED_AVG | 0 / 0 / 1,683 / 0 | 0 / 0 / 1,683 / 0 |
| BVPS | 0 / 415 / 1,268 / 0 | 0 / 415 / 1,268 / 0 |
| EBITDA | 0 / 0 / 1,600 / 83 | 0 / 0 / 1,600 / 83 |
| EV | 0 / 333 / 1,267 / 83 | 0 / 333 / 1,267 / 83 |
| EV/EBITDA | 0 / 0 / 1,600 / 83 | 0 / 0 / 1,600 / 83 |
| EV/Sales | 0 / 6 / 1,594 / 83 | 0 / 6 / 1,594 / 83 |
| earnings_yield | 0 / 0 / 1,683 / 0 | 0 / 0 / 1,683 / 0 |
| earnings_yield_TTM | 0 / 0 / 1,683 / 0 | 0 / 0 / 1,683 / 0 |
| ROE | 0 / 0 / 1,683 / 0 | 0 / 0 / 1,683 / 0 |
| ROA | 0 / 0 / 1,683 / 0 | 0 / 0 / 1,683 / 0 |
| ROE_TTM | 0 / 0 / 1,683 / 0 | 0 / 0 / 1,683 / 0 |
| ROA_TTM | 0 / 0 / 1,683 / 0 | 0 / 0 / 1,683 / 0 |

## Focus cohort: exact private values

B = `INPUT_BLOCKED`, NA = `NOT_APPLICABLE`, R = `RESEARCH_USABLE`. Values below are raw ratios or VND amounts/per-share values without display rounding. These existing numeric values are unchanged from the saved PE-unblock measurement. All five tickers have **blocked/null** P/E TTM, both EPS TTM variants, TTM yield and TTM ROE/ROA. EVF P/E TTM changes from generic NA to B with specific evidence blockers.

| Ticker | Market cap VND | P/B | P/B current research | BVPS VND | EV VND | P/S | EV/Sales |
|---|---:|---:|---:|---:|---:|---:|---:|
| HPG | 168014993948000.0 | 1.465492536013219 | 1.2019805390663805 | 16556.008482015037 | 247176584601814.0 | 1.2100022200768628 | 1.7578789396442283 |
| SSI | B | B | B | B | NA | NA | NA |
| PAN | 3772631148300.0 | 0.42583127943079707 | 0.39160267917202607 | 38431.81060921375 | 2879701219324.0 | 0.23314280364581863 | 0.7733110656691838 |
| POW | 40495563081600.0 | 1.1676707530272354 | 0.9806316270875948 | 13460.712091453799 | 65583591289457.0 | 1.3362387575399608 | 1.7023441032350934 |
| EVF | 8023969211100.0 | NA | NA | B | NA | NA | NA |

Every new successful numeric method would retain all D3 labels (`CURRENT_RESEARCH_ONLY`, `NOT_OFFICIAL`, `HISTORICAL_PIT_UNKNOWN`, `NOT_FOR_VALUE_STRATEGY`, `NOT_FOR_AUTHORITATIVE_RANKING`, `NOT_FOR_PIT_BACKTEST`). Existing P/B/BVPS use total owners equity with `NCI_NOT_DEDUCTED`, provider research tier, explicit periods and private rights; BVPS retains lagged provider shares. SSI market cap/current-share EPS stays blocked by the existing missing ex-date/share-CA gate. HPG/PAN/POW have retained quarter conflict/gap or flow-semantic/basis failures; EVF retains unknown scope and missing period evidence. No cohort TTM value is inferred from its working balance-sheet valuation.

| Ticker | Exact P/E TTM blocker codes |
|---|---|
| HPG | `PARENT_PROFIT_NOT_QUALIFIED`, `PROVIDER_FIELD_SEMANTIC_BLOCKED`, `PROVIDER_TTM_FOUR_QUALIFIED_STANDALONE_QUARTERS_REQUIRED`, `PROVIDER_TTM_QUARTER_GAP`, `TTM_INPUT_UNAVAILABLE` |
| SSI | `MARKET_CAP_MONETARY_BASIS_UNAVAILABLE`, `PARENT_PROFIT_NOT_QUALIFIED`, `PROVIDER_FIELD_PROVENANCE_OR_VALUE_UNQUALIFIED`, `PROVIDER_MONETARY_BASIS_UNRESOLVED`, `PROVIDER_TTM_FOUR_QUALIFIED_STANDALONE_QUARTERS_REQUIRED`, `PROVIDER_TTM_QUARTER_GAP`, `TTM_INPUT_UNAVAILABLE` |
| PAN | `PARENT_PROFIT_NOT_QUALIFIED`, `PROVIDER_FIELD_PROVENANCE_OR_VALUE_UNQUALIFIED`, `PROVIDER_MONETARY_BASIS_UNRESOLVED`, `PROVIDER_TTM_FOUR_QUALIFIED_STANDALONE_QUARTERS_REQUIRED`, `PROVIDER_TTM_QUARTER_GAP`, `TTM_INPUT_UNAVAILABLE` |
| POW | `PARENT_PROFIT_NOT_QUALIFIED`, `PROVIDER_FIELD_PROVENANCE_OR_VALUE_UNQUALIFIED`, `PROVIDER_MONETARY_BASIS_UNRESOLVED`, `PROVIDER_TTM_FOUR_QUALIFIED_STANDALONE_QUARTERS_REQUIRED`, `PROVIDER_TTM_QUARTER_GAP`, `TTM_INPUT_UNAVAILABLE` |
| EVF | `PROVIDER_FIELD_PROVENANCE_OR_VALUE_UNQUALIFIED`, `PROVIDER_STATEMENT_SCOPE_UNRESOLVED`, `PROVIDER_TTM_FOUR_QUALIFIED_STANDALONE_QUARTERS_REQUIRED`, `PROVIDER_TTM_QUARTER_GAP` |

## Full per-metric blocker counts

Counts are distinct tickers carrying a code in a blocked method; reason rows overlap. Sector N/A is excluded. New metric BEFORE `NOT_MATERIALIZED` is not a retained evidence diagnosis. Later failed vintages now expose provenance/conflict failures instead of silently disappearing.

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
| P/E | `ENTITY_CLASS_UNRESOLVED` | 214 | 214 |
| P/E | `FINANCIAL_VALUE_SCALE_NOT_CANONICAL_FOR_CURRENT_VALUATION` | 1 | 1 |
| P/E | `MARKET_CAP_MONETARY_BASIS_UNAVAILABLE` | 865 | 865 |
| P/E | `OFFICIAL_QUALIFIED_FINANCIAL_INPUT_UNAVAILABLE` | 2 | 2 |
| P/E | `PARENT_PROFIT_NOT_QUALIFIED` | 1,681 | 1,681 |
| P/E | `PRICE_SESSION_MISSING` | 8 | 8 |
| P/E | `PROVIDER_FIELD_NOT_AVAILABLE:attributable_net_income/net_income_attributable_to_parent/net_income_parent/net_profit_parent/profit_after_tax_parent` | 37 | 37 |
| P/E | `PROVIDER_FIELD_PROVENANCE_OR_VALUE_UNQUALIFIED` | 0 | 1,108 |
| P/E | `PROVIDER_FIELD_SEMANTIC_BLOCKED` | 40 | 40 |
| P/E | `PROVIDER_MONETARY_BASIS_UNRESOLVED` | 490 | 490 |
| P/E | `PROVIDER_REQUIRED_PERIOD_NOT_AVAILABLE:ANNUAL` | 1,469 | 1,469 |
| P/E | `PROVIDER_STATEMENT_SCOPE_UNRESOLVED` | 955 | 955 |
| P/E | `SECTOR_ENTITY_METHOD_NOT_SUPPORTED` | 8 | 8 |
| P/E | `STALE_SHARE_FAIL_CLOSED_CORPORATE_ACTION_OR_UNVERIFIABLE_FRESHNESS` | 69 | 69 |
| P/E | `VALUATION_INPUT_BLOCKED` | 176 | 176 |
| P/E | `contradicted_by_official_exchange_share_observation` | 53 | 53 |
| P/E | `invalidated_by_share_changing_event_after_observation` | 14 | 14 |
| P/E | `missing_explicit_official_ex_date_on_share_relevant_event` | 2 | 2 |
| P/E_TTM | `ENTITY_CLASS_UNRESOLVED` | 214 | 214 |
| P/E_TTM | `MARKET_CAP_MONETARY_BASIS_UNAVAILABLE` | 863 | 865 |
| P/E_TTM | `PARENT_PROFIT_NOT_QUALIFIED` | 1,669 | 1,669 |
| P/E_TTM | `PROVIDER_FIELD_NOT_AVAILABLE:attributable_net_income/net_income_attributable_to_parent/net_income_parent/net_profit_parent/profit_after_tax_parent` | 37 | 0 |
| P/E_TTM | `PROVIDER_FIELD_PROVENANCE_OR_VALUE_UNQUALIFIED` | 0 | 1,092 |
| P/E_TTM | `PROVIDER_FIELD_SEMANTIC_BLOCKED` | 40 | 40 |
| P/E_TTM | `PROVIDER_FINANCIAL_PERIOD_STALE` | 0 | 287 |
| P/E_TTM | `PROVIDER_MONETARY_BASIS_UNRESOLVED` | 484 | 479 |
| P/E_TTM | `PROVIDER_REPORTING_PERIOD_UNRESOLVED` | 0 | 2 |
| P/E_TTM | `PROVIDER_REQUIRED_PERIOD_NOT_AVAILABLE:TTM` | 1,455 | 0 |
| P/E_TTM | `PROVIDER_SECTOR_PARENT_PROFIT_LINE_UNMAPPED:insurance` | 0 | 13 |
| P/E_TTM | `PROVIDER_STATEMENT_SCOPE_UNRESOLVED` | 947 | 945 |
| P/E_TTM | `PROVIDER_TTM_FOUR_QUALIFIED_STANDALONE_QUARTERS_REQUIRED` | 0 | 1,456 |
| P/E_TTM | `PROVIDER_TTM_QUARTER_GAP` | 0 | 1,263 |
| P/E_TTM | `TTM_INPUT_UNAVAILABLE` | 1,669 | 1,669 |
| P/B | `CURRENT_COMMON_OUTSTANDING_COVERAGE_NOT_PROVEN_THROUGH_PRICE_SESSION` | 69 | 69 |
| P/B | `ENTITY_CLASS_UNRESOLVED` | 214 | 214 |
| P/B | `FINANCIAL_VALUE_SCALE_NOT_CANONICAL_FOR_CURRENT_VALUATION` | 1 | 1 |
| P/B | `MARKET_CAP_MONETARY_BASIS_UNAVAILABLE` | 863 | 863 |
| P/B | `NONPOSITIVE_DENOMINATOR_NOT_MEANINGFUL` | 8 | 8 |
| P/B | `OFFICIAL_QUALIFIED_FINANCIAL_INPUT_UNAVAILABLE` | 2 | 2 |
| P/B | `PRICE_SESSION_MISSING` | 8 | 8 |
| P/B | `PROVIDER_FIELD_NOT_AVAILABLE:shareholders_equity/total_equity` | 110 | 110 |
| P/B | `PROVIDER_FINANCIAL_PERIOD_STALE` | 45 | 45 |
| P/B | `PROVIDER_REQUIRED_PERIOD_NOT_AVAILABLE:POINT_IN_TIME_BALANCE_SHEET` | 110 | 110 |
| P/B | `PROVIDER_STATEMENT_SCOPE_UNRESOLVED` | 861 | 861 |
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
| P/S | `ENTITY_CLASS_UNRESOLVED` | 214 | 214 |
| P/S | `FINANCIAL_VALUE_SCALE_NOT_CANONICAL_FOR_CURRENT_VALUATION` | 2 | 2 |
| P/S | `MARKET_CAP_MONETARY_BASIS_UNAVAILABLE` | 837 | 837 |
| P/S | `OFFICIAL_QUALIFIED_FINANCIAL_INPUT_UNAVAILABLE` | 2 | 2 |
| P/S | `PRICE_FINANCIAL_CURRENCY_MISMATCH_NO_FX_CONVERSION_CONTRACT` | 1 | 1 |
| P/S | `PRICE_SESSION_MISSING` | 8 | 8 |
| P/S | `PROVIDER_FIELD_NOT_AVAILABLE:revenue` | 63 | 63 |
| P/S | `PROVIDER_FIELD_SEMANTIC_BLOCKED` | 39 | 39 |
| P/S | `PROVIDER_MONETARY_BASIS_UNRESOLVED` | 474 | 474 |
| P/S | `PROVIDER_REQUIRED_PERIOD_NOT_AVAILABLE:ANNUAL` | 1,380 | 1,380 |
| P/S | `PROVIDER_STATEMENT_SCOPE_UNRESOLVED` | 854 | 854 |
| P/S | `STALE_SHARE_FAIL_CLOSED_CORPORATE_ACTION_OR_UNVERIFIABLE_FRESHNESS` | 50 | 50 |
| P/S | `VALUATION_INPUT_BLOCKED` | 176 | 176 |
| P/S | `contradicted_by_official_exchange_share_observation` | 37 | 37 |
| P/S | `invalidated_by_share_changing_event_after_observation` | 13 | 13 |
| P/S_TTM | `ENTITY_CLASS_UNRESOLVED` | 214 | 214 |
| P/S_TTM | `MARKET_CAP_MONETARY_BASIS_UNAVAILABLE` | 837 | 837 |
| P/S_TTM | `PROVIDER_FIELD_NOT_AVAILABLE:revenue` | 63 | 63 |
| P/S_TTM | `PROVIDER_FIELD_SEMANTIC_BLOCKED` | 40 | 40 |
| P/S_TTM | `PROVIDER_MONETARY_BASIS_UNRESOLVED` | 479 | 479 |
| P/S_TTM | `PROVIDER_REQUIRED_PERIOD_NOT_AVAILABLE:TTM` | 1,386 | 1,386 |
| P/S_TTM | `PROVIDER_STATEMENT_SCOPE_UNRESOLVED` | 855 | 855 |
| P/S_TTM | `TTM_INPUT_UNAVAILABLE` | 1,600 | 1,600 |
| EPS | `ENTITY_CLASS_UNRESOLVED` | 214 | 214 |
| EPS | `PROVIDER_FIELD_NOT_AVAILABLE:attributable_net_income/net_income_attributable_to_parent/net_income_parent/net_profit_parent/profit_after_tax_parent` | 37 | 37 |
| EPS | `PROVIDER_FIELD_PROVENANCE_OR_VALUE_UNQUALIFIED` | 0 | 1,108 |
| EPS | `PROVIDER_FIELD_SEMANTIC_BLOCKED` | 40 | 40 |
| EPS | `PROVIDER_MONETARY_BASIS_UNRESOLVED` | 490 | 490 |
| EPS | `PROVIDER_REQUIRED_PERIOD_NOT_AVAILABLE:ANNUAL/SINGLE_QUARTER/TTM/YEAR_TO_DATE` | 76 | 76 |
| EPS | `PROVIDER_SHARE_BASIS_UNAVAILABLE` | 285 | 285 |
| EPS | `PROVIDER_STATEMENT_SCOPE_UNRESOLVED` | 955 | 955 |
| EPS_TTM_PROXY_CURRENT_SHARES | `ENTITY_CLASS_UNRESOLVED` | 0 | 214 |
| EPS_TTM_PROXY_CURRENT_SHARES | `NOT_MATERIALIZED` | 1,683 | 0 |
| EPS_TTM_PROXY_CURRENT_SHARES | `PROVIDER_FIELD_PROVENANCE_OR_VALUE_UNQUALIFIED` | 0 | 1,092 |
| EPS_TTM_PROXY_CURRENT_SHARES | `PROVIDER_FIELD_SEMANTIC_BLOCKED` | 0 | 40 |
| EPS_TTM_PROXY_CURRENT_SHARES | `PROVIDER_FINANCIAL_PERIOD_STALE` | 0 | 287 |
| EPS_TTM_PROXY_CURRENT_SHARES | `PROVIDER_MONETARY_BASIS_UNRESOLVED` | 0 | 479 |
| EPS_TTM_PROXY_CURRENT_SHARES | `PROVIDER_REPORTING_PERIOD_UNRESOLVED` | 0 | 2 |
| EPS_TTM_PROXY_CURRENT_SHARES | `PROVIDER_SECTOR_PARENT_PROFIT_LINE_UNMAPPED:insurance` | 0 | 13 |
| EPS_TTM_PROXY_CURRENT_SHARES | `PROVIDER_SHARE_BASIS_DATE_UNRESOLVED` | 0 | 176 |
| EPS_TTM_PROXY_CURRENT_SHARES | `PROVIDER_SHARE_BASIS_UNAVAILABLE` | 0 | 285 |
| EPS_TTM_PROXY_CURRENT_SHARES | `PROVIDER_STATEMENT_SCOPE_UNRESOLVED` | 0 | 945 |
| EPS_TTM_PROXY_CURRENT_SHARES | `PROVIDER_TTM_FOUR_QUALIFIED_STANDALONE_QUARTERS_REQUIRED` | 0 | 1,456 |
| EPS_TTM_PROXY_CURRENT_SHARES | `PROVIDER_TTM_QUARTER_GAP` | 0 | 1,263 |
| EPS_TTM_WEIGHTED_AVG | `ENTITY_CLASS_UNRESOLVED` | 0 | 214 |
| EPS_TTM_WEIGHTED_AVG | `NOT_MATERIALIZED` | 1,683 | 0 |
| EPS_TTM_WEIGHTED_AVG | `PROVIDER_FIELD_PROVENANCE_OR_VALUE_UNQUALIFIED` | 0 | 1,092 |
| EPS_TTM_WEIGHTED_AVG | `PROVIDER_FIELD_SEMANTIC_BLOCKED` | 0 | 40 |
| EPS_TTM_WEIGHTED_AVG | `PROVIDER_FINANCIAL_PERIOD_STALE` | 0 | 287 |
| EPS_TTM_WEIGHTED_AVG | `PROVIDER_MONETARY_BASIS_UNRESOLVED` | 0 | 479 |
| EPS_TTM_WEIGHTED_AVG | `PROVIDER_REPORTING_PERIOD_UNRESOLVED` | 0 | 2 |
| EPS_TTM_WEIGHTED_AVG | `PROVIDER_SECTOR_PARENT_PROFIT_LINE_UNMAPPED:insurance` | 0 | 13 |
| EPS_TTM_WEIGHTED_AVG | `PROVIDER_STATEMENT_SCOPE_UNRESOLVED` | 0 | 945 |
| EPS_TTM_WEIGHTED_AVG | `PROVIDER_TTM_FOUR_QUALIFIED_STANDALONE_QUARTERS_REQUIRED` | 0 | 1,456 |
| EPS_TTM_WEIGHTED_AVG | `PROVIDER_TTM_QUARTER_GAP` | 0 | 1,263 |
| EPS_TTM_WEIGHTED_AVG | `WEIGHTED_AVERAGE_SHARES_UNAVAILABLE` | 0 | 1,683 |
| BVPS | `ENTITY_CLASS_UNRESOLVED` | 214 | 214 |
| BVPS | `PROVIDER_FIELD_NOT_AVAILABLE:shareholders_equity/total_equity` | 110 | 110 |
| BVPS | `PROVIDER_FINANCIAL_PERIOD_STALE` | 45 | 45 |
| BVPS | `PROVIDER_REQUIRED_PERIOD_NOT_AVAILABLE:POINT_IN_TIME_BALANCE_SHEET` | 110 | 110 |
| BVPS | `PROVIDER_SHARE_BASIS_UNAVAILABLE` | 285 | 285 |
| BVPS | `PROVIDER_STATEMENT_SCOPE_UNRESOLVED` | 870 | 870 |
| EBITDA | `ENTITY_CLASS_UNRESOLVED` | 214 | 214 |
| EBITDA | `PROVIDER_FIELD_NOT_AVAILABLE:depreciation_and_amortization` | 1,058 | 1,058 |
| EBITDA | `PROVIDER_FIELD_NOT_AVAILABLE:operating_profit` | 1,386 | 1,386 |
| EBITDA | `PROVIDER_FIELD_SEMANTIC_BLOCKED` | 12 | 12 |
| EBITDA | `PROVIDER_MONETARY_BASIS_UNRESOLVED` | 54 | 54 |
| EBITDA | `PROVIDER_REQUIRED_PERIOD_NOT_AVAILABLE:ANNUAL/SINGLE_QUARTER/TTM/YEAR_TO_DATE` | 1,386 | 1,386 |
| EBITDA | `PROVIDER_STATEMENT_SCOPE_UNRESOLVED` | 277 | 277 |
| EV | `ENTITY_CLASS_UNRESOLVED` | 214 | 214 |
| EV | `MARKET_CAP_MONETARY_BASIS_UNAVAILABLE` | 837 | 837 |
| EV | `PROVIDER_DERIVED_COMPONENT_LINEAGE_UNRESOLVED` | 2 | 2 |
| EV | `PROVIDER_FIELD_NOT_AVAILABLE:cash_and_cash_equivalents` | 110 | 110 |
| EV | `PROVIDER_FIELD_NOT_AVAILABLE:total_interest_bearing_debt` | 110 | 110 |
| EV | `PROVIDER_FINANCIAL_PERIOD_STALE` | 45 | 45 |
| EV | `PROVIDER_REQUIRED_PERIOD_NOT_AVAILABLE:POINT_IN_TIME_BALANCE_SHEET` | 110 | 110 |
| EV | `PROVIDER_STATEMENT_SCOPE_UNRESOLVED` | 797 | 797 |
| EV/EBITDA | `CURRENT_COMMON_OUTSTANDING_COVERAGE_NOT_PROVEN_THROUGH_PRICE_SESSION` | 50 | 50 |
| EV/EBITDA | `ENTITY_CLASS_UNRESOLVED` | 214 | 214 |
| EV/EBITDA | `EXACT_EBITDA_COMPARABILITY_NOT_RETAINED` | 1,600 | 1,600 |
| EV/EBITDA | `MARKET_CAP_MONETARY_BASIS_UNAVAILABLE` | 656 | 656 |
| EV/EBITDA | `PRICE_SESSION_MISSING` | 8 | 8 |
| EV/EBITDA | `PROVIDER_DERIVED_COMPONENT_LINEAGE_UNRESOLVED` | 2 | 2 |
| EV/EBITDA | `PROVIDER_FIELD_NOT_AVAILABLE:cash_and_cash_equivalents` | 110 | 110 |
| EV/EBITDA | `PROVIDER_FIELD_NOT_AVAILABLE:depreciation_and_amortization` | 1,058 | 1,058 |
| EV/EBITDA | `PROVIDER_FIELD_NOT_AVAILABLE:operating_profit` | 1,386 | 1,386 |
| EV/EBITDA | `PROVIDER_FIELD_NOT_AVAILABLE:total_interest_bearing_debt` | 110 | 110 |
| EV/EBITDA | `PROVIDER_FIELD_SEMANTIC_BLOCKED` | 12 | 12 |
| EV/EBITDA | `PROVIDER_FINANCIAL_PERIOD_STALE` | 45 | 45 |
| EV/EBITDA | `PROVIDER_MONETARY_BASIS_UNRESOLVED` | 54 | 54 |
| EV/EBITDA | `PROVIDER_REQUIRED_PERIOD_NOT_AVAILABLE:ANNUAL/SINGLE_QUARTER/TTM/YEAR_TO_DATE` | 1,386 | 1,386 |
| EV/EBITDA | `PROVIDER_REQUIRED_PERIOD_NOT_AVAILABLE:POINT_IN_TIME_BALANCE_SHEET` | 110 | 110 |
| EV/EBITDA | `PROVIDER_STATEMENT_SCOPE_UNRESOLVED` | 808 | 808 |
| EV/EBITDA | `STALE_SHARE_FAIL_CLOSED_CORPORATE_ACTION_OR_UNVERIFIABLE_FRESHNESS` | 50 | 50 |
| EV/EBITDA | `contradicted_by_official_exchange_share_observation` | 37 | 37 |
| EV/EBITDA | `invalidated_by_share_changing_event_after_observation` | 13 | 13 |
| EV/Sales | `CURRENT_COMMON_OUTSTANDING_COVERAGE_NOT_PROVEN_THROUGH_PRICE_SESSION` | 50 | 50 |
| EV/Sales | `ENTITY_CLASS_UNRESOLVED` | 214 | 214 |
| EV/Sales | `FINANCIAL_VALUE_SCALE_NOT_CANONICAL_FOR_CURRENT_VALUATION` | 2 | 2 |
| EV/Sales | `MARKET_CAP_MONETARY_BASIS_UNAVAILABLE` | 656 | 656 |
| EV/Sales | `OFFICIAL_QUALIFIED_FINANCIAL_INPUT_UNAVAILABLE` | 2 | 2 |
| EV/Sales | `PRICE_FINANCIAL_CURRENCY_MISMATCH_NO_FX_CONVERSION_CONTRACT` | 1 | 1 |
| EV/Sales | `PRICE_SESSION_MISSING` | 8 | 8 |
| EV/Sales | `PROVIDER_DERIVED_COMPONENT_LINEAGE_UNRESOLVED` | 2 | 2 |
| EV/Sales | `PROVIDER_FIELD_NOT_AVAILABLE:cash_and_cash_equivalents` | 110 | 110 |
| EV/Sales | `PROVIDER_FIELD_NOT_AVAILABLE:revenue` | 63 | 63 |
| EV/Sales | `PROVIDER_FIELD_NOT_AVAILABLE:total_interest_bearing_debt` | 110 | 110 |
| EV/Sales | `PROVIDER_FIELD_SEMANTIC_BLOCKED` | 39 | 39 |
| EV/Sales | `PROVIDER_FINANCIAL_PERIOD_STALE` | 45 | 45 |
| EV/Sales | `PROVIDER_MONETARY_BASIS_UNRESOLVED` | 474 | 474 |
| EV/Sales | `PROVIDER_REQUIRED_PERIOD_NOT_AVAILABLE:ANNUAL/SINGLE_QUARTER/TTM/YEAR_TO_DATE` | 102 | 102 |
| EV/Sales | `PROVIDER_REQUIRED_PERIOD_NOT_AVAILABLE:POINT_IN_TIME_BALANCE_SHEET` | 110 | 110 |
| EV/Sales | `PROVIDER_STATEMENT_SCOPE_UNRESOLVED` | 943 | 943 |
| EV/Sales | `STALE_SHARE_FAIL_CLOSED_CORPORATE_ACTION_OR_UNVERIFIABLE_FRESHNESS` | 50 | 50 |
| EV/Sales | `VALUATION_INPUT_BLOCKED` | 176 | 176 |
| EV/Sales | `contradicted_by_official_exchange_share_observation` | 37 | 37 |
| EV/Sales | `invalidated_by_share_changing_event_after_observation` | 13 | 13 |
| earnings_yield | `ENTITY_CLASS_UNRESOLVED` | 214 | 214 |
| earnings_yield | `MARKET_CAP_MONETARY_BASIS_UNAVAILABLE` | 865 | 865 |
| earnings_yield | `PROVIDER_FIELD_NOT_AVAILABLE:attributable_net_income/net_income_attributable_to_parent/net_income_parent/net_profit_parent/profit_after_tax_parent` | 37 | 37 |
| earnings_yield | `PROVIDER_FIELD_PROVENANCE_OR_VALUE_UNQUALIFIED` | 0 | 1,108 |
| earnings_yield | `PROVIDER_FIELD_SEMANTIC_BLOCKED` | 40 | 40 |
| earnings_yield | `PROVIDER_MONETARY_BASIS_UNRESOLVED` | 490 | 490 |
| earnings_yield | `PROVIDER_REQUIRED_PERIOD_NOT_AVAILABLE:ANNUAL/SINGLE_QUARTER/TTM/YEAR_TO_DATE` | 76 | 76 |
| earnings_yield | `PROVIDER_STATEMENT_SCOPE_UNRESOLVED` | 955 | 955 |
| earnings_yield_TTM | `ENTITY_CLASS_UNRESOLVED` | 0 | 214 |
| earnings_yield_TTM | `MARKET_CAP_MONETARY_BASIS_UNAVAILABLE` | 0 | 865 |
| earnings_yield_TTM | `NOT_MATERIALIZED` | 1,683 | 0 |
| earnings_yield_TTM | `PROVIDER_FIELD_PROVENANCE_OR_VALUE_UNQUALIFIED` | 0 | 1,092 |
| earnings_yield_TTM | `PROVIDER_FIELD_SEMANTIC_BLOCKED` | 0 | 40 |
| earnings_yield_TTM | `PROVIDER_FINANCIAL_PERIOD_STALE` | 0 | 287 |
| earnings_yield_TTM | `PROVIDER_MONETARY_BASIS_UNRESOLVED` | 0 | 479 |
| earnings_yield_TTM | `PROVIDER_REPORTING_PERIOD_UNRESOLVED` | 0 | 2 |
| earnings_yield_TTM | `PROVIDER_SECTOR_PARENT_PROFIT_LINE_UNMAPPED:insurance` | 0 | 13 |
| earnings_yield_TTM | `PROVIDER_STATEMENT_SCOPE_UNRESOLVED` | 0 | 945 |
| earnings_yield_TTM | `PROVIDER_TTM_FOUR_QUALIFIED_STANDALONE_QUARTERS_REQUIRED` | 0 | 1,456 |
| earnings_yield_TTM | `PROVIDER_TTM_QUARTER_GAP` | 0 | 1,263 |
| ROE | `ENTITY_CLASS_UNRESOLVED` | 214 | 214 |
| ROE | `PROVIDER_FIELD_NOT_AVAILABLE:attributable_net_income/net_income_attributable_to_parent/net_income_parent/net_profit_parent/profit_after_tax_parent` | 37 | 37 |
| ROE | `PROVIDER_FIELD_NOT_AVAILABLE:shareholders_equity/total_equity` | 110 | 110 |
| ROE | `PROVIDER_FIELD_PROVENANCE_OR_VALUE_UNQUALIFIED` | 0 | 1,108 |
| ROE | `PROVIDER_FIELD_SEMANTIC_BLOCKED` | 40 | 40 |
| ROE | `PROVIDER_FINANCIAL_PERIOD_STALE` | 45 | 45 |
| ROE | `PROVIDER_MONETARY_BASIS_UNRESOLVED` | 490 | 490 |
| ROE | `PROVIDER_REQUIRED_PERIOD_NOT_AVAILABLE:ANNUAL/SINGLE_QUARTER/TTM/YEAR_TO_DATE` | 76 | 76 |
| ROE | `PROVIDER_REQUIRED_PERIOD_NOT_AVAILABLE:POINT_IN_TIME_BALANCE_SHEET` | 110 | 110 |
| ROE | `PROVIDER_STATEMENT_SCOPE_UNRESOLVED` | 1,022 | 1,022 |
| ROA | `ENTITY_CLASS_UNRESOLVED` | 214 | 214 |
| ROA | `PROVIDER_FIELD_NOT_AVAILABLE:attributable_net_income/net_income_attributable_to_parent/net_income_parent/net_profit_parent/profit_after_tax_parent` | 37 | 37 |
| ROA | `PROVIDER_FIELD_NOT_AVAILABLE:total_assets` | 110 | 110 |
| ROA | `PROVIDER_FIELD_PROVENANCE_OR_VALUE_UNQUALIFIED` | 0 | 1,108 |
| ROA | `PROVIDER_FIELD_SEMANTIC_BLOCKED` | 40 | 40 |
| ROA | `PROVIDER_FINANCIAL_PERIOD_STALE` | 45 | 45 |
| ROA | `PROVIDER_MONETARY_BASIS_UNRESOLVED` | 490 | 490 |
| ROA | `PROVIDER_REQUIRED_PERIOD_NOT_AVAILABLE:ANNUAL/SINGLE_QUARTER/TTM/YEAR_TO_DATE` | 76 | 76 |
| ROA | `PROVIDER_REQUIRED_PERIOD_NOT_AVAILABLE:POINT_IN_TIME_BALANCE_SHEET` | 110 | 110 |
| ROA | `PROVIDER_STATEMENT_SCOPE_UNRESOLVED` | 1,022 | 1,022 |
| ROE_TTM | `ENTITY_CLASS_UNRESOLVED` | 0 | 214 |
| ROE_TTM | `NOT_MATERIALIZED` | 1,683 | 0 |
| ROE_TTM | `PROVIDER_FIELD_NOT_AVAILABLE:shareholders_equity/total_equity` | 0 | 110 |
| ROE_TTM | `PROVIDER_FIELD_PROVENANCE_OR_VALUE_UNQUALIFIED` | 0 | 1,092 |
| ROE_TTM | `PROVIDER_FIELD_SEMANTIC_BLOCKED` | 0 | 40 |
| ROE_TTM | `PROVIDER_FINANCIAL_PERIOD_STALE` | 0 | 304 |
| ROE_TTM | `PROVIDER_MONETARY_BASIS_UNRESOLVED` | 0 | 479 |
| ROE_TTM | `PROVIDER_REPORTING_PERIOD_UNRESOLVED` | 0 | 2 |
| ROE_TTM | `PROVIDER_REQUIRED_PERIOD_NOT_AVAILABLE:POINT_IN_TIME_BALANCE_SHEET` | 0 | 110 |
| ROE_TTM | `PROVIDER_SECTOR_PARENT_PROFIT_LINE_UNMAPPED:insurance` | 0 | 13 |
| ROE_TTM | `PROVIDER_STATEMENT_SCOPE_UNRESOLVED` | 0 | 1,019 |
| ROE_TTM | `PROVIDER_TTM_FOUR_QUALIFIED_STANDALONE_QUARTERS_REQUIRED` | 0 | 1,456 |
| ROE_TTM | `PROVIDER_TTM_QUARTER_GAP` | 0 | 1,263 |
| ROA_TTM | `ENTITY_CLASS_UNRESOLVED` | 0 | 214 |
| ROA_TTM | `NOT_MATERIALIZED` | 1,683 | 0 |
| ROA_TTM | `PROVIDER_FIELD_NOT_AVAILABLE:total_assets` | 0 | 110 |
| ROA_TTM | `PROVIDER_FIELD_PROVENANCE_OR_VALUE_UNQUALIFIED` | 0 | 1,092 |
| ROA_TTM | `PROVIDER_FIELD_SEMANTIC_BLOCKED` | 0 | 40 |
| ROA_TTM | `PROVIDER_FINANCIAL_PERIOD_STALE` | 0 | 304 |
| ROA_TTM | `PROVIDER_MONETARY_BASIS_UNRESOLVED` | 0 | 479 |
| ROA_TTM | `PROVIDER_REPORTING_PERIOD_UNRESOLVED` | 0 | 2 |
| ROA_TTM | `PROVIDER_REQUIRED_PERIOD_NOT_AVAILABLE:POINT_IN_TIME_BALANCE_SHEET` | 0 | 110 |
| ROA_TTM | `PROVIDER_SECTOR_PARENT_PROFIT_LINE_UNMAPPED:insurance` | 0 | 13 |
| ROA_TTM | `PROVIDER_STATEMENT_SCOPE_UNRESOLVED` | 0 | 1,019 |
| ROA_TTM | `PROVIDER_TTM_FOUR_QUALIFIED_STANDALONE_QUARTERS_REQUIRED` | 0 | 1,456 |
| ROA_TTM | `PROVIDER_TTM_QUARTER_GAP` | 0 | 1,263 |

## Immutable inputs and capacity pins

Each final replay rechecked unchanged source bytes after consumption. Paths below are relative to the governed retained-evidence root.

| Input | SHA-256 |
|---|---|
| `operations-review/market-wide-current-valuation-v1-20261127-session20261127/market_wide_current_valuation_artifact.json` | `26714e51e69abcdf1a460ce0e6906de53af37db077f9286f3f6acebf7ca0f2a8` |
| `operations-review/financial-analysis-product-v2-20261127/current_research_valuation_context_artifact.json` | `dcbc49c55319463d2364a9017542739b4d42cb382cdfe83c337891ab9ae99b16` |
| `operations-review/market-wide-structured-financial-period-semantics-v1-20260905/structured_financial_period_semantics_artifact.json` | `8da0ceb342635cbc3836915c1898bec912a41212b87e08626fda5d55bfa7a178` |
| `operations-review/market-wide-structured-financial-period-semantics-v1-20260905/structured_financial_period_semantics_facts.jsonl.gz` | `47a4e6d11df339267ba9d4107b34efc1c4c1f563f5fd08e8a2edda23cc5c2e5f` |

**Six of 1,323 capacity source pins differ; the other 1,317 match.** These are final LF-normalized SHA-256 values (CRLF -> LF). The receipt is deliberately unadvanced. HL integration must preserve its bounded compatibility/source-transition chain; this task supplies no new capacity measurement. The three additional pinned implementation files keep failed parent vintages visible in the materializer and preserve TTM/EPS metadata in private downstream summaries.

| Capacity-pinned file | Receipt pin | Final DEV digest |
|---|---|---|
| `stocklookup_core/valuation/provider_research_valuation.py` | `55a7d359d140fc5648570ffecdd6aa4ed4a8b63a794fdcc0041a9859061fa041` | `4b76f4216308ab5153ef0a1000ed5fd66f402ff217ae0b2f3287c05fd4e8d655` |
| `tools/replay_provider_research_valuation.py` | `2c12bd112ec84ab445aff2aca35209f0e5b930a18d0ccc7f52e25a6d95d59256` | `b969cc3ed843b7b0c0ddef4d89dcc6b47943c2d8c519bd645fcdbcd0efa23c14` |
| `canonical_daily_financial_v2_materialization.py` | `71b8768edbaceb55bea21925830daeb9fae2a4b65190209e311c51d9d38331c2` | `74b4f09b2465b368196a09637c74a1388c36dbec1eabe9b749c9dacc20f9a777` |
| `stocklookup_core/decision/integrated_investment_decision_product.py` | `27ef14776ed32fb89510397effef49ddee0b7cbf3ec5d3c4b4e99bb4d930cc4f` | `9dd0db0e22ca2a67cb966407f64284ced28a4a2f912f1f20de7f7c177aa0c895` |
| `stocklookup_core/decision/investment_decision_workspace_projection.py` | `faa9fc042a2095c8dc235a0f3dbf301db2b9bc00afdfc96054e21903f816788f` | `cfa3c844e8faef70ce36cfa4bf166750ed56e0c3d63308510e9f653c11658dbb` |
| `stocklookup_core/valuation/current_research_valuation_context.py` | `8c33551f6a2560616f470084521060e2e1187ac25c3eeeea5ec2373ecc268411` | `d7e4eca01c6792f3f8d8d463018c8751c375cc63365020f38011b7055997cad4` |

Prior PE-TTM-r2 checkpoint: these protected files were byte-unchanged then (superseded by the release-readiness successor below):

| File | Unchanged LF SHA-256 |
|---|---|
| `config/owner_daily_capacity_qualification.json` | `a8910b6a1b403c0369ee59c75e952e8aea447774327e4c4e2616d985d9f3e978` |
| `tests/test_owner_daily_host_preflight.py` | `b2b8a169319fff21e35efc816e14f1b1c0bfceb0d0e0ea52de9005b722cc0b5e` |

## Prior PE-TTM-r2 validation and integration handoff (historical)

- **100 focused provider tests pass** as part of the final bounded run. Coverage includes standalone/YTD arithmetic, cross-year/window predecessor handling, monetary/scope mismatch, quarter gaps and exact bounds, freshness boundary, latest/equal/conflicted vintages, timezone-aware clocks, sector mappings, separate EPS bases, share/CA/date gates, missing weighted evidence, public withholding, official/D2 precedence and downstream labels.
- Final bounded run: **298 passed, 5 deselected** across provider valuation, current valuation, book value, integrated decision, workspace projection, output truthfulness and diagnostic availability. Log: `.stocklookup/scratch/pe-ttm/tests-final.txt`. The earlier broad run also passed all 31 repository-layout checks. No capacity/preflight test was edited or run to advance a receipt.
- The four deselected legacy assertions were reproduced with production modules loaded read-only from unchanged HEAD: pre-B byte equality; provider P/B peer eligibility; public workspace P/E numeric visibility; public display-entry exact shape. They already disagree with D3 behavior. The initial broader run reported 4 failures plus one retained-evidence setup error; the intermediate missing-status exception was repaired and has a focused materializer regression. The final legacy rerun/log is `.stocklookup/scratch/pe-ttm/tests-known-legacy.txt`. These are not counted as passing tests.
- The fifth deselection is `test_real_20260918_live_path_reconciles_to_the_exact_evidence_verified_counts`: three named September 18 governed artifacts are absent from the configured test root. The initial broader run explicitly errored with `RETAINED_EVIDENCE_REQUIRED`; no evidence was fabricated or production fixture fetched.
- Tests used the delegated interpreter with `USERPROFILE` and `HOME` pointing to an empty worktree scratch directory, plus a worktree scratch `--basetemp`. This is the HL-approved hosted-CI-equivalent isolation. The real active-workspace binding, fixtures and guards were untouched.
- `git diff --check` passes. Designated-coordinator read-only query: exit 0, revision 415, `ON_TRACK`, Git `VERIFIED`; structural checks pass with dirty-DEV warnings and `SKIPPED_NON_COORDINATOR_CLONE`, not lane admission. No native state mutation occurred.
- To obtain nonzero real TTM coverage, retain qualified flow monetary/duration/scope evidence and four compatible parent quarters, including resolved latest conflicts. Weighted EPS additionally needs source-bound quarterly weighted-average shares/basic earnings evidence. HL integration must reconcile the six pins and the legacy test expectations on the live D3 base; no branch switch, merge or release is claimed here.

Prior handoff status: capacity integration and verification remained pending. Missing flow/weighted-share evidence limits usable metrics; it does not itself prevent releasing fail-closed calculations.


## Release readiness — HL-20261129-CODEX-PE-CAPACITY

The receipt now appends `pe_unblock_provider_ttm_corrective` immediately after
`d3_provider_rights_corrective`, based on `db406cd35d39bb82bc5fe4ed813dda95c4ff0fd7`.
It covers every changed pinned source: the financial materializer, integrated decision,
workspace projection, current research valuation, provider research valuation, replay tool,
and transition verifier. No new pinned source is added. Exact LF prior/active SHA-256s
are recorded in the receipt and the [source transition](../../tests/fixtures/pe_unblock_provider_ttm_source_transition_v1.json),
with seven predecessor archives read directly from that base commit.

This is a **COMPATIBILITY pin update only**: `new_capacity_measurement=false`,
`whole_daily_requalification=false`, and `release_authority=NOT_GRANTED`.
Every earlier receipt member, measurement, limit and registry selector is preserved;
the peel tests restore the entire D3 receipt byte-for-byte for LF and CRLF.
Historical E4 identities stay unchanged. D3 active E4 v2
`4e7498e667d9d078e03697c93a7d0b95ea622419924ea300b5d293e97817adf8`
chains to the actual PE execution E4 v2
`788006c176614dfd2f927ce35125ba65299a380ff6cfdf289dacc9c0c719c719`.
The helper peels PE before D3 and earlier layers, validates both archived and active bytes,
and rejects altered bytes/archives or a granted release field. It grants no historical
receipt adoption. A second lane merging after D3 will still require HL re-chaining.

### Correction of the four legacy-failure claims

The clean read-only main checkout was verified at exact `db406cd3`, with empty tracked
status before and after. All four corresponding tests **pass** there (`4 passed`),
and the branch run also passes them. The old four-failure log predates the D3 merge;
it is not valid evidence of failures on the requested current main. No further production
code repair or weakening of these expectations is required.

| Earlier assertion/failure | Exact D3 result and reason |
|---|---|
| `test_b_off_exact_pre_b_valuation_materializer_and_ai_bytes`: artifact bytes differed | PASS. Current D3 compatibility preserves the tested pre-B materializer/AI bytes. |
| `test_pb_research_usable_with_explicit_proxy_limitations_and_peer_context`: expected `READY_RESEARCH_ONLY`, got `NOT_COMPARABLE` | PASS. D3 now asserts `NOT_COMPARABLE`, `OFFLINE_RESEARCH_ONLY_PEER_ISOLATED`, zero peers and no percentile; the historical expectation was stale. |
| `test_method_level_usable_value_survives_workspace_projection`: expected public P/E `10.0`, got null | The old node is absent. Its D3 replacement `test_method_level_availability_survives_public_workspace_with_number_withheld` PASSes and asserts withheld public numbers with retained availability. |
| `test_display_metrics_bridge_present_and_never_omits_a_registered_slot`: extra distribution keys | PASS. D3 expects `distribution_status`, `distribution_surface`, and `distribution_reason` in each display slot. |

Baseline log: `.stocklookup/scratch/pe-capacity/baseline-final.txt`.
The Git ownership check was scoped to this exact checkout through process environment
configuration for child read-only Git queries; no Git configuration file was written.
Tests use the delegated interpreter, empty scratch `USERPROFILE`/`HOME`, scratch basetemp,
`PYTHONDONTWRITEBYTECODE=1`, and `-p no:cacheprovider`; the main checkout was not edited.

### Focused validation and remaining evidence

Final focused rerun: **419 passed, 1 skipped, 2 deselected** in 201.67 seconds.
It includes provider research valuation; current research valuation and book value; integrated
decision and workspace projection; canonical Daily Financial V2 materialization; Owner Daily
host preflight; retention reader transition; and AI research session delivery. The skip is
the POSIX unsupported-host check on Windows. Log: `.stocklookup/scratch/pe-capacity/final-tests.txt`.
All four prior legacy-failure cases run and pass; none is excluded as a legacy failure.
The initial full run was made while a generated transition
literal was being corrected and retained the obsolete module in memory; its ten transition
failures are superseded by the corrected fresh-process chain run. That chain run has
97 passes, one platform skip and one real Windows inventory probe failure. The probe also
fails identically on clean main (`processes=None`), so it is a sandbox host-observation
limitation, not a PE regression. Logs: `.stocklookup/scratch/pe-capacity/chain-1.txt` and
`.stocklookup/scratch/pe-capacity/baseline-host.txt`.

The unfiltered focused run also reports `RETAINED_EVIDENCE_REQUIRED` for the existing
September 18 workspace live-path test: the exact workspace projection, technical
coverage disposition, and coverage recovery artifacts named in that error are absent.
The final rerun explicitly deselects that one test and the baseline-reproduced Windows
probe; neither is counted as passing. No fixture or host evidence was fabricated.

The fresh 27/11 replay is pending the read-only retained-evidence root. The saved reports
and their hashes do not substitute for rerunning it. Both saved files were rehashed
in this task and still match `1af80b697449f302db8e8fa5e3e12718c3dcfcbf47bc331b703ca8eca793bac8`
(5,220,659 bytes each). The HL has been asked for that root;
no raw/runtime source was modified or reacquired. The report's previous P/B 327, BVPS 415,
EV 333, zero usable P/E/TTM or EPS variants and zero public numeric values therefore
remain historical replay measurements until the fresh run completes.

`git diff --check` passes. All seven active LF pins match both receipt and transition;
there are no duplicate test function names. No Git writes, Daily launch, runtime writes,
deployment, credential access or remote Git operation occurred. The code/capacity work is
ready for HL review; full release readiness cannot be asserted before the fresh replay.

BLOCKED:27_NOV_REPLAY_EVIDENCE_ROOT_REQUIRED
