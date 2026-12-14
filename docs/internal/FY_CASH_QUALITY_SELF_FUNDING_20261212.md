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

## Anomaly follow-up on the same pin

All 159 eligible FY columns used single VND. The frozen 2026-12-12 section replay
matched every prior metric and flag value, status, reason and rule input. Only
CF21 and its dependents dropped blank template IDs. Rows with any true boolean
remained 97, rows with any unavailable check remained 114 (including first-year
comparisons), and unavailable FY rows remained zero. New review notes cover 20
distinct rows. No ticker exception or external source substitution was used.

| Balance differences | Equity | NCI | Short debt | Long debt |
|---|---:|---:|---:|---:|
| FY2024 | 62 | 40 | 26 | 22 |
| FY2025 | 64 | 42 | 21 | 20 |
| FY2026 | 1 | 0 | 0 | 0 |

These 298 differences span 132 rows. The existing FY selection already isolated
Q4. The new field warnings preserve that distinction.

### Review inventory

The following classes describe observed contributors, without inferring intent.
All 14 extreme ratios reconcile CF08 plus reported CF09–17 to CF20.

| Class | FY2024 | FY2025 |
|---|---|---|
| Positive CFO with inventory release | ANV, HT1 | HSG, NKG |
| Positive CFO with receivables release | KDC | |
| Positive CFO with small profit base relative to CF08 | NT2, STK | |
| Positive CFO with large payables contribution | | VIC |
| Trading-securities release exceeds positive CFO | | PAN |
| Negative CFO with receivables or inventory absorption | DIG, FCN, KDH | KBC, STK |
| Small consolidated CF36, reconciled to financing subtotal | DBD, DIG, HAH, HHV, KBC, NVL | NVL |

DIG overlaps. The small-payment screen includes losses. Financing reconciliation
supports the reported scale but does not establish recipients or why payments
were small. Across the wider scan, DRC uses direct CF01–07 and REE FY2025
includes an unnumbered other financing outflow. Neither requires a correction
to CF20 or CF36. CF50 and closing cash reconciled throughout.

PAN consolidated FY2025 P37 is CF20. P32 CF13 equals the fall in BS121 between
FY closes. Removing that contribution arithmetically would reverse CFO's sign.
The retained issuer review at `1b3b6484` in `q3_2026_successor_research.py`
(PDF digest prefix `d7e1422f`, pages 5, 7 and 9) corroborates comparative
9M2025 CFO and FY2025 closing cash. Its comparative debt lines differ from
V-OWNER. Keep both debt lines vendor-specific. This comparison cannot certify
FY CFO or reconcile debt definitions. The vendor's FY CF23/24 signs also run
counter to their labels and are outside the reported purchases calculation.

NVL FY2025 P57 is negative CF36, repeated in Q1, 6M and 9M columns
without summation. The retained FY2025 consolidated B03-DN/HN PDF
(`fy2025-dual-reader-nvl-20261125`, digest prefix `8a1cb94c`) shows both
the FY and prior-year small payments in đồng. This is a local cross-check,
not a new admitted extraction. No private amounts are reproduced here.

The follow-up used an in-memory report comparison and syntax checks. The
additional synthetic cases await Head Leader execution.
