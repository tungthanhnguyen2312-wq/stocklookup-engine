# Private FY cash quality

`vowner_fy_cash_quality/1` is offline, descriptive Current Research for the Owner.
It has no Daily integration, publication, PIT, scoring or trading authority.
With `STOCK_LOOKUP_RUNTIME_ROOT` set, run
`python tools/run_vowner_fy_cash_quality.py --output-dir <new-private-directory>`.
Use a private local directory outside Git and retained evidence. The runner creates
`vowner_fy_cash_quality.json` and `vowner_fy_cash_quality.md` without overwriting files.
The summary shows the latest annual column per ticker and unit. The JSON retains
all qualifying years, rule inputs, observation IDs and limitations.

## Selection

Use L4 LOCAL rights, active snapshot resolution, manifest and fact validation,
bounded observation verification, corporate profiles and metric labels. A second
pass verifies the same SHA while recovering printed codes and CF21, which L4 omits.
Restrict to consolidated corporate statements, FY cumulative columns with vendor
label Kiểm toán. This label conveys no independent audit verification.
Financial classes in L4's exclusion list are inapplicable. Unknown entities are withheld.
Keep each source unit separate, without currency conversion. Use adjacent FYs only.
Q4 is diagnostic only. Count unequal available Q4 and FY balances by field
for equity, NCI and both borrowing lines. Never compare discrete Q4 flows to FY flows.
Ignore empty template duplicates. Conflicting numeric observations within a cell
make the cell unavailable. Missing inputs propagate only to dependent measures.

## Measures and interpretation

| Measure | Definition |
|---|---|
| Parent and total PAT | L4 parent earnings label and group PAT IS60 respectively |
| CFO and cash after reported asset purchases | CF20 and CF20 plus signed CF21. This excludes other investing and financing flows |
| Consolidated distributions including possible NCI | Absolute CF36. Group cash paid cannot identify per-share entitlements |
| Debt | BS321 plus BS339, both required |
| Parent equity and ROE | BS400 less reported NCI, then parent PAT divided by positive mean of two adjacent closing parent equities |
| PAT_UP_CFO_DOWN | Strict increase in parent PAT and strict decline in CFO, using amounts |
| CFO_TO_TOTAL_PAT | Numeric ratio only for positive total PAT |
| DEBT_UP_CFO_WEAK | Positive debt rises and CFO falls or has lower proportional growth. Growth requires positive endpoints. If debt rises and non-declining CFO lacks a growth base, withhold the result |
| DISTRIBUTION_EXCEEDS_CFO and DISTRIBUTION_EXCEEDS_CFO_AFTER_CAPEX | Compare absolute CF36 strictly against CFO and against CF20 plus CF21 respectively |
| SELF_FUNDING_GAP | CF20 plus CF21 is negative |

`years_count` counts distinct eligible years. `flag_years_count` counts evaluable
years per check, including false results. `evidence_window_years` counts contiguous
same-unit audited FYs ending at each row. Fewer than five are insufficient for
through-cycle inference. Longer windows still require assessment. A cash shortfall
does not establish default, distribution policy or the source of funding.
