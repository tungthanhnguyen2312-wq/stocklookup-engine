# Vietstock Owner export import — 2026-11-29

Task `HL-20261129-CODEX-VIETSTOCK-OWNER-IMPORT`. This is an offline DEV
importer, originally delivered as an integration proposal. The subsequent
[delegated D3 wiring](VOWNER_D3_WIRING_20261129.md) connects verified retained
snapshots to private valuation in DEV, pending HL integration and release. Vnstock remains retired. No acquisition, account access,
runtime writes, Git writes or network requests are part of this command.

The supplied final Owner decision and HL V-OWNER policy dated 2026-11-29 permit
processing the Owner's legitimately downloaded Vietstock Finance files for personal
research. They distinguish manual Owner exports from disabled V-AUTO collection.
The earlier blanket Vietstock derived-use denial in the compact ACTIVE_STATE and
AUTHORITY views predates that directive. The integration owner must reconcile those
views and the rights registry with the final directive in the integration lane;
this proposal neither edits the other lanes' policy nor activates a source.

## Local artifacts and input contract

`stocklookup_core/financial/vietstock_owner_export_import.py` reads the XLSX bytes
locally. `openpyxl` is required; the approved acquisition interpreter already has
it. Numeric worksheet XML is decoded through `Decimal` and checked for an exact
integer, then serialized as JSON integers. There is no float rounding, unit guessing,
blank-to-zero conversion or currency conversion. Formula cells and fractions are
retained with blockers. Vietstock's inaccurate worksheet dimension is ignored.

Each observation reuses [normalized-long input](STRUCTURED_FINANCIAL_RESEARCH_INPUT_20261119.md):
`ticker`, `period_label`, `period_kind` (`Q1`–`Q4`, `6M`, `9M`, `FY`),
`period_basis` (`quarterly_discrete`, `cumulative_ytd`), `period_year`,
`consolidation` (`Hợp nhất`, `Riêng`, `Công ty mẹ`), `unit`, `statement`
(`IS`, `BS`, `CF`), `item`, `value`, `source`, `source_file`, `source_sha256`.
In particular FY is `period_kind=FY, period_basis=cumulative_ytd`, as required by
the existing parser. No second period or scope vocabulary is introduced.

Additional evidence fields are `printed_ms_code` (nullable), `native_text`,
`is_blank`, `statement_family`, `audit_status`, `auditor`, `audit_opinion`,
`vendor_disclosure_date` (also retained as the existing `vendor_publish_date`
alias), `vendor_audit_sign_date`, `vendor_data_updated` (export “Ngày cập nhật”),
`source_class=V-OWNER`, `source_sheet`, `source_cell`, `observation_id`,
`extractor_version`, and `reason_codes`. Vendor dates are knowledge hints only,
never PIT or independently verified publication times. MS codes are evidence,
not a universal cross-template mapping. Ticker-period identity is column-specific.

`source_file=sha256:<raw-hash>.xlsx` is a stable content locator for the retained
file; the Owner's landing `MANIFEST.jsonl` maps that hash to the original filename.
Renaming or moving the input therefore leaves all output identities unchanged.
The raw file is read only and is never copied to an AI surface.

Template labels classify corporate, bank, securities or insurance; unknown or
mixed templates remain UNKNOWN. Existing exact industrial/bank/securities label
mappings are reused. Unmapped sector fields remain blocked, including bank revenue
where the only available field is net interest income. Insurance family recognition
does not invent insurance financial mappings. New template examples can extend
those exact mappings without issuer-list assumptions or unverified line codes.

Each source writes to `data-landing/vietstock-owner-exports/normalized/<sha>/`:

- `observations.jsonl`: normalized-long rows, including missing values and errors.
- `research_facts.jsonl`: labelled deterministic facts and blockers.
- `conflicts.jsonl`: competing values and their retained observation identities.
- `manifest.json`: raw/source-set identity, `rows_sha256`, fact/conflict hashes,
  counts, `extractor_version`, source class, tier and clock/projection limits.

For multiple files the command also writes a combined snapshot. Its directory
identity is SHA-256 of the canonical JSON line containing the sorted unique raw
source hashes. It combines periods across files and detects cross-file restatements.
Source snapshots remain available. Reordering or repeating inputs changes nothing.
Existing output bytes must match exactly; a changed extractor or altered artifact
at the same destination fails with `IMMUTABLE_OUTPUT_CONFLICT`. Keep the old output
and use an explicitly separate output root when reviewing an extractor upgrade.
There are no wall-clock or absolute-path fields in content-addressed output.

## Arithmetic and limitations

Facts carry `PROVIDER_RESEARCH_V_OWNER`, provider `VietstockOwner`,
`pit_eligible=false` and `is_actionable=false`. Their observation operands bind to
exact raw hashes and worksheet coordinates. Four-quarter arithmetic uses consecutive
reported fiscal-quarter labels, not guessed calendar end dates. A nonstandard label,
unknown unit/scope/family, missing required input, incompatible scope/unit, fractional
value or conflicting restatement blocks the affected calculation. Recognized labels
alone do not verify an issuer's fiscal calendar or an undisclosed year-end change;
that requires additional retained metadata before broader use.

Parent PAT, revenue, PBT and CFO TTM each retain two methods:

1. `FY_prev + YTD_cur - YTD_prev` (R3b), or the reported FY at Q4.
2. Sum of four consecutive **reported standalone** quarters. Missing standalone
   cash-flow quarters block this method while a complete annual/YTD bridge may work.

Prefer the bridge when its FY is audited. Otherwise prefer a complete four-quarter
sum; a complete bridge remains available when the standalone chain has a gap.
The reconciliation retains both statuses, values, operand identities, FY assurance,
and `diff=bridge-standalone`. An audited-FY difference is labelled an *implied*
audit adjustment; vendor revisions can also contribute. No AI legal citation or
unverified securities line code from the supplied method research is implemented.
Conflicting values are kept, with no automatic latest-file/assurance overwrite.

The HPG golden case is:
`15,453,174,006,223 + 23,582,361,859,679 - 11,589,090,380,691 = 27,446,445,485,211 VND`.
The reported Q4/2025–Q3/2026 sum is `27,443,356,306,335`; the difference is
`3,089,178,876`. This checks arithmetic against retained export bytes, not official
admission or audit authority.

Latest balances include parent equity (reported, or total less explicitly reported
noncontrolling equity), total equity, assets, cash, and short plus long borrowings
including finance leases. Missing NCI is never zero. Different balances for the same
fiscal endpoint are kept blocked. Borrowings including finance leases are explicitly
named; qualified `interest_bearing_debt` stays blocked until the lease split is known,
following the existing input contract. The importer does not silently exclude leases.

Latest reported basic EPS requires the VAS 30 label and printed code 70; its actual
period is retained. If both quarter and cumulative EPS exist at the latest endpoint,
both are retained separately. No EPS is summed, annualized or scale-converted from
the statement header. `EPS_TTM_WEIGHTED_AVG` remains BLOCKED: qualified weighted
shares, corporate-action basis and numerator adjustments are not provided here.
`EPS_TTM_PROXY_CURRENT_SHARES` belongs downstream and is not computed here.

## Original D3 integration proposal (implemented by the follow-up)

Admit only independently validated facts under `provider=VietstockOwner`,
`source_class=V-OWNER`, tier `PROVIDER_RESEARCH_V_OWNER` within the existing D3
provider research tier. The adapter field list should include: ticker, financial
statement family, metric, value/status/reasons, unit/currency/scale, scope,
reporting year/kind/basis and fiscal endpoint identity, method, all operand observation
IDs and raw source hashes, observation/retrieval time from the retained Owner manifest,
vendor disclosure/update dates with their non-PIT caveat, FY assurance, reconciliation,
freshness and share/denominator limitations, rights grant ID and attribution
`Vietstock Finance (Owner personal account)`. Never manufacture observation time from
a vendor date. Unknown freshness or denominator basis blocks the dependent valuation.

Field-by-field precedence is **Official/D2 > qualified official 9M bridge > V-OWNER
> retained VCI/KBS**. Official nonmeaningful outcomes are preserved, as in the
[D3 contract](../current_state_relative_valuation_contract.md). V-OWNER cannot replace
usable official values, bypass official limits, supply a missing PIT chain or turn
a research fact into an authoritative peer rank. Different accounting identities,
sector methods or scopes are not substitutes. Shares and prices need their own
compatible, source-bound inputs before valuation.

The rights grant permits LOCAL research and PRIVATE_CONSUMER derived/labeled figures.
PRIVATE_AI_HANDOFF may receive **derived summaries and labelled figures only**, with
methods and provenance. It must exclude raw workbooks and bulk normalized statement
tables. AI Web, external chat uploads and remote mirrors receive no raw Vietstock
files or bulk tables. PUBLIC_DASHBOARD denies all V-OWNER raw and derived numerical
values, operands, aliases and formatted metrics; status/coverage counts only. These
restrictions must be enforced by the integration/publication lanes before wiring.
This local importer has no publication or upload function.

## Reporting-season rerun

1. The Owner selects exports in their paid Chrome session at human pace, saves the
   unchanged XLSX files into the landing directory, and appends original filename,
   SHA-256, tickers, report type, periods, scope, unit, export time and rights to the
   landing `MANIFEST.jsonl`. Preserve all previous files and revisions.
2. Initially export **up to N=10 tickers per file per report type**, separately for
   corporate, bank, securities and insurance, with scope explicit. This is an
   operational batch recommendation, not a claimed vendor limit or entitlement.
   Lower N if the UI or workbook becomes unwieldy. No scheduled downloads, rapid
   repeated polling, account automation or bypassing service limits.
3. Include previous audited FY, matching prior-year YTD, current YTD and standalone
   quarters covering the TTM window. The local directory command can combine periods
   across exports. Keep the vendor's assurance, dates and units in every export.
4. Run one local command from the repository, using the approved interpreter and
   the actual landing directory (PowerShell variables are local operator inputs):

   ```powershell
   & $AcquisitionPython tools/import_vietstock_owner_export.py $OwnerExportLanding --output-root data-landing/vietstock-owner-exports/normalized
   ```

5. Inspect the combined manifest, blockers and reconciliation before accepting a
   reporting-season dataset. Repeating the same command verifies existing bytes
   and produces no new identity. A new export produces a new source/source-set
   directory. Resolve restatements through an explicit reviewed, source-bound
   selection contract in a later lane; do not delete the competing raw evidence.

## Validation

Tests cover the optional retained HPG golden sample, existing normalized-long parser
compatibility, multi-ticker columns, bank labels, gap blocking, annual bridge preference,
cross-file period combination and restatement conflicts, explicit units and unknowns,
scope mismatch, exact numeric XML, formulas/fractions, hash verification, immutable
reruns including renamed files, and the command-line entrypoint. No raw samples are
copied into the repository. All test writes use temporary DEV paths with empty test HOME.

READY_FOR_COMMIT


## Extractor 1.1.0 correction

The follow-up includes the printed parent hierarchy in cell identity (including
unnumbered CTCK cash parents). The combined 31-ticker import retains all 150,765
observations with zero repeated-label conflicts. Securities B02 parent PAT is
code 200 minus 203; 201 is never NPATMI. Bank VIII and CTCK B01 410/418 equity
mappings retain missing-NCI limits. Old normalized 1.0.0 outputs remain unchanged;
1.1.0 was regenerated into a separate scratch output root.
