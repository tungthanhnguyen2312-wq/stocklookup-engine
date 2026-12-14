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
Available cells cite numeric observations only. Positive CF21 or CF36 has
ambiguous direction and returns `UNEXPECTED_OUTFLOW_SIGN`. Each unequal balance
gets its own `Q4_BALANCE_DIFFERS` warning and contributes to
`q4_conflicts_by_field`. The audited-label FY value remains the FY basis.

Annual `diagnostics` are review prompts, independent of analytical flags.
Highlight absolute eligible CFO/total PAT above four and strictly positive group
payments below 100 million in explicit single VND units regardless of PAT sign.
Highlight positive CFO smaller than the signed release on consolidated FY CF13
(printed code and trading-securities label required). This indicates sensitivity
to the release. Missing CF13 supplies no evidence of zero movement. Never rescale,
replace CFO or infer recurring cash from these screens. Cash after reported
purchases is not FCFE. Consolidated distributions cannot establish DPS.

When reported parent PAT exactly equals total PAT and absolute FY balance-sheet
NCI is at least 5% of positive total equity, record
`PARENT_PAT_IDENTICAL_TO_TOTAL_WITH_MATERIAL_NCI`. Keep the printed operands and
observation IDs. Withhold the suspect parent PAT from use, marking that year's
ROE and both adjacent `PAT_UP_CFO_DOWN` comparisons unavailable with
`SUSPECT_PARENT_PAT`. Never estimate a replacement.

`OFFICIAL_CONTRADICTIONS` is a closed, evidence-cited list for DXG and NVL FY2025.
Additions require reading the audited consolidated statement. Only an exact match
on ticker, fiscal year, field and resolved vendor value triggers the same withholding
and `PARENT_PAT_CONTRADICTED_BY_AUDITED_STATEMENT` after any identity diagnostic.
The cell retains the vendor value and IDs. Its `official_evidence` records the PDF
SHA-256, page, line code and official value for display only. Never substitute that
value. A changed vendor value bypasses this list.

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

## Local Dashboard handoff to #345 (prepared only)

Inside `private_owner_surface.materialize_private_owner_surface`, after the
section 3c L4 build and before the research screen, use the same LOCAL inputs.

```python
from stocklookup_core.decision.vowner_fy_cash_quality import build_local_fy_cash_quality_section

fy_section = build_local_fy_cash_quality_section(
    retained_evidence_root, session=session, session_pin=frozen_vowner_pin,
    rights=rights, repo_root=repo_root,
)
```

`local_fy_cash_quality/1` returns session, LOCAL surface, status and reason.
On success it includes report metadata, snapshot identity, limits and ticker
rows with annual metrics, flags, rule inputs, observation IDs, reasons, diagnostics
and cycle sufficiency. Use the matching ticker and FY/unit, preserving unavailable
cells. Require the frozen pin and matching identity. Apply L4's disclosure cutoff
to both passes including supplemental CF lines. No active fallback or PIT claim.
Keep import, call, private serialization and rendering inside a section-only
exception boundary. On failure show UNAVAILABLE and omit stale data. The helper
returns empty rows for invalid inputs, denied access, failed verification/build
or no eligible FY. Never require this section for surface success or export it.
