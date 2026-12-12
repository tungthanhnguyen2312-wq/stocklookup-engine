# Lean Daily Phase 2B

This is an implementation and compatibility successor, with no release or Daily
launch authority. Analytical policies, source rights, evidence fitness, immutable
session/T0 identities, L1–L9, and the capacity ceilings remain unchanged.

Technical V2 adoption quarantines individually verified contexts in a temporary
SQLite database with a 2 MiB cache. Nothing reaches the destination until the
complete source identity, session and stable fingerprint pass. Accepted contexts
are consumed in ticker order, preserving the context digest, source references,
skip counts and current-only knowledge boundary. Temporary resources close on
success or failure; invalid sources publish no partial rows.

Current Liquidity uses one foreground child for the existing 100-ticker batches
and consolidation. Routing input is decoded once in that child. The parent drops
its decoded snapshot after reading the denominator. Each batch retains its original
checkpoint, identity checks, worker limit, response lifetime and credential cleanup.
Only the minimal signing credential pair survives between new batches inside the
foreground child; it is never serialized or logged. Completed batches need no
credentials or network. A failed batch stops consolidation, and a subsequent run
reuses completed checkpoints. No resident worker or service is introduced. Parent
progress reports the batch denominator at entry and completed count on child return;
it does not fabricate intermediate completion counters.

T0 verification incorporates the existing `35fa8d38` implementation unchanged.
Canonical snapshot and record identity, count, validation reason precedence and
sealed closes must match the prior verifier. The verifier-unit digest still binds
the receipt reader's exact source bytes: old receipts and fingerprint anchors miss
after this change and are rebuilt through normal verification. No historical receipt
adoption, verifier bypass or T0 rewrite is permitted.

The capacity successor conserves the exact prior receipt and source archives.
The source transition records both previous and active E4 V1/V2 digests. Historical
source peeling is diagnostic only; current execution keeps its new code identity,
and cross-version or changed-input receipts are ineligible. Mixed or tampered
sources fail closed. The new component measurements do not qualify a whole Daily.

See [retained evidence and measurements](internal/LEAN_DAILY_PHASE2B_20261212.md).
