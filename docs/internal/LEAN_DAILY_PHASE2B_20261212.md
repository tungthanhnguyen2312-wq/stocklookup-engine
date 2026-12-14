# Lean Daily Phase 2B — retained offline evidence

Baseline: current remote/Production release `b67682a9250553daee89d6269c00533e4bf748aa`.
Corpus: retained 2026-12-11, read only. All outputs use separate scratch. No Daily,
PIT, provider acquisition, Production environment or retained evidence was changed.
Antigravity remains Integration Owner; Codex is the Owner-delegated sole writer.

## Measurements

Sequential foreground measurements use the existing Windows Job implementation,
suspended child assignment, kernel accounting and a 5 GiB process/aggregate ceiling.
These are isolated component Jobs, not the Production Daily Job. Working set,
system pressure and retained heap are not inferred from private commit.

| Component | Baseline | Candidate | Change |
|---|---:|---:|---:|
| Observer Technical V2 adoption runtime | 10.535 s | 9.901 s | -6.0%; single-pair timing |
| Observer Technical V2 adoption peak Job commit | 249,761,792 B | 46,616,576 B | -81.3% |
| Liquidity parent + child retained/no-network replay runtime | 81.693 s | 9.943 s | -87.8% |
| Liquidity parent + child peak process commit | 1,214,963,712 B | 1,214,914,560 B | essentially unchanged |
| Liquidity parent + child aggregate Job commit | 2,134,233,088 B | 1,553,235,968 B | -27.2% |
| Liquidity batch children / total children | 17 / 18 | 1 / 1 | consolidation shares the child |
| T0 stream verification runtime | 130.050 s | 61.248 s | 2.12× faster |
| T0 verification peak Job commit | 343,609,344 B | 365,215,744 B | +21,606,400 B |
| Whole observer / whole Daily runtime and Job peak | not measured | not measured | Owner Daily still required |

The original 922.3-second observer and 6.665-GiB whole-Job profile predates released
optimizations and is not the baseline above. These savings are not added together
to claim a 45-minute or 5-GiB Daily. The measured Technical dictionary is a real
transient retention cost, not proof of the original 2.618-GiB observer spike's cause.
Liquidity timing isolates import/routing/recovery overhead: cached batches make zero
provider calls. It does not predict the duration of 3,366 live requests. The parent-plus-child replay uses the actual materialization functions and measures
the overlap caused by the parent routing snapshot. A child-only control measured
88.822 s versus 9.240 s and essentially unchanged individual process peaks.

## Parity and recovery

- All 1,492 accepted Technical contexts, skip counts, source references and serialized
  rows match. Context digest remains
  `ff32b884b22410df90ea8a2922707a3383ff68cb0e4e2f7bd2e20290532a4f9e`.
- All 18 liquidity JSON files (12,022,118 bytes) are byte-identical, including batch
  checkpoints and the consolidated artifact. Tests cover interrupted-batch recovery,
  conflicting session refusal and credentials surviving between batches without export.
- The 1,572,951,464-byte T0 snapshot verifies to the same complete result: header,
  snapshot identity, record count (1,683), validation status/reason and sealed closes.
  The existing 23 equality, Unicode, numeric and tamper tests pass.
- A first full Thesis replay omitted Technical context because its retained-root
  environment was missing. Its 365-second result is excluded from the comparisons.
  The accepted Technical measurement explicitly asserts 1,492 adopted rows.

The exact source transition and predecessor receipt archives are in
`tests/fixtures/lean_daily_phase2b_source_transition_v1.json` and
`tests/fixtures/lean_daily_phase2b_v1_sources/`. The controlling limits are unchanged;
`new_capacity_measurement=false` and `whole_daily_requalification=false`.

## Existing candidates

`35fa8d38` is reused, not rewritten. Its baseline verifier file is identical to the
current release's verifier file; targeted retained replay and equality tests therefore
apply to this release. Receipt invalidation follows the existing verifier-unit digest. The first run after
integration must re-prove old receipts; assess steady-state Daily timing after an
Integration Owner-managed bounded warm-up. This task writes no Production cache.

`a9efa497` adds bounded already-released-lane succession reconciliation. Its inherited
lease predicate already matches current main. The remaining legacy-lease defect was
the coordinator checkout's stale validator, not a missing new governance mechanism.
The coordinator receives the exact released validator, preserving succession history
and active-lane protection. The separate v2 succession candidate remains PAUSED at a forward checkpoint: its
roadmap/CLI edits lack a current capacity successor, while the capacity-file lease
belongs to Lean Daily. It is not opened as a release-ready PR. Integration must
sequence its separate capacity successor after Lean Daily; no owner history or
lease is deleted to bypass this conflict. Separate validation covers the existing 15
adversarial succession tests and 15 lifecycle cases. Production is not advanced.
