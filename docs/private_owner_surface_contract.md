# Private Owner Surface Contract (`private_owner_surface/v1`)

## 1. Purpose and scope

After every Owner Daily run (including default `CORE_AI`), Stock Lookup refreshes a **local-only, private** Dashboard read surface for the exact completed market session so the Owner can answer without AI:

1. **Market state today:** regime, breadth (and delta vs previous session), flows (`foreign_flow` status + labelled `universe_turnover_proxy`), and leading/lagging sectors.
2. **Held-ticker daily changes:** price/technical state and posture transition vs previous session, filings/fundamental context and earnings-quality basis, corporate events, and local/private relative valuation plus own-history availability status.

This surface reuses the existing `market-dashboard` application, `dashboard-runtime`, `canonical_dashboard_runtime_release.materialize_release_ready_runtime`, `workspace_public_read_model`, `verify_dashboard_session`, and `private_portfolio_context`. It introduces **no new analytics engine** and **no second Dashboard**.

## 2. Data rights and containment boundary

- **LOCAL / PRIVATE ONLY:** The materialized surface resides strictly on local disk outside Git (`private-dashboard/` sibling of `dashboard-runtime/` under the qualified workspace profile, or explicit `--output-dir`). It is never committed, never pushed, and never published to GitHub Pages.
- **Public Dashboard unchanged:** `publish_dashboard.py`, `dashboard_release_publisher.py`, and `tools/release_orchestrator.py` remain fail-closed `PUBLIC_DASHBOARD` status-only for D3/provider/V-OWNER values. The Owner's `market-dashboard` git checkout (`web_dir`) is read-only input and is never mutated during private surface refresh.
- **Permitted local research values:** Within `publication_surface: "LOCAL"`, derived research metrics granted for `LOCAL` / `PRIVATE_CONSUMER` in `config/provider_research_valuation_rights.json` (VCI, KBS, Vietstock Finance Owner personal account `V-OWNER`, and D4 Valuation B) may be rendered with explicit tier (`PROVIDER_RESEARCH` / `QUALIFIED_OFFICIAL`), method, reporting period, `CURRENT_RESEARCH_ONLY` / `NOT_OFFICIAL` labels, and attribution (`"Vietstock Finance (Owner personal account)"` or `"Data via vnstock (personal/research licence)"`).
- **No raw/bulk export:** No raw downloaded Vietstock files, bulk statement tables, credentials, or broker secrets are written to the private surface.
- **Public fail-safe in UI:** The Dashboard UI checks `VSSessionCoherence.isLocalSurface()` (`build_info.publication_surface === "LOCAL"`); on `PUBLIC` or missing surface metadata, the private holdings section remains hidden and no private data is fetched.

## 3. Session exactness and truthfulness

- Every materialized private surface writes `data/build_info.json` and `data/build_info.js` with `publication_surface: "LOCAL"`, `market_session: <session>`, `investment_workspace.source_session: <session>`, `current_decision_cockpit.source_session: <session>`, and `private_owner_brief.source_session: <session>`.
- Before reporting `READY`, the materializer verifies the output directory using `verify_dashboard_session(output_dir, session)` and checks `private_owner_brief.session == session`.
- Any missing or session-mismatched required runtime input fails closed (refuses to stamp `READY` or leave a misleading current stamp). In the browser and in `tools/open_private_dashboard.py`, a stale or mismatched session is displayed explicitly, never silently.
- Confirmed holdings (`CURRENT_CONFIRMED` from `private_portfolio_context`), unresolved positions (`CURRENT_POSITION_UNRESOLVED`), and `owner_focus` (`config/owner_research_focus.json`, `is_portfolio_holdings: false`) are structurally separated. Missing private portfolio degrades explicitly to `PRIVATE_PORTFOLIO_NOT_SUPPLIED`.
- All outputs remain non-actionable (`is_actionable: false`); missing values stay `null` / `UNAVAILABLE` with Producer reason codes, never `0`.

## 4. Daily execution, fail-soft, and resource bounds

- **Execution point:** Runs in the Owner parent process (`tools/run_owner_daily.py`) after the Daily child process has exited, `LOCAL_COMPLETE`, Producer state retention and the presentation gate (`PRESENTATION_BOUND`). On the normal path it runs after Phase 6 (`publish_ai_handoff` + remote verification). Never runs inside the Daily child tree.
- **Local readiness is independent of the remote handoff (2026-12-12):** if Phase 6 fails remotely (push, fetch, remote attestation), the surface is still refreshed for the exact session, and the original error is re-raised. The Daily stays `FAILED`, the journal and result carry `local_readiness` (`remote_ai_handoff: "FAILED"`, `owner_can_read_session_locally`, `ai_required_for_local_surface: false`) and `private_owner_surface`. A handoff refusal caused by **local** evidence (missing or invalid brief, manifest or required file) is tagged `local_evidence_refusal` and does **not** refresh (`NOT_ATTEMPTED`, `LOCAL_EVIDENCE_REFUSED_BY_HANDOFF_GATE`). A `PARTIAL` presentation refreshes and reports `BLOCKED`; Producer failure, an unbound presentation or a missing completion never refresh. `PASS` adds `local_readiness` with `remote_ai_handoff: "PUBLISHED_REMOTE_VERIFIED"`; `PASS`/`COMPLETE` keep their meaning.
- **Staged refresh:** the surface is built in `<dir>.staging` and swapped in by directory rename (`<dir>` → `<dir>.previous` → removed). An interrupted or failed refresh leaves the previous valid surface byte-identical, so no mixed-session surface is served. The next refresh recovers leftovers (`RESTORED_PREVIOUS`, `REMOVED_SUPERSEDED_PREVIOUS`, `REMOVED_STALE_STAGING`), and the result's `staged_refresh` records the recovery and the link/copy counts. Only `data/workspace_detail/*.json` (replaced, never appended) are hard-linked into staging.
- **Loopback port:** `tools/open_private_dashboard.py` binds 127.0.0.1 only, default port 8770, because 127.0.0.1:8765 is held by the Owner's PhoneBox agent.
- **Fail-soft guarantee:** Any error during private surface refresh is caught and recorded in `result["private_owner_surface"]` and `journal.COMPLETE` detail (`status="FAILED"` / `"UNAVAILABLE"`, `reason_code`), never failing or blocking Daily, AI Handoff, T0, or capture, and never mutating AI Handoff bytes or `operations-review/`.
- **Memory discipline:** `investment_decision_workspace.json` is streamed per-ticker when emitting `workspace_index.json` and `workspace_detail/<A-Z|_>.json`; `integrated_investment_decision_product_artifact.json` (~2.5 GiB) is never loaded.
- **Opt-out switch:** Setting `STOCKLOOKUP_PRIVATE_OWNER_SURFACE=0` skips the refresh and records `status="NOT_REQUESTED"`.
