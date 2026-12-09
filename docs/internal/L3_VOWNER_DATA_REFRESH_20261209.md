# L3 — V-OWNER Data Refresh Decoupling (2026-12-09)

## Prior milestone status

- **L1 (`#332` / `ef03d4d5`)**: `RELEASED`; `LIVE_ACCEPTED` pending next Owner-launched Daily.
- **L2 (`#333` / `e6bb276e`)**: `RELEASED` (275 VSDC records retained in `T:\StockLookup\production-v1\retained-evidence\data\official-evidence`); `LIVE_ACCEPTED` pending next Owner-launched Daily.

## L3 objective and design

L3 decouples mutable V-OWNER financial data snapshot selection from Git-tracked source
qualification so the Owner can refresh Vietstock Finance exports routinely without changing
repository `HEAD`, editing tracked files, or creating a new capacity successor.

1. **Source-pinned contract & fallback (`config/vietstock_owner_research_snapshot.json`)**:
   keeps executable code, extractor version (`vietstock_owner_export/1.1.0`), `V-OWNER` rights
   grant (`HL_OWNER_20261129_VIETSTOCK_OWNER_ACCOUNT_PERSONAL_RESEARCH`), non-PIT clock
   (`VENDOR_DATES_ONLY_NOT_PIT`), seed fallback hashes (`rows_sha256`, `facts_sha256`), and
   enforced `resource_limits` source-pinned in Git.
2. **Mutable pointer + immutable retained store (`<retained_root>/operations-review/vietstock-owner-research-v1/`)**:
   - Each snapshot is stored immutably by content hash `<rows_sha256>/` (`manifest.json`,
     `observations.jsonl`, `research_facts.jsonl`, optional `conflicts.jsonl`) and never
     overwritten or deleted.
   - `ACTIVE_SNAPSHOT.json` (`schema: "vietstock_owner_active_snapshot/v1"`) is updated atomically
     via `atomic_write_json` after cryptographic verification and preserves `previous_snapshot`
     for rollback.
   - When `ACTIVE_SNAPSHOT.json` is absent, runtime falls back to the tracked seed pin
     (`TRACKED_POLICY_FALLBACK`), preserving Day-0 compatibility with the existing 31-ticker
     snapshot. Once `ACTIVE_SNAPSHOT.json` exists, it governs exclusively and fails closed
     if corrupt, symlinked, unauthorized, or oversized.
3. **Coverage preservation & explicit full replacement**:
   - Normal refresh requires the exported XLSX set to preserve all existing active tickers
     (incremental addition/update is supported by supplying the complete set of kept plus
     new/updated XLSX exports). Partial exports that would drop active tickers fail closed in
     both `--dry-run` and live refresh with `V_OWNER_COVERAGE_LOSS_BLOCKED`.
   - Intentional removal of tickers requires explicit `--replace-all`.
   - Each Daily session freezes the selected `vietstock_owner_snapshot` identity in
     `build_session_artifact`, pins `build_evaluated_valuation_artifact` to that frozen
     snapshot, streams it into the Private Dashboard, and supports exact retained replay via
     explicit snapshot manifest pins even after `ACTIVE_SNAPSHOT.json` advances.
4. **Proportional resource safeguards (enforced at both refresh and runtime load)**:
   - Inputs: max `250` XLSX files, `10 MiB` per XLSX, `64 MiB` uncompressed XML per XLSX
     (zip-bomb guard), `128 MiB` total XLSX bytes.
   - Snapshots: max `1 MiB` manifest, `8 MiB` facts (`10,000` facts, `5,000` usable facts,
     `200` tickers), `600 MiB` observations (`600,000` rows).
   - Accepted strictly as the initial bounded envelope (not qualified for `300–500` tickers
     without separate capacity measurement). Existing Daily host preflight / IID ceilings and
     PIT/T0 semantics are unchanged.
5. **Consumer identity propagation**:
   - Canonical identity: `vietstock_owner_research_snapshot/v1:<rows_sha256>:<facts_sha256>`.
   - Propagated to Financial Engine (`build_session_artifact`), Valuation
     (`build_evaluated_valuation_artifact` + `source_fact_refs`), and Private Dashboard
     (`local_valuation_index.json`, `private-local-valuation.js`, `build_info.json`).
   - `PUBLIC_DASHBOARD` continues to `DENY` all V-OWNER values with zero numeric leaks.

## Routine Owner refresh commands

From the Production checkout (`T:\StockLookup\production-v1\stock-core-private`), using the
Production Python interpreter and a landing directory of manually downloaded Vietstock
Finance `.xlsx` files:

```powershell
python tools/refresh_vietstock_owner_snapshot.py C:\Projects\StockLookup\data-landing\vietstock-owner-exports
```

Supporting operator flags:

- Inspect active snapshot status (read-only):
  `python tools/refresh_vietstock_owner_snapshot.py --status`
- Validate exports without retaining or activating:
  `python tools/refresh_vietstock_owner_snapshot.py <xlsx-dir-or-files> --dry-run`
- Require a verified `MANIFEST.jsonl` in the landing directory:
  `python tools/refresh_vietstock_owner_snapshot.py <xlsx-dir> --require-manifest`
- Intentionally replace the active set when dropping tickers:
  `python tools/refresh_vietstock_owner_snapshot.py <xlsx-dir> --replace-all`
- Roll back atomically to the preserved `previous_snapshot`:
  `python tools/refresh_vietstock_owner_snapshot.py --rollback`
- Explicit retained root override (mandatory in dev worktrees):
  `--retained-root <path>`

Once activated, the next ordinary Owner-launched Daily (`Stock Lookup Daily.cmd` /
`stocklookup.ps1 daily`) consumes the newly activated snapshot automatically without any Git
commit or capacity successor.
