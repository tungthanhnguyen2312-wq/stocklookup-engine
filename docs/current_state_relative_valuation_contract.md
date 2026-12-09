# Current-state relative valuation contract

## D3 provider research policy — 2026-11-29

The V-OWNER retained snapshot extension uses
[config/vietstock_owner_research_snapshot.json](../config/vietstock_owner_research_snapshot.json)
as the source-pinned contract, rights binding, resource-limit policy, and Day-0 seed fallback.
Active data snapshot selection decouples mutable data from Git via an atomic
`ACTIVE_SNAPSHOT.json` pointer (`vietstock_owner_active_snapshot/v1`) under
`operations-review/vietstock-owner-research-v1/` (falling back to the tracked seed pin only
when `ACTIVE_SNAPSHOT.json` is absent). Snapshot rows/facts hashes, extractor version,
source class, rights grant, and proportional input/snapshot resource limits must pass;
absent directories, invalid pointers, oversized payloads, missing operand links, and hash
mismatches fail closed (`[]`), and Daily continues. Both `tools/refresh_vietstock_owner_snapshot.py`
and `tools/retain_vietstock_owner_snapshot.py` validate before writing, never overwrite
retained bytes, preserve `previous_snapshot` for rollback, and introduce no acquisition route.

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

## Earnings quality and valuation basis — 2026-11-30

K6 adds `pe_ttm_basis_and_earnings_quality/v1` beside usable P/E TTM methods.
It describes each admitted denominator's window, parent/total attribution,
statement scope, filing vintage, retained knowledge clock, share and market-cap
basis, price session and source fact references. Pairwise `basis_differences`
select no preferred source. Earnings/share gaps use the symmetric percentage
`200 * abs(a-b) / (a+b)` for positive, compatible operands. Both valuation
methods consume the same K2 market-cap/share input; a zero share gap describes
that shared operand and does not validate the provider's separately published EPS.

Matched admitted operands support CFO/net-profit TTM (with the chosen total or
parent PAT line stated), `(PAT-CFO)/mean(beginning,end total assets)`, and
receivables growth minus revenue growth in percentage points. Scope, currency,
units, exact windows and applicable filing vintages must agree. Missing,
conflicting, nonfinite or invalid operands yield `UNAVAILABLE`, never zero.
For admitted gain lines, a positive amount strictly greater than 10% of absolute
matched parent PAT sets `NON_RECURRING_CANDIDATE`. The flag screens retained
lines only; it is not a tax/NCI adjustment, proof of nonrecurrence, or a complete
earnings decomposition. A cash-flow reconciliation adjustment alone does not
prove a provision reversal. Share flags require qualified dated outstanding
evidence; a weighted-average/outstanding gap is flagged strictly above 2%.

Cycle position, accounting-policy changes, restatement consistency and recurring
earnings remain explicitly `UNKNOWN` without admitted note-level evidence.
Pinned filing operands resolve input identity only. No normalized earnings,
cheapness verdict, target price, source promotion or historical PIT eligibility
is created. Research-candidate Web reports do not supply numerical authority.

The session-coherent private AI handoff retains grant-checked derived context.
Public projection receives availability status only. Existing D3/V-OWNER rights
continue to apply independently to each method. Capacity changes are an appended
compatibility corrective after PR #313, not a new Daily measurement or release.
Retained replay and limits: [implementation evidence](internal/EARNINGS_QUALITY_LAYER_20261130.md).

## Cross-metric truthfulness

For newly built sessions from 2026-12-02, P/E TTM carries `earnings_window`
(start/end and retained input periods), `period_end` when proven, and a headline
label naming its end. Missing exact period evidence is explicitly UNAVAILABLE;
a bare `TTM_SUM` does not establish a coherent earnings window. Sealed earlier
sessions retain their original delivery bytes. The optional earnings-quality
comparison continues to describe each admitted denominator separately.

`valuation_consistency` binds the selected reported P/E, current-share EPS TTM
proxy, same-session close, market cap and retained share operand. Both positive
arithmetic identities must agree within **1% relative to the retained price/cap
identity**: `abs(PE*EPS/price - 1)` and `abs(cap/(price*shares) - 1)`.
The tolerance accommodates display rounding only, with no authority effect.
TTM window differences, scope differences, share-basis differences or arithmetic
failures yield INCONSISTENT with reasons and `coherent_pair=false`. Missing
operands, explicit windows, share units or same-session price yield NOT_CHECKABLE
unless a known inconsistency already exists. Weighted-average EPS is a separate
basis and never substituted into the current-share identity.

Tier precedence and reported values stay unchanged. A retained higher-tier P/E
may be older than the provider candidate. `basis_alternatives` exposes the
provider window/value/tier and `HEADLINE_TTM_WINDOW_OLDER_THAN_PROVIDER_CANDIDATE`
labels the conflict; freshness does not invent an authority winner. Private
handoff preserves these fields; public numeric distribution rules still apply.

Only admitted compatible quality operands can set `NON_RECURRING_CANDIDATE`.
Note-level research leads are data, never ticker code: an optional
`config/non_recurring_research_leads.json` (schema `non_recurring_research_leads/v1`,
per-lead `available_from_session`, no amounts) may supply them for any ticker and
then emits `non_recurring_research_candidate` with the source pointer and
`RESEARCH_CANDIDATE_NOT_ADMITTED`. Adding that file is a capacity-pinned source
change handled through the capacity corrective chain; until then no lead warnings
are emitted. These are leads to inspect, not verified note
facts. Reported P/E remains intact; `normalized_pe` is UNAVAILABLE without an
admitted tax/NCI adjustment bridge. No candidate amount enters a calculation.

Existing C4/C3 work also projects discovery structural contradictions and places
`BALANCE_SHEET_DIRECTION_ONLY`, quarter lags and missing income components beside
financial composite states in new private AI deliveries. This changes no signal
threshold, voting state or investment authority.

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
