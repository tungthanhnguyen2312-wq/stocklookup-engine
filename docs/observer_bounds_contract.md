# Phase 0/1 observer resource bounds

Scope is the non-voting K18 observers and K19 feedback. No change to launch,
admission, deadlines, publication authority, market data or calculation policy.

## Interpreting the December 17 evidence

The Daily child's peak private commit is its Windows PeakPagefileUsage (at least
current private bytes). Peak Job commit covers the child's immediate Windows
Job, including its members. These are high-water marks, distinct from peak
working set. Both reached 7,550,066,688 bytes between the Volume V2 and Thesis
BEGIN events. The process was already resident at about 2.86 GB RSS before
Volume. The host recorded runtime_capacity_guard_required=false. The reported
7 GiB process and 8 GiB aggregate profile values therefore do not prove a
kernel limit was crossed. Thesis and feedback are separate subsequent children.
Feedback still has its own 2 GiB process limit and 1,200 s total deadline.

## Velocity and volume

Daily consumes each eligible projection in ledger order. For each ticker and
axis, the last five valid observations per policy epoch supply all existing
windows. Total observations, valid counts, first/last sessions, all transition
counts and the two most recent valid epochs preserve the entire prefix,
including gaps and returns to a previous policy. The writer incrementally
hashes the whole canonical object while emitting native pretty JSON and
backfills the fixed-width identity before immutable publication. The inventory
and session list still grow with depth. The record history is never collected
in Daily memory. The legacy full-object API remains available for replay.

Exact-session readers of large artifacts verify every record against the full
identity before using the selected rows. A session projection is checked again
for mutation and session mismatch at the flow boundary. Volume reads dates
from a single read-only SQLite transaction, builds the full qualified flow
series per instrument, and drops raw technical contexts once views are ready.
Volume hashes the native body record by record, including all aggregates.
Both observers request transparent NTFS compression on new temporary files
only. Unsupported storage still receives identical JSON. Existing evidence is
never compacted or replaced by this path.

The velocity discovery callback changes a verifier-covered file. The old
discovery API accumulated every qualified snapshot before returning. The next
cold pass must revalidate T0 projections. No receipt or fingerprint exemption
was introduced. The December 16 cold pass took 2,559 s. Duration on this candidate remains unmeasured.

## Feedback

The package relocations invalidated file-based cache keys. On December 17 the
last T0 receipts appeared around 19:29:42, about 17 minutes after the feedback
child started. Only 16 matching projected input files were available after the
timeout versus 61 for the earlier projection. Discovery, evaluation and
publication share one deadline.

The capacity successor pins the new three-module projection digest. Only the
two reviewed predecessors may contribute a V3 sidecar. The raw source digest,
projection, count, file size, line boundaries and byte digest must match. Each
decision identity is checked on decode. Discovery supplies session, provenance
and temporal qualification afresh. Eligibility, chain evaluation, settlement,
partition dependencies, canonical ordering and publication identity are
unchanged. No prior outcome is admitted on projection equivalence.

The original T0 reuse verifier also had a code-wide cache key. Only an exact
positive B5 proof with the original memo key and verified decision count may
be used by this pinned successor. The key includes the raw snapshot and
origination index digests. Changed bindings or unrecognized code take the
ordinary verification path. This exception does not apply to E4. The
aggregator shares equal diagnostic fields within a session while retaining a
distinct health entry per decision. Evaluation and aggregation objects are
released before publication. Immutable packs belong with the output family,
independent of the derived state cache.

## Local acceptance boundary

December 17 offline, Windows, separate processes. Replaying verified axes
from 8 and 32 retained sessions yielded native files byte-identical to
f65d72a3. Peak private MiB went from 202.6 to 80.5 and 694.0 to 82.0.
Wall seconds increased from 9.87 to 12.55 and 33.39 to 49.13 respectively.
The complete 62-session stream used 92.8 MiB and reproduced the retained
104,346 rows byte for byte. A full verification read held 1,683 current rows.
The V2 verification and rewrite also reproduced all 1,683 records and the
original bytes. In scratch these two files used 1,002,471,424 allocated bytes
versus 2,122,216,626 originally. These measurements exclude cold T0 discovery,
the live Volume build and other resident Daily stages.

Live acceptance needs a subsequent authorized release and genuine Owner
Daily. Verify a cold projection rebuild then warm reuse, unchanged session
binding, counts and identities, per-stage process and Job high-water marks,
feedback completion and readback under the ordinary policy, and actual
allocated bytes on the target filesystem. No whole-Daily capacity
requalification or deployment is implied.
