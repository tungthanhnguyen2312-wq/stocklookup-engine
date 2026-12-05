# Phase 0-C feedback publication implementation — 2026-12-05

Task: `HL-20261205-CODEX-PHASE0C-FEEDBACK-IMPL`.
Lane: `STOCKLOOKUP_PHASE0C_FEEDBACK_PUBLICATION_20261205`.
Status: **implementation candidate; required pytest qualification BLOCKED**.

## Implemented behavior

The semantic `prospective_decision_outcome_feedback/v3` object is unchanged.
New representation contracts are `prospective_feedback_publication/v1`,
`prospective_feedback_delta/v1` and `prospective_feedback_completion/v2`.

The streaming builder can publish after partition selection without writing a full JSON
artifact spool. Byte-identical row/trigger segment proofs reuse prior ordered row references.
Changed partitions compare every historical row using source identity, decision session,
ticker, decision identity and occurrence index. Changed/new rows enter bounded packed
objects; removals are explicit and bind their predecessor row digest. Ordered index pages
are content addressed. Trigger projections use the canonical reconstruction recipe;
required-ticker sections refer to current rows instead of storing duplicate row payloads.
Summaries and bounded diagnostic case arrays retain their exact values.

Objects are independent permanent evidence under
`operations-review/prospective-feedback-objects-v1/sha256/<prefix>/<digest>`.
No publication points at derived partitions or settled packs. A first legacy parent must
have a matching v1 completion receipt; its full bytes remain untouched, with an additive
verified offset-index sidecar. A byte-counted incremental UTF-8 decoder preserves offsets
across multibyte/refill/CRLF boundaries, avoiding opaque Windows text position cookies.

`open_feedback` dispatches historical full JSON and new manifests, and exposes metadata,
repeatable row iteration, section iteration, canonical bytes and verification. Full-view
identity and canonical size/raw SHA are distinct from manifest physical size/raw SHA.
The incremental execution identity also binds the new publication module's LF bytes.
Calibration and retained_closure use the existing iterator entry point. Inspection verifies
and compares the full transitive dependency closure, including completion markers.
Normal reconstruction streams ancestor indexes; it does not retain all historical indexes
or hash obsolete historical payloads. Explicit full inspection verifies that history.

The existing publication/state leases remain. Objects precede the no-clobber manifest;
completion is last and required for consumption. Retry can finish an interrupted manifest.
Integrity failures remain defects inside the existing fail-soft Daily boundary. Future
post-handoff sessions after 2026-12-05 select incremental publication. Historical outputs and
the pre-handoff NOT_REQUESTED default remain as before.

## Changed files

Runtime and tooling:

- `stocklookup_core/evidence/feedback_publication.py` (new)
- `prospective_feedback_streaming.py`
- `tools/run_prospective_decision_outcome_feedback.py`
- `canonical_post_close_pipeline.py`
- `decision_outcome_calibration_review.py`
- `tools/inspect_decision_research.py`
- `tools/verify_retention_reader_transition.py`

Configuration and source conservation:

- `config/owner_daily_capacity_qualification.json`
- `config/daily_path_launchers.json`
- `tests/fixtures/phase0c_feedback_publication_source_transition_v1.json` (new)
- `tests/fixtures/phase0c_feedback_publication_v1_sources/` (new exact pre-edit archives:
  the seven changed runtime/config transition sources plus the predecessor capacity receipt)

Tests:

- `tests/test_feedback_publication.py` (new)
- `tests/test_feedback_publication_source_transition.py` (new)
- `tests/test_sparse_iid.py`
- `tests/test_owner_daily_host_preflight.py`
- `tests/test_retention_reader_transition.py`
- `tests/test_repository_layout_source_transition.py`
- `tests/test_thesis_evidence_source_transition.py`
- `tests/test_storage_reuse_d4a_source_transition.py`
- `tests/test_official_prior_period_pairing_daily.py`

Documentation:

- `docs/ACTIVE_STATE.md`
- `docs/CAPABILITIES.md`
- `docs/DAILY_PIPELINE.md`
- `docs/owner_daily_feedback_resource_containment_contract.md`
- this report

## Verification actually executed

- Designated coordinator roadmap query: lane reported ACTIVE; no admission was inferred
  from copied local state. Coordinator check reported Git/worktree WARNING, with host
  observations SKIPPED_NON_COORDINATOR_CLONE; this is not a fresh coordinator Git pass.
- Syntax parsing: PASS for all 31 existing/new Python files in the allowed path list.
- `python tools/check_architecture.py`: PASS.
- `python tools/check_daily_launchers.py`: PASS.
- Fifteen standalone stdlib assertions: PASS for canonical/logical identity parity,
  pretty UTF-8/CRLF legacy-base offsets, mixed-base reads, old-row changes, removals,
  exact retry without new objects or timestamp changes, three crash boundaries,
  corruption refusal, malformed/duplicate/nonfinite JSON refusal and calibration parity.
- Additional standalone proof reuse check: PASS; unchanged row/trigger segment hashes
  skipped row comparison and reconstructed exact canonical bytes.
- Additional four-manifest mixed-chain check: PASS for canonical parity, full transitive
  verification and ancestor indexes remaining unmaterialized.
- Exact source-pin checks, predecessor receipt conservation and Phase 0-C E4 peel: PASS.

These are standalone checks, **not passed pytest results**. The focused pytest command
covering all nine requested new/existing suites, with
`-m "not retained_evidence and not provider_runtime"`, could not start:
`C:\Program Files\Python313\python.exe: No module named pytest`.
Runtime import probing also failed with `ModuleNotFoundError: No module named 'pandas'`.
No global dependency installation or Production interpreter use was attempted.

## E4 and compatibility corrective

New aggregate E4 v2 digest:
`2b6ab82dc7ed67a82046e1128593807c26f821a6769c3768e1ac1fd63c5963d9`.

Separate publication-source digest, `sha256(canonical({"stocklookup_core/evidence/feedback_publication.py": <sha256_lf>}))`:
`b046055cdefde2f80827050aa2ad0006eec03b26ae96bbe15993f6cabb21c1c2`.

The appended `phase0c_feedback_publication_corrective` names
`phase0b_sparse_iid_corrective` as predecessor. Predecessor receipt LF SHA-256:
`f8ea59e654d137a1b294bf219f180f781993436ffdb2b757807f2473323f9fce`.
Peeling the corrective reconstructs the exact prior receipt, including source-map order.
Earlier corrective entries, bounds, thresholds and tree ceilings are unchanged.
Historical E4 membership is unchanged; the new module is separately publication-bound
and added to the current capacity source map. This is compatibility evidence, not new
whole-Daily capacity qualification or release authority.

## Outstanding / handoff

- Provide the existing development/test Python environment containing pytest and runtime
  dependencies. Execute the requested focused suites, repair any regressions, then run
  the full hermetic suite. Authored tests, including reference-builder and retained_closure
  parity, have not been executed under pytest. No full-suite pass is claimed.
- The Head Leader must stage new executable sources before tracked-source inventory can
  include them. This task performed no Git operations, staging, commits or coordinator writes.
- Optional retained 2026-12-04 reconstruction measurement was not run. No retained-scale
  byte/time/RSS, deadline or process-memory acceptance is claimed. The standalone fixtures
  do not establish the 2-GiB child budget at the real corpus size.
- Native review/CI/release and any migration execution remain with the Head Leader under
  their own authority. No Daily launch, Production access, retained evidence rewrite,
  database query, daemon or deployment occurred.
