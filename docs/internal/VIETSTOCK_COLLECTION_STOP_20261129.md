# Vietstock V-AUTO stop + V-OWNER private use - DEV review

Task `HL-20261129-CODEX-VIETSTOCK-RECHAIN-r2` (resumed r1), rescoping the earlier STOP/RECHAIN
work under the Owner directive and HL policy `HL-20261129-VIETSTOCK-RESCOPE`.
The exact directive reference is retained in the [rights grant](../../config/provider_research_valuation_rights.json).
The [controlling contract](../vietstock_automated_collection_stop_contract.md) supersedes
this report's former blanket derived-use denial. This is edit-only DEV evidence;
no commit, branch switch, remote Git, Daily, provider collection, runtime/Production
write or deployment is claimed. Git's unresolved index is left for the HL to stage;
`publish_dashboard.py` has no remaining conflict markers.

## Scope and resulting behavior

- V-AUTO: the existing literal-false switch, RSS/news_sync admission, generic fetch
  and redirect guards remain active. No bot/scheduler collection is enabled.
- V-OWNER: Owner-account manually downloaded Finance files and retained
  `VIETSTOCK_FINANCE_STANDARD` structured inputs remain importable locally.
  LOCAL, PRIVATE_CONSUMER and PRIVATE_AI_HANDOFF permit derived metrics and labeled
  figures. No raw downloaded file or bulk statement table crosses the handoff.
- Private structured-financial contexts and conditional AI views retain values,
  `PROVIDER_RESEARCH`, provenance and attribution "Vietstock Finance (Owner personal
  account)". Legacy valid contexts gain labels and a new presentation identity;
  retained/sealed originals are unchanged. Official/D2 precedence and all dependent
  semantic/units/time gates remain. No official or PIT promotion occurs.
- PUBLIC_DASHBOARD denies Vietstock values, including numeric freshness/operands;
  status/coverage only. D3's other-provider status-only projection also remains.
  Public copy plans, writes and manifest hashes use the doubly-filtered bytes;
  exact byte equality alone permits a no-op copy.
- Official issuer, exchange, VSDC and SSC URLs are independent. Non-Vietstock
  issuer-IR redirects pass; a mention in an official URL path/query is not a
  restricted host. No registry activation/authority rule is relaxed.
- Old restricted news exports and unqualified replay bundles stay withheld. The
  old mirror hash still cannot acquire official authority; independent official
  acquisition needs its own route and rights. No historical remote publication
  is retracted or certified by this work.

## Fetch and launcher inventory

Inventory is from tracked code, config, launcher and scheduling references. The sole hard-coded Vietstock endpoint is the RSS feed. No native finance.vietstock.vn API client, VIETSTOCK_FINANCE_STANDARD collector, or dedicated Vietstock scheduled-task definition was found. VIETSTOCK_FINANCE_STANDARD is a retained-input provider identifier, not a client. Generic source adapters below can accept or redirect to restricted URLs and are guarded. Provider transports with fixed DNSE/FHSC/KBS/VCI/macro routes are independent sources; their routes were not replaced. Installed host tasks and external ingestion tools were not enumerated.

| File:line | Runs in canonical Owner Daily? | Fetch surface and downstream use |
|---|---|---|
| news_sync.py:64,96 | No; legacy pipeline only | Vietstock RSS; database news, news_latest.csv, AI prompts and ticker context. Initial URL, label and redirects guarded. |
| stocklookup_core/evidence/official_document_acquisition.py:281 | No acquisition stage | Generic PDF/HTML/RSS retention; direct CLI shim and official discovery/qualification tools share fetch_http/acquire. Guard before cache reuse and HTTP; skip reason retained. |
| stocklookup_core/evidence/official_source_registry.py:295 | Admission helper, no fetch itself | Cross-cutting source/URL gate for document/disclosure tools; source UNAVAILABLE takes precedence over source registry activation. |
| stocklookup_core/evidence/approved_issuer_ir_financial_evidence.py:99 | No | Generic issuer index/attachment fetch; retained financial document candidates. Redirect stop propagated to route/document dispositions. |
| stocklookup_core/evidence/official_source_route_coverage.py:287 | No | Generic exact candidate-locator probe; route capability/provenance artifact, no source promotion. |
| tools/run_official_issuer_disclosure_acquisition.py:90,157 | No | Discovery RSS plus admitted detail/attachment acquisition; initial and redirect skips preserve exact reason. |
| stocklookup_core/evidence/bounded_official_route_evidence_enrichment.py:306 | No | Generic bounded issuer route evidence probe; unavailable result before retention/HTTP for direct restricted URL. |
| stocklookup_core/evidence/hnx_financial_filing_scaleout.py:82 | No | Registry-gated filing detail/attachment; guarded urllib also blocks redirects. |
| stocklookup_core/evidence/hnx_official_issuer_profile_multi_gate.py:48 | No | First-party HNX profile/source probe; shared urllib stop covers arbitrary locators and redirects. |
| stocklookup_core/evidence/hose_source_surface_authority_qualification.py:19 | No | HOSE source-surface/catalog qualification; shared urllib stop covers locators and redirects. |
| tools/run_liquidity_authority_closure.py:170 | No | Operator plan URLs for official-exchange probe; unavailable reason in request ledger, no replacement. |
| daily_analysis_pipeline.py:175,185,260 | Owner canonical route bypasses legacy steps | Legacy steps dispatch news_sync only outside canonical route; canonical_daily_operation has no Vietstock collector. |
| pipeline_scheduler.py:138 | No; alternative legacy scheduler | Dispatches the same legacy pipeline; guarded RSS, no separate Vietstock transport. Defaults also retain the retired-provider guard. |
| tools/run_scheduled_capture.py:289; tools/run_scheduled_capture.cmd:10 | Separate capture-only route | Repo-referenced Task Scheduler capture wrapper calls capture-only market acquisition; no Vietstock/news/structured-financial collection or publication. Not launched/modified. |

## Implementation and regressions

The shared Vietstock policy separates fetch-host admission from provenance detection
and supplies private research labels. The private handoff validates the compact
structured context and rejects raw/bulk containers; granted D3 methods are checked
for private rights. Private Consumer re-export uses the same bounded research gate;
unknown news/source packages stay withheld.

D3's specific Owner-account grant replaces the blanket hardcoded prohibition.
Existing D3 tests exposed three implementation mismatches now corrected in that
module: annual freshness uses the retained explicit period end with strict native
quarter/annual identity checks; blocked methods carry their target surface; method
containers do not gain scalar status entries among their method objects.
These fixes preserve official/D2 precedence and the public value gate.

Regressions cover default/invalid/missing switches; HTTP and urllib redirects;
HOSE/HNX/issuer/VSDC/SSC routes and independent redirects; private import, figures,
attribution and identity; raw/bulk rejection; replay/news containment; per-surface
rights; public DENY; exact public copy/manifest bytes and retained-source preservation.

## Capacity chain

`vietstock_collection_stop_corrective` is appended immediately after
`pe_unblock_provider_ttm_corrective`, with base
`d2089f9399c89ec30ba2f4d38625b7aa6713d61c` (merged PR #310). The 22 changed pins are exactly
`git diff --name-only d2089f93` intersected with that receipt's `source_sha256`.
The two added paths are the switch and shared policy module. Only active source
pins advance; all historical members/measurements and registry selectors remain.
The predecessor receipt SHA-256 is
`182b8717ae56810ed2d54ee0f20068eb4b54a0dfd8a8edd5312d86c2e441cd84`.
Independent byte peeling restores it exactly (also tested for LF and CRLF).
E4 source identity remains the post-PE digest
`788006c176614dfd2f927ce35125ba65299a380ff6cfdf289dacc9c0c719c719`;
this is no new capacity measurement or release grant.
Every relevant successor list/peel in the preflight tests includes the new corrective.

The exact prior/active LF SHA-256 maps are in the
[capacity receipt](../../config/owner_daily_capacity_qualification.json), with
22 prior-source archives bound by the
[transition fixture](../../tests/fixtures/vietstock_collection_stop_source_transition_v1.json).
The archives contain exact `d2089f93` bytes. The verifier peels this boundary before
PE-unblock, then D3 and validates both source/archive hashes, fixed paths/scope and unchanged E4
identity. It rejects altered source bytes, archives and expanded release authority.
Historical receipt members and their measurement claims stay unchanged.

The Owner's final 2026-11-29 decision keeps the Vnstock runtime **RETIRED**;
no reopening is pending. The three source directions are Vietstock Finance via the
Owner's paid account (V-OWNER) for structured financials, issuer original BCTC for
the Official 9M bridge, and DNSE/Livespeed for market data. This direction preserves
the private-use, official qualification and market-source contracts below.

## Validation

The r2 results below predate the #310 integration; r3 validation is recorded separately
below. The r3 predecessor is #310, not the historical r2 D3 base.

Fresh r2 runs use the HL-approved empty HOME/USERPROFILE and separate pytest temp
roots; the real binding is untouched. AI Handoff's temporary Git repositories use
process-local `core.longpaths=true`, preserving inherited safe-directory settings.
No global/repository Git setting or task index entry was changed.

- Architecture ratchet: PASS. Changed Python AST/JSON and staged/unstaged whitespace
  checks pass; `publish_dashboard.py` has zero conflict markers.
- Vietstock-stop tests: **47 passed**, including official issuer/HOSE/HNX/VSDC/SSC
  URLs, issuer-IR redirects, public copy/manifest bytes and preserved source bytes.
- Preflight plus retention-reader transitions: **98 passed, 1 skipped, 1 failed**.
  The only failure is the real Windows CIM inventory probe: the sandbox returns
  `processes=None` / `pagefiles=None`. The probe/gate is unchanged.
- Independent exact receipt peel equals `db406cd3` byte-for-byte; all active capacity
  pins match. E4 remains
  `4e7498e667d9d078e03697c93a7d0b95ea622419924ea300b5d293e97817adf8`.
- AI Handoff plus conditional investment cases: **92 passed, 1 setup error**.
  The retained case requires governed `REAL_FINANCIAL_INTAKE_CANDIDATES.json` and
  `valuation_examples.json`, absent here; no evidence was fabricated or restored.
- The initial combined stop/handoff/registry/D3/publisher run reported **333 passed,
  48 failed**: 33 AI Handoff temporary-Git path-limit failures were resolved by the
  isolated long-path rerun above. The remaining 15 publisher main-flow tests refuse
  this DEV publisher because authority is the canonical Producer checkout. Pure
  filtering/copy/manifest tests pass; the publisher identity guard is unchanged.
- Broader source-transition tests initially reported **93 passed, 3 failed** from an
  older VSDC-boundary test not peeling later D3/B bytes. The test now explicitly peels
  those successors before its original binding/tamper assertions; its **8 tests pass**.
  Final complete source-transition rerun: **96 passed**.

These checks are compatibility evidence, not host readiness, capacity remeasurement,
release acceptance or permission to launch Daily. The environment-dependent publisher,
CIM and retained-evidence checks remain for the HL in the canonical environment.

## r3 #310 integration validation

Task `HL-20261129-CODEX-VIETSTOCK-RECHAIN-r3` resolves all six working-tree
conflict files, preserving PE-unblock TTM/EPS and P/B/BVPS/EV behavior alongside
V-OWNER private rights and the V-AUTO stop. No conflict markers remain. The Git
index remains unmerged for the HL to stage; HEAD remains `2a6fd9cd`. No Git write,
Daily launch, runtime write, publication or deployment was performed by this task.

Final tests use the delegated acquisition interpreter and isolated HOME/USERPROFILE.
The surface rerun appends process-local `core.longpaths=true` while preserving the
inherited safe-directory configuration; no Git configuration file is changed.
An initial run mistakenly replaced the inherited process configuration, causing
ownership-check failures on historical Git reads. Corrected reruns below supersede
those failures. A PE-helper prior-byte idempotence issue found during integration
was repaired and the full transition/preflight selection rerun.

- Preflight, retention transition and complete official-prior-period pairing module:
  **119 passed, 1 skipped, 1 failed** (56.25 s). The only failure is
  `test_windows_inventory_real_probe_is_read_only_and_usable`: sandbox CIM inventory
  returns `processes=None`. No inventory gate or memory threshold was changed.
- Vietstock stop, AI Handoff publication, official source registry, provider research
  valuation and collectable publisher module: **430 passed, 15 failed** (98.01 s).
  All 15 failures are publisher main-flow tests refused by the unchanged canonical
  Producer publisher-authority guard in this DEV worktree. Pure filtering, copy and
  manifest tests pass. No guard bypass or actual publication was attempted.
- Combined final selections: **549 passed, 1 skipped, 16 environment-bound failures**.
  Full focused acceptance still requires the canonical publisher/CIM environment.
- The requested coupled-digest test now follows D3 -> PE-unblock -> Vietstock.
  Exact LF/CRLF receipt peeling restores #310 byte-for-byte. All historical receipt
  members match #310; all live capacity pins match; all 22 archived source files
  equal exact #310 Git bytes. The post-PE E4 digest is conserved.
- All changed Python/JSON files parse, all changed source/docs are conflict-free,
  and staged/unstaged whitespace checks pass.

Final logs are task-local `.stocklookup/scratch/rechain-r3-chain-final.log` and
`.stocklookup/scratch/rechain-r3-surfaces-final.log`. These are offline compatibility
results, not host readiness, native release or permission to launch Daily.

## HL handoff

Review the edit-only delta and stage the resolved publisher when accepting the merge.
Complete required checks/native release through the existing guarded flow. The Owner
retains Daily launch. No release or production deployment is authorized by this receipt.
