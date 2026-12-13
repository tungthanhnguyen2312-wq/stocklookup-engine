# P5-B · Luận điểm thay đổi

The Owner supplies a current private [P5-A](../stocklookup_core/decision/fy_opportunity_discovery.py)
JSON file and optionally its predecessor in chronological order. The runner performs no
snapshot discovery. The caller is responsible for authenticating the files and their order.
Validation checks LOCAL scope, private distribution, metadata, consecutive fiscal years,
six lens populations and coverage counts, unique tickers, operand lineage and evaluable
rule outcomes. P5-A flags remain upstream evidence. Different rule versions raise
`RULE_VERSION_MISMATCH`. Only `fy_opportunity_discovery/1` with `P5-A/1` is supported.

## Comparison

The JSON ledger `opportunity_thesis_delta/1` retains both sets of source metadata and
both complete rows per lens and ticker, sorted by lens then ticker. Missing rows are null.
The following cases apply in order.

| Condition | Result |
| --- | --- |
| No previous argument | BASELINE_ESTABLISHED |
| PASS or FAIL becomes absent, insufficient or inapplicable | EVIDENCE_LOST |
| Absent, insufficient or inapplicable becomes PASS or FAIL | NEWLY_EVALUABLE |
| Neither side evaluable | STILL_NOT_MATCH |
| Both evaluable and accounting basis, fiscal years, units or per-operand observation ID sets differ | BASIS_CHANGED |
| FAIL to PASS | NEW_MATCH |
| PASS to PASS | STILL_MATCH |
| PASS to FAIL | LOST_MATCH |
| FAIL to FAIL | STILL_NOT_MATCH |

`STILL_NOT_MATCH` records no observed match. Inspect each source status before
interpreting it as a failed condition. Changed clauses retain both truth values.
Null means unavailable. Growth and recovery use the P5-A inequalities. Other
lenses use each required annual flag. Recovery CFO confirmation is separate.
Revised values with unchanged lineage remain visible even when no clause flips.
A new snapshot identity alone does not change the comparison basis.

## Private use

Run `python tools/compare_opportunity_snapshots.py --previous old.json --current new.json --output-dir private-delta`
with `STOCK_LOOKUP_RUNTIME_ROOT` configured and a private output location outside
Git and runtime. Omit `--previous` only to establish a baseline. A supplied unreadable
file is an error. Both `opportunity_thesis_delta.json` and `opportunity_thesis_delta.md`
use exclusive creation. Keep both local and private.

The Vietnamese report uses fiscal years and the supplied knowledge clock. P5-A
does not provide individual disclosure dates or prices. No publication timestamp,
price attribution, point-in-time eligibility or trading authority is inferred.
