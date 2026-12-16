# Repository Layout Migration

Status: GOVERNED_MIGRATION_PLAN / NON-AUTHORITY

Date: 2026-10-01

This document defines how Stock Lookup will improve repository structure without turning cleanup into a risky wholesale refactor.

## 1. Current problem

The public `main` root currently exposes hundreds of top-level Python modules. On the 2026-10-01 baseline it contained 577 entries, including 551 `.py` files and only 8 directories.

That creates three problems:

1. the GitHub front door is difficult for humans to understand;
2. capability boundaries are not visible from the filesystem;
3. coding agents face a very large flat namespace and can more easily confuse current, historical, operational, and consumer-facing modules.

This is real technical debt, but it is not justification for a one-shot package migration.

Progress (2026-10-24): 258 root `.py` files remain (baseline 595). Wave 3 moved 19 single-milestone engines to
`tools/replay/official_financial_evidence/`, `tools/replay/market_data_recovery/` and `tools/replay/pilots/`, and two leaf
modules to `stocklookup_core/evidence/` ([relocation map](../tests/fixtures/root_tool_engine_w3_relocations.json)).
Of the remaining root modules, 180 cannot move without a frozen-source transition: 45 are pinned directly (E2/E3
frozen hashes, path launchers, source transitions, E4/provider digests), 159 are imported by a pinned file and 42 by
historically executed sources (sets overlap). The other 78 import at least one of those, and a core package may not import
the root. Further reduction therefore goes through the reviewed frozen-source transition procedure, family by family.

Progress (2026-10-25): 218 root `.py` files remain, 198 of them implementations and 20 re-export interfaces.
[Layout migration V1](repository_layout_migration_frozen_source_transition_v1_contract.md) moved 40 implementations
with no copy and 16 hub implementations behind root interfaces kept only for frozen or historically executed importers,
through a versioned import-retarget transition of the four orchestration sources. Remaining root modules are held by
E2/E3 pins, E4 code-digest inputs, the provider bundle, E5/E6 seams, path launchers or Consumer/Dashboard bindings.

## 2. Target shape

The 2026-10-10 admitted scope uses ordinary source-checkout packages. No packaging
system or installation is added; `stocklookup.py` stays the owner CLI. The target is:

```text
stock-core/
├─ stocklookup.py / stocklookup.ps1
├─ stocklookup_core/
│  ├─ acquisition/  # landing contract, isolation, checkpoint and retention
│  ├─ evidence/     # official documents and temporal receipts
│  ├─ research/     # thesis and analyst/dossier/review/case/learning workflow
│  ├─ financial/    # panels, Financial V2 and fundamental research
│  ├─ valuation/    # calculations, peers and current-input scaleout
│  ├─ decision/     # decision inputs, contexts, packets, brief and workspace
│  └─ tactical/     # tactical contexts and V2 dispatch; frozen foundation stays root
├─ tools/           # existing operator and developer launchers
├─ tests/
├─ contracts/
├─ config/
└─ docs/            # active navigation, contracts and preserved history
```

Admission and safety boundaries: [V1 contract](repository_root_structure_simplification_v1_contract.md).
The measured starting HEAD has 613 root files, including 595 Python files, plus 8
directories. Each slice records exact counts and validation before committing.
`config/repository_layout.json` owns the migration map and root placement exceptions.
CI rejects new root Python names; this is a placement rule, not a deletion quota.

## 3. Migration rules

A capability family may move only when all of the following are known:

- production entry points;
- direct and indirect imports;
- subprocess/path-based invocation;
- tests and fixtures;
- runtime/generated-path assumptions;
- public documentation links;
- compatibility shims, if required.

Never classify a module as dead or legacy from its filename alone.

Do not perform a repository-wide import rewrite.

Do not move `operations-review/` merely for aesthetics; some runtime contracts read exact retained paths.

Do not hide operational evidence with a global ignore rule when current code still consumes it.

## 4. Strangler migration strategy

Migration happens alongside useful roadmap work.

For each capability family:

1. freeze the current behavior with focused tests;
2. map its call graph;
3. create the destination package boundary;
4. move one coherent family;
5. update imports and explicit subprocess paths;
6. preserve a compatibility import/shim only where a live consumer requires it;
7. run focused regression + production call-shape checks;
8. remove the old root module only after no production consumer references it;
9. update `docs/SYSTEM_MAP.md`.

A migration must not change analytical output, authority, thresholds, acquisition semantics, or publication behavior unless the capability milestone explicitly calls for such a change.

## 5. Suggested family order

The exact order is dependency-driven, but a reasonable default is:

1. low-risk shared utilities and pure contracts;
2. evidence / temporal contracts;
3. financial analysis family;
4. valuation family;
5. tactical / market research family;
6. integrated decision family;
7. publishing / handoff family;
8. daily orchestration last.

Daily orchestration should move late because it binds many root paths and subprocess entry points.

## 6. Public-root target

The root should eventually contain only front-door and compatibility files, approximately 10–20 entries rather than hundreds of implementation modules.

Expected root categories:

- README / LICENSE / CONTRIBUTING / SECURITY;
- dependency and packaging metadata;
- owner CLI / PowerShell entry point;
- a very small number of explicit compatibility launchers;
- top-level directories.

## 7. Naming

The current public repository name still contains `-private`. Renaming it is deferred until:

- package boundaries are stable;
- automation/remotes/worktrees can be updated atomically;
- documentation and release links are inventoried.

A future public-facing name such as `stock-core` or `stocklookup-core` is preferable, but repository rename is an account-level operation and remains separately governed.

## 8. Acceptance criteria

Repository-layout work is successful only when it improves navigation without reducing operational reliability.

For every migration slice:

- tests for the moved capability pass;
- production call-shape checks pass;
- no generated/runtime data enters source Git;
- no stale import path remains in current production entry points;
- no authority changes occur by side effect;
- `git diff --check` passes;
- `docs/SYSTEM_MAP.md` remains truthful.

PR106/107 completed the first slice (595 → 574 root Python files). The owner
standing program directive of 2026-10-10 then admitted
[Financial research package V1](financial_research_package_v1_contract.md): 20 more
implementations, 574 → 554 root Python files (PR108 released). Standing scope then
admits [valuation research package V1](valuation_research_package_v1_contract.md):
11 implementations, 554 → 543 root Python files (PR109 released). Standing admission
then selects [decision research package V1](decision_research_package_v1_contract.md):
16 implementations, 543 → 527 root Python files (69 cumulative implementations in
packages, net 68 fewer root Python files; PR110 released). Standing admission then
selects [tactical research package V1](tactical_research_package_v1_contract.md):
11 implementations, 527 → 516 root Python files (80 cumulative implementations,
net 79 fewer root Python files; PR111 released). Frozen exclusions are explicit.
Standing admission selects [research workflow V1](research_workflow_package_v1_contract.md):
15 analyst/dossier/question/review/workbench/case/learning implementations, 516 → 501
root Python files (95 cumulative implementations, net 94 fewer root Python files).
An actual IID fixture failure also warrants literal import-loop closure in the existing guard.
This remains source layout only.
Later E1 moved 13 evidence modules (488 → 476 at E6). Owner-admitted
[accelerated consolidation V1](accelerated_root_package_consolidation_v1_contract.md)
classifies the whole root and moves 95 GREEN implementations in four cohorts,
476 → 381 root Python files, with no shim, pin, launcher or ratchet change.
[Consolidation V2](accelerated_root_package_consolidation_v2_contract.md) resolves AMBER
hazards for 45 more (381 → 336); remaining root modules are bound by pins, launch
paths, executed historical sources or closure on those hubs.
[Root hub V3](root_hub_dependency_reduction_v3_contract.md) points 43 root modules that
used only `stable_id`/`canonical_json` at their package owner
`stocklookup_core.evidence.field_identity` instead of `field_temporal_contract`, which
frees 11 more (336 → 325); `atomic_io`, `vn_time` and `semantic_evidence_bridge` stay.
Successors need explicit native scope admission under that standing authorization;
the HL decides guarded merge/release and accepted research activation under [AI_RULES rule 4](AI_RULES.md). Daily, trading and Owner-reserved decisions remain separate; capacity and frozen-identity gates stay intact.

## Root consolidation V7

[V7](root_consolidation_v7_contract.md) moves three replay engines into existing
replay packages and leaves two single-import interfaces for frozen consumers.
The checkout goes from 219 to 216 root Python files. The capacity transition
is staged for integration and grants no release authority.

## Root consolidation V8

The [combined contract](root_consolidation_v7_contract.md) and
[V8 map](../tests/fixtures/root_consolidation_v8/relocations.json) cover 23
additional implementation moves. Ten root names retire and thirteen retain a
single explicit import for existing callers. The root count falls from 216 to
206 Python files. Use the mapped package owners in new code. The pending
corrective covers V7 and V8 together.

## Root consolidation V9

[V9](root_consolidation_v7_contract.md#v9) retires 17 root paths with no interface.
Fifteen retired Vnstock/KBS/VCI provider-sync modules move to
`tools/replay/legacy_provider_sync/`. The PIT price-reconstruction classifier moves to
`stocklookup_core/evidence/`, and the evidence-registry pilot library moves to
`tools/replay/pilots/`. The root falls from 206 to 189 Python files.

## Root consolidation V10

The [layout map](../config/repository_layout.json) retires six roots (189 → 183).
Prospective collection, the outcome store and shadow policy live in
`stocklookup_core/tactical/`. They share T0 candidate rules with reconstruction,
retrospective validation and counterfactual evaluation in `tools/replay/tactical/`.
The three existing tactical runners keep their CLI paths. No live import loads the replay
stack to evaluate a candidate. The capacity archive holds the single set of predecessors.

Official-universe path and identity pins belong to evidence. The flow store verifies
the same series the projection publishes. Cohort selection and rebuild share the pure
[percentile calculation](../stocklookup_core/financial/fundamental_percentiles.py).

## Consolidation V11

V11 deduplicates `_num` in `stocklookup_core/valuation/financial_institution_valuation.py`
onto `stocklookup_core/valuation/long_term_earnings_productivity.py` while preserving
frozen E4 and tactical owner source-digest chains (183 root Python files).

## Root consolidation V12

The [layout map](../config/repository_layout.json) retires 4 root Python paths (`183 → 179`)
and 2 obsolete `.bat` wrappers (`build_frontend.bat`, `sync_and_push.bat`):
- Legacy entrypoints: `run.py`, `pipeline_scheduler.py`, and `watchlist_eval.py`
  → `tools/replay/legacy_entrypoints/`.
- Compatibility launcher `official_document_acquisition.py` retired (owner:
  `stocklookup_core/evidence/official_document_acquisition.py`).

## Root consolidation V13

The [layout map](../config/repository_layout.json) relocates 10 PIT, corporate-action,
evidence-promotion, and risk modules (`179 → 169`) into their domain packages:
- `stocklookup_core/evidence/`: `point_in_time_adjusted_prices.py`,
  `point_in_time_adjusted_returns.py`, `point_in_time_benchmark.py`,
  `point_in_time_market_risk.py`, `corporate_action_ledger.py`,
  `corporate_action_factors.py`, `distribution_evidence.py`,
  `evidence_promotion.py`, and `share_basis_event_promotion.py`.
- `stocklookup_core/portfolio/`: `risk_liquidity.py`.

## Macro A — scoped historical-name resolution

Historically executed sources (exact `git show` or archived bytes run by parity harnesses) used
to pin every root name they import, so no such name could ever move. They now execute through
[`tests/_historical_names.py`](../tests/_historical_names.py): the executed namespace gets a
private `__builtins__.__import__` that binds names the layout records as relocated or retired
(`root_consolidation_macro_a.retired_historical_interfaces` and every wave's `relocations`) to
the current canonical module object. There is no `sys.meta_path` hook, `sys.path` change or
`sys.modules` alias, so current code never sees a flat duplicate; source bytes and hashes are
untouched, and object/exception identity, shared state and monkeypatching are the current
module's (historical callers keep exercising current implementations). Historical pickles load
through `load_pickle`.

Retired root interfaces (`169 → 163`): `official_acquisition_budget.py`,
`official_financial_value_evidence.py`, `annual_financial_ocr_materialization.py`,
`qualified_research_snapshot_v2.py`, `sector_relative_research_context.py`,
`statement_taxonomy_sidecar.py`. Their owners now carry their own module identity. Importers
were migrated with [`tools/migrate_root_imports.py`](../tools/migrate_root_imports.py) (import
statements only); frozen importers are carried by the standard capacity successor
`macro_a_historical_name_resolution_corrective` (no new measurement).

## Macro B — domain packages and foundations

PR #361 moved 46 implementations and retired six flat interfaces (163 → 111). The E4
tail now replays the verified standard successors after the lean-daily head. This allowed
the retirement of both `owner_research_focus` and `raw_pit_authority_matrix`.
The V6 sealed text contract still needs `official_source_registry` at root.

B2 moves eight implementations and retires ten more interfaces (111 → 93).
The exact inventory and predecessor digests are in `root_consolidation_macro_b2` in the
[layout registry](../config/repository_layout.json).

- Acquisition owns Vietnam time, atomic writes and events, DNSE access and secrets,
  progress and feedback locks. The event and write APIs share one `artifact_io` module.
- Evidence owns workspace paths, the retained catalog, checkout and input-freeze checks,
  DNSE index and flow stores, temporal and freshness contracts, and prospective evidence.
  T0 seal verification lives with the content identity it checks. Both the seal index
  and the calibration reader use that function.
- Decision owns empirical setup outcome calibration. Remaining calls into the older
  feedback, session and vault code are checked against the sealed dependency graph.

The B2 additions to the frozen relocation map preserve all 34 E2/E3 pins. Historical
verification reads the digest-checked predecessor archives through the offline verifier.
Current code imports only the package owners. The isolated provider draft stays disabled.
The `macro_b2_foundation_corrective` successor records source changes only. Live
acceptance requires a genuine Owner Daily.

### Macro B3 feedback and session sources

The B3 inventory in `root_consolidation_macro_b3` records 17 moves and 11 interface
retirements (93 → 65 root modules). `stocklookup_core.evidence` owns canonical
market bars, the session chain, evidence retention and bounded JSON streams. Retention
uses the stream encoder directly. The stream no longer imports retention.
This removes a two-module cycle. The ten-member Daily cycle is unchanged after
mapping names to their package owners. Moving the session package makes existing
calls back into orchestration visible as dependency debt. The architecture guard
checks each carried edge against the sealed graph.

`stocklookup_core.decision` owns the session package, T0 index, outcome measurement
and feedback. `stocklookup_core.financial` owns the semantic evidence bridge.
Package owners replace the corporate context, market evidence, release,
Dashboard, classification and operational fundamental interfaces. The V6 registry
interface still has a sealed caller.

The ten formerly flat E4 paths are appended to the frozen source map. Historical
replay uses the original paths and digest-checked predecessor bytes. Current V1
and V2 identities use the ordered `FEEDBACK_MODULES` paths and preserve the V1
labels. Computing the digest reads source files without importing the evaluator
graph. A different digest invalidates reuse. The B3 capacity successor records
source changes only. Owner Daily acceptance is still required.

### Macro B4 financial, technical and research owners

The B4 inventory records 22 implementation moves (65 → 43 root modules). Evidence
owns financial currency and session coverage contracts. Financial owns the fact
store, filing evidence, refresh and scaleout. Research owns historical market
context and multi-session velocity. Tactical owns technical structure and market
risk. Decision owns the current scenario, leadership and entry triage.

Checkout-relative configuration, historical source labels and the three launchers
keep their previous behavior. The extraction cache reads the packaged verifier
sources. The T0 projection verifier retains the same five input byte sequences as
B3. The dependency policy carries 51 edges already present in the sealed graph,
down from 66. No new Daily measurement is attached to this source transition.

### Macro B5 session projections and inputs

The decision package now owns the research session operation, its delivery
and current product projections, the next-session brief, the action center
and both retained volume and flow readers. The financial package owns
provider semantic qualification. The tactical package owns the recovery
projection beside the breadth input it consumes. These nine transfers
leave 34 Python files at the root.

The Consumer continues to read the serialized brief. Operation identities,
registry locations, policy and output schemas stay unchanged. The structural
workflow compiles the same session module at its package path. Verification
of the B4 and B5 predecessor archives follows release order. The carried
dependency list falls from 51 to 49 with no new runtime cycle.

The remaining root files include executable entrypoints, orchestration that
calls tools, the provider worker bundle, external path contracts and the
historical source registry interface required by sealed callers. The B5
source transition records no new capacity measurement. The next genuine
Owner Daily must cover the deployed chain before Macro C.
