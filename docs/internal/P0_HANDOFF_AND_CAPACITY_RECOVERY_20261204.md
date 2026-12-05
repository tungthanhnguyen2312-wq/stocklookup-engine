# P0 Handoff and capacity recovery — local corrective checkpoint

Owner directive: HEAD LEADER SUCCESSION & CONTINUE P0, 2026-12-04.
Scope: local implementation, finite retained-only validation, local checkpoint.
No push, merge, deploy, corrected Production Handoff publication or Daily launch.

## Native succession and admission

Owner appoints Head Leader and Integration Owner as transferable roles. The existing
native transfer changed recorded predecessor Claude to successor Codex, revision415
→416, from exact clean coordinator HEAD a7584250b6f912ce2f5043360b7ce7abeb93d644.
There were no predecessor ADMITTED/ACTIVE/PAUSED/REVIEW_READY lanes. Both unrelated
COMPLETE_LOCAL lanes kept their states, agents, checkpoints, worktree heads and leases.
Legacy state and history prefixes were conserved. Succession checkpoint a500d7dc
also corrects the coordinator's stale active-role note. No direct native JSON edits.

P0 lane STOCKLOOKUP_P0_HANDOFF_AND_CAPACITY_RECOVERY_20261204 was admitted at417
and activated at418 using the current released native CLI with explicit coordinator
repo/state paths. DEV branch fix/p0-handoff-capacity-20261204 starts at exact reviewed
main bd6ad4142463ea19bcc1c3cd758bc49c4b47ce9a. Scope/leases are exact-file declarations;
Production and its protected session-input registry were not implementation workspaces.

## P0-A — functional corrective implemented; isolated Consumer acceptance

Root causes in the existing private publisher:

1. Recursive contains_raw_export at the mixed-document root conflated unrelated
   analytical observations with imported provider tables; the retained Brief had222
   matches including temporal observations and integer reference-window counts.
2. Granted headline basis summaries did not have the atomic method_id/value shape
   recognized by the old allowlist.
3. Some compact method copies lost rights/operand provenance while preserving values.
   A provider name alone cannot restore their export rights.
4. Whole-file placeholders were still assigned READY_FOR_AI.

[Publisher](../../stocklookup_core/research/ai_handoff_publication.py) now validates
supported independent metadata at the private transport boundary; global acquisition/
public raw-export guards remain unchanged. Fixed-schema headline summaries require
the reviewed private grant and source references. Compact copies need an exact
same-record match to a full granted method; otherwise only that optional method
copy becomes status-only. Unknown/raw provider subtrees remain denied.

The v1 Bundle projection binds original bundle/manifest hashes and withheld fragment
locations; its manifest binds the new Bundle bytes. Parent operation, Producer,
financial source and IID identities remain provenance. Source bytes and self-identifying
Brief bytes are never rewritten. Self-identifying unsupported projections refuse.

Required unavailable or malformed content cannot proceed to publication. Declared
modern bundle/manifest/Brief checks cover session, source and content identities,
source-file hash, watchlist usability and required withholding. Current sessions
from2026-12-02 cannot downgrade to pre-schema transport. Old false-ready receipts
with required withholding cannot be remotely certified. This does not rewrite old builds.

### Retained acceptance

All02/12,03/12,04/12 original published Bundle and Brief stubs were independently
confirmed198 bytes, same SHA256 e351a4c1b88b4fde18328d13bfc7ea3b5c04fe24ad9b61d11dea4fd3813c64c8.
Existing Consumer failed the original04/12 package first at DAILY_BRIEF_LINEAGE_MISSING.
The prior review's DAILY_BRIEF_CONTRACT_UNSUPPORTED was a later, not first, refusal.

The corrected04/12 immutable candidate is handoff_build_98b661006b80cc4065d4f142634d84ec1870631ee3a716cb91a72ab0f0971463.
Actual production Consumer load_published_ticker_briefs accepted HPG/SSI in an isolated
fixture, with include_official_annual_metrics=True: both Bundle and Brief were read and
hash/session/lineage validated. No Consumer source change.38 optional compact copies
without sufficient local proof were withheld; fully granted methods and unrestricted
content remain available. Brief and all original retained source files are byte-preserved.

Candidate projection source Bundle SHA256:
831a28b9082f8ae32b341bb27f9153ba59a817312ed9fbc0ff710b49869bcd37.
Projected Bundle SHA256:
2ee37232afc781115feb584ed724eccef549230a524bacb799f49943a13bde22.

Finite acceptance under enforced1.5GiB process AND aggregate Job limits,120s deadline:
wall 24.722s; process peak RSS 670683136B;
peak private 736141312B; aggregate Job private-commit peak
736141312B. No allocation-limit event;
immediate child and whole tree reaped. Enforced ceiling is not the measured peak.
These are package/Consumer measurements, not whole-Daily capacity qualification.

## P0-B — BLOCKED_EVIDENCE; fail-closed profile retained

Actual04/12 IID size2,475,560,867B exceeds qualified2,468,596,284B by6,964,583B.
At the reviewed Production baseline, source pins match; actual preflight evaluation
falls back to LEGACY_IID_MODEL: physical READY≈9.979719GiB, commit READY≈19.959439GiB.
This is a next-launch risk, not proof the next Owner Daily will fail.

A bounded experiment reused the existing artifact_stream reader on the exact IID,
all 1683 records, verified canonical content identity
integrated_investment_decision_product/v1:280dea53cef21dcb327747ea6d1a2208a77b416190b19edb228813a2efa61163.
Enforced1.5GiB process/aggregate Job,120s deadline; wall 82.096s;
peak RSS 82202624B, peak private 65839104B,
aggregate Job peak 65839104B;
whole tree reaped. Physical/commit headroom before/after is retained in the external
CAPACITY_STAGE_RESULT receipt. No graph, raw financial statement or Daily was rebuilt.

This verifies a reusable reader seam only. It does not cover resident analytical graphs,
Producer delivery, restage, Owner parent publication or whole-Daily resource peaks.
Successful04/12 Daily telemetry lacks aggregate Job private-commit peak. Consequently
neither a higher IID bound nor a new READY resource profile is certified here.

No capacity receipt, byte bound, threshold, pagefile, codec or Daily entrypoint was changed.
The publisher change intentionally leaves the candidate's exact capacity source pin
unmatched. Release is BLOCKED pending separately reviewed source-transition compatibility
and safe current-scale capacity qualification. Do not repin merely to make READY.
No claimed time/RAM saving for a production integration was inferred from the reader test.

## Validation and boundaries

Focused rights/publisher/P0 and fail-closed capacity regressions are recorded with exact
source hashes in the external P0_FINAL_TEST_RECEIPT and log. The incident fixture now
carries valid self-identifying Brief contracts and synthetic ticker rows instead of
exempting malformed modern fixtures from validation. No full repository suite, full
Daily benchmark, acquisition, new BCTC research or P1/P2 implementation.

## Release and same-session successor

P0-A is a local functional candidate, not a release. P0-B remains blocked. Overall
RELEASE_NOT_READY; native local review/checkpoint never grants runtime authority.
After required capacity/source compatibility and release review, create a NEW immutable
04/12 build from the original sealed operation plus explicit sidecar cutoffs. Preserve
old builds and all T0/PIT evidence. Existing same-session successor publication must
use the governed publisher after authorization; do not manually edit Production LATEST.
Isolated fixture commits used for acceptance are test evidence, not Production publication.

Protected26/10 PENDING_INPUT_FREEZE and Production Git diff are conserved; exact final
hashes, both checkpoint heads, native receipts and process state are in the external handoff.
STOP after the bounded local checkpoint. No background process or automatic successor.

## Antigravity Continuation — P0-B Resolution (2026-12-04)

- **Native succession & scope:** Antigravity succeeded Codex via `--transfer-integration-owner` (`revision 420`), activated P0 lane (`revision 421`), and amended lane scope (`revision 422`) to admit `tools/verify_retention_reader_transition.py` and `tests/test_record_subtree_codec.py`.
- **`OWNER_PARENT` handoff verification corrective (`tools/run_owner_daily.py`):** `resolve_m1_handoff_authority` now streams `integrated_investment_decision_product` (with `_ProjectionDigest` compact SHA-256 verification and `_verify_m1_projection` compatibility). Under enforced `7 GiB` baseline -> `1.5 GiB` candidate Job limits, `verify_retained_daily_brief_for_handoff` fell from `249.173s` / `3,794,198,528 B` (`3.534 GiB`) private+Job commit (`3.240 GiB` WSet) to `211.73s` / `757,538,816 B` (`0.706 GiB`, `-80.0%`) private+Job commit (`552,370,176 B` / `0.514 GiB` WSet), with exact `verify_result` parity (`sha256: f6965b45d9c7a1452cfd63b39500b447684c42b7c9fe3aa418a4d667884242b2`).
- **Bounded `2,475,560,867 B` presentation + restage qualification:** Isolated retained replay on `2026-12-04` (`raw_sha256: 90f1607182df1d25bb3d70a4b9dac44a9e332afc7b6205ab008b4efe2b03dafc`, Zero Production writes) passed under enforced `7 GiB` process + aggregate Job limits:
  - Standalone (`0` caller): `473.004s`, `5,036,204,032 B` (`4.690 GiB`) private+Job peak, `COLLECTED` + `RESTAGED` + `PATCHED`.
  - With `2 GiB` (`2,147,483,648 B`) held caller data: `562.623s`, `7,189,733,376 B` (`6.696 GiB <= 7 GiB`) private+Job peak, zero limit events, whole tree reaped, byte-identical emitted outputs. (Workstation physical RAM started below `8.25 GiB` at `4.294 GB` / `2.649 GB`, dipping to `291.5 MB` / `549.6 MB`; the actual retained `2026-12-04` guarded Daily `stock_lookup_daily_20261204_160913` ran at `10.536 GB` pre-launch physical headroom with `DAILY_CHILD` peak RSS `6,923,206,656 B`.)
- **Source-transition compatibility & finite admission (`tools/check_owner_daily_host_preflight.py`, `tools/verify_retention_reader_transition.py`, `config/owner_daily_capacity_qualification.json`):** Archived `bd6ad414` bytes under `tests/fixtures/p0_handoff_capacity_v1_sources/`, bound `tests/fixtures/p0_handoff_capacity_source_transition_v1.json` preserving `e4_v2_code_digest = 788006c176614dfd2f927ce35125ba65299a380ff6cfdf289dacc9c0c719c719`, and qualified `P0_RECOVERY_TREE_QUALIFIED_IID_BYTES = 2475560867` under `BOUNDED_RESTAGE_AND_STREAMING_HANDOFF_UNDER_SEVEN_GIB_TREE_20261204` (`+1 B` or tamper fails closed to `LEGACY_IID_MODEL`). Local DEV checkpoint only; no Production deploy or release authority granted.
