# Historical Evidence Utilization & Value Trap Diagnostics v1

## Scope and Authority

`historical_evidence_utilization` converts retained official audit-adjustment
(`AGY-AUDITADJ-EXTENSION-20261214`) and compulsory delisting
(`AGY-DELIST-20261214`) datasets into structured, SHA-256-traceable inputs for
private retrospective research (`PRIVATE_RETROSPECTIVE_RESEARCH`, `NOT_PIT`,
`NON_REPRESENTATIVE_SAMPLE`, `NOT_INVESTMENT_ADVICE`).

No PIT knowledge-time authority, screening score, probability calibration,
strategy verdict, Daily integration, or public publication follows.

## Schemas

1. `historical_audit_adjustment_evidence/v1`:
   - Preserves `VERIFIED` and `PARTIAL` observations separately.
   - Retains `total_pat`, `parent_pat`, `nci_pat` (exact integer VND or explicit
     `NOT_PRINTED` / `MISSING`), `statement_scope`, `fiscal_year`,
     `parent_nci_reconciliation`, `audit_opinion`, `is_going_concern_eom`,
     `is_regulatory_enforcement`, publication/report dates, and SHA-256 document
     references.
   - `PARTIAL` rows retain `missing_component`, `blocker_reason`, and
     `next_action`.

2. `historical_delisting_taxonomy/v1`:
   - Separates `DISTRESS_OR_COMPLIANCE` from `STATUTORY_CORPORATE_ACTION`
     (`loss_of_public_company_status`, `merger_or_consolidation`).
   - Maps stated legal reasons to pre-event warning categories
     (`AUDIT_OPINION_DISCLAIMER_ADVERSE_OR_3Y_QUALIFIED`,
     `DISCLOSURE_OR_FILING_FAILURE`, `RECURRING_LOSSES_OR_EQUITY_EROSION`, etc.).
   - Preserves `OFFICIAL` vs `PARTIAL` (`HOSE:ATG`) status and optional
     `DUET-002` control-group base-rate caveats.

3. `value_trap_research_diagnostics/v1`:
   - Descriptive synthesis over `company_research_cards/v1` and audit-adjustment
     evidence without creating a composite score.
   - Distinguishes `STRUCTURAL_OR_DISTRESS_RISK`,
     `ACCOUNTING_OR_BASIS_APPARENT_CHEAPNESS`,
     `INVESTMENT_EXPANSION_WATCH`,
     `CYCLICAL_OR_WORKING_CAPITAL_WATCH`,
     `UNRESOLVED_EVIDENCE_OR_NON_COMPARABLE`, and
     `OPERATING_CASH_SUPPORTED_BASELINE`.

   `INVESTMENT_EXPANSION_WATCH` (renamed from the former
   `PRODUCTIVE_INVESTMENT_TEMPORARY_DEFICIT`) records positive CFO with capex
   above CFO and non-declining earnings. That pattern does NOT establish
   productive investment. Each such record carries `evidence_requirement`
   ("returns on incremental capital not yet evidenced" unless the card itself
   carries `incremental_roic_3y/5y`, then listed under
   `incremental_return_evidence`, descriptive only). These diagnostics are the
   single authoritative descriptive Value Trap classification: research
   descriptions, not predictions, scores or advice.

   The private company research view binds the optional file
   `research-utilization/value_trap_research_diagnostics.json` inside a batch
   (or `--diagnostics`) by SHA-256 and attaches each ticker's diagnostic.
