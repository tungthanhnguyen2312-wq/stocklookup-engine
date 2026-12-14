# Company research cards v1

## Optional annual reconciliation

Pass `--reconciliation-dir <dir>` to join `diff_classification.csv` one-to-one
to the DIFF subset of `algolab_vs_verified_all.csv` by ticker, year and field.
The source, reference and original must agree across both files. Omission
preserves the original output schema, mapping holds and calculations.

The field pairs are short/short, long/long, equity/total_equity, nci/nci,
sales/sales, income/total_pat, pat/parent_pat, eps/eps, cfo/cfo,
capex/reported_capex and paid/ms36. Divide money by 1 billion, preserve
outflow signs and keep EPS in VND/share. Check the original against the
annual input before qualification. Never substitute for a quarter rollup.

Only VERIFIED ALGOLAB or ALGOLAB_UNAUDITED faults with V_OWNER_AUDITED_FY
references replace inputs before measurement. These lift the ACV and DHG
mapping holds only for corrected cells. A conflicting Algolab minority
line gets a warning and remains unchanged. Core cell provenance records
RECONCILED_VOWNER_AUDITED, original, category and evidence. V_OWNER faults,
vintage differences, restatements, reclassifications, unresolved and
unverified differences receive notes only. Existing qualification still
applies, including the KDH EPS hold and unavailable rollup EPS.

VERIFIED ALGOLAB_CALENDAR_ANNUAL flags the whole ticker
FISCAL_YEAR_NOT_CALENDAR. Retain individual observations and provisional
rollups. Withhold multi-year comparisons as NON_COMPARABLE, including
adjacent-year ratios, changes, cycle, discovery, summaries, start years,
valuation windows, historical positions and their peer inputs.

The JSON reconciliation block counts replaced, noted and calendar rows,
lists replaced_cells in card units and carries fiscal_year_flag. Markdown
summarizes the actions under “Đối chiếu số liệu”. The optional profile.csv
columns are reconciled_cells (replacement count) and fiscal_year_flag.
The overlay confers no audit or PIT authority on the card.

## Boundary and input

`company_research_cards/v1` is private LOCAL research on a selected, surviving
account sample. Every card carries `PRIVATE_RETROSPECTIVE_RESEARCH` and
`LATEST_RESTATED_NOT_PIT`. Restatements introduce hindsight. No historical
membership, event-time knowledge, audit, distribution, execution or trading
authority follows. No return backtest, score, ranking, calibrated probability,
valuation feed, recommendation, Daily or publisher integration.

Run `python -I -B tools/run_company_research_cards.py --input <account> [--out <dir>]`.
Use a fresh directory below the worktree's ignored `.stocklookup/scratch`.
Default is `company-research-cards` there. The runner takes only authenticated
account statement JSON named TICKER_{income,balance,cash}_{annual,quarter}.
It verifies envelope, symbol, statement and frequency and records SHA-256 by
filename. No network or database reads. The accepted extract
uses billion VND and VND per share. Do not apply to another scale or vintage
without requalifying the mappings, period evidence and exceptions.

`from_statements` parses statement pairs. `build_card` accepts ticker, form and
integer FY keys to normalized dictionaries from `schema`, optional `_months`
(default 12) and `_close` (ending quarter, default 4). Inputs are copied.
The JSON and Markdown cards retain FY measurements. JSON includes qualified
inputs, notes, suspect fields, source labels where available, core, metrics,
sector and P5 discovery by year, summary and start_years. Ratios are fractions.
Decimal calculations precede JSON numeric conversion. coverage.csv counts usable
cells and profile.csv gives descriptive matched history and latest measurements
in ticker order. A metric has value, status and reason. VALID means arithmetic
on qualified inputs. PROXY states the approximation. UNAVAILABLE means missing
or withheld, NOT_APPLICABLE marks template exclusions, NON_COMPARABLE covers
invalid bases or inconsistent structure. UNQUALIFIED is the reason for rejected
incremental capital. P5 keeps its own PASS/FAIL/INSUFFICIENT_DATA semantics.

### Ý kiến kiểm toán (V-OWNER)

Optionally pass `--vowner-snapshot-root` pointing at the retained
`operations-review/vietstock-owner-research-v1` directory. The runner verifies
LOCAL rights, resolves the active pointer through the shared snapshot store,
verifies metadata and hashes the streamed observations. Invalid supplied
snapshots fail the run. Omission or no matching annual or half-year rows gives
`NO_VOWNER_COVERAGE`. This says nothing about whether an audit took place.

`audit_evidence` records the snapshot identity and source tier
`VOWNER_PRIVATE_VENDOR_METADATA`. The vendor supplies these labels. They do
not establish the contents of an auditor's report, the grounds for an opinion
or when investors knew it. Entries group exact `Năm/YYYY` and `6 tháng/YYYY`
labels newest first. Each distinct observation keeps status, opinion, auditor,
vendor sign date and source hashes. Different opinions in one period yield
`CONFLICT` and retain all variants. Auditor differences alone do not conflict.

| Vendor opinion | Class |
|---|---|
| Chấp nhận toàn phần | UNMODIFIED |
| Chấp nhận toàn phần - Có đoạn ghi thêm ý kiến | UNMODIFIED_WITH_EMPHASIS |
| Chấp nhận từng phần - Ngoại trừ | QUALIFIED_EXCEPT_FOR |
| Có kiểm toán nhưng thiếu ý kiến kiểm toán or null under Kiểm toán or Soát xét | AUDITED_OPINION_MISSING |
| Null under Chưa kiểm toán | NOT_AUDITED |
| Unrecognised | UNKNOWN |

`audit_flags` uses period classes, including conflicts in the window without
selecting a preferred observation. The newest observed year in each series
independently determines `LATEST_ANNUAL_QUALIFIED` and `LATEST_REVIEW_QUALIFIED`.
`EMPHASIS_OF_MATTER_RECENT` covers the latest two annual periods and latest
half-year. No sign-date ordering or fallback to an older clean opinion.
`profile.csv` includes pipe-separated flags and `latest_annual_opinion_class`
(blank without an annual entry). Flags have no effect on valuation or peers.

## Periods and quality

Prefer annual observations. Require sales and group PAT before cell checks.
Exclude partial years, CTD Jan–Jun 2023 and incomplete quarter sets. CTD ends
December through 2022 and June thereafter. HSG ends September. For those two
ignore calendar annuals. The accepted standalone quarter cohort is CTD, HSG,
EVF, VCB, SSI, HPG, PAN, POW, NVL and HAH for FY2022–25 plus the two off-calendar
FY2026 closes. Sum four distinct consecutive standalone flows only. PAN FY2022
32100 is cumulative, use Q4 alone. Quarter sums are provisional, including new
component lines whose individual periodicity lacks independent confirmation.
Take closing balances, never sum EPS or balances. Use 23001 only annually.
An opening Q4 can anchor financial averages and new industrial capital and asset
ratios without creating an FY or extending the original industrial ROE series.

Sales 21001 (421701 for bank and finance company), group PAT 23003, printed
parent PAT 23000 and minority 23500. Withhold parent if 23000 + 23500 fails to
match 23003 within 0.00015 per period. Securities add 700074 when present
(tolerance 0.0002 per period) and use 23000 + 700074 for ROE only. Missing
reserve permits direct reconciliation. Quarterly tolerances scale by four.
Parent is provisional. Withhold equality to group PAT when absolute NCI is
at least 5% of positive equity, per accepted quality check. Preserve accepted
mapping exclusions for ACV parent 2024–25 and DHG both PAT fields 2024.
Zero flanked by two adjacent nonzero FY values is SUSPECT_ZERO and removed.
EPS zero is missing. KDH FY2016 EPS 159 and FY2024 EPS 80 are withheld.
Audit references 1590 (PDF SHA-256 prefix a85219e822d3 page 66) and 800
(d83a4fd2f345 page 12) never substitute. Changed inputs require review.

CAGR = (latest/start)^(1/elapsed years) − 1 using actual closing quarter
differences. Missing or nonpositive endpoints invalidate the base. Show
sales, parent and total PAT from every earlier FY, plus 3y, 5y, earliest,
prior peak and trough. DEPRESSED_BASE means the starting FY is a local trough:
parent PAT strictly below both the nearest earlier and nearest later FY with
parent PAT. The earliest available FY cannot be judged and is labelled
BASE_TROUGH_UNDETERMINED. (A "below later median" rule was rejected: it flags
every start year of any growing company.)

## Industrial measurements

P2's pure cell, measure and diagnostic functions receive normalized lines
directly because its snapshot loader requires a separate retained source.
In a stdlib-only interpreter the adapter isolates the unused Excel reader.
P5 evaluates adjacent years independently. No rights or snapshot verification
is claimed. Financial forms exclude industrial diagnostics and extensions.

* Parent equity = 14000 − 14240. Parent ROE divides parent PAT by positive
  adjacent mean parent equity. Debt = 13110 + 13340. Distribution = |33600|.
  Reject positive 33600 or 32100. Cash after purchases = CFO 32000 + signed
  32100. P2 compares this with zero, distribution with CFO and after-purchase
  cash, increasing parent PAT with declining CFO, and rising positive debt
  with falling or slower growing CFO. CFO/group PAT requires positive PAT.
  P5 checks positive parent growth with positive nondeclining CFO, profit
  crossing from nonpositive to positive with separate CFO confirmation,
  PAT/cash divergence, debt pressure and consecutive distribution or funding
  shortfalls. Summary ratios sum CFO, after-purchase cash or L08 over group
  PAT on separately paired years. ROE summary is the available median.
* B03 indirect signed L09–12 = 31130 receivables + 31140 inventory + 31150
  payables + 31160 prepayments. Check row labels. Separate L13 trading 431400,
  L14 interest paid 31170 and L15 income tax paid 31180. CFO − L08 31120 is
  reconciliation only and includes these plus other cash 31190/31200.
  Direct-method placeholders (absent L08 or blank/zero with active 30100–30700)
  cannot supply the indirect split. Withhold quarterly L08 if the bridge misses
  CFO by more than 0.00055 in source units.
* Averages use adjacent balances. Accruals = (23003 − 32000)/average assets
  12700. Multi-year uses summed differences over summed average assets.
  Issuance dependence = sum 33100 (includes owner contributions) / mean of
  annual average 14000. Each uses only matched years with opening balances.
* Gross profitability = 23100/average assets. Gross margin = 23100/sales.
  Asset turnover = sales/average assets. Deltas subtract preceding FY ratios.
  Operating EBIT proxy = gross profit 23100 − selling 22110 − administration
  22200, excluding financing, associates and other results. Interest cover
  divides this by expense 22510. Paid cash is unsuitable as a substitute.
* NOPAT proxy = operating EBIT × 0.8 using assumed statutory 20% CIT.
  IC = equity including NCI 14000 + P2 debt + convertible 13343 − cash 11100
  − short investments 11200 − associates 12520. Excluding all cash can
  overstate returns. ROIC = NOPAT/average IC. For k = 3 and 5 use
  (NOPAT[t] − NOPAT[t−k]) / (IC[t−1] − IC[t−k−1]). Reject nonpositive starting
  IC, nonpositive change or change below 5% of starting IC. Missing endpoints
  are unavailable. This cannot identify project IRR.

### HEURISTIC_UNVALIDATED cycle

Evaluate in time order with the following precedence. No calibrated screening
thresholds. The capital floor and inherited data checks serve qualification.

1. Missing adjacent changes in CIP 12460 (242), fixed assets 12200, sales,
   CFO, debt, |32100|/fixed-asset depreciation 22230 or turnover give UNKNOWN
   and clear progress.
2. Rising CIP and rising capex/depreciation give INVESTING and reset progress.
3. With no pending transition, falling CIP plus rising fixed assets and falling
   capex/depreciation give AWAITING_RAMP_UP with zero observations. This is a
   commissioning proxy. A spending peak alone proves nothing.
4. Falling sales, CFO and turnover with rising debt give DETERIORATION_RISK
   and clear progress.
5. While pending and CIP does not rise, count consecutive later observations
   of increasing sales, CFO and turnover with nonincreasing debt. Reset the
   count on failure. Two or more give RECOVERY_CONFIRMED, otherwise
   AWAITING_RAMP_UP. All other cases give MIXED_EVIDENCE and clear progress.

## Sectors

SECURITIES uses 700001/14000 as loans including margin proxy, (13110+13340)/
14000 as leverage, 700039 FVTPL, 700044 lending and 621110 brokerage each
over 21000 as gross composition, and (700041−700048)/23800 as net revaluation
over PBT. Available capital requires regulatory disclosure.

BANK and FINANCE_CO (EVF uses BANK source form) use change in gross loans
412100/prior loans, institutions 413200, customers 413300, papers 413600 and
remaining liabilities over 13000. Negative residual invalidates composition.
421900/average 12700 proxies net interest income to assets. |412200|/412100
measures allowance to gross loans. Neither establishes NIM or NPL coverage.
NPL, CAR and liquidity need separate disclosures.

The accepted profile.csv preserves screener_master_projection broad Bất động
sản membership for BCM, DIG, DXG, HDG, IDC, KBC, KDH, NLG and NVL. Freeze that
snapshot for NON_FINANCE only. It cannot distinguish park lessors or establish
pure developer exposure. Read industrial cash tests as RE_CYCLE_CONTEXT given
land purchases, advances and delayed handovers.

* Stock = inventory 140 (11400) + long WIP 241 (12450). Advances 312+332
  (13130+13311) over stock proxy pre-sales coverage. Inventory years divide
  stock by mean 22100 COGS over three consecutive FYs.
* Liquid = 110+123 (11100+412320). Net debt/equity = (320+338+339 − liquid)
  /400, mapped to (13110+13340+13343 − liquid)/14000. Twelve-month cover
  = liquid/13110. Deposit availability is unverified.
* Sum 32000 / sum 23003 over complete trailing three and five FYs. Show
  unearned 318+336 (13199+13197) and annual change for lease context.
  Capitalised interest requires notes and remains UNAVAILABLE.


## Private valuation lens

The optional runner arguments are `--valuation-index <path>` and
`--assumptions <json>`. The index must be an AVAILABLE
`private_local_valuation_index/v1` with a session and unique tickers. Each
card records its session and file SHA-256. The index remains private and
read-only. All valuation measures carry value, status, reason and class.
OBSERVED identifies a displayed index measure. HISTORICAL_DERIVED covers
statement calculations and cross-period research proxies. CONDITIONAL_MODEL
requires explicit scenario inputs. UNQUALIFIED and NOT_APPLICABLE have null
values. Ratios are fractions, multiples are times, amounts are billion VND
and nominal EPS is VND per share.

### Book comparison

Use the common-shareholder comparison engine for displayed consolidated scope,
research label and cheapness restriction. Require a research-usable consolidated
basis, positive P/B, a dated reporting period and no row hold. Implied cap is
P/B times its own positive reported equity. The adapter accepts an explicit
`pb.reported_equity_vnd` or, for reported equity only, BVPS times an explicit
row `current_share_count` with matching provider, reporting period and dated
share basis. A calculation description supplies no amount. Never combine
different quarters, substitute annual total equity or infer shares from EPS.
Existing v1 rows without either input leave cap and dependent multiples
UNQUALIFIED. The displayed multiple remains independently visible.

The separate PROXY divides implied cap by positive latest FY parent equity
and shows both periods and FY NCI / positive total equity. Missing NCI blocks
the comparison. The annual residual lacks proof of other common-equity
adjustments and knowledge time. It cannot populate the engine's exact common
shareholder input. No cheapness claim follows.

### Earnings and history

Use arithmetic means over five consecutive FYs through latest and separately
all available full FYs. Keep losses and signed ratios. Missing terms or zero
ratio denominators invalidate the dependent method. Full-history ROE starts
at the second observation if the opening observation lacks ROE. Five-year
ROE always requires five observations. Financial templates use ROE first.
Industrial goods, construction, oil and gas, chemicals, automobiles and basic
resources use the margin method first as a sector convention. Nominal EPS
is a cross-check where scale is stable. Sector membership alone cannot
establish stability.

* Average qualified annual EPS retains the KDH holds. Multiply by explicit
  current shares for proxy parent NI. Show closing / starting shares minus
  one when supplied, otherwise dilution is unassessed. No split or inflation
  adjustment is inferred.
* Multiply mean annual parent ROE by latest positive parent equity.
* Multiply average operating EBIT margin by latest positive sales. Subtract
  latest sales times average interest / sales. Multiply by one minus average
  tax (22070) / pretax income (23800), then one minus average minority PAT /
  consolidated PAT. This operating bridge excludes non-operating gains and
  other financial flows. Signed loss-year rates can be unstable. Financial
  templates have no industrial bridge or qualified card EPS.
* Each P/E divides implied cap by its own positive normalised parent NI.
  Nonpositive earnings remain visible. The sector tables in `peers.md` and
  `peers.json` use five-year measures and ticker order within the accepted
  retrospective profile sectors or financial templates. No fitted relationship,
  peer ranking or score is produced.
* For parent PAT (before reserve appropriation for securities), operating
  margin and parent ROE, rank equals one plus the count strictly above latest.
  Ties share rank. With at least five qualified observations and a latest
  value, rank one or two triggers REPORTED_EARNINGS_HIGH_IN_OWN_HISTORY for
  that measure. Otherwise report OUTSIDE_TOP_TWO or INSUFFICIENT_HISTORY.

### Reverse DCF

Financials are NOT_APPLICABLE. Other cards are NOT_CONFIGURED absent an
Owner file. Supply nonempty lists `r`, `N`, `g_T` of fractional discount rates,
positive integer years and fractional terminal growth rates. Evaluate their
Cartesian product. No default scenarios are distributed. The pure solver
requires positive FCFF and EV and −1 < g_T < r. For q = (1+x)/(1+r),
bisect until FCFF times [sum of q^t from t=1 through N plus
q^N × (1+g_T)/(r−g_T)] matches EV. Invalid domains or failed convergence
yield NO_ROOT. The perpetuity solver varies a different parameter.

The grid accepts only a qualified EV bridge (cap plus debt and NCI less
excess cash and non-operating assets) and consistent annual FCFF history.
The current adapter has no such binding. A supplied grid alone leaves growth
UNQUALIFIED. Headroom is median matched N-year FCFF CAGR less implied x.
Use overlapping consecutive positive same-basis windows through latest.
Fewer than five windows gives INSUFFICIENT_SAMPLE. No probability is inferred.

### HL amendment 2026-12-13 — parent P/B fallback
The current private valuation index exposes the consolidated P/B multiple but no
equity amount or share count for most rows. When the index equity basis cannot be
reconstructed, implied market cap = index P/B × latest FY total equity and parent
P/B = index P/B ÷ (1 − FY NCI share of equity). Reason carries
`INDEX_PB_TIMES_FY<fy>_TOTAL_EQUITY_PERIOD_MISMATCH`; status PROXY. This assumes the
FY-end equity level and NCI mix hold at the index period. Cross-check: PAN gives
0.72 against V-OWNER price/BVPS ≈ 0.73.

## Optional official audit-adjustment overlay

Pass `--audit-adjustments-dir <dir>` to attach `audit_adjustment_evidence` from
`audit_adjustments_verified.csv` and `audit_adjustments_partial.csv` (see
`historical_evidence_utilization_contract.md`). Omission leaves the card schema,
Markdown, and `profile.csv` unchanged. The overlay preserves parent PAT vs total
PAT/NCI, original vs audited VND figures, statement scope, audit opinion,
going-concern emphasis, regulatory enforcement, publication dates, SHA-256
references, and `VERIFIED` vs `PARTIAL` status without modifying card numeric
inputs or conferring PIT authority.
