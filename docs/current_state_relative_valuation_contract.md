# Current-state relative valuation contract

## D3 provider research valuation

Owner decision D3, 2026-11-29, permits eligible provider financial inputs in
current research, beyond P/E. `provider_research_valuation.py` owns the bounded
field qualification and formulas, called by the existing valuation context after
official/D2 gates. A provider tier alone is not calculation-grade. The raw input
gate now names missing field-level rights/semantics instead of a blanket ban.

`PROVIDER_RESEARCH`, `QUALIFIED_OFFICIAL` and `PIT_HISTORICAL` remain distinct.
Provider methods emit only `RESEARCH_USABLE`, with `NOT_OFFICIAL`,
`HISTORICAL_PIT_UNKNOWN`, provider/source/fact hashes, reporting period and duration,
financial/observation age, explicit monetary/calculation basis, and lagged-provider
share labels. Existing usable official/D2 methods and nonmeaningful parent-profit
outcomes win. No provider method supplies authoritative ranking, VALUE, strict
valuation, normalized earnings, intrinsic inputs, sizing, execution or PIT backtests.
Provider methods are excluded from peer-ranking cohorts.

Rights qualification requires a reviewed grant in
`config/provider_research_valuation_rights.json`, bound to provider, retained source
SHA-256 and canonical fields. The grant must cite retained terms and review decision,
and expressly permit derived research, AI handoff distribution and dashboard
distribution. The initial registry has no grants. Retained KBS/VCI readability is
not a distribution licence; Vietstock remains `valuation_use=CLOSED`, with remote
disclosure not established. No restriction on that source is weakened.

Parent-profit identity is explicit and never aliased from consolidated total profit.
Annual/TTM methods require those durations; interim ratios are labelled reported
period, never annualized. EPS uses reported parent profit/current shares (not
weighted-average statutory EPS); BVPS uses reported equity/current shares (not
common-equity-adjusted book). EBITDA is operating profit plus reported D&A with
matching provider, period, scope and monetary basis. EV is current research cap plus
explicit interest-bearing debt minus cash; debt is never inferred from liabilities.
EV ratios require matching financial periods. ROE/ROA explicitly use ending-balance
proxies and are not annualized. Financial intermediaries receive N/A on industrial
P/S and EV methods; unresolved classification blocks with `ENTITY_CLASS_UNRESOLVED`.

The existing valuation axis, full-universe record summary and cockpit diagnostics
carry compact needed fields and labels, without source bodies. Callers without
provider rows preserve their previous shapes. This DEV change authorizes no
production activation, publication or rewrite of sealed sessions. Rights findings,
replay and validation: [D3 report](internal/D3_PROVIDER_RESEARCH_VALUATION_20261129.md).

## Headline earnings attribution — Owner Decision 1, 2026-11-24

`HL-20261124-HOL-06` implements the approved Owner Decision 1 in the current
market-wide P/E path. `p3f_current_market_valuation.select_pe_profit` is the
annual denominator selector: consolidated corporate filers use the qualified
parent-profit identity (`attributable_net_income` / taxonomy `net_income_parent`,
code 61 under TT200/202 and FY2026 TT99/2025 + TT43/2026). Code 60 never supplies
a consolidated headline. Latest qualified FY is selected; interim figures are
not annualized. Explicit standalone/separate total profit equals parent profit
and the label states that equality. Unknown scope, conflicting parent facts or
unmapped forms cannot qualify a parent denominator. Bank `net_profit_parent` and
securities `profit_after_tax_parent` retain their own mapped form identities;
insurance/finance-company applicability remains unchanged and unimplemented
parent forms remain unavailable.

`current_research_valuation_context` prefers a qualified, monetary-compatible
parent TTM over FY. Total-profit TTM cannot substitute, except for an explicitly
standalone input. Nonpositive qualified parent TTM yields `PE_NOT_MEANINGFUL`
without a positive-FY headline fallback. Missing qualified parent profit withholds
the headline with `PARENT_PROFIT_NOT_QUALIFIED`, preserving other input blockers.
Annual labels include the actual fiscal period, for example
`P/E (LN cổ đông công ty mẹ, FY2025)`.

The distinct `P/E_TOTAL_INCLUDING_NCI` supplementary method retains code-60
earnings with `earnings_attribution = TOTAL_INCLUDING_NCI` and label
`P/E toàn tập đoàn`. It never supplies a headline or a peer percentile. Headline
peer cohorts partition by earnings attribution as well as existing method,
entity, period and share/monetary compatibility. The integrated product and
Daily brief pass through the selected method, label, supplementary method and
withholding reason; legacy record-level values cannot override the new producer
policy. Frozen historical artifacts and period-end valuation history remain
preserved. This changes numerical research eligibility, not source admission,
PIT/execution authority or any runtime launch condition.

Local implementation and retained-input coverage evidence:
[2026-11-24 acceptance](internal/PARENT_ATTRIBUTABLE_HEADLINE_PE_20261124.md).

## Original current-state lane

Schema/method version: `1.0.0` / `current_state_relative_valuation_v1_current_price_x_official_current_shares`.
`market_cap`, `pe`, `pb`, `ps`, `enterprise_value`, `ev_sales`, `ev_ebitda` from the qualified
DNSE current-state price (`dnse_current_state_price_analytics.py`, reused verbatim) times official
current common shares outstanding (`share_transition_bridge.resolve_share_transition`, fed only
by `data/official-evidence/share_basis_citations.jsonl`), against already-qualified historical
canonical financial denominators (`relative_valuation._qualified`, reused verbatim). Evidence-
bounded to the same ticker gate as DNSE current-state price analytics (currently HPG, VCB).

Every available method carries `as_of_semantics = "current_market_price_on_qualified_historical_fundamentals"`
— never "TTM", "forward", or "current earnings" — because it deliberately relates a *current*
price to an *older* qualified financial period. One current share count feeds every metric (not
relative_valuation.py's period-end/weighted-average split, which values a *completed* reporting
period against its own contemporaneous price; there is no "weighted-average during the still-open
current period" to compute). `is_actionable` is always `false`, at both the lane and method level.

Current shares are qualified for a session only when `resolve_share_transition`'s own
`coverage_through` reaches that exact session — never inferred forward from a stale corroboration
(deliberately not `market_wide_current_shares_resolver.py`'s more permissive lane). A blocked
current-shares leg blocks every method; a metric is never partially computed from a mix of
qualified and unqualified inputs.

`historical_comparison` reads the ticker's own `relative_valuation` bundle section read-only and
never recomputes it. A method is `comparable` only when both sides are `state="available"`, share
`denominator_identity` and `statement_scope`, and the historical side is `historical_only=true`;
otherwise `incomparable` with reasons. A comparable result exposes `multiple_change_pct` as a
plain descriptive delta only — never a cheap/expensive, buy/sell, or target-price conclusion.

Producer flag: `export_ai_bundle.py --include-current-state-relative-valuation` (opt-in, disabled
by default). Bundle key: `tickers[ticker].current_state_relative_valuation` — distinct from the
pre-existing `relative_valuation` (historical, untouched) and from
`ticker_capability_matrix.market_actionable.current_valuation` (an unrelated, market-wide generic
capability-status slot from `market_basis_capability_registry.py`, also untouched). Consumer:
`apply_bundle_current_state_relative_valuation_contract` in
`ai-core-private/builders/build_ticker_context.py`, byte-identical pass-through.

See `current_state_relative_valuation.py`'s module docstring for the full rationale, including the
three independent evidence-loader gaps (a `manifest.json` registration gap for HPG's period-end/
EBITDA-component evidence document, and a separate flat-path bug in
`official_evidence.load_cited_financial_records`) this milestone discovered while wiring this
contract but did not fix (shared, pre-existing infrastructure, out of scope).
