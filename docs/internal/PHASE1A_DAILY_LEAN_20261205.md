# Phase 1-A — Lean Daily (`STOCKLOOKUP_PHASE1A_DAILY_LEAN_20261205`)

Branch: `feat/phase1a-daily-lean-20261205` (base `c8890158`).
Goal: lighten Owner Daily wall time, disk I/O, and memory without changing any output byte, and record Job Object `PeakJobMemoryUsed` + `PrivateBytes` telemetry for `DAILY_CHILD`.

## 1. What Changed

1. **CP2 liquidity (`market_wide_current_liquidity_research.py`, `tools/run_market_wide_current_liquidity_research.py`, `daily_session_level2_package.py`):**
   - Added bounded streaming snapshot metadata extraction (`load_snapshot_meta` via `ObjectStream`, discarding record bodies immediately instead of materializing the ~283 MiB `p3f9b` JSON into RAM).
   - Added single-process batch + consolidate orchestration (`run_all_batches`, `run_batch_from_meta`, `consolidate_from_meta`) in `market_wide_current_liquidity_research.py` (keeping `root -> root` and `tools -> root` architecture-ratchet clean).
   - Updated `daily_session_level2_package.py:_materialize_liquidity_batches` to execute all batches and consolidation in-process reading the snapshot once, releasing per-batch `trades`/`ohlc` state and collecting between batches, and emitting the same structured `batch_materialization` / `consolidate` callbacks.
   - Retained full CLI backwards compatibility (`--batch-index`, `--consolidate`, plus additive `--all-batches`) and per-batch failure/resume/conflict semantics (`BATCH_PATH_CONFLICT`, `BATCH_INDEX_OUT_OF_RANGE`, `DNSE_CREDENTIAL_INJECTION_REQUIRED`, `BATCH_IDENTITY_MISMATCH`, `INCOMPLETE_BATCH_SET`).
2. **CP5 delivery (`ai_research_session_delivery.py`, `daily_producer_pipeline.py`, `stocklookup_core/acquisition/immutable_delivery.py`):**
   - Added an explicit, thread-local `delivery_reuse_scope()` entered around `run_session_operation()` in `daily_producer_pipeline.py:run_daily_producer()`.
   - When Call #1 (`retain_delivery_companions=False`, pre-seal draft) executes inside the scope, invariant top-level canonical UTF-8 JSON slices of `primary` (everything except `operation_identity`, `lineage`, `integrated_decision_overlay_v1`) are spooled to a `SpooledTemporaryFile` (>8 MiB on disk, zero extra RAM during pre-seal Brief construction) alongside transformed cards and cohorts.
   - When Call #2 (final seal in `materialize()`) executes with matching invariant object/artifact identities, `build_delivery()` reuses the spooled invariant slices and re-encodes only the 3 volatile header keys (~44 KB), then releases the spool immediately before NDJSON streaming. Any invariant input change fails closed to a fresh full build.
   - Updated `immutable_delivery.retain_alias()` to hash `source` once before `os.link` (instead of hashing both `source` and `target` around `os.link` on the same protected inode), while preserving `(st_dev, st_ino, st_size, st_mtime_ns)` before/after drift detection, linked-inode `(st_dev, st_ino)` + `(st_size, st_mtime_ns)` verification, `protected(target)`, and volume identity checks.
3. **Telemetry (`owner_daily_progress.py`):**
   - Extended `owner_daily_progress.py` with `_process_memory_counters(pid)` (single `GetProcessMemoryInfo` call returning RSS, peak RSS, private usage, and peak private commit `max(PeakPagefileUsage, PrivateUsage)`) and `_current_job_peak_committed_bytes()` (`IsProcessInJob` + `QueryInformationJobObject(None, JobObjectExtendedLimitInformation)` reading the calling process's immediate Windows Job `PeakJobMemoryUsed`).
   - Emits `peak_job_committed_bytes` and `peak_process_private_bytes` on `DAILY_CHILD` events (`null` for `OWNER_PARENT`, non-Windows, no-job, or API errors; never raises) and aggregates the `DAILY_CHILD` maxima into `OwnerDailyProgress.summary()`.

## 2. Equivalence Proofs (2026-12-04 Retained Inputs — All MEASURED)

| Check | Scope | Output SHA-256 | Result |
|---|---|---|---|
| CP2 per-batch files (17/17) | Real 2026-12-04 `p3f9b` (`296,607,286 B`, 1,683 tickers) freshly written via `run_all_batches` vs retained Production `T:` | 17/17 exact match (`0` mismatches) | **BYTE-IDENTICAL (MEASURED)** |
| CP2 combined artifact (`10,318,199 B`) | `new_reuse` & `new_fresh` vs retained Production `T:` | `32a9baf28bd2580df0bf638497b9444b3a34ca92466a12de4a373e9599f052f0` | **BYTE-IDENTICAL (MEASURED)** |
| CP5 `retain_alias` (`1,101,379,077 B`) | Real 2026-12-04 `ai_research_full_universe.ndjson`, OLD (`c8890158`) vs NEW | `f44a11c9952fa647dc34c69341c6434f743a558cfe6bbd6e5e9bf0018f9e85c6` | **BYTE-IDENTICAL (MEASURED)** |
| CP5 `build_delivery` (6 outputs) | Real 2026-12-04 `product` + `brief` + 10 `owner_focus` IID records (`17,010,140 B` final primary), OLD vs NEW | All 6 SHA-256 match (`final_primary`: `29f6ed27...`, `manifest`: `cad7fb47...`, `ndjson`: `54a8931c...`, `projection`: `b515ff3f...`, `brief`: `8ef1bf83...`) | **BYTE-IDENTICAL (MEASURED)** |
| Telemetry Job Object match | Real Windows `_Job` (`64 MiB` child) `OWNER_PARENT.summary()` vs `job.memory_diagnostics()` | `101,715,968 B == 101,715,968 B` | **EXACT MATCH (MEASURED)** |

## 3. Measurements (All MEASURED unless labeled ESTIMATED)

| Item | Before | After | Delta | Basis |
|---|---|---|---|---|
| CP2 liquidity (17 batches + consolidate, 2026-12-04) | `~775 s` in `881.17 s` CP2 (`1,797.5 MiB` parent peak RSS in Prod 2026-12-04) | `13.083 s` reuse / `9.010 s` fresh write; `164.3–166.4 MB` peak RSS; `368.8–371.0 MB` Job peak commit | `~-760 s` (ESTIMATED live savings excluding DNSE network latency); `-90%` snapshot RAM | Prod baseline MEASURED (`2026-12-04` `.progress.jsonl`); After MEASURED (`cp2_new_lowram`). Heavy 18-subprocess OLD replay aborted per `< 3 GiB` RAM guard (`AvailPhys` `1.995 GiB`). |
| CP5 `retain_alias` (`1,101,379,077 B` NDJSON) | `5.653 s`, `2` SHA-256 passes (`2.052 GiB` read), `52.76 MB` RSS, `35.76 MB` Job commit | `3.837 s`, `1` SHA-256 pass (`1.026 GiB` read), `53.51 MB` RSS, `36.50 MB` Job commit | `-1.816 s` (`-32.1%` warm), `-50%` hash I/O | MEASURED OLD (`c8890158`) vs NEW on real 2026-12-04 NDJSON |
| CP5 `build_delivery` double-call (10 real 2026-12-04 owner-focus tickers, `17.01 MB` primary) | `3.971 s` build wall, `268.61 MB` RSS, `490.93 MB` Job commit (`hits=0`) | `3.075 s` build wall, `227.45 MB` RSS, `439.87 MB` Job commit (`stores=1, hits=1`) | `-0.896 s` (`-22.6%`), `-41.16 MB` RSS (`-15.3%`), `-51.06 MB` Job commit (`-10.4%`) | MEASURED OLD vs NEW (`cp5_delivery_lowram`). Full 109-ticker (`90.69 MB`) replay aborted per `< 3 GiB` RAM guard (`AvailPhys` `2.824–2.949 GiB`). |
| Telemetry `emit()` (`DAILY_CHILD` in `_Job`) | `peak_job_committed_bytes`: absent; `peak_process_private_bytes`: absent | `101,715,968 B` (exact match to kernel Job `PeakJobMemoryUsed`), `1.569 ms` per `emit()` | Exact kernel commit visibility, negligible overhead | MEASURED (`phase1a_bounded_replay.py telemetry`) |

## 4. Verification

- Focused suite (`HOME`/`USERPROFILE` set to empty directory):
  - `tests/test_phase1a_daily_lean.py` + `tests/test_capacity_writer_lifecycle.py` + `tests/test_owner_daily_progress.py` + `tests/test_run_market_wide_current_liquidity_research.py` + `tests/test_market_wide_current_liquidity_research.py` + `tests/test_ai_research_session_delivery.py` + `tests/test_architecture_ratchet.py::test_repository_dependency_ratchet`: **107 passed, 1 skipped**.
  - `tests/test_daily_session_level2_package.py` (hermetic): **27 passed**.
  - `tests/test_daily_producer_pipeline.py` (hermetic): **9 passed**.
  - `tools/check_daily_launchers.py`: **0 errors**.
- Source-pin integration (`config/owner_daily_capacity_qualification.json` and existing source-transition fixtures) is intentionally left to HL integration per brief scope.
