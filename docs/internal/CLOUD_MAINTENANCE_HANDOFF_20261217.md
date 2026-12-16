# Cloud maintenance handoff — 2026-12-16/17

Reference only (AGENTS.md: handoffs are evidence, not authority). Verify current heads and
ownership directly before acting. Written by Claude (cloud) before the 2026-12-17 Owner Daily.

## Heads at hand-off (2026-12-17 06:30 +07)

| Repo | `main` |
|---|---|
| stocklookup-engine | `1a4c2a634b1964e3bc66a82bd2de3367ba45f30f` (post-merge CI 6/6 success) |
| stocklookup-ai-research | `2dc92d5bb56ec9af7c2dc65bf996b1bf94e20331` |
| stocklookup-dashboard | `f02f84529d62b29fac175929ca69125b02fea08a` |

No Production, Daily runtime, PIT/T0, fixture, hash pin or authority change was made. Production
was not touched; the 2026-12-17 Daily runs on whatever head the Owner/HL deploys.

## Done (all merged, VERIFIED on GitHub)

| PR | Merge | What |
|---|---|---|
| engine #366 | `3bf88a5d` | Docs: module links broken by final-package consolidation |
| engine #367 | `3ea23ad4` | README worked example reframed |
| engine #368 | `031bd48a` | 51 tests outside CI broken by Macro A–B5 relocations repaired (tests only) |
| engine #369 | `1a4c2a63` | 115 clean-clone-passing test files that ran in no CI job added to `tests/extended_hermetic_selection.txt` (370 → 485) |
| ai-research #24 | `2dc92d5b` | Consumer tests import relocated Producer modules from `stocklookup_core` |
| dashboard #45 | `f02f8452` | README: engineering-first framing, current Workspace data contract |

Housekeeping (reversible): ai-agent-inbox — 228 `status:done` GrokBot issues closed, each with a
comment linking its result; #237 and #185 closed as superseded by their successful retries #238
and #186. Dashboard PR #12 closed as superseded by dashboard #16 and #29.

## Open — Owner decides

1. **engine #314 pypdf 6.14.2 → 6.21.4** (Dependabot). Needs Production env install and PDF
   parse-cache rebuild; deliberately deferred until after the 2026-12-17 Daily.
2. **Golden benchmark observations** (`test_golden_benchmark_engine_observations::
   test_observations_are_bound_to_the_protected_benchmark_and_current_engine_source` fails).
   `tools/golden_benchmark_engine_runner.py` `ENGINE_SOURCES` still names the pre-relocation
   `official_financial_ocr_table_evidence.py`; the runner's bytes are pinned by a capacity
   receipt, so the fix needs a capacity successor, then an offline rerun on the host holding the
   19 retained filings, then committed observations. Separate lifecycle, not a simple rerun.
3. **engine #199** (draft, 2026-10-28, Daily memory bound / guarded session capture): 666
   commits behind `main`, conflicting; 15 of its 22 added files are not on `main`. Not proven
   superseded; left open.
4. **dashboard #14** (public Star/feedback links): product decision, left open.
5. **~132 test files still in no CI job**: they fail on a clean clone (retained evidence or host
   paths; pre-existing per #368). Plus 11 all-skip files and the two optional-PDF suites guarded
   out by `tests/test_ci_dependency_tiers.py`.
6. ai-agent-inbox: 6 `status:blocked` + 1 `status:queued` issues remain open (mostly private
   Drive handoffs); real unfinished work.

## 2026-12-17 Daily acceptance hints

- 2026-12-16 Daily (a478f968) spent 2,559 s on retained T0 verification versus 39 s the day
  before, because consolidation changed the bytes of the 5 projection verifier sources
  (`stocklookup_core/research/multi_session_signal_velocity.py::_projection_verifier_sha`).
- Blob check a478f968 vs `1a4c2a63`: all 5 identical —
  `multi_session_signal_velocity` `32cc6239`, `evidence/prospective_decision_retention`
  `a055d3d0`, `evidence/bounded_artifact_stream` `375a7577`,
  `financial/fundamental_signal_consumption_contract` `cb7ef6c1`,
  `evidence/source_file_fingerprint` `d5390365`.
- Expectation (INFERENCE): T0 verification returns to tens of seconds (~30–60 s) unless a
  snapshot's NTFS change time moved or the deployed head differs. If it is again ~40 min,
  check those 5 blobs on the deployed head first.
- Any future edit to those 5 files costs ~35–45 min on the next Daily; schedule knowingly.

## CI note

`extended-hermetic` is `continue-on-error`: read the pytest summary line, not the check colour.
At `1a4c2a63` it reported 6,241 passed, 0 failed.
