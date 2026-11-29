# Current-state relative valuation contract

## D3 provider research policy — 2026-11-29

The V-OWNER retained snapshot extension uses
[config/vietstock_owner_research_snapshot.json](../config/vietstock_owner_research_snapshot.json)
under the granted Owner-account private scope. Its relative retained-evidence path,
rows/facts hashes, extractor version, source class and rights grant must match.
Absent directories, invalid pins, missing operand links and hash mismatches yield
an absent provider; Daily continues. The retention tool validates before copying,
never overwrites retained bytes and introduces no acquisition route.

Precedence is qualified Official/D2 (including nonmeaningful outcomes), then
`VietstockOwner`, then retained VCI/KBS. Provider operands are evaluated separately;
no cross-provider TTM/equity/debt splicing. V-OWNER TTM uses the importer's exact
FY-prev + YTD-current - YTD-prev bridge or four reported standalone quarters,
with method and operand identities retained. Its only clock is
`VENDOR_DATES_ONLY_NOT_PIT`: vendor disclosure dates are never represented as
retained acquisition clocks or historical-PIT knowledge. Future vendor dates and
stale reporting periods still fail the research gates.

Bank Circular 49 parent PAT is the explicit XV parent line. Securities Circular
334 B02-CTCK parent PAT is **200 minus 203**, never 201 (an allocation line).
B01 equity is 410 less explicit NCI 418. Bank VIII capital/funds maps to total
equity, with explicit NCI deducted only when reported. Missing NCI is never zero;
total-equity fallback retains `NCI_NOT_DEDUCTED`, while proven parent equity is
`PARENT_EQUITY_EXCLUDES_NCI`. Repeated cell labels include their printed parent
hierarchy. Cash and borrowings feed EV only for supported industrial methods;
borrowings include finance leases and are explicitly labeled accordingly, without
claiming qualified interest-bearing debt. Banks' interest income is not revenue.

No share basis is added. Existing DNSE price, share and corporate-action/ex-date
gates control market cap and current-share EPS/BVPS. V-OWNER methods retain
`PROVIDER_RESEARCH_V_OWNER`, `NOT_OFFICIAL`, `HISTORICAL_PIT_UNKNOWN` and all D3
forbidden-use labels. Private AI Handoff receives derived metrics and fact hashes,
never raw rows or bulk tables. PUBLIC projection is DENY, including numeric
freshness and nested operands. [Replay and compatibility evidence](internal/VOWNER_D3_WIRING_20261129.md)
claims no Production activation or new capacity measurement.

Owner D3 approval distinguishes `PROVIDER_RESEARCH`, `QUALIFIED_OFFICIAL` and
`PIT_HISTORICAL`; [AUTHORITY.md](AUTHORITY.md) records their use limits. Provider financial
data may feed labelled Current Research valuation and analysis beyond P/E when semantics,
provenance, freshness, reporting period, calculation basis and DATA RIGHTS for the target
surface (local research, private Consumer, private AI Handoff, public Dashboard) qualify.
Retain method, source/knowledge time, unit/currency, entity/period and share/denominator
basis; peer comparisons need compatible methods/scopes. Retention is not distribution.
No official/PIT/execution promotion follows; historical-PIT gaps block only dependent uses.
The HL verifies provider terms, decides the permitted scopes and activates accepted research
under [AI_RULES rule 4](AI_RULES.md). Vietstock restrictions remain until rights are verified.

This policy does not relabel the original official lane below or waive its input checks.
The D3 branch `dev/d3-provider-valuation-20261129` encodes the HL's D5 rights decision;
review-file access and executable acceptance remain blocked in DEV. Existing D4
Valuation B activation is separate and does not establish provider distribution rights.

### D3 provider research valuation

[Rights registry](../config/provider_research_valuation_rights.json): VCI and KBS retained
semantic fields permit derived personal research on `LOCAL`, `PRIVATE_AI_HANDOFF` and
`PRIVATE_CONSUMER`; `PUBLIC_DASHBOARD` is `STATUS_ONLY`. KBS explicitly retains
`UNVERIFIED_CONSERVATIVE_PERSONAL_USE`. Vietstock is denied on every surface and its
`valuation_use` stays `CLOSED`. Each grant records source, reviewed fields, target surfaces,
the HL decision, review-file reference and retrieval date. Private numeric methods carry
`Data via vnstock (personal/research licence)`, verification status and full method labels.
No bulk raw redistribution or provider runtime activation follows.

The valuation-local fallback runs after official/D2 methods and cannot replace their usable
or nonmeaningful outcomes. Fields require retained provider/hash/fact identity, known units,
currency and scope, compatible period/duration, observation time and freshness. Parent
profit cannot be replaced by group profit. Interim ratios stay explicitly reported-period,
never annualized. EBITDA needs operating profit plus D&A; EV needs explicit interest-bearing
debt and cash. EPS/BVPS use labelled current shares, and ROE/ROA labelled ending balances.
Unresolved entity is blocked; industrial methods are N/A for financial intermediaries.
The 2026-11-29 metadata bridge reuses only the exact pinned
`provider_financial_monetary_basis_verdict/v1` VCI balance-sheet proof; it cannot extend
to VCI income/cash-flow or KBS. Retained acquisition timestamps map to the research
knowledge clock only with complete lineage and explicit nonmissing timestamp metadata;
publication/PIT remains unknown. Scope can be transported only within one exact
ticker/provider/source hash/file/statement/period with unanimous explicit scope facts.
Absent scope is never inferred from a zero minority-interest amount or issuer class.
Annual freshness accepts an explicitly dated annual label while retaining duration and
label/end checks; a quarter label alone cannot become annual or TTM. Industrial sector N/A outcomes
are preserved. P/B and BVPS retain total-owner-equity/NCI-not-deducted labels. The raw
lane's stale entity blocker is removed only when the governed caller supplies a resolved
class. [Replay and unresolved inputs](internal/PE_UNBLOCK_20261129.md) record the bounded
coverage result; no new source shape or classification authority is created.
For retained total-debt sums whose old projection lost composed lineage, the bridge may
restore it only from unique short/long borrowing facts with the exact retained observation
ID union, matching payload/provider/period/scope/acquisition time and an equal arithmetic
sum. Both operands must already be complete, nonconflicted provider facts. The existing
canonical debt definition is retained, component fact references and a reconciliation
label survive, and no liability total or missing operand supplies debt.
Provider parent TTM is the sum of the four latest consecutive, explicitly standalone
calendar quarters, with one provider, parent-line identity, scope and monetary basis.
Method: `PROVIDER_TTM_SUM_OF_4_STANDALONE_QUARTERS`. The latest quarter must have
session-quarter index minus source-quarter index <= **4** (the existing research bound).
Older operands may be three quarters earlier; they do not become current denominators.
Every quarter retains its latest acquisition vintage, source references and D3 labels.
Equal-vintage conflicts, a later failed vintage, missing quarters, non-calendar/short
periods, fiscal-calendar changes and merger/demerger comparability flags block use.
This is current research, not publication-time/PIT or corporate-action authority.
Explicit provider YTD with proven dated identity may be differenced only against the
same-year preceding YTD from the exact same retained payload and monetary/scope/line
identity; Q1 is its own standalone quarter. No partial-period annualization occurs.
Banks/securities/finance companies require their mapped sector parent line, including
retained spelling variants. Unmapped forms emit `PROVIDER_SECTOR_PARENT_PROFIT_LINE_UNMAPPED`.
The old generic unimplemented sector `P/E_TTM` N/A becomes a scoped input blocker;
qualified official/D2 outcomes and industrial N/A retain precedence.

Private outputs include `P/E_TTM`, `earnings_yield_TTM`, and ending-balance proxies
`ROE_TTM`/`ROA_TTM` only with compatible provider, scope and period-end equity/assets.
`EPS_TTM_PROXY_CURRENT_SHARES` is labelled **earnings per current share proxy**, retains
the current/lagged provider share basis and observation date, and obeys the existing
share/corporate-action eligibility gate. Market-cap / parent-TTM P/E explicitly implies
this current-shares EPS basis. `EPS_TTM_WEIGHTED_AVG` is a separate VAS 30 basic metric:
all four standalone quarterly weighted-average basic share facts must have explicit
shares units, compatible adjustment basis, exact period bounds, retained lineage/time,
private rights and a proven reconciliation of basic earnings to parent profit. Their
calendar-day weighted mean supplies the TTM denominator. Current shares or YTD share
averages never substitute; missing proof emits `WEIGHTED_AVERAGE_SHARES_UNAVAILABLE`.
Upstream qualified official/D2 EPS is preserved. Legacy `EPS` stays reported-period
parent profit per current share, with no weighted-average or TTM claim.

The fallback writes only `PROVIDER_RESEARCH / RESEARCH_USABLE`, never strict READY, VALUE,
authoritative peer ranking, historical/PIT or execution eligibility.

Public cockpit, workspace, read-model and publisher gates remove provider numeric values,
operands, peer statistics and formatted aliases, including legacy P/B. They retain
availability, freshness, checks and counts. Exact `QUALIFIED_OFFICIAL` methods can retain
numbers only when any price dependency has its own exact source-linked public grant;
unknown price rights withhold the dependent method with an explicit reason. Legacy
unlabelled valuation has no inferred distribution grant. Private grants never imply public
rights. [D3 evidence](internal/D3_PROVIDER_RESEARCH_VALUATION_20261129.md) contains the
dated retained-input replay, blockers and compatibility pins; it grants no release authority.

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
