# Phase 0-B: Sparse IID (2026-12-05)

Lane `STOCKLOOKUP_PHASE0B_SPARSE_IID_20261205`. Owner HL directive 2026-12-05, Phase 0 B.

Implementation was done by Codex (tasks HL-20261205-CODEX-PHASE0B-SPARSE-IID R2 and R3). Integration was done by the Head Leader.

## Problem

- The 2026-12-04 Integrated Investment Decision (IID) is 2,475,560,867 B and has 1,683 records.
- The P0 tree qualification bound is exactly this size, so the next wider session would fall back to the LEGACY capacity model.
- Each record deep-copies `intrinsic_scenario_valuation` 3 times: at record level, in `evidence_axes.VALUATION.context` and in `current_research_decision_input.dimensions.VALUATION`.
- Each record deep-copies `valuation_balance_sheet_divergence` 2 times, at record level and in `current_research_decision_input.dimensions.VALUATION.balance_sheet_divergence`.
- The axis context also carries a `balance_sheet_divergence` copy.

## Change

- **Serialization.**
  - `integrated_investment_decision_product.build_artifact` now writes records through `sparse_iid_record`.
  - Each nested copy that is *exactly equal* to the record-level object becomes a pointer:
    `{"contract_version": "iid_record_reference/v1", "ref": "record.<field>", "content_sha256": <canonical sha>, "summary": {state fields}}`.
  - Copies that are not equal are kept verbatim.
- **Accessor.**
  - `stocklookup_core.evidence.iid_record_references.resolve_iid_record` restores the full view.
  - It verifies `ref`, `content_sha256` and the summary. Anything else fails closed (`IID_REFERENCE_INVALID`, `IID_REFERENCE_CONTENT_MISMATCH`).
  - Historical records with full copies resolve to themselves.
  - It is re-exported from `current_research_decision_input` for decision readers.
- **Readers routed through the accessor:**
  - AI session delivery projection;
  - daily integrated decision brief watchlist;
  - action-center opportunity-cost view.
- **Readers left as they are:**
  - Readers that use record-level fields (prospective feedback, decision packet, candidate comparison) are unchanged.
  - The Consumer (`ai-core-private`) and the Dashboard read none of these structures.
- **Unchanged:** decision identity, every state and reason code, provenance, cutoff, IID byte bound, tree ceiling and thresholds.
- **Capacity chain.**
  - `phase0b_sparse_iid_corrective` is a compatibility-only successor of `phase0_storage_survival_corrective`.
  - E4 v2 moves `788006c1…` → `b36692ab…` through the source-transition manifest.

## Measurement

The tool is `tools/measure_sparse_iid.py`, run read-only on the Production 2026-12-04 IID.

| | Bytes |
|---|---:|
| Original IID | 2,475,560,867 |
| Sparse IID | 1,462,077,515 |
| Saved | 1,013,483,352 (40.9%) |
| Records checked / semantic mismatches | 1,683 / 0 |

Per nested location:

| Location | Bytes saved |
|---|---:|
| `evidence_axes` intrinsic valuation | 248,559,742 |
| `current_research_decision_input` intrinsic valuation | 248,559,742 |
| `evidence_axes` balance-sheet divergence | 258,181,934 |
| `current_research_decision_input` balance-sheet divergence | 258,181,934 |

## Not done here

- The capacity margin is not requalified. The bound stays 2,475,560,867 B. With a sparse IID of about 1.46 GB, the observed IID now sits about 41% below the bound.
- Whether the tree peak falls with it must be measured on a whole-process-tree run, not assumed.
- Further compaction of BLOCKED scenario payloads was skipped to keep the internal schema stable.
