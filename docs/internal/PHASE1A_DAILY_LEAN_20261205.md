# Phase 1-A — Lean Daily (2026-12-05)

Lane `STOCKLOOKUP_PHASE1A_DAILY_LEAN_20261205`. Implementation: Antigravity (branch
`feat/phase1a-daily-lean-20261205`); integration, split and release: Claude HL. Output bytes do not change.

## Released as 1-A.1 (capacity successor `phase1a1_lean_daily_corrective`)

1. **CP5 delivery reuse** (`ai_research_session_delivery.py`, `daily_producer_pipeline.py`). Inside an
   explicit `delivery_reuse_scope()` around `run_session_operation`, the pre-seal `build_delivery` call
   spools the canonical slices of every primary key except `operation_identity`, `lineage` and
   `integrated_decision_overlay_v1`; the seal call reuses them and re-encodes only those three keys.
   The cache key binds session, product/IID/fundamental/financial-context object and artifact
   identities, producer head, warnings, flow coverage and the operation sub-objects; any mismatch,
   comparison request or thesis discovery builds fully as before. The scope is cleared on exit.
2. **`retain_alias` single hash** (`immutable_delivery.py`). The source is hashed once before
   `os.link`; the target is verified by file id, size, mtime, protection and volume instead of a
   second full hash. An existing target is re-hashed unless it is the same protected inode.
3. **Job telemetry** (`owner_daily_progress.py`). `DAILY_CHILD` events carry
   `peak_job_committed_bytes` (Job Object `PeakJobMemoryUsed`) and `peak_process_private_bytes`;
   `null` when unavailable, never raises; the parent summary keeps the maxima. This is the Phase 1
   measurement for "Job peak commit <= 5 GiB".

Evidence (bounded replays on retained 2026-12-04 inputs, MEASURED): six delivery outputs
byte-identical old vs new (10 owner-focus records, 17.0 MB primary; build 3.97 -> 3.08 s, Job commit
491 -> 440 MB); 1.10 GB NDJSON `retain_alias` byte-identical, hash read 2.05 -> 1.03 GiB, 5.65 -> 3.84 s
warm; telemetry equals the kernel Job peak exactly. Full-size CP5 replay was skipped (host RAM < 3 GiB
free); the next Owner Daily measures it.

## Deferred to 1-A.2 (after Phase 0 LIVE_ACCEPTED)

CP2 liquidity in-process (`daily_session_level2_package.py`, liquidity module and tool). Byte-identical
on 17/17 batches, but `daily_session_level2_package.py` is an E4 v1 source: changing it changes the E4
v2 code digest and would make Monday's Daily recompute feedback instead of reusing it, spoiling the
Phase 0-C acceptance measurement. Production timing (2026-12-04 progress log) shows ~37-39 s per batch,
mostly DNSE network time; realistic in-process saving is ~1.5-3 min (process start and 296 MB parse x18),
not the ~12 min first estimated. 1-A.2 needs an explicit E4 digest transition.
