# Vietstock collection stop - inventory and review handoff

Task `HL-20261129-CODEX-VIETSTOCK-STOP`. Edit-only continuation from `a2fe54d4399c7f9538f08346cbec38fd82bcfd39`, preserving WIP `2b58ef15` and governance merge `7590ca72`. No commit, branch switch, network collection, task execution, Daily, runtime/Production write or deployment was performed.

The [stop contract](../vietstock_automated_collection_stop_contract.md) defines the one default-off switch, retained-data treatment and licence re-enable procedure. No second publication flag exists.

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

## Retained content and publication boundaries

| File:line | Containment |
|---|---|
| ai_analyzer.py:127; stock_analyzer.py:669; news_ticker_mapping.py:183,242 | Restricted news is excluded from new prompts, DataHub views and ticker summaries; source status carries the reason. Original CSV/database remains intact. |
| export_ai_bundle.py:2034 | Previously generated Consumer context is read-only; restricted packages become status-only on re-export. |
| stocklookup_core/research/conditional_investment_case.py:1105,2272,2489; tools/build_conditional_research_cases.py:852,869 | Local retained-input research stays labelled; structured financial Daily/AI views and Markdown are UNAVAILABLE without retained figures or issuer lists. |
| stocklookup_core/research/ai_handoff_publication.py:211,306 | structured_financial_research_context.json and replayed core/previous bundles are withheld as status-only publication bytes. New hashes describe those bytes; no sealed artifact identity is reused for altered content. |
| semantic_evidence_bridge.py:183,262 | Restricted manifest/citation records and documented old mirror hash fail closed before qualification; original evidence unchanged. |
| dashboard_release_publisher.py:76; publish_dashboard.py:266 | Presentation copies and final allowlisted JSON/JS/Markdown are filtered before egress, including old generated artifacts. Raw retained evidence is never the sanitization target. |

These changes do not retract or rewrite historical remote publications. A historical derived narrative without source lineage cannot be certified by source matching; HL must review it before republication. The egress guard conservatively withholds a whole tainted artifact rather than carry untraceable derived values. No alternate provider is selected.

## Validation

- Delegated interpreter: the task-specified acquisition venv Python; no global environment changes.
- Attempted `-m pytest -q tests/test_vietstock_collection_stop.py tests/test_ai_handoff_publication.py tests/test_official_source_registry.py`: **BLOCKED**. All 261 collected cases errored in shared fixture setup. The fixture imports `tools.run_owner_daily`; `bind_active_workspace(ROOT)` raises `ACTIVE_WORKSPACE_REFUSED` after `ValueError: checkout is not the active production writer`. No test body ran. Later added regressions remain unexecuted; no marker/config/binding bypass was used.
- `tools/check_architecture.py`: **PASS** (`ARCHITECTURE_RATCHET:PASS`). This is a static architecture check, not a Daily/test-fixture workaround.
- AST parsing of all task Python files and JSON parsing of the switch: **PASS**.
- `git diff --check`: **PASS**. No tracked deletions.
- Native coordinator check used the exact designated state file and this repo. Dependency/checkpoint/multiple-writer checks passed; git/worktree consistency reported WARNING with noncoordinator host observations skipped. This DEV tree is not native admission or release proof.
- The HL rights-review report was sandbox-denied. The explicit delegated restriction and readable HL contract govern this implementation; no independent legal review or unverified licence is claimed.

## Files changed

Complete task-owned file set (prior WIP plus this continuation; governance-only merged changes excluded):

- `ai_analyzer.py`
- `config/vietstock_collection.json`
- `dashboard_release_publisher.py`
- `docs/ACTIVE_STATE.md`
- `docs/AUTHORITY.md`
- `docs/CAPABILITIES.md`
- `docs/DAILY_PIPELINE.md`
- `docs/ROADMAP_CURRENT.md`
- `docs/internal/VIETSTOCK_COLLECTION_STOP_20261129.md`
- `docs/semantic_evidence_bridge_contract.md`
- `docs/vietstock_automated_collection_stop_contract.md`
- `export_ai_bundle.py`
- `news_sync.py`
- `news_ticker_mapping.py`
- `publish_dashboard.py`
- `semantic_evidence_bridge.py`
- `stock_analyzer.py`
- `stocklookup_core/acquisition/vietstock_policy.py`
- `stocklookup_core/evidence/approved_issuer_ir_financial_evidence.py`
- `stocklookup_core/evidence/bounded_official_route_evidence_enrichment.py`
- `stocklookup_core/evidence/hnx_financial_filing_scaleout.py`
- `stocklookup_core/evidence/hnx_official_issuer_profile_multi_gate.py`
- `stocklookup_core/evidence/hose_source_surface_authority_qualification.py`
- `stocklookup_core/evidence/official_document_acquisition.py`
- `stocklookup_core/evidence/official_source_registry.py`
- `stocklookup_core/evidence/official_source_route_coverage.py`
- `stocklookup_core/research/ai_handoff_publication.py`
- `stocklookup_core/research/conditional_investment_case.py`
- `tests/test_ai_handoff_publication.py`
- `tests/test_official_source_registry.py`
- `tests/test_vietstock_collection_stop.py`
- `tools/build_conditional_research_cases.py`
- `tools/run_liquidity_authority_closure.py`
- `tools/run_official_issuer_disclosure_acquisition.py`

## Pinned files - prior and new LF SHA-256

Normalization is CRLF to LF. Every prior digest below equals both task base `40789bde` and the current capacity receipt pin. New digests are the current working bytes. The receipt is intentionally not updated. HL must chain the corrective after `governance_rebaseline_corrective`; no capacity measurement or release approval is claimed.

| Pinned path | Prior LF SHA-256 | New LF SHA-256 |
|---|---|---|
| `ai_analyzer.py` | `fda937cc914c27c64a88de16ea56e36ac4d407ba57bffbd68eb8138256e334f1` | `2045b0525e24ef29e0524f259c5694428b113471cf7338828fe010d2e14203aa` |
| `dashboard_release_publisher.py` | `16afe7e85646a9d5cdf7f97430f68d7371992f298dad0dc694ff86a4bce9d7e3` | `cefb94c0bdc4f31ab5c6938f2ef431219dc900e6d81e1c87e597aa60d5d39585` |
| `export_ai_bundle.py` | `c6147a9badd3afa3c0a8af03438b9f78f478924e6a51ccb6df625860a9912c55` | `dae94edd75a0b70c3cbf757bbc338094098c65abb2115c5775fdfdf591648489` |
| `news_sync.py` | `8ceb5026e1a6d0ef5f8e77997616edc2b2e7f065918c18fe7b105768d1b97a7b` | `c355886015e8fbd4783a2976e886c1ea51feefc237696330cdd7022b87af728b` |
| `news_ticker_mapping.py` | `2ed838c176d79707bf0bd9e240cbb562c89fb0b29447ddc4419b8282bd820e1a` | `795e9fe98beadc225bb80a40dc311ecd0801c4adb2ae2127d25c6da109325d42` |
| `publish_dashboard.py` | `2ec29568fbaffc08aa059735bfb4917da71110d12e8b3e83617dccf1bab9af78` | `8c308bc57942877171b66deb3f3464c1f54bff4fa10aaee70b4a13c63b10a209` |
| `semantic_evidence_bridge.py` | `6a62ba626389d549bac23c253e468f6fab7e9aac256f759a5e2e71f10bb593e0` | `a87296b379381be8e112f1c4aef7dcc4b02ac901d083b60d0fa5241d8a11126c` |
| `stock_analyzer.py` | `fbb39bcd8d42c09441804c3a4f38fe1960b767caf6fc3e1ce9af525850faadf4` | `4349e0fd7fe4a8acb8c001fd8f9f993f80f3939027e0fcb1b22e7b02f4c2da1d` |
| `stocklookup_core/evidence/approved_issuer_ir_financial_evidence.py` | `5b0104dea3813b7a839d6087641efc3a57235b624d83e0b1286585458325c069` | `0aa2689cf12682e7f7e10b6b5977120c2d68e93d4da8f192cffb7993fe92f9d2` |
| `stocklookup_core/evidence/bounded_official_route_evidence_enrichment.py` | `2cba013cbb5a801c6dcfad18421095824ca8ea3b37a34678ef7bcc5b14866ffe` | `5128aee2751a7b32df97224a6650fc78fc71aef9e03af1ad8d325aa7e5910bb0` |
| `stocklookup_core/evidence/hnx_financial_filing_scaleout.py` | `087a15bf6db95d6598fbc23764f541872e0b1b5642c520e1040352c7e8b135d7` | `46eca821b101502097dfafc20413142de969222dd6f812910654d25ccbd8de90` |
| `stocklookup_core/evidence/hnx_official_issuer_profile_multi_gate.py` | `b7e54c30d984fc2bfd5cdada853a52c2481ae7e1cf9050282c9bc9a3c2c5bf54` | `9e9e79f8dd8da960eddd0b8a969156480cff672ca73c9aac6117475b1b46d463` |
| `stocklookup_core/evidence/hose_source_surface_authority_qualification.py` | `74e9784acbafd95d7a6e5afd17c119cedf8b27961a7832fc0816c354337b1723` | `392a7e795c21d710b684bd8907a3c68e65b1dd2855fa361af5b2d5f9a551c65b` |
| `stocklookup_core/evidence/official_document_acquisition.py` | `c470f9489ceb58c651d16318e6e17531bb5ca437521f58349b4005a76e69ab39` | `cdf358acf998ff5ee115c2d2770e8de0efb88f1b9e5d8d041d411d3b124a2a1d` |
| `stocklookup_core/evidence/official_source_registry.py` | `a68cac26c67d7827ad79368ea68377d259e0eef74d7bfe8700587eb712835d2f` | `262bb12dcf0cb21893262ece9c02986c38d4252d46148322941661c5b2ff468b` |
| `stocklookup_core/evidence/official_source_route_coverage.py` | `a6e9ae6fee3e6d4e2e137901470585d876cd2922ac7ecf549fe376bad3d13428` | `73ca38afd7b68be07aebcbc1d47d65b16778f75a0b5d9c29a247a5dc0d0cb86a` |
| `stocklookup_core/research/ai_handoff_publication.py` | `f700b1294a56b9d674ced2e87f2c931c8216c71fcaa298e86b94fa7dab8b935a` | `6fca4d1ffe521226d6618326ae5bd618e7531dde0fc16fdd76be8e5bce827d83` |
| `tools/run_liquidity_authority_closure.py` | `fd59911c14dc1ed0c0db878f5efad11dbfc08e63cbfa8aa13e34a569930dc5df` | `554af9c47fc5e45927b238e365b45691c0c8e454336acd5319e9984bfa483842` |
| `tools/run_official_issuer_disclosure_acquisition.py` | `c2c87420ebc23674f0857b90821ccea3f37564c4e32053f35a258494b7dc1420` | `71f21ce712cb3dbf15dcbccbe1d5ced5381db0c94f5419000691332a6cb5877c` |

New policy dependencies for HL capacity-closure review (not present in current receipt):

- `config/vietstock_collection.json`: LF SHA-256 `3d2eccc54d5f74bfe84ec5290ec1b38483ec4b78eafac47a796a519afc5546a6`.
- `stocklookup_core/acquisition/vietstock_policy.py`: LF SHA-256 `f1c81482d139ae9cdb19731f5094b01c024ffcd393c5d49b472746577a1e2fb2`.

Protected files are unchanged from resume HEAD:

| Path | Prior = new LF SHA-256 |
|---|---|
| `config/owner_daily_capacity_qualification.json` | `954ad1f9b9cabf38e531dae12184c9e04df220022f13257f49b90323227726cd` |
| `tests/test_owner_daily_host_preflight.py` | `6ce9972bdd59414006689f4dc4cc743185684e300fddf5a8a7055f2c13d99b61` |

## HL next action

Review the edit-only delta, arrange validation in a guard-authorized test environment, then chain the capacity compatibility update after governance. Do not rebind this DEV tree as the production writer to run tests. The Owner retains Daily launch.

BLOCKED:ACTIVE_WORKSPACE_REFUSED_TEST_SETUP;CAPACITY_CORRECTIVE_PENDING
