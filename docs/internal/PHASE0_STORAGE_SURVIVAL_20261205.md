# Phase 0 storage survival (2026-12-05)

Lane `STOCKLOOKUP_PHASE0_STORAGE_SURVIVAL_20261205`. Owner HL directive 2026-12-05, Phase 0 A and C.

## Measured problem

- T: free space fell from 390 GiB to 170 GiB between 2026-11-18 and 2026-12-04.
- The 2026-12-04 Daily wrote 19.76 GiB of unique physical bytes in 1,631 files.
- Largest items:
  - T0 prospective snapshot: 2.51 GiB.
  - Post-handoff feedback artifact: 2.45 GiB.
  - Pre-handoff feedback artifact: 2.40 GiB.
  - IID: 2.36 GiB.
  - NDJSON: 1.05 GiB.
  - Velocity and volume-flow projections: 1.7 GiB.
  - Three byte-identical valuation context copies: 0.53 GiB each.
- Retained evidence is mostly JSON and compresses about 2.2x with NTFS LZNT1.

## Changes

1. **Pre-handoff outcome feedback is no longer run by default.**
   - Change in `canonical_post_close_pipeline.run_prospective_collection`.
   - It ran the same read-only builder over a strict subset of what the post-handoff run evaluates, about 15 minutes later in the same Daily. Only the current session's own T0 differs.
   - It wrote a second full-history artifact of about 2.4 GiB, took about 5 minutes, and had no live consumer.
   - The post-handoff run passes the pre-handoff status only to report `FEEDBACK_CALL_RELATION`, and it handles a missing file.
   - Status is now `NOT_REQUESTED` with reason `PRE_HANDOFF_FEEDBACK_SUPERSEDED_BY_POST_HANDOFF`.
   - Opt back in with `STOCKLOOKUP_PRE_HANDOFF_FEEDBACK=1`.
   - Historical pre-handoff artifacts are untouched.
   - `decision_intelligence_coverage_calibration.retained_closure` falls back to the post-handoff artifact.

2. **Sealed-session compaction.**
   - New module `stocklookup_core/evidence/retained_session_compaction.py`.
   - Wired into `tools/run_owner_daily.py` on the PASS path only, after the AI handoff is remotely verified.
   - Compresses, in place with LZNT1, dated session directories under `retained-evidence/operations-review` that are older than the newest two sessions.
   - Mutable family stores (`_partitions`, `_settled_store`, caches) are never matched.
   - Bytes, size, mtime and file id are unchanged.
   - It is idempotent (directories already compressed are skipped), bounded by a wall-clock budget, fail-soft and reversible with `compact /u`.
   - It never deletes, moves or rewrites evidence.
   - Disable with `STOCKLOOKUP_RETAINED_COMPACTION=0`.
   - Read-only delivery files (bundle, NDJSON) get a new NTFS ChangeTime because `compact` briefly clears READONLY. This is counted as `readonly_change_time_moved`.
   - Every `source_file_fingerprint` consumer treats the fingerprint as a cache key and re-hashes on a mismatch. The cost is one hash, never trust.

3. **Capacity chain.**
   - `phase0_storage_survival_corrective` is a compatibility-only successor of `p0_handoff_capacity_recovery_corrective`.
   - It changes no resource limit, admission threshold, IID bound, E4 digest (still `788006c1…`), analytical authority or release.
   - Peak memory can only fall, because one child process is removed.
   - `config/daily_path_launchers.json` refreshes the reviewed bounded-launcher AST digests for `canonical_post_close_pipeline.py` and `tools/run_owner_daily.py`; launch targets are unchanged.
   - The source transition goes through `_phase0_storage_survival_prior_bytes`. Each older peel layer calls it first; it maps only the exact live bytes to the archived base bytes.

## Measurements

One-time rollout on Production retained evidence, run by the Head Leader with this module and per-directory fingerprint verification:

| Session | Directories | Logical | Allocated before | Allocated after | Saved | Wall | Hash/identity defects |
|---|---|---|---|---|---|---|---|
| 2026-11-18 (pilot, SHA-256 verified) | 42 | 16.86 GiB | 16.86 GiB | 7.42 GiB | 9.45 GiB (2.27x) | — | 0 SHA mismatches |
| 2026-11-19 | — | 16.16 GiB | 14.33 GiB | 7.14 GiB | 7.20 GiB | 372 s | 0 (4 read-only ChangeTime moves) |

The full rollout figures are appended in the lane report:
C:\StockLookupRemote\reports\STOCKLOOKUP_PROGRAM_20261205\PHASE0_REPORT.md

## Not changed

- No sealed evidence is rewritten or deleted.
- Full-universe research and T0 are kept.
- No IID bound repin.
- Sparse IID and an honest new capacity margin are a separate measured step.
