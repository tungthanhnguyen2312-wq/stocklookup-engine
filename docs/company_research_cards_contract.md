# Company research cards v1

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
filename. No document, network, runtime or database reads. The accepted extract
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
