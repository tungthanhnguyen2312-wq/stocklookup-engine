# LAST_TRADE_AS_OF_RESEARCH_PRICE/v1

Head Leader policy (2026-12-22). When the exact target-session DNSE bar is missing, the latest retained DNSE 1D bar with positive close and volume may supply research valuation within five observed market sessions. Count using governed calendar evidence at cutoff when available, otherwise the union of observed DNSE market dates. Record the calendar identity or observed-date basis.

The existing share eligibility, provider rejection and contradiction checks remain binding. Require official event coverage for the ticker exchange spanning every calendar date in (last_trade_session, target_session], from the target session or an earlier session whose scope still covers the window. Use the structured HNX rights-index ex-date scope for HNX-listed and UPCOM. HOSE HPG-only scope supplies no exchange-wide window. An intervening share-changing event at any authority tier blocks the leg if its ex-date, record date or new-listing date is inside the window. Producer types STOCK_DIVIDEND, BONUS and RIGHTS are share-changing, as are supplemental stock dividend, bonus shares, split/reverse split, rights issue, ESOP, conversion, merger/swap, treasury change and additional listing types. Unknown applicability and missing dates for potentially share-changing events stay unresolved. Cash dividends do not block this leg. Cash-dividend price adjustment is outside scope and the observation carries that limitation. Missing or partial window evidence blocks the leg. Exact-session behavior remains unchanged.

Carry `price_basis=LAST_TRADE_AS_OF`, `last_trade_session`, `price_age_sessions`, freshness `STALE_PRICE_LAST_TRADE` and warning `PRICE_LAST_TRADE_NOT_SESSION` on price-dependent methods. `screen_eligible=false`; observation only, no peer, percentile, ranking or opportunity scoring. Existing distribution rights apply. No PIT, raw-as-traded, authoritative current valuation or execution authority follows from this leg.

The ex-date window proves price continuity only. Share-count changes from additional listings remain governed by the independent `share_changing_after_observation` and `undated_share_relevant_events` share-basis gates in [`market_wide_current_shares_resolver.py:618?629`](../../stocklookup_core/financial/market_wide_current_shares_resolver.py#L618) and [`market_wide_current_valuation_input_scaleout.py:332`](../../stocklookup_core/valuation/market_wide_current_valuation_input_scaleout.py#L332).

## Capture completeness (HL decision 2026-12-21)

The event context does not carry the HNX rights source totals. Completeness is still established by construction:
`stocklookup_core/evidence/hnx_enumerable_universe_kllh_event_disclosure_scaleout.py` raises
`PAGINATED_SOURCE_ACCOUNTING_MISMATCH` when parsed rows differ from the paginated source totals (HNX listed and UPCOM).
It also raises `RIGHTS_WINDOW_DATE_BINDING_FAILED` when any returned row's ex-date falls outside the requested window.
So a partial capture never yields an artifact, and the request filter binds ex-dates rather than publication dates.
`official_event_windows` replays the context identity before trusting its scope. HOSE has no exchange-wide rights index
(`hose_events = HPG_PUBLIC_EVENT_INDEX_ONLY`), so HOSE tickers never get a proven window.
