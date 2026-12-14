# Private Dashboard Independence & Financial Decision Integrity (2026-12-12)

Lane `PRIVATE_DASHBOARD_INDEPENDENCE_FINANCIAL_INTEGRITY_20261212`. Base `b67682a9`. Integration Owner: Antigravity. Release authority: NOT_GRANTED.

## A. Local readiness independent of the remote AI handoff
- P1 moves local validation and refresh to the parent immediately after `LOCAL_COMPLETE`, `PRODUCER_STATE_RETAINED` and `PRESENTATION_BOUND`. The existing manifest, required-file, Brief and delivery checks run before the staged swap, even on replay. A tagged refusal preserves the previous surface. The publisher reuses the sealed operation check.
- CORE_AI has no Action Center input and refreshes once before the phase 6 remote pointer probe. A hung push can still delay Daily completion. A failed probe, push or attestation attaches the existing summary and re-raises the same exception. Daily remains `FAILED`.
- Full publication refreshes again after Action Center so its output can be included, including on `PARTIAL` (journal `BLOCKED`). The journal and result carry `local_readiness`. `PASS` still requires verified delivery.
- `private_owner_surface.materialize_private_owner_surface` builds into `<dir>.staging` and swaps it in with directory renames. An interrupted or failed build keeps the previous surface byte-identical, and leftovers are recovered on the next run.
- No new stage, process or launcher, and no parallelism.

## B. Financial decision integrity (display only; engine statuses unchanged)
- B1: `row_warning_coverage` / `summarize_warning_coverage` give per-ticker states (`TRIGGERED`, `NO_TRIGGER_FULL_COVERAGE`, `NO_TRIGGER_PARTIAL_COVERAGE`, `NOT_EVALUABLE`) and per-check denominators (applicable / evaluated / clear / triggered / inconclusive / not applicable). The UI says "Không có cảnh báo ≠ an toàn".
- B2: on retained 11/12 data, all 40 tickers with an L1 vs L4 ROE gap above 1 pp share the same period (2026-Q3) and the same TTM parent PAT numerator. L4 numerator divided by ending parent equity reproduces L1 exactly, so the gap is the denominator method (L1 ending equity, L4 average of the latest and year-ago quarter), not an error. Both are labelled where they are shown. L4 uses parent equity when the export has a parent-equity line in both quarters, otherwise total owners' equity as reported (34 of 99 tickers with a value on 11/12). The method string now follows that definition, and the column reads "vốn CSH BQ" instead of claiming parent equity.
- B3: `DIVIDEND_NOT_COVERED_BY_OCF` carries `TTM_OCF_COVERAGE_ONLY_NOT_MULTI_YEAR_DIVIDEND_DURABILITY` and `VOWNER_HISTORY_STARTS_2024_SEASONALITY_NOT_ESTABLISHED`. It adds `OCF_TTM_DEPENDS_ON_SINGLE_QUARTER` when the L7 `OCF_BACKING_DEPENDS_ON_SINGLE_QUARTER` reason is present. No exclusion and no ticker-specific rule.

## C. Existing share history
- 0 of 102 V-OWNER tickers have two qualified same-basis share points (latest quarter and the year-ago quarter). The earliest retained share snapshot is 2026-08-24, so there is no 2025-Q3 point.
- Current points: 28 `OFFICIAL_REGISTERED_SHARES` (VSDC, one observation, not period-end), 71 `PROVIDER_REPORTED_LAGGED` (VCI frozen 2026-08-14), 3 stale.
- 38 tickers have retained 2026 corporate-action or record-date notices, but no qualified executed factor chain exists.
- `share_count_series` is not wired. `DILUTION` stays `INSUFFICIENT_HISTORY`.

## E. Single Dashboard
- The local surface copies the whole `market-dashboard` app (same pages and navigation) and adds the LOCAL-only L1/L4/L5 sections, holdings and brief. No frontend code is needed.
- Default loopback port moved from 8765 (held by PhoneBox) to 8770.

## Capacity
Every change to a pinned source breaks `source_matches`, and the capacity receipt is leased by the Lean Daily lane (#344). The pending corrective and the prior-source archive are in `tests/fixtures/private_dashboard_independence_v1_sources/`; the Integration Owner applies them after #344.
