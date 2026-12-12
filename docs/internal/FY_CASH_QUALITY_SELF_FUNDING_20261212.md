# FY cash quality replay · 2026-12-12

The offline replay used the retained V-OWNER snapshot with observations SHA-256
`58e4b7b7a6e3b6b34e949dec411e67b40d530267ac38d966cbe6baa63298cf64`.
Of 102 profiles, 79 were corporate. L4 excluded 17 banks, four securities firms,
one insurer and one finance company. No private values or generated reports belong in Git.

## Reconciliation with Historical Financial Recovery §3.3

| FY2024–25 measure | PoC | Replay |
|---|---:|---:|
| Parent PAT up and CFO down | 29/79 | 29/79 |
| Average parent ROE available in FY2025 | 58 | 58 |
| Complete debt pairs | 54 | 54 |
| Debt up with weak CFO | 20 | 20 |
| Complete distribution pairs | 71 | 71 |
| Distributions above CFO by year | 22/74, 18/72 | 22/74, 18/72 |
| Distributions above CFO after purchases by year | 38/74, 38/72 | 38/74, 38/72 |
| Above CFO in both years | 8/71 | 8/71 |
| Above CFO after purchases in both years | 24/71 | 24/71 |

Compared nine fields across 158 FY rows against the existing OWNER_FY_TEST CSV.
Parent and group PAT, CFO, signed purchases and distributions, debt, parent equity,
ROE and cash after purchases agreed including missingness. The 54 debt pairs
include six without a determinate weak-CFO check under the positive-base rule.
The replay counts those separately from false. Q4 balance conflicts numbered
150 in FY2024, 147 in FY2025 and one in FY2026. CTD adds an audited FY2026
outside the comparison window. HSG's unaudited FY2026 is excluded.

HPG, POW, FPT and PAN were checked against the private comparison file.
The PVD snapshot columns use VND. USD PDF observations remain separate.
VNM FY2024 remains specific to this vendor basis given the separate annual
report discrepancy in §4.3. No other source was joined or promoted.

## Verification

The [contract](../vowner_fy_cash_quality_contract.md) covers the
[module](../../stocklookup_core/decision/vowner_fy_cash_quality.py) and
[runner](../../tools/run_vowner_fy_cash_quality.py). Ten [synthetic tests](../../tests/test_vowner_fy_cash_quality.py)
passed under unittest. The process query was denied and pytest was unavailable
in the accessible interpreters. The combined L4 regression run remains outstanding.
Both private formats were rendered in memory. No report files were written to runtime.
