# Product, data and sustainability — local continuation (2026-11-16)

Owner-authorized program `STOCKLOOKUP_END_TO_END_PRODUCT_DATA_AND_SUSTAINABILITY_20261116`.
Exclusive executor: Codex; isolated branch `codex/product-data-sustainability-20261116`.
Starting source: `337590cdebc8f2a62939e3844d43ee8588e48f73`.
Native TPLUS milestone remains ACTIVE; its notes record this bounded Owner override.

## A — VERIFIED_STATE

November 16 Owner result PASS; 1,683 full-universe rows, 61 scoped rows, 10 owner-focus rows.
Source baseline `799243cc8ffb3e5e3189a93bcfb1252e0fbc52b1`; Consumer `a064584458427d8d2ff8a6625b653863204d168e`.
T+ guarded pre/post 327.124 / 560.542 s; combined 887.666 s. Child phases
319.394 / 547.553 s; peak private 1,272,004,608 / 1,303,752,704 bytes.
Feedback hashes `23f68254fc745013c93c0c685ba55b1d37ce749d05b572473138715e5fb2eab0`
and `122d560400e4d7a86274ca6c9f1e7bd33921ef4337187e90bb914d4e9c66f897` verified.
T0 `a62b2b5b829e0adf718b7a277ccc2a8989aea272086a8a61e5180a80608aa160`
raw hash, current fingerprint anchor, session, operation and source IID bindings agree.
The post pass is INCREMENTAL, one new T0, 44 fingerprint hits, zero source SHA bytes.
This is a passing released M1b session, not acceptance of unmerged PR258 or repeatability.
PR258 and PR267 were independently checked: both draft, open, absent from main.

D4a: IID same-file PASS; NDJSON and bundle same-file FAIL, hashes PASS.
Five delivery names and manifest file proofs PASS; manifest and brief are independent.
Across six names: 6,993,580,120 logical bytes and 4,599,877,632 NTFS allocated bytes,
counting each file ID once (FileStandardInfo allocation, not file size).
IID avoids 2,393,714,688 allocated bytes; delivery reuse misses 1,103,081,472 bytes.
Cause: `run_canonical_daily_operation` never forwarded the existing delivery switch.
The local correction forwards it. Existing immutable outputs are never relinked or rewritten.
Exact predecessor source is archived and peeled only by the historical verifier;
active source/capacity pins track the actual candidate. No memory threshold changed.

Documented rollback was prepared privately: both switches false, config SHA
`9ed88654a092977aec9cbe678c132695201c9e47bbc267eee332e82581b7bbf2`, with the current
receipt's config pin changed only. Do not restore the entire old receipt over later
source corrections. No production rollback or alias mutation was performed.

## PENDING_ACCEPTANCE

Validated candidate release and a genuine future new-output D4a acceptance require Owner action.
Do not relink the sealed November 16 delivery. No push/merge/deploy/Daily/publication,
production DB mutation, provider/financial authority promotion or strategy-policy change.

Host paths, complete measurements and continuation commands are in the private operator
report `product-data-sustainability-20261116`; repository documentation stays portable.


A validation: 35 focused D4a tests PASS. Broader source/host/retention/layout run:
188 PASS, 1 skipped, two missing historical-evidence setup errors, and one launcher
AST pin failure. The reviewed AST pin was corrected; all 32 affected layout/capacity
replay tests then PASS. Historical verifier and exact predecessor checks passed.
Native roadmap ON_TRACK with verified Git; compile and diff checks PASS.
Tests import the launcher under a mocked empty home to isolate the host's production
workspace binding; no Owner launcher was executed. The two absent historical fixtures
are the August 26 canonical P3F9B snapshot and September 21 exact-session snapshot.

## Claude takeover continuation (2026-11-16, after Codex quota exhaustion)

Executor: Claude Code (Opus 5.5); exclusive writer of both worktrees below since 19:24 +07
(Codex last write 19:03; Codex processes idle, no further edits observed).

Worktrees (branches have no upstream; nothing pushed):
- Producer `C:\Projects\StockLookup\worktrees\product-data-sustainability-20261116`,
  branch `codex/product-data-sustainability-20261116`, base `337590cd`;
  `a1b2a115` D4a canonical forward (Codex), `2d9f6bf3` reviewed PAT margins + cash labels (recovered).
- Consumer `C:\Projects\StockLookup\worktrees\consumer-research-margin-context-20261116`,
  branch `codex/research-margin-context-20261116`, base `a064584`;
  `b15b97a` dossier margin rendering + scope/document/currency binding hardening.

Verified:
- T+ Nov 16 receipts: run-log `stock_lookup_daily_20261116_160758.progress.jsonl` run `57f41e6c…`,
  feedback END work_elapsed 327.124 s and post-handoff END 560.542 s (887.666 s ≤ 900); result PASS.
  Child private peaks are taken from section A (not re-derived).
- D4a forward: absent config → all switches off; malformed → refuse; same switch reader as post-close.
  Unit-level only; live new-output acceptance PENDING_OWNER (next Owner Daily with switch on).
- Tests: 54 focused financial/D4a PASS; 133 preflight/layout/roadmap PASS (isolated HOME, 1 skip);
  Consumer 49 PASS (13 pre-existing skips: retained real handoff absent). Real Producer output for
  HPG/PNJ/FPT → 20 margins, 10 margin changes, all bind in Consumer and render.
- PR #258 (`3de44531`) and #267 (`f68b8042`) open/draft. Both overlap pin files
  (`config/owner_daily_capacity_qualification.json`, `config/daily_path_launchers.json` for #267,
  `tests/test_owner_daily_host_preflight.py`, `tools/verify_retention_reader_transition.py`):
  semantically complementary, textual pin re-resolution required at whichever merges second.
- Vietstock ZIP (`OneDrive/Desktop/NOTE AI/vietstock_scaleout_20261116.zip`, sha256 `96473073…083e`,
  7 XLSX, HPG/PAN/SSI/EVF/POW, 8,868 rows): research-only vendor extraction; not integrated
  (no PNJ/FPT; HPG already has reviewed official facts). Missing source archives not recreated.

Not started (deliberately): repeated-subtree NDJSON/IID dedup (needs writer/reader contract design;
NTFS LZNT1 scratch result 1,048,622,846 logical bytes, `logical_duplicate_reduction` 0, not a default);
P4 investment-product presentation; P5 module removals.

Next safe action: Owner reviews both branches; push/PR is Owner-gated. After merge, a live Owner Daily
with `reuse_immutable_delivery` on is the D4a acceptance gate.

## Continuation 2 (2026-11-16 evening) — P1–P5

Producer HEAD after this section's commit; Consumer `4dfc378` (on `b15b97a`). No push/merge/deploy.

- **P1 PARTIAL (candidate, release-gated)** `6f6aa5dd`: `stocklookup_core/evidence/record_subtree_codec.py`
  (`record_subtree_refs/v1`, per-record RFC 6901 refs for exact repeats >= 1 KB; legacy rows pass through).
  `build_delivery(full_universe_subtree_codec=False)`: no caller enables it, production bytes unchanged.
  Ticker extractor, market-gate quality and extract tool decode. Offline on retained 11-16 NDJSON:
  1,048,622,846 -> 392,036,587 bytes (-62.6%); decoded sha256 == original `11976dda…`; 0/1,683 line
  mismatches; encode 65 s, decode 31 s; 5-ticker lookup 11.0 -> 4.6 s with identical rows.
  Release preconditions: (1) `tools/run_owner_daily.py` M1 full-universe verifier must call
  `decode_record` (AST-pinned launcher transition; fails closed today if the switch were on);
  (2) Owner decision because the NDJSON is read directly by AI handoff consumers (refs are less readable);
  (3) one live Daily. IID dedup (same deepcopy source, `decision_identity` over expanded form) NOT_STARTED.
- **P2 COMPLETE** (Consumer `4dfc378`): report headings take scope from facts; cash conversion names the profit
  metric and the Producer relationship code in words.
- **P3 BLOCKED_BY_EVIDENCE**: Vietstock ZIP HPG cells match official reviewed facts 6/6 exactly
  (2025 + 2026-H1 revenue, PAT, operating cash). PAN/SSI/EVF/POW and HPG 9M/Q3 have no official qualified
  counterpart; vendor cells cannot be promoted. No integration; missing archives not pursued.
- **P4 COMPLETE (presentation)** (Consumer `4dfc378`): "Company-quality change" section — revenue/PAT growth,
  PAT margin pp, cash vs profit, supporting/counter evidence from Producer codes only, next comparable report
  to watch, and a note when Fundamentals has no growth input. PNJ: H1-2026 revenue +49.3%, PAT -34.7%,
  margin -3.64 pp now shown as counter-evidence beside balance-sheet-only IMPROVING.
- **P5 COMPLETE, 0 removed**: token-index scan (code, launchers, CI, docs; capacity inventory excluded) finds 6
  zero-non-test-reference modules, all recent offline operator tools with dedicated tests (candlestick,
  weekend research, D4 relink, D5 vault, VN30 replay, unreviewed quarterly intake). None removed.
- Tests: Producer codec/delivery/extractor/preflight/layout/D4a/pairing 185 pass (4 fail on absent retained
  operations-review data, pre-existing); Consumer full suite no new failures vs `a064584` (51 vs 52 env-only).
- Integration: P1 adds another `config/owner_daily_capacity_qualification.json` corrective and preflight-test
  block; PR #258/#267 both edit those files → pin re-resolution at merge (complementary, not conflicting logic).

## Release and codec completion (2026-11-16 night)

- engine #268 squash-merged `6c033c98` (CI 6/6); ai-research #21 squash-merged `a656f440` (CI PASS).
- Production fast-forwarded (no reset/stash): Producer `337590cd -> 6c033c98`, registry bytes unchanged
  `7df77ce3…`, capacity `source_matches` True; Consumer `a064584 -> a656f440`, clean. Rollback = ff-only
  is reversible only by an explicit Owner decision (`git reset --keep 337590cd` / `a064584`); not performed.
  `tools/sync_producer_release.py --rebaseline-from 58b42b66` refused `FREEZE_SYNC_INVALID_FREEZE:
  ARTIFACT_IDENTITY_MISMATCH` (the 10-26 freeze classifier vs current artifacts); the established
  ff-only path (registry not in diff, no untracked collisions) was used, as for #263-#266.
  HPG/PNJ/FPT propagation on production sources: 20 margins / 10 changes, all bound.
- D4a: deployed source forwards `reuse_immutable_delivery`; live acceptance PENDING the next Owner Daily
  (NDJSON+bundle one file id across operation/run dirs, SHA/identity unchanged). Rollback: both switches
  false + receipt pin `9ed88654…`.
- Codec: branch `feat/ndjson-subtree-codec-20261116` (worktree `worktrees/codec-release-20261116`),
  PR #269. Launcher M1 verifier decodes behind scoped transition; default OFF; activation needs M3
  admission + real Owner Daily. Offline: 1,048,622,846 -> 392,036,587 B; write 72.9 -> 176.9 s; decode
  36.2 -> 56.3 s; peak <= 86 MB; lookup 13.6 -> 3.9 s; decoded sha == original; encoded sha stable
  `7711d49a…`. Receipts: `T:\StockLookup\scratch\product-data-sustainability-20261116\codec-qualification-20261116`.
- IID: not extended (22 IID readers, 7 via shared loader; T0 seals bind IID identities).
- #258/#267 drafts now CONFLICTING with main: pin/transition files only (+ complementary
  canonical_daily_operation hunks for #267). Requalify each by rebasing on main, chaining its source
  transition newest-first ahead of the D4a canonical / codec launcher layers, recomputing AST and
  capacity digests, and a fresh CI run; T+ acceptance gates unchanged.
