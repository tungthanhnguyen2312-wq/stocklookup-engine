# Phase 0-D — valuation-context copy dedup (2026-12-05)

## Finding (measured on Production, session 2026-12-04)

`current_research_valuation_context_artifact.json` exists three times per session under
`retained-evidence/operations-review`, each 565,471,780 B with identical SHA-256 (`65C0F1B1…`),
and each an independent file (no hardlink):

1. `financial-analysis-product-v2-20261204/` — primary (Financial V2).
2. `daily-research-session-operations-v1/2026-12-04/<operation>/` — written by
   `canonical_current_product_projections.materialize_and_write_current_product_projections`.
3. `current-corporate-product-projection-v1/2026-12-04/<sha>/2026-12-04/` — same writer, called by
   the post-handoff presentation projection.

## Change

Copies 2 and 3 are encoded and validated exactly as before. When the primary exists on the same
volume, the target does not exist yet, and size and SHA-256 of the encoded bytes equal the primary's,
the target is created as a hardlink of the primary, then re-verified (primary identity unchanged,
same file id, same digest). Any other case or any error publishes the encoded bytes as an independent
file (previous behaviour). Paths, bytes and readers are unchanged; the projection result reports
`evaluated_valuation_copy` = `SHARED_IDENTICAL_PRIMARY` or `WRITTEN_INDEPENDENT`.

## Equivalence and retention compatibility

- Byte equality is proven per write by SHA-256 of the encoded copy against the primary.
- All writers of these files publish by atomic rename, so a later rewrite of either name replaces
  that name only; the other keeps its bytes (tests cover rerun and existing-target cases).
- The file is not an immutable-delivery family member (`DELIVERIES`), so no read-only attribute is
  applied through the shared file.
- Hardlinks are already used by D4a delivery reuse; LZNT1 sealed-session compaction fingerprints
  files by volume and file id, which a shared file satisfies (compressed once, both names benefit).
- Historical sessions are untouched.

## Expected effect

About 1.13 GB less written per session (2 × 565 MB), no added peak memory (same encoder and
validator; two extra streaming SHA-256 passes over the primary and the link). LIVE measurement at
the next Owner Daily: `fsutil hardlink list` on copy 2 shows the primary.

## Capacity successor

`phase0d_valuation_context_dedup_corrective`: compatibility-only pin update for
`canonical_current_product_projections.py`; no new measurement, bounds or thresholds. It is the first
standard successor peeled by `tests/_capacity_receipt_chain.py`.
