# Private FY opportunity discovery

`fy_opportunity_discovery/1` implements P5-A/1 for Owner-only Current Research.
It grants no publication, Daily, PIT or execution authority. No publisher consumes it.
The pure builder accepts only an already verified LOCAL
[annual cash quality](vowner_fy_cash_quality_contract.md) report. Envelope checks
cannot verify rights or authenticate arbitrary JSON. The runner accepts no report
file and calls P2 directly for LOCAL rights and active snapshot verification.

With `STOCK_LOOKUP_RUNTIME_ROOT` set, choose a private folder outside Git and runtime.

```powershell
python -B tools/run_fy_opportunity_discovery.py --year 2025 --output-dir "$env:LOCALAPPDATA\StockLookupPrivate\P5A-FY2025"
```

Both `fy_opportunity_discovery.json` and `fy_opportunity_discovery.md` are private.
Either existing file blocks the run. The report carries P2 attribution, snapshot
identity and basis. The vendor's audit label is unverified. Q4 differences, P2
diagnostics, parent ROE and debt provide context only.

## Selection and counts

Use the requested ending FY or the latest observed FY across the snapshot.
Specify a year if no periods exist. Require one P2 column per requested FY,
adjacent years and identical known units. Withhold ambiguous columns and never
substitute another year. Count each ticker once per lens, sorted by lens then ticker.

P2 excluded classes are NOT_APPLICABLE. Unknown classes remain INSUFFICIENT_DATA.
Applicable counts include every row except NOT_APPLICABLE. Evaluable counts include
PASS and FAIL only. Matched counts include PASS only. A warning match identifies
a condition for review. Missing required operands or unavailable flags yield
INSUFFICIENT_DATA even when another operand alone suggests failure. Each result
retains P2 cells with their observation IDs, reasons and diagnostic context.

| Lens | PASS condition |
|---|---|
| CASH_SUPPORTED_GROWTH | Current parent PAT > prior parent PAT > 0 and current CFO ≥ prior CFO > 0 |
| PROFIT_RECOVERY | Prior parent PAT ≤ 0 and current parent PAT > 0. Current CFO > 0 is a separate confirmation with its own evidence and availability |
| CASH_CONVERSION_REVIEW | Current P2 PAT_UP_CFO_DOWN |
| DEBT_PRESSURE | Current P2 DEBT_UP_CFO_WEAK |
| REPEATED_DISTRIBUTION_PRESSURE | P2 DISTRIBUTION_EXCEEDS_CFO in both FYs |
| REPEATED_POST_PURCHASE_SHORTFALL | P2 DISTRIBUTION_EXCEEDS_CFO_AFTER_CAPEX in both FYs |

“dòng tiền sau chi mua tài sản” uses CFO plus signed MS21 and excludes other
investment and financing flows. “tiền phân phối hợp nhất” uses absolute MS36
and may include noncontrolling interests. Recipients and individual entitlements
remain unknown. Two FYs cannot establish through-cycle durability.

## Reconciliation

Synthetic tests compare the four reused lenses directly with P2 flag availability
and matches. For a separate FY2024–25 replay, first verify the snapshot identity
against the retained P2 reference. An ending year alone cannot pin a snapshot.
On that identity the historical expectations are 29 conversion matches, 20 debt
matches (54 evaluable), 8 repeated distribution matches and 24 repeated post-purchase
matches (71 evaluable each). Investigate any difference by ticker, FY, unit,
missing reason and observation ID. These are reference counts only. Establish
growth and recovery counts from actual replay.
