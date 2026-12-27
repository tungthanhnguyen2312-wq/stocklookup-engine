# Owner Daily One Click

## Daily use

At or after about 16:30 Asia/Ho_Chi_Minh, double-click `Stock Lookup Daily.cmd` on the Desktop.
It safely fast-forwards a clean Producer checkout, runs Canonical Daily, verifies retained
completion evidence, commits only the governed session registry when needed, and publishes the
compact private AI handoff, verified on the remote for the exact session.

That is the default, **CORE + PRIVATE AI** (five phases). It does not publish the Dashboard, build
the Personal Action Center or open the Owner view; the result reports those as `NOT_REQUESTED` and
names the last Dashboard session found in the local Dashboard checkout.

**FULL PUBLISH** is the Owner's explicit request, through the same launcher:

    "Stock Lookup Daily.cmd" --full-publish
    "Stock Lookup Daily.cmd" --full-publish --replay-completed-session YYYY-MM-DD

The first form on the same day as a completed CORE + AI run resumes that session; the second
publishes an earlier completed session. Neither reruns Canonical Daily nor creates a new T0.
(`tools/run_owner_daily.ps1 -FullPublish` is the equivalent front door.)

## Deferred tactical shadow collection

CORE + PRIVATE AI defers the tactical A/B observer. A fresh FULL PUBLISH runs it in the
original position. A completed-session resume stays on the publication path. To collect
the observer separately from retained inputs, use the existing runner with a private
shadow store when the Daily and capture writers are idle.

The November 13 trace measured K2–K4 904 s (including about 667 s in liquidity batches),
K6 740 s, K7–K8 658 s, K9 49 s, K10–K12 174 s, K13–K14 250 s, K15 342 s,
K16 880 s, K17 under 1 s, K18 2,012 s, K19 471 s, and K20 plus final recording 236 s.
K13 feeds the handoff and current Thesis lineage. K15 binds the cohort and pre-handoff
feedback. K18 feeds K20 and the private presentation attestation, which the Owner completion
gate requires. K19 evaluates newly mature outcomes after today's T0 becomes discoverable.
K16 has its own retained store and no downstream decision or handoff input. Holding the
recorded remainder fixed, omitting K16 projects 5,920 s Canonical elapsed from 6,801 s.

```powershell
python tools/run_tactical_reversal_prospective_shadow_collection.py --retained-evidence-root <retained-root> --store-root <private-shadow-store> --session YYYY-MM-DD
```

## Compact private research

Use the resolved, sealed operation directory under
`operations-review/daily-research-session-operations-v1/<session>/<operation-digest>`.
The command reads the retained Brief, product, Opportunity Queue, and available screener
and Thesis evidence. It emits `market.md`, one Markdown file per requested ticker, and
`research.json` with input digests and source identities. Omit `--tickers` for a market-only
projection. Up to 12 explicit ticker arguments are accepted.
The Integrated Decision supplies the ticker's current research posture. The separate
tactical card preserves its classifier labels, horizon and triggers even when they
differ from that posture. The JSON tactical card identifies this scope alongside its
retained fields.

```powershell
python -B tools/build_owner_compact_research.py --operation-dir <sealed-operation-dir> --session YYYY-MM-DD --tickers HPG KBC FPT --output-dir <private-output-dir>
```

For reviewed financial research add `--reviewed-packet`, `--packet-sha256` and
`--source-map` as described in the [reviewed packet procedure](internal/FINANCIAL_EVIDENCE_INTEGRATION_20261113.md).
The earlier-session cutoff and document digest checks apply before any output is written.
The Markdown and JSON are private, non-voting read models with no publication step.

## Launcher routing

The Desktop file should contain only a call to the Producer's own launcher, which keeps no
PowerShell host resident during host admission or the Daily:

    @"T:\StockLookup\production-v1\stock-core-private\tools\run_owner_daily.cmd" %*

`tools/run_owner_daily.ps1` remains a forwarding front door to the same Python host.

While the Production registry retains a pending input freeze, the launcher does not fast-forward;
the checkout must already sit at `origin/main`. An operator brings it there beforehand with the
guarded `tools/sync_producer_release.py` source sync, never with `reset`, `stash` or `rebase`.

## Who starts Daily

The Owner's click on the Desktop launcher, or one Windows task at 16:15 Vietnam time on trading days that calls the same
launcher. The Owner authorized the task on 2026-12-27; whether it is active is stated in
[ACTIVE_STATE](ACTIVE_STATE.md) section 2. The click always remains available, and a completed session is not run again.

The task starts work only when the capture is finished and the source is in sync. A powered-off laptop cannot start it;
it resumes when the computer is next on, within the same evening. Coding agents never launch Daily themselves and do not
ask the Owner to free RAM for development work. The memory thresholds, pagefile policy and the launcher stay unchanged.
See "Daily launch" in [AGENTS.md](../AGENTS.md).

## Green result

`FINAL STATUS: PASS` means the remote AI handoff is `READY_FOR_AI`.

## Red result

Send the displayed failure summary and log path to ChatGPT. Do not run two Daily writers at once,
and do not manually push generated files while the launcher is running.

## If the console was closed or the machine slept mid-run

A hard terminal close cannot run any cleanup code, so it can leave the run without a final
`result.json` -- `FINAL STATUS: INTERRUPTED` / `REASON: NO_RESULT_FILE_WRITTEN` on the next
launch (see the script's own handling of this above). Just double-click the launcher again.
Since `CANONICAL_DAILY_OWNER_PUBLICATION_RESUME_AND_PRESENTATION_JOIN_V1` (2026-09-22), the
workflow keeps its own durable journal (`operations-review/owner-daily-journal-v1/journal.json`)
written at each stage as it happens; if Canonical Daily itself had already fully completed for
that session before the interruption, the next run resumes publication straight from there --
it does not reacquire market data or re-run Daily Producer. Nothing to do manually; this is
automatic and requires no flag. The journal only ever resumes a session that matches what an
ordinary invocation would intend right now (today's session) -- an interrupted or even fully
COMPLETE journal left over from an OLDER session is never silently replayed as today's Daily;
that older run is superseded and a fresh Daily starts, with a note about the abandoned run
printed to the console/log (2026-09-22 corrective pass).

Since the same corrective pass, `stocklookup.ps1 daily` run with no extra flags -- the exact
command above -- shares this identical journal/resume machinery with the desktop one-click
launcher (both now call `tools.run_owner_daily.run_workflow`). There is only one production
Daily workflow; the two launchers are different front doors onto the same code.

## Keeping the Producer checkout Daily-ready

- Primary `main` should normally sit exactly at `origin/main`. Development happens in isolated
  worktrees (`worktrees/...`), never as loose commits on the primary checkout.
- Investigation or exploratory commits must not remain on primary `main` overnight. If Daily
  reports `UNSAFE_GIT_DIVERGENCE`, integrate or archive that work onto a branch and repoint `main`
  to `origin/main` before rerunning Daily -- never `git reset --hard` or `rebase` to force it.
- Retained runtime/evidence files that Daily itself generates (e.g. `data/dnse-foreign-flow/`,
  `data/market_raw_lake/`) are expected to sit untracked inside the checkout when no separate
  runtime root is configured. They do not make the checkout dirty and Daily will not block on them.
- Any *other* untracked file -- a stray script, a new module, a config override that hasn't been
  reviewed and committed -- still blocks Daily with `RELEASE_CHECKOUT_DIRTY` /
  `UNSAFE_UNTRACKED_CHECKOUT`. Commit it, remove it, or move it out of the checkout.
- A refusal now names exactly what is wrong: `TRACKED_DIRTY` (edited/staged tracked files),
  `UNSAFE_UNTRACKED` (unreviewed untracked files), or `APPROVED_RUNTIME_UNTRACKED` (informational --
  never the cause of a block). No log archaeology should be required to tell which one blocked.
- A provider/data blocker (e.g. a missing retained input or an exhausted rate budget) is reported
  separately from a checkout problem -- see the failure code's own prefix
  (`FAILED_PREFLIGHT_RETAINED_EVIDENCE`, `FAILED_PREFLIGHT_RUNTIME`, etc.) rather than
  `FAILED_PREFLIGHT_PRODUCER`.


## Phase 2 progress and clean owner view (2026-10-07)

Canonical Daily reports `PIPELINE_CHECKPOINT_PROGRESS`: completed logical transitions / 13.
This percentage is **work checkpoints, not elapsed-time completion or a probability**. The
fixed execution-order IDs and measured October 7 gaps are in the existing
[telemetry acceptance handoff](internal/owner_daily_progress_post_merge_acceptance.md#phase-2-v2-corrective--2026-10-07).
An acquisition reused from retained exact-session evidence completes its checkpoint after
Phase B passes. It displays `DNSE: dùng lại dữ liệu phiên đã hoàn tất`; request work is not
invented. DNSE request and observed-coverage percentages have their own denominators.
T0 record construction and retained-session verification also show their own natural counts.

The nine-row console reads structured state, checkpoint counts, current Vietnamese task,
and observed elapsed time. At narrow widths the count precedes the task. Unknown ETA is
`ETA: chưa đủ dữ liệu`; a historical phase estimate, when available, is independent of the
checkpoint count. There is no checkpoint-derived ETA, background heartbeat, or elapsed-time
percentage. Foreground subprocess observations and natural callbacks show new activity;
long indivisible in-process work can leave the last observed elapsed/task unchanged.

Opening the local Markdown view is convenience-only. A detached Windows helper uses the
owner's current default file association with all three standard streams sent to DEVNULL,
closed inherited handles and no Daily console. A launch failure is a warning; it cannot
change Daily PASS. The launcher still reaches `Nhấn Enter để đóng`.

Telemetry has no analytical authority and enters no analytical, T0, capture, Producer,
operation, Dashboard, AI handoff, or Action Center content identity.

## Interrupted Producer push

A completed-session replay can recognize one unpublished Daily state commit directly above
freshly fetched `origin/main`. Admission requires the exact Daily commit message, only the
registry path, additive rows for the same session in both ledgers, unchanged existing rows,
and canonical completion evidence. Remaining registry changes must independently qualify
as governed unsealed input freezes. Publication retries the existing commit with a normal
push and reads back the remote SHA; it does not create a duplicate Daily commit or run
analytical processing. Unrelated commits, modified existing registry rows and divergence
still fail closed.
