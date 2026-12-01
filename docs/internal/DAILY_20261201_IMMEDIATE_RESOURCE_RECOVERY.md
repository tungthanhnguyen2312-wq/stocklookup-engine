# December 1 immediate resource recovery

Milestone: `DAILY_20261201_IMMEDIATE_RESOURCE_RECOVERY`. No product development
or successor starts. Only the Owner launches Daily.

## Actual host preparation

The Owner's second attempt (`stock_lookup_daily_20261201_165336.log`) observed
9.188 GiB physical against 9.25 GiB READY and stopped before acquisition.
The new job initially observed 8,164,200,448 physical bytes available while Codex
was open; commit used 8,711,479,296 / limit 38,334,193,664 bytes, available
29,622,714,368. No Chrome, IDE, or leftover Python worker was running. Node and
Codex helpers belonged to the current application, rather than abandoned jobs.

One finite working-set reclaim pass for the SID-verified current-user Codex GUI,
Search/WebView and Intel tray, then a separate pass for other current-user GUI
caches/helpers, preserved every process and its memory contents. No Windows
service, security process or driver was terminated or reconfigured. The current
Codex continued running. After settling, physical available was 9,215,627,264
bytes, a net increase of 1,051,426,816 bytes (about 0.98 GiB). This still did not
satisfy 9.25 GiB; it was not reported as READY. Working-set sums were not treated
as reclaimed physical bytes. Commit/pagefile policy was unchanged. Such paging
is reversible and does not itself guarantee future admission.

## Allocation defect and smallest corrective

The November-30 guarded Daily's RSS peak rose to 6,821,167,104 bytes at the final
presentation/restage interval. Producer seal had reached only 4,699,131,904 RSS.
The runtime coherence checks used `_load` (`read_text` + `json.loads`) for the
roughly 306-MB served Workspace, retained that graph, and loaded its declared
physical source again. Those two boundaries consume only root identity/session
fields after checking SHA-256 over every byte. The restage already verifies the
full Workspace content identity before promotion.

Both metadata consumers now use the existing `_load_workspace_header`, which
parses and discards every card. An end-of-input check also rejects trailing data.
The full content-identity validation before restage, complete file SHA checks,
declared-source identity/session checks, Screener/Home binding, atomic promotion,
rollback and all analytical fields remain. No capability is removed or weakened.

## Bounded real-scale evidence

All experiments are retained-only, deny network and writes outside new scratch
directories, use the native process/tree guard and runtime reserves, have finite
deadlines, and confirm whole-tree reap. No Daily kernel, acquisition, historical
T0 generation or Production runtime mutation is invoked.

- Full presentation replay at the exact 2,468,596,284-byte IID / 1,683-record
  scale completed in 315.52 seconds, 4,934,737,920 process private / 4,935,589,888
  Job peak, no limit events; original IID raw hash unchanged.
- Restage before/after held the same additional **2 GiB of nonzero caller data**.
  Baseline private peak **4,232,077,312** bytes; corrective **3,154,464,768**
  bytes (1,077,612,544 bytes, approximately **1.004 GiB**, lower). Corrective Job
  peak 3,155,337,216 under the stricter 7-GiB aggregate maximum; 36.31 seconds,
  no limit events, tree reaped, source inputs unchanged.
- Restaged Workspace, Screener, Home summary, Cockpit and bundle manifest bytes,
  and returned analytical result are identical between baseline and corrective.
  Operational observability logs have different timestamps/paths and are excluded
  from byte parity. They are not analytical/evidence artifacts.
- An additional full presentation qualification retains the same **2-GiB caller
  allowance** under a 7-GiB aggregate Job: **7,085,731,840 process private /
  7,086,587,904 Job peak**, no limit events, all 1,683 records and identities
  preserved, original IID raw hash unchanged, tree reaped. Minimum available
  physical was **2,567,069,696 bytes**, above the unchanged 1-GiB reserve;
  321.86 seconds. No whole-Daily measurement is claimed.

## Capacity and deployment boundary

The finite exact-source profile keeps the IID limit **2,468,596,284 bytes** and
now requires the kernel to enforce **7 GiB for the entire Daily child tree**,
including descendants, rather than the previous 8 GiB. Per-process maximum stays
7 GiB. The physical budget is the full aggregate maximum + 0.25-GiB Owner +
1-GiB runtime reserve = **8.25 GiB**. Commit READY stays **10.25 GiB**, and the
existing 1/2-GiB physical/commit runtime floors stay mandatory. The old measured
8.202-GiB envelope and original scale cap are not extended.

The launcher propagates the qualified aggregate maximum to the existing guard;
an unsupported ceiling refuses. Missing/malformed new qualification keeps the
older conservative profile. Changed source or larger IID keeps legacy admission.
This is stronger containment backed by bounded current-scale measurements and
the retained guarded November-30 Daily, not an arbitrary threshold reduction or
live acceptance claim. No source/evidence authority is promoted.

One exact source successor archives the preceding runtime, launcher, preflight,
launcher-inventory and verification bytes. Earlier receipts/archives are preserved.
Exact-head review/CI and successful post-merge CI precede native Production
fast-forward with the original dirty-registry/frozen-input inventory intact.
Final host READY, head/pin verification, before/after readings, process inventory
and clean job-process shutdown are retained in the local incident report.

Validation additionally checks negative admission/invalid-ceiling cases, the
required seven-GiB argument at the actual Owner guard call, unchanged analytical
bytes, Workspace SHA/session/identity/tamper/trailing-data checks, rollback and
complete historical source-chain reconstruction. Four unrelated August/September
retained-fixture cases lack their original local data and are explicitly
deselected, never represented as passing. The new recovery tests and bounded
coherence checks are included in hosted CI.
