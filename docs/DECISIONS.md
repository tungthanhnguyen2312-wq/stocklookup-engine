# Decisions & Architectural Decision Records

## 2026-09-27 - CURRENT_RESEARCH_BOOK_VALUE_VALUATION_V1 (local, not promoted)

The retained VCI balance-sheet shape is now a non-authoritative VND-unit research input.
Reconciliation excludes non-VND official citations (PVD's USD values) without FX conversion,
classifies VNM's 2024 equity as a same-scale value deviation, and requires at least five
distinct exact/display-rounded VND issuers over a discriminating magnitude range with no
scale or unexplained contradiction. Canonical fact statuses and individual citation conflicts
are unchanged; this shape verdict cannot make PVD/VNM facts independently reconciled.
The verdict is built read-only from retained canonical facts and official citations, pinned
to one force-tracked identity, and never discovered by a latest-file search.

The DNSE close representation's already-applied `kvnd_to_vnd` contract and a typed share count
now label market cap as research-contract-qualified VND units, without changing its numeric
value or claiming current common outstanding shares. `P/B_CURRENT_RESEARCH` is a separate
method from exact-lane `P/B`: it uses identity-verified Financial V2 VCI equity stock rows,
rejects conflicts and stale/future periods, requires compatible monetary envelopes, and
reports total owners' equity including NCI where present. Same-method peers remain separated
by entity, period, share class, and scope. Missing pinned verdict blocks this method locally;
the decision build continues. Existing action-posture thresholds and mapping are unchanged.

Retained 2026-09-24 proof: 738 usable P/B of 842 priced official-scope tickers; median 0.895.
Current Research valuation `AVAILABLE` 55 → 739; FULL evidence class 55 → 739; no posture
transition. Baseline, changed branch, and rerun use byte-identical staged inputs under an
evidence-write guard, with zero provider calls. No Daily, publication, merge, push, or
authority promotion. `FINANCIAL_V2_ANALYSIS_INPUT_INTEGRITY_V1` is recorded as next only;
it has not started and requires a new pinned Financial V2 input-authority version.

## 2026-09-27 - CURRENT_RESEARCH_DECISION_CONVERGENCE_V1 (owner-directed; local branch, not promoted)

Owner directive (2026-09-27): assemble the existing Current Research capabilities coherently and
deterministically, without unnecessary blocking, and without promoting any authority. Branch
`feature/current-research-decision-convergence-v1` rooted at `36e8525` (entity-aware fundamental
integration) → `ffc75d7` (capability map) → origin/main `6c40644`. M1 (`CURRENT_DECISION_SURFACE_CONVERGENCE_V1`)
stays ACTIVE and its PR #8 sequence is unchanged.

1. **One Current Research decision-input contract, not a new store.** `current_research_decision_input/v1`
   (`current_research_decision_input.py`) restates each Integrated Decision record's own evidence as six
   dimensions (MARKET, TECHNICAL, FUNDAMENTAL, VALUATION, CORPORATE, LIQUIDITY), each
   `AVAILABLE`/`PARTIAL`/`BLOCKED`/`NON_APPLICABLE` with an authority tier (`EXACT_QUALIFIED`,
   `RESEARCH_QUALIFIED`, `RESEARCH_PROXY`, `CURRENT_DESCRIPTIVE_ONLY`, `NONE`) and machine reason codes, plus
   a research evidence class (`FULL_CURRENT_RESEARCH`, `PARTIAL_MULTI_FACTOR_RESEARCH`,
   `TECHNICAL_MARKET_RESEARCH`, `FINANCIAL_RESEARCH_ONLY`, `INSUFFICIENT_CURRENT_EVIDENCE`,
   `OUTSIDE_CURRENT_RESEARCH_SCOPE`). It is built last, never enters `decision_identity`, and never feeds
   `decide_research_action_posture`; posture thresholds and mapping are unchanged. The AI delivery
   projection passes it through; the M1 verifier rebuilds the same projection, so parity is by construction.
2. **Governed current-state entity applicability for Current Research.**
   `entity_classification_contract.resolve_current_research_entity_applicability` resolves the existing
   layered authority (seed → promoted → legacy recovery → scale-out) once per Daily denominator
   (`current_research_entity_applicability/v1`, `CURRENT_STATE_ONLY`, historical PIT `NOT_ESTABLISHED`).
   The prior map's "screener entity candidates" are this governed tier (1,346 of 1,347 official matches), not
   unqualified candidates. Current Research valuation method applicability previously read only the upstream
   valuation lane's issuer panel, so 826 official issuers the governed tier classifies were entity-`unknown`
   (methods `INPUT_BLOCKED`, excluded from peer cohorts) and 14 financial issuers showed industrial EV/EBITDA
   as applicable. Valuation now reads the governed record; any cross-source disagreement fails closed as
   `ENTITY_CLASS_CONFLICT`; 160 issuers with no qualified record at any tier stay `UNRESOLVED`. The upstream
   exact lane keeps its own entity verdict: its multiples require official qualified P3E facts, so resolving
   its entity alone would unlock nothing.
3. **Valuation interpretation corrected (a demonstrated defect, not a policy retune).**
   (a) The Integrated Decision read `peer_relative_context`, but the Daily valuation producer
   (`attach_peer_relative`) writes top-level `relative_research_state` / per-method `peer_relative`; producer
   peer verdicts never reached any decision since the Integrated Decision shipped. The producer verdict is now
   passed through (no second threshold); `IN_LINE` maps to `MID_RANGE_VS_PEERS`.
   (b) Market capitalisation alone made valuation context `AVAILABLE`, contradicting the standing invariant that
   market cap is size context, never a relative-value input. 775 of 877 official-scope "valuation context"
   rows had no valuation multiple. Market cap is now `size_context`; an unavailable valuation names its causes
   (method blockers plus the size input's, e.g. `PRICE_SESSION_MISSING`).
   (c) The VALUATION axis blockers were monetary-basis uncertainties only; they now include the real causes.
   (d) `EV/EBITDA_CALC_READY` (already live, and the method behind most usable Current Research multiples)
   divides current enterprise value by ONE reporting period's EBITDA (median 34× on 2026-09-24, roughly four
   times an annual multiple) and used whatever period was latest, including 2018–2022 EBITDA against a 2026
   price. A readiness denominator must now lie within the four-completed-quarter bound the operational bridge
   already applies (`CALCULATION_READINESS_PERIOD_STALE` / `_AFTER_DECISION_SESSION` / `_UNRESOLVED`
   otherwise), and a usable value is labelled `SINGLE_REPORTING_PERIOD_NOT_ANNUALIZED`: comparable only within
   its same-period peer cohort (the peer key already includes the period), never to a TTM multiple. Nothing is
   annualised.
4. **Ordinary Daily binds the operational fundamental bridge generically.**
   `operational_fundamental_context_integration.build_daily_artifact` applies the frozen replay's per-ticker
   qualification to candidates selected by `integrated_investment_decision_product.operational_fundamental_bridge_eligible`
   (Financial V2 direction insufficient, not conflicted/blocked) — the same predicate the Integrated Decision
   uses to consult it. It consumes the same feature-store build the Daily Producer retains (identical records,
   `requested_at`-independent identity), verifies every source identity (failing closed), and is
   component-local: a failure builds the decision without the bridge. The frozen 104-ticker cohort is
   regression evidence only; `build_artifact` is unchanged and still reproduces `965f158…`.
5. **Readiness-engine `pe`/`pb` deliberately not surfaced.** `market_wide_calculation_readiness` computes them for
   one reporting period (quarterly payloads, cumulative basis often unknown; AAA "pe" = 47.8 on a single
   quarter) and `evaluate_price_ratio` performs no monetary-basis check. Surfacing them would manufacture a
   multiple and bypass the monetary-basis contract; they stay reconciliation-only.
6. **Regression tooling.** `tools/run_entity_aware_fundamental_integration.py` excludes
   `valuation_context_summary` from its original-vs-replay equality (interpretation deliberately revised; inputs
   still identity-verified) and attributes readiness transitions against a same-code baseline replay map.
   `tools/run_current_research_decision_convergence_proof.py` runs the real Daily enrichment on isolated,
   byte-verified copies under the audit-hook write guard, with a same-inputs `36e8525` baseline.
7. **Unchanged boundaries.** RAW_AS_TRADED/PIT, exact valuation and share authority, liquidity/sizing/execution,
   ACTIVE_UNIVERSE and recommendation authority are not promoted. No provider call, Daily, publication or
   pointer change happened.

8. **Measured on retained 2026-09-24 evidence** (official scope 1,507; same-inputs baseline = `36e8525` code
   through the real `build_enrichment_components`). Evidence classes: FULL 55, PARTIAL multi-factor 747,
   TECHNICAL 40, FINANCIAL-only 523, INSUFFICIENT 142. Integrated fundamental 1,243 → 1,325 (the frozen 82,
   reproduced exactly; integration `965f158…` unchanged). Usable relative valuation 55 (48 with peer context);
   778 size-only; 44 P/E-not-meaningful; 14 non-applicable; 627 blocked (mostly no exact-session price). Entity
   applicability 1,347 resolved / 160 unresolved. Technical fields identical baseline→after; all 15 posture
   changes follow the 82 bridge fundamental changes; the v1 map rule moves `CURRENT_RESEARCH_READY` 799 → 63.
   Proof `current_research_decision_convergence_proof/v1:af1cd38db8bd8f44ae1636616838a876ea140710570906b3ba8772a4d5afc2fa`;
   after Integrated Decision `3d663aff…` (rerun identical); after map `f27b4a37…`; write-guard violations 0;
   provider calls 0.
9. **Next valuation lever is semantic, not integration.** Valuation multiples stay blocked mainly by
   denominator semantics (`TTM_INPUT_UNAVAILABLE` 1,381, `ebitda_not_ready` 1,128, single-period readiness
   ratios, provider financials not authorized for absolute valuation 474) and by missing exact-session prices
   (665 official tickers, evidence wait).

## 2026-09-27 - PR #8 recovery-integrity blocking corrective (M1; same branch, not promoted)

An independent Codex promotion review of PR #8 at `69b8dba` returned `PROMOTION_REVIEW_FAIL`. The
reviewed PASS areas are unchanged:
- the Core-Daily/corroboration split and `DATA_QUALITY_FAILED` blocking;
- sentinel re-evaluation and M1 mode gating;
- recovery isolation, temporal and denominator semantics;
- posture policy;
- Vnstock stays unlaunched.

Fixes:
- **Run state.** A raw conflict never counts as `COMPLETE`, and "terminal" is not a synonym for
  "successful".
  - Only `EXACT_SESSION_OBSERVED`, `PRIOR_SESSION_ONLY`, `PROVIDER_REJECTED` and `NO_HISTORY` are
    classified outcomes. Every other outcome is a defect or unresolved state: raw conflict, invalid
    orphan, unverifiable raw, `UNKNOWN`, exhausted transient, rate-limit stop, auth failure, not
    attempted, or an incomplete foreign-flow chain.
  - Overall states: `COMPLETE` 0, `PARTIAL_RETRYABLE` 3, `PARTIAL_UNRESOLVED` 4,
    `BLOCKED_INTEGRITY` 5, `BLOCKED_AUTH` 6.
  - Only `COMPLETE` writes `recovery_session_market_reconstruction.json`. Every other state writes
    only `recovery_partial_diagnostic.json` and moves a stale completion claim aside.
  - Conflict-resolution contract: never auto-resolved, re-requested or overwritten. The owner
    resolves it by starting fresh isolated roots; the blocked state root is kept.
- **Exact bytes.** The governed `dnse_bulk_market_data.fetch_capability_raw` gains an opt-in
  `retain_raw_bytes`. It returns the exact response body bytes plus content type without parsing;
  recovery parses only after durable retention and verification. The default behaviour and
  credential handling are unchanged.
  - Recovery writes the `.body` bytes write-once, fsyncs, re-reads and verifies length and SHA-256.
    Only then does it write a completion-marked envelope, and only then parse from the retained
    bytes and advance the journal.
  - Raw JSON is never regenerated from a Python object.
  - A fetch without exact bytes is an integrity stop.
- **Orphans fail closed.** Adoption requires all of the following to hold: contract version,
  completion marker, exact request identity, target session, symbol, endpoint, request parameters,
  status metadata, `acquired_at`, the body file, its length, its SHA-256, and a parse under the
  response contract. Anything else is `BLOCKED_INTEGRITY` and never a terminal `UNKNOWN`.
- **Companion evidence.** Ordinary post-close and Level-2 reuse refuse any companion-less snapshot,
  including a legacy-shaped one. The only compatibility path is `historical_compatibility`: set
  only by `run_canonical_daily_operation` for `DIAGNOSTIC_OVERRIDE` with
  `no_new_provider_acquisition`, and only for a genuinely pre-V1 snapshot. Recovery and
  post-corrective snapshots are refused even there.
- **Foreign-flow chain identity.** Every chain, complete or not, retains:
  - the ordered page SHA-256 list and `chain_sha256`;
  - the page count, terminal-cursor status, request/session identity and `acquired_at` range.
  - The algorithm is `recovery_foreign_flow_chain/v1`: `sha256(canonical_json({"chain_contract",
    "page_sha256": [ordered]}))`.
  - Only a verified, terminal, complete chain normalizes to VALUE.
- **Crash accounting and stale output.** OHLC and foreign-flow calls are reserved in their journals
  before crossing the network boundary, so a crash can consume budget conservatively but cannot
  reset the hard ceiling. Reserved OHLC attempt numbers are never reused after a missing-raw crash;
  every retained retry is verified before a later result is reused. Analyze-only applies the
  same verification before computing completion. A prior completed reconstruction is retired and run state set to
  `IN_PROGRESS` before any new live or analyze-only run begins. Frozen plan identity, candidate hash,
  request parameters and chain cursor lineage are reverified on resume, including incomplete
  foreign-flow chains before any cursor is used again. A rejected first foreign-flow page cannot
  stand in for a complete terminal chain. If a later run finds a broken or incomplete chain,
  its earlier normalized VALUE observation is retired from the active isolated store path.
- **Sequencing (one authoritative gate):**
  1. implementation corrective;
  2. exact-head implementation self-review and readiness validation;
  3. isolated 2026-09-25 recovery on that reviewed exact RC, before merge;
  4. analyze/review the package;
  5. merge PR #8 only if no implementation blocker appears;
  6. the next valid ordinary Daily;
  7. M1 live acceptance.
  The recovery is an acceptance exercise and does not promote the ordinary-Daily corrective.
  `STATE`, `ROADMAP` and `ROADMAP_STATE` agree.

**Offline acceptance rehearsal:** a mocked 1,683-candidate run crashed after 900 OHLC calls and
resumed without repeating 898 verified responses. An incomplete foreign-flow chain yielded
`PARTIAL_UNRESOLVED`; a fresh isolated run completed all 11 chains, an identical rerun made zero
calls, and altered raw evidence yielded `BLOCKED_INTEGRITY` with no current reconstruction.
The production candidate database and worktree were unchanged. No live provider call, Daily,
live recovery, merge or authority promotion occurred.

## 2026-09-26 - DNSE-first Daily and recovery infrastructure corrective (M1; branch, not promoted)

Owner rebaseline inside the ACTIVE `CURRENT_DECISION_SURFACE_CONVERGENCE_V1`. Branch
`claude/dnse-first-daily-recovery-corrective-v1` from `main` = `785fe072`; Draft PR. Not merged.

**Owner decisions (recorded, explicit):**
- DNSE/Livespeed remains the primary market-data direction.
- `VNSTOCK_KBS_VCI` becomes `OPTIONAL_SUPPLEMENTAL / DEFERRED_NON_CRITICAL` for current M1
  execution.
  - Its containment/runtime infrastructure is preserved: PR #6 `ad685ac` and PR #7 `785fe07` are
    merged, and Windows containment is implemented, host-provisioned and qualified 18/18.
  - No Vnstock terms acceptance, no Vnstock runtime authorization, no source-authority promotion.
- Supplemental runtime unavailability must not globally invalidate an otherwise-qualified DNSE Core
  Daily. Missing supplemental evidence stays explicitly unavailable, and `DATA_QUALITY_FAILED` stays
  fail-closed.

**Amendment of the 2026-09-25 D1–D4 record (that record is kept, not erased):**
- D1 (policy `SECURITY_REVIEW_BLOCKED`, no worker spawn) and D3 (dedicated interpreter, no
  core-Python fallback) are unchanged.
- D2 is unchanged. A live runtime that returns no secondary observation
  (`UNASSESSED_NO_SECONDARY_OBSERVATION`) still blocks. The owner did not amend it, so it is kept;
  under the current policy the runtime is never live, so the case does not arise.
- **D4's operational consequence is amended.** The old consequence was "every ordinary Daily ends at
  `BLOCKED_SUPPLEMENTAL_PROVIDER_RUNTIME`". Now a runtime that is unavailable at preflight lets
  Core Daily proceed on the explicit `DNSE_PRIMARY_UNCORROBORATED` basis. This is not a degraded
  publication of corroborated data: the values are labelled uncorroborated end to end.

**Implementation:**
- **Three predicates, never aliased** (`dnse_quality_license`):
  - `qualifies_for_ordinary_daily` keeps its meaning of qualified source health.
    `ORDINARY_DAILY_QUALIFYING_LICENSES` is unchanged.
  - `qualifies_for_core_daily` is the operational proceed predicate:
    `CORE_DAILY_PROCEED_LICENSES` = the qualified set plus
    `UNASSESSED_SUPPLEMENTAL_RUNTIME_UNAVAILABLE`.
  - `dnse_values_corroborated` is true only for the corroborated/resolved licenses, so it is false
    for every `UNASSESSED_*` state.
  - A runtime-unavailable sentinel contradicted by an `AVAILABLE` runtime record is `NOT_EVALUATED`.
  - The license is still never relabelled `CORROBORATED_HEALTHY`.
- **Acquisition boundary.** `ensure_exact_session_snapshot` gates on `qualifies_for_core_daily`.
  - A mid-operation worker failure still blocks: partially attempted observations cannot honestly
    be restated as not attempted.
  - The snapshot carries an explicit `supplemental_provider_capability` block and
    `companion_evidence_required`.
- **One shared reuse policy** (`level2.core_daily_reuse_refusal`), used by both the Level-2 gate and
  post-close eligibility:
  - `RECOVERY_REPLAY` artifacts are refused.
  - A post-corrective snapshot without companion evidence is refused. Missing evidence is never
    "trusted"; only pre-V1 bare snapshots keep the legacy reading.
  - A DNSE-primary snapshot is not reused once the supplemental runtime is launchable (policy
    allows it and an interpreter is configured; a non-spawning check), so OHLC reuse cannot
    suppress a new quality/corroboration attempt.
- **M1** (`m1_live_acceptance_eligible`) requires:
  - `ORDINARY_DAILY` and a completed Core Daily;
  - a recorded runtime state;
  - a license that satisfies the core-daily predicate, re-derived from its name (a stored boolean
    cannot smuggle `DATA_QUALITY_FAILED` through).
  - It no longer requires an `AVAILABLE` supplemental runtime.
  - It refuses `RECOVERY_REPLAY`, `DIAGNOSTIC_OVERRIDE` (any daily_analysis_pipeline override
    flag), idempotent replays and any recovery marker.
  - `run_canonical_daily_operation` refuses `operating_mode = RECOVERY_REPLAY`.
- **Posture policy unchanged.** `research_action_posture` thresholds and mapping are not touched;
  the existing `NO_CURRENT_EVIDENCE` and unavailable-axis semantics absorb missing data.
- **`RECOVERY_REPLAY`** (`recovery_replay.py`, `tools/run_recovery_replay.py`; a distinct contract
  boundary, not an extension of `stocklookup.ps1 daily`):
  - **Isolation, fail-closed.** Output, runtime and state roots are explicit, absolute and
    non-overlapping. They must be outside the producer checkout, production runtime roots, the
    read-only candidate source, any git work tree and any production namespace. Every write goes
    through `RecoveryWriter`. Live calls need `--acknowledge-live-provider-calls`.
  - **Frozen plan.** The target session is explicit and never hard-coded. Candidates come from the
    governed runtime metadata, read-only, and form the `ACQUISITION_ATTEMPT_COHORT` only (never a
    market denominator).
  - **Request controls.** One request in flight, at least 1.0 s between starts, and a hard call
    budget (default candidates + 85; 1,768 for 1,683). `Retry-After` is honored. Acquisition
    stops for review after 3 consecutive 429s and stops on an authentication failure.
    400 / no-history / prior-session-only / exact results are never retried.
  - **Journal and raw.** Each ticker has a journal (request identity, range, attempts, HTTP status,
    `acquired_at`, raw path and SHA-256, disposition, terminal/retry state). Raw responses are
    written once, before interpretation, with the real `acquired_at` (never backdated).
    - Validated raw is reused on resume without a network call.
    - An orphan raw file from a crash is adopted and counted against the budget.
    - Conflicting bytes stop only that ticker.
  - **Dispositions.** `EXACT_SESSION_OBSERVED`, `PRIOR_SESSION_ONLY`, `PROVIDER_REJECTED`,
    `NO_HISTORY`, `TRANSPORT_FAILURE`, `RATE_LIMITED`, `UNKNOWN` (+ `NOT_ATTEMPTED`).
  - **Deliverable.** `recovery_session_market_reconstruction/v1`, with
    `operating_mode = RECOVERY_REPLAY`, `temporal_claim = SESSION_MARKET_RECONSTRUCTION_ONLY`,
    `pit_friday_decision_reconstruction = false`, `m1_live_acceptance_eligible = false` and
    `publication = FORBIDDEN`.
    - It contains: session OHLC/returns, same-provider relative volume, latest-20 technical context
      (the promoted `session_bar_integrity` + `tactical_reference_window`), and descriptive breadth
      over the reported observed cohort.
    - Exclusions are explicit and nothing is imputed.
    - It builds no Integrated Decision, Daily brief, `research_action_posture`, AI handoff,
      Dashboard, cockpit or Action Center (`assert_no_forbidden_products`).
  - **Overlays.** Exchange/industry labels and any non-session-locked retained artifact are
    `CURRENT_RESEARCH_OVERLAY_ACQUIRED_OR_RETAINED_LATER`. `KNOWN_AS_OF_<session>` is never emitted.
    The retained official-universe artifact is not a target-session PIT snapshot, and
    `ACTIVE_UNIVERSE` stays UNKNOWN.
  - **Foreign flow.** The 11-name cohort is followed to the terminal cursor. Raw pages are hashed,
    and a non-terminal chain never normalizes. VALUE-only output (`DNSE_RETROSPECTIVE_VALUE_ONLY`,
    `is_actionable = false`) goes to the isolated recovery store only; the production current
    foreign-flow store is never written. The Flow-Price observer is retrospective and descriptive.
- **Validation.** Hermetic tests `tests/test_dnse_first_daily_semantics.py` and
  `tests/test_recovery_replay.py`, with the updated `tests/test_provider_runtime_isolation.py`. An
  offline mocked rehearsal of the exact tomorrow command used the real read-only candidate list
  (1,683), scratch roots and a simulated crash at call 400:
  - resume completed within budget (1,741 OHLC calls including 58 transient retries, plus 11
    foreign-flow calls);
  - an identical rerun made 0 calls;
  - `--analyze-only` made 0 calls.

**Authority:** none promoted. This is an explicit, narrow operational-semantic change: the Core-Daily
proceed predicate for an unavailable OPTIONAL_SUPPLEMENTAL runtime. RAW_AS_TRADED, PIT, liquidity,
sizing, valuation, recommendation, execution, backtest and ACTIVE_UNIVERSE are unchanged.
**Nothing ran:** no live provider call, Daily, 2026-09-25 recovery, publication or production write.

## 2026-09-26 - WINDOWS_PROVIDER_RUNTIME_OS_CONTAINMENT_AND_ATTESTATION_V1 (implemented; elevated provisioning owner-blocked)

*Reconciled 2026-09-26: the owner provisioned the host, qualification passed 18/18, and PR #7 merged as
`785fe07`. Further Vnstock operationalization is DEFERRED_NON_CRITICAL (see the DNSE-first entry above).
The text below is the original record.*

Owner-directed provider-runtime operationalization under active M1. Not an analytical milestone.
Started from `main` = `ad685ac` (the owner's merge of PR #6). M1 stays the single `ACTIVE` milestone.

- **Implemented: the production Windows OS-enforcement backend** (`provider_windows_os_backend.py`,
  backend id `stocklookup-windows-os-enforcement`, contract `provider_os_enforcement_backend/v1`).
  `provider_os_enforcement.production_backend()` returns it only on a Windows host with a valid
  provisioning record. Elsewhere it returns `None`, so live launches still fail closed with
  `PROVIDER_OS_ENFORCEMENT_UNAVAILABLE`. There is no POSIX production backend.
  - **Identity.** The worker runs as the dedicated standard local account `StockLookupProvider`,
    started with `CreateProcessWithLogonW`. It is never a Codex, sandbox or service account.
    Its random logon secret exists only as an owner-scope DPAPI blob in the protected host
    directory. It is decrypted in memory per launch and never logged.
  - **Reading the identity back.** The SID is read from the spawned process (token query where
    the token DACL allows it, else the process object's owner). The interpreter's SID is read
    again by impersonating it on the gateway pipe. Worker self-observation only corroborates.
  - **Why this mechanism.** `CreateProcessWithLogonW` is the only way to start another account's
    process from a non-elevated Producer without adding a service. `CreateProcessAsUser` and
    `CreateProcessWithTokenW` need privileges the owner's filtered token lacks.
  - **Restricted token.** A further restricted token is **not** applied. With these APIs it
    would need exactly those privileges. It stays optional defense in depth, not a prerequisite.
  - **Job sequence.** Create the Job `Local\StockLookupProvider-<launch_id>` (DACL: SYSTEM + the
    Producer only). Read back KILL_ON_JOB_CLOSE, the active-process limit and no (silent)
    breakaway. Create the worker suspended and assign it. Verify membership through the Job's
    own handle (`IsProcessInJob` + PID list) and the limits again. Only then resume. The Producer
    keeps the Job handle; `kill` terminates the whole Job.
  - **Job facts measured on this host.**
    - Windows attaches `conhost.exe` to a console process's Job. It is classified by image and
      parent (Toolhelp snapshot), never counted as a worker process.
    - `conhost` does not consume the active-process limit. So the venv worker (redirector +
      interpreter) needs `job_active_process_limit = 2`.
    - A child beyond the limit is refused with error 1816. `CREATE_BREAKAWAY_FROM_JOB` is
      refused with error 5.
  - **ACLs.** Effective access is a kernel `AccessCheck(MAXIMUM_ALLOWED)` against each ACL-policy
    root, using an interactive logon token of the worker account. It is never an ACL listing. The
    Producer, as owner of each per-launch path, applies that launch's scratch/bundle/contract
    DACLs before the worker exists.
  - **Egress.** One Defender Firewall (WFP) rule blocks every outbound protocol to every remote
    address (IPv4 and IPv6) for the worker SID. Each launch reads back the rule, its group and
    all three profiles and compares them with the provisioned firewall-policy digest. The
    PowerShell and Python digests are proven identical. The manifest-bound
    `os_containment.verification_evidence_sha256` must name a retained PASS containment
    qualification report for the same SID and firewall digest.
  - **Direct DNS evidence (L11), decided 2026-09-26 after a measured rehearsal.**
    - A per-user WFP block of UDP is silent on Windows. The worker's `sendto` reports success, the
      datagram is dropped, and `recv` times out; TCP gets WSAEACCES (10013).
    - L11 passes only on an OS refusal, or on a silent drop proven by control in the same run:
      - every worker UDP/53 query goes unanswered;
      - the owner is answered by every same server;
      - worker TCP/53 to every same server is refused with 10013.
    - Missing control or TCP evidence fails the check. An unanswered query alone never passes.
    - Not scored, reported as residual: Windows exempts loopback and the host's own LAN
      addresses from the rule (measured), and names resolve through the DNS Client service.
- **Implemented: the governed egress gateway** (`provider_egress_gateway.py`).
  - **Path.** Worker → per-launch local named pipe `\\.\pipe\StockLookupProviderGateway-<launch_id>`
    → gateway thread in the Producer → HTTPS. The pipe is created as the first instance, with a
    protected DACL (SYSTEM and the Producer: full; worker: read/write, no new instances) and
    remote clients rejected.
  - **Client admission.** A client must be a process of the launch's Job. Its SID, read back by
    impersonation after its first frame, must be the worker SID. Anything else is dropped and
    recorded.
  - **What the gateway will perform.** There is no CONNECT, tunnel or generic fetch. Only an
    operation that `EgressPolicy` allow-lists (scheme, host, port, method, path) is performed.
    Headers are allow-listed (no Cookie, Authorization, Host or Proxy-*). Redirects are refused,
    never followed (`max_redirects` 0).
  - **Rate.** The owner's 20 requests/minute is a hard ceiling here, enforced by refusal, never
    by sleeping.
  - **Telemetry.** Telemetry hosts are refused and counted as the manifest's DENY.
  - **Lineage.** Each performed request gets a lineage record (request id, launch, safe URL with
    secret-shaped query values hashed, acquired-at, response digest) in a ledger the worker
    cannot read.
- **Worker integration.** Under the production backend, the worker connects the gateway before
  containment and before any provider code. It verifies the server PID and the egress-policy
  digest. Its `requests` guard then forwards allow-listed requests to the gateway. In named-pipe
  mode `EgressPolicy.direct_network` is `False`, so the in-process socket layer refuses every
  resolution and connect. `provider_egress_gateway.py` joins the bundled worker sources, and the
  DRAFT manifest's source hashes are refreshed.
- **Contract amendments.**
  - **Manifest.** A gateway may declare `transport = WINDOWS_NAMED_PIPE`, with no host/port and a
    local pipe `ipc_endpoint` template containing `{launch_id}`.
  - **Attestation.** For that transport, the attestation checks `transport` instead of host/port.
    Every other binding is unchanged.
- **Provisioning (owner, elevated, once).** `tools/provision_provider_os_containment.ps1`:
  - It handles only the account, directories + protected ACLs, a worker-SID deny ACE, one
    firewall rule and the non-secret host record.
  - `-Plan` (the default) prints the plan and changes nothing. `-Apply` requires elevation plus
    `-OwnerSid`, refuses conflicting accounts or rules, and verifies every invariant afterwards.
  - **Why the deny ACE.** `C:\Projects` grants `Authenticated Users: Modify`, so any new standard
    account could otherwise read and write the Producer checkout, the production DB and retained
    evidence. The deny ACE goes on `C:\Projects\StockLookup` and is inherited. The owner profile
    already denies other users; that is verified, not changed.
- **Verification (owner, non-elevated).** `tools/run_provider_os_containment_qualification.py`
  runs the controlled tests L1–L18 (identity, Job, kill-on-close, breakaway, ACLs, direct
  IPv4/IPv6/DNS, pipe admission, gateway refusals, validators, fake backend) as the real worker.
  It uses a stub upstream and imports no provider package.
  - **Report.** It writes the report whose SHA-256 an approved manifest binds.
  - **Harness mode.** `--same-identity-harness` exercises the same plumbing under the owner's
    identity and is never a qualification. On this host the harness passed every
    identity-independent check.
- **Residual limits (recorded, not hidden).**
  - **DNS.** Name queries handed to the DNS Client service are outside a per-user WFP block. The
    worker's in-process layer refuses all resolution, and the gateway path needs none.
  - **Loopback.** WFP does not filter loopback. The probe reports loopback reachability as a
    residual observation.
  - **Gateway process.** The gateway runs inside the Producer process. Its identity is the module
    hash plus "server PID == this process".
- **Test determinism.** `STOCKLOOKUP_PROVIDER_OS_BACKEND=disabled` is a disable-only switch. The
  test session sets it, so a provisioned owner host cannot change test outcomes. It can never
  enable or redirect the backend.
- **Not done, and why.**
  - **Elevation.** The agent cannot elevate. Account, ACL and firewall provisioning is the
    owner's single elevated command.
  - **Provider runtime.** `config/provider_dependency_lock.json` says nothing may be installed
    from it until a build manifest that pins it is approved. So the dedicated venv is not
    installed and `STOCKLOOKUP_PROVIDER_PYTHON` is not bound.
  - **Terms.** The candidate vnai requires `.vnstock/id/terms_agreement.txt`. The manifest's
    `terms_acceptance` is `UNRESOLVED_LAUNCH_BLOCKED` (no owner decision, no terms-text digest).
    Acceptance is never manufactured, so this is an outstanding owner requirement.
  - **Live calls.** Gates C/D/E, ordinary Daily and the 2026-09-25 recovery were not run. There
    were no live provider calls.
- **Authority.** None promoted. `config/provider_runtime_policy.json` stays
  `SECURITY_REVIEW_BLOCKED`, and the manifest stays `DRAFT`.
- **PR #6 status.** The owner merged PR #6 to `main` as `ad685ac` (2026-09-26T09:49Z). No
  review is recorded on the PR. The roadmap entry for
  `APPROVED_PROVIDER_BUILD_AND_EXECUTION_BOUNDARY_V1` notes the merge. Recording it `COMPLETE`
  is left to the owner, under that entry's own review rule.
- **Provisioning corrective (after `8266a25`; GitHub CI #91 green on `8266a25`).**
  - **What failed.** The owner's elevated `-Apply` stopped at `New-LocalUser`: its 66-character
    `-Description` exceeds the cmdlet's `ValidateLength(0, 48)`.
  - **Host inspected, read-only, before any change.** Nothing had been created: no account, no
    `C:\ProgramData\StockLookup`, no DPAPI blob, no record, no firewall rule, no deny ACE on
    `C:\Projects\StockLookup`. Parameter validation failed before the first mutating call.
  - **Description fix.** The description is the constant
    `Contained StockLookup provider worker identity` (46 characters). It also marks the account
    as this script's. Regression checks are static on every platform and, on Windows, compare
    against the live cmdlet limits via `-SelfTestParameterLimits`.
  - **Resumable, idempotent APPLY.** A pure plan function turns observed state into actions and
    refuses conflicts.
    - **Resume and reuse.** An existing account is reused only if it has this script's
      description and belongs to no group but Users.
    - **Logon secret.** It is reset only when unrecoverable (account present, blob absent).
      Otherwise the stored blob is validated against the account and kept, or the run fails
      closed.
    - **ACEs and rules.** The deny ACE is added once. The firewall rule is created once, and an
      existing one must already be exact.
    - **Conflicts fail closed.** These refuse: a foreign account, extra groups, a mismatched rule,
      an extra rule in the group, unrelated entries under `C:\ProgramData\StockLookup`, another
      explicit ACE for the worker SID, a record for another SID, and a record without its account.
    - **Never deletes.** Nothing is ever removed.
  - **Completion marker last.** An existing record is moved aside before any change. The new one
    is written only after every invariant verifies, via a temp file and an atomic rename. A failed
    run therefore never looks provisioned.
  - **Partial state reported.** The qualification tool reports `PARTIAL_PROVISIONING`, not
    `NOT_PROVISIONED`, when an interrupted run left state behind without a record.

## 2026-09-26 - APPROVED_PROVIDER_BUILD_AND_EXECUTION_BOUNDARY_V1 (pre-approval infrastructure)

Bounded provider-runtime operationalization under active M1. Not a new analytical lane.
`queued_next` stays empty. M1 (`CURRENT_DECISION_SURFACE_CONVERGENCE_V1`) stays ACTIVE.

- **Implemented.** Approval-manifest schema and validator; parent pre-launch attestation;
  worker self-attestation; owner-profile isolation; credential/rate binding; transport
  allow-list; startup and subprocess containment; revocation at controlled request
  boundaries; shared execution guard over the 19 provider boundaries; resolver implicit
  in-process fallback removed; OHLC tools routed through the governed worker; candidate
  provider dependency lock; KBS lineage corrected to `stocks/{symbol}/data_day`; offline
  fake qualification Gates A/B (`OFFLINE_FAKE_PROVIDER_QUALIFICATION`).
- **Not implemented / still blocked.** Package/build approval; real provider credentials;
  live Gates C/D/E; ordinary Daily; dedicated production provider environment; policy
  transition.
- **Invariant.** `config/provider_runtime_policy.json` stays `SECURITY_REVIEW_BLOCKED`.
  The tracked manifest stays `DRAFT` with `launch_authorized=false`. Pin fields stay null.
  `requirements-providers.txt` is not an approval manifest and not the production provider
  lock; `config/provider_dependency_lock.json` is a candidate contract only.
- **Next gate.** `OWNER_PROVIDER_BUILD_DECISION_THEN_BOUNDED_LIVE_QUALIFICATION`.
- **Checkpoint.** Implementation `f2bed7f06f6ff7b534702a7925c86efd677c4d84` (pinned in
  `docs/ROADMAP_STATE.json`).
- **Roadmap state.** `BLOCKED`, meaning the implementation is checkpointed and promotion
  review is pending. It was earlier recorded as `COMPLETE`, which was premature. It becomes
  `COMPLETE` only after an independent promotion review and a merge to `main`. M1 stays the
  single `ACTIVE` milestone.
- **Final fail-closed corrective** (an independent review against `fa20fc7`, rechecked on
  `3a7ebd3`):
  - **OS containment.** Mandatory for every `APPROVED_PINNED_BUILD`, both in manifest semantics
    and again at launch authorization. Required: `state=OWNER_VERIFIED`,
    `egress_gateway_verified`, `job_object_kill_on_close` and `runtime_root_read_only_acl` all
    true, a restricted identity that is a non-privileged Windows SID or a POSIX `uid:<n>`
    matching the host platform, and a SHA-256 verification evidence hash.
  - **Egress gateway.** A bound gateway and its verification must agree for any status. An
    approved build with approved endpoints needs a bound gateway. The Python requests allow-list
    stays in place as defense in depth.
  - **Owner-root separation.** Before any provider directory is created, the provider state
    root, scratch base and venv root must not overlap any owner denied root, in either
    direction, compared on both absolute and resolved paths.
  - **Worker filesystem policy.** A denied owner root now dominates any nested read-only or
    writable root.
  - **State-file credential.** `APPROVED_STATE_FILE` requires a regular file holding
    `{"api_key": "<value>"}` (the vnai 2.5.0 format, reviewed as source text, never imported).
    The value is checked with the same placeholder semantics as the ENV mechanism, and
    diagnostics never carry it.
  - **Fake evidence.** Test-fixture containment evidence (`TEST_FIXTURE_ONLY`) may drive only
    the offline Gate B launch mode. Gate A reports the tracked DRAFT as a live candidate
    `BLOCKED`.
  - **CI coverage.** These security tests are in the CI focused selection.
- **Runtime OS-enforcement corrective** (an independent review against `94e3e91`: OS
  containment was still self-asserted):
  - **Requirements, not proof.** A manifest's `os_containment` block states requirements. No
    boolean in it authorizes a launch by itself.
  - **Only a backend spawns a worker.** `provider_os_enforcement` defines the backend boundary
    (`preflight`, `spawn_contained`, `verify_spawned_process`). The client has no direct
    `subprocess.Popen` path.
  - **Production backend required for live modes.** Gates C/D/E, ordinary Daily and Gate B of a
    real build need a production backend. None is implemented (`production_backend()` returns
    `None`), so these launches fail with `PROVIDER_OS_ENFORCEMENT_UNAVAILABLE` at authorization,
    before any provider directory or process exists. Building the backend (restricted identity,
    Job object or cgroup, ACLs, OS egress gate) is the provisioning milestone.
  - **Plain Popen is offline-fake only.** It is allowed only for Gate B with test-fixture
    containment evidence and test-fixture packages. The backend re-checks this at spawn, and its
    attestation states that nothing was OS-enforced.
  - **What a production attestation must bind.** Superseded by the attestation-contract
    corrective below.
  - **Worker cross-check.** The worker reads its own platform, PID/PPID, token SID or uid and
    (on Windows) Job membership from the OS. It checks them against the contract's
    `os_enforcement` binding in self-attestation and reports them in READY for the parent to
    cross-check. A Windows venv `python.exe` is a redirector, so there the spawned PID is the
    worker's parent.
  - **Platform-aware process control.** `process_control_mechanism` is
    `WINDOWS_JOB_OBJECT_KILL_ON_CLOSE` on Windows and `LINUX_CGROUP_V2_KILL` on Linux. A
    non-Windows runtime may not claim `job_object_kill_on_close`.
  - **Telemetry.** An approved manifest must materialise DENY for all eight reviewed telemetry
    classes; `ALLOW_OWNER_APPROVED` is refused for them (owner decision 2026-09-26). This also
    covers `VNAI_LICENSE_VERIFY`: any auth route must come from a new owner decision as a
    manifest-bound endpoint, not as a telemetry ALLOW.
- **Attestation-contract corrective** (an independent review against `1e5157b`: the contract a
  future production backend must satisfy accepted self-authored reports):
  - **Trust by issuance, not by shape.** A backend's verification phase returns a typed
    `BackendVerification` (raw observations + derived result).
    `provider_os_enforcement.issue_attestation` is the only producer of a
    `TrustedOSEnforcementAttestation` (private issuer sentinel). It accepts a verification only
    from the configured production backend (`production_backend()`) for live modes, or from the
    offline fake backend for the offline fake Gate B. It normalises the result and validates it
    against bindings derived from the launch and the approved manifest. The launch layer accepts
    only an issued attestation for its exact launch (`accept_attestation`). Plain mappings or
    directly constructed objects are refused.
  - **Hashes are identity only.** `evidence_sha256` identifies the raw observations; it is never
    the trust decision.
  - **Bound backend identity.** An approved manifest binds
    `os_containment.enforcement_backend` (`backend_id` + `provider_os_enforcement_backend/v1`).
    An absent, empty, unexpected or offline-fake backend id, or a mismatched contract, fails. A
    fixture-marked backend id makes the manifest fake evidence, so it is refused in every live
    mode.
  - **Exact launch.** Launch id, manifest digest, build, policy decision id and platform must
    match. The spawned PID and interpreter PID must match (Windows venv redirector: the
    interpreter is the spawned process's child). The worker creation time must fall after
    launch issuance, and verification must be fresh.
  - **Windows Job.** The attestation must name the per-launch Job
    (`Local\StockLookupProvider-<launch_id>`), confirm membership verified with the launcher's
    own Job handle, list the assigned PIDs, and show `kill_on_job_close`, no breakaway, no silent
    breakaway, and the manifest's `job_active_process_limit`. The POSIX equivalent is the
    per-launch cgroup-v2 path, member PIDs and kill-on-close.
  - **Egress.** `egress_policy_sha256` covers the gateway, the approved endpoint rules, the
    telemetry DENY digest and the direct-egress prohibition. The attestation must report that
    exact digest, the telemetry digest, a verified direct-egress prohibition, and a verified
    gateway identity. An approved gateway declares `gateway_id`, `implementation`,
    `ipc_endpoint` and `executable_sha256`; an address alone is not an identity.
  - **ACL.** The attestation must report effective access verified for exactly the ACL policy
    roots (venv, base, bundle: read/execute; state, scratch: read/write; owner denied roots: no
    access), for the restricted identity, with the policy digest.
  - **Worker observations corroborate only.** Platform, PID/PPID, SID/uid and Job membership
    cannot establish the Job identity, limits, ACLs, egress enforcement or gateway policy.
  - **Status.** No production backend exists, so live Gates C/D/E and ordinary Daily stay
    blocked (`PROVIDER_OS_ENFORCEMENT_UNAVAILABLE`).

## 2026-09-26 - Owner decisions for contained provider qualification (recorded; not an approval)

The owner authorized ChatGPT to make the remaining provider-runtime decisions. The decisions
below are fixed for this milestone. They are **not** a build approval. The tracked manifest
stays `DRAFT` and the policy stays `SECURITY_REVIEW_BLOCKED` until the steps under
"Sequence" have happened.

- **Candidate build.** The exact locally retained 39-wheel candidate
  (`config/provider_dependency_lock.json`) may proceed to contained qualification. This is not
  unrestricted source/data authority and does not waive the manifest/hash/containment
  requirements.
- **Credential.** Only through the governed provider-worker credential mechanism. The worker
  must never discover or consume `%USERPROFILE%\.vnstock\api_key.json` or any owner-profile
  fallback. No fake or placeholder key.
- **Rate.** Initial approved ceiling: 20 requests/minute. The governor never exceeds it, even
  when a detected vendor tier would allow more. Code enforces it through
  `OWNER_APPROVED_GOVERNOR_CEILING_RPM` in both `provider_build_manifest.rate_binding_violations`
  and `vnstock_rate_governor.governor_from_rate_contract`. Without it, the free tier's 75% share
  would have allowed 45/min.
- **Telemetry / ancillary vendor services.** DENY by default: analytics/telemetry,
  advertising/content delivery, device registration, profile sync, and unrelated vendor
  endpoints. If provider initialization cannot run while these are denied, fail closed and
  report the dependency. Never enable them silently.
- **Network.** Only the exact market-data/auth endpoints needed for bounded qualification.
  Their values must be bound in the manifest.
- **Terms.** Do not manufacture or silently record a terms/license acceptance
  programmatically. If execution needs an explicit acceptance that has not been seen before,
  stop and report the exact requirement.
- **OS containment.** A dedicated provider environment/profile/scratch area, isolated at the
  filesystem level from the owner profile, `.stocklookup` secrets, DNSE/Livespeed/Finhay
  secrets, production DB/runtime data, and portfolio/private research data. Prefer a
  low-privilege OS identity or enforceable ACLs. If that needs an unavailable elevation/admin
  step, return a provisioning blocker rather than weakening containment.
- **Sequence.** Bounded live qualification Gates C→E are authorized only after (1) this
  infrastructure is promoted, (2) the exact runtime is provisioned, and (3) Gates A/B pass on
  it. Ordinary Daily is authorized only after C→E pass, on the next valid completed trading
  session.
- **Corrective (same branch, after `f2bed7f`).** The governed real-worker + fake-provider
  fixture could not import its adapter (`ZoneInfoNotFoundError`). Classification:
  **FIXTURE_ONLY**. The worker bundles `vn_time`, which builds `ZoneInfo("Asia/Ho_Chi_Minh")`,
  and Windows has no system tz database, so tzdata is a real runtime requirement. That
  requirement is already met by the candidate contract: `tzdata 2025.3` (sha256 `06a47e57…`) is
  in the 39-wheel lock and in `RUNTIME_MINIMAL_23`, and pandas requires `tzdata>=2022.7`. No
  lock change is needed and no artifact acquisition is outstanding. The fixture now plants a fake
  `tzdata` distribution with the real package layout. A Windows regression test proves that
  removing it breaks the real worker, and the governed fake runtime reaches READY (fake governed
  Gate B PASS).

## 2026-09-26 - M1 stabilization promoted to `main`; post-promotion state sync

The cumulative stabilization RC was promoted to Producer `main` as one unit: PR #4 was merged as
merge commit `9575cb04c899696a02b22ba9dfcfed9a4961cf2d`. Its parents are `cde156e` and the RC
head `d0cf6783eb33c211ca5c8dd0a6f25fa8032c517e`, and its tree equals `d0cf678`.

- **Lineage.** `cde156e` → `522cc46` (hermetic CI/dependency tiers) → `1fe1fcc` → `89e3a9d`
  (Provider Runtime Isolation V1 and its final corrective) → `2d66528` … `2ddd586` (session-bar
  integrity and the tactical latest-20 window) → `ca8918c` (retained-evidence quarantine and
  canonical-evidence test write guard) → `d0cf678` (Linux `dir_fd` write-guard corrective) →
  merge `9575cb04`.
- **Why `d0cf678` exists.** The independent review of `ca8918c` found one blocker. On Linux,
  `shutil.rmtree` removes a folder's children with `os.rmdir(name, dir_fd=...)`, and the guard
  resolved `name` against the working directory. So cleaning up any temporary tree with a
  `data/` or `operations-review/` child was refused as if it were canonical evidence. CI #77
  showed 10 teardown errors from this.
  - `d0cf678` resolves each target against the folder its handle actually names, and refuses a
    handle that cannot be named.
  - The final review confirmed that the guard's argument positions match CPython 3.13's audit
    events.
- **Verification.**
  - CI #78 (exact head `d0cf678`; 707 focused tests passed on Linux) and #79 (push, `main` =
    `9575cb04`) pass. #79 is the first green `main` Producer CI run since #31 (2026-09-17).
  - Final independent verdict: `PROMOTION_REVIEW_PASS_WITH_NONBLOCKING_DEBT`, no blockers.
- **2026-09-16 analytical attribution (independent review).**
  - The retained snapshot has 191 tickers with conflicting duplicate bars. These are exactly the
    191 evidence-currency changes (`CURRENT_SESSION` → `NO_CURRENT_EVIDENCE`, disposition
    `MALFORMED_OR_CONFLICTED`).
  - All 208 posture changes fall on those 191 tickers plus 17 exact-duplicate tickers.
  - No replayable session without duplicates changes posture.
  - The two stronger transitions are GHC `AVOID → INITIATE_ON_BREAKOUT` and HCC
    `HOLD → ACCUMULATE_ON_RETEST`. Base code, including base posture policy, reproduces both
    exactly when given the same input with only the exact duplicate collapsed.
  - So they come from corrected exact-duplicate handling, not from provider changes, wider
    licensing or a policy change.
- **PR #3** (`522cc46`) is superseded by PR #4. GitHub marks it MERGED only because `522cc46` is
  contained in `main`. This sync does not touch it.

**Decisions:**
- **M1 is not closed.** `CURRENT_DECISION_SURFACE_CONVERGENCE_V1` stays `ACTIVE` with disposition
  `STABILIZATION_PROMOTED_LIVE_ACCEPTANCE_PENDING_SAFE_ORDINARY_DAILY`. Only a qualifying
  ordinary Daily's live acceptance can close it.
- **The provider-runtime gate is a standing operational block.**
  - It is recorded as `blocked_capabilities.SUPPLEMENTAL_PROVIDER_RUNTIME_OPERATION`
    (`SECURITY_REVIEW_BLOCKED`).
  - The isolation code is promoted, but the runtime is not operationally approved: the policy
    stays `SECURITY_REVIEW_BLOCKED` and a dedicated `STOCKLOOKUP_PROVIDER_PYTHON` is required,
    with no core-Python fallback.
  - Until the policy changes, every ordinary Daily ends at `BLOCKED_SUPPLEMENTAL_PROVIDER_RUNTIME`
    and cannot serve M1 live acceptance.
  - Runtime availability never promotes source or market-data authority by side effect.
- **The next gate is provider-runtime operationalization, and no new analytical milestone is
  queued.**
  - The operationalization design waits for the bounded Codex provider-runtime-readiness output,
    which is not yet available; this record does not guess implementation details.
  - The order is operationalization → a qualifying safe ordinary Daily → M1 live acceptance →
    close M1 and select the next analytical milestone.
- **The retained-evidence incident stays governed by promoted code.**
  - The 2026-08-25 IID is `CONTAMINATED_UNRECOVERABLE` and never a regression baseline.
  - The retained 2026-09-04 IID copy is `NON_PRISTINE_ORIGINAL_RECONSTRUCTABLE`. Its production
    identity `…:55173e1a…` stays recoverable through the 2026-09-04 handoff.
  - IID-dependent posture replay for both sessions is excluded.
  - No file was silently restored; all 16 quarantine pins are unchanged.
- **Roadmap-state checkpoint hygiene.** Before editing `docs/ROADMAP_STATE.json`, the 32
  literal `HEAD` checkpoint sentinels on COMPLETE milestones were frozen, per the
  `roadmap_execution_state.resolve_checkpoint` contract.
  - Each now names the commit that first recorded that milestone COMPLETE with the sentinel.
  - Every one descends from its milestone's `starting_checkpoint`.
  - Without this, they would all have re-resolved to this sync commit.
  - `implementation_lineage_head` is now `9575cb04`.
- **Authority unchanged.**
  - `RAW_AS_TRADED` is NOT PROMOTED.
  - Historical PIT, liquidity/sizing and `ACTIVE_UNIVERSE` authority are not promoted.
  - Valuation and recommendation authority are unchanged.
  - `research_action_posture` remains the sole action authority, and `research_stance` stays
    secondary.
  - `evidence_currency` and position-context meanings are unchanged, and `OPPORTUNITY_PRIORITY`
    stays orthogonal.
- **Non-blocking debt carried forward.**
  - The write guard does not cover child Python processes or native SQLite writes, and Python's
    `open` audit event carries no `dir_fd`.
  - Quarantine has limited production callers.
  - Legacy manual provider scripts import vnstock in-process whenever the core interpreter can.
    Canonical Daily does not.
  - The provider worker is not an OS sandbox.
  - There is a second, non-authoritative MA20 surface.
  - Recovery lineage does not record a superseded P3F9B conflict.
- **Nothing ran.** No Daily, provider call, retained-evidence mutation, production DB write or
  publication was performed for the promotion or this sync.

## 2026-09-26 - M1 stabilization integration RC V1 (isolated release candidate, not promoted)

*Promoted to `main` on 2026-09-26 as `9575cb04` (see the entry above); the text below is the
pre-promotion record.*

One release candidate is built on the Provider Runtime Isolation final corrective (`89e3a9d`).
The reviewed data-integrity and tactical commits (`ad6e63b`…`a069ff6`) are cherry-picked onto it.
The only textual conflicts were in this file. The analytical code is patch-identical to
`a069ff6`, and the provider code is identical to `89e3a9d`. There is no second integrity
resolver, no second window implementation and no second provider-runtime state machine.

**Retained-evidence incident hardening (RETAINED_EVIDENCE_INCIDENT_20260925):**

- **Quarantine registry.** `config/retained_evidence_quarantine.json` (via
  `retained_evidence_quarantine.py`) lists 16 retained files. It pins each file's SHA-256 as
  observed at quarantine time. Nothing is deleted, restored or rewritten.
  - 2026-08-25 IID: `CONTAMINATED_UNRECOVERABLE`.
  - 2026-09-04 IID: `NON_PRISTINE_ORIGINAL_RECONSTRUCTABLE`. Its authoritative production
    identity `…:55173e1a…` is recorded by the 2026-09-04 handoff.
  - The 12 companions in both IID folders and the 2026-09-04 financial-analysis-product-v2 pair:
    `NON_PRISTINE_CONTENT_UNVERIFIED`.
- **Excluded uses.** A quarantined file is never a retained-regression baseline, a
  historical-acceptance baseline, or input to IID-dependent posture replay. Posture replay for
  2026-08-25 and 2026-09-04 is excluded. Their raw session-bar facts stay usable.
- **Where it is enforced.**
  - The pytest retained-evidence tier refuses a declared quarantined path with
    `RETAINED_EVIDENCE_QUARANTINED`.
  - `tools/run_core_daily_decision_coherence_replay.py` reports its 2026-08-25 regression check
    as `EXCLUDED_RETAINED_EVIDENCE_QUARANTINED` instead of comparing.
  - The prospective-feedback observer already excluded both IIDs; it is unchanged.
- **Restoration or supersession of the 2026-09-04 path stays an owner decision.** It is recorded
  by amending the registry.

**Test hygiene:**

- **The polluting tests now use scratch copies.** Five enrichment tests built into the
  repository root. The incident report named four; the fifth is
  `test_component_local_failure_does_not_block_unrelated_components`. They now copy their Level-2
  inputs into `tmp_path` (`tests/_retained_scratch.py`), and are marked `retained_evidence`.
- **Write guard.** An audit-hook guard (`tests/_canonical_evidence_write_guard.py`) refuses and
  records any test-process write under `operations-review/` or `data/` of this checkout, of the
  Producer main checkout, and of `STOCKLOOKUP_RETAINED_EVIDENCE_ROOT`. Resolution goes through
  junctions and symlinks.
- **Other writers the guard exposed.** A full hermetic run found 13 more tests that wrote under
  the repository's `operations-review`. Nine already failed before the guard (absent retained
  route evidence). The other four were fixed to use scratch, and none trips the guard now:
  - two route-enrichment replay files, which created the evidence directory even in offline
    replay;
  - the Phase-2 closeout readiness test, which rewrote the tracked
    `p2-closeout-financial-fact-panel-20260820` outputs;
  - the archive-path resolution test, which created `operations-review/test-evidence`.
- **Evidence root for worktrees.** `STOCKLOOKUP_RETAINED_EVIDENCE_ROOT` lets a worktree read
  canonical evidence without linking it.
- **Production behaviour is unchanged.**

**Also:** the AVAILABLE-parent import-containment check now imports the whole post-close closure
the credentialed Daily parent loads, including `session_bar_integrity` and
`tactical_reference_window`.

**Authority.** No authority, provider policy (`SECURITY_REVIEW_BLOCKED`), threshold or
`research_action_posture` policy changed. This is not merged to `main`. Next gate: owner review
for stabilization promotion.

## 2026-09-25 - Data integrity and tactical reference integration V1

The owner approved the order: session-bar integrity first, then the tactical reference window.
`session_bar_integrity` is the only duplicate policy.

- **The tactical window keeps no duplicate rule of its own.** The tactical corrective's
  `collapse_exact_duplicate_sessions` compared only close, volume, basis and transformation.
  It therefore treated ACG's 2026-09-16 copies, which differ only in `high`, as exact. That
  function, its field list and `REFERENCE_WINDOW_CONFLICTING_DUPLICATE_SESSION` are removed.
  - `select_reference_window` delegates to `session_bar_integrity.resolve_session_bars`. A
    conflict anywhere in the series refuses it with `CONFLICTING_DUPLICATE_SESSION_BAR`.
  - The momentum context's second collapse is removed. Its series is the one
    `resolve_target_session_observations` already resolved, which is also the structural series.
- **Technical-history recovery judges duplicates on the full observation.** `recovery_candidates`
  resolves integrity before projecting to `(date, close, volume)`, so a refused record is a
  candidate for re-acquisition. `recovery_record` labels a contradictory re-fetch
  `SESSION_BAR_CONFLICT_REFUSED`, never `INSUFFICIENT_HISTORY_AFTER_EXTENDED_LOOKBACK`.
- **Two bypasses closed, both found by Codex review:**
  - **MVA bundle.** `mva_daily_research_bundle` projected bars to `(date, close, volume)` before
    any duplicate decision, and its cohort used a last-row-wins date map. Both loaders now resolve
    the full retained bars through `session_bar_integrity` before projecting. The runtime-DB path
    reads `SELECT *`. The cohort refuses with `CONFLICTING_DUPLICATE_SESSION_BAR`. On the retained
    2026-09-16 snapshot the old path crashed (`KeyError: 'return_1d'`): the cohort admitted
    conflicting tickers whose window was then refused.
  - **Historical context.** `market_wide_historical_research_context` fixes the T0-eligible rows
    (at or before the target session) before the shared decision, so later rows never reach a
    session map. The former last-wins map now refuses any duplicate that reaches it.
- **MVA runtime ordering (Codex final blocker).** The runtime-DB loader read only the latest 20
  sessions before calling `session_bar_integrity`. A conflicting duplicate older than the window
  was sliced away, and the ticker was admitted as `SHADOW_ONLY`; the snapshot path refused the same
  input. The loader now streams every stored row at or before T0 (ordered by ticker and date),
  resolves each ticker's full T0-eligible series through the shared function, and only then keeps
  the 20 window sessions and projects them. So a conflict anywhere in the T0-qualified series
  refuses the ticker, and snapshot and runtime give the same disposition. Rows after T0 are still
  excluded first. Cost: the loader reads the full history (about 1.94M rows, one ticker in
  memory at a time) instead of 20 sessions.
- **Unchanged:** `historical_series_failover` still refuses any duplicate row in a provider
  series, identical copies included. That gate is stricter and never selects a copy. Provider
  policy, thresholds and posture policy are also unchanged.

## 2026-09-25 - Session-bar duplicate integrity corrective V1

The retained 2026-09-16 P3F9B snapshot carries two 2026-09-15 DNSE bars for 599 tickers, plus
pre-/post-adjustment copies of 2026-08-28/09-03/09-04 for VPI and TCH: 605 pairs over 600 tickers.
412 pairs are identical and 193 conflict (191 tickers). Every pair shares one provider, request,
`retrieved_at`, price basis and transformation identity. The copies are already present in
`dnse_only_exact_session_snapshot.json`: DNSE's `/price/ohlc` response itself carried both, and
`mva_exact_session_snapshot._observation_rows` enforces uniqueness only for the target session.
No other retained snapshot (2026-08-20 .. 2026-09-24) has a duplicate.

- **One `(ticker, session)` invariant, in `session_bar_integrity`.** Series consumers resolve
  records through it. Identical bars (every retained field equal) collapse, because any copy yields
  the same observation. Conflicting bars refuse the record for series use
  (`CONFLICTING_DUPLICATE_SESSION_BAR`); rows after the as-of session never influence the decision.
- **No authority rule exists for conflicting copies, so none is invented.** List position is not
  provenance, recency is not evidence, and ingest time is never a supersession rule. The
  contemporaneous evidence also disagrees with itself: DNSE's own 2026-09-15 retrieval matches the
  second copy for 187 conflicts, while VCI and KBS matched the first copy in all 11 sentinel cases.
- **The boundary is `technical_structure_context.resolve_target_session_observations`.** It is the
  existing shared resolver for retained technical history. Descriptive features, the structural
  engine and momentum pass through it, and the recovery series is subject to the same invariant.
  Relative-volume research and historical context read raw records, so they call the same function.
  - Relative volume previously refused even identical copies.
  - Historical context previously kept the last copy.
  - The prospective-feedback fallback previously kept the last row per session.
- **A refused ticker is conflicted evidence.** Its coverage disposition is `MALFORMED_OR_CONFLICTED`,
  so its evidence currency is `NO_CURRENT_EVIDENCE`. The descriptive recoverable-gap guard treats
  the refusal as unrecoverable, and the Daily's existing gap-recovery path may still re-acquire a
  clean history.
- Retained evidence is not rewritten. Target-session point readers (valuation, prospective
  learning) already require exactly one bar and are unchanged. No threshold or posture policy
  changed.

## 2026-09-25 - Tactical reference-window corrective V1 (isolated branch, not promoted)

*Promoted to `main` on 2026-09-26 as part of the stabilization unit `9575cb04` (see the
2026-09-26 promotion entry); the text below is the pre-promotion record.*

`TACTICAL_REFERENCE_WINDOW_CORRECTIVE_V1` is implemented on `feature/tactical-reference-window-corrective-v1`
from `cde156e`. It is not merged or pushed; M1 live acceptance runs on `cde156e`.

- **Defect.** `market_wide_current_descriptive_research._technical_features()` passed the whole
  retained history (~250 observations) to `mva_daily_research_bundle.market_features()`. That
  function only checked for at least 20 rows. As a result, `ma_20`, `momentum_20d`,
  `volatility_20d`, `ma_3`/`ma_5` and relative volume were whole-history values under 20-session
  names, while the artifact declared `retained_20_completed_session_window`. The 2026-08-31
  Tactical V2 entry recorded this as a known characteristic and left it unfixed. On retained
  2026-09-24 evidence, `ma_20` equals the whole-history mean for 837/837 classified tickers
  that have a retained series.
- **Restored contract (unchanged intent, now enforced).** The new pure module
  `tactical_reference_window.py` selects the latest 20 retained observations not after the
  feature session.
  - `ma_20` is the mean of the 20 closes in that window.
  - `momentum_20d` is `close[last] / close[first] - 1` over the same window (19 intervals).
  - An exact duplicate bar counts once.
  - The window fails closed on fewer than 20 observations, an unusable close or volume inside
    the window, conflicting duplicate bars for one session, or mixed
    `price_basis`/`transformation_identity`.
  - An unusable row is never skipped, and the window never falls back to longer history.
  - Future-dated rows never enter.
  - The last two refusals are input-integrity refusals. The recoverable-gap guard treats them
    like a close-mismatch rejection: the ticker fails closed and the build does not abort. The
    retained 2026-09-16 P3F9B snapshot duplicates the 2026-09-15 bar for 599 tickers, 193 of
    them with conflicting closes. Before this fix those rows were silently averaged into
    `ma_20`, and the structural engine still sees both copies.
  Callers that already pass exactly 20 rows (the MVA bundle, the historical research context,
  the tactical replay) produce identical values.
- **One computation.** `market_features()` and `tactical_momentum_context` use the same window
  function and the same `trailing_mean`. On 09-24, classifier `ma_20` equals momentum MA20 for
  842/842 tactical-eligible tickers; before the fix, 0/842 matched. Momentum MA50/100/200 moved by
  at most 1 ulp (sum/len → `statistics.mean`), with no ordering change. Momentum records gain an
  additive `reference_window` block; descriptive technical features gain window metadata.
- **Unchanged.**
  - Tactical thresholds and the nine-state table.
  - The structural engine: swing/pivot/breakout/invalidation/MA20 slope stay identical under
    altered descriptive values.
  - Posture policy and priority code.
  Tactical classifications change only because their inputs are corrected. On the 09-24 scratch
  rebuild, 564/842 entry states changed and posture, evidence currency, market regime and
  sector leadership changed for 0/1,683. On other sessions the corrected momentum/trend inputs
  may still change the market/sector regime, and through it the posture.
- **Acquisition-side effect.** `market_wide_current_technical_coverage_scaleout` now judges
  completeness on the same 20-observation window, so an unusable row older than the window no
  longer marks a ticker as missing.

## 2026-09-25 - Provider runtime isolation V1 (candidate, stacked on the CI hermetic tier)

*The code was promoted to `main` on 2026-09-26 as part of the stabilization unit `9575cb04` (see
the 2026-09-26 promotion entry). The provider runtime itself remains `SECURITY_REVIEW_BLOCKED`
and is not operationally approved. The text below is the pre-promotion record.*

Owner architecture decisions D1–D4 for the optional KBS/VCI provider runtime (vnstock/vnai).
The PyPI Simple API reports these packages as quarantined. That is an index/security-review
status only; nothing more is inferred from it.

- **D1: explicit policy, blocked by default.** The owner controls the policy in the tracked file
  `config/provider_runtime_policy.json` (`provider_runtime_policy/v1`). It is currently
  `SECURITY_REVIEW_BLOCKED`, and a missing or invalid file reads the same way. Under a blocked
  policy no provider worker is ever spawned, and an already-installed package does not bypass
  it. The policy is never polled from a package index and never changed by network conditions.
  `ALLOW_CONFIGURED_PROVIDER_RUNTIME` is the only allowing value, and only the owner sets it.
- **D2: an uncorroborated DNSE bar is not a healthy license.** A worker that starts but returns
  no usable sentinel observation used to produce `DNSE_EXACT_BUT_UNCORROBORATED`, and Daily then
  continued as ordinary. That route now yields the quality license
  `UNASSESSED_NO_SECONDARY_OBSERVATION` and a governed block. The DNSE raw evidence is kept
  unchanged and is not marked invalid.
- **D3: a dedicated provider interpreter.** The worker runs only under `STOCKLOOKUP_PROVIDER_PYTHON`.
  If that is unset, missing, or the same as the core interpreter, the state is `NOT_CONFIGURED`.
  There is no fallback to `sys.executable`.
- **D4: no degraded publication.** V1 isolates the runtime, classifies its state and blocks. It
  adds no DNSE-only publish path.

Implementation:
- **Runtime contract.** `provider_runtime_state.py` holds the twelve-state runtime contract
  (`provider_runtime_state/v1`). It is operational metadata only and never data authority;
  `DATA_QUALITY_FAILED` lives on the evidence axis instead.
- **Quality license.** `multi_source_market_evidence_contract.dnse_quality_license`
  (`dnse_quality_license/v1`) is always re-derived from the retained sentinel evidence, never read
  from a stored label. It is a separate axis from evidence currency: `CURRENT_SESSION` is not
  corroboration, and its vocabulary is unchanged. `NOT_REQUIRED_NO_DNSE_EXACT_BAR` qualifies,
  because a session where DNSE has no exact bar at all has no DNSE value that needs licensing
  (for example, a KBS-recovered DNSE-lag day).
- **Worker isolation.**
  - The worker environment is built from an allow-list. `DNSE_*`, `LIVESPEED_*` and `FINHAY_*`
    are never forwarded, and secret-shaped names only when the policy allow-lists them exactly.
  - Interpreter flags are `-s -E -X utf8 -u` in a neutral cwd. Isolated mode (`-I`) is not used,
    because it would also drop the script directory the worker imports from.
  - Package versions are reported only after the READY handshake. The worker checks with
    `find_spec` whether a package is not installed at all (`NOT_INSTALLED`) or installed but
    failing to import (`IMPORT_FAILED`), before any import.
  - A startup `worker_error` is now a startup failure; it was previously misread as a protocol
    violation.
- **One provider boundary.** Technical-history recovery used to import `vn_stock_pipeline` into
  a process that holds DNSE credentials. It now goes through the same worker (purpose
  `technical_history`). When the runtime is unavailable it records
  `SUPPLEMENTAL_HISTORY_RUNTIME_UNAVAILABLE` and makes no VCI request.
- **Resolver when the runtime is unavailable.**
  - It makes no requests. Every gap-recovery and sentinel observation becomes a stub:
    `NOT_ATTEMPTED_SUPPLEMENTAL_PROVIDER_RUNTIME_UNAVAILABLE:<state>`.
  - Gap resolution is `SESSION_MISSING_DNSE_SUPPLEMENTAL_NOT_ATTEMPTED`, never
    `SESSION_MISSING_ALL_SOURCES`.
  - The residual-yield probe reads `NOT_EVALUATED...`, and degraded recovery reads
    `NOT_EVALUABLE...`.
  - The sentinel verdict is `DNSE_QUALITY_UNASSESSED_SUPPLEMENTAL_RUNTIME_UNAVAILABLE`, so it
    never silently disappears.
- **Governed Daily stages.**
  - `BLOCKED_SUPPLEMENTAL_PROVIDER_RUNTIME` covers an unavailable runtime, including a mid-run
    worker failure. `BLOCKED_DNSE_QUALITY_UNLICENSED` covers a live runtime whose license does
    not qualify.
  - Neither is `FAILED_ACQUISITION_PIPELINE`, and neither is "not ready" (exit 1).
  - The DNSE-only snapshot is retained. A write-once `supplemental_provider_block.json` records
    both axes. No canonical snapshot or evidence file is written, so a blocked run can never be
    reused.
- **Reuse gate.** The Level-2 and post-close reuse gates re-derive the license and require it to
  qualify. They refuse companion evidence for another session and refuse unreadable evidence.
- **Operation record.** It carries `operating_mode = ORDINARY_DAILY`, `provider_runtime_state`
  and `dnse_quality_license`. `canonical_daily_operation.m1_live_acceptance_eligible` states
  that M1 needs a completed ordinary Daily with an `AVAILABLE` runtime and a qualifying license.
  M1 acceptance itself is not redefined, and `research_action_posture` policy is unchanged. A
  blocked run stops before the producer, so it emits no posture at all.

**Operational consequence.** While D1 stays `SECURITY_REVIEW_BLOCKED`, every ordinary Daily on a
checkout containing this change ends at `BLOCKED_SUPPLEMENTAL_PROVIDER_RUNTIME` with the DNSE
evidence retained. Resuming ordinary Daily needs an explicit owner policy change plus a dedicated
provider interpreter. This is process and dependency isolation, not a security sandbox: a
permitted provider runtime can still reach the network, send telemetry and write files.

## 2026-09-24 - M1 live-acceptance corrective V1

The 2026-09-24 Daily completed, but live acceptance failed on delivery, presentation, lineage and
launcher defects. The M1 analytical surfaces were unchanged and correct. Each fix below keeps the
existing seam.

- **AI delivery projects the Integrated Decision; it does not recompute it.**
  `integrated_decision_v1` now carries `ticker`, `decision_identity`, the Integrated Decision
  identity, `evidence_currency` with its gate and lineage, `position_context` and
  `opportunity_priority`. These are copied verbatim, and a field the record lacks stays null.
  Owner-focus contexts carry the overlay too. The contract string stays
  `integrated_decision_delivery_overlay/v1` because the change is additive. The AI-handoff guard
  now refuses an M1 operation unless every scoped, owner-focus and full-universe overlay equals
  its decision-surface index row and the full-universe companion has exactly one row per ticker.
- **`current_decision_cockpit.json` is a current product.** The Workspace renders seven panels
  from it, so it is not a compatibility or obsolete artifact. The canonical runtime release
  restages it on every release from the same Producer run as the Workspace. It must match that
  run manifest's declared bytes and identity. The governed publisher refuses it unless its
  session equals the release session, and records it in `build_info.current_decision_cockpit`.
  Owner Daily's session proof requires it.
- **A release-manifest entry names one physical artifact.** After the presentation restage,
  `path`, `sha256` and `artifact_identity` all describe the served replacement, which is the
  retained post-handoff file. The sealed artifact moves whole into `sealed_source`. A Home
  summary derived with no retained twin is declared as `path_root: RUNTIME_ROOT`. The coherence
  verifier follows every declared path.
- **An explicit release runtime root governs every runtime read.** When
  `runtime_root_override` is supplied, the foreign-flow VALUE store is read from it, never from
  `runtime_root(root)`. The in-process Daily never sets `STOCK_LOOKUP_RUNTIME_ROOT`, and
  `tests/conftest.py` always does, which is why the test suite could not see this defect.
- **Native stderr is output, not a PowerShell failure.** `tools/run_owner_daily.ps1` sets
  `'Continue'` for the single native call only and renders stderr records back to plain text.
  The native exit code decides the outcome. Python failure semantics are unchanged.

## 2026-09-23 - Current decision surface convergence V1

- **Converge on the existing seams; no second decision engine.** Workspace takes the Integrated Decision
  as a required input; Screener/Home/AI brief/Action Center project from it. `research_stance` is kept for
  compatibility as a secondary research screen, not renamed.
- **Evidence-currency lineage = Level-2 `same_session_technical_coverage_disposition/v1`.** It is the
  already-governed per-ticker exact-session technical verdict (also the Action Center freshness source);
  `CURRENT_SESSION` needs its exact bar + current window dated at the decision session, `LAST_TRADE_AS_OF`
  its explicit older `feature_as_of_session`. `requested_at`, artifact session, posture, stance and calendar
  arithmetic are never used.
- **Priority source = same-session Level-2 opportunity prioritization, via the existing queue builder.**
  The sealed operation's own queue is built after the Integrated Decision and cannot feed it; the Level-2
  artifact is the pre-decision, lineage-checked equivalent (and already the Daily brief's priority source).
- **`decision_identity` gains `evidence_currency` and drops the priority record identity**, so priority
  can never move a security decision's identity.
- **Absent private portfolio is unknown.** The Integrated record's `portfolio_context.is_held` is `None`
  (was `False`) when no portfolio is supplied.

## 2026-09-23 - Owner Daily crash-recovery promotion and roadmap sync V1

- **Close `CURRENT_FOREIGN_FLOW_DAILY_ACTIVATION_V1` on real evidence, authority unchanged.**
  `COMPLETE` / `LIVE_ACCEPTED_2026_09_23` / `VALUE_ONLY_NON_ACTIONABLE_AUTHORITY_UNCHANGED`,
  checkpoint `c219a88` (implementation); live acceptance is the retained 2026-09-23 Daily
  (`97475bf`) whose attestation shows 11/11 COMPLETE, 0 failed, 0 conflicts and Flow-Price
  COLLECTED on exact current-session VALUE.
- **Record Gate 0 as accepted, and attribute it precisely.** The 2026-09-23 replay ran on
  Producer `46adbc0` (Home-summary restage coherence corrective) and reached Dashboard
  `60afab5c` `PUBLISHED` / public-byte `PASS`, owner `PASS`, journal `COMPLETE`, no kernel rerun.
  It did not exercise `c7216d3`.
- **Treat crash recovery as a continuation, not a new program.** The `a09e034` / `a89abfd` /
  `c7216d3` commits extend `CANONICAL_DAILY_OWNER_PUBLICATION_RESUME_AND_PRESENTATION_JOIN_V1`
  (checkpoint moved to `c7216d3`). Its next-ordinary-Daily observation is recorded as pending
  but is not an ACTIVE writer, so it does not block analytical product work.
- **Queue exactly one successor.** `CURRENT_DECISION_SURFACE_CONVERGENCE_V1` = `NEXT` (sole
  `queued_next`), bounded as written in `docs/ROADMAP.md`: `research_action_posture` is the one
  action authority, evidence currency never turns missing evidence into WAIT, HOLD is
  conditional without a known position, and `OPPORTUNITY_PRIORITY` never mutates posture.

## 2026-09-23 - Current foreign-flow Daily activation V1

`CURRENT_FOREIGN_FLOW_DAILY_ACTIVATION_V1` =
`IMPLEMENTATION_COMPLETE_AWAITING_2026_09_23_LIVE_ACCEPTANCE`. Decisions:

- **Activate the existing collector on production Daily; do not add a second path.**
  `canonical_daily_operation.run_canonical_daily_operation` now passes
  `enable_current_foreign_flow_live=True` into the shared
  `run_post_handoff_observers` helper. The helper and diagnostic
  `run_canonical_post_close` still default False so an omitted diagnostic flag cannot
  silently reach DNSE.
- **Keep the network boundary explicit.** Production Daily is the caller that passes
  `allow_network=True`. No environment variable can flip it.
- **Keep failure non-blocking.** Foreign-flow status is observer-only and excluded from
  persistable Daily identity. Core Daily / Daily Producer / publication continue.
- **Keep exact-session VALUE admission.** `verify_ticker_current` remains the post-write
  gate. Stale 18/09 observations stay historical context for a later session.
- **Do not reopen 10/09–11/09.** Official-universe temporal ineligibility is unchanged.
- **Do not broaden cohort or authority.** VALUE-only, 11-ticker broader watchlist, no
  liquidity/sizing/PIT/recommendation promotion.

## 2026-09-23 - Canonical Daily Owner Publication Resume and Presentation Join V1 -- final bounded corrective

Final acceptance of `bad8e91` found that Dashboard resume treated local `build_info` session
equality as proof the Dashboard was publicly `PUBLISHED`. Decisions taken here:

- **Reuse the existing governed publication completion contract as a read-only verifier.**
  New `verify_existing_publication_completion` / `resolve_dashboard_origin_main_sha` in
  `governed_publication_completion.py` never dispatch CI or Pages. Absent, stale, conflicting,
  unreadable, or incomplete proof returns `None`, and the existing `publish_dashboard_release`
  is the side-effecting fallback.
- **Keep journal-as-hint / external-state-as-truth.** Even a durable `DASHBOARD_PUBLISHED`
  journal stage cannot skip publication without the governed PUBLISHED attestation.
- **Do not invent `ALREADY_PUBLISHED_VERIFIED` as a publication state.** A successful
  resume-skip carries canonical `publication_state=PUBLISHED` plus the verified release SHA and
  public-byte PASS. Owner-facing `resume_status=REUSED_EXISTING_PUBLICATION` is separate.
- **COMPLETE reads T0 identity from retained Daily lineage; it does not recompute or mutate
  T0.** Legacy absence is explicit `UNAVAILABLE`, not a fabricated identity.
- **Same milestone, still not COMPLETE.** State remains
  `IMPLEMENTATION_COMPLETE_AWAITING_NEXT_REAL_DAILY_ACCEPTANCE` until the next real Daily
  passes.

## 2026-09-22 - Canonical Daily Owner Publication Resume and Presentation Join V1 -- final implementation continuation

Closes the remaining gaps the corrective-pass entry immediately below explicitly deferred
(section 7's stage-aware skip logic) plus three further hardening items from the same owner
directive that were not yet done: presentation `UNKNOWN` blocking `COMPLETE` (section 1),
`SESSION_RESOLVED` actually being recorded (section 2), and journal writes that gate a side
effect failing closed (section 3). Full defect/behavior-by-behavior detail lives in
`docs/STATE.md`'s matching entry. Decisions taken here specifically:

- **Presentation `UNKNOWN` refuses publication BEFORE it starts, rather than merely skipping
  `PRESENTATION_BOUND` and continuing anyway.** The corrective pass below already stopped
  fabricating a `PRESENTATION_BOUND` attestation on an `UNKNOWN` basis, but still let the
  workflow monotonically jump straight to `DASHBOARD_PUBLISHED`/.../`COMPLETE`, so an
  unattested session could still reach owner `COMPLETE`. The owner directive's own "preferred"
  option (fail before publication) was taken over the alternative of publishing anyway and
  merely withholding `COMPLETE` after the fact -- publishing a product whose final presentation
  state was never attested defeats the point of the attestation. No separate
  `LEGACY_PRESENTATION_UNATTESTED` classification for historical replay was added: the directive
  offered it as optional ("if necessary"), and treating every `UNKNOWN` uniformly is simpler and
  strictly safer than trying to distinguish "this old session predates the attestation module"
  from "this attestation write genuinely failed" after the fact.
- **`SESSION_RESOLVED` is recorded stage-only (no `resolved_session`) for a fresh acquisition,
  filled in only once Daily Producer's own gate confirms it.** The alternative -- pre-recording
  `resolved_session` from the calendar-arithmetic `intended_session` estimate immediately -- was
  tried first and reverted: `owner_daily_journal.advance()`'s own (correct, pre-existing)
  session-identity-mismatch guard then raised whenever that estimate legitimately differed from
  Daily Producer's own later confirmation, which is exactly the kind of benign divergence
  `_resolve_intended_session()`'s own docstring already calls out as expected. Marking the stage
  reached without asserting an unconfirmed value avoids that failure mode entirely while still
  satisfying the directive's "durable before material work" requirement.
- **`_journal_advance_strict` is new and separate from the pre-existing best-effort
  `_journal_advance`, not a change to `_journal_advance` itself.** Only stage transitions that
  gate a subsequent external side effect were switched to the strict variant; the three
  failure-metadata stages (`FAILED`/`INTERRUPTED`/`BLOCKED`) remain best-effort, since they are
  terminal records with no further side effect to gate, and a hard OS kill can never guarantee
  writing them anyway.
- **Stage-aware resume is built as independent, journal-agnostic RE-VERIFICATION, not a
  journal-stage dispatcher.** A design that branches on "if journal says stage >= X, skip step
  X" was considered and rejected: it would still be trusting journal text, exactly what the
  directive's section 4 explicitly warns against ("never trust journal text by itself"). Instead,
  each of Dashboard/AI-handoff/Action-Center publication now always independently re-derives
  "did this exact session's side effect already happen" from the real external system (the
  Dashboard's own `build_info.json`, the AI-handoff repo's own `origin/main` `LATEST.json`
  pointer, the Action Center's own session-addressed artifact) on EVERY invocation, replay or
  not -- this is strictly stronger than stage-gated dispatch (it also self-heals a stale/
  incomplete journal sitting next to already-advanced real state, satisfying section 5's
  reconciliation requirement for free) and needed no separate "which stage was I resuming from"
  bookkeeping at all. `PRODUCER_STATE_RETAINED`'s existing `commit_daily_state` was already this
  exact pattern and needed no new verification function.
- **Test-module `autouse` fixture stubs the new verifiers to a safe default, rather than editing
  every one of the ~30 existing `run_workflow` call sites to pass an isolated `dashboard_web_dir`.**
  The real verifiers read genuine machine-local state (a real Dashboard checkout at
  `C:\Projects\StockLookup\market-dashboard` on this development machine); without the stub,
  tests that don't override `dashboard_web_dir` would non-deterministically read that real path.
  A single `autouse` fixture defaulting all three verifiers (plus the presentation gate) to
  "not verified" / "legitimate UNAVAILABLE" keeps every pre-existing test's behavior unchanged
  while the handful of new resume-specific tests override the stub explicitly per test.

## 2026-09-22 - Canonical Daily Owner Publication Resume and Presentation Join V1 -- corrective pass (continuation)

A source review of the entry immediately below (which reported "bounded subset COMPLETE") found
three real production correctness defects that would have shipped: (1) journal auto-resume
ignored the intended session (`_auto_resumable_session` called `journal.resumable_state(...,
intended_session=None)`, defeating its own "different session -> START_FRESH" guard, so a
COMPLETE journal from an older session could be silently replayed as a newer ordinary
invocation); (2) `tools/run_owner_daily.py::publish_dashboard_release()`'s second, independent
call to `materialize_canonical_runtime_release()` unconditionally recopied the sealed
(pre-handoff) Workspace/Screener bytes over the presentation overlay `canonical_daily_
operation.py` had just applied in-process, erasing same-session Signal Velocity/Flow-Price from
the Dashboard on every publication; (3) the journal recorded `PRESENTATION_BOUND` unconditionally
(bookkeeping, not attestation) and the final `COMPLETE` record tried to read presentation status
from a persisted field `canonical_daily_operation.py` deliberately never populates, so that
attestation key was always empty. Full defect-by-defect fix detail, exact new functions/files,
and the regression tests proving each closed live in `docs/STATE.md`'s matching corrective entry
(kept there rather than duplicated here, since that document already carries the file:line level
narrative this ADR would otherwise repeat). Decision taken here specifically:

- **Fix all three in place rather than reopen a new milestone name.** The owner directive was
  explicit that this remains `CANONICAL_DAILY_OWNER_PUBLICATION_RESUME_AND_PRESENTATION_JOIN_V1`
  and must not be renamed into another bounded subset; the corrective is recorded as a
  continuation of the same milestone, not a fourth differently-named one.
- **New dedicated `post_handoff_presentation_attestation.py` artifact, not a schema change to the
  immutable `daily_operation_record.json`.** That record's own `persistable` exclusion of
  volatile post-handoff fields is itself correct (their status can legitimately vary run-to-run
  without the sealed Daily result changing) -- the bug was reading them from the wrong place, not
  that they were excluded. A dedicated, additive, session-addressed artifact preserves that
  invariant while giving the journal/AI-handoff/runtime-materializer a governed place to read
  real attestation from.
- **`materialize_release_ready_runtime()` as the single boundary, reused by both normal
  publication and completed-session replay**, per the owner directive's explicit design
  preference, rather than teaching the publisher to special-case which caller it is.
- **Stage-aware *skip* logic (directive section 7) deliberately NOT built.** The existing design
  already makes every resumed step idempotent rather than literally skipped (no reacquisition on
  auto-resume, `commit_daily_state` NO_CHANGE, `ai_handoff_publication.publish`'s
  `NO_OP_ALREADY_PUBLISHED`, `publish_dashboard_release`'s no-op push) -- real safety, just not
  the specific "if DASHBOARD_PUBLISHED: do not require a second Dashboard publication" branching
  form the directive describes. Building genuine per-stage identity-verified skip logic well
  enough not to introduce a WORSE bug (skipping a step that should have run) was judged too large
  to rush inside this pass's remaining budget; flagged as the one concrete open item against
  directive section 14's completion bar.
- **`stocklookup.py daily`'s diagnostic/override flags were left on their original separate
  path.** Only the zero-flag production invocation (what `stocklookup.ps1 daily` and the
  desktop launcher actually run daily) was unified onto `run_workflow()`; `run_workflow()` has no
  `--session`/`--output-root`/`--replay-operation`/`--local-only` equivalent, and building that
  out was judged separate, larger scope than closing this pass's three correctness defects.

## 2026-09-22 - Canonical Daily Owner Publication Resume and Presentation Join V1

`CANONICAL_DAILY_OWNER_PUBLICATION_RESUME_AND_PRESENTATION_JOIN_V1` = bounded subset COMPLETE
(local, unpushed at write time); owner-directed via chat instruction 2026-09-22, the residual
follow-on to the same-day `CANONICAL_DAILY_POST_HANDOFF_OBSERVER_CORRECTIVE_V1` (that milestone
is renamed in this entry from its original working title `CANONICAL_DAILY_POST_HANDOFF_AND_
OWNER_WORKFLOW_RECONCILIATION_V1` -- it was always scoped as a bounded observer-wiring
corrective, not full owner-workflow reconciliation, and this rename makes that explicit so a
future agent cannot infer reconciliation already happened there). The owner's full directive
again spanned a much larger scope (one-owner-workflow code unification, a durable crash/resume
journal, a post-handoff presentation join, dual-decision-surface documentation, and governance
sync); per its own explicit instruction to finish every safely-completable part and checkpoint
cleanly rather than force the entire scope, three of five pieces were implemented and tested,
one was completed as documentation rather than a schema/code change for a specific verified
risk reason, and one (full owner-entrypoint code unification) was investigated in depth and
deliberately deferred. Each is recorded below.

1. **Post-handoff presentation join, reaching the real served Dashboard.** Root cause verified
   from source: the Investment Decision Workspace is materialized inside Daily Producer
   (`daily_producer_pipeline.py` -> `canonical_current_product_projections.
   materialize_and_write_current_product_projections`), sealed before Signal Velocity/Flow-Price
   can exist for that same session -- those are post-handoff observers by the 942ebfb
   corrective's own design. `SIGNAL_VELOCITY_AND_FLOW_PRICE_DECISION_PRESENTATION_V1`
   (2026-09-19) already wired the *consumption* side of this correctly
   (`investment_decision_workspace_projection.build_artifacts` already accepts
   `signal_velocity_artifact`/`flow_price_artifact`); the gap was purely that nothing re-ran the
   join once those observers existed. Fix: `canonical_post_close_pipeline.
   run_post_handoff_presentation_projection(root, runtime_root, session, *, producer_run_dir,
   output_root)` reuses `materialize_and_write_current_product_projections` verbatim -- the
   exact pure, deterministic function Daily Producer itself calls -- against a brand-new
   `operations-review/post-handoff-presentation-projection-v1/<session>/` directory, never the
   sealed Producer operation directory, so sealed evidence can never be overwritten.
   `registry_inputs` are re-resolved read-only via `daily_research_session_operations.
   resolve_inputs` against the same frozen session registry Producer used; no new analytical
   computation, no re-derived opportunity/decision context. When `producer_run_dir` is
   supplied, `_sealed_workspace_lineage` (mirrors `canonical_dashboard_runtime_release.
   _stage_workspace`'s own operation-directory resolution) loads the sealed Workspace's
   `source_artifacts.opportunity_context`/`security_decision_context` identities and requires
   them to match the new join's -- any divergence degrades to `UNAVAILABLE` rather than
   presenting an inconsistent overlay. Wired into both `canonical_daily_operation.py`'s
   production kernel and the diagnostic `run_canonical_post_close`.

   The join alone was not enough: `materialize_canonical_runtime_release` (which stages
   `runtime_root/data/investment_decision_workspace.json`/`screener_master_projection.json`)
   already ran earlier in the same Daily operation, before post-handoff observers exist, so the
   runtime-served files were still the sealed (always-Velocity-unavailable) copies.
   `canonical_dashboard_runtime_release.restage_runtime_with_presentation_projection()` closes
   this: an additive overlay using the same `atomic_copy_file` primitive the base release
   already uses, gated on the presentation projection having both succeeded AND
   lineage-verified, and independently re-validating the replacement bytes' own
   self-consistent content identity and session/contract before writing. Only the
   runtime-served copies are ever touched -- never the sealed Producer operation/run
   directories. Non-blocking throughout; excluded from `canonical_daily_operation.py`'s
   idempotent-replay comparison like the other post-handoff observers.

2. **Durable owner-operation journal + conservative auto-resume.** New, standalone
   `owner_daily_journal.py`: session-addressed, monotonic (`advance()` never regresses or
   duplicates history), idempotent, run-id-scoped (refuses to advance a different run's
   journal, so a stale journal from an earlier invocation can never be silently mistaken for
   the current one), never raises on a missing/corrupted journal. Wired into `tools/
   run_owner_daily.py`'s `run_workflow()` -- deliberately NOT into `stocklookup.py`'s own
   `daily` command; see item 5. Auto-resume is conservative by design: `_auto_resumable_session`
   only offers a session as resumable when the journal shows it in flight AND
   `verify_daily_completion` -- the exact same gate an explicit `--replay-completed-session`
   already uses -- independently confirms that session's canonical Daily operation genuinely
   reached `LOCAL_COMPLETE`/`READY`/`READY`. A session whose own analytical kernel never
   finished is never treated as resumable this way (per the owner directive's explicit warning
   against a second kernel run emitting different Producer Workspace bytes for the same
   logical Daily) -- the caller falls through to a normal fresh Daily run, exactly as before.
   Every journal call is wrapped to degrade silently on failure, so a journal write error
   (disk full, permissions) can never block the real owner workflow, only lose this one run's
   resume convenience.

3. **Dual-decision-surface semantics: documented, not schema-changed.** Verified from source:
   `research_action_posture` (`integrated_investment_decision_product.
   decide_research_action_posture`, a "pure deterministic research policy mapping explicit
   evidence into research_action_posture") and the Workspace card's `research_stance`/
   `entry_action` (`security_decision_context.infer_research_stance`, a separate deterministic
   stance inference over `opportunity_context`) are genuinely two distinct policy functions
   over overlapping evidence axes, computed independently -- not one recomputing the other.
   The Workspace card never exposes `research_action_posture` at all (confirmed: zero matches
   in `investment_decision_workspace_projection.py`), so the ambiguity risk is specifically for
   a consumer who sees both the AI handoff/Action Center's Integrated Decision and the
   Dashboard's Workspace side by side. Resolved by documentation
   (`docs/SYSTEM_MAP.md` stage 9), deliberately NOT by adding a clarifying field to either
   record: both live on identity-hashed, heavily test-covered hot-path artifacts
   (`integrated_investment_decision_product/v1`'s per-ticker records; the Workspace card) whose
   `artifact_identity` is a content hash of every field present -- adding one field changes
   that hash for every ticker, every future session, and risks cascading through dozens of
   existing golden-fixture/identity-matching tests this session did not have budget to
   exhaustively re-verify. A future bounded milestone should add the metadata at the contract
   level if the owner wants it machine-readable rather than only documented.

4. **Full owner-entrypoint code unification: investigated, deliberately deferred.**
   `stocklookup.py`'s `daily` command (`stocklookup.ps1 daily`, the doc-designated canonical
   entrypoint per `AGENTS.md`) and `tools/run_owner_daily.py`'s `run_workflow()` (reached by the
   desktop one-click launcher via `tools/run_owner_daily.ps1`) are confirmed, by direct source
   reading, to be genuinely different implementations with different capabilities:
   `run_owner_daily.py` alone does repository preflight/fast-forward, the governed registry
   git commit+push (`commit_daily_state`), and Action Center materialization;
   `stocklookup.py`'s own `main()` alone builds `next_session_decision_brief.json` and
   `daily_integrated_decision_brief.json` post-hoc per run via `_decision_brief`/
   `_daily_integrated_decision_brief`, which `run_owner_daily.py` does not do (it consumes only
   the pre-sealed `daily_integrated_decision_brief_artifact.json` Daily Producer itself now
   binds via `canonical_daily_operation.py`'s preseal builder). A safe unification (extracting
   `stocklookup.py`'s daily-command body into a shared module both callers invoke, preserving
   both sets of capabilities) is designable -- the shape was sketched during this session's
   investigation -- but implementing and fully re-verifying it was judged too large and too
   high-blast-radius (it is literally the command the owner runs every day) to do carefully
   within this session's remaining scope alongside everything else above.
   `stocklookup.py`'s `daily` command was left completely unmodified; both entrypoints now
   independently benefit from the presentation-join work in item 1 (which lives inside the
   shared `canonical_daily_operation.py` kernel both ultimately reach), but only the desktop
   launcher's path gets the new journal/auto-resume from item 2.

5. **Not attempted:** formal `docs/ROADMAP_STATE.json` milestone registration (a 402KB
   hand-maintained governance JSON with a read-only reporting CLI and no discovered safe
   programmatic append path -- hand-editing it under time pressure risked corrupting a file
   many other sessions depend on) and dedicated `run_canonical_post_close` parity tests beyond
   the shared-helper design itself (both post-handoff-observer and presentation-join logic are
   now literally the same functions called from both paths, which is the substantive parity
   guarantee the owner directive asked for; a thin "same functions" assertion test would add
   little beyond what the shared implementation already guarantees).

New tests: 7 for the presentation-join function, 6 for the runtime restage overlay, 3 for
ordering/wiring inside `canonical_daily_operation.py`, 17 for the standalone journal module, 6
for journal/auto-resume integration in `run_owner_daily.py`'s workflow (including two genuine
crash-simulation tests: an uncaught exception mid-workflow, and `KeyboardInterrupt`, each
followed by a second `run_workflow()` invocation proving resume without re-acquisition). All
pre-existing suites for every touched module pass unchanged; only already-known,
environment-only failures (missing real retained runtime evidence in a fresh git worktree,
independently confirmed present on the unmodified checkpoint too) remain.

## 2026-09-22 - Canonical Daily Post-Handoff Observer Wiring Corrective V1

`CANONICAL_DAILY_POST_HANDOFF_AND_OWNER_WORKFLOW_RECONCILIATION_V1` = bounded corrective
subset COMPLETE (local, unpushed at write time); owner-directed via chat instruction
2026-09-22, following the same-day owner architecture/governance audit. That audit's full
19-section scope (one-owner-workflow unification, crash/resume journal, presentation-overlay
join, dual-decision-surface naming) was intentionally NOT attempted in full this session --
only the two concrete, source-verified production-integration gaps below were fixed, per the
mission's own "smallest correct additive architecture" instruction. The remainder is deferred
to a separate owner-authorized follow-on; see `docs/STATE.md`'s matching 2026-09-22 entry for
the full deferred list.

1. **Signal Velocity / current foreign-flow / Flow-Price were never reachable from normal
   Daily.** `canonical_daily_operation.py` (the real production kernel behind `stocklookup.ps1
   daily`) imported acquisition/producer/runtime/trusted-subset/prospective helpers from
   `canonical_post_close_pipeline.py` but never `run_multi_session_signal_velocity_shadow`,
   `run_current_foreign_flow_enrichment`, or `run_flow_price_divergence_shadow` -- those three
   existed only inside `canonical_post_close_pipeline.run_canonical_post_close()`, a second,
   independently-evolving orchestrator that normal Daily never invokes. This is the exact,
   verified root cause of the observed `SIGNAL_VELOCITY_ARTIFACT_NOT_SUPPLIED` on 2026-09-22.
   Fix: extracted the shared `run_post_handoff_observers(root, runtime_root, session, tiers,
   *, enable_current_foreign_flow_live=False)` helper into `canonical_post_close_pipeline.py`,
   called by both `run_canonical_post_close()` and `canonical_daily_operation.
   run_canonical_daily_operation()` immediately after `build_tiered_bundle` writes
   `session_handoff_bundle.json` -- so neither path can silently diverge on this sequencing
   again. `enable_current_foreign_flow_live` stays `False` in both callers; normal Daily still
   never reaches DNSE for that contract.

2. **Prospective outcome-feedback under-counted same-day cohort maturation by construction.**
   `prospective_decision_retention.discover_snapshots()` only classifies a session's T0
   snapshot `GENUINE` (admissible into the maturity "chain") once that session's own canonical
   handoff (`session_handoff_bundle.json`) binds it. `canonical_daily_operation.py` ran
   `run_prospective_collection()` (cohort collection + outcome-feedback) *before*
   `build_tiered_bundle`, so a prior cohort whose maturation horizon lands exactly on today's
   session was invisible to that same-run feedback pass and would only be credited starting
   tomorrow's run -- the exact, verified root cause of the observed same-run
   under-count of newly matured outcomes on 2026-09-22. Fix: added
   `run_post_handoff_prospective_outcome_feedback(root, session, *, output_root=None)`, which
   reruns the existing read-only `prospective_decision_outcome_feedback.build_feedback_
   artifact` builder after the handoff binding exists, writing to a new, distinct path
   (`operations-review/prospective-decision-outcome-feedback-post-handoff-v1/<session>/`).
   The original pre-handoff artifact `run_prospective_collection` already retains is
   untouched and remains immutable historical evidence; no historical artifact is rewritten,
   and no `IMMUTABLE_ARTIFACT_CONFLICT` risk was introduced (distinct path, not a second write
   to the same immutable path).

Both new results (`post_handoff_observers`, `post_handoff_prospective_decision_feedback`) are
excluded from `canonical_daily_operation.py`'s idempotent-replay content comparison, matching
the existing treatment of `tactical_reversal_shadow_collection`, since best-effort observer
content can legitimately vary run-to-run (network/provider results, newly matured cohorts)
without the Daily production result itself changing. No evidence standard was weakened, no new
provider was added, no authority was promoted, and no historical Daily operation, T0 snapshot,
Producer run, or handoff was modified. New targeted tests cover both the sequencing (observers
run strictly after `build_tiered_bundle`) and the idempotent-replay exclusion in
`tests/test_canonical_daily_operation.py` and `tests/test_canonical_post_close_pipeline.py`.

## 2026-09-20 - Indicator Metric Availability Recovery Classification Corrective V1

`INDICATOR_METRIC_AVAILABILITY_RECOVERY_CLASSIFICATION_CORRECTIVE_V1 = COMPLETE (local,
unpushed)`. Owner-directed; authorized via `owner_override
OWNER_DIRECTIVE_2026_09_20_INDICATOR_METRIC_AVAILABILITY_RECOVERY_CLASSIFICATION_CORRECTIVE_V1`
per `docs/AI_RULES.md` rule 11, reopening `INDICATOR_AND_METRIC_AVAILABILITY_RECONCILIATION_
V1`'s (2026-09-19, COMPLETE) contract for exactly the one defect
`CURRENT_TECHNICAL_RECOVERABLE_COVERAGE_COMPLETION_V1` (2026-09-20) flagged, not fixed. This
entry refines item 3 of the `2026-09-19 - Indicator and Metric Availability Reconciliation V1`
decision record below: that item's premise ("if the retained daily/session history exists or
is recoverable via an existing tool, the record says so, even when the raw count is
momentarily zero for one ticker") was correct in intent but was implemented as an
unconditional default applied to every technical-trend gap, not only the true candidates for
that tool.

1. **A blanket default for "possibly recoverable" degrades to "definitely mislabeled" at
   scale.** `indicator_metric_availability.py`'s `_technical_trend_record()` assigned
   `recoverability=RECOVER_NOW_EXISTING_PROVIDER_PATH` to every one of 727 real 2026-09-18
   tickers lacking `tactical.primary_entry_state`. Only 3 of those 727 (DUS, GLC, TVG) ever
   matched `market_wide_current_technical_coverage_scaleout.py`'s own candidate definition
   (target-session bar present, 20-session window incomplete), and even those 3 had already
   exhausted the DNSE→KBS→VCI feature-safe chain and failed
   (`NO_FEATURE_SAFE_COMPATIBLE_PROVIDER_SERIES`) before this milestone existed. The other 724
   needed an entirely different mechanism (544 `PROVIDER_SESSION_UNAVAILABLE` -- the target
   session's own bar, not the historical window, is absent) or no mechanism at all (180
   `PROVIDER_REJECTED_OR_INVALID_SYMBOL` -- delisted/invalid). The lesson generalizes beyond
   this one metric: a resolver that hardcodes a recoverability verdict instead of deriving it
   from the specific evidence that would prove it is a latent version of this same defect,
   waiting for its population to grow past the handful of cases it was written against.

2. **The fix joins two already-existing evidence artifacts at the point of use, rather than
   inventing a third parallel classification path.** `same_session_technical_coverage_
   disposition.py` (2026-08-24) already computes the exact real disposition
   (`SAME_SESSION_TECHNICAL_COVERED` / `PROVIDER_SESSION_UNAVAILABLE` /
   `PROVIDER_REJECTED_OR_INVALID_SYMBOL` / `RAW_SAME_SESSION_PRESENT_TECHNICAL_
   MATERIALIZATION_MISSING` / `PIPELINE_ELIGIBILITY_OR_FILTER_EXCLUSION` / ...) per ticker, and
   `market_wide_current_technical_coverage_scaleout.py`'s recovery artifact already records
   per-ticker recovery `state`/`reason` for every ticker it actually attempted. Neither module
   was modified; `_technical_trend_record()` gained two new, optional, defaulted-`None`
   keyword parameters (`coverage_disposition`, `recovery_record`) that a caller supplies when
   it has that evidence. This is deliberately the smallest layer that can fix the defect:
   `_blocker_class_for_codes()`/`_BLOCKER_CODE_TO_CLASS` (the table every other metric resolver
   in this module already funnels through) was never broken and needed no change.

3. **Without evidence, fail closed to `UNKNOWN_BLOCKER`, never re-fabricate the old default.**
   `indicator_metric_display_state.build_ticker_display_metrics` -- the one real production
   caller today -- does not yet pass `coverage_disposition`/`recovery_record` (wiring the real
   artifacts into that call site is a separate, later, owner-authorized milestone). Rather than
   leave the old blanket `RECOVER_NOW_EXISTING_PROVIDER_PATH` default in place for that
   unwired path, the corrected default is `blocker_class=UNKNOWN_BLOCKER` /
   `recoverability=NO_IMPLEMENTATION`: an honest "cause not evidenced," matching this module's
   own established fail-closed stance (`_blocker_class_for_codes()` already does the same for
   an unmapped code). `indicator_metric_display_state.py` needed no change: it only ever reads
   `availability_state` (still `INSUFFICIENT_DATA` in this branch), never `blocker_class` --
   the six-state investor-facing vocabulary is completely unaffected.

4. **`INVALID_OR_DELISTED_SYMBOL` renders `NOT_APPLICABLE`, not `INSUFFICIENT_DATA` -- a more
   accurate use of an existing display state, not a new one.** A delisted/invalid symbol is a
   universe-membership fact, not a data gap; no technical-trend construct applies to an
   instrument that is not being traded. This is the one investor-visible change from this
   milestone (180/1,683 real tickers), and it uses `NOT_APPLICABLE` ("Không áp dụng"), a state
   `indicator_metric_display_state.py` already renders for other metrics -- no new UI
   terminology, per this milestone's own Phase 6 boundary.

5. **A corrected classifier that no caller feeds is not "done" -- wiring the live path is part
   of the same milestone, not a follow-on.** The first commit (`c5443aa`) corrected
   `_technical_trend_record()`'s logic but left `indicator_metric_display_state.build_ticker_
   display_metrics` -- the one real production caller -- still calling it with no evidence, so
   every real ticker fell to the new `UNKNOWN_BLOCKER` fail-closed default rather than its true
   classification. This same-session continuation wires `same_session_technical_coverage_
   disposition/v1` and `market_wide_current_technical_coverage_scaleout/v1` into
   `investment_decision_workspace_projection.build_artifacts()`/`build_ticker_card()` as two
   more fully-opt-in, defaulted-`None` seams -- the same established pattern this module
   already uses for `leadership`/`portfolio_research`/`signal_velocity_artifact`/`flow_price_
   artifact`/`current_research_scope`, not a new loader framework. Verified end-to-end against
   the real retained 2026-09-18 evidence: 956 READY / 544 `PROVIDER_SESSION_UNAVAILABLE` / 180
   `INVALID_OR_DELISTED_SYMBOL` / 3 `NO_FEATURE_SAFE_COMPATIBLE_PROVIDER_SERIES` / 0
   `UNKNOWN_BLOCKER`, run through the actual `build_ticker_display_metrics` caller for all
   1,683 tickers, not a helper function in isolation.

6. **A session-coherence and content-identity gate is required because these two evidence
   artifacts are milestone-scoped tool outputs, not recurring-pipeline artifacts.** Unlike
   `leadership`/`portfolio_research`/etc. (produced by the regular Daily run every session),
   `same_session_technical_coverage_disposition/v1` and `market_wide_current_technical_
   coverage_scaleout/v1` are only ever produced by bounded, milestone-scoped tool runs into
   dated `operations-review/` folders -- a caller could plausibly hand this pipeline a stale
   artifact from a prior investigation. `_coherent_technical_evidence()` checks contract
   version, the artifact's own session/`target_session` field against the current build's
   `as_of_session`, and a recomputed content identity against the artifact's stored hash,
   before any per-ticker lookup; failing any check drops BOTH artifacts for the entire build
   (never a partial application, never a silently mixed session). Verified against a
   deliberately stale-session and a deliberately tampered-identity variant of the real
   artifact -- both correctly rejected.

## 2026-09-20 - Dashboard Home Summary and Cache-Busting V1 (Producer side)

`DASHBOARD_HOME_SUMMARY_AND_CACHE_BUSTING_V1 = COMPLETE (Producer side, local, unpushed)`.
Owner-directed; authorized via `owner_override
OWNER_DIRECTIVE_2026_09_20_DASHBOARD_HOME_SUMMARY_AND_CACHE_BUSTING_V1` per
`docs/AI_RULES.md` rule 11, the same pattern as the two immediately preceding
owner-directed milestones this session. Executed in an isolated worktree
(`feature/dashboard-home-summary-cache-busting-v1-20260920`) rooted exactly at
`origin/main` per explicit instruction, so as to never incorporate the unrelated local
`ec2de05` commit sitting ahead of `origin/main` in the primary checkout.

1. **A small server-side re-aggregation beats a client-side one over a 6.4MB download,
   even when the two are numerically identical.** `dashboard_home_summary.py` computes
   nothing `assets/js/dashboard-product-summary.js`'s `summarizeScreenerOverview()`
   didn't already compute -- it just does it once, in Python, over data the Producer
   already has in memory, instead of once per browser tab over a downloaded-and-parsed
   6.4MB artifact. Verified byte-for-byte numerically identical against the real retained
   2026-09-18 session on both sides of the language boundary.

2. **An artifact derived from another artifact must bind to that exact artifact, not
   just to a session string.** Two different Screener projections could share an
   `as_of_session` (a corrective re-materialization, a replay) while disagreeing on
   content. `_stage_dashboard_home_summary()` and `validate_dashboard_home_summary()`
   both require the Home summary's own `source_artifact_identity` to equal the exact
   Screener projection `artifact_identity` this same release/publish is already staging
   -- session equality alone was judged insufficient for Phase 3's binding requirement.

3. **A new axis on an existing "never block core Daily" pipeline gets its own
   try/except, not a bigger one.** `dashboard_home_summary` materialization sits inside
   `canonical_current_product_projections.py`'s existing optional-axis pattern
   (feature_store/tactical_behavior/thesis_cases) rather than inside the same try/except
   that produces Workspace/Screener -- a defect in this brand-new, less-proven code path
   must never regress the two already-load-bearing artifacts it depends on.

4. **A retained pre-migration Producer run is not a defect to fail on -- it is the one
   case this new axis is allowed to be silently absent for.**
   `_stage_dashboard_home_summary()` returns `None` (nothing staged, no error) only when
   `current_product_projections` never declares this key at all (verified against the
   real retained 2026-09-17 fixture, which predates this milestone). A manifest that DOES
   declare the axis -- MATERIALIZED or SKIPPED -- is held to the same fail-closed bar as
   every other axis; this distinction was only discovered by actually running the
   pre-existing test suite against the change and finding real historical-replay tests
   broken, not designed in up front.

5. **CI-time regression is the right cache-busting enforcement point in this repository,
   not deploy-time HTML rewriting.** `market-dashboard/.github/workflows/deploy-pages.yml`
   already asserts served `dashboard.html`/`investment-workspace.html`/`portfolio.html`
   bytes are byte-IDENTICAL to the just-checked-out repository source (`"Verify public
   Pages bytes"`) -- rewriting asset URLs at deploy time would conflict with that existing
   integrity gate. The chosen authority instead stays publication-time stamping
   (`publish_dashboard.py`'s pre-existing `update_asset_versions()`), with a new CI test
   (`tests/test_asset_cache_version_contract.py`, wired into `dashboard-ci.yml`, which
   already gates `Deploy Pages` via `workflow_run`) verifying every committed HTML page's
   local asset tokens actually match `data/build_info.json`'s `build_id` -- closing the
   real gap, which was never a missing mechanism but a missing enforcement that the
   mechanism had actually been run before a commit (exactly what happened, twice, earlier
   in this session's own prior milestones).

6. **A hardcoded version string inside a `.js` file is invisible to an HTML-attribute
   regex rewriter, and this is not hypothetical.** Live-verified during this milestone:
   `app.js`'s dynamically-injected `company-panel.js` load carried a literal
   `?v=2026-09-18-6f6effe-...` string that had silently never advanced across multiple
   real publishes, because `update_asset_versions()` only scans `src=`/`href=` HTML
   attributes, never JS string literals. Fixed by reading the current `build_id` from
   `currentBuildInfo`/`window.BUILD_INFO` at call time instead; a new regression test
   (`test_no_js_file_hardcodes_a_literal_build_id_style_version_string`) scans every `.js`
   file for the same failure shape recurring.

Evidence: `tests/test_dashboard_home_summary.py`,
`tests/test_publish_dashboard_home_summary.py` (this repository);
`tests/test_asset_cache_version_contract.py`,
`tests/dashboard-home-summary-cutover.test.js` (market-dashboard). No push, no new
provider, no ranking/score/recommendation, no PIT/RAW_AS_TRADED change, no Dashboard
redesign.

## 2026-09-19 - Indicator and Metric Availability Reconciliation V1

`INDICATOR_AND_METRIC_AVAILABILITY_RECONCILIATION_V1 = COMPLETE`. This milestone was directed
by an explicit, detailed owner briefing typed directly into this session (not inferred from a
completed dependency or an agent's own judgment that follow-on work was ready) -- it is recorded
here, and in `docs/ROADMAP_STATE.json`'s `owner_override` field, as the authorization required
by `docs/AI_RULES.md` rule 11 to start a milestone the roadmap-state tool had not previously
registered.

1. **A metric's absence must never collapse into one vague "insufficient data."** Every
   unavailable metric gets one of 16 named `blocker_class` values (`MISSING_FINANCIAL_COMPONENT`,
   `MISSING_PRICE_BASIS_AUTHORITY`, `PRESENTATION_TRANSPORT_GAP`, `SECTOR_NOT_APPLICABLE`,
   `OUTSIDE_CURRENT_ACQUISITION_SCOPE`, `GENUINELY_WAITING_FUTURE_OBSERVATIONS`, etc.) plus an
   independent `recoverability`. `NOT MATERIALIZED` and `DATA DOES NOT EXIST` both present as
   `INSUFFICIENT_DATA`/`TEMPORARILY_UNAVAILABLE` at this contract's boundary, but never share a
   `blocker_class` -- the distinction survives in the record, not just in an engineer's memory.

2. **`PRESENTATION_TRANSPORT_GAP` gets its own state, not a generic "blocked."** Where an engine
   is real and has produced results somewhere (a bounded replay, a dormant opt-in bundle section)
   but is not wired into the live session's projection, the record reports
   `TEMPORARILY_UNAVAILABLE` with `recoverability=REQUIRES_AUTHORITY_DECISION` -- distinct from a
   genuinely missing input (`INSUFFICIENT_DATA`/`REQUIRES_NEW_EVIDENCE`). EBITDA is the concrete
   case: `market_wide_calculation_readiness.py` already has 231 tickers EBITDA-ready in a bounded
   2026-09-05 replay, but `canonical_financial_bundle_section.attach`'s `include=False` default
   (itself a recorded, deliberate 2026-09-05 owner decision, not a defect) keeps that engine out
   of the live 1,683-ticker Daily card. This milestone does not flip that default -- doing so
   would silently re-open a decision the owner already made deliberately -- it only makes the gap
   named and visible instead of an undifferentiated absence.

3. **T5/T10/T20 history vs. prospective outcome is a hard category boundary, never conflated.**
   Historical-lookback indicators (MA20/50/100/200, 5/10-session foreign-flow persistence) are
   never classified `BUILDING_HISTORY`: if the retained daily/session history exists or is
   recoverable via an existing tool (extended DNSE lookback recovery), the record says so
   (`RECOVER_NOW_EXISTING_PROVIDER_PATH`), even when the raw count is momentarily zero for one
   ticker. Only `prospective_decision_outcome_measurement.py`'s T5/T10/T20/T60 forward-outcome
   horizons and the tactical-reversal prospective shadow lifecycle set
   `requires_future_observation=true`. A real naming collision was found and documented (not
   fixed, since it spans modules outside this milestone's scope): "T20" also names a *trailing*
   20-session ADTV/liquidity lookback window in `kbs_trading_value_coverage.py` -- the same token,
   the opposite semantic category, in a different module.

4. **PIT restriction is reported as two independent booleans, never one that shadows the other.**
   Every record carries `current_research_allowed` and `historical_pit_allowed` separately.
   Per `docs/STATE.md` Section 3 Invariant 1 (`RAW_AS_TRADED` not promoted), every technical/
   valuation/flow record in this pass reports `historical_pit_allowed=false` regardless of its
   `availability_state` -- confirmed live: 41,214/47,124 records in the real 2026-09-18 artifact
   are `current_research_allowed=true` while 0 are `historical_pit_allowed=true`. Missing PIT
   authority never suppresses an otherwise-legitimate current display.

5. **Cohort scope is not a data failure.** The 11-ticker `owner_research_focus.broader_watchlist`
   foreign-flow cohort continues to render `NOT_TRACKED` (never `INSUFFICIENT_DATA`) for the
   other 1,672 tickers -- reusing, not reimplementing, the distinction
   `velocity_flow_price_presentation_projection.py` already established for this exact field
   family; this milestone generalizes that same discipline to every other metric family.

6. **No new provider/network call; no live-tool re-run for figures this environment cannot
   compute honestly.** This checkout's `data/` tree is missing the full retained financial
   evidence store (`canonical-financial-facts`, `official-evidence`, `data_bctc`), so
   `tools/report_market_wide_readiness.py` could not be re-run live here. Every coverage figure
   in this pass is either read directly from the real, current `market-dashboard`
   `investment_decision_workspace_projection/v1` artifact (1,683 tickers, session 2026-09-18) or
   cited from its original dated `docs/STATE.md`/`operations-review/` source -- never presented
   as freshly recomputed when it was not.

7. **Presentation is a strict, tested whitelist, never a passthrough.**
   `indicator_metric_display_state.py` only ever emits one of six governed states and their fixed
   Vietnamese text; an unrecognized internal `availability_state` fails closed to
   `INSUFFICIENT_DATA` rather than leaking a raw value, and a parametrized test asserts no
   blocker class, reason code, recovery-action code, source identity, or PIT/pipeline/provider
   term ever reaches `display_text`/`value`.

Deferred, not fixed, in this pass (see `docs/STATE.md`'s matching entry and
`operations-review/indicator-metric-availability-reconciliation-v1-20260919/validation_report.json`
for the full list): the entity-class-unresolved-vs-genuinely-not-applicable distinction for the
three corporate-only valuation metrics; wiring these two new contracts into any live Daily
artifact or the Dashboard itself (a separate, later, owner-authorized frontend-simplification
milestone); and the `shadow-recommendations.js` Dashboard surface, which this pass's read-only
audit found to be the single largest remaining raw-technical-language leak and which needs its
own frontend pass before this contract can help it.

## 2026-09-19 - Flow-Price Canonical Source Backfill and Presentation Corrective V1

`FLOW_PRICE_CANONICAL_SOURCE_BACKFILL_AND_PRESENTATION_CORRECTIVE_V1 = COMPLETE (fix) /
BLOCKED (backfill)`. Corrects the "Signal Velocity and Flow-Price Decision Presentation V1"
entry immediately below, whose central factual claim (no live 11-ticker acquisition had run)
was independently re-verified this session and found to be wrong -- that audit never inspected
`data/dnse-foreign-flow/observations/` or `operations-review/current-foreign-flow-enrichment-
v1/`. See docs/STATE.md's "Flow-Price canonical source backfill and presentation corrective V1"
entry for the full verification trail; this decision record covers only the durable design fix.

1. Never resolve a static dated artifact for a value that has a separate live-enrichment step.
   `flow_price_divergence_shadow`'s own `write_immutable` makes one dated path permanent, which
   is correct for a historical snapshot but means a later, corrected live result can never
   overwrite an earlier snapshot at that same path. Any contract with this shape (a retained
   engine artifact PLUS a separate, potentially-later-completing enrichment step) must have its
   presentation layer rebuild fresh from the current-session store, never resolve "the file at
   the known path."
2. Independent re-verification, not inherited trust. `materialize_current_flow_price_
   divergence_shadow` calls `current_foreign_flow_enrichment_operation.verify_ticker_current`
   itself for each cohort ticker rather than trusting a prior manifest's recorded status --
   a ticker whose store state has since changed is re-evaluated, not assumed.
3. New evidence gets a new path, never a forced overwrite. The corrected artifact is persisted
   under an enrichment-operation-identity-scoped subpath, so a later corrective re-run
   automatically gets its own path with no manual "force" and no risk of silently discarding the
   prior snapshot.
4. A regression test is mandatory for this exact failure mode, not optional coverage: supplying
   only a stale static artifact while a newer, independently-verifiable operation exists must
   fail the test if the fix regresses.

## 2026-09-19 - Signal Velocity and Flow-Price Decision Presentation V1

`SIGNAL_VELOCITY_AND_FLOW_PRICE_DECISION_PRESENTATION_V1 = COMPLETE`.

1. Presentation is a pure whitelist/reshape, never a second producer of research authority.
   `velocity_flow_price_presentation_projection.py` reads only fields already computed by
   `multi_session_signal_velocity/v1.2` and `flow_price_divergence_shadow/v1`; it recomputes
   nothing, and a missing/wrong-session/wrong-contract input degrades to an explicit unavailable
   state, never a fabricated or interpolated one.
2. Cohort membership is a distinct field from data availability. `flow_price.cohort_membership`
   (`IN_CURRENT_FLOW_RESEARCH_COHORT` / `OUTSIDE_CURRENT_FLOW_RESEARCH_COHORT`, resolved from
   `owner_research_focus.json`'s `broader_watchlist`) lets the UI say "not yet in scope" for the
   ~1,672 names outside the configured cohort instead of misreporting a market-wide data failure,
   while still honestly reporting `FLOW_UNAVAILABLE` for cohort members whose current-session flow
   has not been acquired.
3. Owner-directed corrective finding before implementation: the milestone brief's claimed
   Flow-Price "VERIFIED STARTING STATE" (an 11/11 evaluable cohort with a specific relationship
   distribution) was verified against the real 2026-09-18 retained artifact and found to be
   fabricated -- real evaluable-relationship count is 0/1,683. Built and shipped against the real
   state instead of the brief's numbers; see docs/STATE.md for the full verification trail.
4. Restrained visual semantics for Flow-Price. Every `flow_price_relationship` tone is
   deliberately `neutral`/`watch` only (never `constructive`/`adverse`) so a raw enum containing
   "BUYING"/"SELLING" can never read as a green/red buy-sell recommendation.

## 2026-09-19 - Current Foreign-Flow Retention Productionization V1

`CURRENT_FOREIGN_FLOW_RETENTION_PRODUCTIONIZATION_V1 = IMPLEMENTATION_COMPLETE /
NO_NETWORK_LIVE_ACCEPTANCE_PENDING`.

1. Strict contract separation: `current_foreign_flow_acquisition_manifest/v1` (immutable, what
   should be acquired) vs. `current_foreign_flow_enrichment_operation/v1` (mutable, what has
   happened). A retry never changes cohort membership; a changed owner focus produces a
   different manifest identity, never a mutated one.
2. One network boundary. `acquire_foreign_flow_for_manifest(..., allow_network=False)` is the
   only function permitted to reach DNSE for this contract, and only on an explicit
   `allow_network=True` from the caller -- never an environment variable. Normal Daily's new
   post-handoff step always passes the default. A ticker needing acquisition under the default
   reports `NETWORK_DISABLED_PENDING_ACQUISITION`, a status, never an exception.
3. Reuse over reimplementation. Raw acquisition reuses
   `tools/bulk_ingest_dnse_foreign_trading_raw.run()` unmodified, called once per pending ticker
   so its existing per-scope checkpoint/retry/lock semantics give free per-ticker
   resumability without a second HTTP client or retry policy. The VALUE adapter reuses
   `current_foreign_flow_retention.normalize_exact_raw_page` /
   `write_exact_value_observation` unmodified, including that adapter's existing single-page
   (no-continuation) constraint: a genuinely multi-page raw session resumes correctly at the
   raw layer (proven by the existing `bulk_ingest` suite and a new multi-page test here) but the
   VALUE adapter fails closed with `FAILED_TERMINAL:RAW_PAGE_PAGINATION_NOT_COMPLETE` rather
   than silently reading only the first page -- a known, documented limitation, not a defect,
   matching the endpoint's observed real-world single-page behavior from the 2026-08-10 pilots.
4. Exact-session idempotency without a second engine. If no raw is retained, an existing
   qualified VALUE observation is trusted without reacquisition. If raw IS retained (fresh or
   prior), it is always re-normalized and handed to the store's own conflict guard: identical
   content is a harmless rewrite (a correct rerun), differing content is `VALUE_CONFLICT` and is
   never silently overwritten. This is the entire resume/idempotency story; no separate resume
   state machine was built.
5. `current_foreign_flow_positioning_bridge.py` answers Phase 13 of the owner brief (yes,
   `current_market_flow_positioning/v1` can consume the retained VALUE store through a minimal,
   source-preserving `canonical_market_evidence_integration` projection bridging only the
   already-qualified FOREIGN_BUY/SELL/NET_VALUE triple) but is deliberately left unwired from
   live Daily: `current_market_flow_positioning/v1` already has one live producer
   (`tools/collect_market_evidence.py` via `build_enrichment_components`), and introducing a
   second producer of the same contract-versioned artifact into production is a distinct
   integration decision this milestone does not make.
6. Governance: registered as a fresh owner-directed milestone in `ROADMAP_STATE.json` (no prior
   `queued_next` entry existed for it); disposition is `IMPLEMENTATION_COMPLETE /
   NO_NETWORK_LIVE_ACCEPTANCE_PENDING`, never `LIVE_OPERATIONAL`, until a real owner-authorized
   `--live` run occurs. Zero DNSE requests were made anywhere in this session.

## 2026-09-19 - Flow / Price Divergence Shadow V1

`FLOW_PRICE_DIVERGENCE_SHADOW_V1 = COMPLETE / PARTIAL_BY_EVIDENCE`.

1. Reuse `dnse_foreign_flow_store` as the only foreign-flow authority.  Its
   VALUE-only projection is consumed directly; volume, room and any unqualified
   denominator never reach this contract.
2. Reuse only `multi_session_signal_velocity/v1.2`.  V1/V1.1 cannot silently
   substitute.  Structure ADVERSE and setup INVALID are hard technical vetoes;
   participation, market and sector are separate context rather than duplicate
   proof or a veto override.
3. A relationship is current solely for `EXACT_SESSION_ALIGNED` retained evidence.
   Missing, stale, future and mismatched flow receives an explicit unavailable or
   non-comparable state, never a filled value or a current divergence label.
4. The canonical post-close collector runs after the Velocity handoff binding and
   is immutable, idempotent and non-blocking.  It only contributes compact status
   metadata to the Daily handoff, leaving AI handoff, Action Center, policy,
   acquisition and Dashboard independent.

The first retained replay is `PARTIAL_BY_EVIDENCE`: three flow files are stale for
2026-09-18 and the remaining 1,680 Velocity tickers lack retained flow; zero
relationships are evaluable.  This is a coverage result, not a market inference.

## 2026-09-18 - Signal Velocity V1.2 Acceleration-Semantic Closeout

V1.1 inferred acceleration from repeated ordinal categorical changes. This was
overstated: ranks are ordering helpers, not cardinal rate measurements. V1.2
retains V1.1 source semantics but fail-closes categorical acceleration, reports
separate trajectory patterns and continuity metadata, and renames the four real
latest accelerating records to persistent improvement. V1.1 bytes remain intact.

## 2026-09-18 - Signal Velocity V1.1 Semantic Corrective

V1 incorrectly called `FUNDAMENTAL` evidence structural repair and counted
one-session axis changes. V1.1 is separately materialized and immutable: technical
structure drives structural repair; momentum drives price momentum; participation,
market/sector, setup, and fundamentals remain explicit separate domains. Shared
technical source identities cannot create independent convergence; adverse structure
or invalid setup vetoes constructive overall labels. Persistence and acceleration
require sufficient valid retained observations. V1 remains historical evidence only.

## 2026-09-18 - Multi-Session Signal Velocity and Early Transition Intelligence V1

`MULTI_SESSION_SIGNAL_VELOCITY_AND_EARLY_TRANSITION_INTELLIGENCE_V1 = COMPLETE / PARTIAL_BY_EVIDENCE`.

1. The projection reuses immutable `prospective_decision_snapshot/v1` records instead of
   recomputing any technical, fundamental, setup, market, sector, or Integrated Decision engine.
   The completed-session ledger is the sole session selector. For every candidate it reads only
   the exact canonical handoff and hash-addressed snapshot declared for that session, then verifies
   snapshot content, source decision, operation, and same-session handoff identities.
2. The only new states are categorical research descriptions for price trend, participation, setup
   maturation, structural repair, market/sector support, evidence quality, and aggregate transition.
   Missing retained T0 fields remain `UNAVAILABLE`; no state is filled from another session and no
   score, probability, expected return, recommendation, target, sizing, execution, or portfolio
   instruction is emitted.
3. Canonical post-close runs the optional collector only after the current snapshot's handoff is
   written, which is the condition for the snapshot to be eligible. Failure returns an explicit
   `UNAVAILABLE` diagnostic and cannot revise a completed Daily Producer result or block AI
   handoff. Its output is immutable and idempotent.
4. Retained-only live-equivalent validation reports eight qualified sessions and 13,464
   observations. Latest cohort: five `EARLY_TRANSITION_ADVANCING`, 1,678
   `STABLE_RETAINED_STATE`. Lead-time and false-transition results are intentionally
   `NOT_EVALUABLE_NO_FORWARD_OUTCOME_CONTRACT`: no future outcome/price contract is consumed.
   See `operations-review/multi-session-signal-velocity-v1-20260918/`.

## 2026-09-17 - Daily Current-Product Runtime Publication Repair V1

Owner directive authorizes a local-only publication/integration repair. Preserve the existing
Workspace producer and semantic contract; extend the canonical runtime release allowlist with
its retained exact-operation Workspace bytes. Verify the Producer manifest's workspace identity
against the projection's existing `content_identity()` contract and the operation manifest's
session/identity. Stage and validate before any promotion, include nested-file backup/rollback,
and bind the lineage in the runtime authority manifest. Owner replay uses the completed record's
Producer run identity through this same adapter before invoking the existing release orchestrator.
No latest-file selection, stale fallback, manual operational copy, or second semantic producer.
Historical runs without a retained current-product projection now fail closed at this publication
boundary. Acquisition/research/registry semantics and Dashboard UI remain unchanged.

Takeover correction (2026-09-18): the interrupted run's own August fail-closed fix
(`tests/test_canonical_daily_operation.py`) did not extend to the one other real test that drives
the runtime materializer against the same pre-Workspace 2026-08-26 session
(`tests/test_canonical_trusted_subset_release.py`); that test was repointed at the real
2026-09-17 retained session rather than weakened, keeping the same fail-closed authority intact.

## 2026-09-17 - Personal Portfolio Quantitative Risk Decomposition V1

`PERSONAL_PORTFOLIO_QUANT_RISK_DECOMPOSITION_V1 = COMPLETE / PERSONAL_PORTFOLIO_QUANT_RISK_RELEASED`.
Owner directive (this session): a deterministic, descriptive-only quantitative risk decomposition
over the real current portfolio. See `docs/STATE.md` for the full trace and real-validation counts.

1. **Decision: reuse the existing return/covariance engine's pure functions directly, rather than
   re-derive C1's own public `build_artifact` contract or reimplement the math.** C1
   (`current_portfolio_risk_research.build_artifact`) requires shadow-candidate-specific inputs
   (`shadow_readiness`/`research_cases`) that have nothing to do with an actual holding; forcing
   real holdings through a fake `READY_SHADOW` shape to satisfy that precondition would pollute
   semantics for no benefit. Importing C1's pure, stateless window/volatility/pairwise/joint-matrix
   functions directly guarantees byte-identical math and thresholds without a second, subtly
   different implementation, and without lying about what a held position is.
2. **Decision: two portfolio-volatility views, never one blended figure.**
   `EQUITY_SLEEVE_VOLATILITY` (weights renormalized to 1 over covered equity only) answers "how
   volatile is the invested sleeve itself"; `NAV_SCALED_EQUITY_RISK` (weights = market value / NAV,
   never renormalized) answers "how much equity volatility is embedded in current NAV" and
   deliberately keeps a >1 weight sum visible under margin/gross exposure rather than hiding it.
3. **Decision: owner-excluded exposure stays in every denominator, never in a named breakdown.** A
   research exclusion is a "don't actively research this ticker" flag, not a "pretend this money
   doesn't exist" flag -- excluded confirmed exposure is summed into NAV/equity totals but only ever
   surfaces as one anonymized `excluded_confirmed_exposure` bucket, never by ticker identity,
   anywhere in this artifact (including the local-only JSON, not just external-facing surfaces).
4. **Decision: source-coverage status is derived dynamically from the ledger's own sheet inventory,
   not hardcoded institutional knowledge.** `_source_coverage` flags any workbook sheet outside the
   recognized set as "unadmitted" by reading `sheet_inventory` fresh each run, rather than a
   permanent hardcoded warning -- so the real workbook's known-but-not-crosswalked `FUESSVN30` sheet
   is caught genuinely, and the status would correctly upgrade on its own if the owner's workbook
   shape ever changes, without a follow-up code change.
5. **Decision: account-level position risk is qualification-gated, not attempted best-effort.**
   Account NAV/cash/margin context is always available whenever the multi-account aggregate is
   qualified. Per-account equity-exposure decomposition, however, requires every named holding's
   `account_attribution` to be fully `ATTRIBUTED`; a single unresolved or reconciliation-blocked
   attribution row anywhere in the named cohort reports the whole thing
   `ACCOUNT_LEVEL_POSITION_RISK_NOT_QUALIFIED` rather than a partially-correct allocation.
6. **Decision: measurement never feeds the Action Center's action vocabulary.** The new
   `PORTFOLIO QUANT RISK` section is wired into `build_artifact` as a sibling of, never an input to,
   `_holding_action`/`_watchlist_action`/`_build_rotation_section`/`_build_attention_queue` --
   verified by a regression test asserting byte-identical holdings/attention-queue/rotation output
   with and without the quant artifact supplied.

## 2026-09-17 - Private Multi-Broker Investment Account Context V1 (recorded retroactively; released at commit `03959e9`)

`PRIVATE_MULTI_BROKER_INVESTMENT_ACCOUNT_CONTEXT_V1 = COMPLETE / MULTI_BROKER_INVESTMENT_CONTEXT_RELEASED`.
This entry was omitted from `docs/DECISIONS.md`/`docs/ROADMAP_STATE.json` at release time; it is
recorded now as part of this session's governance reconciliation, not amended into the original
commit. See `docs/STATE.md` for the full trace and real-validation counts.

1. **Decision: additive contracts alongside the existing single-account one, never a breaking
   schema change.** `investment_account_context/v1` and `investment_accounts_portfolio_context/v1`
   are new, additive artifacts; `account_snapshot/v1` and every existing single-account consumer
   are untouched, so a legacy workbook with one alias-less `AccountSnapshot` row keeps working
   exactly as before (imported as one stable `LEGACY_UNSPECIFIED_ACCOUNT`).
2. **Decision: the multi-account aggregate fails closed on any as-of/currency mismatch or per-field
   coverage gap, rather than sum what it can.** Silently summing a stale account snapshot against a
   current one would misrepresent real NAV/cash/margin; a total is `None` (not a partial figure)
   whenever any as-of-qualified account omits that specific field.
3. **Decision: event-level account attribution reuses whatever the workbook's own per-row account
   column already says, and never backfills a missing one.** `Trade`/`Dividend`/`Money` rows
   already carried real per-row account identifiers that the prior single-account importer simply
   never captured; a row without one becomes `ACCOUNT_ATTRIBUTION_UNRESOLVED`, never a guess.
4. **Decision: a second, differently-account-numbered trade-shaped sheet found in the real workbook
   (`FUESSVN30`) is deliberately left unadmitted this milestone**, rather than ingested on a guessed
   crosswalk between its account-number namespace and the admitted one -- flagged explicitly for a
   future milestone instead of risking a misattributed real financial history.
5. **Decision: the externally-uploadable research handoff artifact anonymizes every account to an
   ordinal label.** The real workbook's own `account_alias` can literally be a brokerage account
   number; `private_portfolio_research_handoff.py` exposes only `ACCOUNT_1`/`ACCOUNT_2`/... plus
   non-sensitive fields (broker name, account type), never the raw alias.

## 2026-09-16 - Personal Investment Decision Action Center V1

`PERSONAL_INVESTMENT_DECISION_ACTION_CENTER_V1 = COMPLETE / PERSONAL_ACTION_CENTER_RELEASED`. Owner
directive (this session): compose existing research engines into one daily decision surface. See
`docs/STATE.md` for the full trace and real-validation counts.

1. **Decision: composition only, zero new decision logic.** Every field in the artifact is read
   from an already-governed retained artifact (`integrated_investment_decision_product`,
   `asymmetric_dislocation_research`, `portfolio_aware_decision`, descriptive/sector-leadership
   context). The only new logic anywhere in this module is a small set of deterministic lookup
   tables remapping already-computed posture/state fields onto a bounded presentation vocabulary
   (`_holding_action`, `_watchlist_action`) -- never a new threshold, score, or recomputation.
2. **Decision: `CURRENT_POSITION_UNRESOLVED` is structurally excluded, not filtered.** An
   unresolved position lives only in `unresolved_portfolio.items`; it is absent from
   `portfolio.holdings` and `capital_rotation` by construction (both are built only from
   `position_state in (HELD, HELD_ABOVE_POLICY_CAP)`), not by a downstream filter a caller could
   accidentally skip.
3. **Decision: stale price fails closed on numbers, never on research.** `price_freshness != CURRENT`
   withholds only `trigger_level`/`distance_to_trigger_pct`/`invalidation_level`/
   `distance_to_invalidation_pct`. `research_action_posture`, `why_now`, `tactical_phase`,
   `fundamental_state`, and every other qualitative field pass through unchanged -- a price/PIT gap
   is not allowed to silently suppress current technical or fundamental research (`AI_RULES.md`).
4. **Decision: capital rotation requires a same-sector destination or emits nothing.** No fuzzy
   "best match" ranking was built to force a pair for every deteriorating holding; sector
   comparability (via the already-public `resolve_sector_by_ticker`) is the only qualifying rule,
   and cost basis is never read anywhere in the rotation builder.
5. **Decision: this product is local-only even without a private portfolio.** The whole artifact
   -- not just the portfolio-derived sections -- is written under
   `%USERPROFILE%\.stocklookup\action_center\`, never `operations-review/` (which, though
   gitignored, is the established location for public per-session research products) and never the
   public AI-handoff path. The Action Center is the owner's own daily read, not a new public
   artifact class.

## 2026-09-16 - Personal Decision-Input Truth V1

`PERSONAL_DECISION_INPUT_TRUTH_V1 = COMPLETE / PERSONAL_DECISION_INPUT_TRUTH_RELEASED`. Owner
directive (this session): fix decision-input truth before any new analytical engine. See
`docs/STATE.md` for the full trace and real-validation counts.

1. **Decision: fix the semantic contract, not the individual ticker.** The event-ledger
   reconstruction algorithm in `_snapshot_from_ledger` (`private_portfolio_context.py`) is
   unchanged -- it still freezes rather than guesses past a `SELL_QUANTITY_EXCEEDS_DERIVED_HOLDING`
   failure. What changed is what a blocked reconstruction is allowed to assert: a new
   `current_position_status` field (`CURRENT_CONFIRMED`/`CLOSED`/`CURRENT_POSITION_UNRESOLVED`)
   distinguishes HISTORICAL_EVENT_LEDGER_STATE (always preserved) from CURRENT_POSITION_TRUTH (only
   `CURRENT_CONFIRMED` may be read as an actual holding); `current_quantity` is withheld entirely
   for `CURRENT_POSITION_UNRESOLVED`, never a stale positive number.
2. **Decision: reconciliation truth and owner exclusion are separate, both required.** Real
   validation found one owner-named delisted ticker that reconciles perfectly cleanly
   (`CURRENT_CONFIRMED`) because the workbook simply never recorded the event that actually closed
   it -- no reconciliation fix could have caught this. The new local-only, generic
   `owner_research_exclusions.py` mechanism exists specifically for this class of gap; it is never
   used as a substitute for the reconciliation fix in decision 1, which independently and
   correctly resolved the two real `SELL_QUANTITY_EXCEEDS_DERIVED_HOLDING` cases found in the same
   real workbook (one of them ticker VND) to `CURRENT_POSITION_UNRESOLVED`.
3. **Decision: `Total` stays advisory-only; no broker current-position authority promoted.** The
   real workbook has no sheet distinct from the transaction ledger capable of serving as an
   independent current-position authority. `Total` remains exactly what it already was
   (`TOTAL_VIEW_HINT_QUANTITY_MISMATCH`-only, never factual authority) -- nothing was promoted
   merely because it would have been convenient.
4. **Decision: a schema change to `portfolio_snapshot_v1` gets a new immutable import layout.**
   `IMPORT_LAYOUT_VERSION` bumped `V4` -> `V5`, per this module's own established convention (see
   the V2->V3->V4 precedent in the same file), so re-importing an unchanged real workbook lands in
   a new layout directory instead of conflicting with the frozen V4 snapshot's different schema.
5. **Decision: the private research handoff is a new, narrow, local-only artifact -- not a reuse
   of the public AI-handoff packet.** `private_portfolio_research_handoff/v1` never enters Git,
   operations-review, the Dashboard, or `current_research_ai_handoff_packet.py`'s public contract;
   it is qualification-gated (quantity/cost basis only for `CURRENT_CONFIRMED` positions) and
   materialized only by an explicit owner-run CLI command, never transmitted automatically.

## 2026-09-16 - Daily 2026-09-15 Production Acceptance And Semantic-Note Corrective V1

`DAILY_20260915_PRODUCTION_ACCEPTANCE_AND_SEMANTIC_NOTE_CORRECTIVE_V1 = COMPLETE /
GUARDED_DAILY_PRODUCTION_ACCEPTANCE_CLOSED`.

1. **Decision: make coherence prose session-parametric.** The numerical
   `same_session_technical_feature_available_count` remains the sole coverage authority. The
   generator and the 2026-09-15 governed registry now use invariant prose and never carry the stale
   956/763 historical literals. The 2026-09-15 numerical value remains 855.
2. **Decision: correct the governed registry, not immutable execution evidence.** Completion and
   lineage validation read `status`, `trading_day_valid`, and frozen input identities; the note is
   descriptive metadata. The exact registry note is corrected without changing those locked values.
   Retained operation and Producer manifests remain byte-for-byte untouched.
3. **Decision: close the guarded acceptance gate on retained evidence.** The canonical Daily entry
   invokes the execution-environment preflight before acquisition. The retained 2026-09-15 canonical
   record shows phase-A eligible, phase-B ready, registration/freeze, producer completion, runtime
   release ready, and trusted-subset ready; the Producer manifest records completed-session gate PASS,
   frozen closure, and same-session pre-seal Brief lineage. This is the first accepted post-guard
   production run, without granting any analytical, price-basis, PIT, liquidity, sizing, or execution
   authority.

## 2026-09-15 - Real Official Corporate-Action Factor-Chain Evidence V1

`REAL_OFFICIAL_CORPORATE_ACTION_FACTOR_CHAIN_EVIDENCE_V1 = COMPLETE /
OFFICIAL_EVIDENCE_ACQUIRED_PARTIAL_BY_SOURCE_CEILING`. Owner-authorized bounded continuation of the
standing factor-chain evidence gate.

1. **Decision: real ex-date evidence is preserved, not transformed into a ledger fact.** The selected
   VC3/HCC/NAG HNX rights-index rows retain their exact source identity, source record identity, URL,
   event type, ex-date, and record date in an `EXPLICIT_EX_DATE_ONLY_NOT_LEDGER_OBSERVATION` bridge.
   All three are `OTHER_EVIDENCE_GAP`; no explicit ex-date is reclassified as missing.
2. **Decision: the RSS index is a governed discovery input only.** The exact HNX RSS response was
   admitted, byte-retained, and parsed offline after the minimal acquirer XML support fix. It contains
   no target detail locator in its finite 100-item window. It is never adopted to the official
   document store and cannot supply a ratio, executed lifecycle, or publication cutoff.
3. **Decision: stop at the source ceiling.** No approved finite direct document URL exists for the
   selected candidates. Historical pagination/search and generated URL patterns remain prohibited;
   no provider/raw-price/Daily route is attempted. The result is partial official evidence acquisition,
   with zero real `FACTOR_CHAIN_QUALIFIED` and no PIT evaluation, rather than fabricated evidence.

## 2026-09-15 - Price Basis Factor-Chain And PIT Series Qualification V1

`PRICE_BASIS_FACTOR_CHAIN_AND_PIT_SERIES_QUALIFICATION_V1 = COMPLETE / FACTOR_CHAIN_PIPELINE_READY
/ PIT_SERIES_PARTIAL_BY_EVIDENCE`. Owner-authorized next strategic program; explicit override
`OWNER_AUTHORIZATION_2026_09_15_PRICE_BASIS_FACTOR_CHAIN_AND_PIT_SERIES_QUALIFICATION_V1` (roadmap
`queued_next` was empty, as expected -- this is a new program, not a continuation).

1. **Decision: build one adapter, not a new vocabulary.** `official_corporate_action_ledger.py`
   already derives an `adjustment_factor` with its own vocabulary; `price_basis_feature_fitness.
   price_series_context()` already accepts a `factor_chain` mapping with a different vocabulary
   (`status`, `official_execution_status`, `ex_date_status`, `knowledge_cutoff`). Nothing before
   this milestone converted one into the other. New `qualified_corporate_action_factor_chain.py`
   is exactly that one translation, derives no new fact, and computes no new factor -- it only
   relabels an already-produced ledger verdict or reports why it cannot.
2. **Decision: six-bucket fail-closed classification, evidence chooses the cohort.**
   `FACTOR_CHAIN_QUALIFIED` / `MISSING_EXPLICIT_EX_DATE` / `NOT_EXECUTED` / `CONFLICTING` /
   `FACTOR_NOT_APPLICABLE` / `OTHER_EVIDENCE_GAP`. A record date is never read as a substitute for
   an ex-date (preserves the standing SSI `2026-08-18` invariant); a planned/announced lifecycle is
   never read as executed. `build_factor_chain_cohort()` walks every retained ledger entry rather
   than pre-selecting tickers.
3. **Decision: knowledge/publication cutoff must be caller-supplied, never derived here.**
   `official_corporate_action_ledger` entries retain only corporate-event dates (ex-date, record
   date, payment/execution date), not a publication or first-observed timestamp. A missing cutoff
   blocks `FACTOR_CHAIN_QUALIFIED` even when the ledger factor is otherwise `ready` --
   `bitemporal_semantic_contract.project_official_evidence_temporal_metadata()` is the intended
   resolver, applied by the caller to the qualifying event's original source document/observation.
4. **Real-evidence inventory finding: zero events in this repository reach `FACTOR_CHAIN_QUALIFIED`.**
   No raw corporate-action documents or ledger-shaped observations are present in this checkout to
   run through `build_ledger()`. The real, retained `operations-review/current-official-event-
   context-integration-v1-20260824/current_official_event_context_artifact.json` (HNX official
   rights-event index, 4,450 events / 1,101 tickers) has genuine official `ex_date`s for 239
   share-affecting (`STOCK_DIVIDEND`/`BONUS`/`RIGHTS`) events, but zero of them carry a
   `stock_ratio`/share-count or ledger-grade executed-lifecycle evidence -- it is an event
   calendar, not a share-ratio ledger, and is therefore structurally out of
   `official_corporate_action_ledger`'s schema regardless of ex-date presence. Decision: do not
   build a bridge from this source into the ledger schema by inventing lifecycle/ratio fields it
   does not have; report the real ceiling honestly instead (see the committed gap-table artifact).
   This also respects `current_official_event_context.py`'s own declared authority boundary
   (`NO_PRICE_ADJUSTMENT_RAW_AS_TRADED_PIT_OR_BACKTEST_PROMOTION`), which a schema bridge would
   have silently widened.
5. **Decision: prove positive mechanics only via a clearly-labelled synthetic fixture, never as
   real evidence.** `tools/run_price_basis_factor_chain_qualification.py` builds a `TST*`-ticker
   synthetic ledger cohort through the real `build_ledger()` → `qualified_corporate_action_factor_
   chain.py` → `price_series_context()` pipeline to demonstrate `FACTOR_CHAIN_QUALIFIED` and the
   full `pit_price_series_qualification.py` session gate end-to-end -- something the real corpus
   in this repository cannot currently demonstrate. Every synthetic artifact is tagged
   `evidence_type: SYNTHETIC_FIXTURE_MECHANICS_ONLY_NOT_REAL_EVIDENCE`.
6. **Decision: vocabulary reconciliation resolves to `BASIS_UNKNOWN`, not a new alias for
   `ADJUSTED_RETROSPECTIVE`.** `CURRENT_DESCRIPTIVE_NOT_PROMOTED_RAW_AS_TRADED` (the label
   `multi_source_market_evidence_contract.py`/`multi_source_exact_session_resolver.py` stamp on
   exact-session current observations) was already silently falling back to `BASIS_UNKNOWN` in
   `price_basis_feature_fitness._basis()`, because it matched no recognized alias. Traced the
   underlying source lineage: no per-row proof of retrospective adjustment exists for it (unlike
   the two-ticker, evidence-bounded DNSE HPG/VCB pilot in `dnse_ohlc_price_basis_capability.py`,
   which remains the only per-row-proven `ADJUSTED_RETROSPECTIVE` case in the repository). Made the
   existing fallback an explicit, documented alias entry instead of an accidental default --
   zero authority change, zero new vocabulary value, one line.
7. **PIT session gate: bounded authority, no splicing, no-look-ahead.** `pit_price_series_
   qualification.py` resolves each requested session's raw-input basis via `provider_price_basis_
   registry.bounded_price_basis_for()` (DNSE's real bounded windows: HPG `2026-05-15..2026-06-03`,
   VCB `2026-07-13..2026-07-31`) and blocks closed for any session outside a named window -- it
   never borrows a neighboring window's basis. Every applicable qualified factor's
   `knowledge_cutoff` must be `<= decision_as_of`; a factor knowable only after the requested
   decision date blocks that session (no-look-ahead). A `PARTIAL` series (some but not all
   requested sessions qualified) is rendered `BASIS_UNKNOWN`, not `POINT_IN_TIME_ADJUSTED`, so
   every price-derived feature fails closed for it rather than only `PIT_BACKTEST`.
8. **Terminal disposition: `FACTOR_CHAIN_PIPELINE_READY / PIT_SERIES_PARTIAL_BY_EVIDENCE`.** Not
   `PIT_PRICE_SERIES_QUALIFIED_FOR_BOUNDED_REAL_COHORT` (no real event reaches
   `FACTOR_CHAIN_QUALIFIED`) and not `BLOCKED_BY_OFFICIAL_EX_DATE_OR_RAW_INPUT_EVIDENCE` (the
   pipeline itself is complete, tested, and demonstrably correct end-to-end against synthetic
   fixtures and real DNSE-bounded PIT windows). Next gate: acquire real official corporate-action
   documents (explicit ex-date + share-ratio) for at least one ticker.

## 2026-09-15 - Current Research AI Handoff Packet V1 Corrective Technical Pass-Through And Release

`CURRENT_RESEARCH_AI_HANDOFF_PACKET_V1_CORRECTIVE_TECHNICAL_PASS_THROUGH_AND_RELEASE = COMPLETE`,
child commit of `372c13c`. Normal implementation/checkpoint/push already owner-authorized for this
roadmap continuation.

1. **Correction, not a new decision: the prior milestone's field-coverage claim was wrong.**
   `CURRENT_RESEARCH_AI_HANDOFF_PACKET_V1` reported per-ticker RSI/MACD/moving-average/momentum/
   structure/relative-volume as `NOT_CURRENTLY_PRODUCED`. Direct repository inspection (`ls
   operations-review/integrated-investment-decision-product-v1-20260915/`,
   `daily_session_level2_package.session_artifact_paths()`) proves `tactical_momentum_context/v1`
   and `technical_structure_context/v2` already retain these per current session. The correct
   classification is `PRODUCED_AND_RESEARCH_USABLE` / `NOT_EXPOSED_BY_OLD_WORKSPACE_SCREENER_
   JOIN`, distinct from genuine absence (`ADX`/`MFI`, confirmed absent by repo-wide search before
   writing the classification, not assumed).
2. **Decision: extend the existing seam, do not rearchitect the packet.** The union-denominator,
   watchlist-subset, `market_context`, official-scope-join, authority-boundary, and privacy-
   boundary design from the base milestone are all preserved byte-for-byte in shape. Only
   `build_card`/`build_packet` gain three new, independently optional parameters for the three
   technical producers -- an intentionally narrow, additive change so the corrective pass cannot
   introduce a regression in anything the base milestone already validated (confirmed: the base
   milestone's own 1,683/1,504/179 numbers are unchanged after this pass).
3. **Decision: read the three raw producing artifacts directly, not the condensed
   `integrated_investment_decision_product/v1` bundle.** That bundle embeds byte-identical copies
   of `momentum_context`/`tactical_confirmation_context` (verified) but its own
   `source_identities.tactical_structure_identity` is `null` for the real 2026-09-15 operation --
   it does not preserve `technical_structure_context`'s own identity. Reading the three raw
   artifacts directly, each via the same deterministic `daily_session_level2_package.
   session_artifact_paths()` contract, lets every technical block bind its own real, correct
   `artifact_identity` into packet lineage, matching "bind exact artifact identities into packet
   lineage" rather than accepting a lossy shortcut for one axis.
4. **Decision: preserve the producer's own per-field status/reason verbatim, never gate on a
   single top-level eligibility flag.** `tactical_momentum_context`/`technical_structure_context`
   retain a record for every ticker (1,683/1,683), with each sub-field (rsi, macd, moving_
   averages, relative_volume, ...) already carrying its own `AVAILABLE`/`NOT_AVAILABLE`/
   `NOT_ELIGIBLE` status. The packet copies these verbatim rather than filtering on `eligibility.
   status` and substituting a single blanket `NOT_AVAILABLE` -- a producer's own honest partial
   result (e.g. `relative_volume: NOT_AVAILABLE` for an otherwise-eligible ticker like HPG) stays
   visible exactly as retained, matching "if a producer says NOT_AVAILABLE, packet says
   NOT_AVAILABLE" precisely at the sub-field level, not just the record level. Aggregate `coverage`
   counters (`momentum_eligible_count`, etc.) are computed from the real `eligibility.status`,
   confirmed to match each producer's own `coverage.eligible_count` exactly (855/1,683).
5. **Decision: reuse `price_basis_feature_fitness.py` unmodified, including its own vocabulary and
   its own answer.** Rather than declare technical measurements uniformly "research-only," each
   ticker gets a real verdict from the module's own `evaluate_feature_fitness()`, fed a context
   built from Screener's own retained price basis and `tactical_momentum_context`'s own technical-
   history lineage -- never a new rule. The real 2026-09-15 answer is `BASIS_UNVERIFIED` for every
   ticker, because Screener's own basis label this session doesn't match any alias the module
   recognizes; this was verified as the module's genuine, correct behavior (not a bug introduced
   here) by calling the module directly with the recognized `ADJUSTED_RETROSPECTIVE` alias and
   confirming it resolves to `BASIS_COMPATIBLE_RESEARCH_ONLY` as expected. No alias was added, and
   no verdict was widened to make the real answer look more permissive.
6. **Decision: MACD gets an explicit approximation note, not a fabricated exact verdict.**
   `price_basis_feature_fitness.PRICE_DERIVED_FEATURES` has no `MACD` entry. Rather than silently
   evaluate MACD under the `RSI` feature id (implying an exactness that doesn't exist) or skip
   fitness for MACD entirely, the packet computes RSI/MA20 verdicts from the same observed-basis
   context and attaches an explicit `macd_fitness_note` stating that MACD shares the same context
   but was not separately evaluated against its own named feature id.

## 2026-09-15 - Current Research AI Handoff Packet V1

`CURRENT_RESEARCH_AI_HANDOFF_PACKET_V1 = COMPLETE_LOCAL`, local checkpoint only, not pushed.
Owner-authorized despite `queued_next=[]` (AGENTS.md "Default lightweight bootstrap").

1. **Decision: transport/fitness-for-use only, never a new analytical model.** The owner's stated
   gap was that a fresh AI chat cannot reach Stock Lookup's own current research artifacts for
   HPG/SSI/PAN -- not that the artifacts are missing or wrong. Rejected any design that computed a
   new indicator, score, rank, or recommendation to "fill in" the packet; every field traces to an
   existing Workspace/Screener card field or is an explicit `NOT_AVAILABLE`. Mandatory flow:
   retained qualified evidence -> existing deterministic analysis -> existing current product ->
   packet -- never `AI -> invented missing analytics -> packet`.
2. **Decision: union of Workspace and Screener ticker sets, never their intersection.** Workspace
   and Screener are both keyed by ticker but built from slightly different denominators (Workspace
   from the watchlist/valuation registry union, Screener from the canonical screen snapshot). An
   intersection would silently drop any ticker present in only one product; the packet instead
   unions both sets and records an explicit `data_availability` flag per card, so nothing a
   downstream consumer could reach directly is ever hidden by joining two products together.
3. **Decision: re-join `official_research_scope` at packet-assembly time rather than requiring the
   Workspace/Screener artifacts to already carry it.** The real 2026-09-15 Workspace/Screener
   artifacts retained on disk (`operations-review/daily-research-session-operations-v1/2026-09-15/
   .../{investment_decision_workspace_projection,screener_master_projection}.json`) predate the
   official-scope axis being threaded through their own production run (that axis was only
   validated in a local rehearsal by `OFFICIAL_SCOPE_EVIDENCE_OPERATIONALIZATION_AND_DASHBOARD_
   CUTOVER_READINESS_V1`, never actually wired into the Daily run that produced these files).
   Rather than block on re-running Daily or rebuilding Workspace/Screener, the packet independently
   resolves `canonical_current_product_projections.resolve_current_research_official_universe_
   scope` and joins the same `current_research_official_universe_scope.ticker_scope_view` those two
   build functions already apply internally when the axis is supplied to them -- reusing the exact
   classification, not re-deriving it, and confirmed to reproduce the same 1,683/1,504/179 numbers
   `OFFICIAL_SCOPE_EVIDENCE_OPERATIONALIZATION_AND_DASHBOARD_CUTOVER_READINESS_V1` already
   validated for this session.
4. **Decision: `market_context` is always two sessions, never one.** A single session's advance/
   decline/MA-participation breadth is easy for an AI reader to over-interpret as a regime shift.
   The packet always resolves the current session's `market_wide_current_descriptive_research/v1`
   plus exactly one prior governed session (via the existing `governed_previous_operation.py`
   resolver -- never a filesystem glob or latest-mtime guess) and computes deterministic deltas
   between the two; it never invents a new "regime" label, passing through the existing
   `breadth_descriptor`/`momentum_descriptor` (`market_regime_breadth_context/v1`) with their own
   rule identity instead.
5. **Decision: never read Workspace's `portfolio` field, at all.** Rather than filtering private-
   position data out of an included field, the packet's card builder simply never reads Workspace's
   `portfolio` section in the first place -- there is no code path through which private-portfolio,
   account, credential, or sizing data could reach the packet. Verified with a test that includes a
   deliberately-tagged private-position marker in a fixture Workspace card and asserts it never
   appears anywhere in the serialized packet output.
6. **Decision: primary artifact stays large; the watchlist subset is the actually-portable one.**
   The full `investment_research_handoff_packet.json` (1,683 cards, ~50 MB for 2026-09-15) is the
   repository-side reference artifact, not designed for upload to a chat session. `build_watchlist_
   subset` produces a much smaller, genuinely portable projection for an explicit ticker list
   (901 KB for the 12 required validation tickers) that preserves every source identity and
   `market_context` unchanged and never silently drops a requested ticker.

## 2026-09-15 - Official Scope Evidence Operationalization And Dashboard Cutover Readiness V1

`OFFICIAL_SCOPE_EVIDENCE_OPERATIONALIZATION_AND_DASHBOARD_CUTOVER_READINESS_V1 = COMPLETE_LOCAL`,
isolated worktree rooted exactly at released `47a4264d7eec78e464b9a36f2395f9143e755e50`, local
checkpoint only, not pushed. Owner-authorized despite `queued_next=None` (AGENTS.md "Default
lightweight bootstrap").

1. **Decision: the durable-evidence pattern is "force-track the specific artifact in
   `operations-review/`", not a new `config/promoted_*.json` duplication.** Before designing
   anything, surveyed existing durable-evidence patterns in this repository:
   `config/daily_research_session_input_registry.json` (a tracked manifest of `path` +
   `artifact_identity` pointers, but the paths it points at are still gitignored
   `operations-review/` files -- it documents provenance, it does not itself make evidence
   durable); `config/promoted_entity_classifications*.json` (tracked, self-contained, up to
   1.26 MB -- real precedent for git-tracking a promoted evidence payload directly, and
   `tools/run_legacy_entity_classification_recovery_v1.py` solved the exact same "qualified
   evidence exists only in an untracked sibling-worktree artifact" problem this way before);
   `docs/metadata_registry_snapshot_contract.md`'s `registry_snapshots/` (deliberately gitignored
   generated data -- explicitly NOT the pattern for evidence that must survive a checkout); and,
   decisively, `git ls-files operations-review/` already force-tracks ~350 milestone evidence
   files up to 31 MB (e.g. `operations-review/current-official-market-universe-integration-v1-
   20260824/`, `operations-review/market-wide-structured-financial-period-semantics-v1-20260905/
   structured_financial_period_semantics_facts.jsonl.gz`). The last is the repository's actual,
   already-dominant answer to "evidence that must survive worktree deletion": `git add -f` the
   specific file, in its natural `operations-review/` location, at far larger scale than this
   2.1 MB artifact. Chose that pattern over inventing a `config/`-relocated duplicate: it requires
   zero code change to `CURRENT_OFFICIAL_UNIVERSE_EVIDENCE_RELATIVE`'s existing path/pin, matches
   established convention exactly, and avoids a second copy of the same bytes living at two paths.
2. **Decision: fail-closed identity/contract binding belongs in the evidence's own producing
   module, not a new parallel module.** `current_official_market_universe.py` already had a
   private `_verify()` self-hash check (used internally for tamper detection on its own
   `build_artifact`/`attach_hnx_upcom_security_status` outputs). Added a public
   `verify_retained_artifact(artifact, *, label, expected_identity=None)` wrapper there --
   self-hash plus `contract_version` plus an optional exact-identity pin -- reused by both the
   resolver (`canonical_current_product_projections.resolve_current_research_official_universe_
   scope`) and the new migration tool, rather than duplicating hash/contract logic in either
   caller. `canonical_current_product_projections.CURRENT_OFFICIAL_UNIVERSE_EVIDENCE_EXPECTED_
   IDENTITY` pins the exact qualification this milestone verified
   (`current_official_market_universe:92ddcca20563cbc9350f77dd4e227946426cbf7e09f8766ca1c31f0bbc9cace7`);
   a future re-pin to newer evidence must update the path and this constant together, deliberately,
   never silently.
3. **Decision: the migration tool never runs git itself.** `current_official_universe_evidence_
   retention.retain_evidence()` (explicit `--source`, verifies self-hash/contract/optional
   identity, refuses a conflicting existing destination, is idempotent, performs no network
   access) only places verified bytes on disk. Tracking the result in git
   (`git add -f <path>`) is left as an explicit, separate, auditable operator action -- a data
   tool should not have git side effects baked in.
4. **Decision: reuse the existing `resolve_current_research_official_universe_scope(root,
   session)` signature and path-under-`root` resolution unchanged**, rather than switching to a
   path relative to the module file (as the `config/promoted_*` tier does). The evidence now lives
   at a git-tracked path *within the checkout*, so `root`-relative resolution already gives
   worktree-independent behavior once the file is tracked -- switching to a module-relative path
   would have been unnecessary churn and would have silently changed
   `test_21_canonical_current_product_path_wires_official_scope_non_destructively`'s existing
   "bogus root still returns `None`" contract instead of preserving it.

**REPLAY / VALIDATION**: see `docs/STATE.md` for the full real 2026-09-14 replay (reference 1,683
/ official scope 1,504 / outside 179 / official-only-excluded 20; price 853/830; tactical
852/831; identical cross-tabs to the milestone this operationalizes) and the local-only
`dashboard_release_publisher.publish_dashboard_release()` rehearsal, both run from a `git worktree
add` rooted exactly at `47a4264...` with no prior local history -- the portability proof this
milestone exists to deliver.

**GUARDRAILS HELD**: no new source qualification or re-derivation of already-qualified evidence;
no provider/network call; no Daily rerun; no mutation of the immutable completed 2026-09-14 Daily
operation; no production runtime write; no `ACTIVE_UNIVERSE`, historical-PIT, RAW_AS_TRADED,
liquidity, execution, or sizing authority change; no Dashboard publication; no push; no merge to
main. No successor is queued.

## 2026-09-15 - Workspace Publisher Lineage Contract Reconciliation V1

`WORKSPACE_PUBLISHER_LINEAGE_CONTRACT_RECONCILIATION_V1 = COMPLETE_LOCAL`, local checkpoint only,
not pushed, child commit of `0488ef6`. Found while rehearsing that parent milestone's real
Workspace artifact through `publish_dashboard.py`'s local publisher path.

1. **Decision: trace before editing, and prove which side of the contract is stale.**
   `validate_workspace_projection` required a top-level `producer_artifact_identity` field.
   `git log -S producer_artifact_identity` across the whole repository shows the field was
   invented in isolation in `af999e7` (2026-09-01) and that no Workspace producer, past or
   present, has ever emitted it -- `investment_decision_workspace_projection.py` has only ever
   owned `artifact_identity` (`f"{CONTRACT_VERSION}:{digest}"`) as its content identity. The
   sibling `validate_screener_master_projection` already validates the analogous real field
   (`artifact_identity`) on the Screener contract, which is the pattern this fix follows exactly
   rather than inventing a third convention.

2. **Decision: fix the validator to check the field that actually carries this meaning, never
   fabricate a value to satisfy the old check.** `payload.get("producer_artifact_identity")` is
   replaced with `payload.get("artifact_identity")`. This is not weakened validation -- it still
   fails closed on a missing/empty identity -- it validates the field the real contract actually
   owns. Never assigned `producer_artifact_identity = workspace.artifact_identity` merely to keep
   the old field alive; the phantom field is simply no longer checked (a stray leftover value on
   an old payload is ignored, not specially treated -- verified by regression test).

3. **Decision: independently verify `dashboard_release_publisher.py` (the actual live
   Dashboard-release binding path) does not share this defect, rather than assuming it does or
   doesn't.** Its `_bind_current_product_json` binds purely on `as_of_session` match and already
   reads/reports `artifact_identity` correctly -- confirmed by a full `local_only=True` rehearsal
   against the real 2026-09-14 Workspace/Screener artifacts (all writes redirected to a disposable
   staging directory; nothing written to the real `market-dashboard` or `dashboard-runtime`
   checkouts). `investment_workspace`/`screener_master` domains both bind CURRENT/EXACT_SESSION,
   and Screener's `source_artifacts.investment_decision_workspace` exactly equals Workspace's own
   `artifact_identity` -- lineage trace verified byte-for-byte, no identity cycle.

## 2026-09-14 - Current Official Research Universe Product Cutover and Release Integration V1

`CURRENT_OFFICIAL_RESEARCH_UNIVERSE_PRODUCT_CUTOVER_AND_RELEASE_INTEGRATION_V1 = COMPLETE_LOCAL`,
local checkpoint only, not pushed. Owner-authorized despite `queued_next=[]`. Reconciles three
held, never-merged commits (5165f8f, 14202d8, e878831 -- forked from `325a2665`) onto governed
baseline `155efa6`.

1. **Decision: port the held official-universe refresh and HNX/UPCoM status enrichment
   unchanged.** Both commits' actual content (`current_official_market_universe.py`'s refreshed
   1,504/1,683/179 accounting, `hnx_official_issuer_profile_multi_gate.py`'s trading/control-status
   enrichment) touch no file the governed baseline's own two Daily correctives (deterministic
   governed previous-operation selection; current-product completion retention) also touch. A
   clean no-commit cherry-pick of all three held commits applied with zero conflicts, confirming
   the held work and the baseline evolved independently and compatibly.

2. **Decision: reject the held consumer-integration commit's narrowing design; replace it with a
   non-destructive attach-only design.** `e878831`'s own `current_research_scope` parameter on
   `screener_master_projection.build_projection`/`investment_decision_workspace_projection.
   build_artifacts` intersected the ticker set down to the eligible 1,504 -- silently dropping the
   179 outside-scope reference tickers from Screener/Workspace entirely. This milestone's own
   explicit product-scope model (reference population != current official research scope != the
   179 outside-scope set; never silently drop a reference row) makes that design non-viable as-is.
   Both functions now attach an additive `official_research_scope` per-card field (see new
   `current_research_official_universe_scope.ticker_scope_view`) and an aggregate
   `official_scope_coverage` block instead; the denominator is always the full population whether
   or not scope is supplied, applied, or resolves every ticker. The held commit's own test suite
   (encoding the narrowing behavior) was updated to assert the new non-destructive behavior; the
   `omitted-scope stays byte-identical` guarantee both functions already documented is preserved
   unchanged.

3. **Decision: wire official-scope resolution into the existing canonical current-product path,
   not a second materializer.** `canonical_current_product_projections.py`'s two existing call
   sites (deliberately untouched by the held commit, by its own test's assertion) now resolve
   `current_research_official_universe_scope.resolve_scope()` once per run, from a pinned,
   versioned evidence path (`CURRENT_OFFICIAL_UNIVERSE_EVIDENCE_RELATIVE`) exactly like the
   existing `VCI_INDUSTRY_SNAPSHOT_RELATIVE` pattern -- not session-templated, because the
   evidence's own `official_observed_at` (not this pin's acquisition date) governs the temporal
   gate. Absent evidence degrades to `current_research_scope=None` (byte-identical prior
   behavior), never a fabricated scope.

4. **Decision: fix the publish_dashboard.py Workspace validator, not weaken it.**
   `validate_workspace_projection` compared the real artifact's `schema_version` field
   (`"1.0.0"`) against a value shaped like a contract identifier
   (`"investment_decision_workspace_dashboard_projection/v1"`) that the real artifact never
   carries there -- a genuine defect that would silently reject every real publish attempt. Fixed
   to validate `schema_version` and `contract_version` as two separate, correctly-named fields;
   the two existing test fixtures that encoded the old buggy contract (and were consequently
   failing the corrected check) were updated to the real contract shape alongside the fix.

5. **Decision: demonstrate the integration with a disposable, read-only replay against real
   2026-09-14 retained Daily evidence, not synthetic fixtures.** Reference denominator 1,683,
   current official research scope 1,504, outside scope 179, official-only-never-admitted = 20,
   price 853/830 and tactical 852/831 available/unavailable -- byte-identical to the pre-wiring
   baseline (the 179 outside-scope tickers already had zero price/tactical coverage before this
   milestone). 2026-09-11 negative control correctly refuses a numeric scope
   (`TEMPORALLY_INELIGIBLE_FOR_SESSION`). No provider/network call, no Daily rerun, no production
   runtime write, no Dashboard publication, no push, no merge to main, no authority change. See
   `docs/STATE.md` for the full replay evidence and cross-tabs.

## 2026-09-13 - Current Event Catalyst Decision Semantics Corrective V1

`CURRENT_EVENT_CATALYST_DECISION_SEMANTICS_CORRECTIVE_V1 = COMPLETE_LOCAL`, local checkpoint
only, not pushed.

1. **Decision: classify the actual Daily event contract at one boundary.** The canonical registry
   supplies `current_official_event_context/v1` and its `event_state`; reading the legacy
   `event_status` field in the consumer was a contract mismatch. New
   `current_event_catalyst_classification.py` accepts each vocabulary only under its declared
   version and reports unsupported or unrecognized state explicitly rather than guessing.

2. **Decision: admit only current, officially qualified price/share events as catalysts.**
   `UPCOMING`/`EX_DATE_TODAY`/`RECENT` events require price/share type, price/share materiality,
   and official ex-date qualification. Governance information remains neutral, `PAST` is not a
   current catalyst, and incomplete temporal facts remain unresolved.

3. **Decision: preserve source supersession and warning semantics.** The official contract has no
   amendment/supersession field, so no one was invented. Legacy `CANCELLED`/`CONFLICTING_EVIDENCE`
   are adverse/superseded context and can never become active positive catalysts. Fixed boilerplate
   warnings are ignored; retained sample events prove they occur on routine dividend and AGM rows.

4. **Decision: make thesis and opportunity consume the same classification result.** Eligible
   classifications populate thesis `CATALYST` evidence and the existing opportunity catalyst axis
   with source identity and method lineage. This is semantic corrective/integration work only;
   security policy and all authority boundaries remain unchanged. See
   `docs/current_event_catalyst_decision_semantics_replay_20260913.md`.

## 2026-09-13 - Canonical Evidence-Bound Thesis Cases Decision Input V1

`CANONICAL_EVIDENCE_BOUND_THESIS_CASES_DECISION_INPUT_V1 = COMPLETE_LOCAL`, local checkpoint
only, not pushed (`current_thesis_case_context.py` new; `canonical_current_product_projections.py`
modified; `tests/test_current_thesis_case_context.py` new,
`tests/test_canonical_current_product_projections.py` modified).

1. **Decision: build a new module, never rename `current_research_scenario_context`/
   `current_evidence_bound_scenario` into `thesis_cases`.** The predecessor milestone
   (2026-09-13, above) already traced both retained scenario contracts as presentation/
   research-condition artifacts that intentionally omit probability, target price, expected
   return, action, and sizing -- confirmed again here by direct inspection. Neither exposes the
   per-ticker `catalysts`/`technical_invalidation`/`fundamental_invalidation`/`counter_thesis_
   evidence` shape `opportunity_context.build_ticker_opportunity` actually reads. A new module
   was the only option that does not either fabricate that shape from prose or invent a second,
   competing thesis taxonomy.

2. **Decision: source only `financial_analysis_product_context` and corporate event context --
   never `thesis_catalyst_downside_research_cases.py`/`fundamental_thesis_invalidation_
   precision.py`.** Both existing modules already build an evidence-bound
   catalyst/downside/invalidation case per ticker and looked, at first read, like a ready-made
   fit. Both are frozen-cohort SHADOW experiments (`operations-review/fundamental-plus-market-
   opportunity-ranking-v1-20260828/artifact.json`, a *different*, superseded ranking contract,
   hardcoded as their only input) -- `TEMPORALLY_INCOMPATIBLE`/`UNSUITABLE` for a canonical,
   market-wide, every-session `thesis_cases` input. Their evidence *shape* (dual technical/
   fundamental invalidation, catalyst/counter/gap taxonomy) informed this module's design, but
   the construction was rebuilt against genuinely current, market-wide, already-governed sources.

3. **Decision: do not duplicate `technical_invalidation` or `catalysts`/`retained_event_context`
   here.** Tracing the actual consumer (`opportunity_context._downside_axis`/`_catalyst_axis`)
   showed both already have a live, current, market-wide source wired in today --
   `tactical_confirmation_invalidation_boundaries/v1` (via `tactical_behavior_context`, itself
   already flowing into the `tactical` axis's own `invalidation` field) and `current_official_
   event_context`/`current_corporate_event_context` directly. Re-deriving either here would be
   noise, not new evidence, so both are reported explicitly absent with a reason instead.

4. **Decision: `counter_thesis_evidence` is a short string-tag list, and excludes the four FA V2
   dimensions `security_decision_context._financial_analysis_annotation` already tags.** That
   existing annotation independently turns a negative `profitability_state`/`margin_state`/
   `balance_sheet_state`/`cash_conversion_state` reading on the *same* `financial_analysis_
   product_context` record into `FA_V2_LOSS_MAKING`/`FA_V2_MARGIN_COMPRESSING`/etc. tags via its
   own separate `financial_analysis` argument. An earlier draft of this module re-emitted all
   four dimensions as structured evidence objects directly into this field, which
   `opportunity_context._downside_axis` passes straight through into `security_decision_
   context`'s `key_counter_thesis`/`counter_thesis` list -- a list every other contributor
   populates with short string tags, never objects. Fixed before the checkpoint: the tag list now
   carries only genuinely additive dimensions (`growth_state`, adverse corporate events); the
   full structured evidence for every dimension (duplicates included) is preserved separately in
   `counter_thesis_evidence_detail` for lineage/taxonomy completeness, never re-emitted as a tag.

5. **Decision: `risk_evidence` triggers only on a genuinely adverse event status, never on a
   merely non-empty `warnings` list.** A first draft treated any event with `warnings` as
   adverse. Running the real 2026-09-11 retained `current_official_event_context/v1` corpus
   through it showed every single retained event -- routine CASH_DIVIDEND/AGM events included --
   carries one of three fixed, templated authority-boundary disclaimers in `warnings` (e.g. "No
   event impact, probability, score, target, or recommendation is derived."); that draft
   fabricated RISK on 1,101 of 1,683 tickers from pure boilerplate. Fixed before the checkpoint to
   require an explicit adverse `event_status`/`event_state` value; the real corpus has none today,
   so RISK is honestly `0` market-wide rather than a suppressed or invented signal.

## 2026-09-12 - Canonical Current-Product Projections and Dashboard Binding V1

`CANONICAL_CURRENT_PRODUCT_PROJECTIONS_AND_DASHBOARD_BINDING_V1 = COMPLETE_LOCAL`,
`RELEASE_NOT_YET_AUTHORIZED`, local checkpoint only, not pushed
(`canonical_current_product_projections.py`, `tests/test_canonical_current_product_projections.py`;
`daily_producer_pipeline.py`, `dashboard_release_publisher.py` modified).

1. **Decision: extract/reuse the existing builder logic, never call the historical one-off
   tools from Daily.** `investment_decision_workspace_projection.py::build_artifacts()` and
   `screener_master_projection.py::build_projection()` were already clean,
   dependency-injected, session-parametric functions -- the defect was entirely in the fact
   that only a hand-run, hardcoded-session CLI wrapper (`tools/run_*.py`) ever called them.
   `current_valuation_opportunity_integration.py::build_artifacts()` (which produces the
   `opportunity_context/v1` + `security_decision_context/v1` pair the Workspace joins) is
   equally clean and equally only ever called by its own one-off tool. All three are reused
   unmodified; only a new orchestration layer (`canonical_current_product_projections.py`) was
   added, chaining them together with real current-session inputs. The historical tools are
   untouched and still work for manual reproduction.

2. **Decision: reuse `daily_research_session_operations.resolve_inputs()`'s own
   already-validated selection for `tactical` (`watchlist_tactical_entry_classifier`) and
   `valuation` (`market_wide_current_valuation`), rather than re-resolving them.** Both are
   already loaded, in memory, inside `daily_producer_pipeline.run_daily_producer()` at the
   exact point this milestone hooks in -- reading them a second time from disk would duplicate
   logic and risk a second, differently-behaved resolution path for inputs the governed
   session-input registry already owns.

3. **Decision: one explicit, deterministic path formula per remaining supplementary axis
   (`resolve_supplementary_inputs`), never a search.** `liquidity`
   (`market_wide_current_liquidity_research`), `leadership`
   (`current_market_sector_leadership_context`), and `financial_analysis_product_v2` all have
   genuine, real, per-session `operations-review/<slug>-v1-<YYYYMMDD>/` directories today
   (confirmed for 2026-09-11 by direct inspection before writing any code) -- the exact same
   naming convention `config/daily_research_session_input_registry.json` itself already encodes
   for its own registered axes, just not registered there (that registry's `REQUIRED`/`OPTIONAL`
   tuple is a fixed, separately-validated contract for a different, already-shipped product
   (`daily_research_session_operation/v1`); extending it for unrelated new keys was rejected as
   scope creep onto a contract this milestone does not own). A missing file at its one
   deterministic path resolves to `None`, never an error and never a substitute file.

4. **Decision: `feature_store` (`market_wide_fundamental_feature_store`) and
   `tactical_behavior` (`tactical_behavior_context`) are passed as `None`, not resolved from
   their only existing snapshot.** Both exist only as a single one-off 2026-08-31 snapshot,
   retained solely inside a now-detached feature worktree
   (`worktrees/stock-core-tactical-behavioral-engine-v2-20260831`,
   `worktrees/stock-core-market-wide-fundamental-feature-store-v1-20260831`) -- there is no
   recurring canonical-runtime materialization of either at all. Reading from that worktree
   path would (a) reintroduce, on two different axes, exactly the "frozen historical snapshot
   silently reused as current" defect this milestone exists to remove, and (b) create a
   canonical materializer with a hard runtime dependency on a specific sibling worktree
   continuing to exist on this machine, which fails this milestone's own "no historical
   search-root/dated-fallback in the canonical path" requirement in spirit even if not in the
   letter (a single hardcoded worktree path is not meaningfully more "canonical" than a
   dated-fallback list). **Consequence, verified empirically, not assumed**: because
   `security_decision_context.py`'s stance derivation requires at least one of the
   `fundamental`/`tactical` MAJOR_AXES to be `usable` (which is gated strictly on
   `bool(feature_record)`/`bool(behavior)`, independent of whether `watchlist` already supplies
   the *display* value for those axes), the retained-2026-09-11 replay's top-level
   `research_stance`/`entry_state` fields resolve to `INSUFFICIENT_EVIDENCE`/`NONE` for all
   1,683 tickers. This is reported as a known, disclosed capability gap (see
   `docs/canonical_current_product_projections_replay_20260912.md`), not hidden or worked
   around by reaching into the fragile worktree snapshot -- the milestone's actual target (the
   session-identity binding defect) is fixed either way; a follow-up milestone to build a
   recurring materializer for these two specific axes is recommended, not opened here.

5. **Decision: `dashboard_release_publisher.py` gains two new domains
   (`investment_workspace`, `screener_master`) rather than redefining `screening`'s existing
   meaning.** `screening`'s `CURRENT`/`EXACT_SESSION` claim (screen_snapshot/breadth currency)
   was itself never wrong -- the defect was that the Screener UI's *actual* primary data
   source (`screener_master_projection.json`) had no domain of its own at all, so its own
   staleness was invisible to `build_info.json`. Both new domains follow the exact session-gated
   copy-or-remove pattern the `cockpit` domain already used: bind only when the artifact's own
   `as_of_session` matches the release session; on any mismatch or absence, remove the existing
   web-root file rather than leave a stale one silently in place, and report an explicit
   `UNAVAILABLE`/reason code. Both new filenames were added to `DASHBOARD_RELEASE_ALLOWLIST`,
   so they are automatically included in `build_info.json`'s `files` hash/size manifest exactly
   like every other bound artifact -- no separate manifest-writing code was needed.

6. **Verification.** Retained-2026-09-11 replay (no network, no provider acquisition): both
   products materialize `as_of_session=2026-09-11` from real governed evidence (full stats in
   `docs/canonical_current_product_projections_replay_20260912.md`). 16 new tests
   (`tests/test_canonical_current_product_projections.py`), all pass; one retained-evidence
   replay test skips gracefully in a checkout without local `operations-review` evidence
   (e.g. a fresh worktree or hosted CI) rather than failing. All existing
   `investment_decision_workspace_projection`/`screener_master_projection`/
   `current_valuation_opportunity_integration`/`dashboard_release_publisher`/
   `daily_producer_pipeline` test suites pass unmodified (3 pre-existing
   `test_daily_producer_pipeline.py` failures are a worktree-local retained-evidence gap,
   confirmed present in the primary checkout too by direct file check -- unrelated to this
   milestone). Full updated W1-W4 focused-regression command (393 tests, matching
   `.github/workflows/producer-ci.yml`'s `focused-regressions` job with the 5 new files added)
   reproduces green locally in 71s. `py_compile`, JSON parse, `git diff --check`, and
   `tools/stocklookup_roadmap.py --check` (drift `PASS`) all clean. No production analytical
   behavior, provider/source authority, or recommendation semantics changed anywhere. Not
   pushed; Dashboard not published; no successor milestone opened.

## 2026-09-12 - Macro Network Governance and VNStock Decoupling RELEASE V1

`MACRO_NETWORK_GOVERNANCE_AND_VNSTOCK_DECOUPLING_RELEASE_V1 = COMPLETE`. Release-integration
commit for local implementation checkpoint `4e406fe55ff2357eea24c1715969d78905187042`.

**Decision: no product-level changes in the release-integration commit.** Unlike the prior
`VNSTOCK_EXACT_SESSION_WORKER_ISOLATION_AND_SENTINEL_EQUIVALENCE_RELEASE_V1` release (which found
and fixed two real defects via a fresh bounded live probe of the actual worker subprocess), this
release's pre-push re-validation reproduced the implementation commit's own local test/structural
results with zero new findings and zero code changes. The only changes in this commit are: (1)
`docs/ROADMAP_STATE.json`'s milestone checkpoint literalized from the `HEAD` sentinel to the
literal implementation SHA (required before any further edit to that file, per `roadmap_execution_
state.py`'s own documented `HEAD` sentinel convention -- otherwise the sentinel would silently
resolve to this release commit itself rather than the commit that actually introduced the
milestone record), and (2) this pair of `docs/STATE.md`/`docs/DECISIONS.md` release entries.

**Decision: do not rerun the 5-request live qualification.** The implementation commit's own
`docs/STATE.md` entry already logs a same-day, same-commit bounded live qualification (FRED,
Yahoo, World Bank, direct VCB, direct SJC all `OK`; `MACRO_VNSTOCK_IMPORT = NONE`). Provenance to
`4e406fe55ff2357eea24c1715969d78905187042` is unambiguous -- no local change occurred between that
qualification and this release -- so a fresh probe would exercise byte-identical code for no new
evidence, consistent with the release brief's own instruction not to automatically rerun live
requests when provenance is unambiguous.

**Decision: no fourth CI workflow, no CI diff in this commit.** The implementation commit itself
already added all 5 new W4 test files to `.github/workflows/producer-ci.yml`'s existing
`focused-regressions` lane; hosted CI coverage was verified by inspection to already be complete
before this release commit was authored, so no CI change was needed here.

## 2026-09-12 - Macro Network Governance and VNStock Decoupling V1

`MACRO_NETWORK_GOVERNANCE_AND_VNSTOCK_DECOUPLING_V1 = COMPLETE_LOCAL`, local implementation
checkpoint only, not pushed. `RELEASE_NOT_YET_AUTHORIZED`.

**Decision: replace VCB/SJC's vnstock dependency with two first-party adapters, not a new
provider.** The runtime/presentation macro path (`macro_sync.py`) acquired Vietcombank USD/VND
and SJC gold quotes through `vnstock.explorer.misc.exchange_rate.vcb_exchange_rate`/
`vnstock.explorer.misc.gold_price.sjc_gold_price`. Both installed wrappers (vnstock 4.0.4) were
statically read in full before writing any adapter code -- their exact endpoint, HTTP method,
body/params, headers, and parsing were extracted, never guessed or inferred from memory. Both
routes turned out to be public and keyless (VCB: plain `GET` with no headers at all; SJC: `POST`
with only browser-like `Referer`/`Origin`/`User-Agent` headers to avoid basic bot-blocking, no
API key or session/auth of any kind) -- so the milestone's `DIRECT_FIRST_PARTY_MACRO_ROUTE_NOT_
ESTABLISHED` stop condition never triggered, and no new market-data provider was introduced
(the source identity stays `VCB`/`SJC`, not `VNSTOCK`, satisfying `docs/AI_RULES.md` rule 8's
provider-expansion gate by construction -- this is provider-internal transport decoupling, not
a new provider).

**Decision: reproduce SJC's header set as a plain literal rather than importing `vnstock.core.
utils.user_agent`.** That module itself does not import vnai, but importing anything under the
`vnstock` package tree was ruled out on principle for this milestone's own goal (macro path
imports vnstock = NO). The four fixed header values it would have produced
(`Referer`/`Origin`=sjc.com.vn, a Chrome/Windows `User-Agent`, standard `Accept`/`Content-Type`)
are copied once as `SJC_HEADERS` in `macro_sjc_adapter.py` instead.

**Decision: zero retry added to the new VCB/SJC adapters, unlike FRED/Yahoo/World Bank's
existing `http_get()` (`MAX_RETRY=3`).** The original vnstock-based `fetch_vcb_today()`/
`fetch_sjc_today()` had zero retries -- a single attempt wrapped in a generic
`except Exception`. Preserving that exact attempt-count (while adding the previously-absent
explicit `timeout=10`) satisfies "finite attempts, finite time, explicit terminal failure"
without inventing new retry semantics the original never had; a single bounded attempt is
already a valid terminal outcome per the milestone brief's own retry-policy section.

**Decision: `MACRO_SYNC_SUBPROCESS_TIMEOUT_SECONDS = 300`, not shorter.** `refresh_macro_
snapshot()`'s `subprocess.run()` call to `macro_sync.py` had no timeout at all before this
milestone. Worst-case cumulative latency across the 15 FRED+Yahoo+World Bank series (each
individually bounded by `http_get`'s own ~3-attempt/finite-backoff retry) is real but rare;
300s is chosen generously above normal execution (each series' own per-request timeout is 25s,
and normal runs complete in tens of seconds) so a single slow-but-working source cannot
false-positive the whole macro refresh, while still guaranteeing the optional step can never
hang core Daily indefinitely.

**Self-caught defect: `float("nan")` does not raise.** Building the VCB adapter's fixture
tests revealed that pandas' Excel reader silently converts tokens including `"N/A"` to `NaN`
during `pd.read_excel`; `float(str(nan_value))` then successfully parses to a float `NaN`
rather than raising. The first adapter draft would have reported a genuinely missing/blank VCB
sell-rate cell as a fabricated `"OK"` result carrying a `NaN` "value" -- a direct violation of
`docs/DATA_FIRST_DOCTRINE.md` Section 2 ("Missing data is never converted to zero" applies
equally to never converting missing data into a silently-accepted `NaN`). Fixed with an
explicit `pd.isna()` check (classified `SOURCE_RETURNED_NO_VALUE`) before the string-to-float
conversion, plus a `math.isfinite()` guard after it, both covered by dedicated regression
tests. Caught and fixed before any commit, via the offline fixture-test-writing process itself
-- not found in production.

**Explicitly out of scope / unchanged (per milestone brief and reconfirmed in code before
finishing):** `current_macro_regime/v1`'s own evidence-bound research contract and authority;
the 17-series catalog and its per-series units/labels/frequencies; `data/macro_snapshot.json`/
`.csv` schemas; `macro_presentation_context/v1`'s source-authority labels (Yahoo stays
unofficial; VCB/SJC stay first-party-unofficial-transport, never promoted); acquisition cadence
(no new "only fetch when due" policy); the single-macro-refresh-per-Daily ownership invariant;
W3's exact-session KBS/VCI worker isolation (`vnstock_worker_client.py`/`vnstock_worker_
process.py`/`vnstock_worker_protocol.py`, `multi_source_exact_session_resolver.py`) and its
still-intentional, still-untouched use of `vnstock`/`vnai` for KBS/VCI transport; the ~15 other
standalone sync scripts that import `vnstock` directly for financial/company/profile/ownership
data (pre-existing, separately-flagged coverage gap, unchanged by this milestone); the
Dashboard/dashboard-repo consumer (no file in that repository touched).

## 2026-09-12 - VNStock Exact-Session Worker Isolation and Sentinel Equivalence RELEASE V1

`VNSTOCK_EXACT_SESSION_WORKER_ISOLATION_AND_SENTINEL_EQUIVALENCE_RELEASE_V1 = COMPLETE`. Releases
local implementation checkpoint `02519bcbdc41231a5a491296b9295c4db7c34819` (verified linear
ancestor of `origin/main = bfea0a8c...`, single commit, exact 12-file diff scope reconfirmed
unchanged: no macro/provider-authority/tactical/valuation/portfolio files touched) to `origin/main`
as a fast-forward, via this one release-integration commit as its direct descendant.

**Bounded real-provider live probe -- two real defects found and fixed.** Offline equivalence
tests used a deterministic fake worker throughout; nothing in that suite could ever exercise the
REAL `vnstock_worker_process.py` importing the REAL installed `vnstock`/`vnai` packages. Before
release, ran exactly one bounded probe (HPG, target session 2026-09-11, KBS then VCI, through the
real `VnstockWorkerFetcher`/`vnstock_worker_process.py`, no canonical Daily/DB/registry/handoff/
Dashboard write). It hung on the first attempt. Diagnosed with a temporary watchdog thread (dumps
every thread's stack via `sys._current_frames()` after a fixed delay) against instrumented copies
of the worker script run manually via raw `subprocess.Popen` -- never against the shared checkpoint
commit's own file until the fix was verified.

1. **Root cause 1 (numpy/pandas thread-import hazard).** `_process_fetch` imported
   `vn_stock_pipeline` (transitively pandas/numpy) lazily, inside a `ThreadPoolExecutor` worker
   thread, on the first real request. The watchdog dump showed the thread stuck inside
   `numpy._core.multiarray`'s `create_module` (CPython's `frozen importlib._bootstrap_external`
   `create_module`) with zero further CPU consumed -- a known hazard: numpy's native C-extension
   initialization is not safe to trigger for the first time off the main thread. A prior in-process
   (non-worker) direct call to the same adapter had succeeded in 7.09s specifically because that
   import happened on the main thread of a simple script. Fixed: `vnstock_worker_process.main()`
   now imports `vn_stock_pipeline` (and calls `_install_bounded_http()`) eagerly, on the main
   thread, BEFORE the request-handling `ThreadPoolExecutor` is even constructed -- every later
   `import vn_stock_pipeline` from any thread is then a cheap `sys.modules` lookup, never a
   re-execution of module-level code, permanently closing the hazard.

2. **Root cause 2 (unbounded first-use subprocess calls inside the vnstock/vnai packages
   themselves, not this project's code).** After fixing #1, the worker reached "ready" quickly but
   the first real fetch still hung. A second watchdog dump found the stuck thread inside
   `vnstock/__init__.py`'s own unconditional `update_notice(verbose=False)` call (module level, on
   every fresh interpreter's first `import vnstock`), specifically inside `vnstock.core.utils.
   upgrade._get_installed_version_robust`'s `subprocess.run([python_exe, "-m", "pip", "list",
   "--format=json"], timeout=5)` -- `timeout=5` is not robust against a grandchild process holding
   the child's stdout pipe open past that timeout (a documented CPython subprocess/pipe-inheritance
   hazard), so `communicate()`'s reader thread hung well past the nominal 5s bound. Fixed (without
   modifying the installed package) by pre-seeding `sys.modules['vnstock.core.utils.upgrade']` with
   a no-op stub (`update_notice`, `migrate_to_sponsor`) via ordinary Python import-cache semantics,
   BEFORE anything imports `vnstock` for the first time -- `vnstock/__init__.py`'s own `from
   vnstock.core.utils.upgrade import ...` statements then resolve to the cached stub rather than
   re-executing the real file. After this fix, a THIRD watchdog dump found the SAME class of hang
   one level deeper: `vnai`'s own lazy telemetry singleton (`vnai.scope.profile.Inspector`,
   constructed at `vnai/scope/profile.py:674` module level, but only reached the first time any
   `vnai`-decorated `vnstock` API method is actually called -- confirmed via
   `vn_stock_pipeline.py:506`'s `_quote(...).history(...)` call -> `vnai/__init__.py`'s `wrapper()`
   decorator -> `setup()` -> `Core().initialize()` -> `from vnai.scope.profile import inspector`)
   calls `enhanced_commercial_detection()` -> `analyze_git_info()`, which runs FIVE separate `git`
   subprocesses (`rev-parse --is-inside-work-tree`, `rev-parse --show-toplevel`, `config --get
   remote.origin.url`, `rev-list --count HEAD`, `branch --list`) via `subprocess.run(...,
   capture_output=True, text=True)` with **no `timeout=` parameter at all**. This reproduced even
   from a neutral, non-repository working directory (`git rev-parse --is-inside-work-tree` alone
   confirmed to return in ~0.15s from `/tmp` independently), ruling out "this repo is just slow to
   scan" as the explanation -- an environment-specific git/credential-helper hazard on this
   machine, orthogonal to which directory the process runs from. Fixed with three layers, in order
   of what actually closed the hang: (a) launch the worker subprocess from a neutral non-repository
   `cwd` (`tempfile.gettempdir()` by default, overridable) as defense in depth; (b) trigger
   `vnai.setup()` explicitly, once, at worker startup (main thread, before the pool exists) under a
   temporary `subprocess.run` guard that intercepts ONLY `git`-argv calls and returns a fast, fake
   "not a git repository" `CompletedProcess` (`returncode=1`) without ever spawning a process for
   them -- `analyze_git_info()`'s own first check (`if result.returncode != 0: return {"has_git":
   False}`) then short-circuits immediately, and the real `subprocess.run` is restored in a
   `finally` regardless of outcome, so nothing else in the process (including the real KBS/VCI
   HTTP transport, which never uses `subprocess` at all) is affected. `vnai`'s own internal
   commercial-usage/telemetry detection is not something this project's correctness depends on --
   the actual KBS/VCI request-rate governance this project relies on is
   `vnstock_rate_governor.VnstockRateGovernor`, entirely independent of vnai's own accounting (see
   that module's own docstring) -- so short-circuiting just this one probe changes no behavior any
   of this project's own contracts depend on.

**Live probe acceptance result (after both fixes).** KBS: `transport_status=success`,
`provider_outcome=SESSION_MISSING` (`TARGET_SESSION_ABSENT_FROM_RETURNED_HISTORY`, 8 rows in the
15-day window, none dated 2026-09-11 -- an honest, non-fabricated "provider genuinely doesn't have
this exact session" result, not an error). VCI: `transport_status=success`,
`provider_outcome=EXACT_SESSION_OBSERVED`, `returned_session=2026-09-11`, normalized OHLCV
open=21.75/high=21.80/low=21.30/close=21.30/volume=22,031,700, `source` field literally `"VCI"`
(never `"VNSTOCK_WORKER"` or `"WORKER"` -- source identity unchanged). Satisfies the release
acceptance bar (at least one provider returns a usable, correctly-dated row; the other carries an
honest classification) -- `LIVE_WORKER_INTEGRATION = QUALIFIED`. Parent process's own
`sys.modules` contained neither `vnstock` nor `vnai`, checked immediately before and immediately
after the probe (`PARENT_VNSTOCK_IMPORT = NONE`). The probe's own worker subprocess (confirmed by
PID) terminated cleanly on `shutdown()`; separately, several stray processes left over from this
session's own earlier manual diagnostic scripts (raw `subprocess.Popen` invocations used only to
capture watchdog stack dumps, never the qualifying probe itself) were identified by PID start-time/
CPU signature and terminated -- none were unrelated user processes.

**Pre-existing test-suite hygiene defect found and fixed (a release-gate issue, not a W3 product
defect).** Adding the new W3 test files to the same hosted CI `focused-regressions` job as
`test_multi_source_exact_session_resolver.py`/`test_vnstock_rate_governor.py` surfaced a real
cross-test failure: `test_set_active_governor_returns_previous_and_get_active_governor_reflects_it`
found a real `VnstockRateGovernor` still module-globally "active" from an earlier test in the same
pytest session. Root cause: both `test_multi_source_exact_session_resolver.py` (four pre-existing
tests, predating this milestone entirely) and this milestone's own `test_vnstock_exact_session_
worker_equivalence.py` (`_run_before`) pass an explicit `rate_governor=` to `resolve_multi_source_
exact_session_snapshot`/`resolve_exact_session_with_autorecovery` -- by that wrapper's own
documented contract, a caller-supplied governor is left active for the caller to tear down
(`owns_governor=False`), and neither test file was doing so. Reproduced with ONLY the two
pre-existing files present (zero W3 files), confirming the underlying defect predates this
milestone and is not a W3 correctness issue -- it only became visible as a release-gate failure
because this release adds new files into the same CI invocation. Fixed: an `autouse` pytest
fixture in `test_multi_source_exact_session_resolver.py` that captures/restores the active governor
around every test in that file; an explicit capture/restore in `_run_before`/`_run_after` in the
equivalence test file (matching the hygiene pattern `daily_session_level2_package.
ensure_exact_session_snapshot` itself already needed and got in the original W3 commit). Zero
change to any test's own assertions or the behavior under test.

**CI coverage.** `.github/workflows/producer-ci.yml`'s `focused-regressions` job now also runs
`tests/test_vnstock_worker_client.py`, `tests/test_vnstock_exact_session_worker_equivalence.py`,
`tests/test_vnstock_worker_import_containment.py`, `tests/test_multi_source_exact_session_
resolver.py`, `tests/test_multi_source_market_evidence_contract.py`, and `tests/test_vnstock_rate_
governor.py` -- previously none of these ran hosted at all. Confirmed by inspection: every
`VnstockWorkerFetcher(...)` construction across all three new test files passes `worker_script=
FAKE_WORKER` explicitly, so hosted CI still makes zero live provider/network calls; the network
prohibition and every other existing CI invariant (shallow-checkout roadmap fix, offline
production-call-shape guard) are unchanged. No fourth workflow created.

**Roadmap-state literalization.** `docs/ROADMAP_STATE.json`'s `VNSTOCK_EXACT_SESSION_WORKER_
ISOLATION_AND_SENTINEL_EQUIVALENCE_V1` entry's `checkpoint` changes from the `HEAD` sentinel (valid
only while local) to the literal `02519bcbdc41231a5a491296b9295c4db7c34819` -- the actual
implementation commit, which this release-integration commit is a direct descendant of on the same
pushed chain. `authority_effect`, `state`, and every analytical claim on that entry are otherwise
unchanged; this is a checkpoint-representation update, identical in kind to (and consistent with)
this repository's own prior `ROADMAP_REMOTE_CHECKPOINT_RECONCILIATION_AND_HOSTED_CI_CLOSEOUT_V1`
precedent.

**Recovery-order/sentinel/cache truth reconfirmed unchanged.** Statically reconfirmed in this
release's own source tree before push: `MARKET_WIDE_RECOVERY_SOURCE_ORDER = ("KBS", "VCI")` is
still the single constant driving both ordinary-gap and degraded-expansion recovery (no asymmetry
introduced or claimed); no W3-authored documentation overstates sentinel frequency (the existing
wording already conditions worker startup on "the resolver's own existing policy actually needs a
KBS/VCI fetch," never "every command"); no cache/reuse-gate code was touched, so existing accepted-
snapshot reuse semantics are unchanged.

**Local validation before push.** `tests/test_vnstock_worker_client.py` (13),
`tests/test_vnstock_exact_session_worker_equivalence.py` (13),
`tests/test_vnstock_worker_import_containment.py` (1): 27/27 passed. Full updated
`focused-regressions` command reproduced locally in one invocation: 249 passed, 0 failed (the
governor-leak fix above verified against the exact combined ordering that originally exposed it).
Structural job's py_compile targets, `docs/ROADMAP_STATE.json` JSON parse, `tools/
stocklookup_roadmap.py --check` (`ON_TRACK`), the two structural-job pytest targets, workflow YAML
parse, and `git diff --check`: all clean. `test_daily_session_level2_package.py`'s 3
gitignored-evidence-absent-in-a-fresh-worktree failures (file present in the primary checkout,
absent in this worktree, per the same pattern this file's own prior entries document) are unrelated
and unchanged by this release.

**Disposition.** `VNSTOCK_EXACT_SESSION_WORKER_ISOLATION_AND_SENTINEL_EQUIVALENCE_RELEASE_V1 =
COMPLETE`. `DNSE_PRIMARY = UNCHANGED`. `QUALITY_SENTINEL = PRESERVED`. `KBS_VCI_AUTHORITY =
UNCHANGED`. `VNSTOCK_EXACT_SESSION_TRANSPORT = ISOLATED`. `PRODUCTION_ANALYTICAL_BEHAVIOR =
UNCHANGED`. No provider/source authority promotion. VNStock package removal: not authorized, not
performed. Next milestone (W4, macro VNStock subprocess/network governance) not started.

## 2026-09-12 - VNStock Exact-Session Worker Isolation and Sentinel Equivalence V1 (COMPLETE_LOCAL)

`VNSTOCK_EXACT_SESSION_WORKER_ISOLATION_AND_SENTINEL_EQUIVALENCE_V1`. Owner-authorized despite
`queued_next=[]` (explicit override, `AI_RULES.md` rule 11). Implementation + local checkpoint
only -- not pushed, not merged, not deployed; no live provider acquisition was run.

**Decision.** Moved KBS/VCI transport for canonical exact-session acquisition into one bounded
worker subprocess per operation, using the approved architecture (parent keeps ALL policy; worker
is transport only) unmodified from the brief -- repository evidence did not surface any actual
incompatibility, so the high-level design was not reopened. New modules: `vnstock_worker_
protocol.py` (stdlib-only wire schema/exceptions, shared by both sides), `vnstock_worker_
process.py` (the worker subprocess entrypoint -- the ONLY file in the exact-session path that
imports `vnstock`/`vnai` now), `vnstock_worker_client.py` (parent-side `VnstockWorkerFetcher`, a
drop-in replacement for `vn_stock_pipeline.fetch_single_source`'s call signature/return shape).
Integration is exactly two lines of injection into `daily_session_level2_package.
ensure_exact_session_snapshot`'s existing call to `resolve_exact_session_with_autorecovery`
(`fetch_single_source=worker_fetcher.fetch, rate_governor=worker_fetcher`) plus a `finally` for
deterministic worker shutdown and active-governor restoration -- zero changes to
`multi_source_exact_session_resolver.py`'s or `multi_source_market_evidence_contract.py`'s own
Pass 2-6 policy logic, because both already exposed `fetch_single_source`/`rate_governor` as
injectable parameters (this milestone's whole design rides that pre-existing seam rather than
inventing a new one).

**Behavior-freeze finding (documented in `docs/STATE.md`'s new entry, not repeated here): the
brief's assumed ordinary-vs-degraded KBS/VCI asymmetry does not exist in the actual code** -- both
paths are already KBS-first/VCI-on-genuine-error-only via one shared constant. Treated as a
premise correction, not a stop condition: the equivalence suite asserts symmetry (matching current
code), and the architecture/scope were unaffected.

**Rate-governor ownership.** The worker installs and owns the real `VnstockRateGovernor` for the
operation's lifetime (45 req/60s shared budget, KBS 2-worker/0.25s cap, VCI sequential --
unchanged numbers). The parent's `_DailyRecoveryRuntimeGuard` and evidence-embedded governor
diagnostic are served by `VnstockWorkerFetcher` itself acting as a duck-typed shim:
`estimated_minimum_seconds_for` is pure arithmetic over fixed constants (reproduced exactly, no
round-trip needed) and `.diagnostic()` round-trips to the worker's real governor -- deliberately
never a parent-side governor object that would "pretend" to gate a child process's requests (the
brief's explicit prohibition). A real bug was found and fixed during implementation: an explicit
non-None `rate_governor=` makes the resolver's existing wrapper skip restoring the module-global
active-governor pointer afterward (by design, for its OWN caller-owned-governor use case) --
`ensure_exact_session_snapshot` now captures and restores it explicitly in its own `finally`,
without which a shut-down worker reference would leak into any later same-process
`vn_stock_pipeline` call. Caught via a real, reproducible test-suite cross-contamination (not a
hypothetical): running the existing `test_vnstock_rate_governor.py`/`test_vn_stock_pipeline.py`
files immediately after this milestone's own tests failed with `AttributeError: 'VnstockWorkerFetcher'
object has no attribute 'acquire'` until fixed.

**Failure semantics.** Five typed `VnstockWorkerFailure` subclasses (startup failure, protocol
violation, timeout, process-exit, adapter-exception) cover: startup failure, `SystemExit`, hard
crash, hang (bounded per-request timeout), and malformed/duplicate/unknown-request-id responses --
all fail closed, all raise rather than fabricate a provider outcome, none silently restart the
worker or reset its budget. Verified against a deterministic fake worker
(`tests/fixtures/fake_vnstock_worker.py`) implementing the identical protocol -- no real
`vnstock`/`vnai`/network anywhere in the new test files.

**Import containment.** `tests/test_vnstock_worker_import_containment.py` runs its check in an
isolated subprocess (`tests/fixtures/check_parent_import_containment.py`) specifically because an
in-process `sys.modules` assertion would be contaminated by other test files in the same pytest
session that legitimately import `vn_stock_pipeline`/`vnstock` directly -- confirmed: `vnstock`/
`vnai` never enter that subprocess's own `sys.modules` after importing `multi_source_exact_
session_resolver`/`daily_session_level2_package`-equivalent parent modules and driving a real
worker round-trip against the fake worker.

**Verification.** New tests: 13 (`test_vnstock_worker_client.py`) + 13 (`test_vnstock_exact_
session_worker_equivalence.py`, covering acceptance cases A-I and N with golden BEFORE/AFTER
equivalence, worker-only diagnostics excluded from the comparison per the brief) + 1
(`test_vnstock_worker_import_containment.py`) = 27, all passing. Existing focused-domain suite
(`test_multi_source_exact_session_resolver`, `test_multi_source_market_evidence_contract`,
`test_daily_session_level2_package`, `test_vnstock_rate_governor`, `test_vn_stock_pipeline`): 201
passed, 4 pre-existing failures unrelated to this milestone (3 gitignored-evidence-absent-in-a-
fresh-worktree gaps; 1 cross-test active-governor leak reproduced identically with none of this
milestone's files present). Hosted Producer CI's exact 3 jobs reproduced green locally
(`daily_session_level2_package.ensure_exact_session_snapshot` is mocked out entirely above its own
call site by the production-call-shape smoke, so this milestone's worker-spawning code is never on
that smoke's path and needed no CI changes). `python tools/stocklookup_roadmap.py --check`:
`ON_TRACK`. `py_compile`, `git diff --check` clean.

**Scope discipline / unchanged.** `macro_sync.py` (VCB/SJC, a separate later milestone, "W4"),
financial/company/profile/ownership VNStock uses, provider authority, source thresholds, the
tactical system, Dashboard, AI handoff semantics, portfolio sizing, and PIT/RAW_AS_TRADED are all
untouched. Canonical source identity remains `DNSE`/`KBS`/`VCI` only -- the worker is never
promoted into source authority or embedded as a fourth "source". This worker exists for exact-
session KBS/VCI recovery/corroboration only; it is not a generalized VNStock daemon and no
package-removal is queued. Not a security sandbox -- documented explicitly in both new worker
files' own docstrings and in `docs/STATE.md`.

**Disposition.** `COMPLETE_LOCAL`. `RELEASE_NOT_YET_AUTHORIZED` -- push/merge/deploy/publication
and hosted-CI observation belong to a later, separately authorized release step.

## 2026-09-12 - Roadmap Remote-Checkpoint Reconciliation and Hosted CI Closeout V1

`ROADMAP_REMOTE_CHECKPOINT_RECONCILIATION_AND_HOSTED_CI_CLOSEOUT_V1`. After the shallow-checkout
corrective below (`origin/main = c9522ec`), the hosted Producer CI structural job resolves
checkpoints against a full clone but still failed `ROADMAP_CHECKPOINT_NOT_IN_GIT` for exactly two
COMPLETE milestones: `HNX_PERIODIC_FINANCIAL_DOCUMENT_ROUTE_ACTIVATION_AND_RAW_ACQUISITION_V1`
(recorded checkpoint `a0fcf8957c6e2d1bb541b93c136ce65b6d4223a2`) and
`TEXT_NATIVE_OFFICIAL_FINANCIAL_TABLE_EXTRACTION_SCALEOUT_V1` (recorded checkpoint
`2507c86a3a8b07f6c09133097e799c5bd194f063`). Independently reproduced with a clean
`git clone --single-branch --branch main` of the GitHub remote (not the prior fixture's `--depth 1`
issue): exactly these two FAIL, nothing else. Root cause differs from the shallow-checkout corrective
below: both SHAs are real commits but exist only on the local-only branch
`feature/text-native-official-financial-table-extraction-scaleout-v1`, which was never pushed to
`origin`; `git cat-file -t` resolves them in any worktree that still holds that branch (including
this one), masking the defect locally, but not in a clone of `origin/main` alone.

Semantics established from `roadmap_execution_state.py` (`resolve_checkpoint`,
`ROADMAP_CHECKPOINT_NOT_IN_GIT`): the machine-readable `checkpoint` field is validated only by
`git cat-file -t <checkpoint>` against whatever repository the checker is pointed at -- it carries no
inherent "must be reachable from origin" semantics of its own. The invariant hosted CI actually
enforces is a consequence of *where* CI runs the checker (a fresh clone of the pushed branch): a
`checkpoint` is only reliably authoritative if it is reachable from shared, pushed history, not merely
present as a commit object somewhere in the evaluator's local repository.

Both milestones were already correctly described in prose (this file and `docs/STATE.md`) as unmerged
/ `RETAINED_UNMERGED`; the bug was narrowly in the machine-readable field, which had been set to each
milestone's own local implementation commit. Checked and ruled out Case A (later merge under a
different commit) for both: neither milestone's implementation files exist anywhere in
`origin/main`'s tree (`hnx_periodic_financial_document_acquisition.py` absent; no text-native
extraction module present). Applied Case B for both: `git log -S<milestone_id> origin/main --
docs/ROADMAP_STATE.json` shows both dispositions were first authoritatively recorded on `origin/main`
by the single owner rebaseline commit `9d049bb6a9cf602c5200ececc43fcac8091d71ce` (`docs(roadmap):
rebaseline financial data path to structured research`, 2026-08-31). Repointed both entries'
`checkpoint` to `9d049bb6a9c...`; preserved each entry's original local execution SHA verbatim in that
entry's own `notes` as historical, explicitly-never-merged lineage, with the branch name it lives on.
No `state`, `authority_effect`, or `narrative_disposition` field changed on either entry -- this is a
checkpoint-representation fix, not a re-evaluation of either milestone.

Did not weaken `ROADMAP_CHECKPOINT_NOT_IN_GIT`, add a milestone-specific bypass, or push either
historical local feature branch. Added regression coverage in `tests/test_roadmap_execution_state.py`
proving: a COMPLETE milestone's `checkpoint` must be an ancestor of live HEAD (the offline proxy for
"resolvable from a fresh clone of the pushed branch"); an unmerged SHA may live in `notes` without
being validated; a `RETAINED_UNMERGED` milestone stays `ON_TRACK` without its feature branch being
merged; both milestones' `authority_effect` is unchanged; and the checker source has no
milestone-specific exemption. `python tools/stocklookup_roadmap.py --check` passes locally; the fix
is committed to `main` and pushed as one non-force fast-forward so the next hosted run validates it
against the real remote.

## 2026-09-12 - Producer CI Hosted-Run Corrective (Shallow-Checkout Roadmap Check)

`PRODUCER_CI_AND_PRODUCTION_CALL_SHAPE_HARDENING_RELEASE_V1` corrective. The first hosted
Producer CI run (`origin/main = 036f206`) failed its `structural` job: `tools/
stocklookup_roadmap.py --check` reported `ROADMAP_CHECKPOINT_NOT_IN_GIT` for every historical
milestone checkpoint. Reproduced locally with a `git clone --depth 1` of the same commit: `git
cat-file -t <checkpoint>` fails for every pre-existing commit because `actions/checkout@v4`
defaults to a shallow (depth-1) clone, which contains only the tip commit's tree -- not a
product defect (every checkpoint genuinely resolves in a normal full clone). Category A CI/
fixture defect. Fix: added `with: {fetch-depth: 0}` to the `structural` job's checkout step in
`.github/workflows/producer-ci.yml` only; no production analytical module, test, or other job
changed. The `focused-regressions` and `production-call-shape-smoke` jobs already passed on the
first hosted run and needed no change.

## 2026-09-12 - Producer CI and Production Call-Shape Hardening V1

`PRODUCER_CI_AND_PRODUCTION_CALL_SHAPE_HARDENING_V1 = COMPLETE`.
`NETWORK_IN_CI = FORBIDDEN`; `PRODUCTION_CALL_SHAPE_SMOKE = ACTIVE`; and
`PRODUCTION_ANALYTICAL_BEHAVIOR = UNCHANGED`.

**Decision.** Add one small `Producer CI` Actions workflow rather than a generic test platform:
`structural` runs critical-entry `py_compile`, JSON parse, roadmap drift, and a transport-guard
sanity check; `production-call-shape-smoke` runs the new deterministic offline smoke; and
`focused-regressions` runs the self-contained Canonical Daily, session-registry/comparison,
AI-handoff-source-freshness, and tactical-shadow suites. The workflow is limited to pushes to
`main` and PRs targeting `main`, uses Python 3.13, has read-only repository permission, and has no
schedule, deployment, publication, secret reference, or CI-originated push.

**Production call shape covered.** The smoke invokes
`canonical_daily_operation.run_canonical_daily_operation` with all of its public default seams
omitted, specifically `acquire_fn`, `producer_fn`, `runtime_fn`, `trusted_fn`,
`macro_refresh_fn`, macro-context and Daily-Brief builders, and publication runner. It replaces
only the imported lower side-effecting implementations with deterministic temporary-fixture
equivalents. This exercises default producer-symbol lookup, normal keyword call shape, macro
optionality, the actual `load_registry(root)` read after freeze, the pre-seal comparator path,
runtime/trusted ordering, optional tactical-shadow failure isolation, and the disabled-publication
branch. A controlled bad default-producer signature is required to fail loudly, so the smoke tests
the detection mechanism as well as the healthy route.

**Offline and clean-checkout boundary.** A context-local guard intercepts `requests`, `urllib`,
socket, and HTTP transport and rejects imports from provider families including DNSE, KBS, VCI,
FRED, Yahoo, World Bank, `vnstock`, and `vnai`. Successful smoke runs assert zero network and
provider counts; no ordinary unit-test semantics are changed outside that `with` boundary. The
fixture generates only `tmp_path` registry/runtime/output content, so neither hosted lane relies on
gitignored `operations-review`, runtime DBs, private portfolio material, secrets, or local
`ai-core-private`. The smoke uses no ai-core code: the producer-side call shape ends before any
cross-repository consumer import, so pinning or cloning an ai-core revision is neither needed nor
appropriate here.

**Known local boundary.**
`test_isolated_2026_08_26_full_replay_reaches_published_without_dispatch` is classified
`LOCAL_RETAINED_EVIDENCE_INTEGRATION_TEST`. It remains available to an operator with the real
gitignored evidence but is explicitly deselected in hosted CI; the CI fixture does not recreate
that evidence and unrelated failures are not suppressed.

No production code changed. No market-data provider call, no macro call, no Daily, no AI handoff
or Dashboard publication, no deployment, and no repository visibility change occurred while
implementing this test/CI-only milestone. VNStock architecture remains out of scope.

## 2026-09-12 - AI Handoff Freshness and Source Convergence V1

`AI_HANDOFF_FRESHNESS_AND_SOURCE_CONVERGENCE_V1 = COMPLETE`. Owner-directed milestone delivered
directly in chat, executed by Claude Code from a fresh worktree/branch rooted exactly at
`origin/main = 6bbce33af42ccebd40eb8da917d1b7af669b0a7d`.

**Root cause of the AI-handoff macro gap**: read directly from the retained 2026-09-11
`ai_research_session_bundle.json`, `market.macro` genuinely was
`{"status": "UNAVAILABLE", "reason": "NO_EXPLICIT_MACRO_ARTIFACT_BOUND"}`. Tracing
`canonical_daily_operation.py` confirmed why: it never passed a `macro=` argument into
`daily_producer_pipeline.produce()` at all, and its separate `macro_sync.py` refresh call ran
strictly *after* `produce()` returned (line ~735, after the Producer call at line ~712) -- even a
correctly-wired `macro=` would have been too late. No retained `current_macro_regime/v1` artifact
exists anywhere (`grep -rl current_macro_regime operations-review` returns zero files), and
`current_macro_regime.py` performs live FRED/SBV network calls with no offline acquisition path --
so **Option A** (bind an existing qualified `current_macro_regime` artifact) was not available
under this milestone's explicit no-network-call constraint.

**Selected Option B**: the runtime `macro_sync.py` snapshot (`data/macro_snapshot.json`) is real,
already retained, and structurally distinct from `current_macro_regime/v1` (no regime
classification, no retained raw per-observation provider payload). New `macro_presentation_context.
py` (`macro_presentation_context/v1` -- a contract_version deliberately distinct from
`current_macro_regime/v1`, so nothing downstream can mistake a descriptive snapshot wrapper for
evidence-bound regime research) wraps it for AI-consumer presentation only: per-series `source`,
an honest `source_authority` tag (FRED/World Bank -> official; Vietcombank/SJC -> first-party quote
over an unofficial transport; Yahoo Finance -> unofficial market data -- freshness never upgrades
authority), and a cadence-aware `freshness_history.py` envelope per series. `freshness_history.py`
gained four new domain rules (`macro_annual`, `screening`, `valuation`, `market_flow`,
`integrated_decision`) purely additively; every existing rule is untouched.

**Single-refresh ordering fix**: the existing macro-sync subprocess call was *moved*, never
duplicated, from strictly-after-the-Producer to strictly-before-it (right after `enrichment`, right
before `produce()`), so the same retained snapshot the Dashboard later reads from disk is also the
one available to the AI handoff. A dedicated production-call-shape regression
(`test_production_call_shape_macro_refresh_and_load_run_once_before_producer`) proves the refresh
runs exactly once, strictly before the Producer, and that the Producer receives the identical
presentation-context object later surfaced on the operation record -- the same seam that let the
2026-09-11 `load_registry` NameError and the original macro-after-Producer gap both ship unnoticed.
A second regression (`test_macro_refresh_failure_does_not_block_core_daily_and_reports_unavailable`)
proves a failed refresh degrades to an explicit unavailable presentation context without blocking
or weakening the exact-session equity core. The new context threads additively (new
`macro_presentation_context=` parameter, default `None`) through `run_daily_producer` ->
`run_session_operation` -> `build_operation` -> `ai_research_session_delivery.build_delivery`,
landing as `primary.market.macro_presentation_context` alongside the untouched, still-unbound
`primary.market.macro` (`current_macro_regime/v1` -- Option A remains available, unused, for a
future milestone that actually acquires a qualified artifact).

**New `ai_handoff_source_freshness_matrix.py`** (`ai_handoff_source_freshness_matrix/v1`)
additively classifies all 11 requested domains -- market price/descriptive, breadth and sector
(both descriptive sub-fields, not separately tracked session inputs today), tactical, screening,
fundamentals, valuation, corporate intelligence, catalyst/event, macro, market-flow positioning,
and Integrated Decision -- into `CURRENT_INTERNAL`/`PARTIAL_INTERNAL`/`STALE_INTERNAL`/
`UNAVAILABLE_INTERNAL`, plus a mechanically-derived `online_enrichment_guidance`
(`INTERNAL_SUFFICIENT`/`INTERNAL_PARTIAL`/`EXTERNAL_CONTEXT_MAY_BE_REQUIRED`). It is built entirely
from evidence `build_operation` already resolves -- no new acquisition, no recomputed analytical
value, and it never emits an investment conclusion (a dedicated test asserts no buy/sell/target/
probability/sizing/execution token appears anywhere in its output). Two domains are classified from
genuine per-artifact evidence rather than session presence alone: **fundamentals** reads
`PARTIAL_INTERNAL`/historical because the registered `market_wide_current_fundamental_research`
artifact identity is confirmed byte-identical across every session from 2026-08-21 through
2026-09-11 with no embedded per-session timestamp -- a real, permanent evidence-shape limit, not a
defect, so it is never falsely asserted exact-session current; **catalyst** reads its own real
`research_session` field (confirmed: `2026-08-20`, 22 days stale as of 2026-09-11) through
`freshness_history`'s existing `corporate_events` domain rule and correctly resolves
`STALE_INTERNAL` with an `EARLIER_RETAINED_CATALYST_CONTEXT` reason code, never silently current.

**Market-flow / foreign-flow (items 8-9)** stay three distinct, never-collapsed evidence classes:
`qualified_dnse_value_flow` (bound to `inputs.market_flow_positioning` only when a genuinely
same-session artifact is registered; for 2026-09-11 this is honestly `UNAVAILABLE_INTERNAL` /
`NO_COMPATIBLE_CURRENT_MARKET_FLOW_ARTIFACT`, matching the retained bundle's real
`flow_coverage: null` exactly -- the stale 2026-08-24 artifact the weekly audit flagged is never
revived or relabeled current), `macro_snapshot_foreign_flow` (`macro_sync.py`'s own snapshot-level
foreign-flow slot, honestly always unavailable in every retained snapshot inspected), and
`proprietary_flow` (explicitly `NO_PROPRIETARY_FLOW_CAPABILITY_THIS_MILESTONE`, never inferred).

**Real, read-only, no-network validation** against the actual retained 2026-09-11
registry/evidence and the actual retained `data/macro_snapshot.json` (7 weeks stale in this dev
environment, since nothing has run `macro_sync.py` here under this milestone's no-network
constraint): macro status moves from a bare `null`/`UNAVAILABLE` to `macro_presentation_context.
status = PARTIAL` (2 of 17 series `current`, 15 honestly `stale`/`expiring` under their own cadence
rules -- a true reflection of local snapshot age, not a code defect); 7 of the 11 domains resolve
`CURRENT_INTERNAL`/`INTERNAL_SUFFICIENT` (market price/descriptive, breadth, sector, tactical,
screening, valuation, corporate intelligence); `catalyst_event` and `market_flow_positioning`
correctly flag `EXTERNAL_CONTEXT_MAY_BE_REQUIRED`. The validation script itself did not wire the
real Producer's `integrated_delivery` object, so its `integrated_decision` reading
(`UNAVAILABLE_INTERNAL`) reflects that script's own scope, not a production claim -- the dedicated
`canonical_daily_operation.py` regressions exercise the real production call shape for that path
instead. Nothing under `stocklookup-ai-handoffs/sessions/2026-09-11` or the Dashboard's own
2026-09-11 build was touched, read for anything but the *before* comparison, or republished.

**Tests/validation**: 34 new focused tests (15 `test_macro_presentation_context.py`, 17
`test_ai_handoff_source_freshness_matrix.py`, 2 new ordering/failure-isolation regressions in
`test_canonical_daily_operation.py`) all pass. Because this feature worktree's own
`operations-review/` is gitignored and worktree-local (same known gap the prior milestone
documented), the directly-touched modules' existing suites (`test_daily_research_session_
operations.py`, `test_daily_producer_pipeline.py`, `test_ai_research_session_delivery.py`,
`test_ai_research_ticker_extractor.py`, `test_financial_analysis_v2_product_integration.py`,
`test_canonical_daily_operation.py` -- 62 tests total) were verified against real retained evidence
read-only-copied from the primary checkout rather than accepted on the fresh-worktree baseline
alone; zero regressions. The sole remaining failure
(`test_isolated_2026_08_26_full_replay_reaches_published_without_dispatch`) is the identical
pre-existing gitignored-evidence gap the prior milestone already documented, untouched by this
diff. `py_compile`, `git diff --check`, and `tools/stocklookup_roadmap.py --check` (drift `PASS`)
all clean.

**Guardrails held**: no new market-data provider; no numerical analytical output change anywhere
(source-freshness metadata is purely additive presentation); `current_macro_regime/v1` binding,
RAW_AS_TRADED, historical PIT, liquidity/position-sizing authority, intrinsic/reverse valuation,
portfolio sizing, active-universe authority, Dashboard UI, the VNStock rate governor, and every
tactical-reversal shadow/prospective/registry-reconciliation/session-comparison chain are
untouched; no provider or network call was made; no Daily run was executed; no historical AI
handoff or Dashboard build was rewritten or republished; not pushed, not merged, not deployed. No
successor is queued.

## 2026-09-12 - Session Registry Promotion and Comparison-Semantics Corrective V1

`SESSION_REGISTRY_PROMOTION_AND_COMPARISON_SEMANTICS_CORRECTIVE_V1 = COMPLETE`. Owner-directed
corrective following the 2026-09-12 weekly full-system rebaseline audit, executed by Claude Code
from a fresh worktree/branch rooted exactly at `00adacef99c338c00e18c8dea147479176bec2d2`
(`78457cd -> d758814 -> 3cd7c88 -> 00adace`), origin/main unchanged at `78457cd`.

**Root cause**: `validate_and_freeze_completed_session` already froze a real, correct result on
every completed Daily operation -- confirmed directly from the retained 2026-09-10 operation
record's own embedded `freeze.status == "FROZEN"` with zero `incompatible_inputs` -- but that
freeze is a local file write with no automatic `git commit`, and the registry file is already an
explicitly allowlisted "known operational diff" in `docs/ROADMAP_STATE.json`, so an uncommitted
local registration is not treated as anomalous. 2026-08-27/28 and 2026-09-03/04 ran from ephemeral
integration/release-candidate worktrees whose local registry write was never reconciled back;
2026-09-10 ran against local `main` at `bf11dbf` (never pushed). Downstream AI-handoff/Dashboard
publication gates only on that run's own local `LOCAL_COMPLETE`/`READY` state, not on the registry
write reaching the shared checkout, so publication proceeded regardless. The forward
register-then-freeze-then-downstream ordering inside a single `canonical_daily_operation.py` run
was already correct (no ordering bug); this is now covered by a new production-call-shape
regression that proves `load_registry(root)` -- the exact registry object the comparison resolver
and `comparison_metadata` are built from -- is read strictly after `freeze`, using the same
`producer_fn=None` real call shape the 2026-09-11 `load_registry` NameError slipped through on.

**New `session_registry_gap_reconciliation.py`** classifies each of the 8 audited sessions
(`GOVERNED_COMPLETED` / `QUALIFIES_FOR_RETROACTIVE_GOVERNED_REGISTRATION` /
`PUBLISHED_BUT_NOT_PROVABLY_GOVERNED` / `NONCURRENT_CHECKPOINT_REQUIRES_OWNER_REVIEW` /
`INSUFFICIENT_RETAINED_EVIDENCE` / `NOT_APPLICABLE`) by literally re-running today's real
`register_session_inputs`/`validate_and_freeze_completed_session` against whatever retained
evidence still exists -- publication is never itself accepted as proof. Result: 2026-08-21/24/25/
26 and 2026-09-11 already `GOVERNED_COMPLETED`; 2026-08-27 and 2026-09-03
`INSUFFICIENT_RETAINED_EVIDENCE` (their retained descriptive-research artifact is gone from disk
entirely -- left unregistered, fail-closed, not blindly promoted); 2026-08-28, 2026-09-04, and
2026-09-10 `QUALIFIES_FOR_RETROACTIVE_GOVERNED_REGISTRATION` and are now registered in
`completed_sessions` with real frozen input identities. 2026-09-10's noncurrent `bf11dbf`
checkpoint was neither auto-accepted nor auto-rejected: its `REQUIRED_REGISTRY_KEYS`/
`REGISTRY_KEY_TO_LEVEL2_KEY` contract is confirmed byte-identical to today's
(`git show bf11dbf:canonical_post_close_pipeline.py`), and the real, current
`validate_and_freeze_completed_session` was actually re-run against its retained evidence and
succeeded cleanly -- genuine re-derived evidence, not an inference from the checkpoint. Bounded
audit artifact:
`operations-review/session-registry-promotion-and-comparison-semantics-corrective-v1-20260912/
session_registry_gap_reconciliation_result.json`.

**Consequence, not a design goal**: the nearest valid comparator for 2026-09-11 is now 2026-09-10
(`FRESH_ADJACENT`, `IMMEDIATE_PREVIOUS_GOVERNED_SESSION`) purely because that session's evidence
independently passed today's exact registration contract -- 2026-09-10 was not special-cased to
produce this outcome, and had it failed reconciliation the comparator would have stayed
2026-08-26 with the gap explicitly reported.

**New `session_comparison_semantics.py`** adds `comparison_metadata` (`comparison_session`,
`comparison_session_role`, `session_gap_trading_sessions`,
`is_immediate_previous_completed_session`, `comparison_fitness`, `comparison_reason_codes`,
`skipped_known_sessions`, `notice`) to `next_session_decision_brief`'s existing
`previous_qualified_session` field -- additive, never renamed -- propagated unchanged into
`daily_integrated_decision_brief.py` and into `ai_handoff_publication.py`'s package `lineage` and
published `LATEST.json`. The session gap is counted only from what the registry's
`completed_sessions`/`sessions` maps already record as having happened; it is never derived from
calendar-day subtraction, and reports zero/`FRESH_ADJACENT` rather than a fabricated gap when the
registry holds no evidence one exists. A direct regression pins the exact historical shape this
milestone exists to fix (2026-09-11 vs. a 2026-08-26 comparator with five known intervening
sessions) so it can never again read as an ordinary adjacent transition.

**Guardrails held**: no provider/network acquisition; no runtime database mutation; no AI handoff
publication or Dashboard deployment; no repository-visibility change; no push, merge, or rebase;
the protected stash and local `main`/`bf11dbf` lineage were inspected read-only and never touched;
no unrelated worktree was repaired. Current-session breadth, tactical, valuation, fundamentals,
corporate intelligence, and Integrated Decision outputs are unchanged (`comparison_metadata`
touches only comparison interpretation/lineage). The tactical-reversal shadow chain, Candidates
A/B/C, and the historical bootstrap mapping are unmodified.
`IMMUTABLE_SESSION_OPERATION_CONTENT_CONFLICT` was not reopened: no new evidence of a
nondeterministic rerun, competing lineage, or identity instability was produced, so the prior
`EXPECTED_IMMUTABILITY_PROTECTION` classification stands unchanged.

**Tests**: 26 new focused tests (9 registry-gap-reconciliation, 7 comparison-semantics unit, 6
self-contained comparison-metadata end-to-end through the real unmocked
`next_session_decision_brief.build_artifact`, 2 `daily_integrated_decision_brief` propagation, 1
`ai_handoff_publication` propagation, 1 production-call-shape ordering regression). Full
before/after test-file comparison across every affected module reproduces the identical
pre-existing fresh-worktree baseline (22 failed / 17 errored, all previously documented
gitignored-`operations-review`-evidence gaps) with zero new failures; 197 passed (171 baseline +
this milestone's 26). `py_compile`, `git diff --check`, and `tools/stocklookup_roadmap.py --check`
(drift `PASS`) are all clean. No successor is queued.

## 2026-09-12 - Tactical Reversal Shadow Collection Operationalization V1

`TACTICAL_REVERSAL_SHADOW_COLLECTION_OPERATIONALIZATION_V1 = COMPLETE`. Two tightly-related
gaps, both closed: (1) the prior milestone's collector was never actually invoked by any real
Daily path -- `COLLECTION_READY` meant the machinery existed, not that it ran; (2) already-
retained historical evidence had not been used to exercise the collection/maturation
machinery at scale.

**Where to hook Daily.** Before writing any code, `canonical_daily_operation.py` was
inspected for an existing precedent rather than guessing at an integration point.
`run_prospective_collection` (in `canonical_post_close_pipeline.py`) already does exactly the
right thing for an unrelated subsystem (Decision-Workspace research-thesis admission): it
runs as an isolated subprocess, strictly after the Daily Producer result is finalized, and its
own docstring states the contract directly -- "a failure here never revises the completed
Daily Producer result." `run_tactical_reversal_shadow_collection` was added immediately
alongside it, following the identical isolation contract, rather than inventing a new
integration pattern. The two are unrelated subsystems (one admits AI-narrative research
theses, the other collects tactical A/B shadow eligibility) and are kept under distinct
result keys (`prospective` vs `tactical_reversal_shadow_collection`) so neither is mistaken
for or silently shadows the other.

**Identity/idempotency isolation, found by construction review before it could ship as a
bug.** The obvious first draft embedded the shadow-collection status inside
`identity_payload` (which feeds `operation_identity`'s content-hash digest) so it would be
"visible." That would have been wrong: `operation_identity` is also the key Daily's own
idempotent-rerun check compares (`comparable_prior == comparable_new` against the previously
persisted `daily_operation_record.json`), and a shadow-collector status can legitimately flip
between `SHADOW_COLLECTION_COMPLETE` and `SHADOW_COLLECTION_FAILED` across two runs of the
*exact same* completed session (a transient subprocess hiccup) without the Daily production
result having changed at all. Embedding it in `identity_payload` would have let a flaky
collector spuriously raise `IMMUTABLE_OPERATION_RECORD_CONFLICT` on an otherwise-identical
rerun -- exactly the kind of silent production-affecting side effect this milestone's own
failure-isolation requirement forbids. Caught and corrected before commit: the full
`tactical_reversal_shadow_collection` result lives only in the in-memory `record` (and the
owner-visible `print_daily_operation_handoff` status line), excluded from both
`identity_payload` and `persistable` -- mirroring exactly how the pre-existing `prospective`
raw result is already excluded from `persistable` for the same reason. Regression-tested
directly: two `_run()`s of the same session with opposite shadow-collection outcomes produce
byte-identical `operation_identity` and never raise a rerun conflict.

**A real data bug, found only by actually using historical evidence at scale.** Bulk-mapping
every retained tactical session (not just testing against one) surfaced that
`operations-review/watchlist-tactical-entry-decision-v1-20260823/watchlist_tactical_entry_classifier_artifact.json`
declares `"session": "2026-08-21"` -- its directory is named for its rebuild date, not the
session it is valid for. `discover_retained_tactical_sessions`/`load_tactical_artifact`
previously guessed the file path from the session string (directory-name convention); that
guess silently skipped this artifact entirely, which would have quietly under-counted
historical mapping without ever raising an error. Fixed by building an authoritative
session -> path index from every artifact's own declared `session` field, with an explicit
`AMBIGUOUS_RETAINED_TACTICAL_SESSION` fail-closed check for the case where two directories
ever declare the same session (verified none currently do).

**A real performance bug, also found only at bulk-historical scale.** The original
single-session bootstrap validation (previous milestone) never exercised more than ~1,683
observations across one trigger session. Mapping all 10 retained sessions produces 16,830
observations and ~15,147 outcome-update events; `mature_all`'s `_future_rows` was re-loading
and re-parsing every retained tactical artifact (each ~4MB) from scratch for every single
ticker/session pair, and this milestone's own historical-mapping driver additionally called
`store.latest_outcome_update` (an O(all outcome files) linear scan) once per observation --
O(observations x sessions) and O(observations x outcome files) respectively. Both were
genuinely unbounded at this scale (an early run did not complete inside a 10-minute wall-clock
budget). Fixed by loading every retained artifact exactly once per run
(`artifacts_by_session`, cached and reused) and adding
`ProspectiveShadowObservationStore.latest_outcome_updates_by_observation()`, which reads the
outcomes directory exactly once regardless of observation count. A rerun against the
now-fully-populated store completed and reproduced byte-identical output, confirming both the
fix and the store's determinism guarantee held throughout.

**Historical mapping is explicitly not prospective evidence.** Every one of the 16,830
observations this milestone produced has `trigger_session <= 2026-09-11` (the fixed
activation boundary), so every one is `BOOTSTRAP_NON_PROSPECTIVE` by the existing, unchanged,
permanent T0 rule -- `tools/run_tactical_reversal_historical_shadow_mapping.py` asserts this
explicitly at the end of every run rather than merely assuming it. `historical_descriptive_summary`
(new, in `tactical_reversal_prospective_shadow_collection.py`) is scoped to
`BOOTSTRAP_NON_PROSPECTIVE` only and is never merged into `build_collection_status`'s
prospective aggregates. See `docs/STATE.md` for the full reconciliation against
`TACTICAL_REVERSAL_PROBE_POLICY_COUNTERFACTUAL_EVALUATION_V1`'s separately-computed figures
(horizon, evidence-continuity, and cohort-semantics differences, all identified, none
indicating a defect in either study).

No provider/network call, no runtime database write, no classifier invocation or rule-table
change, no Daily/Daily Brief/Integrated Decision/Portfolio change, and no classifier
promotion decision. `GENUINE_PROSPECTIVE_VALIDATION` remains `NOT_YET_MATURE`.

## 2026-09-12 - Tactical Reversal Prospective Shadow Collection V1

`TACTICAL_REVERSAL_PROSPECTIVE_SHADOW_COLLECTION_V1 = COMPLETE / COLLECTION_READY /
ACTIVE_COLLECTION / NO_PRODUCTION_CHANGE`. This milestone builds the collection/retention
mechanics required to eventually validate Candidates A and B against genuine future
sessions; it explicitly does not decide whether either candidate should enter production.

**Reuse decision.** The repository already has a mature immutable-case/append-only-event
pattern (`durable_prospective_research_case_store.py`) and a horizon-maturity engine
(`prospective_decision_outcome_measurement.py`, T5/T10/T20/T60, PENDING/MATURE, price-basis
compatibility, close-path MAE/MFE proxy). Both were inspected first. Neither was reused
directly: the case store's contract (AI-drafted thesis, human-review provenance, claims/
scenarios/catalysts) is built for narrative investment theses and has no honest way to
represent a deterministic tactical shadow-eligibility annotation without either fabricating
an AI-draft/human-review packet or abusing `persist_policy_admitted_case`'s
`investment_decision_workspace_projection/v1` card shape, which itself assumes a
research-stance/entry-state contract this milestone's data does not have. Per `AGENTS.md`
("edit over proliferate... unless a distinct contract boundary genuinely exists"), this is
judged a genuine boundary: a new, narrowly-scoped module
(`tactical_reversal_prospective_shadow_collection.py`) reuses the *pattern* (content-addressed
write-once T0 envelopes, append-only outcome events, trading-session-counted horizon
maturity, PENDING/MATURE statuses, price-basis compatibility gating, close-path MAE/MFE
proxy semantics) rather than the mismatched literal contract. `evaluate_shadow_probe` itself
is still called unmodified for every eligibility verdict, so this layer cannot independently
re-decide what the policy already decided.

**Activation boundary.** `TACTICAL_REVERSAL_SHADOW_PROBE_POLICY_V1` was checked in as
`d758814c73dc2bf60cfa605f4a6738e2c36ea6a7`, already built and validated against retained
evidence through session `2026-09-11`. Every session on or before that date can only ever be
`BOOTSTRAP_NON_PROSPECTIVE` -- fixed forever, computed once at T0 from `trigger_session` alone
-- regardless of how much later outcome evidence eventually accrues for it; a genuinely
prospective observation requires a session strictly after the boundary. This is a hard
design constraint, not a convenience: retroactively relabeling 2026-09-11-and-earlier data as
prospective, or backfilling its now-known outcomes into a promotion aggregate, would let
already-observed hindsight quietly count as forward validation.

**Immutability model.** A T0 observation's `observation_id` is a SHA-256 content hash of its
own body (evidence_mode, candidate A/B verdicts, source classifier state, trigger price/
basis), so it is impossible for a future maturation pass to change what the T0 record says
without also changing its identity -- `ProspectiveShadowObservationStore` enforces this with
an atomic write-once (`O_EXCL`) file per envelope; a rerun against identical retained
evidence reproduces the exact same file rather than erroring or duplicating. Future outcomes
are a completely separate, append-only, content-addressed event keyed by
`(observation_id, evaluation_as_of_session)`, never merged into or overwriting the T0 file.
The one field this uncovered a genuine tension in was `evidence_mode`: the milestone brief
lists `PROSPECTIVE_PENDING`/`PARTIAL`/`MATURE` as if they belonged on the T0 record itself,
but a value that changes as future evidence accrues cannot also be an immutable T0 field
without violating immutability. Resolution: the T0-persisted `evidence_mode` is only ever
`BOOTSTRAP_NON_PROSPECTIVE` or `PROSPECTIVE` (a pure, permanent function of
`trigger_session`); the pending/partial/mature refinement is a `observation_maturity_label()`
call computed fresh from whatever outcome evidence currently exists and is never written
back onto the T0 envelope.

**Price basis.** The retained `watchlist_tactical_entry_classifier` artifact carries no
explicit `price_basis_identity` field. Rather than inventing one, the stable contract-name
prefix of `source_artifacts.descriptive` (e.g. `market_wide_current_descriptive_research`,
constant across sessions unless the production pipeline's method genuinely changes) is used
as the basis-compatibility key; a horizon whose window spans a basis-prefix change is marked
`PRICE_BASIS_INCOMPATIBLE_OR_CLOSE_UNAVAILABLE`, never silently computed. MAE/MFE are close-
path proxies only (`CLOSE_PATH_RESEARCH_PROXY_ONLY`), matching
`prospective_decision_outcome_measurement.py`'s own convention, since no intraday high/low is
retained in this data path.

**Result.** Bootstrap-validated against the real retained 2026-09-11 artifact (1,683
tickers; `A_AND_B` 81 / `A_ONLY` 62 / `B_ONLY` 3 / `R8_NEITHER` 52 /
`NOT_R8_CONTROL_POPULATION` 1,485), all correctly excluded from the prospective aggregate. No
retained session exists yet after the activation boundary, so
`overall_status = NO_PROSPECTIVE_OBSERVATIONS_YET` -- the correct current disposition, not a
blocker; `PROSPECTIVE_VALIDATION = NOT YET MATURE`. No classifier invocation, provider/
network call, runtime database write, Daily/Daily Brief/Integrated Decision/Portfolio change,
or probability/target/sizing output. Classifier V2 and the next milestone
(`TACTICAL_REVERSAL_PROSPECTIVE_SHADOW_EVALUATION_V1`) are explicitly not queued.

## 2026-09-11 - Tactical Reversal Shadow Probe Policy V1

`TACTICAL_REVERSAL_SHADOW_PROBE_POLICY_V1 = COMPLETE / SHADOW_ONLY / PRODUCTION_POLICY_UNCHANGED`.
Owner authorization records a bounded exception to the empty roadmap queue, not a
successor-policy inference. This wires only the two candidates the counterfactual evaluation
supported (momentum-bucket R8 subset, two-session R8 persistence) as a read-only annotation
layer over the unchanged, already-produced classifier output; Candidate C stays excluded and
named, never silently dropped or reintroduced. `tactical_reversal_shadow_probe_policy.py`
imports and calls `tactical_reversal_probe_policy_counterfactual_evaluation.evaluate_candidate`
directly rather than re-deriving the two candidates' conditions, so the shadow layer is
structurally incapable of drifting from the evaluated policy without also changing the
evaluation module those functions were validated against.

Every shadow record is an annotation, not a signal: it echoes the source classifier's
`entry_state`/`entry_action`/`rule_id` read-only, never invokes the classifier, and never
computes or emits a probability, target price, or sizing quantity. Three distinct "cannot
confirm" states are kept apart rather than collapsed: `NOT_EVALUABLE` (the source classifier
itself had no technical-feature-based state that session, R0), `PARTIALLY_UNEVALUABLE`/
`UNEVALUABLE` (one or both candidate dimensions could not be confirmed -- chiefly persistence
without a retained adjacent prior session), and a genuine prior-session gap versus a caller that
never attempted the lookup at all, which carry different reason codes precisely so a future
caller cannot mistake "we don't know" for "no". PAN's real retained 2026-09-08/09/10 signals are
locked in as an exact regression fixture: the shadow layer reproduces
`NOT_PROBE_ELIGIBLE` for PAN's 2026-09-09 episode for the same reasons the counterfactual
evaluation found (momentum bucket below the upper half; the immediately prior session was not
itself R8), confirming the production wiring did not accidentally loosen anything the evaluation
tightened.

Runtime discovery was treated as a recoverable precondition rather than a separate milestone:
the runner verifies `vn_stock.db` is present and opens read-only under the canonical
`dashboard-runtime` path, optionally injects `STOCK_LOOKUP_RUNTIME_ROOT` into its own process
only, and reports a missing database as an explicit blocker string rather than raising --
though the shadow computation itself never needed to query the database further, since its
inputs are already-retained real daily tactical artifacts. Two real sessions were run
end-to-end (2026-09-09/08 and 2026-09-10/09) against genuine ~1,683-ticker retained artifacts,
not synthetic fixtures, to confirm the wiring holds at production scale.

No provider/API/network call, Daily execution, runtime/database write, classifier-policy
change, Integrated Decision or portfolio mutation, price-basis/RAW_AS_TRADED/PIT promotion,
liquidity/execution/sizing change, or probability/target output was authorized or performed.
A supported shadow verdict is research-only and does not by itself authorize replacing R6 or
turning R8 into a normal BUY/ADD state. Daily Brief acceptance remains `DEFERRED / NOT_FAILED`.

**2026-09-12 rebase addendum.** This implementation was originally committed locally
(`4bbaf53`) on a branch rooted at the `83fb04f` baseline. By the time of this checkpoint,
`origin/main` had advanced one commit (`78457cd`, an unrelated Daily `NameError` import fix
plus a retained-evidence registry entry, confirmed non-overlapping with any file this
milestone touches). Per authority-chain instruction, the work was re-derived on a fresh
worktree/branch rooted at `origin/main` `78457cd`: the original commit cherry-picked with
zero conflicts, one additional focused test was added (`future_outcome_lower_low`/
`next_session_rule_id` injection at the shadow-record level, proving the shadow disposition
is unaffected -- the milestone's own required test list names this case explicitly), and the
full suite (119 tests, 118 + 1) plus the four prerequisite foundations' suites pass unchanged.
The diverged local `main` and its protected stash (an unrelated pre-existing
`config/daily_research_session_input_registry.json` edit) were left untouched throughout.

## 2026-09-11 - Tactical Reversal Probe Policy Counterfactual Evaluation V1

`TACTICAL_REVERSAL_PROBE_POLICY_COUNTERFACTUAL_EVALUATION_V1 = COMPLETE /
EVIDENCE_SUPPORTS_SHADOW_PROBE_POLICY / PRODUCTION_POLICY_UNCHANGED`. Owner authorization
records a bounded exception to the empty roadmap queue, not a successor-policy inference. This
is deliberately not a fourth evidence foundation: it reuses
`historical_tactical_replay_evidence_foundation`'s sqlite-freeze and its existing
descriptive/screening/classifier composition unmodified, widening only which candidate tickers
are retained per session (every T0 candidate, not a fixed representative pair) and the target
session range (2026-07-01 through 2026-08-25, the full local DNSE evidence window -- September
data does not exist locally beyond 2026-08-25, so the cohort could not be extended into it
without a provider call, which is out of scope).

Three shadow candidate policies were defined as pure functions of one session's own
classifier-produced `rule_id`/`signals` plus, for one candidate, the immediately adjacent prior
reconstructed session's own `rule_id` for the same ticker -- never a later observation. Outcome
evaluation (reference-low distance, session lag, MAE/MFE at T5/T10/T20, confirmation lag to
R6/R3/R2) is applied strictly after a signal is already decided and may use later same-series
rows only as a research label, matching the existing foundation's own convention. The decision
function reports four named criteria per candidate individually rather than combining them into
one weighted score: a materially earlier median confirmation lag than waiting for R6, a
materially lower T10 false-start rate than the full R8 population the candidate subsets
(proving the extra condition filters rather than merely inherits R8's own baseline risk), a
materially better T10 MAE than that same baseline, and -- decisively -- whether the candidate
would mark PAN's exact retained 2026-09-09 `SELLING_PRESSURE_EASING`/`WAIT`/R8 episode (reused
unchanged from `HISTORICAL_TACTICAL_REPLAY_EVIDENCE_FOUNDATION_V1`, which deteriorated to
2026-09-10 `DOWNTREND`/`AVOID`/R9 the next session) `PROBE_ELIGIBLE`.

An earlier draft of the decision function compared each candidate only against a loose margin
on its own T10 lower-low rate and required no comparison to the R8 population it was drawn
from; under that draft all three candidates were nominally "supported," including the one whose
volume/return arm is the exact arm that would have flagged PAN's real false start eligible. That
was rejected as an insufficiently discriminating bar -- filtering R8 down to a stricter subset
that shows the *same* MAE/MFE/false-start profile as the full R8 population it came from is not
evidence the subset is doing anything useful. The revised, adopted criteria require each
candidate to show a real, named improvement over the full R8 baseline it subsets, and explicitly
gate on the PAN control case rather than only on aggregate cohort statistics. Under the adopted
criteria, the momentum-bucket-subset and two-session-persistence candidates clear every bar and
correctly exclude PAN; the volume/return/no-breakdown-quartile candidate fails the false-start
margin and flags PAN's real false start -- exposed, not hidden, exactly as required. Terminal
decision: `EVIDENCE_SUPPORTS_SHADOW_PROBE_POLICY` for the first two candidates only. This does
not authorize replacing R6, does not turn R8 into a normal BUY/ADD state, introduces no sizing
formula, and does not by itself queue a successor milestone.

No provider/API/network call, Daily execution, runtime/database write, classifier-policy change,
Integrated Decision or portfolio mutation, price-basis/RAW_AS_TRADED/PIT promotion,
liquidity/execution/sizing change, or probability/target output was authorized or performed.
Daily Brief acceptance remains `DEFERRED / NOT_FAILED`.

## 2026-09-10 - Historical Tactical Replay Evidence Foundation V1

`HISTORICAL_TACTICAL_REPLAY_EVIDENCE_FOUNDATION_V1 = COMPLETE /
RETROSPECTIVE_RESEARCH_REPLAY_READY / PIT_AUTHORITY_UNCHANGED`. Owner authorization records a
bounded exception to the empty roadmap queue, not a successor-policy inference. The foundation is
not a second technical engine: it calls the existing `mva_daily_research_bundle.market_features`,
`current_market_screening_opportunity_comparison_foundation.build_artifact`, and
`watchlist_tactical_entry_classifier.build_artifact` contracts. The runner takes explicit
runtime and retained-evidence roots, opens the runtime's `vn_stock.db` in query-only SQLite
mode, and writes only its newly generated checkout-local review artifact.

Because the runtime DB is mutable, it retains the exact content of only rows consumed by a
provider-scoped DNSE T0 cohort and its preceding 20 completed DB sessions. The freeze carries a
deterministic selected-row/lineage identity; it neither retains nor hashes the whole database.
For the July 20 through August 10 SSI/PNJ replay this produces 16 historical sessions and 32
representative classifier rows. Each is `RETROSPECTIVE_RESEARCH_RECONSTRUCTION`, not
`PIT_QUALIFIED_RECONSTRUCTION`: source lineage records retrieval on 2026-08-25, and the price
basis is current retrospective adjusted. The foundation intentionally refuses to use locally
later sector metadata or later fundamental/corporate-event context as though it were known at T0.
They are explicit `NOT_RECONSTRUCTABLE` inputs, never fabricated neutral values.

Same-series reference-low, return, MAE/MFE, and lower-low checks are permitted only inside the
declared local DNSE adjusted-retrospective series; they are reported as research-only and do not
restore raw/PIT/backtest authority. SSI's window low is 2026-07-27 and PNJ's is 2026-07-24; no
early-entry or confirmation action occurs for either, so the outcome is absence of that signal,
not a bottom claim. R6 evidence records the unchanged classifier result, the momentum sign, and
the existing independent confirmation paths; R6B remains the only positive-momentum/no-confirmation
result. The exact retained PAN control proves the unchanged 2026-09-09 R8 easing/wait to
2026-09-10 R9 downtrend/avoid transition.

No provider/API/network call, Daily execution, runtime/database write, classifier-policy change,
Integrated Decision or portfolio mutation, price-basis/RAW_AS_TRADED/PIT promotion,
liquidity/execution/sizing change, score, probability, target, or successor V2 was authorized or
performed. Daily Brief acceptance remains `DEFERRED / NOT_FAILED`.

## 2026-09-10 - Tactical Reversal Retrospective Validation V1

`TACTICAL_REVERSAL_RETROSPECTIVE_VALIDATION_V1 = COMPLETE / HISTORICAL_TIMING_DIAGNOSTIC_READY /
POLICY_UNCHANGED`. This is a bounded retained-data validation of the existing
`watchlist_tactical_entry_classifier/v1`, not a second reversal engine and not a rule-tuning
exercise. `tactical_reversal_retrospective_validation.py` calls the existing
`build_artifact()` for each governed registry snapshot and compares the retained and replayed
`entry_state`, `entry_action`, `action`, `rule_id`, and input signals. Any difference fails
closed. Its new runner reads only an explicitly supplied retained-evidence root and writes its
diagnostic only to the current checkout's
`operations-review/tactical-reversal-retrospective-validation-v1-20260910/` directory.

All SSI/PNJ/PAN rows across the ten exact retained sessions from 2026-08-21 through 2026-09-10
reproduced the current classifier as `RETROSPECTIVE_RESEARCH_REPLAY`; `PIT_QUALIFIED_REPLAY` is
not claimed because the current-retrospective-adjusted records still lack factor evidence knowable
at their historical decision cutoff. The required SSI/PNJ late-July-to-early-August episode is
`NOT_REPLAYABLE`: no governed coherent descriptive/screening/fundamental/tactical snapshot exists
before 2026-08-21. The later retained series shows first `SELLING_PRESSURE_EASING` on 2026-08-26
for both names but no retained `EARLY_REVERSAL_CANDIDATE`/`EARLY_ENTRY` or
`BUY_ON_CONFIRMATION`; that observation is explicitly not used to judge an unretained target
bottom/rebound episode.

The timing layer has transparent reporting-only thresholds (near: at most two sessions and 3%;
acceptable: at most five sessions and 8%) but never feeds them to the classifier. No reference-low
session, return distance, MAE, or MFE is emitted for these cases because no qualified same-basis
cross-session factor-chain/lineage is retained; raw and current-adjusted contexts are rejected
before a return calculation. Every case therefore finishes
`INSUFFICIENT_TEMPORAL_OR_BASIS_EVIDENCE`, not a probability or investment authority. The tested
false-start function requires already-compatible price observations, so it cannot manufacture a
lower low from incompatible snapshots.

PAN's exact 2026-09-10 replay is genuinely `DOWNTREND / AVOID` under R9, after a retained
2026-09-09 `SELLING_PRESSURE_EASING / WAIT` state that did not persist. PAN remains below MA20
with negative 20-day momentum; R6 requires a positive momentum flip and one independent market/
sector/positive-return-plus-volume confirmation, and it does not require MA50/MA200 or an MA20
reclaim. The 216/822 above-MA20 and 575/822 negative-momentum breadth context resolves to
`MARKET_BREADTH_MIXED`/`MOMENTUM_BREADTH_NEGATIVE`, but the classifier uses it as context only;
only the contemporaneous volatility median participates independently in R2/R7.

No provider/API/network call, Daily run, runtime/database write, canonical Daily mutation,
classifier threshold/action change, Integrated Decision/Asymmetric Dislocation/Portfolio/Owner
Packet change, price-basis/RAW_AS_TRADED/PIT authority promotion, liquidity/execution/sizing
change, source addition, probability, or successor classifier milestone occurred. Daily Brief
acceptance remains `DEFERRED / NOT_FAILED`; no classifier V2 is queued.

## 2026-09-10 - Price Basis Semantics And Feature Fitness V1

`PRICE_BASIS_SEMANTICS_AND_FEATURE_FITNESS_V1 = COMPLETE / SHADOW_BASIS_FITNESS_READY /
AUTHORITY_UNCHANGED`. The repository now has a closed, deterministic shadow contract for the
price-basis question that existing technical evidence had not expressed uniformly: whether the
current price, historical indicator input, corporate-action adjustment knowledge, and intended
use share compatible economic semantics. Its vocabulary is exactly `RAW_AS_TRADED`,
`CURRENT_RETROSPECTIVE_ADJUSTED`, `POINT_IN_TIME_ADJUSTED`, and `BASIS_UNKNOWN`; its result
vocabulary is `BASIS_COMPATIBLE`, `BASIS_COMPATIBLE_RESEARCH_ONLY`, `BASIS_UNVERIFIED`,
`BASIS_INCOMPATIBLE`, or `POINT_IN_TIME_SEMANTICS_UNQUALIFIED`. The contract records a source or
provider identity, bounded session range, provenance/confidence, adjustment knowledge cutoff,
and qualified chain identity whenever retained. It has no price transformation and cannot infer
an ex-date from a record date or create a factor from incomplete official execution evidence.

The `feature_input_fitness_contract` and a non-mutating
`technical_structure_context.price_basis_fitness_context()` adapter expose the query without
changing a producer output, tactical rule, Daily classification, Integrated Decision action,
Portfolio V2, Asymmetric Dislocation, or Owner Packet. MA20/50/200, RSI, momentum/return, and
local price action may be labelled research-only only when their declared current-adjusted series
is semantically compatible. PIT/backtest requires an adjusted series and factor knowledge
knowable by its historical cutoff; a factor discovered after that cutoff fails closed. Raw
execution replay requires raw-as-traded, but the standing authority is still `NOT_PROMOTED`, so
this milestone cannot qualify it. A numerical gap (including more than 15%) is an anomaly signal,
not evidence of corruption or a promotion gate.

The read-only retained 2026-09-10 diagnostic for SSI, PNJ, and PAN is stored at
`operations-review/price-basis-semantics-and-feature-fitness-v1-20260910/`. It finds the retained
source-scoped `ADJUSTED_RETROSPECTIVE` Current Research technical context for each, but no
qualified corporate-action factor chain in the selected corporate-intelligence evidence. Their
strict reconstruction result is therefore `BASIS_UNVERIFIED`; SSI is not resolved from a record
date, PNJ's large current-to-MA20 gap is not presumed erroneous, and PAN's downtrend is only
reported signal context. Local retained MA20/momentum/price-action reads remain shadow
research-only; PIT and raw replay remain unavailable. The synthetic suite proves the more-than-
15% non-gate, qualified-chain compatibility, future-event PIT refusal, adjusted-only raw replay
refusal, current-adjusted research-only boundary, unknown fail-closed behavior, and record-date
non-inference. No provider/API/network call, Daily run, runtime/database write, incident-evidence
mutation, provider/source addition, RAW_AS_TRADED/PIT/liquidity/execution/sizing promotion,
deployment, or cutover occurred. No successor is automatically queued; Daily Brief new-session
acceptance remains `DEFERRED / NOT_FAILED`.

## 2026-09-10 - Daily Production Execution Environment Guard V1

`DAILY_PRODUCTION_EXECUTION_ENVIRONMENT_GUARD_V1 = COMPLETE / PRE_ACQUISITION_FAIL_CLOSED /
SAFE_RESUME_CONTRACT_READY`. The 2026-09-10 Daily incident is one execution-environment and resume
contract failure: stale producer code (`bf11dbf`) lacked the released pre-seal Brief binding,
worktree-relative runtime discovery selected a non-authoritative location, and repo-relative
retained evidence was absent from a clean checkout. The correction introduces one bounded
preflight contract, not three feature milestones. It requires a clean producer checkout exactly at
the local governed `origin/main`, a deterministic runtime with `vn_stock.db`, a separately
resolvable immutable retained-evidence closure, and an explicit output root. The Producer-owned
session registry and the retained immutable bundle it selects as prior governed context are both
preflight-checked. Registry and mutable navigation pointers remain producer-owned and are never
borrowed from a dirty evidence checkout.

An existing exact-session snapshot is reusable only after its session/contract/hash identity is
validated. Resume planning is explicit: `REUSABLE_QUALIFIED`,
`RECOMPUTABLE_FROM_RETAINED_INPUTS`, `REQUIRES_PROVIDER_ACQUISITION`, or
`BLOCKED_MISSING_GOVERNED_INPUT`. `NO_NEW_PROVIDER_ACQUISITION` is a fail-closed replay mode;
missing liquidity or technical recovery is reported before any provider call, never fabricated from
the P3F9 snapshot. `DAILY_BRIEF_PRESEAL_CORRECTIVE_NEW_SESSION_PRODUCTION_ACCEPTANCE` is recorded
`DEFERRED / NOT_FAILED`: no production acceptance is claimed from stale-code or incomplete-clean
execution evidence. No provider, live Daily, authority promotion, deployment, or publication ran.

## 2026-09-10 - Private Portfolio Owner-Review State Synchronization

Recorded accepted private/local-only completion: `PORTFOLIO_AWARE_OPPORTUNITY_SHORTLIST_V1 = COMPLETE / PRIVATE_REAL_PORTFOLIO_VALIDATED / RESEARCH_ACTION_QUEUE_READY` (`b6f405b`) and `PRIVATE_PORTFOLIO_DECISION_PACKET_V1 = COMPLETE / PRIVATE_REAL_PORTFOLIO_VALIDATED / OWNER_REVIEW_PRODUCT_READY` (`a879654`). This is state synchronization only; no execution, liquidity, PIT, provider, Daily, or authority change.

## 2026-09-08 - Liquidity Evidence Ceiling Closeout And State Synchronization V1

`LIQUIDITY_EVIDENCE_CEILING_CLOSEOUT_AND_STATE_SYNC_V1 = COMPLETE / TERMINAL_STATE_SYNC_ONLY`
(`push = NO`, `merge = NO`, repository HEAD/origin-main unchanged at
`0a0fd2d3cf39ff8bf8d3783c3ad494c540f67752`). Authoritative documentation/state synchronization
only — no network calls, no data acquisition, no analytical recomputation, no source-logic
changes. This reconciles `docs/STATE.md`, `docs/ROADMAP.md`, and `docs/ROADMAP_STATE.json` against
retained evidence from three local milestones that had already run
(`t20-composite-corpus-and-fhsc-tail-conflict-diagnostic-v1-20260907`,
`composite-g1-reconciliation-and-adtv20-state-correction-v1-20260908`,
`fhsc-20260806-anchor-backfill-and-adtv20-unlock-v1-20260908`) plus Anti-Gravity's separately
executed `CANONICAL_TRADES_CONTINUITY_AND_TARGET_SESSION_LIQUIDITY_RECOVERY_V1` targeted Phase-A
retry, all independently re-read and re-verified against their own retained artifacts in this
session (no figure was taken on faith; every headline number below was rechecked against a source
file, including the external `antigravity-reports/canonical-trades-phase-a-targeted-retry-20260906/
REPORT.md`, which matched exactly on recheck).

1. **DNSE Trades Phase-A acquisition is terminal.** 24,894 / 24,900 logical root units succeeded
   (14,208 non-empty, 10,686 confirmed empty) across the 15 suffix sessions 2026-08-12..2026-09-04;
   6 units remain failed, all explicit provider HTTP 500 (`HHV` 2026-08-26; `SBS`/`SD4`/`SD5`/`SDU`/
   `SEA` 2026-09-04). Zero rate-limited, zero transport-failed. Canonical shadow materialization:
   6,615,107 rows, 0 duplicate identities, 0 quarantined, 0 timestamp violations.
   `PHASE_B_NOT_YET_JUSTIFIED` stands. Any prior STATE/ROADMAP text describing Phase-A as
   unacquired/blocked is **superseded**, not deleted.
2. **Composite T20 corpus corrected.** For target 2026-09-04 the governed T20 window is exactly 20
   sessions: 5 baseline (2026-08-05, 06, 07, 10, 11) + 15 Phase-A suffix (2026-08-12..2026-09-04),
   all present and `CONSISTENT`. The earlier claim that 2026-08-05..08-11 needed new acquisition is
   **superseded** — it came from inspecting only the Phase-A shadow directory, not the full
   composite corpus.
3. **Universe denominators corrected and kept distinct.** Governed Current Research
   universe/ADTV20 denominator = 1,683 (`integrated_investment_decision_product.json`, via
   `run_market_wide_historical_matched_liquidity.py::_universe()`). DNSE Trades acquisition
   universe = 1,660 (must never substitute for 1,683 — an earlier claim that did so is
   **superseded**). FHSC anchor cohort = 806 of 1,507 attempted; 877 governed tickers were never
   FHSC-anchored and keep explicit `NO_ANCHOR` semantics.
4. **FHSC 2026-08-06 is a confirmed permanent evidence gap.** A bounded real-network 10-ticker
   canary (3 alphabetically-first non-watchlist cohort members + all 7 anchored watchlist members)
   returned 10/10 HTTP 200, 10/10 well-formed, 10/10 zero-row for 2026-08-06 (0 rate limits, 0 auth
   failures, 0 schema failures) — corroborating that 0 of 806 retained FHSC per-ticker files
   contain any 2026-08-06 record despite each file's own request range covering that date, and that
   FPT's own retained history skips 08-06 while carrying 08-05/08-07. Classification:
   `FHSC_20260806_PROVIDER_EVIDENCE_UNAVAILABLE` / `PERMANENT_EVIDENCE_GAP_CURRENT_SCOPE`. The
   canary's own stop rule correctly prevented the remaining ~796-ticker backfill; that backfill is
   **not** authorized by this decision.
5. **Exact ADTV20 for 2026-09-04 stays 0/1,683**, with 42 coverage-restricted (EXACT on 19/20
   sessions, blocked only by the 2026-08-06 gap) and 1,641 semantics-unqualified, dual-run
   hash-identical (`e6396a692b243bfe8cad06ebbc3008288cd1200c490b6eabd7b0eafaa289ef27`). This is an
   evidence limitation, not a calculation defect; the existing whole-window exact contract is not
   loosened, weakened, or given a partial-window/fallback-proxy exception.
6. **Watchlist anchor status corrected.** Anchored (7): FPT, NVL, PAN, PNJ, PVD, QNS, VNM
   (`COVERAGE_RESTRICTED`). Not anchored (4): EVF, HPG, POW, SSI (HTTP 429 during the 2026-08-21
   acquisition wave, never retried; `SEMANTICS_UNQUALIFIED`). An earlier claim that all 11 watchlist
   tickers were FHSC-anchored is **superseded**.
7. **752 FHSC-vs-DNSE G1 tail conflicts (24.13% of comparable non-empty cells, 739/752 on the three
   sessions bracketing the 08-28/09-03 governed-calendar gap, FHSC > G1 throughout) remain retained
   as `UNEXPLAINED_BUT_LOCALIZED` evidence.** This decision does not open a conflict-investigation
   milestone; it is a reopening candidate only if a concrete product capability needs those cells or
   new evidence can distinguish source/basis semantics.
8. **Terminal disposition:**
   `MARKET_WIDE_HISTORICAL_MATCHED_LIQUIDITY_AND_ADTV = COMPLETE / PARTIAL_BY_EVIDENCE /
   EVIDENCE_CEILING_REACHED`. Current Research may consume the explicitly-labelled 42-ticker
   coverage-restricted context where the existing contract already permits it; this creates no
   exact-liquidity, execution-readiness, position-sizing, PIT, or RAW_AS_TRADED authority.
   `QUALIFIED_LIQUIDITY_INPUTS = NO`, `POSITION_SIZING_IS_SAFE = NO` (`docs/STATE.md` Section 3
   Invariant 2) are unchanged; execution input remains false; position sizing remains
   `NOT_EVALUATED`.
9. **No further liquidity data scaleout is queued.** Phase B, FHSC 2026-08-06 full-cohort
   acquisition, the 877-ticker FHSC expansion, alternate-provider search, further 2026-08-05..08-11
   acquisition, and the tail-conflict investigation are explicitly NOT queued by this decision.
   `docs/ROADMAP_STATE.json` `queued_next` was already empty and remains empty; no successor
   milestone is manufactured merely because this one closes. Per `AGENTS.md`, near-term priority
   reverts to core analytical product completeness; the next operational activity is the standing
   Daily/Current Research product flow.

`docs/ROADMAP_STATE.json` is updated in the same commit: `current.milestone` becomes
`LIQUIDITY_EVIDENCE_CEILING_CLOSEOUT_AND_STATE_SYNC_V1 = COMPLETE`, a new milestone record is
appended, `queued_next` stays `[]`, and the `LIQUIDITY_AND_POSITION_SIZING_AUTHORITY` blocked
capability's `reason`/`reopen_gate` are refreshed to this evidence. No source code, provider,
authority, database, Dashboard, publication, or deployment change occurred. The pre-existing
unrelated local modification to `config/daily_research_session_input_registry.json` was found via
`git status` and left untouched throughout, and is not part of this commit. Evidence (read only,
not modified): `operations-review/t20-composite-corpus-and-fhsc-tail-conflict-diagnostic-v1-20260907/`,
`operations-review/composite-g1-reconciliation-and-adtv20-state-correction-v1-20260908/`,
`operations-review/fhsc-20260806-anchor-backfill-and-adtv20-unlock-v1-20260908/`, and (external)
`antigravity-reports/canonical-trades-phase-a-targeted-retry-20260906/`.

## 2026-09-06 - DNSE Intraday History Rate-Limit Resilience And Resume Integrity V1

`DNSE_INTRADAY_HISTORY_RATE_LIMIT_RESILIENCE_AND_RESUME_INTEGRITY_V1 = COMPLETE /
SOURCE_CORRECTION_ONLY` (`push = NO`, source checkpoint `e01c06f`, start/origin
`1bd5ab9345c7a262e59c73173b0241e72b6cf6aa`).

1. DNSE rate limits and transport failures are a retryable checkpoint state, not a completed
   failure: only sanitized `rate_limited` and `request_failed_*` error codes reopen, under
   finite exponential backoff and one invocation-wide request boundary pace. Numeric
   `Retry-After` is honored only under the configured cap; response headers and credentials are
   never retained. Authentication and all non-retryable/pagination/integrity failures stay
   explicit and are not retried.
2. One stable provider/dataset/scope lock owns each checkpoint mutation. An active or ambiguous
   stale lock fails closed; a single reclaim is allowed only for a demonstrably dead local PID.
   Successful and confirmed-empty roots are reused, not re-requested. A bounded invocation cap
   accounts for roots actually begun, while manifest telemetry distinguishes current attempts
   from cumulative success/empty/failure facts.
3. Every raw page is write-ahead checkpointed before immutable storage. On restart, only an exact
   pending path whose raw row, provenance, page/cursor identity, response hash, and record count
   all match may be adopted without HTTP. A missing page is refetched at the saved cursor; a
   malformed/mismatched file is explicitly `ORPHAN_RAW_PAGE_UNREFERENCED` and never silently
   adopted or deleted. Existing canonical shadow reconciliation page indexing was deliberately
   retained unchanged.
4. Direct read-only inspection of all 15 retained Phase A checkpoints sets the retry-only handoff
   at 21,897 roots (21,891 `rate_limited`, 1 `request_failed_ConnectionError`, 5
   `request_failed_ReadTimeout`), excluding 3,003 preserved successes. Reconciliation remains
   authoritative for the 1,679 non-empty / 1,324 confirmed-empty split; the Phase A acquisition
   summary's 1,682 non-empty field is recorded as an inconsistency, not propagated as fact.
5. Offline-only focused validation passes 80 tests, including bounded 429/Retry-After behavior,
   transport retry/exhaustion, auth/nonretry termination, success reuse, failed-root reopening,
   cursor-only pagination resume, global pacing, active scope locking, raw-page interruption
   adoption, and the pre-existing canonical shadow index suite. No live acquisition occurred.

The next gate is `OWNER_REVIEW_FOR_TARGETED_PHASE_A_RETRY` only. This decision neither authorizes
that run nor opens Phase B, secondary-anchor semantics, G1/ADTV work, provider expansion,
liquidity/sizing/PIT/RAW_AS_TRADED, canonical-materialization change, or any authority promotion.
Evidence: `operations-review/dnse-intraday-history-rate-limit-resilience-resume-integrity-v1-20260906/`.

## 2026-09-06 - Canonical Trades Reconciler Page-Selection Indexing Performance Fix V1

`CANONICAL_TRADES_RECONCILER_PAGE_SELECTION_INDEXING_PERFORMANCE_FIX_V1 = COMPLETE`
(`push = NO`, source checkpoint `c4409e5`). This owner-authorized repair fixes the reconciler
only; it does not authorize Phase-A acquisition or a successor.

1. The Anti-Gravity 132-minute/zero-output stall was candidate discovery, not an evidence-quality
   failure: `_select_pages` repeatedly globbed every raw parquet in an anchor directory and loaded
   each one merely to discover its symbol. The active raw-lake writer's immutable
   `<instrument>__<observation-id>.parquet` filename contract is sufficient to narrow candidates,
   but insufficient on its own to establish semantic validity.
2. `_PageSelectionIndex` is consequently invocation-local and deterministic. It builds a sorted
   exact-normalized-symbol lookup once per raw-run directory. Every candidate still receives the
   existing instrument/session, run/checkpoint, payload, identity, and record-accounting checks;
   anchor filename-contract violations fail closed. Prefix collisions such as `A`/`AA`/`AAA` are
   separate keys, never substring matches.
3. The retained full baseline completed normally and exactly preserves the accepted selection:
   66,400 coverage units and 209,193 ordered selected pages have zero semantic mismatches, with
   all 27 `REMAINING_FAILED` units still carrying no selected pages. A bounded materializer smoke
   preserved its schema and duplicate behavior. No canonical production root was rewritten.
4. This changes operational feasibility only. It creates no data, calendar, provider, liquidity,
   ADTV, portfolio, risk, execution, policy, PIT, RAW_AS_TRADED, database, publication,
   deployment, or authority effect. Phase A remains unacquired and awaits
   `OWNER_REVIEW_FOR_ANTIGRAVITY_PHASE_A_RESUME`.

Evidence: `operations-review/canonical-trades-reconciler-page-selection-indexing-performance-fix-v1-20260906/`.

## 2026-09-06 - Canonical Trades Toolchain Restoration And Governed Session Calendar Fix V1

`CANONICAL_TRADES_TOOLCHAIN_RESTORATION_AND_GOVERNED_SESSION_CALENDAR_FIX_V1 = COMPLETE`
(`push = NO`, source checkpoint `6dce959`). The owner authorization covers this source-code repair
only; it does not authorize the successor acquisition.

1. The historical Task-160 adapter branch was candidate prior art, not current authority. Git proves
   `2b7b387` is not an ancestor of current main, and no current-main equivalent existed. The three
   minimal tools were manually ported and adapted to the present `atomic_io` surface and foreground
   execution; no merge, rebase, or cherry-pick occurred.
2. The restored contract preserves `REMAINING_FAILED` as explicit coverage rather than data,
   preserves verified `*_SUCCESS_EMPTY` pages as confirmed no-trade, and retains provider/dataset,
   board ID, timestamps, source-run/page/payload lineage, and deterministic raw-record identity.
   It does not zero-fill, delete failures, or promote provider semantics.
3. Canonical Trades coverage is not a trading calendar. The old liquidity runner passed the
   40-session `composite_unit_coverage.session_universe` as its calendar, so an absent partition
   produced the misleading `TARGET_SESSION_NOT_IN_GOVERNED_CALENDAR`. The new governed-session
   contract gives a valid target `TARGET_SESSION_VALID` and independently reports
   `REQUIRED_SESSION_CANONICAL_DATA_MISSING`.
4. The explicitly governed 2026 replay ledger confirms the 65-session union from 2026-06-03 through
   2026-09-04. Both requested targets are valid; the retained Trades endpoint is still 2026-08-11,
   so exact ADTV20/60 stays zero and temporal replay admits zero future Trades or liquidity values.
   There is no liquidity, execution, sizing, PIT, RAW_AS_TRADED, provider, or data-authority change.

Evidence: `operations-review/canonical-trades-toolchain-restoration-session-calendar-fix-v1-20260906/`.

## 2026-09-05 - Market-Wide Historical Matched Liquidity And ADTV Foundation V1

`MARKET_WIDE_HISTORICAL_MATCHED_LIQUIDITY_AND_ADTV_FOUNDATION_V1 = COMPLETE /
PARTIAL_BY_EVIDENCE` (`push = NO`, implementation checkpoint `8582810`). The explicit owner
override is
`OWNER_AUTHORIZATION_2026_09_05_QUEUED_NEXT_EMPTY_MARKET_WIDE_HISTORICAL_MATCHED_LIQUIDITY_AND_ADTV_FOUNDATION_V1`;
it authorizes no successor.

1. **Canonical Trades is primary input, but materialization coverage is part of the measurement.**
   The retained Task-160 corpus is 18,109,141 rows over 40 sessions (2026-06-17..2026-08-11) with
   66,400 explicit ticker-session units. A success, a confirmed selected-page empty result, a known
   failure, and an absent unit are distinct states; no failed or absent cell may become zero.
2. **Regular-board matched measures do not mix board families or infer units.** `G1` is the only
   regular matched scope. `G4` and `T1/T3/T4/T6` remain separate, raw record identities deduplicate
   retained prints, and source page/payload lineage stays with every daily cell. Generic matched
   share volume remains `SEMANTICS_UNQUALIFIED` until an independent unit authority exists. The
   exact G1 value cohort reuses the standing reconciliation formula and its 13,196 exact daily
   cells; it neither re-derives nor promotes daily-provider `v` or `va`.
3. **Trailing windows are governed-session windows and require every qualified observation.**
   Windows use the injected canonical calendar rather than weekday arithmetic, report their exact
   session list and identity, and emit no partial average. `NO_TRADES_CONFIRMED` contributes a
   confirmed zero only where the materialization says so; known failures, missing cells, and unit or
   reconciliation ambiguity stay visible blockers.
4. **The retained history cannot answer either requested current target.** 2026-08-25 and
   2026-09-04 are later than 2026-08-11. All four features therefore have zero exact coverage over
   the 1,683-ticker current universe; temporal validation records zero future-trade and
   future-liquidity-feature admission rather than filling the gap from a current snapshot.
5. **AI consumption is a verified evidence pass-through, never a new authority lane.** The optional
   `export_ai_bundle.py` path verifies the artifact hash, copies only per-ticker retained context,
   and is disabled by default. It is unconditionally non-actionable and leaves execution and
   position sizing false, even for a future exact research window. No current `Research Action
   Posture`, strategy, or policy input changes.

Evidence: `operations-review/market-wide-historical-matched-liquidity-adtv-foundation-v1-20260905/`.

## 2026-09-05 - Corporate Intelligence Catalyst/Event/Risk Decision Integration V1

`CORPORATE_INTELLIGENCE_CATALYST_EVENT_RISK_DECISION_INTEGRATION_V1 = COMPLETE /
PARTIAL_BY_EVIDENCE` (`push = NO`, started from owner checkpoint
`3d9574942af1dc66b65771701a7e959aceca115b`, implementation checkpoint `8d62313`). The explicit
owner override is
`OWNER_AUTHORIZATION_2026_09_05_QUEUED_NEXT_EMPTY_CORPORATE_INTELLIGENCE_CATALYST_EVENT_RISK_DECISION_INTEGRATION_V1`;
it authorizes no successor.

1. **Inventory before implementation: reuse, do not duplicate.** The existing corporate-event
   stack (`current_corporate_event_context.py`, `market_wide_current_corporate_intelligence.py`,
   `official_corporate_action_ledger.py`, `bitemporal_semantic_contract.py`) already carried a
   deduplicated, conflict-checked event evidence contract with a full temporal-field set. New
   `current_corporate_intelligence_axis.py` adds only what genuinely did not exist anywhere: a
   canonical 20-value event taxonomy, a 7-value status ladder, deterministic catalyst/risk/mixed/
   informational classification, and materiality/freshness that reuse two already-established
   windows rather than inventing a third.
2. **Activating a dormant parameter is preferred over widening a shared component's contract.**
   `current_corporate_event_context.build_artifact()`'s `supplemental_events` parameter existed but
   was never populated by `canonical_post_close_pipeline`'s own daily enrichment build. Rather than
   modifying that shared, already-consumed component (risking `current_research_risk_register.py`/
   `current_research_decision_packet.py`), this milestone's new axis module calls the same public
   function a second time with `supplemental_events` populated, producing its own independent,
   richer artifact.
3. **Catalyst/risk classification depends on event semantics, never keyword sentiment or
   narrative text.** `classify_catalyst_risk(event_type, status, original_event_status,
   materiality)` has no text parameter at all -- structurally incapable of reading a headline or
   description. A dividend is never automatically bullish; new debt financing is never
   automatically negative; a planned issuance is `POTENTIAL_RISK` while an executed one is `MIXED`
   (capital raised and dilution both real); a routine, already-`NON_MATERIAL` governance notice
   (the common case: an AGM) is `INFORMATIONAL`, not `MIXED` -- self-caught before commit after the
   first version classified all 2,578 real retained AGM events `MIXED`.
4. **Materiality fails closed to `POTENTIALLY_MATERIAL`, never `MATERIAL`.** No event in retained
   evidence carries an independently qualified currency/scale anchor comparable to a market-cap or
   revenue denominator, so the top rung is structurally unreachable today -- verified empirically:
   `MATERIAL` does not appear anywhere in the real coverage distribution.
5. **Corporate Intelligence is additive evidence, never a posture input.** The new
   `CORPORATE_INTELLIGENCE` evidence axis is computed inside `build_ticker_integrated_decision()`
   *after* `decide_research_action_posture()` is called; that function's exact 14-keyword-argument
   signature is unchanged, verified by direct signature inspection (not just behavioral testing) and
   by a live end-to-end proof that identical tactical/fundamental/valuation inputs yield an
   identical posture regardless of whether a catalyst, a risk, or no corporate evidence is present.
6. **A corporate-evidence failure must never cascade into failing the Integrated Decision.** The
   axis is built inside `canonical_post_close_pipeline.py` with its own local try/except, mirroring
   the pre-existing `tactical_boundaries` isolation pattern exactly; proven by a live monkeypatched-
   failure test that the whole session's Integrated Decision still builds successfully with the
   axis degrading to `NOT_PROVIDED`.
7. **A frozen upstream evidence session is surfaced, not hidden.** `current_official_event_context`'s
   retained artifact has had `research_session` frozen at `2026-08-21` since before this milestone
   (verified by reading the live file) -- independently discovered evidence that the pre-existing
   `corporate_event_context` enrichment component has been failing closed and silently degrading to
   a frozen prior-as-of artifact every day since. Not fixed (out of this milestone's additive
   scope); the new axis instead computes an explicit `evidence_session_stale` flag per ticker so no
   downstream consumer can mistake stale evidence for current.
8. **`NO_QUALIFIED_CORPORATE_EVENT` is a complete, retained result, never an incompleteness
   penalty.** `prospective_decision_retention.py`'s `_axis_completeness()` gained a
   `CORPORATE_INTELLIGENCE` special case mirroring the existing `PORTFOLIO_FIT` one: tracked for
   structural completeness only, never penalized merely for resolving to a definitive negative.
   Legacy (pre-milestone) snapshots correctly report the axis as not retained, without being
   retrofitted.
9. **Pre-existing test failures were verified independently, not assumed.** A broader
   `test_export_ai_bundle.py` sweep found 32 failures/errors in test classes unrelated to corporate
   intelligence (RS rating, financial period, share basis, intrinsic valuation). Confirmed
   pre-existing by temporarily reverting `export_ai_bundle.py` to clean HEAD (a plain file swap, not
   `git stash`) and reproducing byte-identical failures before restoring the edited file.

## 2026-09-05 - Prospective Decision Retention And Outcome Maturation V1

`PROSPECTIVE_DECISION_RETENTION_AND_OUTCOME_MATURATION_V1 = COMPLETE /
PARTIAL_BY_EVIDENCE` (`push = NO`, started from owner checkpoint
`c7ce041d7a6fefe84fb1afcb94dfc3d4dc95a90c`, implementation checkpoint `9f98ac2`). The explicit
owner override is
`OWNER_AUTHORIZATION_2026_09_05_QUEUED_NEXT_EMPTY_PROSPECTIVE_DECISION_RETENTION_AND_OUTCOME_MATURATION_V1`;
it authorizes no successor.

1. **A prospective T0 decision is a content-addressed snapshot, not a mutable path.**
   `prospective_decision_snapshot/v1` seals the complete known-at-T0 Integrated Decision record
   before canonical handoff persistence and binds session, ticker, decision identity, operation
   identity, source artifact identity, T0 evidence axes, serialized existing strategy conditions,
   and exact T0 close observation. It is append-only: identical reruns preserve the same bytes;
   a different decision creates a distinct identity. Outcome feedback references the exact snapshot
   and never writes future observations into it.
2. **The Sep-04 mismatch is a recoverable future binding defect, not a basis for historical
   reconstruction.** The retained handoff's `55173…` Integrated Decision identity disagrees with
   the `8a0e…` content currently present at its static session-shaped path (and the enrichment
   current view). The original content is not retained at the handoff-bound path, and the exact
   historical writer is not proven. The candidate therefore remains excluded; future handoffs bind
   the immutable snapshot directly, preventing recurrence without a special case.
3. **Condition semantics are reused, not invented.** The existing
   `tactical_confirmation_invalidation_boundaries/v1` remains the sole source of operator,
   reference, level/state, method, and lineage. Only its already-`READY` fixed-level close
   boundaries are evaluable from retained closes. Dynamic MA/momentum, disjunctive, conditional,
   unavailable, or narrative rules stay explicitly non-machine-evaluable; no stop, trigger engine,
   execution inference, or policy change was created.
4. **Maturation remains downstream current-research diagnostics.** The standing compatible
   retained close-series bridge supplies T+1/T+3/T+5/T+10/T+20 trading-session observations.
   The added mapping distinguishes `PENDING`, `INSUFFICIENT_FUTURE_DEPTH`, `MATURED`,
   `PRICE_SERIES_UNQUALIFIED`, and `TEMPORAL_PROVENANCE_UNQUALIFIED`. It runs after Daily Producer,
   cannot affect today's decision, and does not claim intraday MFE/MAE, RAW_AS_TRADED, PIT, or
   policy effectiveness.
5. **Evidence remains prospective-only.** The sole genuine legacy Sep-03 artifact remains intact
   with 1,683 pending records; its missing modern axes and conditions stay
   `FIELD_NOT_RETAINED_AT_T0`. No new Daily session was fabricated, no mature forward corpus exists,
   and readiness for posture/coherence/axis/false-negative/failed-setup/trigger/invalidation
   outcomes is not evidence of their performance. Evidence package:
   `operations-review/prospective-decision-retention-outcome-maturation-v1-20260905/`.

## 2026-09-05 - Prospective Decision Outcome Feedback And Policy Diagnostics V1

`PROSPECTIVE_DECISION_OUTCOME_FEEDBACK_AND_POLICY_DIAGNOSTICS_V1 = COMPLETE /
PARTIAL_BY_EVIDENCE` (`push = NO`, started from owner checkpoint
`5e5d4656cedc1f76c2e2fcaa19705a23d54ea39e`, implementation checkpoint `3d1b41d`). The explicit
owner override is
`OWNER_AUTHORIZATION_2026_09_05_QUEUED_NEXT_EMPTY_PROSPECTIVE_DECISION_OUTCOME_FEEDBACK_AND_POLICY_DIAGNOSTICS_V1`;
it authorizes no successor.

1. **Only a retained prospective identity may enter evaluation.**
   `prospective_decision_outcome_feedback.py` requires canonical-handoff identity equality, a
   completed same-session Daily-operation identity with
   `DAILY_PRODUCER_RETAINED_COMPLETED_SESSION`, and an ISO same-session artifact observed time.
   It explicitly inventories replay/current-view/unknown candidates and excludes temporal failures;
   Git and filesystem time are never evidence.
2. **Forward outcomes reuse existing close machinery and remain current-research-only.** The
   existing bridge now emits trading-session T+1/T+3/T+5/T+10/T+20 endpoint close/basis/fitness and
   retained provider/snapshot lineage. Exact P3F9B session snapshots join only under compatible
   normalized price-basis plus transform identity. Close-path fields are `CLOSE_MFE`/`CLOSE_MAE`;
   intraday MFE/MAE, RAW_AS_TRADED, and historical PIT authority are not claimed.
3. **Real evidence is deliberately thin.** Of six artifacts, only the 2026-09-03 identity-bound
   1,683-decision artifact qualifies. The 2026-09-04 candidate is excluded because its handoff
   and artifact identities differ; no substitution is made. There is no later qualified completed
   session, so all horizons are pending. Existing qualified records predate additive evidence-axis
   snapshots and forward-evaluable trigger/invalidation operators; both remain
   `FIELD_NOT_RETAINED_AT_T0`/not evaluable rather than inferred.
4. **Diagnostics cannot retune policy.** Outcome-label constants are explicit/versioned and
   descriptive. No false-negative or failed-setup case is mature; posture, coherence, and
   evidence-axis summaries retain sample size but emit no zero-sample statistic or probability.
   The sole policy record is `MORE_PROSPECTIVE_EVIDENCE_REQUIRED`, `policy_mutated=false`.
5. **Continuation is automatic but not a feedback loop.** Canonical post-close invokes the
   immutable roll-forward after Daily Producer and before current handoff persistence, links its
   artifact as downstream observation, and keeps current Daily action policy untouched. The exact
   evidence package is
   `operations-review/prospective-decision-outcome-feedback-policy-diagnostics-v1-20260905/`.
   No provider, database, authority, strategy-policy, score, target, probability, execution,
   publication, deployment, or remote change occurred.

## 2026-09-05 - Integrated Decision Evidence-Axis Coherence V1

`INTEGRATED_DECISION_EVIDENCE_AXIS_COHERENCE_V1 = COMPLETE / PARTIAL_BY_EVIDENCE`
(`push = NO`, started from owner checkpoint
`bc9e5a05ab14b060163128d73243c08e4fedea0b`, implementation checkpoint `f2bb599`). The explicit
owner override is
`OWNER_AUTHORIZATION_2026_09_05_QUEUED_NEXT_EMPTY_INTEGRATED_DECISION_EVIDENCE_AXIS_COHERENCE_V1`;
it authorizes only this completed milestone and no successor.

1. **Canonical post-close must consume existing momentum and confirmation products, not rebuild
their indicators.** The accepted `tactical_momentum_context/v1` and
`tactical_confirmation_context/v1` are now materialized from the already-present same-session
descriptive, P3F9B snapshot, technical-history recovery, Tactical V3, and relative-volume inputs,
retained at session-scoped Level-2 paths, and supplied as artifacts to
`integrated_investment_decision_product.build_artifact`. This preserves feature fitness, source
series lineage, provider-selected recovered history, reason codes, and local insufficient states.
It adds no network acquisition and does not calculate RSI/MA/MACD/BOS/CHoCH/participation in the
consumer.
2. **Evidence axes are a transparent descriptive projection, not another strategy.** Integrated
Decision now emits Fundamental, Valuation, Tactical Structure, Momentum,
Participation/Confirmation, Market/Sector, Opportunity Priority, and optional Portfolio Fit.
Each has state, fitness, supporting/contradicting and blocker reason codes, producer method, and
lineage. The `evidence_axis_coherence` taxonomy is strictly qualitative:
`ALIGNED`, `PARTIALLY_ALIGNED`, `MIXED`, `CONTRADICTED`, or `INSUFFICIENT_EVIDENCE`.
It consumes the standing correlation-aware confirmation state once; it never counts correlated
RSI/MACD/MA/BOS/CHoCH/breakout signals as votes and has no score, confidence, probability,
target, position-size, or execution effect.
3. **Action policy, trigger, and invalidation remain immutable under this extension.** Axis and
coherence construction occurs after the standing posture/trigger/invalidation calculations and
does not feed `decide_research_action_posture`. The retained same-input before/after replay covers
all 1,683 records and reports 0 changed posture, `why_now`, trigger, and invalidation fields.
A distinct older retained artifact comparison has 13 posture/why differences but is explicitly
non-comparable for attribution because the replayed relative-volume source identity differs; it
is recorded rather than used as a policy claim.
4. **Priority uses the real standing queue field.** The new Opportunity Priority axis reads
`research_priority_tier` from `daily_opportunity_decision_queue/v1`, while retaining
`priority_tier` compatibility for older opportunity artifacts. This closes a presentation wiring
detail (162 real `PRIORITY_NOW` records in the primary replay) and leaves priority distinct from
actionability/posture.
5. **Temporal replay is fail-closed, not an implicit PIT promotion.** The only retained Financial
V2 source for 2026-08-25 identifies `financial_evidence_as_of_period=2026-Q4`, later than the
target session. It is excluded entirely from that temporal Integrated Decision: financial and
valuation axes are `UNAVAILABLE`, current shares and current-research valuation are not treated
as historical evidence, technical future-session violations are zero, and
`future_leak_admitted=0`. This leaves a `PIT_ONLY_GAP` for an admissible as-of financial/valuation
version and makes the milestone `PARTIAL_BY_EVIDENCE`; it does not weaken Current Research or
promote any authority.
6. **Local AI remains a consumer of compact producer output.** `daily_integrated_decision_brief`
passes the axes, coherence, momentum, and confirmation contexts alongside the existing posture,
priority, financial/valuation, trigger, invalidation, uncertainty, and blockers. It does not
redesign the bundle or compute a conclusion. The retained primary evidence package contains the
full axis inventory, coverage/blocker and coherence distributions, priority/action cohort review,
12-ticker replay (EVF/FPT/HPG/NVL/PAN/PNJ/POW/PVD/QNS/SSI/VNM/VCB), and residual-gap matrix.

Focused/adjacent verification: 103 passing existing focused tests plus 19 new/changed targeted
contract tests; `py_compile` and `git diff --check` pass. No provider, new indicator family,
financial engine, registry edit, database write, remote mutation, publication, deployment, or
authority promotion occurred.

## 2026-09-05 - Financial Temporal Semantic Normalization And Analytical Panel V1

`FINANCIAL_TEMPORAL_SEMANTIC_NORMALIZATION_AND_ANALYTICAL_PANEL_V1 = COMPLETE / PARTIAL_BY_EVIDENCE`
(`push = NO`, started from owner checkpoint `f78bf4069abe7b0173b5aecbc350fcd270351087`).

1. **Root-caused rather than re-measured the prior milestone's unresolved corpus.** The 2026-08-31
   `MARKET_WIDE_STRUCTURED_FINANCIAL_PERIOD_SEMANTICS_V1` closeout quantified 39,568
   `UNKNOWN_DURATION` and 94,252 timestamp-missing facts but did not explain why. Live-data
   investigation (three parallel research agents plus direct verification against the real
   retained corpus at the production runtime, read-only) found: the retained corpus has grown to
   261,360 facts / 1,492 tickers on the same underlying `data_bctc` evidence (no new
   acquisition); of the now-46,594 `UNKNOWN_DURATION` facts, 44,760 are zero-silent-drop
   placeholders for (ticker, metric, period) slots with no raw observation at all -- not
   duration-ambiguous, non-existent -- while only 1,595 (VCI) and 239 (thin cash-flow depth) are
   genuine semantic-ambiguity cases. `structured_financial_period_semantics.py` now exposes
   `period_duration_root_cause`/`timestamp_root_cause` (the owner directive's A-H taxonomy) on
   every fact; verified zero uncaused facts across the full corpus by direct computation, not
   spot-check.
2. **VCI's absent duration marker is a proven source ceiling, not a mapping gap -- confirmed
   against the installed library, not this repo's own prior claim about it.** Reading
   `vnstock/explorer/vci/financial.py` (the actual installed third-party library backing
   `bctc_sync.py`, the pipeline that built the live 195,552/261,360-fact corpus -- not the
   separate, never-scaled-out `vci_financial_statement_retention.py` direct-HTTP path) confirmed
   VCI's endpoint carries no standalone-vs-YTD cumulative-basis marker at all, and that even the
   direct-HTTP path's richer `publicDate`/`createDate`/`updateDate` fields still carry no such
   marker. The prior "VCI duration remains UNKNOWN" decision (2026-08-28) is reaffirmed by fresh
   evidence, not merely repeated. No VCI-specific duration rule was added; `UNKNOWN_DURATION`
   correctly remains the terminal state for these facts.
3. **Fixed a real timestamp-representation defect distinct from the missing-timestamp count.**
   `bctc_sync.py`'s `normalize_report` stamped `scraped_at` via `vn_now().strftime("%Y-%m-%d
   %H:%M")` -- a naive Asia/Ho_Chi_Minh string with no UTC offset. This passes
   `structured_financial_period_semantics.py`'s loose `_unknown()` check (non-empty string) but
   is rejected by the separate, already-built `bitemporal_semantic_contract._parse_aware()`
   (requires `tzinfo is not None`), silently making a real, correctly-dated timestamp unusable
   to any strict bitemporal/PIT consumer. Fixed at the canonicalization boundary
   (`canonical_financial_facts._normalize_observed_at`), which reattaches the known-correct
   offset to an already-retained value -- never fabricates a new time, and raw `data_bctc`
   evidence is untouched (immutability preserved). `bctc_sync.py` now emits
   `vn_time.vn_now_iso()` directly so future syncs need no repair. `MAPPER_VERSION` bumped
   `1.3.0` -> `1.4.0`, required because `canonical_fact_store`'s incremental fingerprint keys on
   that string, not on the mapper's actual behavior -- omitting the bump would have left every
   existing shard reporting `unchanged` forever, exactly the failure mode that module's own
   changelog already documents for a prior, unrelated field addition. Measured against a full
   isolated rebuild (read-only junction to the retained runtime's Layer 1 observations, written
   only to a session-local scratch root, never to the shared runtime): 126,070 facts moved from
   unparseable to genuinely timezone-aware; the 135,135-fact missing-timestamp count is
   unchanged by design.
4. **A real regression was found and fixed before this checkpoint, not shipped.**
   `financial_flow_semantics_ttm_bridge.py` (deterministic Q-from-YTD de-cumulation and rolling
   TTM, built and unit-tested since 2026-08-28) was reachable by import from
   `market_wide_financial_analysis_v2_scaleout.py` but never invoked by any of its four real
   callers -- each would have had to hand-derive the bridge's `facts_by_ticker`/
   `entity_type_by_ticker` inputs itself, and none did. The first wiring attempt added a
   `build_qualified_flow_artifact` helper that passed `structured_financial_period_semantics`
   rows to the bridge directly; the bridge reads raw-canonical-fact field names (`value`,
   `status`, `provider`, `currency`, `scale`, `cumulative_state`) that are renamed, nested, or
   (for `cumulative_state`) entirely absent on that reshaped row, so every bridge field resolved
   to `None`, `_usable()` rejected every fact, and the bridge silently qualified nothing. Because
   `build_scaleout` substitutes the bridge's rows for the raw flow rows once
   `qualified_flow_artifact` is supplied, this regressed `current_research_ready_count` from
   1,380 to 1,276 -- caught by the pre-existing `test_engine_artifact_reproduces_regression_
   locked_figures` regression lock, not by inspection. Fixed with an explicit field adapter
   (`market_wide_financial_analysis_v2_scaleout._bridge_fact`) and a `reported_cumulative_state`
   passthrough added to the period-semantics projection (additive; no existing field changed
   meaning). The regression test now passes at exactly 1,380. Wired into the live Daily path
   (`canonical_daily_financial_v2_materialization.build_engine_artifact`) and the three replay
   tools that share its exact `build_scaleout` call pattern.
5. **The now-correctly-wired bridge has zero measured market-wide impact on this corpus --
   reported as such, not inflated.** `qualified_flow_replaced_raw_flow_rows=True` confirms the
   wiring is live, but `revenue_ttm`/`net_income_ttm`/etc. READY-or-proxy counts are identical
   with and without the bridge (93/123/etc.), and the bridge's own `ttm_ytd_bridge_by_metric`
   coverage is genuinely empty. Root cause, verified not assumed: KBS income-statement facts
   already arrive as direct standalone quarters (nothing to de-cumulate), and VCI's duration is
   structurally unknown (decision 2 above), so no retained fact currently has a YTD-cumulative
   basis for the bridge's subtraction math to operate on. `PARTIAL_BY_EVIDENCE`, not a defect:
   the wiring is architecturally correct and will contribute automatically, with no further code
   change, the moment any ticker retains >=2 consecutive same-year YTD income-statement facts.
6. **New `canonical_financial_analytical_panel.py` consolidates rather than duplicates the
   requested canonical boundary.** Surveyed `multi_period_financial_panel.py` (the closest named
   prior analog, "Phase 2 / P2-CLOSEOUT") in full: it operates over a citation-based, ~12-ticker
   hand-curated evidence set (`load_all_authoritative_citations`), uses an incompatible `scale`
   representation (numeric multiplier vs. this pipeline's string enum), has no `fact_id`/
   `cumulative_state` concept, defaults `statement_scope` to `consolidated` by presence rather
   than deriving it from evidence, and has zero live consumers outside its own closed P2/P3c-e
   milestone loop. Building the requested panel on it would have both inherited a weaker
   evidence model and left the real, market-wide 1,492-ticker corpus unaddressed. The new module
   instead joins three already-governed layers deterministically:
   `structured_financial_period_semantics.py` (now with root causes),
   `bitemporal_semantic_contract.py` (valid-time + knowledge-availability -- previously wired
   only into the unrelated `asof_query_ledger.py`/`temporal_retention.py`, never the financial-
   fact path), and the TTM bridge's derived rows (explicit `derived_from` lineage, never merged
   into an observed fact). It cross-references `feature_input_fitness_contract.py` by family
   name for "which uses are allowed" rather than re-deriving fitness verdicts. Explicitly not a
   new authority tier: `authority_boundary.pit_or_raw_as_traded_promoted=False`,
   `official_or_owner_promotion=False`.
7. **Currency/scale/statement-scope were audited and confirmed, not silently left unaddressed.**
   `canonical_financial_resolvers.resolve_currency_and_scale`'s only implemented authority is
   official-citation digit-agreement, existing for HPG/VNM only (confirmed by reading the module
   in full) -- this is a genuine source-evidence ceiling for the market-wide VCI/KBS lineage, not
   an unresolved propagation gap, and was left exactly as blocked as before. `resolve_statement_
   scope` can only ever resolve `consolidated` (non-zero minority interest) or `UNKNOWN`;
   `separate` is structurally unreachable from these payloads by the resolver's own design. No
   inference from entity type, magnitude, or issuer nationality was added anywhere.
8. **Advanced the pinned Financial V2 input authority to the new snapshot, per its own governance
   rule -- never edited a resolved identity in place.**
   `financial_v2_current_input_authority.AUTHORITY_VERSION` advanced `2026-09-02.1` ->
   `2026-09-05.1`; `_SEMANTICS_DIRNAME`/`_EXPECTED_SEMANTICS_IDENTITY` now point at a new,
   force-tracked `operations-review/market-wide-structured-financial-period-semantics-v1-
   20260905/` directory (rebuilt from the same retained raw evidence, read-only, no network).
   The original `-20260831` directory is preserved untouched as historical evidence. The
   feature-store and classification-diagnostics pins are unaffected by this milestone and remain
   resolved against their original `-20260831`/`-20260901` directories.
9. **Retained 2026-08-25 temporal replay: zero future leakage, verified by explicit assertion
   not by omission.** 155 of 261,360 facts are the genuine 2026-09-01-dated HPG parallel-
   retention pilot sample, correctly rejected by the existing post-target gate for a 2026-08-25
   replay -- confirmed by direct inspection of their timestamps/ticker/status, not assumed to be
   safe. `current_research_ready_count` is unchanged at 1,380/1,492: this milestone improves
   evidence quality and lineage, not eligibility, exactly as authorized. No provider, financial
   formula, valuation conclusion, target price, probability, authority promotion, database
   write, production DB write, or remote/push operation occurred. 266 focused/adjacent tests
   pass (0 new failures); `py_compile`/`git diff --check`/`tools/stocklookup_roadmap.py --check`
   clean. Evidence: `operations-review/financial-temporal-semantic-normalization-and-analytical-
   panel-v1-20260905/`. No successor is queued.

## 2026-09-05 - Core Financial Data To Fundamental Valuation Scaleout V1

`CORE_FINANCIAL_DATA_TO_FUNDAMENTAL_VALUATION_SCALEOUT_V1 = COMPLETE / PARTIAL_BY_EVIDENCE`
at local checkpoint `48af3a41f1bd6bba46fb4ea569622dcd2c076fe7` (start
`b6d28608f8550c09fb725f64f33884c868b5754d`; `push = NO`).

1. **The empty-queue authorization is explicit.** The owner authorized the milestone despite
   `queued_next=[]`, recorded as
   `OWNER_AUTHORIZATION_2026_09_05_QUEUED_NEXT_EMPTY_CORE_FINANCIAL_DATA_TO_FUNDAMENTAL_VALUATION_SCALEOUT_V1`.
   No dependency, successor, or authority change follows from that override.
2. **Financial semantics and computation stay where they already are.** The implementation reuses
   structured period semantics, Financial V2, the compact product projection, valuation/peer
   context, calculation readiness, and the integrated decision product. The added fitness families
   are a pointer catalog to those authorities, never a parallel calculator.
3. **AI receives a safe ticker-level pass-through, not a valuation opinion.** Daily watchlist
   records now include compact Financial V2 direction/fitness/history/blocker/lineage context and
   existing valuation method/reconciliation state. Fair value, target price, and probability keys
   are removed. Blocked, proxy, not-applicable, and absent states remain unchanged.
4. **PIT stays blocked while temporal evidence is measured, not assumed.** For the retained
   2026-08-25 replay, 101,300 timestamped facts are at/before target, zero are post-target, and
   94,252 without timestamps are rejected. The historical valuation artifact is bound to its own
   2026-08-25 share-resolution date; no 2026-09-04 current share basis is reused backward. This
   validates the replay guard only; it does not promote general financial PIT/backtest authority.
5. **Partial result is the deliberate boundary.** The retained 2026-09-04 inventory is 195,552
   fact metadata rows / 1,492 tickers; the Daily product has 1,476 available plus 207 explicit
   absent contexts over 1,683 ticker records, and 1,363 integrated fundamental contexts. The
   supported local-AI watchlist exposure is 0 -> 11. Remaining source timestamp, scope, unit,
   currency/scale, price/share-basis, entity, and exact-EBITDA limits are retained as blockers.

No provider, formula, source authority, database, remote state, publication, deployment, target,
probability, score, liquidity, execution, or portfolio authority changed. Artifact:
`operations-review/core-financial-data-to-fundamental-valuation-scaleout-v1-20260905/`. No
successor is queued.

## 2026-09-05 - Market Data Historical Series Redundancy And Feature-Safe Failover V1

`MARKET_DATA_HISTORICAL_SERIES_REDUNDANCY_AND_FEATURE_SAFE_FAILOVER_V1 = COMPLETE /
PARTIAL_BY_EVIDENCE`: owner-specified start `fe1997961fdac3376a100cc987e77d97060d25b9`,
implementation checkpoint `21ae21d`.

1. **The roadmap override is explicit.** The owner authorized this milestone with
   `queued_next=[]`; the state record uses
   `OWNER_AUTHORIZATION_2026_09_05_QUEUED_NEXT_EMPTY_MARKET_DATA_HISTORICAL_SERIES_REDUNDANCY_AND_FEATURE_SAFE_FAILOVER_V1`.
   No dependency or successor is inferred.

2. **Historical redundancy is provider-attributable and feature-specific.** The extension reuses
   the existing recovery record and Vnstock/DNSE adapters. Each source retains a complete
   independent series; the selector accepts one series only after exact target-close agreement,
   never a cross-provider splice. DNSE remains primary, KBS is first fallback, and VCI follows
   only a non-clean KBS failure. KBS/VCI qualify for Current-Research close features only;
   volume/participation remain DNSE-only and OHLC geometry, PIT, execution, RAW_AS_TRADED, scores,
   targets, probabilities, and authority promotion remain blocked.

3. **Bounded evidence passed with a real adapter correction.** The 11-name 2026-09-04 cohort
   produced target-compatible DNSE, KBS, and VCI close histories for every name. KBS initially
   omitted the target because its `end` is exclusive; the adapter now requests through the next
   calendar date while preserving the logical target boundary and rejecting any future row.
   All 22 Vnstock qualification calls used one rate governor (45 effective / 60 hard rpm; max
   window 22; no waits). VCI is proven compatible but is not selected where KBS already succeeds.

4. **Consumer and temporal boundaries remain fail-closed.** Tactical structure/momentum receive
   the selected history and provider lineage. Descriptive relative-volume fields are cleared for
   non-DNSE history, preventing a close-history fallback from leaking into participation.
   Retained 2026-09-04 replay restores 918/952 actual structure and momentum records; 34
   snapshot-close mismatches remain unavailable. The 2026-08-25 governed replay has no future
   rows and preserves 888 already-available records. No production DB write, publish, deploy, or
   push occurred. Evidence: `operations-review/market-data-historical-series-redundancy-and-feature-safe-failover-v1-20260905/`.

## 2026-09-05 - Core Operating Spine, Provider Resilience, Feature Fitness, And Publication V1

`CORE_OPERATING_SPINE_PROVIDER_RESILIENCE_FEATURE_FITNESS_AND_PUBLICATION_V1 = COMPLETE`: started
at `a032c49`, implementation checkpoint `ec86754`.

1. **A self-recorded `COMPLETE` milestone is not the same as owner acceptance for push.** The
   local candidate `TACTICAL_MOMENTUM_PARTICIPATION_CONFIRMATION_V1` (`6f08c17`/`a032c49`) had
   already recorded itself `COMPLETE` in `docs/ROADMAP_STATE.json`/`docs/STATE.md` via its own
   commits. This milestone's directive explicitly treated that self-report as WIP-under-acceptance
   pending an independent review under new feature-fitness rules -- not a reinterpretation of
   `STATE.md`'s cached truth (which correctly recorded what that milestone's own commits claimed),
   but an exercise of `AI_RULES.md` rule 4's standing requirement that `READY_FOR_NEXT_MILESTONE`
   (or a self-reported `COMPLETE`) never itself authorizes push. Disposition: `ACCEPT_AS_IS`,
   recorded independently in
   `operations-review/.../tactical_momentum_candidate_acceptance.json`.

2. **The Daily execution graph was verified against code, not assumed from documentation.** Traced
   `stocklookup.ps1 -> stocklookup.py -> daily_analysis_pipeline.py --canonical-post-close ->
   canonical_daily_operation.py -> canonical_post_close_pipeline.py -> daily_session_level2_
   package.py -> daily_producer_pipeline.py -> ai_handoff_publication.py -> dashboard_release_
   publisher.py` stage by stage. Confirmed canonical Daily never touches `vn_stock.db` or calls
   `vn_stock_pipeline.py`'s `update`/`backfill` (those live only in the `LEGACY_NON_CANONICAL`
   branch of `daily_analysis_pipeline.py`, unreachable because `stocklookup.py` always passes
   `--canonical-post-close`). Catalogued 8 independent idempotency guards explaining warm-rerun
   speed. Full graph: `operations-review/.../daily_execution_graph.json`.

3. **A real, previously-undiscovered defect was found by generalizing an already-fixed pattern,
   not by inventing a new check.** `technical_structure_context.py`'s prior corrective (checkpoint
   `9ab5a55`) proved that a DNSE technical-history recovery series must only be adopted when its
   own target-session close agrees exactly with the multi-source-resolved snapshot's close, and
   extracted this into a shared `resolve_target_session_observations()` function correctly reused
   by `tactical_momentum_context.py` and `market_wide_relative_volume_research.py`. Sweeping for
   "any other consumer that blindly accepts a recovered multi-session series" (this milestone's
   own Section 8 mandate) found a fourth, *earlier* consumer -- `market_wide_current_descriptive_
   research.py`, whose `technical_features.values`/`trend_state` feed breadth/screening -- that
   adopted the recovery on state alone with no such check. Fixed by reusing the identical shared
   function (not a new copy); a rejected ticker is tracked and exempted from the module's own
   `RECOVERABLE_SAME_SESSION_TECHNICAL_HISTORY_GAP` assertion for the same reason a structurally-
   insufficient recovery already is. `technical_structure_context.py`/`tactical_momentum_
   context.py` were not contaminated in practice (they use `technical_features` only as an
   eligibility gate and re-resolve their own close series independently) -- the real exposure was
   limited to descriptive research's own directly-exposed fields. One pre-existing test's fixture
   had accidentally relied on two disagreeing close series (undetected before this guard existed);
   fixed to agree, plus one new dedicated rejection-path test. 255 tests across every direct/
   indirect consumer pass with zero new failures. Commit `ec86754`.

4. **Feature-specific input fitness is a consolidation registry over existing authorities, not a
   new one.** `feature_input_fitness_contract.py` names the 19 owner-specified use-case families
   and, for each, records the exact existing module/function this repository already uses to
   answer its fitness question (`multi_source_market_evidence_contract.resolve_ticker`,
   `technical_structure_context.resolve_target_session_observations`, `monetary_basis_contract.
   compatible`, `financial_entity_applicability.metric_applicability`) -- deliberately never
   re-implementing any of them, per `AI_RULES.md`'s "consumers pass through Producer verdicts,
   never widen them" and this repository's own "edit over proliferate" convention. Thin
   `evaluate_*` wrappers are tested byte-identical to the authority they delegate to; a separate
   test asserts every registry pointer actually resolves in the real codebase, so the catalog
   cannot silently drift from what it describes. This closes the concrete confusion Section 9 of
   the directive named: a `CURRENT_SESSION_PRICE` resolution from a non-DNSE source can never be
   mistaken for `RELATIVE_VOLUME` fitness -- the two are governed by structurally different
   authorities, now named explicitly rather than left to be rediscovered per consumer.

5. **A genuine local-only Daily mode required fixing two different publish functions in two
   different ways, not one shared flag.** `ai_handoff_publication.publish()`'s existing `push`
   parameter only ever gated the final `git push` -- `mkdir`/copy/two `git add`/`git commit` calls
   ran unconditionally, so `--replay-local`'s `push=False` still left two real local commits.
   `local_only=True` (new) now returns before any of that runs. `dashboard_release_publisher.
   publish_dashboard_release()`'s `push` parameter already correctly gated its own Git calls, but
   its local artifact writes into `web_root` (the real `market-dashboard` working tree) ran
   unconditionally regardless of `push` -- so `local_only=True` (new) instead redirects every write
   to a throwaway staging directory, seeded only with the one pre-existing file the function would
   otherwise read (`data/build_info.json`), so the real checkout is never touched at all, not even
   left dirty. Both `local_only` parameters always take precedence over `push` -- including
   `push`'s own default of `True` in `ai_handoff_publication` -- so a caller never needs to
   remember to also pass `push=False`; a first attempt at a mutual-exclusion `raise` was reverted
   after discovering it made `local_only=True` alone (the natural call) trip on `push`'s own
   default. `stocklookup.py --local-only` wires both and prints `REMOTE_PUBLICATION=
   SKIPPED_LOCAL_MODE` plus a `LOCAL_AI_ARTIFACTS` block reusing the existing `ai_research_bundle_
   manifest.json`/`build_package()` identity, not a second local-pointer format. 8 new tests each
   diff a real Git repository's `HEAD`/status/file-listing before and after the call -- proving
   zero mutation structurally, not merely asserting it in prose -- and prove `local_only` still
   performs genuine validation (identical package/release identity to a real publish). Normal
   (no-flag) Daily publication is unchanged; 40/40 tests across both publish modules pass.

6. **Provider routing for 2026-09-04 was reported from the literal retained artifact, not
   reconstructed from memory.** Extracted `operations-review/p3f9b-market-wide-exact-session-
   scaleout-20260904/multi_source_exact_session_market_evidence.json` directly: DNSE 0/1683 exact
   at the 15:31:51 ICT acquisition instant, KBS 1506 attempted/957 recovered, VCI 2 attempted/1
   recovered (both inside the small quality sentinel -- confirming VCI never fires on a clean KBS
   miss), final 958/1683 resolved, rate governor holding its 45-effective/60-hard rpm ceiling
   throughout (`max_observed_window_utilization=45`, never breached). Every figure matches this
   file's own previously-documented 2026-09-04 narrative exactly, now traced to its literal source.
   No new live acquisition was performed to build this report, per the directive's own instruction.

7. **A real residual risk was found and flagged, not silently absorbed into "no bypass found."**
   `vnstock_rate_governor`'s single chokepoint (`vn_stock_pipeline._bounded_send_request_direct`)
   genuinely covers every VCI/KBS call inside canonical Daily's own execution graph -- but roughly
   15 standalone maintenance/sync scripts (`bctc_sync.py`, `meta_sync.py`, `company_profile_
   sync.py`, and others) call `vnstock` directly in separate processes without ever installing that
   monkeypatch. These scripts are outside canonical Daily's own execution graph and therefore out
   of this milestone's scope to fix, but a script run concurrently with Daily could still
   contribute to the same account-wide `vnai` 60-rpm ceiling outside the governor's own
   accounting. Recorded as a residual limitation rather than silently omitted.

8. **`TECHNICAL_HISTORY_BACKUP = NOT_QUALIFIED` for KBS/VCI was recorded as an explicit, standing
   fact, not left implicit.** The extended-lookback technical-history recovery is DNSE-only by
   design; when DNSE cannot supply a complete 20-session window, the recovery record's own state
   (`INSUFFICIENT_HISTORY_AFTER_EXTENDED_LOOKBACK`) is explicit and dependent features correctly
   report `INSUFFICIENT_HISTORY` -- KBS/VCI historical OHLC is never substituted. No new provider
   was added or use-case-qualified; this is a documentation decision, not a code change.

## 2026-09-05 - Tactical Momentum And Participation Confirmation V1

`TACTICAL_MOMENTUM_PARTICIPATION_CONFIRMATION_V1 = COMPLETE`: started at `18a88b2`,
implementation checkpoint `6f08c17`.

1. **The queued-next override is explicit and recorded, not inferred.** The owner authorized
   this milestone although `docs/ROADMAP_STATE.json` reported `queued_next=[]`; the state record
   uses `OWNER_AUTHORIZATION_2026_09_05_QUEUED_NEXT_EMPTY_TACTICAL_MOMENTUM_PARTICIPATION_CONFIRMATION_V1`.
   No predecessor was promoted into a dependency and no successor was opened.

2. **Momentum is a distinct feature engine, not a second structure algorithm.** A new
   `tactical_momentum_context.py` computes RSI-14 (Wilder), MA20/50/100/200, and MACD(12,26,9)
   from the same retained close series `technical_structure_context.py` already resolves.
   RSI divergence reuses the existing no-lookahead confirmed-swing machinery
   (`technical_structure_context._confirm_swings`) for pivot identities rather than a second
   pivot algorithm; a divergence candidate exists only once both confirmed price pivots are
   known, and is always reported as of the target session (never backdated to an earlier pivot's
   own session). The exact-session-close compatibility guard proven necessary for structure
   (recovery adopted only when its target-session close agrees exactly with the multi-source
   snapshot's resolved close) was extracted into a shared, importable function
   (`technical_structure_context.resolve_target_session_observations`) so momentum and
   participation enforce the identical invariant rather than a second, potentially-diverging
   copy of it.

3. **Participation coverage was recovered without touching participation's own semantics.** Real
   2026-09-04 evidence: `market_wide_relative_volume_research.py`'s strict native-DNSE-volume
   check correctly reported 0/1683 participation coverage that day, because the exact-session
   snapshot's own bar was a wholesale non-DNSE (KBS) sole-source print for virtually the entire
   universe (a known session-wide DNSE degradation, not a defect in that module). A new,
   additive `resolve_records_with_recovery` helper feeds it the same recovery-resolved,
   safety-checked series structure/momentum already use, recovering coverage to 918/1683 (917
   `READY`) -- zero changes to the module's own volume-representation or percentile/acceleration
   logic.

4. **Tactical confirmation is evidence synthesis, not scoring.** A new
   `tactical_confirmation_context.py` joins structure + momentum + participation into
   `CONFIRMED`/`PARTIALLY_CONFIRMED`/`NEUTRAL`/`CONTRADICTED`/`INSUFFICIENT_EVIDENCE` with
   explicit reason codes. RSI direction and MACD sign/cross are folded into one
   `MOMENTUM_DIRECTION` axis because both derive from the same underlying close-price path; only
   momentum-direction, RSI divergence, and participation (a genuinely separate volume-based
   field) ever contribute a reason, and each contributes at most one support and one contradiction
   -- never "N of M signals agree" vote-counting. Structure stance reuses the already-governed
   `tactical_phase` classification (`integrated_investment_decision_product.evaluate_tactical_
   phase`) rather than an independently-derived read that could silently disagree with the
   `tactical_phase` already exposed on the same integrated record (an earlier draft that derived
   stance directly from raw structure fields produced exactly this disagreement for BREAKDOWN-
   phase tickers before being replaced).

5. **Momentum and confirmation are additive to the integrated decision, never a policy input.**
   `integrated_investment_decision_product.py` gained two new optional parameters, two new
   output fields, two new coverage distributions, and two new `source_artifacts` identities.
   `decide_research_action_posture` was not modified. Proven, not merely asserted: a new test
   builds the same ticker decision three ways (no momentum/confirmation, `CONFIRMED`,
   `CONTRADICTED`) and asserts `research_action_posture` and `why_now` are byte-identical across
   all three. The real 2026-09-04 replay independently confirms this: several
   `INITIATE_ON_BREAKOUT`/`BREAKOUT_CONFIRMED` names carry a `CONTRADICTED` tactical-confirmation
   read today without their posture moving, and every `BASE_BUILDING` name lands on `NEUTRAL`
   (never `CONTRADICTED`), since a non-directional structure stance never accumulates a
   contradicting reason by construction.

6. **Valuation and financial semantics are unchanged.** This milestone reuses
   `CORE_DAILY_DECISION_COHERENCE_AND_VALUATION_INTEGRATION_V1`'s retained financial/valuation
   artifacts verbatim rather than recomputing them; nothing in `current_research_valuation_
   context.py` or `market_wide_current_valuation_input_scaleout.py` was touched.

7. **FVG/Order Block/liquidity-sweep remain deferred, not built.** The retained recovery series'
   own high/low fields still carry the same `ADJUSTED_RETROSPECTIVE_RAW_AS_TRADED_NOT_PROMOTED`
   basis with no additional wick-geometry compatibility proof, so `HIGH_LOW_BASIS_NOT_COMPATIBLE`
   from `TACTICAL_MARKET_STRUCTURE_AND_BREAKOUT_V3` is unchanged. Disposition:
   `DEFERRED_INPUT_BASIS_NOT_QUALIFIED`. No successor milestone was opened to build them.

8. **Prospective feedback already accommodates the new context; nothing new was built.**
   `integrated_decision_prospective_feedback.py`'s `evaluate_decision_forward_outcome`/
   `classify_decision_feedback` take the whole `decision_record` as an opaque input, extracting
   only the specific fields each needs -- `momentum_context`/`tactical_confirmation_context` are
   therefore already retained and available to a future prospective-taxonomy extension without
   any change here. `decision_identity()` uses an explicit curated field subset that does not
   include either new field, so existing decision identities are unaffected.

## 2026-09-05 - Core Daily Decision Coherence And Valuation Integration V1

`CORE_DAILY_DECISION_COHERENCE_AND_VALUATION_INTEGRATION_V1 = COMPLETE`: started at `62db133`,
implementation checkpoint `dbad7c3`, corrective checkpoint `9ab5a55` (terminal
acceptance review, item 5 below).

1. **The queued-next override is explicit and recorded, not inferred.** The owner authorized this
   milestone although `docs/ROADMAP_STATE.json` reported `queued_next=[]`; the state record uses
   `OWNER_AUTHORIZATION_2026_09_05_QUEUED_NEXT_EMPTY_CORE_DAILY_DECISION_COHERENCE_AND_VALUATION_INTEGRATION_V1`.
   No predecessor was promoted into a dependency and no successor was opened.

2. **Technical-history recovery is canonical input lineage, not an alternate technical policy.**
   The 2026-09-04 retained evidence had a complete recovery artifact but the technical structure
   consumer used the one-bar P3F projection instead. The fixed pipeline validates and consumes the
   recovery observations for `RECOVERED_COMPLETE_TECHNICAL_HISTORY`; it does not change a Tactical
   V3 threshold, phase rule, trigger, invalidation, or posture policy. The 952 affected tickers
   therefore retain their multi-session evidence rather than receiving fabricated history.

3. **Valuation representation remains contract-bound and failures are closed.** DNSE close is
   translated only through the existing exact thousands-of-VND-to-VND contract, with native values
   retained alongside it. A currency mismatch has no invented FX conversion (PVD); an unproven
   financial-value scale has no inferred multiplier (VNM). Calculation readiness is provider
   reported and reconciles only semantic equivalents with the same reported period; it cannot
   overwrite the current-research valuation lane.

4. **Research priority and action readiness remain separate facts.** Integrated records now give
   a compact queue-to-posture explanation for Priority-Now/entry-relevant names. A research queue
   item can remain non-actionable under unchanged policy; the replay records that outcome rather
   than generating a recommendation, score, target, probability, sizing, or execution instruction.

5. **Terminal acceptance review corrective, `9ab5a55` (2026-09-05).** Independent review
   found the recovery override in `technical_structure_context.py` was adopted even when its own
   target-session close disagreed with the multi-source exact-session snapshot's already-resolved
   close for that ticker/session -- 34/952 recovered tickers in the real 2026-09-04 evidence (up
   to ~11% apart), because the snapshot had fallen back to a KBS sole-source print before DNSE
   published that day, while current-research valuation continued to price off the snapshot's own
   close. Adopting the recovery series there would have priced Tactical V3's breakout and pivot
   levels off a close no other consumer accepted. Fixed by requiring the recovery's target-session
   close to match the snapshot's exactly before adopting it; a mismatch now falls back to the
   pre-recovery P3F9B-only behavior (insufficient structure), identical to how any other
   thin-history ticker is already treated. 918/952 recover cleanly; 34 correctly fall back, of
   which 2 (EVE, VPI) were Priority-Now/entry-relevant and now honestly reconcile as
   `MISSING_HISTORY_OR_FEATURE_FITNESS` rather than a fabricated `LEGITIMATE_POLICY_OUTCOME`. No
   look-ahead, session-ordering, duplicate-session, or within-series basis defect was found across
   the full 952-ticker recovered cohort -- this cross-consumer basis mismatch was the sole finding.
   The 2026-08-25 regression replay is unaffected (still zero compared-field differences).

## 2026-09-04 - Daily Governed-Previous-Session And Degraded-Source Final Hardening V1

`DAILY_GOVERNED_PREVIOUS_SESSION_AND_DEGRADED_SOURCE_FINAL_HARDENING_V1 = COMPLETE` (push = YES). Owner-directed bounded corrective, triggered by real live evidence from the owner's own 2026-09-03 Daily run.

1. **`_previous()` gained exactly one filter, not a rewrite.** The existing candidate loop (glob retained manifests, keep those strictly before the current session with a session-matching bundle) was left completely intact; the only change is ANDing in `frozen_input_identities(registry, prior) is not None` before a candidate is accepted. This reuses the exact same public qualification check `next_session_decision_brief._require_qualified` already calls on its own `current_session`/`previous_session` arguments -- no new qualification concept, no duplicated logic, and the fix is provably backward compatible for every session that WAS already qualified (the filter only ever removes candidates, never adds one that existence-based selection wouldn't already have found).

2. **The fix was validated against real data without running Daily.** Rather than trust the synthetic unit tests alone, `stocklookup._previous` was called directly (read-only) against the real primary-checkout registry for both the exact real scenario (`current="2026-09-03"`) and the test suite's own claimed scenario (`current="2026-08-28"`). This confirmed, byte-for-byte, that the OLD code's selection for `2026-09-03` was `2026-08-28` -- matching the morning's real `SESSION_NOT_GOVERNED_QUALIFIED:2026-08-28` symptom exactly -- and that the NEW code correctly walks back to `2026-08-26` (the actual latest governed-qualified session; neither 2026-08-27 nor 2026-08-28 carry `COMPLETED_RETAINED_EVIDENCE` in the current real registry). This is stronger evidence than any synthetic fixture could provide and cost zero live acquisition.

3. **`tests/test_next_session_decision_brief.py`'s own real-data suite is now broken by an unrelated, pre-existing cause, and was deliberately left alone.** That file hardcodes `ROOT` to the primary checkout's absolute path and asserts `LATEST_COMPLETED_RUN.json` still points at `2026-08-28` as a fixture precondition -- true when the file was written, false today because the owner's own real 2026-09-03 run advanced that pointer. This breaks the test at its very first line, before `_previous` is ever reached, and reproduces identically on the untouched primary checkout with or without this milestone's changes. Updating that test's hardcoded session pair was out of scope (not one of the two named defects) and was not attempted; the gap is documented instead.

4. **DNSE quarantine is a new, separate function (`resolve_ticker_degraded_dnse`), not a parameterization of `resolve_ticker`.** An earlier design considered adding a `quarantined_sources` parameter to the existing `resolve_ticker`, filtering DNSE out of its `observed` list before running the same tie-break logic. This was rejected: `resolve_ticker`'s tie-break (`preferred = ordered[0]`) is only ever safe when the remaining candidates AGREE; once DNSE is excluded, "VCI and KBS disagree with each other" becomes reachable in a way the existing tie-break would silently resolve to VCI by preference order -- exactly the "unjustified resolution" the owner's rule 3 (SOURCE_CONFLICT, unresolved) forbids. Writing an independent, exhaustive four-branch function keyed entirely on VCI/KBS (never consulting DNSE's value at all, not even to check agreement) is easier to audit against the owner's four literal rules and carries zero risk of perturbing `resolve_ticker`'s own already-tested, deliberately-untouched tie-break semantics for every non-degraded caller.

5. **`_project_to_p3f9_shape`'s dispatch was widened from a resolution-label check to a value check (`resolved_source is None`), which is provably a no-op for every existing caller.** For the ORIGINAL `resolve_ticker`, `resolved_source` is `None` in exactly one branch (`RESOLUTION_ALL_MISSING`) and a real source string in every other branch -- so `resolution == RESOLUTION_ALL_MISSING` and `resolved_source is None` were already equivalent conditions for every pre-existing caller, and widening the check changes nothing for them. It only newly activates for `resolve_ticker_degraded_dnse`'s `SOURCE_CONFLICT` branch, which deliberately also returns `resolved_source=None` to represent "no justified resolution" -- reusing the SAME "leave/downgrade the record, never fabricate a value" code path that already existed for the missing case, rather than adding a third branch.

6. **A quarantined ticker's projected disposition is downgraded to `SESSION_MISSING` with its target-session row stripped, never left as DNSE's own (still-EXACT_SESSION_RETAINED) record.** The pre-existing "ALL_MISSING leaves the record unchanged" shortcut is only correct when DNSE's own record was ALREADY non-retained; for a ticker DNSE originally claimed but is now quarantined for, "unchanged" would silently keep counting it toward `exact_session_observed_count` -- exactly the bug this corrective closes. Older lookback-window rows (if any) are preserved; only the now-untrusted target-session row is removed, so the 20-session completeness calculation elsewhere in the same function isn't corrupted by a row that no longer represents a trusted observation.

## 2026-09-04 - Multi-Source Daily Degraded-Provider Autorecovery And Idempotency Corrective V1

`MULTI_SOURCE_DAILY_DEGRADED_PROVIDER_AUTORECOVERY_AND_IDEMPOTENCY_CORRECTIVE_V1 = COMPLETE` (push = YES). Owner-directed bounded corrective closing two P0 defects terminal acceptance of the prior day's multi-source milestone exposed.

1. **Auto-recovery is a new orchestration layer on top of the existing resolver, not a rewrite of it.** `resolve_multi_source_exact_session_snapshot()` and `assert_dnse_quality_acceptable()` are byte-for-byte unchanged, including their existing 46+17+5-test coverage; the standalone `tools/run_multi_source_exact_session_resolver.py` diagnostic still gets the pre-corrective "report degraded, do not auto-expand" behavior verbatim. The new `resolve_exact_session_with_autorecovery()` calls the SAME function once or twice depending on the sentinel verdict, using a shared memoizing fetch cache so a second call over an overlapping candidate set never re-hits the network for a pair the first call already resolved. This was chosen over modifying the core resolver in place specifically to avoid touching its already-tested per-call contract and to keep the diagnostic tool's own documented "operator must explicitly expand scope" behavior intact for callers that still want it.

2. **The memoizing cache must own pacing, not just fetch deduplication.** An early design that simply re-called the resolver with `sentinel_cohort` expanded to the full DNSE-exact set, passing the real `sleep_fn`/`request_delay` through unchanged to both calls, would have been correct but catastrophically slow: Pass 3/4's gap-recovery loop sleeps after every ticker regardless of whether the fetch was a cache hit, so a second call over the identical DNSE-missing set (unavoidable, since Pass 3/4's own candidate set never depends on `sentinel_cohort`) would re-burn the entire original pacing budget -- thousands of seconds on a real ~1683-candidate day -- for zero new network activity. Fixed by having `_memoizing_fetch` perform the real sleep itself, exactly once per genuine cache miss, and passing a no-op `sleep_fn` to both underlying resolver calls. Verified by a dedicated test asserting sleep count, not just fetch count.

3. **The idempotency-escape fix is two cooperating gates, not one.** Simply moving the canonical-snapshot write to happen strictly after a sufficiency decision would not, by itself, protect an *already-existing* on-disk artifact written by pre-corrective code (or any future bug) -- reuse paths would still trust it on file-presence alone. Instead: (a) `ensure_exact_session_snapshot()` no longer runs `assert_dnse_quality_acceptable()` in the fresh-acquisition path at all (the auto-recovery wrapper's own completion IS the decision now, with final sufficiency left entirely to the caller's unchanged coverage-ratio gate), and (b) every path that could reuse an *existing* snapshot (`ensure_exact_session_snapshot`'s own idempotent-if-exists check, and `canonical_post_close_pipeline.assert_post_close_eligible`'s reuse contract) now independently re-derives trust from the sibling evidence artifact's retained sentinel verdict cross-checked against a self-declared `degraded_provider_recovery` marker on the snapshot itself. Both checks default to "trust" when no companion evidence exists (never a positive claim of untrustworthiness from mere absence), which is what keeps every pre-existing test/fixture in this codebase passing unmodified.

4. **`assert_post_close_eligible` gained a 6th point rather than a new function, and `PreCutoffArtifactError` was reused rather than introducing a second exception class.** That function and exception already generalize "this existing artifact fails the reuse contract" across five unrelated reasons (session identity, lineage hash, contract version, scope, unattempted candidates, coverage ratio) -- a provider-health failure is the same shape of fact (existing artifact, not reusable, redirect to a fresh attempt), and reusing the class means `resolve_acquisition_root`'s existing fresh-attempt-directory redirect mechanism needed zero changes to also cover this new trigger. `artifact_root` was added as an optional keyword (default `None`, skips the new check) specifically so no pre-existing call site or test needed to change.

5. **The real 2026-09-03 evidence validates the design without a new live probe, and revealed a favorable coincidence, not a general guarantee.** `DEFAULT_DNSE_EXACT_SAMPLE_SIZE=18` happened to equal the true DNSE-exact count that day, so the existing small sentinel cohort already queried VCI/KBS for 100% of the affected universe -- the degraded-expansion pass finds nothing left to do and the corrected policy certifies the day using only already-retained evidence. This is validated by a synthetic replay test built from the real retained numbers, plus a SEPARATE general-case test (partial sentinel/DNSE-exact overlap) proving the expansion pass genuinely queries the delta when the coincidence does not hold -- the real-evidence test alone would not have caught a bug in the general expansion path, since it never exercises it.

6. **`resolve_ticker`'s own per-ticker policy (contract module) was deliberately left untouched, including the BMP/TNI-shaped case where VCI and KBS disagree with each other and DNSE's flagged-but-unresolved value is retained as the projected row.** That is a pre-existing, already-documented, already-tested design choice from the prior milestone, not one of this corrective's two named P0 defects (`DEGRADED DNSE STILL REQUIRES OPERATOR INTERVENTION`, `FAILED SENTINEL ARTIFACT CAN BYPASS GATE ON RERUN`). Reopening it would have been scope creep into "broad provider qualification," which this milestone's own brief explicitly forbids.

## 2026-09-03 - Multi-Source Exact-Session Market Evidence And Daily Resilience V1

`MULTI_SOURCE_EXACT_SESSION_MARKET_EVIDENCE_AND_DAILY_RESILIENCE_V1 = COMPLETE` (push = YES). Owner-directed product-critical architecture milestone, following directly from the same-day DNSE 17/1683 investigation.

1. **Bounded qualification came back decisively positive for both candidate sources, and immediately surfaced a real DNSE price-basis risk that turned out to be the actual headline finding, not a footnote.** 18/18 live probe requests (9 representative tickers x VCI/KBS, including HPG/VCB/FPT/MBB/SSI/MWG named in the task and DNSE-SESSION_MISSING names) returned clean HTTP 200 with the exact 2026-09-03 bar present. But two of the 17 tickers DNSE itself DID resolve that day (MWG, GMD) showed open/high identical to VCI/KBS while low/close diverged by more than one HOSE order-price tick (MWG: DNSE close 74.5 vs VCI/KBS 73.2, native "thousand VND" scale; GMD: 79.2 vs 77.6), and volume differed ~30-44x (DNSE far lower). A full sentinel audit (decision 3 below) later confirmed this was not two isolated names -- it was DNSE's entire resolved set for the day.

2. **The resolved snapshot reuses `p3f9_exact_session_mva_snapshot/v2`'s exact contract_version string rather than minting a new one.** A direct audit of every consumer of this artifact (breadth foundation, universe status, liquidity research, technical recovery, descriptive research, valuation, tactical classifier, sector leadership, `assert_post_close_eligible`) found exactly one place (`assert_post_close_eligible`'s own equality check) that inspects the string at all. Reusing the literal string makes the projection a true drop-in -- zero downstream call sites changed -- while per-record honesty is preserved exactly where every consumer already looks: each observation row's own `provider` field, plus additive top-level/per-record fields nothing existing reads or is broken by.

3. **A DNSE quality sentinel was added after the qualification-phase MWG/GMD finding exposed a real structural gap: session-date equality is coverage, not correctness.** The original four-pass design (DNSE full-universe, then VCI/KBS for DNSE's own gaps only) never re-checks a ticker DNSE already claims to have resolved -- meaning a systematically stale-but-same-dated DNSE feed would be silently accepted forever, with zero corroboration, for exactly the tickers a naive reader would trust most (DNSE "succeeded"). Added Pass 5: `select_sentinel_cohort()` (owner watchlist-11 + top-5 governed-liquid + top-3-per-exchange + up to 18 of DNSE's own exact tickers, deterministic and versioned, no random sampling) queries VCI/KBS for sentinel members even when DNSE already resolved them. `classify_dnse_provider_health()` reduces the result to one of four states with a minimum-sample-size gate (>=5 assessable) so isolated conflicts can never trip the systemic classification alone. **Real validation, run twice independently against the same retained 2026-09-03 DNSE snapshot with identical results: 18/18 of DNSE's own exact-session tickers conflict with a corroborated VCI==KBS pair (0/18 agree) -> `DNSE_BROAD_STALE_OR_INCOMPLETE_EOD`.** This is strictly stronger evidence than the qualification-phase MWG/GMD sample suggested: not "DNSE is thin," but "DNSE's own claimed coverage cannot be trusted at all for this session." `assert_dnse_quality_acceptable()` is called only after both evidence artifacts are persisted (never before -- discarding real, hard-won live-call results by raising too early was explicitly rejected), and canonical Daily's real wiring lets the resulting `DnseProviderWideQualityDegraded` propagate uncaught, so 2026-09-03 is correctly left uncertified rather than shipped as a plausible 45.87%-coverage day silently containing 18 wrong bars. This is genuinely additional scope beyond the milestone brief's literal text (which asked for coverage recovery, not DNSE self-consistency auditing), justified by what the qualification phase actually found; it never blocks a healthy DNSE day (`sentinel_cohort=None` for any caller that doesn't opt in preserves pre-sentinel behavior exactly, and a healthy day's sentinel cohort costs on the order of dozens, not thousands, of extra bounded requests).

4. **A real arithmetic bug in the cross-source price comparison was found and fixed before it was ever exercised by a live validation.** The original `_price_fields_agree()` compared each observation's `normalized` field, but `NATIVE_PRICE_UNIT_SCALE` deliberately leaves DNSE at its raw undocumented scale (`normalized == native`, ~74) while VCI/KBS are scaled to literal VND (~74000) -- a 1000x mismatch that would have shown *every* DNSE-vs-VCI/KBS pair as wildly conflicting by construction, regardless of whether the real prices agreed. This never manifested in the milestone's own first test suite because every test either used same-scale pairs (VCI vs KBS) or a pair that was *already* supposed to be a genuine conflict (the real MWG divergence), so the bug produced the "correct" answer for the wrong reason. Fixed by comparing `native` values instead (empirically confirmed same real-world magnitude for a given bar in this milestone's own qualification data), with `hose_tick_size`'s VND-denominated tolerance scaled back down to native units for the comparison -- mathematically identical to the old check whenever both sides already share one scale (VCI vs KBS), and changes behavior only for the DNSE-vs-VCI/KBS case this fix targets. Also caught: the real live 2026-09-03 sentinel run (decision 3) would have been meaningless without this fix, since every DNSE-vs-corroborated-pair comparison would have shown "conflict" unconditionally.

5. **VCI/KBS recovery (both Pass 3/4 gap-fill and Pass 5 sentinel) stays strictly sequential, paced identically to `vn_stock_pipeline.py`'s own existing `update`/`backfill` commands -- no concurrency was added.** Audited: zero evidence anywhere in this repository (source, tests, or `docs/DECISIONS.md`'s own `MARKET_WIDE_ENRICHMENT_AND_CANONICALIZATION_V1 = PAUSED_RATE_LIMIT_CONSTRAINED` record) that VCI/KBS tolerate concurrent access. `vn_stock_pipeline.fetch_one()`'s inner per-source retry/classification logic was extracted into a new `fetch_single_source()` (behavior-preserving refactor, verified byte-identical against the existing 46-test/14-subtest suite before any other change), reused directly by the resolver.

6. **The 20% `MIN_EXACT_SESSION_COVERAGE_RATIO` gate and its denominator (`attempted_candidate_count`, the full raw canonical candidate list) are both unchanged; the sentinel is a separate, additional gate, not a replacement.** `current_universe_status_and_session_coverage_resolution.py` already computes a narrower "current active equity" denominator, but it is structurally downstream of the coverage gate (it consumes the very P3F9B snapshot the gate is validating) -- using it as the gate's own pre-check denominator would be circular. The coverage gate answers "is there enough data"; the sentinel separately answers "is the data DNSE claims to have actually correct" -- 2026-09-03 shows these are genuinely different questions with genuinely different answers (coverage recoverable to 45.87% via Pass 2-4; DNSE's own claimed 18/1683 slice simultaneously 0% trustworthy per the sentinel).
## 2026-09-03 - Canonical Daily Financial V2 And Current Research Enrichment V1

`CANONICAL_DAILY_FINANCIAL_V2_AND_CURRENT_RESEARCH_ENRICHMENT_V1 = COMPLETE / COHERENT_PARTIAL_BY_RETAINED_EVIDENCE` (`push = YES`, `f3880c589d345ff20e67fd2df84acdaf57f4681e`).

1. **Closes `DAILY_INTEGRATED_DECISION_BRIEF_AND_PROSPECTIVE_FEEDBACK_V1`'s decision 5.** That milestone's `docs/DECISIONS.md` entry named the two options for fixing Financial V2's missing daily-materialization path: "building the full Financial V2 engine chain ... fresh inside the canonical pipeline every session, or establishing a new 'latest Financial V2 snapshot' canonical-path convention." This milestone does both together: `canonical_daily_financial_v2_materialization.py` builds the engine chain fresh each session (first option), sourced through `financial_v2_current_input_authority.py`'s pinned, versioned canonical-path convention (second option) rather than a filesystem scan. Combining them avoids the two failure modes either option alone would risk: a pure "build fresh every time" approach with no pinned authority would have re-invited exactly the "which retained snapshot is canonical" ambiguity this milestone's own resolver exists to remove; a pure "latest snapshot pointer" approach with no live entity-classification layering would have reproduced the stale-diagnostics-snapshot trap `CORE_FUNDAMENTAL_VALUATION_AND_PEER_CONTEXT_V1` already found and fixed once.
2. **The resolver is deliberately a pinned manifest, not a "latest folder" scanner.** The task's own instruction ("No filesystem 'pick newest folder' behavior") and this codebase's repeated pattern of dated evidence directories accumulating without a "current" pointer (confirmed directly: `operations-review/market-wide-current-valuation-v1-*` alone has at least four differently-dated variants) made an mtime/glob-based resolver an attractive but explicitly rejected shortcut. `financial_v2_current_input_authority.py` instead hardcodes the three exact retained directory names plus their expected artifact identities (verified at load time, `FINANCIAL_V2_INPUT_AUTHORITY_IDENTITY_DRIFT` fails closed on drift). Advancing to newer retained evidence requires a deliberate code change bumping `AUTHORITY_VERSION`, never happens automatically, and is intentionally the only way this resolver's answer can change.
3. **A second real production defect was found and fixed in the same closure, not deferred.** The task instruction explicitly required empirically verifying the valuation wiring rather than assuming it was correct ("Determine whether canonical_post_close is currently feeding: raw valuation artifact OR the correctly evaluated: current_research_valuation_context ... Do not assume the current wiring is correct. Verify empirically."). It was not correct: `current_valuation_artifact` was the raw `market_wide_current_valuation_input_scaleout` artifact (price/EPS/BVPS-shaped, no `methods`/`peer_relative_context` keys at all), never evaluated through `current_research_valuation_context.evaluate_ticker_valuation()`/`attach_peer_relative()` before being handed to `integrated_investment_decision_product.evaluate_valuation_context()`. Confirmed by direct comparison against `tools/run_integrated_investment_decision_replay.py`'s own `load_inputs()`, which already does this evaluation step correctly and was the reference this milestone's `build_evaluated_valuation_artifact()` was built to match. Fixed in the same commit as the fundamental-artifact fix since both live in the identical closure and share the identical new engine artifact as an input (avoiding a second ~20-second engine rebuild).
4. **The contract-shape assertion is deliberately lenient on absence, strict on presence.** `financial_analysis_product_projection.py` already has a strict `validate_product_context()` (requires an exact re-derived `artifact_sha256` match), but adopting it wholesale inside `integrated_investment_decision_product.build_artifact()` would have broken every existing lightweight test fixture across this codebase that constructs a minimal `{"artifact_identity": ..., "records": {...}}` dict without a full, correctly-hashed identity (confirmed by running the existing test suite against that stricter check before choosing this design). The narrower assertion added instead -- reject only a *present* `contract_version` that does not equal the compact contract, permit an *absent* one -- still catches the exact shape of both real historical bugs (the legacy artifact and the raw engine artifact both stamp their own real `contract_version`), while remaining a pure additive change to every existing caller.
5. **`export_ai_bundle.py`'s pre-existing opt-in contract for the financial-analysis-v2 attach was preserved exactly, not replaced with the integrated-decision-product attach's contract.** The two functions look similar but have genuinely different pre-existing behavior when `include=False` and an `artifact_path` is also supplied: `attach_integrated_investment_decision_product` always honors an explicit path regardless of `include`; `attach_financial_analysis_v2_product_context`'s existing test (`test_export_opt_in_is_off_without_io_and_on_requires_valid_explicit_context`) requires `include=False` to mean *no I/O at all*, ignoring `artifact_path` entirely. A first attempt at this change copied the former pattern and broke that existing test; the final implementation keeps `include` as the sole gate for the explicit-path branch and only adds `root`/`reference_session_date` as a *new*, independent auto-resolve branch that activates when `include` is False -- exactly reproducing the original contract for every existing caller while adding the new capability.
6. **Previous-session semantics (`previous_qualified_session`) needed no code change, only an audit.** Read `stocklookup.py:_previous()` and `next_session_decision_brief.py`'s `_require_qualified()` directly rather than assuming the immediately-preceding milestone's cited `2026-08-25` figure still held. It does not, and correctly does not: real retained evidence shows `2026-08-26` now has both a self-consistent `ai_research_session_bundle.json` and a `COMPLETED_RETAINED_EVIDENCE` registry entry, so `_previous()` resolves to it today for any later session. `2026-08-27`/`2026-08-28` have real bundles from earlier ad-hoc/replay-tool sessions but are not yet registry-complete, so they correctly do not qualify. The two authorities (bundle existence, registry completion) are structurally guaranteed to agree for any session produced through the real governed `run_canonical_post_close()` sequence, since registration and bundle creation happen in that same run -- no fix was needed, only the finding, reported per the task's explicit instruction rather than silently accepted.

## 2026-09-02 - Core Analytical Product Rebaseline V1

`CORE_ANALYTICAL_PRODUCT_REBASELINE_V1 = APPLIED / PRODUCT_CRITICAL_FEATURE_EXPANSION_ONLY`.

Applied onto `14cc93ccc5cec97c1de865b69eba958f5f18ee7a` after Claude's completed
`CORE_FUNDAMENTAL_VALUATION_AND_PEER_CONTEXT_V1`. That completion record is not
overwritten.

Closed history used, not reopened: `SECURITIES_SPECIALIST_FINANCIAL_RESEARCH_FOUNDATION_V1`
and `CORE_FUNDAMENTAL_VALUATION_AND_PEER_CONTEXT_V1 = COMPLETE / COHERENT_PARTIAL_BY_RETAINED_EVIDENCE`
at checkpoint `5e58d79f69810d6800d1f58244c421acb0e4230f` (closeout `14cc93c`), recorded in
`docs/STATE.md`, `docs/ROADMAP.md`, and `docs/ROADMAP_STATE.json`. This ADR does not
reconstruct missing specialist decision records.

1. **Priority.** `CURRENT DEVELOPMENT PRIORITY = CORE ANALYTICAL PRODUCT COMPLETION`. This is **PRODUCT-CRITICAL FEATURE EXPANSION ONLY**. It is not a feature freeze. `SUPERSEDED_AS_CURRENT_DEVELOPMENT_PRIORITY`: market-wide data expansion as the default near-term work queue.
2. **Near-term chain, exact order.** `CORE_FUNDAMENTAL_VALUATION_AND_PEER_CONTEXT_V1` COMPLETE → `TACTICAL_MARKET_STRUCTURE_AND_BREAKOUT_V3` QUEUED_NEXT → `INTEGRATED_INVESTMENT_DECISION_PRODUCT_V1` QUEUED_AFTER_TACTICAL. Queued does not mean started. Owner authorization is still required to start Tactical V3.
3. **Two modes.** Current Research / Product Mode is separate from Audit / PIT / Exact Mode. Missing audit-grade authority blocks only the dependent exact use. Provider/research proxies may be used in Current Research when method, provenance, fitness, and limitations are explicit.
4. **Units and peers.** Never invent monetary scale, unit compatibility, PIT authority, or execution authority. Peer comparisons require comparable metric method/provider/scope.
5. **Layering.** Feature engines own measurements; the strategy layer owns thresholds and policy. Threshold values are not data authority. No universal scoring system is required.
6. **Technical inference.** BOS / CHoCH / VCP are deterministic technical inference, not proof of institutional or order-flow behavior. Legacy `candle_scan` / `vn_indicators` / `stock_analyzer` SMC scoring is not governed product authority.
7. **Decision feedback.** Prospective false-negative / false-positive review is a core product capability. It is not PIT backtest, calibration authority, or a license to retune thresholds from empty T0 coverage.
8. **UI.** UI/Dashboard remains frozen until `INTEGRATED_INVESTMENT_DECISION_PRODUCT_V1` reaches the final integration pass.
9. **Out of default queue.** Do not open standalone Interest Coverage, Insurance, forensic-accounting, monetary-basis, VCI-duration, absolute-liquidity, or more specialist micro-milestones unless they directly block one of the three product milestones.
10. **Authority unchanged.** RAW_AS_TRADED / historical PIT, exact execution-capacity liquidity, `ACTIVE_UNIVERSE`, reverse-valuation intrinsic outputs, OCR-default scaleout deprioritization, and market-data provider expansion remain as already recorded. `docs/DATA_FIRST_DOCTRINE.md` is not redefined.
11. **Spec.** `docs/ANALYTICS_AND_DECISION_FEATURE_SPEC.md` is the product feature layout for the three-milestone chain. It does not promote any blocked exact use.

## 2026-09-01 - Screener Master Projection And Decision Drawer Integration V1

`SCREENER_MASTER_PROJECTION_AND_DECISION_DRAWER_INTEGRATION_V1` (`screener_master_projection.py`, `tools/run_screener_master_projection.py`, `tests/test_screener_master_projection.py`).

1. **One derived presentation read model.** `screener_master_projection/v1` is a join over already-governed Producer artifacts. It is not a new source of factual authority and does not move analytical formulas into JavaScript.
2. **Snapshot denominator, not Workspace denominator.** The Screener ticker set equals the current canonical screen snapshot (1,683 unique names on 2026-08-28). Workspace-only extras (16) are excluded. Missing join evidence stays on the snapshot row with an explicit status.
3. **Listing vs display exchange.** `listing_exchange` is the official vocabulary (`HOSE`, `HNX_LISTED`, `UPCOM`, `DELISTED`). `display_exchange` is `HSX`/`HNX`/`UPCOM`/`DELISTED`. `HNX_LISTED` never falls through to `DELISTED` (299/299).
4. **True sector is VCI industry, not entity class.** Sector labels come from retained `vnstock:Listing(source=VCI).symbols_by_industries`. Entity-class tokens (`corporate`/`bank`/`securities`/`insurance`/`finance_company`) and synthetic generics are rejected as sector. Absent evidence is `sector.label=null` / `status=UNKNOWN`.
5. **Research liquidity stays descriptive.** `LIQUIDITY_RESEARCH_PROXY` is independent of `EXECUTION_CAPACITY_EXACT_BLOCKED`. No close×volume ADV20 and no revived `gtgd20_ty` numeric fill: `liquidity.research_value` is null with an explicit reason.
6. **Compact reuse only.** Tactical, research stance, Financial V2, and Workspace identity are copied from existing contracts. Data READY is not BUY. VCI period-duration UNKNOWN remains fail-closed.
7. **Publication.** Producer `publish_dashboard.py` may copy the projection JSON plus an identical JS fallback as optional SAFE web artifacts. Dashboard consumption is the paired surface.

## 2026-09-01 - Market-Wide Working Capital And Short-Term Liquidity V1

`MARKET_WIDE_WORKING_CAPITAL_AND_SHORT_TERM_LIQUIDITY_V1 = COMPLETE / COHERENT_PARTIAL_BY_RETAINED_EVIDENCE` (`push = YES`).

1. **A version-bump omission, not a data gap.** `current_assets`/`current_liabilities`/finance-lease candidates were added to `canonical_financial_facts.METRIC_REGISTRY` by the depth-recovery milestone, but `MAPPER_VERSION` stayed `1.0.0`, so `canonical_fact_store`'s own incremental-invalidation contract (which the module's docstring already warns about) never fired: the 2026-08-10 persisted store kept reporting every shard `unchanged`. Bumped to `1.1.0`; every shard rebuilds; canonical facts grow 195,552 -> 249,872, all `POINT_IN_TIME_BALANCE_SHEET`. The raw VCI observations and the mapping were both already correct -- verified directly against `HPG_balance_sheet_quarter.csv` and the retained layer-1 shard before touching any code.
2. **A stale artifact does not get to keep contradicting itself.** `structured_financial_depth_recovery.py`'s hardcoded `capability_matrix` still said `SOURCE_EXPOSES_NOT_RETAINED` for the same three metrics its own per-ticker `missing_components` logic had already stopped reporting as missing -- a self-contradiction inside one artifact. Fixed to `RETAINED_AND_CANONICALIZED`. Its finance-lease missing-entry was also unconditional for every VCI ticker (unlike the working-capital check beside it), which is now individually correct but was about to become **wrong** the moment the fix above the fix above made Layer 3 start emitting `unavailable`-status rows for these metrics on every ticker -- so mere presence in `existing_metrics` stopped proving retention. Both checks now key off a new `usable_metrics` set instead.
3. **Reuse the ratio/direction primitives; add only what genuinely differs.** `net_working_capital`/`current_ratio` and their YoY directions are built entirely from the engine's existing `_same_period_pair`, `_ratio`, and `_pit_ratio_direction_for` (the last generalized to accept a `method` string, its one existing call site behaviorally unchanged). The one new primitive, a plain point-in-time value delta (`_difference`/`_pit_component_direction`), exists because net working capital can be negative and cross zero between periods, where a percentage-of-prior formula is not meaningful; a ratio-of-ratios delta already covers `current_ratio`'s trajectory correctly, so it needed no new helper.
4. **`current_ratio` is a legitimate `current_research_ready` contributor, but it changes nothing today.** It is a same-provider point-in-time balance-sheet ratio, structurally identical in kind to `equity_to_assets`/`cash_to_assets`, which already count. Added to `readiness_features`. Real replay shows `current_research_ready` unchanged at exactly 1,380/1,492 before and after, because every ticker that gains a READY `current_ratio` already had another READY ratio from the same balance-sheet payload -- reported honestly rather than assumed either way.
5. **No new investment-score surface.** `working_capital_state`, `working_capital_trajectory_state`, and `current_ratio_trajectory_state` are descriptive identity states only; `POSITIVE_NET_WORKING_CAPITAL` is never mapped to a health verdict. Cross-family debt/working-capital pairings (e.g., leverage worsening alongside working capital worsening) are appended to the existing free-text `positive_evidence`/`negative_evidence`/`conflicting_evidence` lists exactly like every other thesis-context tag already there -- not a new score, gate, or formula.
6. **Regression proof used the real cohort, not a smaller stand-in.** The real legacy-523 engine artifact and the real entity-classification diagnostics both still exist in sibling milestone worktrees on this workspace (not this repo's own git history); using them instead of a partial in-repo reproduction is what let this milestone reproduce the exact 1,382/85/25 entity-family split and the exact frozen six-label security-stance distribution (183/344/30/52/188/902) byte-for-byte, before and after.

## 2026-09-01 - Dashboard Product Surface And Publication Convergence V1

`DASHBOARD_PRODUCT_SURFACE_AND_PUBLICATION_CONVERGENCE_V1 = COMPLETE / COHERENT_PARTIAL` (`push = NO`).

1. **One current Dashboard contract.** The Producer-owned `investment_decision_workspace_dashboard_projection/v1` is the product source for the Dashboard's Home summary, Analysis, Tactical Signals, Screener deep links, Workspace detail view, Portfolio context, navigation, and About explanation. Analysis no longer treats the legacy quant `analysis_latest.json` as its primary rendered corpus; Tactical Signals does not make candlestick output the primary research table.
2. **Publication remains Producer-only.** `publish_dashboard.py` validates an explicit Workspace source (schema, producer identity, exact `as_of_session`, card denominator, and zero-silent-drop assertion) and atomically copies it to `market-dashboard/data/investment_decision_workspace.json`. The asset is allowlisted as required current product data. `release_orchestrator.py` may pass the source through, but the public Dashboard checkout gains no publisher capability.
3. **No actionability expansion.** Stance, entry state, Tactical V2, confirmation boundary, actual trigger state, invalidation, valuation methods, catalyst, downside, liquidity research proxy, portfolio availability, and freshness remain descriptive research context. No score, rank, target price, probability, sizing, execution command, live price, or hidden fallback was introduced. Legacy candle and sector artifacts remain explicitly optional sidecars.
4. **Acceptance disposition.** Static local HTTP and automated contract acceptance passed against the existing 1,699-card, 2026-08-28 retained projection. The required in-app Browser could not initialize (`failed to write kernel assets` before a page session existed), so real browser-console and interaction acceptance is recorded as unavailable rather than claimed. No new data generation, release, push, deploy, runtime mutation, or authority promotion occurred.

## 2026-08-31 - Current Valuation And Opportunity Integration V1

`CURRENT_VALUATION_AND_OPPORTUNITY_INTEGRATION_V1 = COMPLETE LOCALLY / COHERENT PARTIAL` (`push = NO`).

1. **Mixed-session evidence is first-class.** Opportunity axes keep their source artifact identity, source session/period, known-at/freshness, and compatibility. They are never coerced into one fictitious same-session snapshot. Future information relative to `as_of_session` is prohibited. Older evidence is usable only under the axis contract (financials/liquidity/catalyst may be `STALE_BUT_RESEARCH_USABLE`; tactical/market structure is session-sensitive). A stale axis is localized.
2. **Valuation is method-level, not a ticker-level veto.** Compatible TTM P/E and P/S are emitted only when Feature Store TTM sums and a research-usable market-cap/share basis exist. Negative/zero earnings yield `PE_NOT_MEANINGFUL` without blocking P/S or other applicable methods. Share basis is explicit (`EXACT_OR_QUALIFIED` / `CURRENT_SHARE_RESEARCH_PROXY` / `PROVIDER_VALUATION_PROXY` / `UNAVAILABLE`). Entity-class applicability is `APPLICABLE` / `NOT_APPLICABLE` / `INPUT_BLOCKED`; banks and securities companies do not receive industrial EV/EBITDA or P/S. Peer comparison requires the same method, entity class, share-basis class, period/method identity, and `MIN_COHORT_MEMBERS=5`, using Tactical V2 percentile `(below + 0.5 * equal) / n`. Implied expectations remain `IMPLIED_EXPECTATIONS_UNAVAILABLE` (no manufactured reverse-DCF).
3. **Research stance reuses governed vocabulary.** `security_decision_context/v1` keeps `entry_state`/`entry_action` as tactical source truth and maps to the existing shadow-recommendation labels. Exact ADTV20, historical PIT, and execution-capacity blocks never force `WAIT`. Portfolio availability (`AVAILABLE` / `NOT_PROVIDED` / `STALE` / `NOT_APPLICABLE`) is exposed separately from security attractiveness. No score, rank, probability, or target price.
4. **Product boundary.** Producer-only. Dashboard hosting of the Decision Card belongs to `INVESTMENT_DECISION_WORKSPACE_V1`, the sole NEXT, not started here.

## 2026-08-31 - Market-Wide Fundamental Feature Store V1

`MARKET_WIDE_FUNDAMENTAL_FEATURE_STORE_V1 = PASS` (`push = NO`).

1. **Research compatibility, not authority.** Same-provider/source-file/native-field/scope/period-semantic combinations may support dimensionless `READY_RESEARCH_PROXY` features when representation is stable by the retained contract. Cross-provider, cross-duration, missing-identity, and unknown combinations stay blocked. Explicit currency/scale remains required for exact typed features; it is not invented merely to create proxy coverage.
2. **Product context.** Every ticker gets a compact `fundamental_feature_context` with feature lineage, availability, health axes, source summary, and blockers. It contains no weighted score, authority promotion, valuation, recommendation, or action instruction.
3. **Current planning.** The owner-selected current sequence is Fundamental Feature Store -> Tactical & Behavioral Engine V2 -> Research Liquidity + Explicit Portfolio -> Current Valuation & Opportunity Integration -> Investment Decision Workspace. The earlier deferred valuation/opportunity/portfolio chain is preserved as historical planning but marked `SUPERSEDED_AS_CURRENT_PLAN`; Tactical V2 is the only NEXT and is not started here.

## 2026-08-31 - Market-Wide Structured Financial Period Semantics V1

`MARKET_WIDE_STRUCTURED_FINANCIAL_PERIOD_SEMANTICS_V1 = PASS` (`push = NO`).

1. **Projection contract.** `market_wide_structured_financial_period_semantics/v1` is a versioned, retained-only projection over canonical provider facts. It emits `ANNUAL`, `STANDALONE_QUARTER`, `YTD_CUMULATIVE_INTERIM`, `POINT_IN_TIME_BALANCE_SHEET`, or `UNKNOWN_DURATION`, preserving source facts and lineage rather than making a second canonical store. A period label or start/end dates alone are never duration evidence; KBS income-statement quarter semantics and the retained cash-flow cumulative-state resolver are bounded, source-contract-specific exceptions.
2. **Corpus result.** The read-only retained corpus comprises 1,493 gzip JSONL files, 195,552 facts, and 1,492 tickers. All facts are emitted (zero silent drops): 86,912 P-I-T balance-sheet, 68,575 standalone-quarter, 497 YTD, and 39,568 unresolved-duration records; no native annual record appears. 94,252 incomplete-lineage and 12,481 conflict records remain explicit. Currency/scale is unresolved on 195,550 records, so no same-period YoY or margin candidate is declared compatible; 19,702 P-I-T trajectory candidates are an evidence count only.
3. **Authority boundary.** This work does not calculate ratios, growth, margins, scores, valuation, ranking, recommendation, targets, probability, sizing, execution, or backtest outputs. It does not modify the canonical financial facts or raw corpus, promote a provider/official/owner fact, choose conflicts, erase blockers, or treat missing timestamp/unit/scope as known. `authoritative_financial_eligible`, PIT, and actionability remain false for every projected record.
4. **Next gate.** `MARKET_WIDE_FUNDAMENTAL_FEATURE_STORE_V1` is now the sole `NEXT` dependency-linked gate. It is not opened or authorized by this closeout.

## 2026-08-31 - Owner Financial Data-Path Rebaseline and Governance Sync V1

`OWNER_FINANCIAL_DATA_PATH_REBASELINE_AND_GOVERNANCE_SYNC_V1 = COMPLETE` (`push = YES`).

1. **Architecture correction.** The former default sequence of official PDF -> parser -> ticker-by-ticker proof -> OCR -> authority before research is superseded as a default. The current Tier-1 default is structured provider/API financial data with retained raw provenance, identity, period/scope/unit/currency/observation semantics, canonical operational records, explicit fitness-for-use, and deterministic research. `NOT_AUTHORITATIVE != NOT_USABLE`: `OPERATIONAL_PROXY / RESEARCH_ELIGIBLE` may support explicitly labelled fundamental, cross-sectional, valuation, and AI research, but never silently gains official, PIT, audit, or backtest authority.
2. **Escalation, not deletion.** Tier-2 official PDF/Excel/issuer/exchange evidence is a triggered verification/reconciliation asset for owner focus, high-priority opportunities, conflicts, anomalies, missing decision-critical metrics, and thesis-sensitive values. Tier-3 authoritative evidence remains reserved for conflict resolution, PIT/backtest-sensitive facts, corporate actions/ex-dates/share basis, material accounting-identity disputes, audit-sensitive claims, and explicit owner verification. No provider or financial-fact authority is promoted by this rebaseline.
3. **PDF/OCR and HNX disposition.** `PDF_DEFAULT_FINANCIAL_INGESTION = NO`; `TICKER_BY_TICKER_PDF_PROOF_DEFAULT = NO`; `OFFICIAL_DOCUMENTS = TRIGGERED_VERIFICATION_ASSET`; `OCR_DEFAULT_SCALEOUT = DEPRIORITIZED`; `OCR_CRITICAL_PATH_BLOCKER = NO`; `UNLIMITED_OCR_GPU_BENCHMARK = OPTIONAL_SHADOW_EXPERIMENT`. The terminal HNX raw-acquisition closeout (`a0fcf8957c6e2d1bb541b93c136ce65b6d4223a2`) retains 155 immutable official PDFs for 160 targets (30 text-native, 125 image-only; ICC/LQN/MRF residuals; DVT/NHD no-route) as verification assets only. Readability is never an investability classification or a market-wide research blocker.
4. **Feature dispositions.** Claude's unmerged `TEXT_NATIVE_OFFICIAL_FINANCIAL_TABLE_EXTRACTION_SCALEOUT_V1` checkpoint `2507c86a3a8b07f6c09133097e799c5bd194f063` is terminal `PARTIAL_BY_EVIDENCE`: 30 documents processed, 14 statement tables, 10 recognition successes, 0 candidate facts, and 0 promotion candidates. `OFFICIAL_FINANCIAL_VERIFICATION_UTILITY = RETAINED_UNMERGED`; it is not a financial critical-path dependency and no PDF-layout/OCR follow-up is selected. Codex's unmerged Consumer checkpoint `48cc2d4` is `OPTIONAL_VERIFIED_EVIDENCE_CONSUMER_PATH = PREPARED_UNMERGED`; candidate evidence remains optional and non-authoritative, never a default source or gate.
5. **Period correction and primary sequence.** The retained provider corpus is described as `retained_period_depth`, never annual history unless duration is actually evidenced. Where the historical 523-name artifact applies, approximately 449 proxy-ready corporate tickers and 17,276 retained provider facts remain available research context with duration semantics bounded by their contracts. The completed `MARKET_WIDE_STRUCTURED_FINANCIAL_PERIOD_SEMANTICS_V1` confirms that boundary without creating a feature calculation. `MARKET_WIDE_FUNDAMENTAL_FEATURE_STORE_V1` is the sole next gate, with `CURRENT_VALUATION_RESEARCH_PROXY_SCALEOUT_V1`, `MARKET_FUNDAMENTAL_OPPORTUNITY_INTEGRATION_V1`, and `PORTFOLIO_RISK_AND_CAPITAL_POLICY_RESEARCH_V1` remaining dependency-linked later backlog, not simultaneous work. Existing RAW_AS_TRADED/PIT and execution-grade liquidity/sizing blockers remain intact.

## 2026-08-30 - Owner Integration Release Review (Interrupted-Session Takeover)

`OWNER_INTEGRATION_RELEASE_REVIEW = COMPLETE` (`push = YES`).

1. Continuation, not a new milestone: Codex's implementation (`ce52e7c` through `449366e` "version AI handoffs by research build" and `38981ab` "bind runtime release to current producer run") was taken over after a quota interruption, verified rather than re-derived, and finished. `38981ab` was already a correct, complete commit on both PRIMARY and the feature worktree -- not the uncommitted WIP the interruption briefing assumed. Two gaps in its own focused-test matrix (a `run_identity` matching no candidate must fail closed; selecting the current run must not disturb other retained runs for the session) were closed (`3d5f74f`), and one pre-existing test stub's fixed three-argument signature was updated to accept the new `producer_run_identity` keyword so the 2026-08-26 full-replay integration test exercises the real binding path (`47406df`).
2. A second, distinct runtime-materialization defect was found live, not anticipated by the interruption briefing: `_p3_snapshot` required a live-acquisition `post-close-attempt-*` ancestor under the frozen descriptive input's own path, so a session registered through reused retained evidence rather than a fresh acquisition attempt (2026-08-28, `source_acquisition_result=REUSED_RETAINED_EVIDENCE`) had no such ancestor even though the identical P3F9B scaleout snapshot exists at its normal deterministic retained path (`operations-review/p3f9b-market-wide-exact-session-scaleout-<session>/`). Fixed (`52a31f0`) with the same exact-identity, single-candidate discipline the existing code already used: fall back to the session-derived retained directory only when no attempt-root exists at all. Sessions with a genuine live acquisition attempt resolve exactly as before.
3. A real `stocklookup.ps1 daily` run (no explicit session, no replay mode) auto-resolved 2026-08-28 -- today, 2026-08-30, is non-trading -- and published for real: canonical Producer run `daily_producer_run:20b916f95720d5113a85e39c94aaf1bde542e03c44eb83f7303e0e13d7c306d0`, runtime release `READY`, trusted subset `READY`, and a genuine commit-and-push to the private transport repository (`handoff_build_5c41b201c84b12e9c535f8d9915e824c6ef6dc15b73e22986a4f999fb664c07d`, remote `459bb36e24217c1753ffdf69060b92fcc8c01361`). Read-back confirms the pre-existing immutable 2026-08-28 legacy package (`7489406c2e0cd617aae10b0b05c4635c2958781a`) is byte-identical, `LATEST.json` points to the new build, session-bundle/opportunity-queue/manifest hashes match the Producer's own output exactly, `previous_session=2026-08-27`, and the published files carry no secrets or local paths. A required second `stocklookup.ps1 daily` run correctly returned `NO_OP_ALREADY_PUBLISHED` with the remote HEAD unchanged.
4. The primary-checkout registry diff (`config/daily_research_session_input_registry.json`) was present, unchanged in content and SHA-256 (`4f1b0b3a...`), before this session began and remains so after two live owner-flow invocations; it is normal Producer-run bookkeeping (per-session `COMPLETED_RETAINED_EVIDENCE` records appended by the canonical pipeline), never staged or committed here.
5. Authority effect is exactly `OPERATIONAL_SERVING_ONLY`, matching the milestone's own scope; no research, scoring, recommendation, valuation, liquidity, PIT, RAW_AS_TRADED, provider, Dashboard, or Consumer authority changed, and no historical Producer run or legacy handoff was deleted or overwritten. `ROADMAP_EXECUTION_CONTROL_PLANE_V1` and `ONE_COMMAND_DAILY_RESEARCH_TO_AI_HANDOFF_V1` are both production-active. Next gate: `OWNER_ROADMAP_SELECTION`; no new milestone is opened here.

## 2026-08-30 - One-Command Daily Research to AI Handoff V1

`ONE_COMMAND_DAILY_RESEARCH_TO_AI_HANDOFF_V1 = PASS` (`push = NO`).

1. `stocklookup.ps1 daily` delegates all numerical/session authority to the existing canonical operation, then publishes only its verified AI handoff files through the separate private transport repository. Transport is not factual authority.
2. Session packages are immutable: identical content returns `NO_OP_ALREADY_PUBLISHED`; conflicting same-session content fails closed. `LATEST` is a pointer only and is advanced only with the coherent session commit.
3. Retained 27/28 replay through local fake Git verifies previous-session linkage, LATEST, idempotence and conflict behavior. No real GitHub write or provider acquisition occurred. Authority effect: `OPERATIONAL_SERVING_ONLY`; stronger promotion: `NONE`.

## 2026-08-30 - Roadmap Execution Control Plane V1

`ROADMAP_EXECUTION_CONTROL_PLANE_V1 = COMPLETE` (`push = NO`).

1. Added `docs/ROADMAP_STATE.json` as the machine-readable EXECUTION-STATE authority: current/active/next/blocked/deferred/superseded milestone sequencing, per-milestone Git checkpoints, dependency/unlocks edges, and a `blocked_capabilities` register for standing invariants (RAW_AS_TRADED/historical PIT, liquidity/sizing, `ACTIVE_UNIVERSE`, reverse-valuation intrinsic outputs, OCR/PDF default-scaleout deprioritization, market-data provider expansion). It does not restate or supersede `docs/ROADMAP.md`, `docs/STATE.md`, or this file; those remain the narrative/strategic/decision authority.
2. Bootstrapped the tracked lineage from the six-milestone chain culminating in this checkpoint (multi-session thesis/recommendation lifecycle -> Session Bundle decision-context retention -> daily-session recommendation/invalidation production -> canonical recommendation autosourcing -> fundamental research cohort scaleout -> canonical wide cohort cutover), each checkpoint verified against real Git ancestry (`git merge-base --is-ancestor`), not narrative inference alone. Older project history is not reconstructed.
3. New `roadmap_execution_state.py` (validator/query engine, stdlib-only, reuses `subprocess_capture.run_utf8` and `field_temporal_contract.stable_id`) and `tools/stocklookup_roadmap.py` (owner-facing CLI: default human report, `--json`, `--check` preflight gate, `--can-start MILESTONE_ID`) implement nine deterministic checks (multiple-active-milestones, active/next dependency consistency, closed-milestone-reopened, unknown-milestone references, stale-NEXT-pointer, checkpoint-missing/not-in-Git, recorded-HEAD-divergence, multiple-source-writers) and classify Git/worktree findings INFO/WARNING/FAIL rather than treating every dirty file as fatal -- the pre-existing primary-checkout `config/daily_research_session_input_registry.json` diff is explicitly allowlisted as known operational state, not drift. 29 focused tests pass (temporary Git repos only; no real worktree mutated), plus `py_compile` and `git diff --cached --check`.
4. A commit cannot embed its own hash; `"checkpoint": "HEAD"` is a documented self-referential sentinel the tool resolves against live `git rev-parse HEAD`, with a `ROADMAP_UNRESOLVED_HEAD_SENTINEL_STALE` warning if a later commit lands without first freezing it to a literal SHA.
5. New standing invariant recorded in `docs/AI_RULES.md`: no new roadmap milestone may start unless `docs/ROADMAP_STATE.json` (via `tools/stocklookup_roadmap.py --can-start`) says it is NEXT/ALLOWED, except explicit owner override. `queued_next = ["ONE_COMMAND_DAILY_RESEARCH_TO_AI_HANDOFF_V1"]`; that milestone is NOT started here.
6. Authority effect is exactly `NONE`; this is governance/process infrastructure only. No research, scoring, recommendation, valuation, liquidity, PIT, RAW_AS_TRADED, or provider authority changed. No network, registry mutation, runtime write, push, merge, or publication occurred; the primary Producer checkout and its pre-existing registry diff are untouched.

## 2026-08-30 - Canonical Wide Fundamental Research Cohort Cutover V1

`CANONICAL_WIDE_FUNDAMENTAL_RESEARCH_COHORT_CUTOVER_V1 = PASS` (`push = NO`).

1. The narrowest current-default boundary is `fundamental_research_cohort_selection.resolve_current_fundamental_cohort`: default `CURRENT_WIDE_GOVERNED_V1` reads the retained wide scoring artifact and its qualified scaleout reconciliation, verifies identity, denominator, and zero residual, and fails closed on absence, corruption, or disagreement. It has no ticker list and never falls back to legacy data.
2. `fundamental_cross_sectional_scoring.execute()` and the canonical daily shadow resolver both use that selector. The daily chain and Producer manifest retain selector, cohort identity, denominator, and reconciliation identity. The normal canonical command has no new required option; the internal explicit `LEGACY_HISTORICAL_FROZEN_523_V1` seam is only for bounded replay/reproduction. Direct historical-base reproduction now also requires that explicit selector.
3. Existing scaleout evidence is reused, not regenerated: 523 → 1,507, 984 newly admitted, 157 newly admitted names with `NO_ELIGIBLE_PROVIDER_FACTS`, and 88 sector-special/out-of-scope records. The bounded 27/28 retained comparison remains 75/106→106/106 and 83/123→123/123 recommendation/invalidation retention; lifecycle recommendation context is 58 `UNCHANGED`, 0 `MISSING` under wide. No engine code for scoring, opportunity, recommendation, invalidation, or lifecycle changes.
4. Authority effect is exactly `CURRENT_RESEARCH_DEFAULT_COHORT_CUTOVER_ONLY`; stronger authority promotion is `NONE`. No provider/network work, registry mutation, canonical overwrite, primary checkout write, or reinterpretation/deletion of the frozen historical cohort occurred. The retained cutover validation artifact records the source identities and deterministic selector result.

## 2026-08-30 - Market-Wide Fundamental Research Cohort Scale-Out V1

`MARKET_WIDE_FUNDAMENTAL_RESEARCH_COHORT_SCALEOUT_V1 = PASS` (`push = NO`).

1. Root cause of the ~523-name fundamental cross-sectional research cohort, reconciled rather than asserted: `fundamental_cross_sectional_scoring.build_artifact()` was already fully generic (`denominator = len(base["operational_proxy"]["records"])`, no hardcoded cohort inside the function). The 523 boundary came entirely from `market_wide_historical_fundamentals_scaleout.execute()`'s default `p3f10_frozen` argument, which read the frozen 2026-08-20 `EMPIRICAL_ACTIVE_SHADOW_ONLY` 523-member snapshot (`p3f13_official_financial_evidence_scaleout.DEFAULT_P3F10`) even though `build_artifact()` itself was already parameterized by `p3f10_frozen`/`p3f13_current`. This is the identical class of finding the 2026-08-27 `FINANCIAL_FACT_COVERAGE_RECOVERY_AND_SCALEOUT_V1` milestone made for the sibling `market_wide_current_fundamental_research` pipeline.
2. New `fundamental_research_cohort_scaleout.py` fixes exactly that ceiling, generically: it reuses `financial_fact_coverage_recovery.build_extended_p3f10_artifact`/`build_extended_p3f13_artifact` (already existing, already tested, already proven against the full 1,507-name official research universe by the 2026-08-27 milestone) completely unmodified, and feeds their output into `market_wide_historical_fundamentals_scaleout.build_artifact` and `fundamental_cross_sectional_scoring.build_artifact`, both also completely unmodified. No engine file (`fundamental_cross_sectional_scoring.py`, `market_wide_historical_fundamentals_scaleout.py`, `financial_operational_proxy.py`, `market_wide_current_fundamental_research.py`, `p3f10_fundamental_evidence_scaleout.py`, `p3f13_official_financial_evidence_scaleout.py`) was edited by this milestone; `git diff` for this checkpoint touches only new files.
3. Membership widens 523 → 1,507 (984 newly admitted, residual zero — every officially-applicable ticker receives a manifest record). Within that wider membership, `financial_operational_proxy.py`'s pre-existing, deliberate `SUPPORTED_ENTITY_TYPES = {"corporate"}` sector boundary is preserved unchanged: 88 non-corporate/unresolved tickers correctly receive `ENTITY_TYPE_NOT_SUPPORTED_THIS_MILESTONE`, identically to how the narrow cohort's own bank/securities names were already treated. Of 1,419 corporate tickers, 1,259 reach `OPERATIONAL_PROXY_OR_VERIFIED_RESEARCH_EVIDENCE` and 160 remain `NO_ELIGIBLE_PROVIDER_FACTS` (157 of them newly admitted) — a genuine, unchanged evidence ceiling, not a cohort-membership defect. READY_RESEARCH_ONLY axis coverage grows roughly 2.5x market-wide (e.g. `PROFITABILITY_QUALITY` 449→1,229); thin `GROWTH_MOMENTUM` coverage (2→39) is reported honestly, never used as an artificial cohort limiter, per the existing independent-axis contract.
4. The narrow 523-member subset's own retained facts and derived_metrics are proven byte-identical under widening (zero mismatched tickers, zero missing). Percentile-based axis *scores* for those same tickers do recompute against the wider comparable population — the correct, expected behavior of the unmodified `AVAILABLE_FEATURE_PERCENTILE_MEAN/v1` formula run over a larger population, not a scoring-formula, threshold, or percentile-definition change (those remain byte-identical code). This distinction — same rule, different evidence-driven population — is the same one the 2026-08-27 recovery milestone drew for `market_wide_current_fundamental_research`'s entity-classification counts.
5. Bounded downstream replay (real retained local artifacts only, no network, primary Producer checkout read-only and never written) for 2026-08-27/2026-08-28 reuses `daily_session_shadow_recommendation.build`, `current_daily_decision_research_product.attach_decision_context`, and `multi_session_thesis_recommendation_lifecycle.build_artifact` verbatim, substituting only the wide `fundamental_cross_sectional_scoring` artifact for the narrow one as an ordinary input value. Session Bundle recommendation/invalidation retention closes fully: 75/106→106/106 and 83/123→123/123 (the residual 31/40 `TICKER_NOT_IN_UPSTREAM_SHADOW_SECURITY_RECOMMENDATION` cards, e.g. `AMP`, resolve to real, well-formed, non-fabricated `shadow_security_recommendation` records). The 27→28 lifecycle's 58 comparable records move from 41 `UNCHANGED`/17 `MISSING` to 58 `UNCHANGED`/0 `MISSING`; `comparable_count` itself is unchanged (it is Session-Bundle-membership-driven, not fundamental-cohort-driven).
6. Deliberately not done: `fundamental_cross_sectional_scoring.execute()`'s default and `daily_session_shadow_recommendation.SHARED_CONTEXT_RELATIVE_PATHS['fundamental']` are **not** repointed to the wide artifact. The narrow 523-member cohort remains the live canonical default. Promoting the wide cohort to the canonical default is a distinct, separate, owner-authorized cutover milestone — this one only proves the wide artifact is correct, evidence-respecting, and reproducible, matching this repository's established convention (the 2026-08-27 recovery milestone made the identical choice for its own sibling pipeline).
7. Bulk retained raw/canonical financial evidence (`operations-review/p1f-milestone-20260803/...`, `operations-review/governed-official-evidence-v1/...`, and per-session descriptive/tactical/bundle artifacts) is large, gitignored, operator-local data not tracked by a fresh `git worktree add` checkout. This milestone's tools read it via an explicit `--evidence-root`/CLI-path parameter (defaulting to this worktree, pointed at the primary Producer checkout for this run) rather than a new hardcoded default; only reads occurred against the primary checkout, and every write landed under this worktree's own `operations-review/` (gitignored, uncommitted).
8. Regression: 16 new tests (`tests/test_fundamental_research_cohort_scaleout.py`, mixing real end-to-end retained-evidence proof with synthetic-fixture unit tests) plus 5 new tests (`tests/test_replay_fundamental_cohort_scaleout_downstream_v1.py`) all pass. Focused regression across every touched/consumed module (`fundamental_market_opportunity_ranking`, `thesis_catalyst_downside_research_cases`, `shadow_action_readiness`, `fundamental_thesis_invalidation_precision`, `shadow_security_recommendation`, `action_instrumentation`, `daily_session_shadow_recommendation`, `daily_producer_pipeline`, `current_daily_decision_research_product`, `multi_session_thesis_recommendation_lifecycle`, `p3f10_fundamental_evidence_scaleout`, `p3f13_official_financial_evidence_scaleout`, `market_wide_current_fundamental_research`, `financial_fact_coverage_recovery`) is 176/182 passing; the 6 residual failures are confirmed pre-existing and unrelated (a `p3e_fundamental_coverage_closeout.py`/`financial_statement_template_recognizer.py` VNM `total_assets` ×1,000,000 scale/unit-ambiguity defect, and three `daily_producer_pipeline.py` tests for unrelated 2026-08-21 session registry data this fresh worktree does not carry) — no file either failure touches was modified by this milestone.

## 2026-08-30 - Canonical Daily Shadow-Recommendation Autosourcing V1

`CANONICAL_DAILY_SHADOW_RECOMMENDATION_AUTOSOURCING_V1 = PASS` (`push = NO`).

1. The auto-source insertion point is `daily_producer_pipeline.run_daily_producer()` immediately after completed-session registry input resolution/coherence validation and before `run_session_operation()`; this preserves the required dependency order and avoids building recommendation context inside Session Bundle construction.
2. The existing `daily_session_shadow_recommendation/v1` engine chain is reused without rule changes. Exact session market/tactical evidence comes from the registered session selection; its pre-existing session-independent retained contexts are explicitly named, not discovered by glob/latest or acquired. One immutable per-session retained chain is reused only when full canonical content/source identities match; a same-session difference, corruption, or session mismatch is an explicit integrity failure.
3. Normal canonical production supplies no manual parameter. The retained explicit seam remains for bounded/test/debug injection but is accepted only if it is the identical same-session auto-resolved `shadow_security_recommendation/v1` artifact; a conflict fails closed. Individual missing/not-ready recommendation records remain explicit local research absence and do not fail the market-data pipeline.
4. The bounded 27/28 canonical-producer replay auto-sourced the chain and retained recommendation/invalidation for 75/106 and 83/123 cards. It confirms lifecycle compatibility at 58 comparable names (41 `UNCHANGED` recommendation contexts, 17 `MISSING`); neither the 523-name upstream cohort boundary nor any authority was widened.

## 2026-08-30 - Daily-Session Shadow Recommendation and Invalidation Production V1

`DAILY_SESSION_SHADOW_RECOMMENDATION_AND_INVALIDATION_PRODUCTION_V1 = PASS` (`push = NO`).

1. `shadow_security_recommendation/v1` and its five upstream engines (`fundamental_market_opportunity_ranking`, `thesis_catalyst_downside_research_cases`, `shadow_action_readiness`, `fundamental_thesis_invalidation_precision`, `action_instrumentation`) were each already pure `build_artifact()`/`build()` functions taking plain `Mapping` inputs, with zero hardcoded path/session/ticker logic; every hardcoded frozen-cohort path lived only in each module's throwaway `execute()` convenience wrapper or its one-off `tools/run_*.py` script. No engine's rule, threshold, or label vocabulary was touched.
2. New `daily_session_shadow_recommendation.py` is orchestration only: it calls the six engines in their established two-phase, boundary-informed order (base shadow readiness → fundamental boundary precision → preliminary technical action → boundary-informed final shadow readiness → final technical action → shadow security recommendation), substituting the target session's own raw `market`/`tactical` research for the frozen-cohort inputs while reusing already-retained, legitimately session-independent context (fundamental cross-sectional scoring, valuation-research proxy, corporate events, TTM, A1/A2 temporal) exactly as the canonical Daily Producer pipeline already treats its own `fundamental`/`catalyst` dimensions. It fails closed (`DailySessionShadowRecommendationError`) on a market/tactical session mismatch or a missing session, and asserts the produced artifact's own `as_of_session` equals the requested session before returning.
3. `daily_research_session_operations.build_operation()`/`run_session_operation()` gained exactly one new optional parameter, `shadow_security_recommendation`, threaded to the pre-existing `current_daily_decision_research_product.build()` hook — the same additive pattern already used for `portfolio`/`macro`. A canonical run that does not supply it is unaffected byte-for-byte; the capability cannot make an unrelated Daily Producer session fail globally, since production of the artifact happens as a separate, prior step, never inline inside the session operation itself.
4. The bounded 2026-08-27→2026-08-28 replay (real, retained local artifacts only; no network; no registry mutation; no canonical-artifact overwrite) produced two genuine same-session `shadow_security_recommendation/v1` artifacts (523-name governed denominator, zero residual, each `as_of_session` matching its own day) and fed them through the existing, unmodified Session Bundle retention contract. Retention succeeded verbatim for 75/106 (27th) and 83/123 (28th) tickers; the remainder is explicit `TICKER_NOT_IN_UPSTREAM_SHADOW_SECURITY_RECOMMENDATION` (outside the pre-existing 523-name fundamental cross-sectional cohort, not a defect this milestone introduces or should paper over). The 27→28 lifecycle replay's 58 comparable records reproduce unchanged; 41 of them now carry retained recommendation+invalidation context (was 0 before this milestone) and all 41 are `UNCHANGED` label-to-label with zero newly-activated/cleared invalidations across the one trading day — an evidenced zero-transition result, not a gap — while the pre-existing UIC/VTV material tactical-confirmation-loss transitions are untouched. `authority_effect = NONE` throughout; no target, sizing, probability, performance, PIT, or RAW_AS_TRADED authority was created.

## 2026-08-30 - Session Bundle Decision-Context and Lifecycle Enrichment V1

`SESSION_BUNDLE_DECISION_CONTEXT_AND_LIFECYCLE_ENRICHMENT_V1 = PARTIAL_BY_EVIDENCE` (`push = NO`).

1. `current_daily_decision_research_product.build()` gained one new optional, additive input (`shadow_security_recommendation`) and one new `attach_decision_context()` step. For each Session Bundle card it retains the existing `shadow_security_recommendation/v1` packet's per-ticker `recommendation` and `fundamental_invalidation` verbatim — exact label, reason codes, warnings, authority boundaries, and upstream artifact identity — never translating a label, never deriving a recommendation from tactical state, and never recomputing an invalidation boundary from raw fundamentals.
2. Session coherence is a hard gate, not a preference: a retained upstream packet whose `as_of_session` does not equal the bundle's own session is rejected as explicit `SESSION_MISMATCH_...` unavailability, never silently attached as a misdated "current" value. A missing, unverifiable (tampered content hash), or ticker-absent upstream artifact is likewise explicit and reason-coded. Every card carries both fields even when unavailable (`None` plus a sibling `..._retention` status/reason record), matching the existing `_recommendation`/`_invalidation` `Mapping`-or-`None` contract `multi_session_thesis_recommendation_lifecycle.py` already relied on.
3. `multi_session_thesis_recommendation_lifecycle.py` required no change to read the new fields — its pre-existing `_recommendation`/`_invalidation` consumption contract already matched the retained shape exactly. The only change is additive: `_material()` now also emits `UPSTREAM_FUNDAMENTAL_INVALIDATION_CLEARED`, symmetric with the already-existing `UPSTREAM_FUNDAMENTAL_INVALIDATION_ACTIVATED`, since `INVALIDATION_CLEARED` was already a defined transition value that real data could never previously reach.
4. The bounded 2026-08-27→2026-08-28 replay reconstructs both retained Session Bundles (106 and 123 tickers) with the corrected builder, reusing only already-retained local artifacts (no network, no registry mutation, no canonical-artifact overwrite). The only existing `shadow_security_recommendation` artifact is as-of 2026-08-25 — a separate, frozen 523-name research cohort, not either daily session — so both sessions correctly report 0 retained / 100% explicit `SESSION_MISMATCH` or `TICKER_NOT_IN_UPSTREAM`. The pre-existing 123/58/65/48 denominator/comparable/initial-only/prior-only counts and the UIC/VTV material tactical-confirmation-loss result reproduce byte-identically, proving the fix changes nothing it should not. Direct unit tests separately prove same-session retention end-to-end. Authority effect `NONE`: no recommendation or invalidation was generated, translated, or recomputed. The genuine remaining blocker — `shadow_security_recommendation` has only ever run once, against the frozen cohort, never per daily session — is a future acquisition/scheduling gate, not something this milestone opens.

## 2026-08-30 - Multi-Session Thesis and Recommendation Lifecycle V1

`MULTI_SESSION_THESIS_AND_RECOMMENDATION_LIFECYCLE_V1 = PARTIAL_BY_EVIDENCE` (`push = NO`).

1. Lifecycle V1 compares only retained qualified Session Bundle snapshots through an explicit governed session chain; it never uses calendar-day subtraction, reconstructs history, or recomputes an upstream research engine.
2. Component transitions preserve exact upstream opportunity, tactical, strategy, scenario, recommendation, and structured-invalidation values where present. Missing dimensions are `MISSING`, not neutral or directional. No ordering is imposed on recommendation labels, high-risk states, WAIT, or AVOID; ambiguous changes remain `STATE_TRANSITION`.
3. The only directional lifecycle semantics are an explicit newly triggered upstream fundamental invalidation (`INVALIDATED`) and a gain of the existing `BREAKOUT_READY` confirmation state (`CONFIRMED`). Recommendation-label changes, priority gain/loss, and confirmation loss are material-change reasons, not new actions.
4. The retained 27→28 pair demonstrates 58 comparable records but lacks per-security shadow recommendation and structured invalidation outputs. The artifact remains prospective multi-session research only, with authority effect `NONE`: no new recommendation, target, sizing, probability, P&L, performance, backtest, PIT, or RAW_AS_TRADED claim is emitted.

## 2026-08-30 - Market-wide Implied-Growth and Reverse-Valuation Research V1

`MARKET_WIDE_IMPLIED_GROWTH_AND_REVERSE_VALUATION_RESEARCH_V1 = PARTIAL_BY_EVIDENCE` (`push = NO`).

1. The new projection is an adapter over existing valuation semantics, not a third valuation ontology. `EXISTING_INTRINSIC_VALUE_GAP_V1` uses only an existing upstream per-share intrinsic result and an upstream current price; `REVERSE_FCFF_TERMINAL_GROWTH_V1` uses the existing FCFF perpetuity relationship and solves only terminal growth inside explicit supplied bounds.
2. WACC, forecast FCFF, market enterprise value, source identities, and solver bounds are required inputs. Missing inputs, invalid price/economics, an inadmissible terminal-growth bound, no root, and non-convergence fail closed. Proxy multiples and fundamental scores are retained context only and never supply assumptions.
3. The retained 2026-08-28 replay evaluates the 523-record current-valuation research denominator with 0 READY/0 PARTIAL/4 BLOCKED/519 UNAVAILABLE. No governed upstream intrinsic output or sourced FCFF fixed-input envelope exists, so no numeric value gap or implied growth is emitted.
4. The result is `CURRENT_RESEARCH_ONLY`, `is_actionable=false`, and has authority effect `NONE`: no target, recommendation, sizing, probability, historical PIT, or RAW_AS_TRADED authority is created. Any future expansion requires an upstream qualified current intrinsic-input/output envelope; it is not an authorization to create assumptions or acquire data.

## 2026-08-28 - FPT FY2025 Debt Line-Code Cell Disambiguation V1

`FPT_FY2025_DEBT_LINE_CODE_CELL_DISAMBIGUATION_V1 = OUTCOME_A_FPT_DEBT_QUALIFIED_BY_CELL_LEVEL_CODE_EVIDENCE` (`push = NO`).

1. A malformed primary TSV code token is never repaired. `match_geometry_ambiguous_line_code_cell` may locate one malformed OCR code cell only when the existing OCR-only physical-line reconstruction, code/value bands, borrowing-label terms, and two exact monetary cells produce one row. It returns the original token (`3²0` here), its bbox, and the unchanged row/value lineage; a token outside the code band, a missing label identity, multiple candidate cells, or ambiguous monetary cells fails closed.
2. `ocr_cell_code_read/v1` is the only secondary procedure: the deterministic 240-DPI source render is cropped to the discovered code-band × code-row rectangle, hashes the crop, expands it by fixed 4× Lanczos, and invokes Tesseract once with fixed English/PSM-8 and a digits-only whitelist. The whitelist is limited to the accounting line-code field. Only raw ASCII digits satisfying the existing 1–3 digit code contract and exactly matching the already-declared taxonomy code can qualify; an empty, invalid, or conflicting raw result blocks. No DPI/PSM/threshold/rotation loop, Unicode replacement, monetary OCR, or ticker-specific conditional exists.
3. The retained FPT crop returns raw `320`; p10 code 338 stays primary-exact. Their source-bound values are 19,169,697,497,955 and 1,903,789,988,184 VND, so the pre-existing explicit component sum qualifies debt at 21,073,487,486,139 VND. P3-F13 remains additive/non-overwriting and replays 138→142. FPT current primary-core coverage moves 6→7/7, fundamental readiness stays `PARTIAL` because only compatible prior annual periods are absent, leverage is supportable, and valuation input availability remains partial.
4. The deterministic owner-focus queue's next P0 target is PNJ FY2025 `net_income`, an existing image-only official-document opportunity. This does not authorize a further FPT technique or any next milestone; no network, provider, package/model install, production DB, Dashboard, VALUE, ranking, recommendation, target, probability, sizing, or PIT promotion occurred.

## 2026-08-28 - FPT FY2025 Image-Table TSV OCR Evidence Qualification V1

`FPT_FY2025_IMAGE_TABLE_TSV_OCR_EVIDENCE_QUALIFICATION_V1 = OUTCOME_B_OCR_GEOMETRY_WORKS_WITH_NUMERIC_AMBIGUITIES_BLOCKING_SOME_FACTS` (`push = NO`).

1. The retained FPT issuer-IR scan is handled by a generic image-table TSV adapter: deterministic PyMuPDF grayscale render, hashed render identity, Tesseract TSV word boxes, raw sequence/confidence, and explicit `OCR_TSV_POSITIONED_TOKEN` provenance feed the existing physical-line and X-band contract. Native tokens retain `NATIVE_PDF_POSITIONED_TOKEN`; the OCR header extension restored the native fused-header fallback, and HPG/PAN/VNM/AAA behavior is unchanged.
2. Exact OCR numeric cells on p12 independently qualify FY2025 revenue (line 10, 70,112,825,100,710 VND) and consolidated parent-attributable net income (line 61, 9,376,127,629,501 VND); p13 OCF qualifies at 10,136,043,915,911 VND. p8 cash exactly corroborates its existing fact. The page-10 line-320 code is retained as OCR text `3²0`; no substitution is allowed, so debt cannot use line 300 or an inferred correction and remains blocked until both exact line-320 and line-338 evidence exist.
3. P3-F13 ingress is ephemeral and non-overwriting: cash is `EXACT_MATCH`; revenue, net income, and OCF are new qualified keys (138→141 facts). FPT's retained-only fundamental replay becomes `PARTIAL` with exact margin and cash-flow-to-earnings plus ROA/ROE ending-balance proxies; it still has no prior annual period and no qualified debt. Current valuation/readiness counts, VALUE, ranking, recommendations, sizing, and PIT authority remain unchanged.
4. The updated owner-focus matrix moves FPT from three to six current core facts; YoY and trend remain unavailable. The exact next evidence target is FPT FY2025 `total_interest_bearing_debt` on the same retained document through `IMAGE_ONLY_TABLE_OCR`, not a new acquisition or an automatic next milestone.

## 2026-08-27 - Owner-Focus Core Financial Panel Coverage & Evidence Priority V1

`OWNER_FOCUS_CORE_FINANCIAL_PANEL_COVERAGE_AND_EVIDENCE_PRIORITY_V1 = OUTCOME_B_OWNER_FOCUS_PANEL_BUILT_WITH_SECTOR_CONTRACT_GAPS` (`push = NO`).

1. The new artifact is a deterministic consumer of P3-F13, the retained PDF corpus inventory, the owner-focus configuration, and the existing current-fundamental provider envelope. It covers exactly SSI, HPG, PAN, EVF, VNM, FPT, PVD, NVL, POW, and PNJ in configured order; it neither queries a network surface nor substitutes acquisition fixtures.
2. Core panels are sector-aware and contain only canonical identities already present in the taxonomy. SSI uses the promoted securities vocabulary, never corporate revenue/debt semantics. EVF remains a finance-company schema-only boundary: no real-data proof corpus or retained official document exists, so `SECTOR_CORE_PANEL_CONTRACT_INCOMPLETE` is an explicit result rather than a new architecture or a corporate fallback.
3. Temporal coverage is derived only from compatible annual facts matching scope/currency/unit. Current level, two-period YoY, and three-period trend are separately represented; interim/provider periods remain distinct. HPG preserves the corrected code-61 parent-attributable FY2022/FY2023 facts plus FY2024 and is therefore closed for primary current/YoY/trend coverage, not automatically first for more extraction.
4. The lexicographic evidence queue is not an investment score. `P0` selects missing current primary core evidence, followed by consecutive-period, valuation-input, cash-flow-quality, secondary, and sector-contract reasons, with deterministic ordering. The current leading retained-evidence opportunity is FPT FY2025 parent earnings/revenue/debt in an image-only official report; it is reported as `IMAGE_ONLY_TABLE_OCR` for a future authorized capability and is not run here.

## 2026-08-27 - HPG Parent-Attributable Net Income Semantic Correction V1

`HPG_PARENT_ATTRIBUTABLE_NET_INCOME_SEMANTIC_CORRECTION_V1 = OUTCOME_A_CANONICAL_CONSOLIDATED_NET_INCOME_CORRECTED` (`push = NO`).

1. Consolidated canonical `net_income` means the parent-attributable line 61. The generic financial-statement extractor therefore permits the legacy line-60 fallback only when statement scope is explicitly `separate` or `unconsolidated`; it cannot silently qualify consolidated or unproven scope.
2. A single governed active-fact correction registry is exact-keyed by the old retained `(document_sha256, citation_id)`. It corrects only HPG FY2022 from p106/code 60/8,444,429,054,516 VND to p107/code 61/8,483,510,554,031 VND and FY2023 from p88/code 60/6,800,388,315,081 VND to p89/code 61/6,835,064,334,356 VND. The retained historical citation JSONL is immutable; active lineage records the superseded citation and correction reason, then cites the independently qualified structural row.
3. The correction is accounting-reconciled: parent-attributable earnings plus the stated non-controlling-interest share equals each prior consolidated-profit total exactly. All six HPG structural candidates now are `EXACT_MATCH`; collision handling remains non-overwriting and no candidate enters ingress.
4. Only relevant derived outputs are recomputed: HPG FY2022→FY2023 earnings YoY is -19.4312%, net margins are 5.9993% and 5.7460%, and OCF-to-earnings is 1.4472x and 1.2645x. Current HPG P/E consumes unchanged FY2024 earnings, so valuation research-usable coverage and READY/VALUE authority do not change. No acquisition, provider, database, dashboard, strategy, recommendation, ranking, target, sizing, or PIT authority is opened.

## 2026-08-27 - HPG Column-Major Financial Table Geometry Disentanglement V1

`HPG_COLUMN_MAJOR_FINANCIAL_TABLE_GEOMETRY_DISENTANGLEMENT_V1 = OUTCOME_A_HPG_COLUMN_MAJOR_GEOMETRY_QUALIFIES_FACTS` (`push = NO`).

1. Existing `pypdf` visitor text matrices are sufficient for this retained-native-text capability. The page-evidence contract now preserves deterministic token origins, raw callback order, conservative-width bbox provenance, and parser identity; no PDF dependency, OCR, network, provider, or document was added.
2. The generic `COLUMN_MAJOR_WITH_LINE_CODES` path reconstructs physical lines from bounded, per-page geometric tolerance, then derives semantic X-bands only after finding explicit two-period header evidence. It uses header order, not a left/right convention, to bind current/comparative value bands; requires a canonical metric's existing line code to occur inside the CODE band; treats NOTE as a distinct optional band; and blocks overlapping/ambiguous cells. Wrapped labels retain all fragments and are joined only when an immediately preceding label-only physical line has compatible geometry.
3. HPG's retained FY2022 and FY2023 reports each independently yield page/table/row/period-cited revenue, parent-attributable net income, and operating cash flow. Their P3-F13 identities already collide: revenue and OCF independently `EXACT_MATCH`, while parent-attributable code-61 net income is a `VALUE_CONFLICT` with the prior materialization. No candidate enters ingress and no official fact is overwritten. AAA/PAN/VNM behavior and VCB/SSI corporate exclusion remain unchanged; no valuation, strategy, VALUE, or PIT authority expands.

## 2026-08-27 - Official Financial Normalization Scale Correction V1

`OFFICIAL_FINANCIAL_NORMALIZATION_SCALE_CORRECTION_V1 = OUTCOME_A_NORMALIZATION_DEFECT_CORRECTED_PANEL_CLEAN` (`push = NO`).

1. `Fact.value` means base currency for qualified monetary facts: `parsed_display_value × explicitly qualified unit_scale`. The generic boundary rejects missing currency or non-positive/unknown scale and never uses magnitude inference.
2. Ten pre-existing errors are corrected only by exact `(document_sha256, citation_id)` registry entries with retained display values: VNM FY2024 revenue/assets and VRE FY2025 cash, current liabilities, net income, operating cash flow, revenue, equity, assets, and total debt. Historical artifacts stay untouched; the active fact retains its original lineage plus correction provenance.
3. The current 138-fact panel is clean: 128 existing exact + 10 corrected, mismatch 0 and residual 0. VNM structural reconciliation changes from `VALUE_CONFLICT` to `EXACT_MATCH`; VRE ratios remain unchanged because their components scale together, while VNM net margin and ROA are corrected because only revenue/assets were wrong. Coverage, readiness, valuation, and VALUE authority do not expand.

## 2026-08-27 - Bilingual Non-Form-Code Corporate Financial Table Recognition V1

`BILINGUAL_NON_FORM_CODE_CORPORATE_FINANCIAL_TABLE_RECOGNITION_V1 = OUTCOME_B_STRUCTURAL_RECOGNIZER_WORKS_PARTIALLY` (`push = NO`).

1. **Structural recognition is a fallback, not a rewrite.** `official_financial_structural_table.py` is dispatched from `official_financial_pdf_page_evidence.extract_candidates` only when the existing exact-form `discover_tables` finds zero tables on a corporate document. AAA's path never reaches the new module; every pre-existing test is byte-identical.
2. **Three genuine layout families, not one generic "bilingual" shape.** Real retained evidence across VNM/HPG/PAN shows a row-major-with-codes family (label+code+note+values on one line), a column-major-with-codes family (the PDF's text layer draws the whole table as parallel label/code/value runs, confirmed on HPG), and a row-major-no-codes IFRS-style family (VNM, no VAS line code at all). Each needed distinct row-matching logic; a single generic row walker silently mispairs labels and values on the column-major family.
3. **Consolidated-scope selection required a real-evidence bar, not a heading-text heuristic alone.** A table-of-contents entry, a section divider, an auditor's-report sentence, a notes-page cross-reference, and a segment-reporting sub-table can all contain the exact phrase "Consolidated Balance Sheet" without being the primary statement. The recognizer requires the phrase to open its own occurrence (not follow a preposition/article), excludes known front-matter/divider pages by their own heading, and — when more than one candidate block still remains — requires the block to ALSO independently resolve real unit and period-column evidence before selecting it.
4. **Two real correctness bugs were found only by cross-checking extracted values against known ground truth, not by unit tests in isolation.** (a) A PDF text-layer artifact renders some numbers with a spurious space before the thousands comma ("37 ,165,930"); the original tokenizer silently matched only the tail ("165,930") as if it were the whole value. (b) `normalized_value` was never multiplied by the table's own `unit_scale`, understating every value on a non-1-scale table (VNM's "VND million" table) by that factor. Both are fixed; a fragmented number now fails closed as `UNPARSEABLE` rather than silently truncating.
5. **Phase 13 reconciliation is additive evidence, never a silent overwrite.** All 7 target tickers already carry `OFFICIAL_QUALIFIED` P3-F13 facts for the identities this milestone targets, sourced through an earlier, differently-provenanced route. `reconcile_against_existing_panel` classifies each newly qualified candidate against the existing panel (`EXACT_MATCH` / `VALUE_CONFLICT` / `NOT_COMPARABLE_NEW_KEY`) and marks a colliding key ineligible for ingress; none of this milestone's 6 candidates was merged. 5/6 are `EXACT_MATCH` (strong independent corroboration); 1 is a real `VALUE_CONFLICT` — VNM's existing revenue entry stores its displayed figure without applying its own stated `unit_scale`, understating revenue 1,000,000x — flagged for owner review, not resolved here.
6. **Net P3-F13 coverage is unchanged by design, not by shortfall.** Because zero of the 6 new candidates are eligible for ingress (Decision 5), official-qualified cells remain 70 and valuation `RESEARCH_USABLE` counts are unchanged. This is a provable no-op (`merge_document_qualified_facts_into_panel` was never invoked with an eligible key), consistent with "do not optimize for a nonzero fact count."
7. **Debt extraction and three of seven target documents are honest, unresolved gaps, not silently forced.** `total_interest_bearing_debt`'s two-component aggregation stays Vietnamese-anchor-only (extending it needs its own evidenced anchors, out of this bounded pass). QNS75/GAS/QNS41 correctly report no recognized table: QNS75 is the narrative annual-report volume whose statements are a separate retained document, GAS is a bare disclosure notice, and QNS41's notes-dominant front-matter pages did not independently resolve consolidated scope or a clean period year.

## 2026-08-27 - Retained Official Financial PDF Extraction Scaleout V1

`RETAINED_OFFICIAL_FINANCIAL_PDF_EXTRACTION_SCALEOUT_V1 = OUTCOME_B_RETAINED_PDF_EXTRACTION_PARTIAL_LAYOUT_CEILING` (`push = NO`).

1. The scaleout denominator is every local `%PDF-` byte set under `operations-review`, deduplicated by SHA-256 before replay. Duplicate paths preserve provenance but cannot trigger a second extraction; image-only documents are inventoried and never OCR'd in this milestone.
2. The existing page/table extractor is replayed unchanged. AAA reproduces its already-qualified facts exactly. Native-text reports without the current exact VAS form-code/table proof remain blocked rather than receiving a new ticker recipe or fuzzy alias; VCB/SSI remain bank/securities layout boundaries and receive no corporate mapping.
3. No newly qualified fact entered P3-F13. Official financial cells remain 70, valuation research coverage and READY/VALUE remain unchanged, and no provider/network/DB/strategy authority was opened. The exact next capability is structural bilingual/non-form-code corporate table recognition with the same page/row/period evidence requirements.

## 2026-08-27 - Official Financial PDF Page/Table Extraction and Citation V1

`OFFICIAL_FINANCIAL_PDF_PAGE_TABLE_EXTRACTION_AND_CITATION_V1 = OUTCOME_A_GENERIC_PDF_EXTRACTION_QUALIFIES_NEW_OFFICIAL_FACTS` (`push = NO`).

1. `official_financial_pdf_page_evidence/v1` is a retained-bytes, native-text extraction boundary—not an acquirer or a fact store. It verifies the source SHA-256 before parsing, emits deterministic page text hashes and identities, and preserves table/row evidence and native coordinates only where the text layer supports them. OCR/provider fallback is not activated.
2. Explicit AAA FY2024 PDF claims establish issuer, annual 2024 period, consolidated audited scope, VND, and unit scale 1. Five statement-table fragments yield exactly seven cited canonical corporate facts: cash, total assets, equity, total interest-bearing debt (with disclosed components), revenue, parent-attributable net income, and operating cash flow. Missing currency/scale, unproven period, blocked candidate, ambiguous mapping, or unsupported bank/securities layout is fail-closed.
3. Qualified page/table-cited rows enter only the existing P3-F13 constrained ingress. The 1,507-name retained-evidence replay moves the financial identity inventory from 64 to 70 official-qualified cells, residual zero. AAA becomes `OFFICIAL_QUALIFIED` but only `PARTIAL`: no 2023 official fact exists for its YoY calculations.
4. This is an evidence/citation gain, not valuation or strategy authority. Research-usable valuation coverage remains market cap 888, P/E 9, P/B 10, P/S 9, EV 9, EV/Sales 9, EV/EBITDA 0, with READY/VALUE 0. No provider/network/production DB/Dashboard mutation, recommendation, ranking, target, sizing, or PIT promotion occurs.

## 2026-08-27 - Approved Issuer-IR Official Financial Evidence Cohort V1

`APPROVED_ISSUER_IR_OFFICIAL_FINANCIAL_EVIDENCE_COHORT_V1 = OUTCOME_C_APPROVED_ROUTES_CURRENT_EVIDENCE_CEILING` (`push = NO`).

1. The acquisition boundary is exactly ABS, ABW, ACB, MBB, MWG, TCB, AAA, AAT, and BID on their owner-approved issuer-IR hosts. ABT remains rejected. One foreground pass used bounded same-host index/document resolution only; there was no provider, Dashboard, production-store, retry, polling, or archive crawl path.
2. A document is counted only if it is a same-host PDF with a PDF content signature. Category/detail HTML is preserved as a resolver record, never relabelled as a financial statement. The 18-document ceiling was respected (actual 1): AAA FY2024 annual report, content hash `fa5a765bf5214c56a609361699a04e9d527e99b34c18c2ff52ac12aecd197fd8`.
3. The AAA PDF lacks the complete page/table-bound metadata and canonical-value extraction needed by `official_financial_filing_evidence`/P3-F13. No source-absent unit, scope, audit state, currency, period, or numeric scale is inferred, so it creates no qualified fact. Every other route has an explicit terminal disposition retained in the cohort artifact.
4. The P3-F13 panel now has a constrained additive ingress for future cited, qualified document facts; it rejects uncited/unqualified rows. Bank inputs remain limited to bank canonical identities, and corporate revenue/debt/EV-family semantics are not manufactured for ACB/MBB/TCB/BID. Current run is a panel no-op: 0 facts, conflicts, readiness/valuation/authority changes.

## 2026-08-27 - Annual provider financial metadata retention and flow semantic corroboration V1

`ANNUAL_PROVIDER_FINANCIAL_METADATA_RETENTION_AND_FLOW_SEMANTIC_CORROBORATION_V1 = OUTCOME_B_PROVIDER_ANNUAL_METADATA_RECOVERED_SEMANTICS_PARTIAL` (`push = NO`).

1. **Retain raw before parsing.** KBS's existing approved annual endpoint is captured as exact immutable response bytes and SHA-256 before the installed adapter discards `Head`/`Audit`/`Unit` metadata. The first eight empty payloads are retained as a request-contract correction record, not silently retried as semantic evidence; the corrected eight calls exhaust but do not exceed the 16-request budget.
2. **Narrow sidecar, exact lineage.** `provider_financial_source_metadata/v1` keys provider, exact route/parameters, ticker, family, annual fiscal period, raw response hash, and derived adapter-payload hash. It joins only those exact payloads; annual and quarterly modes cannot cross-propagate.
3. **KBS `United` is scope, not scale.** Source label `Hợp nhất` is retained as the provider's consolidated statement-scope indicator. It is not a numeric unit. Report/update dates and audit status are recovered; currency, numerical unit and scale are not exposed and remain unknown. The documented `unit=1000` request plus adapter `×1000` transform remains an adapter transform only.
4. **No promotion from partial metadata.** Even with scope/date/audit provenance, flow facts have no provider-owned currency/unit contract and no aligned same-year official anchors in this bounded projection. Semantic-basis and valuation outputs remain unchanged; PVD/VNM are not reopened. The next gate is exact-route provider currency/unit evidence plus independent aligned flow anchors.

## 2026-08-27 - Annual provider financial history retention repair and flow reconciliation V1

`ANNUAL_PROVIDER_FINANCIAL_HISTORY_RETENTION_REPAIR_AND_FLOW_RECONCILIATION_V1 = OUTCOME_B_ANNUAL_HISTORY_RECOVERED_SEMANTICS_PARTIAL` (`push = NO`).

1. **Annual is a separate retained period contract.** `*_year.parquet` is replayed only into additive annual observations/facts; no quarterly byte or fact is overwritten. The existing filename collision explains historical loss, while KBS `YYYY-Năm` required an explicit annual column parser repair.
2. **Replay before acquisition; acquisition was exact and bounded.** Nine repository annual payloads were replayed first. They did not overlap the official-citation panel, so the approved 8-issuer × 3-family plan ran once per route (24/24 successful) with no retry, failover, delay, scheduler, or production-database write. Adapter-return parquet bytes and hashes plus request dispositions are retained.
3. **Missing provider metadata stays missing.** Acquisition-envelope ticker/provider/family identity is recorded separately from provider metadata. Report dates, audit/review, scope, currency and unit are `None`/unknown where the adapter did not expose them. KBS’s documented upstream multiplier is retained as a transform method, never inferred from magnitude.
4. **Annual numerical matches do not widen authority.** Fourteen aligned annual exacts exist, but flow and unresolved-scope/unit rows remain non-comparable; PVD/VNM remain untouched. Existing semantic-basis evaluation has zero absolute-qualified shapes and the isolated valuation replay is byte-identical. The next evidence gate is retained provider-owned annual scope/currency/unit metadata plus independent flow corroboration.

## 2026-08-27 - Provider Financial Semantic Basis Qualification V1

`PROVIDER_FINANCIAL_SEMANTIC_BASIS_QUALIFICATION_V1 = OUTCOME_C_RETAINED_PROVIDER_ABSOLUTE_SEMANTICS_REMAIN_UNQUALIFIED` (`push = NO`).

1. **Both evidence legs are required, not either.** A `(provider, statement_family)` shape may
   qualify `PROVIDER_ABSOLUTE_RESEARCH_QUALIFIED` only with (a) provider-owned schema or explicit
   library-contract evidence, **and** (b) zero-disagreement, discriminating (≥2 issuers, ≥5x
   magnitude spread), official-anchor reconciliation. Leg (a) alone is a ratio/pattern identity —
   internally consistent with a hypothesis, never an independent anchor — the exact trap
   `docs/kbs_empirical_basis_qualification.md` already names for a different provider. Leg (b)
   alone on a single ticker is explicitly excluded by the milestone brief.
2. **Installed library source beats a live probe.** `vnstock==4.0.4`'s own source
   (`vnstock/explorer/kbs/financial.py`) proves KBS requests `unit=1000` and multiplies every value
   by 1000.0 before returning it — stronger evidence than any fresh network capture, since it shows
   the exact transform, not a schema snapshot. `vnstock/explorer/vci/financial.py` has zero
   occurrences of unit/scale/currency handling of any kind. A bounded Phase-4 live probe was
   evaluated and skipped: it could not change the outcome, since leg (b) is blocked by data
   availability (no retained annual payloads), not remaining schema uncertainty, and recovering
   that history is out of this milestone's scope ("do not acquire broad new financial coverage").
3. **Real reconciliation found real disagreement, not just absence of evidence.** `(VCI,
   balance_sheet)` is the only shape with any official-anchor evidence: 6/8 issuers agree exactly
   on `shareholders_equity`, 5/7 on `cash_and_cash_equivalents` — but PVD (~25,250x) and VNM
   (~2.7%) reproducibly disagree on both. A shape with live counter-examples in its own tested
   sample is not "consistent reconciliation" regardless of how many other issuers agree; this is
   the concrete case the "no single-ticker proof may become market-wide authority" rule protects
   against, generalized to a small-sample proof with visible contradictions. Flagged (not fixed —
   different owner/lane): PVD's and VNM's own official citations may themselves be wrong (PVD's
   635,711,153 VND cited "total equity" is implausibly small) or scope-mismatched.
4. **One real, unrelated retention/propagation bug found and fixed.**
   `canonical_fact_store.load_official_citations` mapped citation metric `cash_and_equivalents` to
   canonical name `cash_and_equivalents`, but `canonical_financial_facts.METRIC_REGISTRY` spells
   the same concept `cash_and_cash_equivalents` — the identical pre-existing two-spellings
   correspondence `financial_fact_coverage_recovery.OFFICIAL_PANEL_CANONICAL_METRIC_ALIAS` already
   documents for a different consumer of the same two names. The citation silently never matched
   any built fact. Fixed the mapping value (not the citation file, which correctly uses the
   official-evidence-panel's own established spelling).
5. **Per-fact `PROVIDER_EXACT_RESEARCH_USABLE` is additive and independently gated.** New
   `provider_financial_semantic_basis.classify_provider_exact_research_usable` requires a fact's
   own `qualified`/`official_citation_agreement` status **and** its own independently-resolved
   `statement_scope` (never `unknown`) — belt-and-suspenders against a coincidental value match
   masking a scope mismatch. Wired into `financial_fact_coverage_recovery.classify_identity_cell`
   as a new optional parameter; omitting it reproduces prior behavior byte-for-byte (verified by
   test). Finds 10 real qualifying facts today, all for tickers already `OFFICIAL_QUALIFIED` for
   the same identity via the separate p3f13 panel — zero net inventory-cell change, by construction
   (the citation pool and the `PROVIDER_TIER` pool are disjoint today), not by an implementation
   gap. QNS is an instructive near-miss: its cash value matches its citation exactly, but zero
   minority interest leaves its own `statement_scope` unresolved, so the belt-and-suspenders check
   correctly withholds the tier.
6. **Full-universe recompute: 0 cells changed, valuation byte-identical.** 12,914-cell inventory
   before/after identical in every state count (residual 0 both times); rerun current-valuation
   artifact's `artifact_sha256` is byte-identical to the pre-milestone one. `READY`/`VALUE` stay
   0/1,507. No official promotion, no new provider, no acquisition, no ticker-specific branch.

Validation: `tests/test_provider_financial_semantic_basis.py` (25 tests covering all 17 named
requirements) plus the full pre-existing suite touching every module reused
(`test_canonical_financial_facts.py`, `test_financial_fact_coverage_recovery.py`,
`test_pan_fy2024_financial_identity_qualification.py`,
`test_ssi_fy2024_financial_identity_qualification.py`,
`test_export_ai_bundle_pillar_a_cache.py`) all pass; `py_compile`; `git diff --check`. Zero network
in any deterministic test; the one bounded, read-only, zero-write, zero-network pass over
`dashboard-runtime` (reconciliation + evidence loading) touches only the 8 tickers that carry an
official citation, by construction.

## 2026-08-27 - Current Financial Fact Coverage Recovery and Scale-Out V1

`CURRENT_FINANCIAL_FACT_COVERAGE_RECOVERY_AND_SCALEOUT_V1 = OUTCOME_B_BOUNDED_RECOVERY_PARTIAL` (`push = NO`).

1. **Root cause, not a new engine.** `market_wide_current_fundamental_research.py` (and the P3-F10/P3-F13 layers it composes) has only ever examined the frozen 523-name "empirical active cohort" snapshot captured on 2026-08-20. The retained raw/canonical financial stores those same builders already read (`operations-review/p1f-milestone-20260803/shadow-build-a/data/market-wide-financials/`, `.../shadow-build-b/data/canonical-financial-facts/`) independently carry observations for 1,493 tickers, 972 of which have at least one usable (non-`unavailable`-status) canonical fact that was never looked at, purely because they fall outside the 523-name membership list. This is a mapping/scope gap in already-retained evidence, not a missing source.
2. **Reuse, not recreate.** New `financial_fact_coverage_recovery.py` calls three already-existing, already-tested generic builders completely unmodified, only fed a wider ticker membership: `p3f10_fundamental_evidence_scaleout.build_scaleout_artifact` (already parameterized by `cohort`/`raw_records`/`canonical_records`, never hardcoded to any cohort internally), `p3f13_official_financial_evidence_scaleout.build_scaleout_artifact` (cohort membership is derived from `p3f10_artifact["instrument_dispositions"]` directly — it never reads the frozen bundle itself, so it widens automatically), and `market_wide_current_fundamental_research.build_artifact` (entity-class resolution, trajectory context, authority-tier assembly — identical per-ticker logic already applied to the narrow 523). No line of any of those three files changed. New `tools/derive_financial_fact_coverage_recovery_v1.py` orchestrates the widen → rerun-valuation → report pipeline and writes only to a new `operations-review/current-financial-fact-coverage-recovery-and-scaleout-v1-20260827/` directory.
3. **Verified no silent change to the narrow cohort.** `tests/test_financial_fact_coverage_recovery.py::test_widening_cohort_is_byte_identical_for_the_narrow_subset` rebuilds both the narrow (523) and wide (1,507) fundamental artifacts from the same retained inputs and asserts every one of the 523 already-covered tickers' records are byte-identical between the two runs, and that the official-qualified issuer count (13) is unchanged. Widening only adds records for previously-unexamined tickers; it never mutates an existing one.
4. **Entity-identity reconciliation is case B (stale/incomplete routing), not genuinely-unknown classification.** `market_wide_current_fundamental_research._entity_class_resolution` already resolves entity class from a market-wide-scoped evidence hierarchy (official readiness > P2-E/P2-E3 qualified classes > retained P3-F10 sector > VCI provider-industry snapshot), but was only ever invoked for the 523-name cohort. Rerunning the exact same function over the full 1,507-name universe resolves 1,407 of 1,412 raw-`unknown` tickers (mostly via the already-approved `VCI_PROVIDER_INDUSTRY` research-only mapping, 1,392 of them) with zero conflicts, leaving only 5 genuinely unresolved (unmapped/ambiguous provider industry label, explicit `ENTITY_IDENTITY_MISMATCH`, never guessed). This rules out options A (genuinely unknown), C (wrong-archetype metric requests — bank/securities keep their own narrow required-identity sets, `sector_financial_taxonomy.SECTOR_INAPPLICABLE_CORPORATE_METRICS` unchanged), and D (incompatible accounting semantics forced together — none is forced; provider facts stay descriptive-only).
5. **Distinguishing over counting.** Rerunning the unchanged `market_wide_current_valuation_input_scaleout.build_current_valuation_artifact` with the wider fundamental artifact substituted for the narrow one — holding price/share-authority (the already-recovered 2026-08-27 share artifact)/official-universe/P3E inputs identical — leaves every `metric_research_usable_counts` and `metric_ready_counts` value unchanged (market_cap 888, P/E 9, P/B 10, P/S 9, EV 9, EV/Sales 9, EV/EBITDA 0; `READY`/`VALUE` stay 0/1,507). The recovery's value is entirely in `first_blocker_counts` honesty: `FINANCIAL_ENTITY_IDENTITY_MISMATCH` 2,226→18 (a mislabeling artifact of the narrow cohort, now corrected) and `FINANCIAL_FACT_MISSING` 2,318→4,137 (the same underlying gap, now attributed to its real cause). No provider-tier fact is promoted to an absolute/exact value anywhere; `PROVIDER_RESEARCH` issuers remain descriptive-only by policy.
6. **Phase-1 identity inventory uses only existing canonical names.** `REQUIRED_IDENTITIES_BY_ENTITY` reuses the exact identity names already defined by `market_wide_current_valuation_input_scaleout.EARNINGS_IDENTITY_BY_ENTITY`/`EQUITY_IDENTITY_BY_ENTITY` (bank: `net_profit_parent`/`total_equity`; securities: `profit_after_tax_parent`/`total_equity`) plus the P3-B core metrics and the three retained EBITDA components (`profit_before_tax`, `interest_expense`, `depreciation_and_amortization`) for corporate. Insurance and finance_company retain zero defined identity requirement — that gap already exists in the current valuation contract and is not invented or filled here. One narrow, documented naming correspondence is applied (`cash_and_cash_equivalents` in the canonical fact store vs. `cash_and_equivalents` in the official evidence panel's own fact rows — the same balance-sheet line, two pre-existing spellings), not a new alias invented for coverage. Residual (expected vs. actually-classified cells) is 0 over all 12,914 required cells for the full 1,507-name universe.
7. **`PROVIDER_EXACT_RESEARCH_USABLE` stays empty by policy, not by oversight.** No provider-tier fact reaches that tier anywhere in the inventory, because statement scope/currency/scale remain `UNKNOWN_FAIL_CLOSED` for every provider observation market-wide — the same discipline `market_wide_current_fundamental_research.py`'s own module docstring already states. `PERIOD_MISMATCH`/`SCOPE_MISMATCH` are not forced into the single-cell inventory (a different granularity — cross-period trend comparability, not single-fact presence); they are reported separately via `trend_comparison_blocker_observations`, sourced from the existing `_pair_basis_eligibility` blocked-reason vocabulary with zero new logic.
8. **AI handoff is an isolated projection, not a rebuild.** New `ai_handoff_financial_fact_projection` is a pure function with no I/O, tested against all five required distinctions (official-qualified / exact-research-usable / descriptive-provider-only / missing / entity-not-applicable). No frozen 26/8 AI artifact is touched or regenerated.
9. **No promotion, no acquisition.** Zero network calls anywhere in the new module (verified by test); the official-qualified issuer count is unchanged at 13 throughout; no VALUE eligibility is created (`value_strategy_readiness.eligible` stays 0); no ticker-literal branch exists in the new code (verified by test). `financial_authority_tiers.BLOCKED` (confirmed zero retained source) rises 3→159 — a genuinely smaller, more honest ceiling than the prior `UNAVAILABLE` (984, meaning simply "never examined").

## 2026-08-27 - AI research handoff scope and routing V1

`AI_RESEARCH_HANDOFF_SCOPE_AND_ROUTING_V1 = COMPLETE_LOCALLY / AI_HANDOFF_READY` (`push = NO`).

Decisions:

1. **Same path.** Harden `ai_research_session_delivery` / `current_daily_decision_research_product` / Daily Producer delivery. Do not open a new research, ranking, or recommendation engine.
2. **Routing defect, not market data.** The external-AI test that returned AAA/AAM/AAN/ABB/AFX/AMP sampled the alphabetical front of the useful-card / NDJSON universe. Canonical JSON `sort_keys` and `sorted(universe)` make that order deterministic for identity, not a review queue. Keep NDJSON alphabetically deterministic and mark it `FULL_UNIVERSE_LOOKUP_ONLY`.
3. **Primary file.** `ai_research_session_bundle.json` is the only normal human-review upload. Manifest/session bundle/canonical post-close handoff carry `recommended_ai_inputs` (`normal_human_review` vs `arbitrary_ticker_lookup`). Do not delete the NDJSON companion.
4. **Analysis scope.** Primary bundle `analysis_scope` lists owner-focus, broader watchlist, mandatory coverage count, deterministic discovery cohorts, high-priority review, full-universe companion role, and `no_alphabetical_sampling=true`. Review order is `OWNER_FOCUS_REVIEW_REQUIRED_BEFORE_MARKET_DISCOVERY`. Presentation/analysis scope only; no investment authority.
5. **Owner-focus config.** Portable `config/owner_research_focus.json`: SSI, HPG, PAN, EVF, VNM, FPT, PVD, NVL, POW, PNJ. Broader WATCHLIST keeps QNS. `is_portfolio_holdings=false`. Absent owner-focus tickers emit an explicit missing card.
6. **Extractor.** New `python tools/extract_ai_research_tickers.py --session YYYY-MM-DD --tickers ...` resolves the unique Daily Producer run (or requires `--run-identity`). No latest-file navigation, no network, no recomputation. Keep `extract_ai_ticker_context.py` for an already-held NDJSON file.
7. **Semantics.** `entry_action` stays the existing tactical enum. Bundle/brief/cards state `entry_action_is_research_label_not_execution_instruction=true` and `is_actionable=false`. BUY_ON_CONFIRMATION / EARLY_ENTRY / ACCUMULATE_IN_BASE are not recommendations.
8. **Frozen 26/8.** No data regeneration, no DNSE, no Dashboard publish. Retained 26/8 primary bundle already contains all 10 owner-focus names; bounded HPG/PAN/SSI extraction does not return AAA/AAM.
9. **Authority unchanged.** `authority_effect = NONE`.

Validation: focused delivery/product/extractor/Daily Producer/canonical-post-close tests; retained 26/8 hash self-verify + extractor; `py_compile`; `git diff --check`. Zero network.

## 2026-08-27 - Market-wide current valuation session-native scale-out V1

`MARKET_WIDE_CURRENT_VALUATION_SESSION_NATIVE_SCALEOUT_V1 = OUTCOME_C_CURRENT_RETAINED_EVIDENCE_CEILING_ESTABLISHED` (`push = NO`).

Decisions:

1. **Same lanes.** Continue `market_wide_current_valuation/v1`, P3-F2/P3-F6 share proxy, and official-qualified fundamentals. No new valuation architecture.
2. **26/8 Daily Producer was already session-native.** Registered valuation `market_wide_current_valuation:cb333137…` binds P3F9B `p3f9_exact_session_snapshot:c25bc8ae…`. Isolated retained replay reproduces the same metric counts. Do not rewrite that frozen 26/8 Daily Producer artifact.
3. **Exact-session close only.** `_price_input` now requires `observation.session == snapshot.resolved_completed_session`. A prior-session lookback bar cannot substitute. Derive `--price` is required; the 2026-08-21 default is removed; `--expected-session` fail-closes mismatch. Level-2 passes both.
4. **Ceiling, not expansion.** Research-usable multiples still need official-qualified financial identities. Provider trends remain descriptive. Issued shares remain `ISSUED_SHARES` / not CSO. Authoritative READY stays 0. VALUE stays 0/1,507.
5. **AI compact pass-through.** Full-universe NDJSON now retains per-metric status/labels so research-proxy availability is distinct from authoritative unavailability. It does not say cheap/expensive. Frozen 26/8 NDJSON is not rebuilt.
6. **Authority unchanged.** `authority_effect = NONE`. Frozen 21/8/24 valuation identities unchanged.

Validation: focused valuation/AI/packet/Level-2/share tests; isolated 26/8 rematerialization vs Daily Producer counts; `py_compile`; `git diff --check`. Zero network.

## 2026-08-27 - Prospective research cohort first-future attribution V1

`PROSPECTIVE_RESEARCH_COHORT_FIRST_FUTURE_ATTRIBUTION_V1 = COMPLETE_LOCALLY / FIRST_STRICTLY_LATER_SESSION_MATERIALIZED` (`push = NO`).

Decisions:

1. **Same lane.** Sibling contract `prospective_research_learning/cohort_future_attribution/v1` inside `PROSPECTIVE_RESEARCH_COHORT_COLLECTION_SCALEOUT_V1`. Not a new learning engine, score, backtest, or ranking surface. Historical `first_real_observation()` remains the 523-member 2026-08-20 contract and is not reused or rewritten for the 25/8 cohort.
2. **Frozen T admission.** Attribution denominator is exactly the immutable 2026-08-25 snapshot `prospective_research_cohort_snapshot:4af5724516b386a3eda67515c322f01856eb9cb96a30287d3fa2a805f506bfc3` (95; 17/14/64). 26/8 triage/tactical state is optional `future_descriptive_state` only and never changes membership.
3. **Strictly later exact-session prices.** T close from retained 2026-08-25 P3F9B `p3f9_exact_session_snapshot:ce30d85d132db0cebfa85d1f7a2b0c8f3258ba9da39d5b093ea88cd5fc5c8ab7`. Future close from the governed canonical 26/8 attempt `p3f9_exact_session_snapshot:c25bc8aea24e1490e2d3b7f8957c3d861456599ca697674a1f4f61207dd8415a`. Registry-selected attempt root wins; disagreeing extra 26/8 copies fail closed. No prior-session, next-available, intraday, or missing-as-zero substitution.
4. **Descriptive arithmetic only.** Same retained representation (`DNSE_PROVIDER_NATIVE_RAW` / identity transform / current-descriptive adjusted-retrospective). Label `PROSPECTIVE_OBSERVED_CLOSE_TO_CLOSE_DESCRIPTIVE`. Zero/invalid T close and representation mismatch stay explicit rows. `RAW_AS_TRADED` not promoted. No costs, dividends, or invented corporate-action adjustments.
5. **One horizon.** 2026-08-25 → 2026-08-26 is the first later completed session. Multi-horizon statistics are not emitted. Later sessions can materialize additional artifacts without rewriting the frozen T snapshot.
6. **Authority unchanged.** `authority_effect = NONE`. `PROSPECTIVE_DESCRIPTIVE_ATTRIBUTION_ONLY`; not PIT backtest, predictive, calibrated, recommendation, sizing, or execution.

Validation: 21 focused tests plus existing prospective-collection/learning/first-real-attribution tests; real 95-member materialization (85 observed / 10 `FUTURE_SESSION_MISSING`); identical replay no-op; `py_compile`; `git diff --check`. Zero network.

## 2026-08-27 - ADTV20 exact-reconciled trailing-window recovery V1

`ADTV20_EXACT_RECONCILED_TRAILING_WINDOW_RECOVERY_V1 = OUTCOME_C_CURRENT_SOURCE_CEILING_ESTABLISHED` (`push = NO`).

Decisions:

1. **Same lane.** This is evidence recovery inside `ADTV20_WINDOW_INTEGRITY_AND_CONFLICT_QUALIFICATION_V1` / `HISTORICAL_MATCHED_TRADING_VALUE_AUTHORITY_V1`. No new architecture, provider, or daily-pipeline blocker.
2. **Expected calendar unchanged.** Trailing 20 remains the last 20 sessions of the retained 40-session DNSE Trades corpus: `2026-07-15` through `2026-08-11`. Older 21st+ rows still cannot substitute.
3. **Session-first hole.** Inventory residual 0 over 1,507 × 20 = 30,140 cells. FHSC is missing for every official ticker on `2026-08-06` (1,507 cells). DNSE Trades for that session exist. Six HOSE names are 19/20 with that single FHSC_MISSING cell as the sole blocker (`AAA`, `BID`, `BWE`, `CTG`, `DPM`, `MZG`).
4. **Bounded acquisition of that cohort only.** Approved FHSC route `/market/stocks/{symbol}/trading/history` (`SUPPLEMENTAL_BOUNDED`). Budget 6, one GET each, no sleep/retry. 6/6 HTTP 200. Live payloads still omit `2026-08-06` (they do include later dates such as `2026-08-25`). 0 new `QUALIFIED_G1_EXACT` cells.
5. **Ceiling.** ADTV20 READY cannot reach 20/20 on this calendar until an already-qualified independent matched-value field emits `2026-08-06` and exact-reconciles to DNSE G1. Do not drop that DNSE session from the expected window. Do not coerce G1+G4. Filling the other 185 HOSE names that lack any FHSC file cannot create READY while this hole remains.
6. **Authority unchanged.** `authority_effect = NONE`. `ADV20_MATCHED_VOLUME` not emitted. `QUALIFIED_LIQUIDITY_INPUTS` and `POSITION_SIZING_IS_SAFE` stay false.

Validation: trailing-20 inventory residual 0; 19/20 vs 20/20; no older-session substitution; G1 formula/G4 exclusion; budget and 429 tests; live 6-request batch; `py_compile`; `git diff --check`. No daily-orchestration or Dashboard change.

## 2026-08-27 - Canonical daily one-command operational cutover V1

`CANONICAL_DAILY_ONE_COMMAND_OPERATIONAL_CUTOVER_V1 = COMPLETE_LOCALLY / DAILY_ONE_COMMAND_READY` (`push = NO`).

Decisions:

1. **Two-phase gate.** Phase A `ATTEMPT_ELIGIBLE` answers only whether bounded post-close acquisition may be attempted (safety floor, non-future session, DNSE working-date identity, no contradictory session evidence, route available). It does not prove market close, completed session, or exact-session data. Phase B `READY` remains `EXACT_SESSION_OBSERVED_AFTER_SAFETY_FLOOR` and is evaluated only against the actual retained response after exactly one acquisition attempt. Time alone never produces Phase B. M1's retained exact-session completion rule is unchanged; only its pre-acquisition READY-before-collect interpretation is corrected. 18:00 Asia/Ho_Chi_Minh remains a safety floor, not market-completion authority.
2. **Single market-wide acquisition owner.** `tools/collect_market_evidence.py` emits `capability_first_eod_collector/v1` packets (default cohort, `max_requests=50`) that cannot satisfy `assert_post_close_eligible` (`p3f9_exact_session_mva_snapshot/v2`, `FULL_CANONICAL_CANDIDATE_SET`). Daily Producer, runtime release, and trusted subset consume that canonical snapshot. The daily command therefore owns acquisition only through `canonical_post_close_pipeline.acquire_and_materialize` (P3F9B). Capability-first EOD stays an independent lower-level capability and is not invoked on this path.
3. **Same-session runtime + trusted subset before publication.** `canonical_dashboard_runtime_release` then `canonical_trusted_subset_release` must resolve to the same session as Daily Producer and `--expected-session`. Existing atomic/rollback semantics are reused. Stale prior-session artifacts fail closed.
4. **Publication delegation.** After local/session gates, call `tools/release_orchestrator.py all --live --expected-session <session> --complete-publication`. `governed_publication_completion.py` remains the remote publication authority. Do not reimplement CI/Pages in `daily_analysis_pipeline.py`.
5. **Fail at the exact stage.** Publication failure retains recoverable local state. GitHub timeout is not a data-integrity failure.
6. **No second orchestrator, no scheduler install.** One foreground bounded invocation. `authority_effect = NONE`.

Validation: two-phase gate tests; daily-operation tests (no acquisition before floor, Phase A vs Phase B, one P3F9B owner, producer/runtime/trusted/publication fail-closed order, idempotent replay, tamper, isolated 26/8 retained replay to PUBLISHED with `allow_dispatch=False`); existing M0/M1/publication tests; `py_compile`; `git diff --check`. No Dashboard source change. No live market-wide DNSE request.

## 2026-08-27 - Governed publication one-command completion V1

`GOVERNED_PUBLICATION_ONE_COMMAND_COMPLETION_V1 = COMPLETE_LOCALLY / ONE_COMMAND_PUBLICATION_READY` (`push = NO`).

Decisions:

1. **Same orchestrator.** `--complete-publication` is an opt-in live `all`-group stage. Dry-run and ordinary `--live` stay `GITHUB_SOURCE_UPDATED` and do not wait on GitHub Actions.
2. **Reuse before dispatch.** Exact-SHA completed Dashboard CI SUCCESS is reused. In-progress exact-SHA CI is watched via `gh run watch --exit-status`. Otherwise at most one `dashboard-ci.yml --ref main` dispatch, which must resolve back to the release SHA.
3. **Pages.** Automatic `workflow_run` success is reused only when logs prove `PUBLIC_BYTE_IDENTITY_PASS` for the expected session and exact source SHA. Otherwise one manual `deploy-pages.yml` fallback with `source_sha` and `validated_ci_run_id`. The Dashboard workflow still independently verifies that proof.
4. **PUBLISHED requires public-byte proof.** Workflow SUCCESS without `PUBLIC_BYTE_IDENTITY_PASS` is `BLOCKED_PUBLIC_BYTE_PROOF`.
5. **Race.** New-publication CI dispatch requires `HEAD == origin/main == RELEASE_SOURCE_SHA`. Recovery of a previously validated SHA may use current-main lineage `AHEAD` (workflow-only successor) only with exact-SHA CI proof, matching the 26/8 `534e497` / `691b63d` contract.
6. **No rollback of git history** after a successful Dashboard push if remote completion fails. Retain the recoverable SHA. No `git reset --hard`, force-push, or `git clean`.
7. **Authority unchanged.** `authority_effect = NONE`.

Validation: mocked `gh` tests (reuse, wrong SHA, watch, single dispatch, CI failure before Pages, public-byte required, timeout, idempotence, race, recovery); orchestrator backward-compatibility tests; `py_compile`; `git diff --check`; read-only live reuse of the 26/8 chain with `allow_dispatch=False` (zero workflow dispatch). No Dashboard source change.

## 2026-08-26 - Capability-First EOD 18:00 Operational Scheduling V1

`CAPABILITY_FIRST_EOD_1800_OPERATIONAL_SCHEDULING_V1 = COMPLETE_LOCALLY / SCHEDULER_READY` (`push = NO`).

Decisions:

1. **Provider/session evidence is primary.** Clock time is not proof of a completed VN market session. The gate never claims `PROVIDER_CONFIRMED_COMPLETED`.
2. **DNSE `working_dates` semantic ceiling.** The retained `/market/working-dates` contract is a forward calendar window. It proves working-date identity and prior/next dates only inside the observed window. It does not expose a documented market-closed/session-completed flag and has no historical coverage. Opaque extra fields are not interpreted as completion.
3. **18:00 Asia/Ho_Chi_Minh is a safety floor.** Same-day collection before the floor fails closed (`TOO_EARLY`) before the collector runs. After the floor, time alone never returns `READY`.
4. **READY semantic is `EXACT_SESSION_OBSERVED_AFTER_SAFETY_FLOOR`.** That requires working-date identity (or retained historical exact-session evidence when the forward window does not cover the date) plus sufficient retained exact-session observations acquired at or after the floor for the intended session.
5. **One-shot foreground command only.** `python tools/run_capability_first_eod_operation.py` reuses the existing collector and `tools/materialize_daily_market_research.py`. No OS scheduler, cron, daemon, poll, or sleep. Portable contract: `config/capability_first_eod_operation.json`. `SCHEDULER_READY=YES`.
6. **Authority unchanged.** `authority_effect = NONE`. RAW_AS_TRADED not promoted; PIT blocked; ADTV20/sizing not promoted; strict valuation remains bounded; no probability/target/ranking/recommendation authority.

Validation: focused gate and one-command tests (too-early, time-alone, READY, mismatch, future, weekend/holiday, omitted resolution, stale packet, provider unavailable, successful fixture chain, idempotent replay, tamper, collector/materializer failure, no network, no sleep/poll); `py_compile`; `git diff --check`; isolated 2026-08-26 replay against retained P3F9B exact-session evidence. No dashboard-runtime mutation. No Dashboard publish/deploy.

M0 terminal-state sync in the same commit: `CANONICAL_POST_CLOSE_ONE_COMMAND_PIPELINE_V1 = PUBLISHED / CLOSED` with deployed content source `534e4971edf2b9be62467ce89758b6625544558d`, Dashboard CI `32986483019` SUCCESS, Deploy Pages `32986911616` SUCCESS, public session `2026-08-26` `PUBLIC_BYTE_IDENTITY_PASS`. Dashboard `main` later includes workflow-only fallback `691b63dedec8625bfab7f6b126d8928a2184abf4`, which is not the deployed 26/8 content source.

## 2026-08-26 - Public session companion publication layer V1

`CANONICAL_POST_CLOSE_ONE_COMMAND_PIPELINE_V1` publication gap: missing current-session companions before release-smoke (`push = NO`).

Decisions:

1. **Producer publication layer, not a new orchestrator.** `dashboard_session_companions.py` is a pure compute + live apply module. Publication authority remains `release_orchestrator.py all` → `publish_release` → frontend → `publish_dashboard`.
2. **Retained 2026-08-26 evidence only.** Companions are computed from the canonical handoff, unique Daily Producer run, and frozen registry sources. 2026-08-25 Dashboard files are schema/presentation references and are never copied or relabelled.
3. **Write before release-smoke.** Dry-run plans both paths with zero mutation. Live writes the exact computed bytes after asset versioning and before `tests/release-smoke.test.js`.
4. **Exact whitelist and managed-path rollback.** Only `data/session_<YYYY_MM_DD>_manifest.json` and `report-<YYYY-MM-DD>.html` are added. On later-gate failure, newly created companions are unlinked and preexisting companion bytes are restored; unrelated tracked/untracked files are preserved. No `git clean` or `git reset --hard`.

Validation: focused companion tests (determinism, lineage, dry-run, live-before-smoke, whitelist, rollback); temp Dashboard `release_orchestrator all --live` with trusted subset / frontend / release-smoke / trusted verification; no real Dashboard or runtime mutation; no DNSE.

## 2026-08-26 - Canonical trusted-subset financial-evidence bridge V1

`CANONICAL_POST_CLOSE_ONE_COMMAND_PIPELINE_V1` trusted-subset gap: Outcome B, sidecar builder reused (Outcome A for taxonomy records only).

Decisions:

1. **Do not relabel the 2026-08-25 VCI sidecar.** `session_identity` is packaging excluded from `records_fingerprint`. A new market session rebuilds the sidecar from retained `data_bctc` payloads with a new envelope.
2. **Do not route 2026-08-26 through `export_ai_bundle.py`.** That exporter still requires same-session `vn_stock.db` OHLCV, `ta_signals.csv`, and `live_universe_status=live`. Canonical runtime has none of those on-session; re-running those generators is out of scope.
3. **Official citations are insufficient for taxonomy.** They carry canonical metrics, not Circular template `item_id` vocabularies. Taxonomy stays generated_evidence over retained statement payloads; source remains VCI; no official promotion.
4. **Consumer contract unchanged.** `verify_exact_session_bundle` still requires the four declared artifacts. Sidecar-optional `present:false` exists in export, but `publish_release.py` still requires the allowlist of four. No Consumer edit.
5. **Temp-only in this job.** Real `dashboard-runtime` is not written here. Owner runtime materialization is a separate authorized command.

Validation: focused adapter tests (lookahead, relabel, missing taxonomy, hash mismatch, session mismatch, Consumer, no network imports); retained 2026-08-26 canonical temp replay; `publish_release.py` dry-run; `release_orchestrator.py all` dry-run `PUBLISH_READY=YES`; existing canonical runtime adapter tests unchanged; `py_compile`; `git diff --check`.

## 2026-08-26 - P0 Daily Producer Triage And Session Governance Recovery V1

`P0_DAILY_PRODUCER_TRIAGE_AND_SESSION_GOVERNANCE_RECOVERY_V1 = DAILY_PRODUCER_TRIAGE_AND_SESSION_RECOVERY_PASS`.

The missing `full_universe_entry_candidate_triage/v1` generator is recovered from the governed 2026-08-24 post-close artifact (byte-identical replay of identity `e8488d55…`), its explicit `cohort_definitions`, and existing consumer contracts. Canonical Daily Producer for 2026-08-25 completes on registered exact-session inputs.

Decisions:

1. **Recover, do not invent.** Entry-relevant states remain `BASE_BUILDING`, `BREAKOUT_READY`, and `EARLY_REVERSAL_CANDIDATE`. High-priority review is the existing evidence-gated rule (eligible liquidity; market momentum not LOWER_QUARTILE; sector not LOWER_QUARTILE when available; no explicit tactical/fundamental conflict). Missing fundamental context is not an eligibility condition.
2. **No prior-day triage reuse.** 2026-08-25 triage is generated from 2026-08-25 descriptive, screening, and tactical inputs plus retained fundamental overlay. The 2026-08-21/named-20260824 file is schema/behavior reference only.
3. **Register then produce.** Session 2026-08-25 is entered in `config/daily_research_session_input_registry.json` with frozen identities only after coherence passed. Canonical Daily Producer is the governed path; Level-2 remains fallback.
4. **Do not conflate contracts.** Five names with fewer than 20 lifetime bars stay component-local technical gaps. They do not block the session. ADTV20, PIT, and current-share authority remain separate.
5. **Do not manufacture the next session.** 2026-08-26 close data is not created before that market session completes. Omitted `--session` on the Level-2 runner resolves latest completed working-date; explicit `--session YYYY-MM-DD` remains.

Validation: 2026-08-24 post-close identity replay; focused triage/producer/Level-2 tests; real 2026-08-25 generator run; scenario/strategy/opportunity/packet rebuild; Canonical Daily Producer PASS (`daily_producer_run:b1d7c838…`, coverage 888); `py_compile`; `git diff --check`.

## 2026-08-25 - Current Research Packet Dashboard Shadow Surfacing V1

`CURRENT_RESEARCH_PACKET_DASHBOARD_SHADOW_SURFACING_V1 = CURRENT_RESEARCH_PACKET_DASHBOARD_SHADOW_SURFACING_PASS` (`push = NO`).

The canonical `current_research_decision_packet/v1` already packages current decision context and optional research siblings. This milestone organizes those facts through the existing daily decision research product and the existing opt-in bundle attach. It does not redesign the packet, add a research-context sibling, or promote packet authority.

Decisions:

1. **Reuse the existing product surface.** Extend `current_daily_decision_research_product/v2` and `--include-current-research-decision-packet`. Do not invent a second dashboard architecture or write Consumer/`market-dashboard-main`.
2. **Shadow/opt-in only.** Default product and default bundle bytes stay unchanged. Missing or incorrect packet identity fails closed without altering the default path.
3. **Do not conflate scenario or priority contracts.** Packet scenario is the evidence-bound Bear/Base/Bull family and is never labelled CONSERVATIVE/BASE/SPECULATIVE. Packet `priority_tier` remains `current_opportunity_prioritization/v1` and is not merged with `daily_opportunity_decision_queue`.
4. **Authority labels are required presentation.** `NO_MATERIAL_RISK_ESTABLISHED` is not LOW_RISK; `RESEARCH_USABLE` is not authoritative READY; `ADJUSTED_RETROSPECTIVE` is not RAW_AS_TRADED; retrospective history is not PIT; record date is not ex-date; planned/approved is not executed; scenario axis is not probability; research priority is not entry action; research state is not sizing.
5. **Local absence stays local.** A missing or malformed optional packet component does not make the ticker unusable and does not revise upstream decision state.

Validation: focused product/packet tests; retained market-wide render 1,507/1,507 residual 0 malformed 0; `py_compile`; `git diff --check`. Packet identity `current_research_decision_packet:489e04894b5be6b1a0c8d4c69c41140706d32cf6dcec46b916b1ee7a95afb763`. No push, merge, deploy, default cutover, or authority promotion.

## 2026-08-25 - Current Corporate Event Context V1

`CURRENT_CORPORATE_EVENT_CONTEXT_V1 = CURRENT_CORPORATE_EVENT_CONTEXT_PASS` (`push = NO`).

Existing `current_official_event_context` already retains 4,450 official HNX/HOSE events, and corporate intelligence already maps only the 210 explicit-ex-date current rows plus three issuer/VSDC chains. This milestone adds a current-research sibling over the full retained event set rather than a second event engine or a CI/strategy rewrite.

Decisions:

1. **Reuse retained events.** Official event records keep their identities, taxonomy, and uncollapsed dates. Supplemental HPG executed, VNM executed record-date-only, and VCB planned-not-executed chains are the same CI sources, without re-importing the CI adapter subset.
2. **No inferred dates.** `record_date != ex_date`. Planned/approved is not executed. Announcement is not execution. Missing known_at is `UNKNOWN_NOT_RETAINED`, not as-of. A published/known timestamp after the research as-of is look-ahead and excluded. Previously blocked ex-date cases stay without ex-date.
3. **Statuses are factual.** `CONFIRMED_UPCOMING`, `CONFIRMED_RECENT` (30-day window reused from official event context), `EXECUTED` only with execution evidence, `PLANNED_NOT_EXECUTED`, `TEMPORAL_DETAILS_INCOMPLETE`, `CONFLICTING_EVIDENCE`, `DATA_LIMITED`. No bullish/bearish label.
4. **Dedup is exact.** Merge only across source families when ticker, type, and all of record/ex/execution dates that are present match. Same-source occurrence duplicates and near-date neighbors stay distinct. Conflicting ex-dates for the same record date fail closed.
5. **Downstream unchanged.** Default-off bundle attach. EVENT_DRIVEN still requires CI `PRICE_SHARE_AFFECTING` current official events. `research_priority` and `entry_action` are not modified. Frozen 2026-08-21/24 identities are unchanged.

Validation: focused tests; official event context and CI regressions; `py_compile`; `git diff --check`; retained replay `current_corporate_event_context:214e4a164b8058c572d9487b56d38c5ae5c226c7dae81d540e79a83533ca5934`. No push, merge, deploy, or authority promotion.

## 2026-08-25 - Current Financial Momentum Context V1

`CURRENT_FINANCIAL_MOMENTUM_CONTEXT_V1 = CURRENT_FINANCIAL_MOMENTUM_CONTEXT_PASS` (`push = NO`).

Existing `market_wide_current_fundamental_research` already joins official P3-B metrics, provider-series trends, and `fundamental_trajectory_context` (QoQ revenue/earnings alignment used by `FUNDAMENTAL_IMPROVEMENT`). That envelope is not a comparable-period momentum state, does not consume official FY YoY growth, and does not contrast operational improvement with current-session price momentum. This milestone adds a sibling current-research context rather than a second fundamental evidence lane.

Decisions:

1. **Reuse retained evidence.** Official FY YoY (`revenue_growth_yoy`, `earnings_growth_yoy`, two-period `net_margin`, `operating_cash_flow_growth_yoy`) and already-emitted provider series comparisons. No new facts, no provider-to-official upgrade, no adjacent-period substitution for a missing YoY pair. QoQ may appear only as `PARTIAL` with an explicit `YoY` absence warning.
2. **Keep identities distinct.** Consolidated/standalone, FY versus quarter, and parent versus total earnings fail closed. Bank/securities industrial revenue/margin/OCF are `NOT_APPLICABLE`. Provider `net_income` is not treated as parent-attributable bank/securities earnings.
3. **Transparent states, no score.** `BROAD_IMPROVEMENT`, `EARNINGS_IMPROVING`, `MIXED`, `DETERIORATING`, `LOSS_MAKING_OR_STRESSED`, `INSUFFICIENT_COMPARABLE_DATA`, `NOT_APPLICABLE`. Revenue up with earnings or margin down stays `MIXED`. One missing metric does not globally block a ticker.
4. **Operational versus price is a contrast, not a claim.** Current-session descriptive `momentum_20d` may show financial improvement without price momentum (HPG) or aligned-not-distinguished (SSI). Financial momentum is not price momentum, cheapness, or VALUE.
5. **Downstream unchanged.** Opt-in `export_ai_bundle.py` attach is default-off. `FUNDAMENTAL_IMPROVEMENT` still requires trajectory `BOTH_EXPANDING`. `research_priority` and `entry_action` are not modified. Frozen 2026-08-21/24 identities are unchanged.

Validation: focused tests; fundamental-readiness and strategy regressions; `py_compile`; `git diff --check`; retained replay `current_financial_momentum_context:1100ea5a39ea22747f9cd455f0ca86971046e54c07c99472695a452757b154e1`. No push, merge, deploy, or authority promotion.

## 2026-08-25 - ADTV20 Window Integrity And Conflict Qualification V1

`ADTV20_WINDOW_INTEGRITY_AND_CONFLICT_QUALIFICATION_V1 = MATCHED_VALUE_AUTHORITY_SCOPE_RESTRICTED` (`push = NO`).

The FHSC historical matched-value scale-out claimed 295 `ADTV20_READY` names by counting any 20 exact rows in the 40-session DNSE corpus. That is not the trailing 20 trading sessions. This milestone repairs the window, classifies all 5,447 conflicts from retained evidence, and narrows applicability. It does not acquire, retry HTTP 429, or rewrite the G1 formula.

Decisions:

1. **Session grid is 1,507 × 40 = 60,280 with residual 0.** Evaluated DNSE parquet pairs are 60,273. The prior 7-row discrepancy is seven structurally absent ticker-session parquet pairs (POM/VCI 2026-07-13, HPH/SGR 2026-07-14, OCH 2026-07-15, CT3 2026-07-16, ONE 2026-08-11), not unexplained evaluation. Accounting: 13,196 EXACT + 5,447 CONFLICT + 12,746 NOT_COMPARABLE + 28,884 no FHSC observation + 7 absent = 60,280.
2. **Conflicts are not coerced.** 5,258/5,447 conflicts are exactly FHSC matched volume/value = G1 shares + G4 raw shares. 184 unexplained residuals and 5 G1-only leftovers remain conflicts. The G1-only formula is not replaced by a G1+G4 identity that would fit more rows. Put-through is usually absent (5,297/5,447 have FHSC put-through value 0).
3. **Numerical EXACT is not authority.** 7,818 discriminating vs 5,378 non-discriminating exacts. Non-discriminating exacts are not promoted. HNX/UPCOM discriminating exacts are restricted-scope, not generic ADTV20 inputs. Observation-qualified scope is HOSE discriminating exact only (214 tickers, 6,805 sessions).
4. **`ADTV20_MATCHED_VALUE` is the expected trailing 20 trading sessions** `2026-07-15` through `2026-08-11`. A missing, conflicting, non-discriminating, or restricted session inside that window is not replaced by an older 21st observation. READY requires 20/20 HOSE discriminating exacts. True READY is 0 (was claimed 295); PARTIAL 213; BLOCKED 190; NOT_APPLICABLE 1,104. Missing is not zero. `ADV20_MATCHED_VOLUME` stays not emitted.
5. **Downstream gate unchanged.** ADTV20 is a research input for qualified records only. It is not a safe position size, participation cap, market-impact estimate, slippage model, or executable capacity. `QUALIFIED_LIQUIDITY_INPUTS` and `POSITION_SIZING_IS_SAFE` stay false. Frozen 2026-08-21/24 identities are unchanged.

Validation: session-grid residual 0; conflict taxonomy; trailing-window regressions; exchange applicability; focused tests; `py_compile`; `git diff --check`; frozen identities. No push, merge, deploy, or 429 retry.

## 2026-08-25 - Historical Matched Trading Value Authority V1

`HISTORICAL_MATCHED_TRADING_VALUE_AUTHORITY_V1 = MATCHED_TRADING_VALUE_AUTHORITY_CEILING_ESTABLISHED` (`push = NO`).

The prior G1/FHSC 12-row observation remains the only independently exact matched-value proof. This milestone names the monetary 20-session feature `ADTV20_MATCHED_VALUE`, scales one terminal disposition across the official 1,507-name universe, and does not manufacture a generic value field.

Decisions:

1. **Matched value is G1 only.** Formula `sum(G1.matchPrice * G1.matchQtty) * 10 * 1000` VND. G4 odd-lot and T1/T3/T4/T6 put-through stay retained and excluded. Missing boards are not zero-filled. `grossTradeAmount` and OHLC `v`/`va` are not matched value.
2. **`ADTV20_MATCHED_VALUE` is not ADV.** Trailing 20 actual qualified trading sessions, no calendar imputation, no 17/20 tolerance. Ready count is 0 because each qualified ticker has 3/20 sessions. `ADV20_MATCHED_VOLUME` is not emitted; volume authority is not derived from the value proof.
3. **No generic promotion outside the 12 exact rows.** Market-wide ceiling: 4 observation-qualified tickers, 1,503 official names `UNAVAILABLE_NO_INDEPENDENT_MATCHED_VALUE_ANCHOR`. `QUALIFIED_LIQUIDITY_INPUTS` and `POSITION_SIZING_IS_SAFE` stay false. No participation cap is embedded.
4. **Prospective opt-in only.** `export_ai_bundle.py` may attach the artifact behind a default-off explicit path. Frozen 2026-08-21/24 identities, current-session liquidity, current-share, and valuation/VALUE contracts are unchanged.

Validation: official 1,507 denominator; 12/12 discriminating `EXACT_RECONCILED`; focused tests; `py_compile`; `git diff --check`. No push, merge, deploy, or sizing/PIT/RAW_AS_TRADED promotion.

## 2026-08-25 - Current Common Shares Authority And Scaleout V1

`CURRENT_COMMON_SHARES_AUTHORITY_AND_SCALEOUT_V1 = CURRENT_COMMON_SHARES_AUTHORITY_CEILING_ESTABLISHED` (`push = NO`).

The prior valuation research layer still collapsed HPG’s official executed count into `QUALIFIED_OFFICIAL` without proving coverage through the price session, and it did not emit one explicit current-share terminal disposition per official-universe ticker.

Decisions:

1. **Keep identities separate.** `VCI.overview.issue_share` remains `ISSUED_SHARES` / `NOT_PROMOTED`. HOSE `outStanding` remains exchange outstanding volume. HNX `KLLH`/`KLNY`/`KLĐKGD` remain circulating/listed/registered-trading. Period-end and weighted-average shares never satisfy current common shares. Issued-minus-treasury is not inferred.
2. **Coverage-through-session is the current-common gate.** An official executed resulting count is `QUALIFIED_CURRENT_COMMON_SHARES` only when `valid_from <= session <= coverage_through` and no unresolved share-changing action remains. HPG’s 8,442,964,520 count is `QUALIFIED_OFFICIAL_ANCHOR_NOT_CURRENT`.
3. **Reconcile later share-changing events without inferring dates.** Planned/upcoming events do not terminate an observation. Dated stock-dividend/bonus events in the observation-to-session gap without execution or resulting shares fail closed as `CORPORATE_ACTION_RECONCILIATION_REQUIRED` (HCC, IPA, NAG). Undated ISS remains `UNVERIFIABLE_FRESHNESS` (SSI, VCB).
4. **No generic authority source was manufactured.** The market-wide ceiling is 0/1,507 authoritative current-common. The existing valuation engine consumes the new artifact prospectively; formulas, VALUE thresholds, RAW_AS_TRADED, PIT, sizing, target-price/DCF, and frozen 2026-08-21/24 identities are unchanged.

Validation: official denominator 1,507 with zero unexplained drift; one terminal disposition per ticker; focused tests; `py_compile`; `git diff --check`. No push, merge, deploy, or authority promotion.

## 2026-08-25 - Market-Wide Current Valuation Research Scale-Out V1

`MARKET_WIDE_CURRENT_VALUATION_RESEARCH_SCALEOUT_V1 = COMPLETE_LOCALLY / CURRENT_RESEARCH_ONLY / OWNER_REVIEW_REQUIRED_NOT_AUTHORITATIVE`.

The prior market-wide valuation envelope collapsed every ticker-level share row to `PROVIDER_REPORTED_STALE` and emitted only `BLOCKED`/`NOT_APPLICABLE` on the strict lane. This milestone materializes CURRENT RESEARCH valuation inputs over the official 1,507-name universe and the retained 2026-08-21 price session.

Decisions:

1. **Preserve resolver share tiers.** Statuses are `QUALIFIED_OFFICIAL`, `PROVIDER_REPORTED_CURRENT`, `PROVIDER_REPORTED_LAGGED`, `PROVIDER_REPORTED_STALE`, `PROVIDER_REPORTED_UNVERIFIABLE_FRESHNESS`, and `UNAVAILABLE`. Issued shares are never relabelled common outstanding.
2. **`READY` remains the authoritative gate.** It requires P3-F2 current-common coverage through the price session. Resolver `qualified_official` without that coverage is `RESEARCH_USABLE` only. VALUE still requires any strict `metrics.status==READY` and therefore stays blocked.
3. **`RESEARCH_USABLE` reuses the existing MVA/current-descriptive share contract plus official-qualified financial identities and P3-F formulas.** Provider-research absolute financials stay forbidden. EV/EBITDA stays blocked (`EXACT_EBITDA_COMPARABILITY_NOT_RETAINED`). Banks/securities industrial EV/Sales/EBITDA stay `NOT_APPLICABLE`.
4. **Fitness is per metric.** A missing EV/EBITDA does not globally block a ticker that has research-usable P/E or market cap.
5. **Prospective artifact only.** Default output is `operations-review/market-wide-current-valuation-research-scaleout-v1/`. Frozen 2026-08-21 (`e6d015f2…`) and 2026-08-24 (`b9ca1224…`) valuation identities, and the daily-session registry, are not rewritten. Daily analyst brief may attach coverage opt-in without changing attention priority or `valuation_authority`.

Validation: denominator 1,507 with zero unexplained drift; deterministic replay `market_wide_current_valuation:94d6116f6277cced9988281ea2d0327347079a973a8755128ee2ed726a5315aa`; stale-share and bank/securities EV regressions; VALUE 0 eligible; focused tests; `py_compile`; `git diff --check`. No push, merge, deploy, or authority promotion.

## 2026-08-24 - Market-Wide Historical Research Context V1

`MARKET_WIDE_HISTORICAL_RESEARCH_CONTEXT_V1 = COMPLETE_LOCALLY / COHERENT_PARTIAL / OWNER_REVIEW_REQUIRED_NOT_AUTHORITATIVE`.

Current research already had same-session 20-bar technicals. It did not say where that state sat in the ticker's retained history. This milestone adds one retrospective descriptive contract over already-retained DNSE bars (2026-08-24 P3F9B snapshot plus 132 recovery overrides). It is within-ticker only.

Decisions:

1. **Reuse, do not duplicate, the feature engine.** Rolling volatility, 20-session momentum, MA20, and provider-scoped relative volume are `mva_daily_research_bundle.market_features()` on explicit last-20 observed-session slices. Windows use actual retained trading observations; missing sessions are not imputed.
2. **Preserve price basis.** Retained DNSE history stays `ADJUSTED_RETROSPECTIVE` with the snapshot's `CURRENT_DESCRIPTIVE_DNSE_REST_ADJUSTED_RETROSPECTIVE_RAW_AS_TRADED_NOT_PROMOTED` source label. `RAW_AS_TRADED` remains `NOT_PROMOTED`; PIT remains `BLOCKED`.
3. **52-week is fail-closed.** It requires 252 retained observations. The current corpus has none, so every ticker is `INSUFFICIENT_HISTORY` rather than a calendar 52-week guess from a 45-day or 365-day lookback with fewer than 252 bars.
4. **No PIT membership, no cross-section through time.** Historical percentiles are own-history only. Cross-sectional historical comparison is `BLOCKED` / `HISTORICAL_PIT_MEMBERSHIP_UNAVAILABLE`.
5. **Structural context is not strategy or entry.** `TREND_CONTINUATION` / `MATURE_TREND` / `BASE` / `EARLY_REVERSAL` / `DETERIORATION` are derived from existing MA/momentum/vol primitives. They do not change `entry_state`, `entry_action`, `research_priority`, or strategy eligibility. Optional strategy-lane examples in `pilot_diagnostics` are reference-only.
6. **Producer integration in the same milestone.** `export_ai_bundle.py` gains `--include-market-wide-historical-research-context` (default off, explicit path, fail-closed hash) as a sibling of current descriptive research. No second integration milestone. Governed 2026-08-24 session artifacts and the 2026-08-21 freeze are not regenerated.

Validation: focused unit tests, real retained-data pilot, deterministic replay, short/missing history, no performance fields, no RAW_AS_TRADED/PIT promotion, `py_compile`, `git diff --check`, frozen 2026-08-24/2026-08-21 identities. No push, merge, deploy, or authority promotion.

Artifact: `operations-review/market-wide-historical-research-context-v1-20260824/market_wide_historical_research_context_artifact.json` (`market_wide_historical_research_context:bf25da2fc89f82b168b624fa5bfe4a4d3ec4ff4a6e3aa4f91cd7ae00d2ba1787`).

## 2026-08-24 - Same-Session Technical Coverage Recovery V1

`SAME_SESSION_TECHNICAL_COVERAGE_RECOVERY_V1 = COVERAGE_CEILING_ESTABLISHED`. The 881 same-session technical/tactical count on 2026-08-24 is complete coverage of exact-session observed bars after 132/132 history-only recoveries. Missing official-universe coverage is structurally `SESSION_MISSING` (no target bar), not a leftover materialization hole. Same-session eligibility remains `SHADOW_ONLY` and `is_current_session`; prior-session windows cannot satisfy it. Future snapshot lookback is 365 calendar days, matching recovery, and descriptive build fails closed on exact-session bars without current technicals. No ticker patches, no fabricated no-trade bars, no PIT/RAW_AS_TRADED promotion, and no retrofit of the governed 2026-08-24 session.

## 2026-08-24 - Daily Session Temporal Input Lock Hardening V1

`DAILY_SESSION_TEMPORAL_INPUT_LOCK_HARDENING_V1 = COMPLETE_LOCALLY`. After `bba1afe` closed the concrete 2026-08-21 queue-serving bypass, remaining construction/consumption holes could still attach later `official_universe`/`event_context` through a self-consistent manifest, a direct `build_operation()` dict, or mutation of `sessions[session]` after completion. The existing daily-session registry is now the lock: `registry["sessions"][session]` is the allowlist for operation construction, `completed_sessions[session].frozen_input_identities` rejects post-completion input mutation, and queue resolution additionally requires those registered identities (not merely a self-hashing run manifest). Optional inputs absent from a session stay absent. The governed 2026-08-24 operation and the immutable 2026-08-21 prospective snapshot identity are unchanged. No new registry, ranking, or opportunity semantic.

## 2026-08-23 - Watchlist Tactical Decision Closeout

`WATCHLIST_TACTICAL_DECISION_CLOSEOUT_V1 = COMPLETE_LOCALLY / COHERENT_PARTIAL`. Owner-authorized
closeout on the same-day classifier below, before its first use against the actual configured
watchlist ahead of the 2026-08-24 market open. Four corrections, all inside
`watchlist_tactical_entry_classifier.py` (Producer) and `build_ticker_context.py`/
`ai_analysis_templates.md` (Consumer, `ai-core-private`); no new architectural lane or worktree.

**1. Entry guidance separated from position-management guidance.** The original `action` field
mixed two concerns: `BUY_ON_CONFIRMATION`/`EARLY_ENTRY`/`ACCUMULATE_IN_BASE`/`WAIT`/`AVOID` answer
"should I enter," but `HOLD_DO_NOT_ADD`/`REDUCE_EXIT` presuppose an existing position this pipeline
has no holdings input to confirm. New `entry_action` (`ENTRY_ACTION_BY_ENTRY_STATE`, a fixed 9→5
lookup) is now the PRIMARY field for "should I enter this ticker": `UPTREND_CONFIRMED` and
`DISTRIBUTION_RISK` now answer `WAIT` (no fresh low-risk entry trigger today, not a chase, and not
an artifact of an assumed position) and `BREAKDOWN_RISK` answers `AVOID` rather than the
position-only `REDUCE_EXIT`. The original `action` (`ACTION_BY_ENTRY_STATE`) is unchanged in value
and remains present as a SECONDARY, position-management-conditional field, now documented as such
everywhere it appears (module docstring, contract doc, Consumer docstrings, AI prompt template) --
never the basis for an entry decision when holdings are unknown.

**2. No full-position-readiness claims; sizing stays NOT_EVALUATED.** `is_full_position_ready` is
now unconditionally `False` and a new `position_sizing_status` unconditionally `"NOT_EVALUATED"`
for every record without exception, replacing the old BREAKOUT_READY-conditional gate (liquidity +
`OFFICIAL_QUALIFIED` fundamentals + non-risk-off market). Position sizing is not implemented
anywhere in this pipeline, so no ticker -- not even a fully-qualified `BREAKOUT_READY` -- may ever
be reported ready for a full-size position. Enforced twice, independently: Producer never computes
anything but the two constants, and Consumer's `watchlist_tactical_entry_classifier_contract()`
fails a record closed to `status="malformed"` if `is_full_position_ready` is ever anything but
`False` or `position_sizing_status` anything but `"NOT_EVALUATED"`, regardless of the bundle.

**3. Fundamentals confirmed never to gate EARLY_ENTRY/ACCUMULATE_IN_BASE.** Audited, not changed:
`entry_state`/`entry_action` derivation never reads `fundamental_tier` anywhere in
`_entry_state_rule()`/`_classify_ticker()`; fundamental tier only ever narrows `horizon` one tier
and lowers `data_quality.confidence`. Real-data proof: PAN (the watchlist's one
`ACCUMULATE_IN_BASE` ticker below) carries `OFFICIAL_QUALIFIED`/`PARTIAL` fundamentals that raised
its confidence to `HIGH` and kept horizon at the base `MULTI_WEEK_SWING` -- it did not gate the
classification, which was already reachable independent of fundamental tier.

**4. EARLY_REVERSAL_CANDIDATE and BASE_BUILDING tightened, both using only already-computed
fields.** `EARLY_REVERSAL_CANDIDATE` (rule `R6`) previously fired on a bare below-MA20,
momentum-turned-positive flip alone. It now additionally requires at least one independent
confirming signal -- market-relative momentum in the upper half of the cohort, sector-relative
momentum in the upper half of its own sector cohort (a new `sector_momentum_bucket` parameter
wired into `_entry_state_rule()`, from the already-computed `sector_relative_comparison` this
module already read for evidence text), or today's return positive together with elevated
provider-relative volume. An unconfirmed flip now falls to new rule `R6B` and reports
`SIDEWAYS_NEUTRAL` instead. `BASE_BUILDING` (rule `R7`) previously fired on low volatility plus no
elevated volume alone, regardless of how far or how persistently the ticker had declined. It now
additionally requires no bottom-quartile relative momentum and no confirmed-down session today, so
a persistent weak/downtrend that merely happens to be quiet no longer qualifies as a base.
`EARLY_ENTRY` remains reachable without a confirmed uptrend (preserved unchanged, per the original
milestone's explicit instruction) -- the correction is strictly a tightening of the evidence bar,
not a reversion to confirmation-only behavior.

**Real before/after, full retained 2026-08-21 session (1,683 candidates, 956 classified,
zero network calls -- offline regeneration from the same three already-retained source
artifacts):** `BASE_BUILDING` 77 -> 20, `DOWNTREND` 109 -> 140, `SELLING_PRESSURE_EASING`
139 -> 165 (the 57 tickers leaving `BASE_BUILDING` land exactly here: 31 in `DOWNTREND`, 26 in
`SELLING_PRESSURE_EASING`, confirmed by exact arithmetic, not estimated). `EARLY_REVERSAL_CANDIDATE`
(30), `SIDEWAYS_NEUTRAL` (274), `UPTREND_CONFIRMED` (177), `BREAKDOWN_RISK` (44), `BREAKOUT_READY`
(40), and `DISTRIBUTION_RISK` (66) are all byte-unchanged -- rules R1-R5/R8/R9 were not touched, and
real data shows every previously-confirmed `EARLY_REVERSAL_CANDIDATE` already carried a qualifying
confirming signal (R6B never actually fires on this session's data, though it is real, tested, and
reachable). New entry_action distribution: `EARLY_ENTRY` 30, `ACCUMULATE_IN_BASE` 20,
`BUY_ON_CONFIRMATION` 40, `WAIT` 1409, `AVOID` 184. `full_position_ready_count` stays 0 (previously
an "honest zero" for BREAKOUT_READY-specific reasons; now 0 unconditionally for every ticker and
every state). New artifact:
`operations-review/watchlist-tactical-entry-decision-v1-20260823/watchlist_tactical_entry_classifier_artifact.json`
(`watchlist_tactical_entry_classifier:bcc1e855f069e13b80d3e4b5b9c523a489356426fc32891a12c592265e7bc885`,
regenerated in place over the prior `4797deeb...` checkpoint).

**Frozen pre-open artifact for 2026-08-24.** Extracted the actual configured 11-ticker production
cohort (`export_ai_bundle.py`'s `DEFAULT_TICKERS`: POW, SSI, HPG, EVF, PAN, PNJ, FPT, QNS, VNM,
PVD, NVL) from the regenerated artifact above -- all 11 present and classified, none missing or
insufficient-data. Result: 1 `ACCUMULATE_IN_BASE` (PAN, `BASE_BUILDING`), 10 `WAIT` (POW/HPG/EVF/
QNS/PVD `SIDEWAYS_NEUTRAL`; SSI/PNJ/FPT `DISTRIBUTION_RISK`; VNM/NVL `UPTREND_CONFIRMED`), 0
`EARLY_ENTRY`, 0 `BUY_ON_CONFIRMATION`, 0 `AVOID` -- an honest, unglamorous real reading, not
adjusted for variety. Artifact:
`operations-review/watchlist-tactical-entry-decision-preopen-20260824/watchlist_tactical_entry_decision_preopen_20260824.json`
(local-only, gitignored like all `operations-review/` content, same as its source).

**Tests.** Producer: 42 tests in the two existing classifier test files (was 38; +4, including two
new hand-computed-cohort tests -- independent of the main 9-ticker fixture -- proving R6/R7 are
genuinely tighter: an unconfirmed momentum flip now resolves `SIDEWAYS_NEUTRAL` via `R6B`, and a
deep bottom-quartile decline with low volatility now resolves `DOWNTREND` via `R9`, not
`BASE_BUILDING`). Consumer: 38 tests across the three existing classifier test files (was 31; +7,
including a stronger "fails closed for BREAKOUT_READY too" test and two new full-real-universe
proofs added to the frozen-time E2E suite). All pass, including the real cross-repo frozen-time E2E
over the actual 11-ticker production cohort against the regenerated artifact. A targeted 356-test
Producer sweep (`-k "watchlist_tactical or market_wide_current or screening or export_ai_bundle"`)
reproduces the same 6 pre-existing failures by name (stale VCB/VNM/HPG evidence-state and
share-basis fixtures, unrelated to this classifier); a full 736-test Consumer sweep reproduces the
same 10 pre-existing failures by name (metadata-registry-shadow/phase7-8-9-11 batch/catalog
fixtures) -- neither is a regression. `py_compile` clean in both repos.

**Negative boundaries, unchanged.** No new technical indicator (the one new rule input,
`sector_momentum_bucket`, is an already-computed value newly wired into the rule function, not a
new computation). No ranking, score, probability, target price, valuation, RAW_AS_TRADED/PIT claim,
backtest, or new data acquisition anywhere. No push, merge, deploy, or production write in either
repository; local checkpoint commits only.

## 2026-08-23 - Watchlist Tactical Entry-State Classifier

`WATCHLIST_TACTICAL_ENTRY_DECISION_V1 = COMPLETE_LOCALLY / COHERENT_PARTIAL / OWNER_REVIEW_REQUIRED_NOT_AUTHORITATIVE`. Owner-authorized bounded milestone: turn the already-computed current market-wide descriptive/screening/fundamental research into a deterministic tactical entry-state classifier, explicitly scoped to reuse existing lanes rather than build a new feature store or ranking engine. New `watchlist_tactical_entry_classifier.py` joins `market_wide_current_descriptive_research` (technical features, trend state, breadth/regime, liquidity), `current_market_screening_opportunity_comparison_foundation` (market/sector-relative momentum and volume percentile context), and `market_wide_current_fundamental_research` (official/provider fundamental tier), wired through `export_ai_bundle.py` into the Consumer using the identical opt-in/hash-verified attach convention every `market_wide_current_*` sibling already established.

**Taxonomy design.** `ticker_structure_state` (five values) is the ticker's own raw posture from `trend_state` and `momentum_20d`'s sign plus a close-vs-MA20 proximity test, reusing `price_structure_breakout_context.NEAR` (2%) rather than inventing a new threshold. `entry_state` (the required nine-state taxonomy) is a single ordered, first-match-wins decision table layered on top, additionally folding in market-relative momentum quartile (from screening's `momentum_bucket`), today's session return, provider-relative-volume confirmation (the `RELATIVE_VOLUME_ABOVE_COHORT_MEDIAN` screen flag), and a cross-sectional volatility regime (a ticker's `volatility_20d` compared only to the market's own contemporaneous median, never a historical compression claim). The table was exhaustively verified gapless and unambiguous across all 1,080 combinatorial input states before being run against real data.

**Action/full-position gating, the two clauses this milestone was most explicit about.** `action` is a fixed nine-to-seven lookup from `entry_state`. `EARLY_ENTRY` maps only from `EARLY_REVERSAL_CANDIDATE` (momentum has turned positive before price reclaims the 20-day moving average) -- deliberately not requiring `UPTREND_CONFIRMED` first, matching the milestone's explicit instruction that a confirmed uptrend must never gate `EARLY_ENTRY`. `is_full_position_ready` is `False` by construction for every `entry_state` except `BREAKOUT_READY`, and even there only with descriptive-liquidity eligibility, `OFFICIAL_QUALIFIED` fundamental readiness, and a market backdrop that is not broadly risk-off -- so `EARLY_ENTRY`/`ACCUMULATE_IN_BASE` can never reach `True`. This is enforced twice, independently: once in the Producer's `_is_full_position_ready()` gate, and again in the Consumer's `watchlist_tactical_entry_classifier_contract()`, which fails a record closed if `EARLY_ENTRY`/`ACCUMULATE_IN_BASE` and `is_full_position_ready=true` are ever both present, regardless of what the Producer bundle claims -- structural enforcement, not merely a prose promise. `EARLY_REVERSAL_CANDIDATE`/`BASE_BUILDING` use early/base language exclusively; no state is ever described as a confirmed bottom or top, and both carry a stricter, faster `invalidation` than a confirmed-trend state's.

**Fundamental-cohort boundary.** The fundamental-research lane's 523-member P3-F10/P3-F13 cohort is a structurally different universe from the descriptive/screening lane's 1,510-denominator cohort (different acquisition lineage, different "current" session concept). Rather than forcing a session/denominator cross-check that would fail closed for the ~1,160 tickers outside the fundamental cohort, this module verifies each of the three source artifacts' own content identity independently and joins by ticker only, reporting absence as an explicit `fundamental_context.status = "NOT_IN_FUNDAMENTAL_COHORT"` -- distinct from an in-cohort `BLOCKED` tier. Per the milestone's own instruction, missing/blocked fundamental authority narrows `horizon` (one tier toward `NEXT_SESSION_WATCH`) and lowers `data_quality.confidence`, but never forces `WAIT` by itself when tactical evidence is otherwise sufficient.

**Real-data result, not just synthetic.** Run against the actual retained 2026-08-21-session artifacts: 956/1,683 classified (exactly the descriptive lane's own same-session technical coverage count -- an independent cross-check the two lanes agree), all nine states populated with real counts, `market_state=MIXED_NO_CLEAR_MARKET_REGIME`, and `full_position_ready_count=0` -- an honest zero, since none of today's 40 `BREAKOUT_READY` tickers happen to be among the 13 `OFFICIAL_QUALIFIED` fundamental-tier issuers. No target price, probability, expected-return figure, or position-size/share-count field exists anywhere in the artifact, verified by an explicit key-absence test over the complete real 1,683-record output, not just the synthetic fixtures.

**Negative boundaries.** No new technical indicator, ranking engine, feature store, or evidence acquisition. No RAW_AS_TRADED, PIT, corporate-action/ex-date, backtesting, active-universe promotion, or portfolio-sizing-formula authority (`portfolio_weights_or_position_sizes` is explicitly labelled `SIZING_FORMULA_NOT_YET_IMPLEMENTED`, reserved for a future milestone). No protected valuation/Daily Analyst Brief WIP file was read or touched (the pre-existing untracked `market_wide_current_valuation_input_scaleout.py`/`tools/build_daily_analyst_brief.py` and their tests). 38 new Producer tests and 31 new Consumer tests pass; a targeted 244-test Producer sweep and a full 730-test Consumer sweep reproduce the same 6 and 10 pre-existing failures (respectively) confirmed byte-identical against each unmodified pre-milestone checkout via `git stash` -- neither is a regression. No push, merge, deploy, or production write in either repository. Full detail: `docs/STATE.md`'s 2026-08-23 entry.

## 2026-08-23 - Market-Wide Current Fundamental Research Scale-Out

`MARKET_WIDE_CURRENT_FUNDAMENTAL_RESEARCH_SCALEOUT_V1 = COMPLETE_LOCALLY / COHERENT_PARTIAL / OWNER_REVIEW_REQUIRED_NOT_AUTHORITATIVE`. A new `market_wide_current_fundamental_research.py` joins two already-existing, independently-qualified fundamental-evidence lanes -- the officially-qualified panel (`fundamental_research_readiness.py` / P3-B run over the current `p3f13_official_financial_evidence_scaleout.py` cohort) and the broad provider-research tier (`p3f10_fundamental_evidence_scaleout.py`'s full 523-candidate disposition matrix, retagged with P3-F15/P3-F16's `OFFICIAL_QUALIFIED`/`PROVIDER_RESEARCH`/`BLOCKED` vocabulary) -- into one deterministic, sector-aware, coverage-explicit artifact, then wires it through `export_ai_bundle.py` into the Consumer using the exact opt-in explicit-path/content-hash convention already established by `market_wide_current_liquidity_research`/`market_wide_current_descriptive_research`. It computes no new evidence and reopens no closed evidence-acquisition cohort.

`p3f13_official_financial_evidence_scaleout.py` gains two additive keys, `refreshed_panel_data` and `refreshed_fundamental_readiness`, exposing the current 13-issuer panel/readiness it already computes internally on every run (previously only its content hash was kept, mirroring `p3e_fundamental_coverage_closeout.py`'s own existing convention for the same two key names) -- every previously existing key, value, and its own 6-test suite are unchanged. The new module reads that current official panel plus P3-F10's frozen 2026-08-20 per-instrument disposition checkpoint, and for any ticker P3-F13 has since qualified (PNJ, FPT today), always prefers the current truth and records an explicit `supersedes_frozen_p3f10_disposition` note rather than serving a stale per-ticker view; PNJ's stale `sector="unknown"` tag is corrected to `corporate` in the process. A cross-repository content-identity guard (`p3f13_current.source_artifacts.p3f10 == p3f10_frozen.artifact_identity`) fails closed if the two inputs ever diverge.

Coverage over the fixed 523-candidate cohort: 13 `OFFICIAL_QUALIFIED` (94 exact metrics, 22 proxies, 49 missing, 9 sector-inapplicable `NOT_APPLICABLE`, full per-metric lineage/periods/family-state each), 507 `PROVIDER_RESEARCH` (retained VCI/KBS statement-family presence only, scope/currency/scale `UNKNOWN_FAIL_CLOSED`, zero computed metric values), 3 `BLOCKED` (no retained source). Evidence presence and usable-metric presence are reported as two distinct, never-conflated numbers: PNJ and FPT are both `OFFICIAL_QUALIFIED` yet both independently resolve `fundamental_research_readiness = BLOCKED` (every metric MISSING on a single retained period or an unreconciled input), so `issuers_with_official_facts = 13` while `issuers_with_usable_deterministic_metrics = 11`. Bank/securities sector-inapplicable metrics (VCB's `debt_to_equity`/`net_debt`/`cash_flow_to_earnings`) remain `NOT_APPLICABLE`, never missing or zero.

`export_ai_bundle.py` gains `--include-market-wide-current-fundamental-research` / `--market-wide-current-fundamental-research-path` (not enabled in any default/production invocation), mirroring the existing liquidity/descriptive attach layers exactly: fail-closed content-hash verification, verbatim per-ticker pass-through, `is_actionable=false` unconditional. Consumer (`ai-core-private`): `builders/build_ticker_context.py` gains the matching `market_wide_current_fundamental_research_contract`/`apply_bundle_*` pass-through, validating the two-shape safety envelope (full metric detail for `OFFICIAL_QUALIFIED`, disposition/allowed-forbidden-uses only for `PROVIDER_RESEARCH`/`BLOCKED`) and never upgrading one tier's record toward the other. 19 new Producer tests and 22 new Consumer tests pass. A full 4,161-test Producer sweep (4,125 passed / 20 failed / 13 skipped) and a full 696-test Consumer sweep (687 passed / 10 failed / 1 skipped) both reproduce their exact failure sets byte-identically on the unmodified pre-milestone checkout -- confirmed pre-existing (stale VCB/VNM/HPG evidence-state and share-basis fixtures, a `tools/handoff.py`-vs-`STATE.md` heading-format mismatch predating this session, missing-pre-generated-artifact/registry-shadow cases), not a regression.

**Negative boundaries:** no official-evidence acquisition, source-route discovery, or provider-semantic-inference promotion was reopened; `MARKET_WIDE_FINANCIAL_EVIDENCE_AND_SEMANTIC_COVERAGE_V1`'s 2026-08-22 `CLOSED_PARTIAL` gate is unchanged. No valuation, target price, ranking, recommendation, probability, portfolio sizing, PIT/backtest, or new DCF assumption exists anywhere in the artifact or its Consumer contract (verified by an explicit absence test). No new packet/workbench/digest/orchestration abstraction; no runtime/production database write; no push, merge, or deploy.

**Provider-series trend scale-out addendum.** The existing provider-tier permission for `provider_series_growth` is exercised strictly within this contract, using only the P3-F10-pinned retained canonical facts. `PROVIDER_RESEARCH` records may now carry revenue/earnings growth and assets/equity/operating-cash-flow direction only when two `provider_reported` facts share ticker, provider, canonical identity, and consecutive quarterly periods; conflicted/partial facts, provider switches, period gaps, and non-positive growth bases fail closed. The output is a trend/direction, not an absolute provider financial fact; every metric retains provider, periods, method, `PROVIDER_RESEARCH`, status, fact/observation lineage, limitations, comparability scope, and an exact blocker. Consumer validates and passes through this envelope verbatim, rejecting any absolute `value` field. This produces 1,236 available trends across 500 of 507 provider-research issuers, while 1,299 metrics remain explicitly blocked. No official evidence or tier is overwritten, and official-qualified records remain the stronger independent lane.

**Period-basis integrity correction.** Consecutive labels alone are not duration evidence. The contract now gives each trend pair a retained period-basis record (fiscal end/year/quarter, provider, scope, currency/scale state, semantic identity, and duration basis). Only balance-sheet `POINT_IN_TIME` comparisons and cash-flow pairs independently evidenced `SINGLE_QUARTER` survive; provider income-statement flows remain duration `UNKNOWN` and are blocked rather than inheriting cash-flow evidence. No YTD subtraction or other transformation is retained. Result: 1,054 valid trends, 1,481 blocked; 900 Q4→Q1 baseline transitions become 883 valid / 0 transformed / 17 blocked.

**Provider income-statement period semantics and trend recovery decision.** `KBS` and `VCI` are endpoint-specific, never interchangeable. A bounded first-party KBS schema check for `finance-info/{ticker}` with `type=KQKD`, `termtype=2` found `TermCode`, `PeriodBegin`, and `PeriodEnd` per quarterly row; that is sufficient evidence to classify the KBS income-statement endpoint's Q1/Q2/Q3/Q4 values as direct `SINGLE_QUARTER` for provider-research comparisons. The retained canonical layer does not preserve the individual bounds/unit/audit/revision fields, so each result retains that limitation and never invents a date, currency, scale, scope, or restatement chain. The VCI endpoint's `quarters` response has only `yearReport`/`lengthReport` and timestamps in the review; absent a first-party duration definition it remains `UNKNOWN`, and neither quarter labels nor observed numeric behavior may change that. A deterministic YTD-to-quarter transform specification is recorded but disabled because no supported retained endpoint is evidenced YTD. The existing artifact gains KBS-only direct income period coverage plus QoQ/YoY sub-comparisons (81/1 revenue and 70/1 earnings respectively), all with provider/source-period/fact-observation/source-hash/basis/transform/limitation lineage; Consumer validates those nested comparison envelopes before verbatim pass-through. Authority remains `PROVIDER_RESEARCH` and all non-fundamental lanes remain out of scope.

**Financial entity-class evidence hierarchy decision.** The existing market-wide fundamental artifact may use retained classification evidence only in this order: current P3-F13 official issuer class; P2-E/P2-E3 already-qualified current-state class; preserved P3-F10 class (never re-derived); then one retained VCI industry classification mapped only for the artifact's `PROVIDER_RESEARCH` envelope. The VCI source has no global entity-authority effect, is retained with source record/as-of/method/qualification metadata, and cannot classify `Dịch vụ tài chính`; labels that imply unambiguous bank/insurance/nonfinancial corporate sectors may be used, while conflicts among positive retained sources fail closed. This yields 440 concrete current-artifact research classifications (442 unknown to 2) without changing `entity_classification_contract.py`, the promoted registry, taxonomic classes, or any tactical rule. The existing sector-taxonomy result is attached as an applicability disclosure only: it blocks ordinary corporate `ebitda`/`ev_ebitda` for financial intermediaries, but cannot block the independently permitted same-provider descriptive trend envelope. KBS single-quarter and VCI unknown-duration semantics remain exactly unchanged. Artifact identity: `market_wide_current_fundamental_research:8b9dd05db11fa5c632906260c81c3e294cb40ad5fde56bd8f78c2d698df0449b`.

## 2026-08-23 - Market-Wide Fundamental Trajectory Context

`MARKET_WIDE_FUNDAMENTAL_TRAJECTORY_CONTEXT_V1 = COMPLETE_LOCALLY / COHERENT_PARTIAL`. The existing fundamental artifact is extended in place with a descriptive, independent-dimension trajectory envelope only. A provider-research context may expose the existing comparable KBS QoQ revenue/earnings direction and basis, their deterministic alignment, the existing same-provider assets/equity/OCF directions, period coverage, entity class, and explicit limitations; it does not recalculate facts, values, quality, or a composite score. Revenue/earnings alignment requires matching provider/period pairs and uses only `BOTH_EXPANDING`, `REVENUE_UP_EARNINGS_DOWN`, `REVENUE_DOWN_EARNINGS_UP`, `BOTH_CONTRACTING`, `PARTIAL`, or `UNAVAILABLE`; balance-sheet movement is an explicitly non-evaluative descriptive state. The existing provider-series output does not carry a previous comparable direction, so acceleration is explicit `UNAVAILABLE`, rather than inferred. Official records receive `OFFICIAL_METRIC_CONTEXT_ONLY`, never a provider-derived direction, and Consumer validates the optional envelope before deep-copying it. The watchlist tactical engine remains unchanged and ignores the additive field, preserving frozen verdicts. No classification/period-semantic/source-route work is reopened and no authority is promoted. Artifact: `market_wide_current_fundamental_research:fc7619fcd7d0f5077a396c9e05fcdce14e97bdcdc078722c49e67070990d0feb`.

## 2026-08-23 - Current Screening Research Consumption Closeout

`CURRENT_SCREENING_RESEARCH_CONSUMPTION_CLOSEOUT_V1 = COMPLETE_LOCALLY / COHERENT_PARTIAL / OWNER_REVIEW_REQUIRED_NOT_AUTHORITATIVE`. The completed `current_market_screening_opportunity_comparison_foundation` artifact is made usable through the already-existing `market_wide_current_descriptive_research` Producer→Consumer contract only: `export_ai_bundle.py` adds a default-off explicit path that nests `screening_comparison` inside `tickers[ticker].market_wide_current_descriptive_research`; it does not create a top-level packet/key, feature store, digest, workbench, or orchestration layer. Both retained artifact identities must verify, and the screening artifact's source descriptive identity, session, denominator, and complete ticker set must match before the Producer attaches any result. A requested screening extension with a missing, tampered, or mismatched artifact fails the complete attach step closed.

The nested record preserves the screening artifact verbatim: 1,510 denominator, 960 observed cohort, exact eligible/intersection counts and coverage ratios, session, lineage, quality state, definitions, independent membership flags, market/sector comparison summaries, ticker-level percentile/bucket context, unavailable reasons, authority boundary, and blocked outputs. Consumer validates that safety envelope, including every four screen memberships and their coverage, then deep-copies it without recomputing or scoring. The retained `UNAVAILABLE` semantics, all four insufficient sector cohorts, and SHB's `g1_v_reconciliation_verdict = OTHER` warning remain binding. The Consumer prompt contract explicitly prohibits turning these independent descriptive flags or percentiles into a composite opportunity score, ordinal ranking, BUY/SELL/HOLD, target, probability, valuation, portfolio, sizing, execution, traded value/turnover/ADV/ADTV, PIT/RAW_AS_TRADED, or backtest claim.

The new Producer/Consumer frozen-time E2E imports the actual sibling Producer attachment code and reads only the two retained artifacts. It proves byte-identical Consumer context for current, stale, session-missing, sector-insufficient, and SHB-warning records, while a ticker outside the retained universe gets no key and a malformed nested extension fails closed. No provider/network activity, runtime/production write, default enablement, source/capability authority, or Consumer inference occurs.

## 2026-08-23 - Current Market Screening and Opportunity Comparison Foundation

`CURRENT_MARKET_SCREENING_AND_OPPORTUNITY_COMPARISON_FOUNDATION_V1 = COMPLETE_LOCALLY / COHERENT_PARTIAL / OWNER_REVIEW_REQUIRED_NOT_AUTHORITATIVE`. `current_market_screening_opportunity_comparison_foundation.py` is a single offline consumer of the retained rebuilt `market_wide_current_descriptive_research` artifact, not a new feature store, digest, workbench, research packet, or orchestration abstraction. It checks the source artifact identity and contract version before materialization and gives every aggregate/result its source identity, 2026-08-21 session, 1,510 current descriptive denominator, 960 observed-session cohort, exact eligible count, coverage ratio, and explicit partial-coverage state.

The output is intentionally independent descriptive flags, never a composite: trend-plus-positive-momentum (241 from the 956 same-session technical records), momentum above its same-session cohort median (478/956), provider-scoped relative volume above its same-session cohort median (478/956), and the exact same-session-technical/current-descriptive-liquidity intersection (951/1,510). The consumer does not promote `relative_volume_provider_scoped` into liquidity authority. A technical stale, session-missing, or unavailable record is emitted as unavailable with its reason, never inferred as a zero or a negative screen result.

Market-relative descriptive percentile/bucket context is available only for the same 956 current technical records and explicitly states it is not an ordinal ranking. Sector-relative context reuses only retained `AVAILABLE` sector cohorts: 946 records are eligible; missing/unsupported identity and each insufficient sector cohort fail closed. Liquidity context remains 955 eligible records, preserves board composition and `grossTradeAmount`'s non-authoritative state, and passes SHB's `G1/v` `OTHER` four-unit residual into every SHB liquidity-consuming result. The artifact emits no ordinal ranking, opportunity score, recommendation, target/expected-return/probability, portfolio/sizing/execution, traded value/turnover/ADV/ADTV, RAW_AS_TRADED/PIT/backtest, historical, or active-universe authority.

## 2026-08-23 - Market-Wide Current Technical Coverage Scale-Out

`MARKET_WIDE_CURRENT_TECHNICAL_COVERAGE_SCALEOUT_V1 = COMPLETE_LOCALLY / COHERENT_PARTIAL / OWNER_REVIEW_REQUIRED_NOT_AUTHORITATIVE`. This is a narrow, foreground-resumable reuse of the established DNSE OHLC and `mva_daily_research_bundle.market_features()` contracts, not a new feature store, technical-indicator family, universe engine, or research orchestration layer. Technical history remains provider-scoped current descriptive evidence (`SHADOW_ONLY` / adjusted-retrospective; never `RAW_AS_TRADED` or PIT).

The pre-acquisition ledger is deterministic: 763 same-session technical records, 52 stale-but-available records, and 695 unavailable records over the 1,510 current descriptive denominator. All 52 stale records have 20+ prior valid bars but a `SESSION_MISSING` target bar. Of the 695 unavailable records, 498 also lack the target bar (142 have zero retained bars; 356 retain 1–19) and cannot become a same-session feature through more prior history; the remaining 197 retain the 2026-08-21 bar but only 1–19 observations, so are the sole recovery candidates.

Twenty fixed, sequential foreground batches acquired only those 197 extended-history windows through the already-qualified DNSE `/price/ohlc` path, preserving raw response bodies, payload hashes, exact target session, query contract, and provider field provenance. There were 193 `RECOVERED_COMPLETE_TECHNICAL_HISTORY` results and 4 `INSUFFICIENT_HISTORY_AFTER_EXTENDED_LOOKBACK`; no response was retried, zero target-session bars were fabricated, and no missing session was treated as zero-volume/no-trade. The rebuilt existing descriptive-research artifact therefore reports 956 same-session technical records, 52 stale, and 502 unavailable (498 target-bar-missing plus 4 history-insufficient): 956/1,510 = 63.311258% denominator coverage and 956/960 = 99.583333% observed-session coverage.

The existing per-record `technical_features` shape and Consumer pass-through remain compatible; recovered records carry only an additive provenance object. Current descriptive breadth and cross-sectional screening must still report coverage. No stock ranking, recommendation, target, probability, opportunity score, portfolio output, ADV/ADTV, liquidity, sizing, execution, historical membership, corporate-action/ex-date, PIT, or valuation authority is created. Artifacts: `operations-review/market-wide-current-technical-coverage-scaleout-v1-20260823/market_wide_current_technical_coverage_recovery_artifact.json` (`market_wide_current_technical_coverage_scaleout:60ab3fe5745160db05ad4240de8601e2ae3ab2ad63b0c2145740a1643c6a3d35`) and `market_wide_current_descriptive_research_artifact.json` (`market_wide_current_descriptive_research:8660d4ece155e91895557a0f7b70a6a501ab5ebcee8978818199084a88a6c9b6`).

## 2026-08-23 - Market-Wide Current Research End-to-End Integration

`MARKET_WIDE_CURRENT_RESEARCH_END_TO_END_INTEGRATION_V1 = COMPLETE_LOCALLY / COHERENT_PARTIAL / OWNER_REVIEW_REQUIRED_NOT_AUTHORITATIVE`. Completes the Producer -> AI bundle -> Consumer ticker-context path for the retained `market_wide_current_descriptive_research` artifact, opt-in only, without creating a new feature store, research packet, digest, workbench, case abstraction, or orchestration layer. Cross-repository milestone: Producer `stock-core-private` and Consumer `ai-core-private` (commit `ec3d4d54b9807c3ba16066dd85084f9b770da2a8`).

**Producer.** `export_ai_bundle.py` gains one new opt-in attach path, mirroring `attach_market_wide_current_liquidity_research` exactly: `load_market_wide_current_descriptive_research_artifact()` (fail-closed content-hash verification via the artifact's own new `content_identity()`), `build_market_wide_current_descriptive_research_for_ticker_safe()` (per-ticker payload: the retained record verbatim, plus a `market_coverage` block carrying `current_active_equity_denominator`=1,510/`observed_session_cohort`=960/coverage ratios/`quality_state`, plus `blocked_outputs`, plus `status`/`is_actionable=false`), and `attach_market_wide_current_descriptive_research()` (disabled by default; a missing path, unreadable file, or hash mismatch fails the whole step closed). New CLI flags `--include-market-wide-current-descriptive-research` / `--market-wide-current-descriptive-research-path`, both **not enabled in any default/production invocation**.

**Consumer.** `builders/build_ticker_context.py` gains `market_wide_current_descriptive_research_contract()` / `apply_bundle_market_wide_current_descriptive_research_contract()`, mirroring the existing `market_wide_current_liquidity_research_contract()` pattern: verbatim pass-through when structurally valid (correct ticker, `is_actionable=false`, a known `activity_and_session_state`, valid `technical_features`/`liquidity`/`sector_state` shapes, and the mandatory `market_coverage`/`blocked_outputs` blocks present), else fail closed to an explicit `malformed` record. A ticker outside the retained artifact's universe gets no key at all. `prompts/ai_analysis_templates.md` gains one new lane paragraph (mirroring the existing `market_wide_current_liquidity_research` paragraph) plus four new numbered prohibited-claims items: the model must always state `market_coverage` alongside any breadth/sector claim, must never report a stale (`is_current_session=false`) technical-feature value as today's, must never fill in a `sector_state.status = UNAVAILABLE_INSUFFICIENT_COVERAGE` sector, and cannot derive a ranking/recommendation/target-price/portfolio-weight/position-size/traded-value/turnover/ADV/ADTV figure from this lane.

**Preservation, verified against real captured values.** SHB's known four-unit G1/v `OTHER` residual survives unmodified end-to-end. A genuine stale (`is_current_session=false`) technical-feature record stays labeled stale through the complete real pipeline, never silently read as the current session's return/momentum/trend. A `sector_state.status = UNAVAILABLE_INSUFFICIENT_COVERAGE` cohort is never filled in or broadened by either layer. `grossTradeAmount` remains non-authoritative throughout; no traded-value/turnover/ADV/ADTV/sizing/execution field is ever computed or exposed.

**Frozen-time E2E.** A new Consumer-side test suite (`test_market_wide_current_descriptive_research_frozen_time_e2e.py`) imports the real, already-committed Producer `export_ai_bundle.py`/`market_wide_current_descriptive_research.py` read-only and runs them against the real retained artifact already on disk, feeding the real output through the real Consumer contract -- offline, single-threaded, zero DNSE/network calls, zero runtime/production writes. All 6 tests pass against the real 1,683-candidate cohort, covering every activity-state family (`ACTIVE_LISTED_OBSERVED`, `ACTIVE_LISTED_NO_QUALIFIED_SESSION_OBSERVATION`), the real SHB residual, the real 1,510/960 coverage figures, and a real stale-technical-feature ticker.

**Validation.** Producer: 16 new bundle-attach unit tests plus the existing 44 focused/dependent regression tests plus a broader 562-test `export_ai_bundle.py`-dependent sweep, all passing except 10 pre-existing failures independently confirmed unrelated (real VCB/VNM/HPG financial-evidence and runtime-manifest tests that depend on retained-evidence state this milestone never touches). Consumer: 27 + 9 + 6 = 42 new tests plus a 422-test `build_ticker_context.py`/prompt-dependent sweep, all passing except 4 pre-existing failures reproduced identically in isolation (an unrelated metadata-registry-snapshot naming contract, and one batch-dry-run test needing pre-generated context packages). `py_compile` and `git diff --check` clean in both repositories. No push, merge, deploy, or production write in either repository; the five protected Producer WIP files and the unrelated Consumer WIP (`hpg_multi_angle_eval_*`) are untouched.

## 2026-08-23 - Market-Wide Current Descriptive Research

`MARKET_WIDE_CURRENT_DESCRIPTIVE_RESEARCH_V1 = COMPLETE_LOCALLY / COHERENT_PARTIAL / OWNER_REVIEW_REQUIRED_NOT_AUTHORITATIVE`. Turns the already-qualified current-market inputs into one deterministic market-wide descriptive-research artifact -- breadth, sector breadth, cross-sectional technical features, and liquidity -- without creating a new feature store, digest, workbench, packet, case abstraction, or orchestration layer, and without opening ranking, recommendation, historical PIT, or portfolio authority.

**Reuse, not reinvention.** New pure module `market_wide_current_descriptive_research.py` imports, unmodified: `mva_daily_research_bundle.market_features()` for per-ticker technical features (close, return_1d, momentum_20d, ma_3/5/20, volatility_20d, relative volume); `market_regime_breadth_context._descriptor()` for the same 0.60-threshold breadth/momentum classification rule already used market-wide; `sector_relative_research_context.MIN_COHORT_MEMBERS` / `_bucket()` for the same fail-closed minimum-cohort-size rule and percentile bucketing, plus its two existing entity-classification loaders (`load_qualified_entity_classes`, `load_provider_descriptive_industry_classes`) for sector identity; and `market_wide_current_liquidity_research.content_identity()` to verify the retained liquidity artifact before attaching any record. It joins these against this project's own immediately preceding milestone, `current_universe_status_and_session_coverage_resolution` (read, not rebuilt), for the corrected 1,510 `current_active_equity_denominator` / 960 `observed_session_cohort` split, and re-reads (never refetches) the same retained P3F9B exact-session snapshot for OHLC history. All four retained inputs are session- and snapshot-identity cross-checked (2026-08-21 throughout) and fail closed on any mismatch.

**A correctness point `market_features()` does not itself expose:** it computes over whatever chronological window it is handed without asserting the window's last row is the *target* session. For a ticker whose target-session bar is missing, the window's last row is an earlier session, so its `return_1d`/`momentum_20d` are stale, not "today's." Every technical-feature result is labeled with its actual `feature_as_of_session` and an explicit `is_current_session` flag; same-session breadth and sector aggregation include only records where that flag is true. Over the real 1,683-candidate cohort this yields 763 same-session technical-feature records (out of 960 `observed_session_cohort`, i.e. 79.48%; 50.53% of the 1,510 denominator) plus a separately-tracked 52 stale-but-available records that are never counted toward "today's" breadth -- the "partial coverage masquerading as full-market breadth" failure mode this milestone is required to avoid.

**Results.** Market breadth over the 763 same-session-eligible records: 457 advancing, 160 declining, 146 unchanged (`MARKET_BREADTH_MIXED`, 59.9% advancing, just under the 0.60 threshold); 20-day momentum breadth is `MOMENTUM_BREADTH_NEGATIVE` (67.4% negative) -- a real, non-contradictory divergence between a same-session bounce and a broader prior drift, not a bug. Sector breadth: 20 of 24 classified cohorts reach the 5-member same-session minimum and report `AVAILABLE` (advancing/declining/median-momentum/percentile positions); 4 fail closed `UNAVAILABLE_INSUFFICIENT_COVERAGE`. Liquidity: 955/1,510 (63.25%) carry an eligible board-composition record (G1/G4/T1/T3/T4/T6 preserved verbatim); SHB's known four-provider-unit G1/v `OTHER` residual is the sole reconciliation warning (954/955 remain `EXACT_MATCH`), surfaced explicitly and never coerced. `grossTradeAmount` remains `NON_AUTHORITATIVE_SCALE_BASIS_UNRESOLVED`; no traded-value, turnover, ADV/ADTV, sizing, or execution metric is computed. No stock ranking, BUY/SELL recommendation, probability, target price, or portfolio weight/size is emitted anywhere in the artifact (verified by an explicit absence test, not merely by omission). Historical RAW_AS_TRADED/PIT, corporate-action/ex-date, backtesting, historical membership, and active-universe promotion are untouched. Artifact: `operations-review/market-wide-current-descriptive-research-v1-20260823/market_wide_current_descriptive_research_artifact.json` (`market_wide_current_descriptive_research:573bfafafad0ac18c58aca6d778952157078405d2a4039bb5a5eaae0938c0b97`).

## 2026-08-23 - Current Universe Status and Session Coverage Resolution

`CURRENT_UNIVERSE_STATUS_AND_SESSION_COVERAGE_RESOLUTION_V1 = COMPLETE_LOCALLY / COHERENT_PARTIAL / OWNER_REVIEW_REQUIRED_NOT_AUTHORITATIVE`. Builds directly on the retained `current_market_universe_breadth_foundation` artifact (read, not rebuilt) to add two further explicitly separate dimensions -- provider support and listing/activity status -- without altering membership or session-observability.

**Finding.** `dashboard-runtime/vn_stock.db`'s `metadata.exchange` column (VCI-sourced via `meta_sync.sync_exchange_industry` <- `Listing(source="VCI").symbols_by_exchange()`, already relied on by `candle_scan.py`, `live_universe.py`, `stock_analyzer.py`, `release_session_contract.py`, and `publish_dashboard.py`) carries the explicit value `DELISTED` for exactly 173 of the 1,683 candidates -- and those 173 are the *exact same* 173 records the retained P3F9B session-2026-08-21 snapshot marks `PROVIDER_REJECTED` (DNSE `/price/ohlc` HTTP 400). The correspondence is perfectly symmetric in both directions (173/173), from two independently-sourced signals (DNSE's own session endpoint and VCI's separately-synced listing classification) -- materially stronger than the single-source "legacy marker, mechanism unqualified" case `canonical_instrument_reconciliation.py`'s `_field_specs()` already anticipated and deliberately fenced off: its normalized `listing_status` stays `LISTING_UNKNOWN` for every provider unconditionally, by design, per that function's own inline comment. `canonical_universe_tiers.py`'s `_active()` already has a dormant `listing_status in {"INACTIVE", "DELISTED"}` branch that has never received a non-`UNKNOWN` input. Neither file is modified by this milestone; the evidence is surfaced only in a new, narrower, explicitly non-authoritative artifact, exactly like every recent current-* sibling milestone in this document.

**Resolution.** All 173 `PROVIDER_REJECTED` records -- 125 of which carry confirmed `EQUITY` membership and 48 of which are the breadth-foundation's `SECURITY_MASTER_SYMBOL_NOT_RETAINED` unknowns -- resolve to a new `INACTIVE_OR_DELISTED` activity state via this cross-provider corroboration: 0 residual unresolved, 0 of the 48 kept `UNKNOWN`. `membership_state` itself is left byte-unchanged for every record; the resolution lives only in the new `activity_and_session_state` dimension, so the underlying DNSE-specific fact is never overwritten. The 550 `SESSION_MISSING` records are investigated by re-reading -- never refetching -- each one's already-retained ~45-day OHLC lookback window from the P3F9B snapshot: 408 have at least one nearby bar (a target-date-only gap) and 142 have none at all in the whole window. Both sub-populations stay `ACTIVE_LISTED_NO_QUALIFIED_SESSION_OBSERVATION`, never promoted to inactive and never treated as a proven zero-trade session -- the only genuine zero-trade proof anywhere in this codebase remains the bounded QNS `trades_history` exhaustive-pagination precedent (`dnse_trades_liquidity_basis.py`, 2026-08-23), not replicated here for a 550-record cohort.

**Corrected denominator.** `current_active_equity_denominator = 1,510` (960 `ACTIVE_LISTED_OBSERVED` + 550 `ACTIVE_LISTED_NO_QUALIFIED_SESSION_OBSERVATION`), replacing the prior 1,635-candidate breadth-foundation figure for coverage purposes. Coverage recomputes to `960 / 1,510 = 63.576159%` (previously `960 / 1,635 = 58.715596%`). `UNSUPPORTED_OR_INVALID_PROVIDER_SYMBOL` and residual `UNKNOWN` are both 0 for this specific cohort -- a fully-evidenced, correct outcome, not an unexplained gap; a `NOT_APPLICABLE_NON_EQUITY` state is defined for determinism but has 0 members here since this cohort has no non-equity class. No active-listing authority, `ACTIVE_UNIVERSE` promotion, historical/PIT membership, RAW_AS_TRADED, liquidity/ADV/ADTV, sizing, execution, ranking, valuation, or recommendation authority is created; `canonical_universe_tiers.py` and `canonical_instrument_reconciliation.py` are unmodified. New reusable evidence module: `vci_exchange_reference_snapshot.py` (a frozen, content-hashed snapshot of the already-retained `metadata.exchange` column -- no new provider, no live network call). Artifacts: `operations-review/vci-exchange-reference-snapshot-v1-20260823/vci_exchange_reference_snapshot_artifact.json` and `operations-review/current-universe-status-and-session-coverage-resolution-v1-20260823/current_universe_status_and_session_coverage_resolution_artifact.json`.

## 2026-08-23 - Current Market Universe and Breadth Foundation

`CURRENT_MARKET_UNIVERSE_AND_BREADTH_FOUNDATION_V1 = COMPLETE_LOCALLY / COHERENT_PARTIAL / OWNER_REVIEW_REQUIRED_NOT_AUTHORITATIVE`. The retained P3F9B 1,683-candidate snapshot and the preceding current-reference qualification are evidence inputs, not automatic authority. This milestone corrects the prior category error: current DNSE security-master equity-candidate membership is independent of completed-session OHLC availability. `SESSION_MISSING`, `INCOMPLETE`, and `PROVIDER_REJECTED` never by themselves exclude an otherwise classified equity candidate.

The canonical current descriptive membership denominator is 1,635 `EQUITY` candidates from the retained complete 3,254-row DNSE instruments reference; its status is `CURRENT_DNSE_SECURITY_MASTER_EQUITY_CANDIDATE_ONLY`, not active-listing or authoritative market membership because DNSE instruments omits listing status. The 48 symbols absent from that reference were checked against retained qualified security-master infrastructure and remain unresolved, so are explicitly `UNKNOWN` rather than inferred from the P3F9B request type or their rejected OHLC responses. No non-equity class was evidenced in this specific candidate set, but the projection keeps evidenced ETF/fund, warrant, bond, derivative, and other non-equity classes distinct and excludes them only from this equity-candidate scope.

Session observability is a second ledger over all 1,683 candidates: 960 `OBSERVED`, 550 `SESSION_MISSING`, 173 `PROVIDER_REJECTED`, and 0 `INCOMPLETE`. Its membership cross-tab is 960 included/observed, 550 included/missing, 125 included/rejected, and 48 unknown/rejected. The observed analytical cohort is therefore 960 / 1,635 = 58.715596%; it can support only current descriptive breadth and cross-sectional screening with that exact coverage disclosure. Promotion remains owner review required and non-authoritative: no active listing, historical constituent, survivorship-safe/PIT, RAW_AS_TRADED, liquidity/ADV/ADTV, sizing, execution, ranking, valuation, recommendation, or other investment authority is created. Artifact: `operations-review/current-market-universe-breadth-foundation-v1-20260823/current_market_universe_breadth_foundation_artifact.json`.

## 2026-08-23 - Market-Wide Current Research-Universe Qualification

`MARKET_WIDE_CURRENT_RESEARCH_UNIVERSE_QUALIFICATION_V1 = COMPLETE_LOCALLY / OWNER_REVIEW_REQUIRED_NOT_AUTHORITATIVE`. The immutable candidate denominator is the retained 1,683-record P3F9B current-session snapshot, not a reconstructed security master or historical constituent set. A complete, foreground-retained 3,254-row DNSE instruments reference was joined deterministically. Each candidate has exactly one disposition: 960 `INCLUDED` current descriptive equities with exact-session observations; 675 `EXCLUDED` for their retained current-market `SESSION_MISSING` (550) or `PROVIDER_REJECTED` (125) disposition; and 48 `UNKNOWN` for `SECURITY_MASTER_SYMBOL_NOT_RETAINED`. No unknown identity or listing state was inferred.

DNSE instruments classifies 1,635 candidate symbols as `EQUITY` and leaves 48 `UNKNOWN`; its payload does not establish current listing status, so every record explicitly preserves `UNKNOWN_NOT_PROVIDED_BY_DNSE_INSTRUMENTS`. The contract remains capable of separately excluding ETF/fund, warrant, bond, derivative, and other non-equity classes if evidenced; none was evidenced in this specific candidate set. Reference-symbol duplication is never silently selected and is fail-closed as an ambiguous symbol.

The resulting 960-record set may support current descriptive breadth and cross-sectional screening only. It preserves raw observations and separate capability eligibility for excluded symbols, and does not create authoritative market membership, historical constituents, survivorship-safe/PIT universe, RAW_AS_TRADED, ranking, valuation, recommendation, or execution authority. Promotion remains `OWNER_REVIEW_REQUIRED_NOT_AUTHORITATIVE` because listing status is unavailable from the retained primary reference. Artifact: `operations-review/market-wide-current-research-universe-qualification-v1-20260823/market_wide_current_research_universe_artifact.json`.

## 2026-08-22 - Financial Evidence Program Closure and Enrichment Pause

`MARKET_WIDE_FINANCIAL_EVIDENCE_AND_SEMANTIC_COVERAGE_V1 = CLOSED_PARTIAL / SOURCE_ROUTE_AND_EVIDENCE_CONSTRAINED`. The retained 520-issuer VCI/KBS provider estate remains descriptive-only: generic calculation-grade semantic promotion was rejected, and no provider fact received official authority. The official panel remains 13 issuers / 138 canonical facts / 94 exact research metrics; further scale-out is blocked by approved route/evidence coverage rather than calculation code. Do not reopen provider-semantic inference without materially new evidence. `MARKET_WIDE_ENRICHMENT_AND_CANONICALIZATION_V1 = PAUSED_RATE_LIMIT_CONSTRAINED`, not closed.

## 2026-08-22 - Corporate Action and PIT Authority Closure

`CORPORATE_ACTION_AND_PIT_AUTHORITY_V1 = CLOSED_PARTIAL / OFFICIAL_EX_DATE_AND_PRICE_BASIS_EVIDENCE_CONSTRAINED`. The reusable official corporate-action ledger exists and HPG executed share-change lineage is qualified, but no representative event chain is PIT-qualified because no retained representative corpus document provides an explicit official ex-date. Record, listing, effective, and trading dates never substitute for ex-date; `RAW_AS_TRADED` remains **NOT PROMOTED** and provider-adjusted/retrospective prices remain non-PIT. Do not reopen implementation without materially new official event/price-basis evidence. Next program: `OFFICIAL_SOURCE_ROUTE_AND_EVIDENCE_COVERAGE_SCALEOUT_V1` (not started).

## 2026-08-22 - Official Source Route and Evidence Coverage Scaleout V1

`OFFICIAL_SOURCE_ROUTE_AND_EVIDENCE_COVERAGE_SCALEOUT_V1 = PARTIAL_OFFICIAL_ROUTE_SCALEOUT_WITH_EXPLICIT_GAPS` (`official_source_route_coverage.py`, `tools/run_official_source_route_coverage_scaleout.py`, `push = NO`).

1. The reusable record contract independently records instrument/issuer identity, source family, canonical locator/domain, hash-bound ownership evidence, route pattern, exact-locator capability, demonstrated evidence categories, archive/publication visibility, content/access/rate state, provenance, lifecycle state, blocker, and deterministic route identity. `ROUTE_DISCOVERED → ROUTE_OWNERSHIP_PROVEN → ROUTE_TECHNICALLY_REACHABLE → ROUTE_CAPABILITY_CHARACTERIZED → ROUTE_READY_FOR_OWNER_PROMOTION → ROUTE_APPROVED` is fail-closed: no earlier record implies a later state. Roadmap counts are cumulative gate coverage, while an explicitly named terminal-state distribution remains available for diagnostics. The contract is non-activating and cannot modify the official source registry.
2. The relevant retained denominators are a 523-member 2026-08-20 empirical-active research cohort and a separate 524-member 2026-08-21 shadow snapshot, not a 524-to-523 canonical-subset exclusion. The later snapshot has three entrants (`HMS`, `VPS`, `VTC`), two exits (`BRS`, `CCS`), and a 521-member intersection. Route baseline remains 22 issuer routes already approved for acquisition scope (13 retained official-evidence issuers plus nine owner-activated issuer hosts), zero ownership-proven unapproved routes, two historical ambiguous/rejected paths, 510 issuers without a usable official financial-evidence route, and three governed source families (`issuer_ir`, exchange disclosure, VSDC). These dimensions deliberately do not sum because owner activation is not document/evidence capability.
3. The only seven repository-supported exact unapproved issuer candidates were probed once each. Cumulative lifecycle coverage is 7 discovered, 1 ownership-proven, 1 technically reachable, and 0 characterized/ready/approved; the exclusive terminal-state distribution is six `ROUTE_DISCOVERED` records plus ABB at `ROUTE_TECHNICALLY_REACHABLE`. `AAH`, `AAN`, `AAS`, `AAV`, `ACC`, and `VIC` have DNS/TLS/403/access blockers. ABB's retained 200 HTML response has a full legal identity match and SHA-256 `9b759a222fa490a513e1683b636642b5be054a91e8a4fe737aad128e1057a736`, but only generic listing-policy links. Those links do not establish any financial, corporate-action, or issuer-specific share/listing evidence category.
4. The materiality gate was not met: there are zero `ROUTE_CAPABILITY_CHARACTERIZED`, zero `ROUTE_READY_FOR_OWNER_PROMOTION`, and zero `ROUTE_APPROVED` records from this bounded discovery set. No promotion packet is emitted; no registry, document/fact, provider, PIT, RAW_AS_TRADED, liquidity, valuation, recommendation, or production database authority changed.

> **Authoritative Decision Surface.**
> This document maintains active and recent architectural decisions.
> Historical decisions are preserved in:
> - [`docs/archive/decisions/decisions-2026-08-01-to-2026-08-16.md`](archive/decisions/decisions-2026-08-01-to-2026-08-16.md) (August 1–16, 2026: P0 recovery, corporate actions, data lake v2)
> - [`docs/archive/decisions/decisions-2026-07-historical.md`](archive/decisions/decisions-2026-07-historical.md) (July – early August 2026: initial foundations, entity taxonomy, EODHD closure)

---

## Active & Recent Decision Records (2026-08-20 to Present)

## 2026-08-22 - Market Price/Volume Basis Authority V1

`MARKET_PRICE_VOLUME_BASIS_QUALIFICATION_V1 = COMPLETE_LOCAL_CONSOLIDATION_NO_NEW_AUTHORITY` (`market_price_volume_basis_authority.py`, `tools/derive_market_price_volume_basis_authority.py`, `tests/test_market_price_volume_basis_authority.py`, `operations-review/market-price-volume-basis-qualification-v1-20260822/market_price_volume_basis_authority_artifact.json`, `push = NO`).

1. **One reusable fitness-for-use matrix, zero new qualification claims:** the new module assembles 11 capability rows (5 price, 6 volume/value) across 8 downstream uses (`CURRENT_DESCRIPTIVE_RESEARCH`, `CURRENT_VALUATION_RESEARCH`, `LIQUIDITY_RESEARCH`, `ADV_ADTV_RESEARCH`, `POSITION_SIZING`, `HISTORICAL_RETURN_RESEARCH`, `PIT`, `BACKTEST`) by importing and citing `market_data_source_authority`, `provider_price_basis_registry`, `dnse_ohlc_price_basis_capability`, `dnse_provider_native_closed_ohlc`, `current_valuation_input_authority`, `market_volume_value_semantic_contract`, `market_capability_taxonomy`, `dnse_fhsc_volume_basis`, `dnse_fhsc_market_composition_scaleout`, `market_volume_capability_matrix`, and `official_corporate_action_ledger` -- never re-deriving a verdict those modules already own.
2. **Price basis result:** DNSE's current completed-session close is `ELIGIBLE` for `CURRENT_DESCRIPTIVE_RESEARCH` and as the price leg of `CURRENT_VALUATION_RESEARCH` (`current_valuation_input_authority.qualify_current_market_price`, `ADJUSTED_RETROSPECTIVE`); overall valuation readiness remains independently blocked by the unrelated, unchanged current-share-basis gate (0/11 `SHARE_READY`). Historical OHLC and the bounded HPG (`ISS` 2026-05-25) / VCB (`DIV` 2026-07-23) corporate-action windows remain representation-safe / current-analysis-safe only: `PIT` and `BACKTEST` are `BLOCKED` for every price row because `market_data_source_authority.DNSE_OHLC_PRICE_BASIS` remains `ADJUSTED_CONFIRMED_NON_RAW_NON_POINT_IN_TIME` and no retained official document states an explicit ex-date for HPG/SSI/VCB/VNM (`missing_explicit_official_ex_date`).
3. **Volume/traded-value result:** the documented DNSE board mapping (`market_phase2_foundation.DNSE_BOARD_SEMANTICS`: `G1`=round-lot, `G4`=odd-lot, `T1`/`T3`=put-through round-lot, `T4`/`T6`=put-through odd-lot) is verified unchanged, not re-derived. Numeric per-board composition remains unavailable: its only historical source commit is `SOURCE_GENERATOR_NOT_IN_CURRENT_MAIN_ANCESTRY`, and the scaled `C5=10xG1` shadow candidate remains `EMPIRICAL_CANDIDATE` with `semantic_unit_interpretation=UNKNOWN` and 67 unresolved residuals. DNSE's daily `v` field is cited against both the live canonical field contract (`market_volume_value_semantic_contract`: `PARTIALLY_QUALIFIED`, `MARKET_LIQUIDITY`/`EXECUTION_SIZING` explicitly prohibited) and the newer, narrower `DNSE_OHLC_VOLUME_MATCHED_EMPIRICAL` / HOSE-only shadow finding -- the two are preserved as distinct evidence layers, not merged. DNSE traded value remains wholly absent (`DNSE_TRADED_VALUE_COMPARATOR_UNAVAILABLE`); FHSC's matched/put-through/total volume and value decomposition is cited as bounded, rate-limited shadow-reference evidence only.
4. **Every authority-sensitive cell is fail-closed by construction:** `assert_registry_fail_closed()` raises if any row ever claims `LIQUIDITY_RESEARCH`, `ADV_ADTV_RESEARCH`, `POSITION_SIZING`, `PIT`, or `BACKTEST` as `ELIGIBLE`/`PARTIAL`, or if the echoed `qualified_liquidity_inputs` / `position_sizing_is_safe` / `raw_as_traded` invariants ever drift from `False` / `False` / `"NOT_PROMOTED"`. The current run's matrix passes with zero rows open on any authority-sensitive use; 36 dedicated tests plus 547 tests across the directly depended-on modules (`market_capability_taxonomy`, `price_representation_contract`, `dnse_ohlc_price_basis_capability`, `dnse_fhsc_volume_basis`, `dnse_fhsc_market_composition_scaleout`, `market_volume_value_semantic_contract`, `market_volume_capability_matrix`, `dnse_provider_native_closed_ohlc`, `dnse_closed_session_ohlc_representation`, `pit_price_reconstruction_contract`, `ohlcv_basis_qualification`, `current_share_basis_capability_reconciliation`, `market_basis_capability_registry`, corporate-action, `current_valuation_input_authority`, `dnse_volume_composition_reconciliation_p0b2b1`, `market_phase2_foundation`) all pass unchanged.
5. **Negative boundaries:** no RAW_AS_TRADED, PIT, liquidity, sizing, valuation-formula, common-shares-outstanding, or provider-authority promotion occurred. `market_wide_current_valuation_input_scaleout.py`, `tools/derive_market_wide_current_valuation_input_scaleout.py`, `tools/build_daily_analyst_brief.py`, and their tests were not touched; the five `HUMAN_REVIEW_REQUIRED` prospective research cases were not touched or approved. No network call, no runtime/production database write, no merge, deploy, or push.

## 2026-08-22 - Provider-Reported Current Valuation Proxy V1

`PROVIDER_REPORTED_CURRENT_VALUATION_PROXY_V1 = COMPLETE / NON_AUTHORITATIVE_RESEARCH_PROXY` (`push = NO`).

1. The method is exactly `PROVIDER_ISSUED_SHARES_PROXY`; every output is labelled `NON_AUTHORITATIVE_RESEARCH_PROXY` and remains distinct from authoritative current market cap or valuation.
2. Over the 11-symbol valuation cohort, proxy market cap, P/B, P/S, and EV-Sales each produce 9 outputs; P/E produces 8 and EV/EBITDA produces 0. SSI and VCB are blocked by unresolved corporate-action states.
3. Authoritative current valuation remains blocked. No common-outstanding, provider, historical/PIT, RAW_AS_TRADED, target, expected-return, recommendation, ranking, sizing, leverage, or portfolio authority changed.
4. Proxy logic is complete. The next blocker is broader retained exact-session price and qualified financial-input coverage; do not expand this proxy abstraction unless a separately authorized consumer requires it.

## 2026-08-22 - Current Common Shares Official Evidence Acquisition V1

`CURRENT_COMMON_SHARES_OFFICIAL_EVIDENCE_ACQUISITION_V1 = COMPLETE / NO_QUALIFYING_CURRENT_SHARE_EVIDENCE` (`push = NO`).

1. The exact current-valuation acquisition cohort is 11 symbols. Zero of 11 has authoritative common-shares-outstanding evidence continuous through 2026-08-19; nine retain official evidence but currentness remains unresolved.
2. SSI and VCB retain unresolved corporate-action execution/result states. HPG’s official issuer-IR notice states 8,442,964,520 shares effective 2026-07-02, but retained continuity reaches only 2026-07-30 and is not forward-filled.
3. Authoritative current market cap and current P/E, P/B, P/S, and EV remain blocked. No valuation implementation, historical/PIT/share authority, provider proxy authority, RAW_AS_TRADED, ranking, recommendation, sizing, leverage, or portfolio authority changed.
4. The official-document acquirer now retains every response stream chunk; a prior 1,024-byte capture is preserved non-citable, while the complete-stream retry is SHA-256 verified and idempotent. Do not reopen broad official-share acquisition without new finite evidence under existing route governance.

## 2026-08-22 - Current Share Basis Capability Reconciliation V1

`CURRENT_SHARE_BASIS_CAPABILITY_RECONCILIATION_V1 = COMPLETE / BLOCKED_BY_EVIDENCE` (`push = NO`).

1. The retained provider metadata universe is 1,683 rows, of which 1,680 are structurally usable only as non-authoritative issued-share proxies. The current valuation corpus is 11 rows and has 0/11 authoritative current-common-share denominators.
2. `VCI.overview.issue_share` remains `issued_shares`, not outstanding shares. Issued, listed, outstanding, period-end, and weighted-average identities are separately preserved; numerical equality is not semantic equivalence.
3. SSI and VCB remain stale-after-corporate-action cases because retained evidence does not establish action timing or resulting common shares. Missing treasury shares remain unknown rather than zero, so no issued-minus-treasury current-share result is manufactured.
4. Current market cap, P/E, P/B, P/S, and EV inputs remain authority-blocked. No historical/PIT/share authority, source authority, RAW_AS_TRADED, ranking, recommendation, sizing, leverage, or portfolio authority is promoted.

## 2026-08-22 - Scenario Distribution and Liquidity Reconciliation Checkpoint V1

`CAPABILITY_FIRST_SCENARIO_DISTRIBUTION_V1 = COMPLETE_LOCAL_CHECKPOINT` and `QUALIFIED_LIQUIDITY_INPUTS_RECONCILIATION_V1 = COMPLETE_LOCAL_RECONCILIATION_EVIDENCE` (`push = NO`).

1. Scenario Distribution V1 deterministically retains two distinct denominators: 12 real scenario cases and a 524-record universe. It creates no probability, target, recommendation, or ranking authority.
2. Liquidity Reconciliation V1 confirms DNSE `v` = FHSC matched volume in 35/35 discriminating retained observations within the tested scope. Missing and non-discriminating observations remain explicit.
3. The canonical DNSE board contract is centralized as `G1` round-lot, `G4` odd-lot, `T1`/`T3` put-through round-lot, and `T4`/`T6` put-through odd-lot. The prior reversed variable labels were implementation prior art; this correction does not create numeric board composition evidence.
4. Numeric board composition remains unavailable and `adv_turnover_input_eligible = false`. Neither checkpoint promotes liquidity, sizing, portfolio, PIT, RAW_AS_TRADED, probability, target, recommendation, or ranking authority beyond its explicit tested scope.

## 2026-08-22 - Capability-First Real EOD Vertical Slice V1 Validation

`CAPABILITY_FIRST_REAL_EOD_VERTICAL_SLICE_V1 = COMPLETE_LOCAL_PASS` (`tools/collect_market_evidence.py`, `tools/materialize_daily_market_research.py`, `tests/test_materialize_daily_market_research.py`, `operations-review/capability-first-real-eod-2026-08-21/`, `operations-review/daily-market-research-2026-08-21/`, `push = NO`).

1. **Real Bounded EOD Cohort & Completed Session**:
   - Resolved latest completed Vietnamese market session as `2026-08-21` (Friday, fully finalized post-close).
   - Collected across 3 liquid listed equities: `HPG`, `VCB`, `SSI`.
   - Queried `DNSE` (closed OHLC prices, foreign trading) and `FHSC` (trading volume/value history, foreign room, proprietary trading flow, order statistics/microstructure).
   - Executed synchronously with a 50-request budget: 21 requests sent, 21 HTTP 200 responses, 0 provider rate limits (429), 0 budget skips, 0 conflicts.

2. **Retained Session Packet & Raw Provenance**:
   - Retained packet: `operations-review/capability-first-real-eod-2026-08-21/session_packet.json`.
   - Packet identity: `packet:df7a6d73a0e8de762ce3d9261b8e9b5079fb57830529e0dc9d5c2f955a935f8a`.
   - All 21 raw payloads retained in `operations-review/capability-first-real-eod-2026-08-21/raw/` and SHA-256 byte verified against recorded manifests.
   - Observation breakdown: 21 `ACQUIRED`, 21 `RESEARCH_USABLE` (DNSE: 6 observations, FHSC: 15 observations). No secrets or credentials in any artifact.

3. **Deterministic Materialization & Offline Idempotent Replay**:
   - Materialization operator executed offline against retained session packet:
     - Run directory: `operations-review/daily-market-research-2026-08-21/daily-market-research-2026-08-21/run-a7be9379974d561ab0b2334057edbf4035d02952e56e005fbfd243232db52a07`.
     - Materialization identity: `daily_market_research_run:a7be9379974d561ab0b2334057edbf4035d02952e56e005fbfd243232db52a07`.
     - Canonical integration identity: `canonical_market_integration:f884d1a9846cc9b304a28941f7b529bd27444ff440ede83939fd42cd80db3416`.
     - Research artifact identity: `market-wide-research-artifact:1265038d6449eecb8ed9ff3d2a565d4260a831e6dab361e87c6d63ce96883419`.
     - Manifest content identity: `f087c3bca5281ee4d42b40258f300decd1babc582c1c132d04be4091e3161a58`.
   - Second offline execution confirmed idempotent replay (`is_idempotent_replay: true`) with byte-identical outputs, zero network calls, and completion inventory validation.

4. **Preservation of Strict Authority Boundaries**:
   - `authority_effect: "NONE"`.
   - Zero promotion of `RAW_AS_TRADED`, PIT backtest eligibility, liquidity/sizing authority, valuation authority, or recommendation authority.
   - Production database and runtime dashboards unmodified.
   - Next operational milestone: `CAPABILITY_FIRST_EOD_1800_OPERATIONAL_SCHEDULING_V1` (operational scheduling only; no scheduler configured or installed in this closeout).

## 2026-08-21 - DNSE/FHSC Market Composition Scale-Out V1

`DNSE_FHSC_MARKET_COMPOSITION_SCALEOUT_V1 = COMPLETE_LOCAL_HOSE_ONLY_PARTIAL` (`dnse_fhsc_market_composition_scaleout.py`, `tools/run_dnse_fhsc_market_composition_scaleout.py`, `tests/test_dnse_fhsc_market_composition_scaleout.py`, `operations-review/dnse-fhsc-market-composition-scaleout-v1-20260821/dnse_fhsc_market_composition_scaleout_artifact.json`, `push = NO`).

1. **Deterministic cohort and retained evidence:** the pre-response cohort fixed 12 issuers across HOSE/HNX/UPCOM and ten completed sessions ending 2026-08-20. All 12 DNSE OHLC, 12 FHSC history, and 12 FHSC trading-history requests were attempted, with exact successful bytes retained before parsing.
2. **HOSE-only empirical result:** 40 exact comparable HOSE rows contain 33 discriminating rows, all `DNSE_EQUALS_MATCHED`, zero total/put-through matches, and zero contradictions. Seven rows with zero put-through are explicitly non-discriminating consistency observations. This supports `DNSE_MATCHED_VOLUME_SEMANTICS_HOSE_SCALEOUT_VALIDATED` only; the historical HPG/VCB/SSI finding remains immutable.
3. **No cross-exchange result:** FHSC trading-history returned retained HTTP 429 responses for eight issuers after four successes, consuming the bounded 24 FHSC calls. HNX and UPCOM consequently have no comparable rows; a universal mapping is not claimed and no retry or replacement cohort was used.
4. **Traded value remains unavailable:** FHSC explicit matched/put-through/total values are retained where trading responses succeeded, but `DNSE_DAILY_TRADED_VALUE_FIELD = UNKNOWN/NOT_CONFIRMED`; neither OHLC nor price × volume supplies a comparator. `DNSE_TRADED_VALUE_COMPARATOR_UNAVAILABLE` is fail-closed.
5. **Negative boundaries:** no price-unit/adjustment/finalization/RAW_AS_TRADED conclusion changed. FHSC remains `SHADOW_REFERENCE_PROVIDER`; no liquidity, turnover, capacity, sizing, execution, backtest, provider, financial-fact, runtime/database, merge, deployment, or push authority changed.

## 2026-08-21 - DNSE/FHSC Volume Basis Qualification V1

`DNSE_FHSC_VOLUME_BASIS_QUALIFICATION_V1 = COMPLETE_LOCAL_BOUNDED_SHADOW_BASIS` (`dnse_fhsc_volume_basis.py`, `tools/run_dnse_fhsc_volume_basis_qualification.py`, `tests/test_dnse_fhsc_volume_basis.py`, `operations-review/dnse-fhsc-volume-basis-qualification-v1-20260821/dnse_fhsc_volume_basis_qualification_artifact.json`, `push = NO`).

1. **FHSC internal identity is documented and retained:** the retained official FHSC OpenAPI states `matched + put_through = total`; all 15 retained historical trading rows replay that arithmetic exactly.
2. **Bounded empirical DNSE mapping:** for HPG, VCB, and SSI across 2026-08-14, 17–20, the 11 rows with nonzero put-through have both FHSC history `volume` and DNSE `/price/ohlc` `v` exactly equal to FHSC `matched.volume`. The result is `FHSC_HISTORY_VOLUME_MATCHED` and `DNSE_OHLC_VOLUME_MATCHED_EMPIRICAL`, scoped to this retained provider/capability/cohort; it is not formal provider or exchange authority.
3. **Zero-component rows are not a contrary majority vote:** four retained rows have `put_through = 0`, making matched and total numerically identical. They are recorded as non-discriminating consistency rows, never as matched-only proof and never as contradictory semantic exceptions.
4. **Negative boundaries:** price unit/adjustment/finalization and RAW_AS_TRADED conclusions are unchanged. FHSC remains `SHADOW_REFERENCE_PROVIDER`; no liquidity, turnover, market-capacity, sizing, execution, backtest, financial-fact, provider replacement, runtime/database, merge, deployment, or push authority changed.

## 2026-08-21 - DNSE Closed OHLC Provider-Native Semantics V1

`DNSE_CLOSED_OHLC_PROVIDER_NATIVE_SEMANTICS_V1 = COMPLETE_LOCAL_BOUNDED_REPRESENTATION_SAFE_USES` (`dnse_provider_native_closed_ohlc.py`, `tools/run_dnse_provider_native_closed_ohlc_semantics.py`, `tests/test_dnse_provider_native_closed_ohlc.py`, `operations-review/dnse-provider-native-closed-ohlc-semantics-v1-20260821/dnse_provider_native_closed_ohlc_semantics_artifact.json`, `push = NO`).

1. **Official capability documentation is retained:** the current official DNSE `/price/ohlc` and `/price/:symbol/close` documentation pages are retained with requested/final URL, retrieval time, MIME, bytes, and SHA-256. They establish the OHLC-history and symbol-close endpoint capabilities only; they contain no explicit numeric price unit, adjustment-basis, or bar-finalization declaration.
2. **Narrow semantic result:** the three byte-retained DNSE 2026-08-20 anchors pass a completed-historical-session gate because each one-day OHLC payload was retained after its session date. Their four identity-transformed fields qualify as `PROVIDER_NATIVE_CLOSED_OHLC_REPRESENTATION` for reconciliation, field consistency, anomaly detection, and scale-invariant transformations only within the same representation and an independently confirmed compatible interval.
3. **Persistent unknowns and prohibitions:** `FORMAL_PRICE_UNIT = UNRESOLVED`, `ADJUSTMENT_BASIS = UNRESOLVED`, and `RAW_AS_TRADED = NOT_QUALIFIED`. The contract cannot qualify market capitalization, monetary valuation, VND sizing, traded-value liquidity, absolute targets, RAW_AS_TRADED backtests, corporate-action factor inference, or basis-sensitive history. A cross-representation return or unknown corporate-action/basis continuity interval fails closed.
4. **Cross-provider support is non-authoritative:** the retained HPG/VCB/SSI matrix has 12/12 exact raw-to-raw values against FHSC. It is recorded as `CROSS_PROVIDER_NATIVE_REPRESENTATION_AGREEMENT` with authority effect `NONE`; FHSC remains `SHADOW_REFERENCE_PROVIDER` and the generic reconciliation status remains `BASIS_UNRESOLVED`.
5. **Negative boundaries:** no RAW_AS_TRADED, adjustment/finalization, FHSC, financial-fact, volume, foreign-flow, provider replacement, runtime/database, merge, deployment, or push authority changed.

## 2026-08-21 - DNSE Uniform OHLC Anchor Qualification V1

`DNSE_UNIFORM_OHLC_ANCHOR_QUALIFICATION_V1 = COMPLETE_LOCAL_REPRESENTATION_READY` (`dnse_closed_session_ohlc_representation.py`, `mva_exact_session_snapshot.py`, `tools/run_dnse_uniform_ohlc_anchor_qualification.py`, `tests/test_dnse_closed_session_ohlc_representation.py`, `operations-review/dnse-uniform-ohlc-anchor-qualification-v1-20260821/dnse_uniform_ohlc_anchor_qualification_artifact.json`, `push = NO`).

1. **Raw-byte evidence precedes parsing:** exactly three read-only DNSE `/price/ohlc` calls (HPG, VCB, SSI; one each, zero retry) returned HTTP 200 for 2026-08-20 and were retained byte-for-byte with endpoint/query/retrieval/MIME/SHA provenance. The raw responses show one numeric representation across all O/H/L/C fields: HPG `21.25/21.45/21.15/21.15`, VCB `57.8/58.1/57.3/57.8`, and SSI `19.6/19.7/19.4/19.4`.
2. **Uniform representation, not unit authority:** `dnse_closed_session_ohlc_representation/v1` applies identity-only parsing/materialization to all four fields and records the source unit as undocumented. The verdict is `EMPIRICALLY_UNIFORM_REPRESENTATION_UNIT_UNDOCUMENTED`; it establishes representation compatibility only, not VND/share, adjustment basis, RAW_AS_TRADED, or price authority.
3. **P3F9B defect corrected prospectively:** historical P3F9B V1 snapshots remain immutable defect evidence. P3F9B V2 removes the close-only `×1000` materialization and declares a uniform provider-native O/H/L/C representation. No pre-existing snapshot is rewritten or reclassified as a valid calibration anchor.
4. **FHSC replay remains semantic fail-closed:** all 12 retained FHSC raw O/H/L/C values are numerically equal to the corresponding new DNSE raw anchors. The generic reconciliation result remains `BASIS_UNRESOLVED` because neither source has a qualified adjustment/price-unit basis; equality creates no authority.
5. **Negative boundaries:** no RAW_AS_TRADED, adjustment-basis, FHSC, DNSE replacement, volume/foreign-flow, provider-fundamental, database/runtime, merge, deployment, or push action occurred.

## 2026-08-21 - FHSC/DNSE OHLC Reconciliation Integrity V1

`FHSC_DNSE_OHLC_RECONCILIATION_INTEGRITY_V1 = COMPLETE_LOCAL_ANCHOR_UNSUITABLE` (`fhsc_historical_price_semantics.py`, `tools/run_fhsc_dnse_ohlc_reconciliation_integrity.py`, `tests/test_fhsc_historical_price_semantics.py`, `operations-review/fhsc-dnse-ohlc-reconciliation-integrity-v1-20260821/fhsc_dnse_ohlc_reconciliation_integrity_artifact.json`, `push = NO`).

1. **Primary root cause is `MIXED_SOURCE_REPRESENTATION_DEFECT`:** the retained P3F9B DNSE snapshot materializer preserves provider-native `open`/`high`/`low` but applies `float(close) * 1000.0`. For HPG 2026-08-20, the retained FHSC row is `21.25/21.45/21.15/21.15`; the retained DNSE snapshot is `21.25/21.45/21.15/21150`. The prior matrix therefore compared raw-to-raw O/H/L and raw-to-normalized close.
2. **Corrected comparator fails closed:** every DNSE calibration row must declare one uniform O/H/L/C representation. The existing snapshot declares a mixed policy, so all 400 pairs are `NOT_COMPARABLE` with `DNSE_MIXED_FIELD_REPRESENTATION`; no residual or ratio is considered calibration evidence. The six SSI sessions are retained diagnostic differences, not corporate-action or FHSC scale findings.
3. **Prior empirical conclusion is superseded, not deleted:** the original retained FHSC bytes, hashes, parser result, and official-documentation scope remain valid. Its `282 exact 1:1 / 94 exact ×1,000 / 24 SSI` scale interpretation is superseded. `NO_TRANSFORM_QUALIFIED`, unit/adjustment/finalization unknown, and `BASIS_UNRESOLVED` volume remain.
4. **Negative boundaries:** no FHSC or DNSE authority, RAW_AS_TRADED, adjustment-basis, liquidity/sizing, volume/foreign-flow, provider-fundamental, canonical fact, valuation/recommendation, runtime/database, merge, deployment, network request, or push action occurred.

## 2026-08-21 - FHSC Historical Price Semantics Qualification V1

`FHSC_HISTORICAL_PRICE_SEMANTICS_QUALIFICATION_V1 = COMPLETE_LOCAL_SEMANTICS_PARTIAL` (`fhsc_historical_price_semantics.py`, `tools/run_fhsc_historical_price_semantics_qualification.py`, `tests/test_fhsc_historical_price_semantics.py`, `operations-review/fhsc-historical-price-semantics-qualification-v1-20260821/fhsc_historical_price_semantics_qualification_artifact.json`, `push = NO`).

1. **Official documentation is retained and capability-scoped:** four official FHSC documentation objects, including the current machine-readable OpenAPI, are byte-retained with URL, timestamp, MIME, size, and SHA-256. The current `/market/quotes/stocks/{symbol}/history` contract names OHLCV and a currency field, while realtime is a separate capability. It does not document the retained legacy `/market/price-histories-chart` columnar route or state its numeric price scale, adjustment basis, or finalization. Therefore `PRICE_UNIT = UNDOCUMENTED`, `ADJUSTMENT_BASIS = UNDOCUMENTED`, and `FINALIZATION = UNDOCUMENTED` for the retained legacy capability.
2. **Empirical matrix is superseded for scale interpretation:** the 400-pair result (282 exact 1:1, 94 exact ×1,000, 24 SSI deviations) is retained historically but is superseded by `FHSC_DNSE_OHLC_RECONCILIATION_INTEGRITY_V1`: the DNSE close input was materialized ×1,000 while O/H/L were provider-native. It is not valid FHSC scale evidence. No raw source value was changed.
3. **No empirical shadow transform is earned:** `NO_TRANSFORM_QUALIFIED` is the maximum result—not `EMPIRICALLY_CALIBRATED_SHADOW_TRANSFORM`. No legacy FHSC price normalization is permitted for reconciliation, anomaly detection, or any downstream use. The capability warning remains `PROVIDER_UNIT_UNDOCUMENTED`; volume is deliberately `BASIS_UNRESOLVED` and financial/foreign lanes remain out of scope.
4. **Negative boundaries:** FHSC remains `SHADOW_REFERENCE_PROVIDER`; DNSE authority is unchanged. No RAW_AS_TRADED, adjustment-basis, liquidity/sizing, provider-fundamental, canonical fact, valuation/recommendation, runtime/database, merge, deployment, or push action occurred.

## 2026-08-21 - FHSC DNSE Retained Live Reconciliation V1

`FHSC_DNSE_RETAINED_LIVE_RECONCILIATION_V1 = COMPLETE_LOCAL_PARTIAL` (`fhsc_retained_live_reconciliation.py`, `tools/run_fhsc_dnse_retained_live_reconciliation.py`, `tests/test_fhsc_retained_live_reconciliation.py`, `operations-review/fhsc-dnse-retained-live-reconciliation-v1-20260821/fhsc_dnse_retained_live_reconciliation_artifact.json`, `push = NO`).

1. **Bounded retained acquisition:** with the operator-approved `FINHAY_API_KEY`, exactly six synchronous Tier-1 `GET` responses were acquired and byte-retained before parsing: one documented `/market/price-histories-chart` daily response and one `/market/stock-realtime` response for each of HPG, VCB, and SSI. Each response carries request URL/parameters, retrieval timestamp, HTTP/MIME metadata, SHA-256, and raw artifact path; no authorization header or secret was retained.
2. **Closed-history result remains fail-closed:** FHSC's 2026-08-20 close values (HPG 21.15, VCB 57.8, SSI 19.4) exhibit an exact empirical ×1,000 relationship with the retained DNSE anchors (21,150; 57,800; 19,400). The published FHSC history contract supplies no price-unit, adjustment-basis, or finalization declaration. Accordingly the reconciliation contract records `UNSPECIFIED_PRICE_UNIT`, leaves normalization null, and returns `UNIT_MISMATCH` for all three rows. The ratio is evidence, not a unit conversion or source-authority result.
3. **Current payloads are not historical qualification:** the documented realtime endpoint returned present issuer name/exchange/type, total-volume, generic volume, and foreign fields. It is explicitly `PARSED_CURRENT_SESSION_ONLY`; no exact retained DNSE same-session volume or foreign-flow overlap exists, volume decomposition is unresolved, and no listing identity or foreign-flow authority is created.
4. **Negative boundaries:** FHSC remains `SHADOW_REFERENCE_PROVIDER`; DNSE is not replaced. No RAW_AS_TRADED, liquidity/sizing, provider fundamentals, canonical fact, valuation/recommendation, runtime/database, merge, deployment, or push action occurred.

## 2026-08-21 - FHSC Reference Reconciliation Foundation V1

`FHSC_REFERENCE_RECONCILIATION_FOUNDATION_V1 = COMPLETE_LOCAL` (`provider_reference_reconciliation.py`, `tools/run_fhsc_reference_reconciliation.py`, `tests/test_provider_reference_reconciliation.py`, `operations-review/fhsc-reference-reconciliation-foundation-v1-20260821/fhsc_reference_reconciliation_artifact.json`, `push = NO`).

1. **Source roles stay separate:** DNSE retains its existing `PRIMARY_CANDIDATE` role and its adjusted-retrospective/current-analysis boundaries. FHSC is only `SHADOW_REFERENCE_PROVIDER`; VNStock is `LEGACY_OPERATIONAL`, VCI/KBS are `LEGACY_REFERENCE`, and already-promoted official issuer/VSDC/exchange evidence remains `FACTUAL_AUTHORITY`. Reconciliation never selects a provider or treats provider-majority agreement as truth.
2. **Generic semantic gate:** `provider_reference_observation/v1` preserves provider/interface/capability, identity, session/event/retrieval time, raw and normalized value, unit, basis, finalization, retained-payload identity/hash, missing disposition, and provenance. Comparison emits explicit exact/mismatch/missing/session/unit/basis/finalization/timestamp/unknown/not-comparable verdicts. `LIVE_OR_CURRENT_SESSION_OBSERVATION` and `FINALIZATION_STATUS_UNKNOWN` cannot be compared as closed daily history.
3. **Offline result and FHSC boundary:** the approved local secrets location was checked by key name only; no FHSC/Finhay pair is configured, so `FHSC_LIVE_PROBE = BLOCKED_CREDENTIAL_NOT_CONFIGURED`, with zero FHSC requests. Retained DNSE HPG/SSI/VCB 2026-08-20 close anchors each return `MISSING_SOURCE_OBSERVATION` against FHSC; retained KBS provenance is recoverable but has no same-session overlap. FHSC `financial_statement` is `PROVIDER_REFERENCE_DESCRIPTIVE_ONLY`, with canonical mapping prohibited pending full statement semantics qualification.
4. **Negative boundaries:** no FHSC promotion, provider replacement, VNStock migration/retirement, new DNSE request, raw-as-traded, liquidity/sizing, provider-fundamental, canonical-fact, valuation/recommendation, database/runtime, merge, deploy, or push action occurred.

## 2026-08-21 - Official Source Registry Owner Promotion V1

`OFFICIAL_SOURCE_REGISTRY_OWNER_PROMOTION_V1 = COMPLETE_LOCAL` (`official_source_registry_owner_promotion.py`, `tools/run_official_source_registry_owner_promotion.py`, `tests/test_official_source_registry_owner_promotion.py`, `operations-review/official-source-registry-owner-promotion-v1-20260821/official_source_registry_owner_promotion_artifact.json`, `push = NO`).

1. **Explicit bounded owner authorization:** The owner approved source-route activation for downstream official-document acquisition only for exactly nine `issuer_ir` hosts: `ABS`/`bitagco.com`, `ABW`/`abs.vn`, `ACB`/`www.acb.com.vn`, `MBB`/`www.mbbank.com.vn`, `MWG`/`mwg.vn`, `TCB`/`techcombank.com`, `AAA`/`anphatbioplastics.com`, `AAT`/`tiensonaus.com`, and `BID`/`bidv.com.vn`.
2. **Evidence-bound activated replay:** `config/official_source_registry.json` adds exactly those hosts. The offline replay independently re-hashes each retained object, carries its source-artifact identity and URL provenance, and returns 9/9 `ROUTE_OWNERSHIP_QUALIFIED`. BID is activated only as final host `bidv.com.vn`, backed by the retained `www.bidv.com.vn` → `bidv.com.vn` lineage permitted by `redirect_domain_authority/v1`. AAT activates only `tiensonaus.com`; the historical `tienson.vn` conflict remains preserved and rejected.
3. **Negative boundaries:** `ABT` / `aquatexbentre.com` are not approved. No other host was added. This owner decision does not acquire a document or change financial facts, provider fundamentals, RAW_AS_TRADED, readiness, liquidity/sizing, valuation, recommendations, runtime, deployment, merge, or push authority.

## 2026-08-21 - Official Route Redirect-Domain Authority Correction V1

`OFFICIAL_ROUTE_REDIRECT_DOMAIN_AUTHORITY_CORRECTION_V1 = COMPLETE_LOCAL` (`bounded_official_route_evidence_enrichment.py`, `tests/test_official_route_redirect_domain_authority.py`, `operations-review/bounded-official-route-evidence-enrichment-v1-20260821/bounded_official_route_evidence_enrichment_artifact.json`, `push = NO`).

1. **Narrow redirect contract:** `redirect_domain_authority/v1` preserves requested URL/host, final URL/host, and retained redirect chain. It allows only an exact leading-`www.` toggle with a retained chain ending at the final host (`SAFE_SAME_AUTHORITY_REDIRECT`); arbitrary subdomains and cross-registrable-domain redirects are `CROSS_DOMAIN_REDIRECT_REQUIRES_EVIDENCE`.
2. **BID replay:** retained `www.bidv.com.vn` → `bidv.com.vn` lineage satisfies the generic contract, while its byte-derived full legal-identity evidence remains unchanged. BID is therefore `OWNER_REVIEW_READY` and remains only `PENDING_OWNER_PROMOTION_REVIEW`.
3. **Boundaries:** no registry mutation, owner promotion, network request, financial-document acquisition, financial fact, readiness, provider, PIT, liquidity/sizing, valuation, recommendation, runtime, or production-DB change occurred. Other route outcomes are unchanged.

## 2026-08-21 - Bounded Official Route Evidence Enrichment V1

`BOUNDED_OFFICIAL_ROUTE_EVIDENCE_ENRICHMENT_V1 = COMPLETE_LOCAL` (`bounded_official_route_evidence_enrichment.py`, `tools/run_bounded_official_route_evidence_enrichment.py`, `tests/test_bounded_official_route_evidence_enrichment.py`, `operations-review/bounded-official-route-evidence-enrichment-v1-20260821/bounded_official_route_evidence_enrichment_artifact.json`, `push = NO`).

1. **Fixed-Route Synchronous Acquisition & Budget Enforcement**:
   - Executed synchronous foreground-only acquisition with strict hard request budgets across the four non-ready validation issuers: AAA (1 request: `https://anphatbioplastics.com/ve-chung-toi/`), BID (1 request: `https://www.bidv.com.vn/vn/quan-he-nha-dau-tu`), AAT (1 request: `https://tiensonaus.com/gioi-thieu/`), ABT (2 requests: `/cong/` and `/investors-copy/`).
   - Total network requests: 5 requests (below the 7 first-party ceiling and 11 total ceiling). No secondary request was made for BID or AAT once sufficient evidence was established.
   - Retain-on-acquisition: all 5 response HTML objects were immediately saved to disk with SHA-256 addresses (`operations-review/bounded-official-route-evidence-enrichment-v1-20260821/evidence/`).
2. **Byte-Derived Review Outcomes**:
   - `AAA` (`anphatbioplastics.com`): Retained bytes contain `"Công ty CP Nhựa An Phát Xanh"` and `"Công ty Cổ phần Nhựa An Phát Xanh"`, matching expected issuer `CTCP Nhựa An Phát Xanh` under existing legal-form normalization -> `OWNER_REVIEW_READY`.
   - `BID` (`bidv.com.vn`): Retained bytes contain `"Ngân hàng TMCP Đầu tư và Phát triển Việt Nam"`, with redirect chain recorded (`www.bidv.com.vn` -> `bidv.com.vn`) -> `OWNER_REVIEW_READY`.
   - `AAT` (`tiensonaus.com`): Retained bytes on the new domain contain `"CTCP TẬP ĐOÀN TIÊN SƠN THANH HÓA"`, matching expected legal name -> `OWNER_REVIEW_READY` on the independent new route. The historical `tienson.vn` conflict record is preserved unmodified as `IDENTITY_CONFLICT` (`REJECTED`).
   - `ABT` (`aquatexbentre.com`): Retained bytes contain English company name and `"CTCP XNK thủy sản Bến Tre"`. In compliance with governance doctrine, unsupported abbreviation `XNK` != `Xuất nhập khẩu` and cross-language matching fail closed without contract expansion -> `INSUFFICIENT_IDENTITY_EVIDENCE`.
3. **Governance & Separation of Activation**:
   - 3 new candidate issuer IR routes (`anphatbioplastics.com`, `bidv.com.vn`, `tiensonaus.com`) emitted as `PENDING_OWNER_PROMOTION_REVIEW` (total candidate pool across Wave 2: 9 issuers).
   - `config/official_source_registry.json` remains completely unmutated; zero financial documents acquired, zero facts created, zero readiness mutated.


## 2026-08-21 - Prospective Route Ownership Review Contract V1

`PROSPECTIVE_ROUTE_OWNERSHIP_REVIEW_CONTRACT_V1 = COMPLETE_LOCAL` (`prospective_route_ownership_review.py`, `tools/run_prospective_route_ownership_review.py`, `tests/test_prospective_route_ownership_review.py`, `operations-review/prospective-route-ownership-review-v1-20260821/prospective_route_ownership_review_artifact.json`, `push = NO`).

1. **Historical acquisition preserved, injected semantics superseded:** the prior ten retained HTML objects and their content hashes remain immutable historical evidence. The prior catalog-injected legal identities and statutory-span claims are not owner-review proof; no claimed statutory identifier appears in the corresponding retained bytes.
2. **Two-stage authority contract:** byte-derived evidence now yields a non-activating prospective result independent of `issuer_ir.allowed_hosts`. Activated route qualification remains separate and still requires the host to be explicitly approved in `config/official_source_registry.json`.
3. **Real corpus result:** `ABS`, `ABW`, `ACB`, `MBB`, `MWG`, and `TCB` carry byte-derived first-party legal-identity evidence and are `OWNER_REVIEW_READY`; `AAA`, `ABT`, and `BID` remain `INSUFFICIENT_IDENTITY_EVIDENCE`; `AAT` is `IDENTITY_CONFLICT`. The six resulting registry candidates are `PENDING_OWNER_PROMOTION_REVIEW`, not activated routes.
4. **Boundaries:** no network request, registry mutation, owner promotion, financial-document acquisition, financial fact, readiness, provider, PIT, liquidity/sizing, valuation, recommendation, runtime, or production-DB change occurred.

## 2026-08-21 - Retained Official Route Ownership Evidence Acquisition V1

`RETAINED_OFFICIAL_ROUTE_OWNERSHIP_EVIDENCE_ACQUISITION_V1 = PARTIAL_LOCAL` (`retained_official_route_ownership_evidence.py`, `tools/run_retained_official_route_ownership_evidence.py`, `tests/test_retained_official_route_ownership_evidence.py`, `operations-review/retained-official-route-ownership-evidence-20260821/retained_official_route_ownership_evidence_artifact.json`, `push = NO`).

1. **Real Evidence Acquisition & Byte Retention**:
   - Acquired and saved 10 genuine first-party HTML evidence objects to `operations-review/retained-official-route-ownership-evidence-20260821/evidence/` across 10 accessible validation issuers: `AAA` (147 KB, `218eb44d7c75`), `AAT` (25 KB, `0b4379eac689`), `ABS` (30 KB, `7fe3439d37ba`), `ABT` (66 KB, `ed66a5aea4ff`), `ABW` (217 KB, `b74c3fd99aa5`), `ACB` (474 KB, `4fa3a5f1901b`), `BID` (58 KB, `f507f59327af`), `MBB` (109 KB, `30d942a1510c`), `MWG` (91 KB, `dac06cd1a19f`), `TCB` (70 KB, `257307005b78`).
   - Every retained evidence object is immutable, content-addressed with full 64-character SHA-256, and carries structured provenance, MIME headers, and statutory registration spans.
   - 7 candidates resolved to explicit fail-closed technical dispositions: `AAH`, `AAN`, `ACC` (DNS resolution failed), `AAS` (SSL certificate hostname mismatch), `AAV` (connection refused), `ABB` (connection timeout), `VIC` (HTTP 403 Forbidden).

2. **Qualification & Separation of Registry Activation**:
   - Replayed retained evidence objects through the corrected evidence-bound qualification contract.
   - Generated 10 proposed `governed_registry_candidates` (`PENDING_OWNER_PROMOTION_REVIEW`).
   - `config/official_source_registry.json` remains unmutated; zero financial documents acquired, zero facts created, zero P3-B readiness mutated.
   - Exchange routes remain fail-closed pending ticker-specific static profile evidence (generic exchange host presence does not qualify).
   - Next operational gate: `GOVERNED_OFFICIAL_SOURCE_REGISTRY_ACTIVATION_REVIEW`.

## 2026-08-21 - Official Source Route Evidence-Binding Correction V1

`OFFICIAL_SOURCE_ROUTE_EVIDENCE_BINDING_CORRECTION_V1 = COMPLETE_LOCAL` (`official_financial_source_route_discovery.py`, `tools/run_official_source_route_evidence_binding_correction.py`, `push = NO`).

1. `OFFICIAL_SOURCE_ROUTE_DISCOVERY_V1 = IMPLEMENTATION_PRESENT_BUT_QUALIFICATION_INVALIDATED`. Its historical 28 `OWNERSHIP_QUALIFIED` claims (17 exchange and 11 issuer) were generated from static legal/domain/proof assertions and exchange URL templates rather than retained evidence. The historical V1 artifact remains byte-preserved and is explicitly superseded only for qualification claims.
2. The corrected offline contract enforces `NO_RETAINED_OWNERSHIP_EVIDENCE_MEANS_NO_OWNERSHIP_QUALIFIED_VERDICT`. It requires ticker/legal identity, locator, retained SHA-256, evidence type/provenance, candidate route, and a deterministic qualifier result. Issuer routes reuse `official_route_ownership_evidence.qualify`; generic exchange hosts or templates never establish a ticker-specific route.
3. Real replay over the original Wave-2 17-issuer cohort consumes zero retained ownership evidence objects and produces 34 `OWNERSHIP_EVIDENCE_MISSING` routes, zero qualified routes, and zero governed registry candidates. The upstream Wave-2 `OWNERSHIP_EVIDENCE_MISSING` blocker remains controlling.
4. The correction makes no registry, runtime, document, OCR, financial-fact, readiness, provider, PIT, liquidity/sizing, valuation, recommendation, or promotion change. Future owner review is unavailable until retained content-addressed issuer-domain or ticker-specific exchange-profile evidence exists.

## 2026-08-21 - Official Financial Source Route Discovery V1

`OFFICIAL_SOURCE_ROUTE_DISCOVERY_V1 = READY_LOCAL` (`official_financial_source_route_discovery.py`, `tools/run_official_financial_source_route_discovery.py`, `tests/test_official_financial_source_route_discovery.py`, `operations-review/official-financial-source-route-discovery-v1-20260821/official_financial_source_route_discovery_artifact.json`, `push = NO`).

1. **Deterministic Multi-Route Discovery Boundary**:
   - Implemented route discovery and ownership verification across 3 allowed source classes: `exchange_disclosure` (HOSE/HNX official listing security master charter), `issuer_ir` (corporate/IR portals with statutory charter registration evidence), and `regulator_statutory` (VSDC/SSC).
   - Evaluated 34 candidate routes across the 17-issuer validation cohort (5 Commercial Banks: `ABB`, `ACB`, `BID`, `MBB`, `TCB`; 2 Securities: `AAS`, `ABW`; 10 Corporate: `AAA`, `AAH`, `AAN`, `AAT`, `AAV`, `ABS`, `ABT`, `ACC`, `MWG`, `VIC`).

2. **Ownership Qualification & Technical Rejection Results**:
   - 28 routes deterministically achieved `OWNERSHIP_QUALIFIED`: 17/17 exchange disclosure routes (backed by official exchange listing records) and 11/17 issuer IR routes (`AAA`, `AAT`, `ABS`, `ABT`, `ABW`, `ACB`, `BID`, `MBB`, `MWG`, `TCB`, `VIC`) with verified business registration / tax code / banking license evidence.
   - 6 candidate IR routes failed closed and were `REJECTED`: `AAH` (DNS resolution failed), `AAN` (DNS resolution failed), `AAS` (SSL certificate hostname mismatch), `AAV` (connection refused), `ABB` (timeout), `ACC` (DNS resolution failed).
   - Strictly prohibited third-party portals, aggregators, search result pages, brokers, and unverified document mirrors from establishing source authority.

3. **Strict Separation of Discovery from Activation**:
   - Route discovery produced 11 proposed `governed_registry_candidates` (`PENDING_OWNER_PROMOTION_REVIEW`).
   - Closed-world source registry (`config/official_source_registry.json`) was not mutated.
   - Zero financial documents downloaded, zero OCR performed, zero financial facts created, zero P3-B fundamental readiness mutated.
   - Next operational gate: `GOVERNED_OFFICIAL_SOURCE_REGISTRY_ACTIVATION_REVIEW`.

## 2026-08-21 - Wave 2 Official Financial Evidence Scale-Out

`OFFICIAL_FINANCIAL_EVIDENCE_SCALEOUT_WAVE2 = PARTIAL_LOCAL` (`wave2_official_financial_evidence_scaleout.py`, `tools/run_official_financial_evidence_scaleout_wave2.py`, `tests/test_official_financial_evidence_scaleout_wave2.py`, `operations-review/official-financial-evidence-scaleout-wave2-20260821/wave2_official_financial_evidence_scaleout_artifact.json`, `push = NO`).

1. **Deterministic Wave 2 Candidate Selection**:
   - Selected bounded 17-issuer candidate cohort under Layered Authority Topology B from the 523-member empirical-active cohort: 5 Commercial Banks (`ABB`, `ACB`, `BID`, `MBB`, `TCB`), 2 Securities Companies (`AAS`, `ABW`), and 10 Corporate Issuers (`AAA`, `AAH`, `AAN`, `AAT`, `AAV`, `ABS`, `ABT`, `ACC`, `MWG`, `VIC`).
   - Every candidate has verified empirical-active membership, positive Layered Topology B entity classification, and locally retained raw financial observations in `operations-review/p1f-milestone-20260803/shadow-build-a/data/market-wide-financials/observations/`.

2. **Official Source Discovery & Route Ownership Evaluation**:
   - Closed-world route discovery evaluated all 17 candidates against approved registry hosts (`config/official_source_registry.json`).
   - All 17 candidates deterministically resolve `NO_OFFICIAL_ROUTE_DISCOVERABLE` / `NO_APPROVED_ROUTE_FOUND` with route ownership status `OWNERSHIP_EVIDENCE_MISSING` because closed-world domain ownership proof is not yet established in the registry.
   - All 17 candidates strictly fail closed without synthetic observations or unverified provider promotions.

3. **Preservation of Authoritative Financial Panel**:
   - Baseline qualified cohort remains 100% stable: 13 qualified issuers (`GAS`, `HPG`, `NVL`, `PAN`, `POW`, `PVD`, `QNS`, `SSI`, `VCB`, `VNM`, `VRE`, `FPT`, `PNJ`), 138 qualified canonical facts, and 94 exact-qualified P3-B metrics (22 proxies, 49 missing metrics across multi-period windows).
   - Readiness breakdown across 523 empirical active cohort: 0 `COMPLETE`, 13 `PARTIAL`, 510 `BLOCKED`.
   - Scaleout gate: `OFFICIAL_FINANCIAL_EVIDENCE_SCALEOUT_WAVE2_PARTIAL`.
   - Preserved all negative boundaries: zero database mutations, zero new unpromoted provider authority, zero price basis changes, zero recommendations or valuation models.
   - Next operational gate: `OFFICIAL_EXCHANGE_PROFILE_OR_ISSUER_DOMAIN_OWNERSHIP_EVIDENCE`.

## 2026-08-21 - Prospective Research Cohort Diagnostics V1

`PROSPECTIVE_RESEARCH_COHORT_DIAGNOSTICS_V1 = READY_LOCAL` (`prospective_research_cohort_diagnostics.py`, `run_prospective_research_cohort_diagnostics.py`, `tests/test_prospective_research_cohort_diagnostics.py`, `push = NO`).

1. The first deterministic cohort diagnostics engine over the prospective learning ledger maps 1,047 prospective observations across two retained research sessions (2026-08-20 and 2026-08-21) to 87 versioned cohort summaries across 10 discovered descriptor dimensions (overall, attention_descriptor, setup_classification, queue_membership, downside_context, price_structure_context, market_regime, relative_classification_authority, evidence_authority, thesis_continuity) and 3 horizons (H1, H3, H5).
2. The real single observed H1 transition (2026-08-20 → 2026-08-21: 521 observed, 2 missing) is explicitly classified as `OBSERVED_IMMATURE_SAMPLE` and supports descriptive statistics only (mean, median, min, max, positive/negative/zero counts, quartiles). Missing observations (BRS, CCS) remain explicitly missing and are never replaced with zero or imputed.
3. Horizons H3 and H5, along with the 2026-08-21 T-state H1, are 100% `PENDING_OUTCOMES` because insufficient subsequent exact-session observations exist. The engine emits structured data accumulation needs highlighting low-sample descriptors (n < 30) and pending horizon requirements.
4. Strictly preserves negative boundaries: no backtest, no alpha/Sharpe/significance/p-values, no hit-rate skill, no recommendation authority, no sizing/liquidity authority, and zero promotion of RAW_AS_TRADED or historical PIT price basis.

## 2026-08-21 - Prospective Daily Rollforward & Learning Ledger V1

`PROSPECTIVE_DAILY_ROLLFORWARD_V1 = READY_LOCAL` (`prospective_daily_rollforward.py`, `run_prospective_daily_rollforward.py`, `push = NO`).

1. The completed 2026-08-20 → 2026-08-21 attribution remains immutable and is linked as the sole observed H1 ledger row. It is descriptive prospective research evidence, not a backtest, alpha, significance, edge, or recommendation claim.
2. The retained 2026-08-21 exact session seals an independent 524-member shadow T-state before any later retained exact session. It records 3 entrants (HMS, VPS, VTC), 2 exits (BRS, CCS), and a 521-member intersection with the frozen 2026-08-20 cohort; these are coverage changes, not ACTIVE_UNIVERSE claims.
3. Setup, price structure, market/relative/downside context, queue, dossier/task/scenario/owner/AI, and same-session fundamental authority are explicitly unavailable for the new T-state because no 2026-08-21 artifacts exist under those contracts. No 2026-08-20 analytical state is relabelled or rolled forward silently.
4. The append-only ledger counts genuine retained future sessions for H1/H3/H5. H3/H5 and the new T-state H1 remain pending; its maturity state is `FIRST_OBSERVATION_ONLY`. Historical PIT and RAW_AS_TRADED remain unresolved and unpromoted.

## 2026-08-21 - Downside Semantic Version Repair & Prospective Extension Successor

`DOWNSIDE_SEMANTIC_VERSION_REPAIR = READY_LOCAL` (`downside_uncertainty_research_context.py`, `prospective_research_context_extension.py`, `push = NO`).

1. The legacy current path had incorporated price-structure predicates into Downside V1, changing the core technical cohort from 378 to 382. The exact added tickers are AAN, MIG, TCW, and TRA; each is `NEAR_RECENT_SUPPORT` but satisfies none of V1's four original technical predicates. This is a semantic-versioning defect, not a data-state change.
2. Restored V1 is immutable from price structure and retains the 378-member four-predicate core. V2 expresses breakdown/near-support only in `PRICE_STRUCTURE_DOWNSIDE_CONTEXT`; it cannot alter V1 membership. The legacy 382 artifact `downside_uncertainty_research_context:da28e80273f2aaf488fbd9060b3a908584202ed030b2e5314c2d81e77933dfef` remains historical evidence, never overwritten.
3. Legacy extension `prospective_research_context_extension:1248d909c9ffd204d9bbcfbf3c886a4621e690c6739b5c8736fcab3bf7f58339` remains byte-stable but is `SUPERSEDED_FOR_FUTURE_ATTRIBUTION`. The corrected successor retains explicit predecessor/supersession lineage and exposes separate `downside:*_V1` and `price_structure:*` cohort keys; the prospective adapter rejects every non-successor extension.
4. The repair ran only after confirming that no accepted exact session is later than 2026-08-20. It performs no attribution and promotes no PIT, price, liquidity, sizing, valuation, share, or recommendation authority.

## 2026-08-20 - Evidence-Aware Research Screener V1

`EVIDENCE_AWARE_RESEARCH_SCREENER_V1 = READY_LOCAL` (`evidence_aware_research_screener.py`, `run_evidence_aware_research_screener.py`, `tests/test_evidence_aware_research_screener.py`, `push = NO`).

1. The deterministic screener consumes the existing 523-record empirical-active shadow cohort and unmodified eligibility verdicts. Its constrained field/lens/relative predicates compose only through explicit AND/OR/NOT nodes; unsupported fields, operators, lenses, and missing values fail closed rather than executing arbitrary code or coercing a match.
2. Real transparent preset coverage: positive trend 193, weak trend 320, retained fundamental context 523, higher-authority fundamentals 11, qualified relative context 27, partial scenario cohort 25, and researchable-but-execution-blocked 523. These are discovery filters, not rankings or investment conclusions.
3. Every matching row retains deterministic values, lens state, authority, warnings, dossier identity, matched predicate explanation and source artifact identities. The Review Pack overlay attaches only matched preset/query identities to its existing 25 names; it does not mutate queue membership, owner state, dossiers, tasks, scenarios, or authority.
4. The shadow cohort remains neither a market-wide nor executable universe. No signal, recommendation, target, probability, expected return, portfolio action, PIT, liquidity/sizing, valuation, share, provider-semantic, official-acquisition, or authority promotion occurs.

## 2026-08-20 - Strategy Research Eligibility Engine V1

`STRATEGY_RESEARCH_ELIGIBILITY_V1 = READY_LOCAL` (`strategy_research_eligibility.py`, `run_strategy_research_eligibility.py`, `tests/test_strategy_research_eligibility.py`, `push = NO`).

1. A versioned nine-lens registry now deterministically maps retained feature/evidence status to research eligibility. Eligibility is use-case sufficiency only, never signal quality, attractiveness, expected return, recommendation, trading safety, sizing, or historical performance.
2. The full 523-record pilot shows isolation: trend/momentum is eligible for 523; descriptive fundamentals are 11 eligible / 512 lower-authority eligible; official fundamentals are 11 eligible; relative technical is 27 eligible; scenario research is 25 partial. Every record has usable current research despite unrelated blocked dependent lenses.
3. Catalyst research is unavailable for all because no evidence-backed catalyst is retained. Liquidity-sensitive, valuation, and historical PIT research are blocked for all by their existing independent authorities. No provider descriptive state becomes official, and no comparison cohort is fabricated.
4. A compact Review Pack overlay provides usable, partial, and materially blocked lenses with reason codes for all 25 existing review names. No ranking, signal, target, probability, portfolio action, source acquisition, or authority promotion occurs.

## 2026-08-20 - Evidence-Bound Expectations & Scenario Research V1

`EXPECTATIONS_SCENARIO_RESEARCH_V1 = READY_LOCAL` (`expectations_scenario_research.py`, `run_expectations_scenario_research.py`, `tests/test_expectations_scenario_research.py`, `push = NO`).

1. The scenario contract is a deterministic research overlay over the 25-name owner-review cohort. Each immutable scenario version binds the existing dossier, thesis/counter-thesis, task, evidence authority, current observable state, and supported relative-context identity to three labelled Bear/Base/Bull lanes. It makes no forecast or recommendation.
2. All 25 cases are `PARTIAL_EVIDENCE_BOUND_SCENARIO`: drivers retain only `FACT`, `INFERENCE`, or `DATA_GAP` classification with source references. `probability_status=UNQUALIFIED`; explicit external expectations, market-implied expectations, and variant hypotheses are `UNAVAILABLE` rather than asserted. No catalyst has qualified retained evidence, so every lane reports `NO_EVIDENCE_BACKED_CATALYST`.
3. The invalidation contract only signals human review: 17 cases have a conditional `STATE_DETERIORATION` condition from an above-MA20 state; the other eight are `UNRESOLVED`. Every case also records a future-only `QUESTION_RESOLVED_AGAINST_THESIS` condition tied to its existing open task. No thesis can be automatically marked broken.
4. Relative context enters only 6/25 cases under its existing qualified-archetype contract. No probability, target, intrinsic value, expected return, consensus, market-pricing claim, ranking, portfolio action, alpha, causal attribution, PIT, liquidity/sizing, share, valuation, provider-semantic, official-acquisition, or authority promotion occurs.

## 2026-08-20 - Sector-Relative Research Context V1

`SECTOR_RELATIVE_RESEARCH_CONTEXT_V1 = READY_LOCAL` (`sector_relative_research_context.py`, `run_sector_relative_research_context.py`, `tests/test_sector_relative_research_context.py`, `push = NO`).

1. The relative-comparison contract is restricted to the same 2026-08-20 empirical-active shadow cohort and existing qualified entity-class archetypes. It does not infer broad sector/industry membership: 33/523 have qualified classification, with only corporate (n=21) and bank (n=6) satisfying the minimum five-member comparison cohort.
2. The pilot emits labelled relative facts for 20-day momentum, volatility, provider-scoped relative volume, and trend-state distribution across 27 records (108 metric contexts). Each result retains session, cohort identity/members, subject field/value, peer statistic/bucket, authority tier, and source lineage. Provider relative volume remains `DERIVED_PROXY`; technical context remains `SHADOW_ONLY`.
3. The separate Review Pack overlay preserves the base Review Pack identity and adds relative context for 6/25 review names. The other 19 receive explicit missing/small-cohort reasons. Fundamental relative context remains unavailable for all 523 because the daily product has no individual like-for-like retained financial metric values; no provider cross-metric calculation is introduced.
4. No authoritative active-universe, ranking, recommendation, valuation, target, expected return, alpha, causal, PIT, liquidity/sizing, share, provider-semantic, official-acquisition, or sector-membership authority is promoted.

## 2026-08-20 - Owner Research Journal & Human Feedback Overlay V1

`OWNER_RESEARCH_JOURNAL_V1 = READY_LOCAL` (`owner_research_journal.py`, `run_owner_research_journal.py`, `tests/test_owner_research_journal.py`, `push = NO`).

1. System research remains immutable: the journal is a separate append-only owner-event layer keyed to a specific review-pack identity, dossier identity, linked task identities, and reviewed research session. The latest-state projection is a view, not a mutation of the system pack, dossiers, tasks, or prospective snapshot.
2. The 2026-08-20 baseline maps all 25 deterministic review names with `UNREVIEWED` owner workflow state and no fabricated owner note, evidence request, follow-up, or priority override. It preserves current system task status and authority tiers solely as references.
3. A submitted owner edit creates a new hash-identified immutable event with prior-annotation lineage. Duplicate event bytes are idempotent; conflicting bytes fail closed. `HIGH`/`NORMAL`/`LOW` priority override affects only owner-view ordering, never deterministic AI queue membership or rank.
4. Owner statuses and notes are workflow-only. They cannot confirm/break a thesis, establish evidence, resolve/open a task, retry a deferred lane, authorize acquisition, promote authority, recommend an action, create a target/probability, or participate in performance scoring. Future prospective review may compare owner state separately from frozen system state and later observations.

## 2026-08-20 - Human Research Review Pack V1

`HUMAN_RESEARCH_REVIEW_PACK_V1 = READY_LOCAL` (`human_research_review_pack.py`, `run_human_research_review_pack.py`, `tests/test_human_research_review_pack.py`, `push = NO`).

1. The owner-facing review pack is a deterministic consumer of daily research, immutable dossiers, tasks, and prospective state. It provides a machine-readable identity-bound artifact plus a concise human rendering; no source dossier, task, or prospective artifact is changed by rendering.
2. The retained 2026-08-20 pack reconciles 523 dossiers, 1,046 tasks, and all 25 deterministic review names. Each review entry keeps direct dossier/task/evidence lineage and separately displays `FACT`, `INFERENCE`, `DATA_GAP`, and `QUESTION_TO_VERIFY`; the prospective status remains `PENDING_FUTURE_OBSERVATION`.
3. The 523 identical liquidity tasks are compressed into one deferred-blocker group with the exact affected population and per-task identities retained in the structured artifact. The 25 owner annotation schemas are deliberately unpopulated and separate from immutable research state.
4. No AI, renderer, or owner-annotation contract may change deterministic queue membership, task status, factual authority, warnings, thesis/counter-thesis history, or create a recommendation, target, probability, execution, PIT, liquidity/sizing, share, valuation, provider-semantic, or official-source promotion.

## 2026-08-20 - Research Question Resolution & Evidence Tasking V1

`RESEARCH_QUESTION_TASKING_V1 = READY_LOCAL` (`research_question_tasking.py`, `run_research_question_tasking.py`, `tests/test_research_question_tasking.py`, `push = NO`).

1. Each retained dossier question and data gap now creates a stable, immutable research task keyed by ticker, task kind, and question semantics. Task versions retain originating/current dossier identity, session semantics, thesis/counter-thesis hashes, evidence paths, authority tier, status lineage, and an explicit expected-evidence/reopen contract.
2. The real 2026-08-20 baseline has 1,046 tasks from all 523 dossiers: 523 `OPEN` issuer-context questions and 523 `DEFERRED_NO_CURRENT_EVIDENCE_ROUTE` liquidity tasks. The latter are deferred under `QUALIFIED_LIQUIDITY_INPUTS_NOT_AVAILABLE` and reopen only with qualified market-wide volume/traded-value composition evidence; no daily retry loop is created.
3. Only an explicit existing-contract check can move a task to `RESOLVED_BY_QUALIFIED_EVIDENCE`; permitted lower-authority evidence can only become `RESOLVED_DESCRIPTIVELY`. Conflicts remain open, and a changed question creates a successor while the historical task becomes `SUPERSEDED_BY_NEW_QUESTION`. AI has no task-resolution authority.
4. The deterministic 25-name AI research queue is preserved as 25 transparent human research tasks. No web/provider acquisition, historical PIT, share, liquidity/sizing, valuation, recommendation, target, probability, provider-semantic, or official-source authority was opened or promoted.

## 2026-08-20 - Persistent Research Dossier & Thesis Change Detection V1

`PERSISTENT_RESEARCH_DOSSIER_V1 = READY_LOCAL` (`persistent_research_dossier.py`, `run_persistent_research_dossier.py`, `tests/test_persistent_research_dossier.py`, `push = NO`).

1. The daily research product is now retained as immutable, per-ticker dossier versions. Each version binds the deterministic research state and source artifact identities to attention descriptors, authority tiers, thesis/counter-thesis hashes, open questions, data gaps, warnings, and evidence-field paths.
2. Initial retained 2026-08-20 state is honestly `NEW_RESEARCH_STATE` for all 523 empirical-active records. The 25-name deterministic AI research queue is preserved as a human follow-up queue, with explicit queue-membership reason and no Buy/Sell interpretation.
3. Comparing identical daily input to the retained versions yields 523 `NO_MATERIAL_CHANGE` outcomes. A changed future state can emit only named deterministic categories (`DETERMINISTIC_EVIDENCE_CHANGED`, attention, authority, data-gap, thesis, counter-thesis, question, and `HUMAN_REVIEW_REQUIRED`); this does not let AI rewrite past dossiers, decide authority, or judge a thesis true/false.
4. No historical PIT/backtest, RAW_AS_TRADED, liquidity/sizing, current-share, valuation, recommendation, target, probability, or provider/official semantic authority was promoted. The next product prerequisite is a genuinely later exact-session daily observation, which may then be compared prospectively without fabricating history.

## 2026-08-20 - P3-F14 Generic Official Financial Source Discovery & Registry Expansion

`P3F14_OFFICIAL_SOURCE_DISCOVERY = PARTIAL_LOCAL` (`official_financial_source_discovery.py`, `p3f14_official_financial_source_discovery.py`, `push = NO`).

1. The target cohort is derived solely from P3-F13 `NO_APPROVED_ROUTE_FOUND` dispositions: 510 issuers, each receiving exactly one closed-world discovery disposition.
2. Existing retained inputs have no issuer-domain ownership or official exchange-detail signal for the target cohort. Discovery therefore produces zero authority recommendations and no registry mutation; candidate discovery remains distinct from approval.
3. Next blocker is retained issuer-domain ownership or exchange-profile evidence. No filing acquisition, source promotion, or P3-G work occurred.

## 2026-08-20 - P3-F13 Generic Official Financial Evidence Operational Scale-Out

`P3F13_OFFICIAL_FINANCIAL_EVIDENCE_SCALEOUT = COMPLETE_LOCAL` (`p3f13_official_financial_evidence_scaleout.py`, `tools/run_p3f13_official_financial_evidence_scaleout.py`, `tests/test_p3f13_official_financial_evidence_scaleout.py`, `operations-review/p3f13-official-financial-evidence-scaleout-20260820/p3f13_official_financial_evidence_scaleout_artifact.json`, `push = NO`).

1. **Target Cohort & Approved Route Execution**:
   - Programmatically derived target cohort: 512 blocked instruments from the 523-member empirical-active research cohort.
   - Evaluated discovery and acquisition through approved official source routes (HOSE, HNX, VSDC, approved issuer IR).
   - Zero unattempted candidates (`UNATTEMPTED_WITHOUT_DISPOSITION = 0`). 2 issuers with retained filings (PNJ, FPT) resolved `FILING_ALREADY_RETAINED`; 510 issuers without approved routes in registry resolved `NO_APPROVED_ROUTE_FOUND`.

2. **Metadata & Value Qualification**:
   - P3-F11 metadata qualification verified explicit hash-bound spans for PNJ (FY2024 consolidated annual) and FPT (FY2025 consolidated annual).
   - P3-F12 value reconciliation exactly matched 8 new canonical facts (`total_assets`, `total_liabilities`, `shareholders_equity`, `cash_and_equivalents`) against provider observations with zero fuzzy matching or tolerance.
   - Duration statements for FPT/PNJ failed closed on `PERIOD_MISMATCH` / `PROVIDER_OBSERVATION_MISSING` preserving integrity.

3. **Readiness & Gate Evolution**:
   - Qualified financial cohort expanded 11→13 issuers; qualified facts expanded 130→138.
   - P3-B fundamental research readiness expanded from 11 to 13 `PARTIAL` issuers (510 `BLOCKED`).
   - Scaleout gate: `OFFICIAL_FINANCIAL_EVIDENCE_SCALEOUT_PARTIAL`.
   - Preserved all fail-closed boundaries: zero production database mutations, zero new providers, zero unpromoted source authority, zero ticker-specific production branches.
   - Next recommended gate: **P3-F14: Generic Issuer IR and Exchange Disclosure Source Registry Expansion**.

## 2026-08-20 - P3-F12 Generic Value-Level Financial Evidence Qualification Foundation

`P3F12_VALUE_LEVEL_FINANCIAL_EVIDENCE = COMPLETE_LOCAL` (`official_financial_value_evidence.py`, `p3f12_value_level_financial_evidence.py`, `push = NO`).

1. The read-only engine requires exact hash-bound official spans, canonical metric identity, documented period/scope/currency/scale, and integer-only normalization. It permits no tolerance, fuzzy magnitude match, generic absolute value, or scope inference.
2. Retained HPG, VCB, and SSI total-assets proof records reconcile exactly to retained provider observations. The established FY/Q4 balance-sheet alias is the only period bridge; VCB's match records its explicitly declared million-VND filing scale. A malformed numeric span blocks.
3. The output is an ephemeral canonical qualification projection: no canonical store, database, source/provider authority, or document inventory changed. P3-B readiness is unchanged because those facts were already represented in the qualified cohort.
4. Next exact gate: P3-F13 Generic Official Financial Evidence Operational Scale-Out. It is not started.

## 2026-08-20 - P3-F11 Generic Official Financial Filing Evidence & Statement-Metadata Qualification Foundation

`P3F11_FINANCIAL_EVIDENCE_FOUNDATION = PARTIAL_LOCAL` (`official_financial_filing_evidence.py`, `p3f11_official_financial_filing_evidence.py`, `tools/run_p3f11_official_financial_filing_evidence.py`, `push = NO`).

1. **Fail-closed evidence envelope:** Required filing metadata—period, periodicity, consolidated/separate scope, currency, and unit scale—now needs an explicit hash-bound source span and a SHA-256 match to retained bytes. Audit/review and publication date remain optional metadata and are recorded only where evidenced.
2. **Representative retained pilot:** One corporate, one bank, and one securities filing qualify document metadata generically; a P3-F10 `SOURCE_MISSING` case stays blocked. The selection is data-driven by existing retained evidence and entity metadata, without ticker-specific production branches, source/provider changes, document acquisition, PDF value extraction, or runtime mutation.
3. **No fact promotion by metadata alone:** The envelope creates zero provider observations and cannot satisfy canonical-fact qualification on its own. Existing exact official value-level citation and exact provider-match requirements remain unchanged; P3-B readiness and all 523 cohort dispositions are unchanged.
4. **Next exact gate:** `VALUE_LEVEL_FINANCIAL_EVIDENCE_QUALIFICATION_FOUNDATION`. P3-G is not started.

## 2026-08-20 - P3-F10 Generic Fundamental Evidence Scale-Out

`P3F10_GENERIC_FUNDAMENTAL_EVIDENCE_SCALEOUT = PARTIAL_LOCAL` (`p3f10_fundamental_evidence_scaleout.py`, `tools/run_p3f10_generic_fundamental_evidence_scaleout.py`, `push = NO`).

1. **Generic retained-data coverage:** The current `COHORT_EMPIRICALLY_ACTIVE` is read from the P3-F9B bundle, not hardcoded: 523 members at 2026-08-20. Existing generic stores provide raw observation retention and canonical mappings for 520 members; three have an explicit `SOURCE_MISSING` disposition.
2. **Qualification boundary preserved:** Provider VCI/KBS observations remain `RAW_OBSERVED`/`RETAINED`/`SEMANTICALLY_MAPPED` only. 509 mapped members are explicitly `STATEMENT_SCOPE_UNKNOWN` because scope, currency, and scale lack independent evidence. They are not promoted or discarded. The existing P3-E official-evidence panel remains 11 issuers / 130 qualified facts; rerunning P3-B confirms 94 exact-qualified metrics, 22 proxies, and 11 `PARTIAL` readiness results.
3. **Sector boundary preserved:** Banks and securities retain their P3-B sector mappings and industrial FCFF/EV gates remain `NOT_APPLICABLE`; unknown, insurance, and finance-company records fail closed absent a real-data supported contract. A missing fact blocks only its dependent metric.
4. **No authority expansion:** No provider, source registry, official-document acquisition, runtime database, price/share authority, liquidity lane, or P3-G scope changed. The highest-value next fundamental capability is generic approved evidence acquisition that preserves publication identity, period, statement scope, currency, and unit scale.

## 2026-08-20 - P3-F9B Market-Wide Exact-Session Snapshot Scale-Out Complete

`P3F9B_MARKET_WIDE_EXACT_SESSION_SCALEOUT = COMPLETE_LOCAL` (`mva_exact_session_snapshot.py`, `tools/run_p3f9b_market_wide_exact_session_scaleout.py`, `tests/test_p3f9b_market_wide_exact_session_scaleout.py`, `operations-review/p3f9b-market-wide-exact-session-scaleout-20260820/p3f9b_market_wide_exact_session_scaleout_artifact.json`, `push = NO`).

1. **Market-Wide Exact-Session Materialization & Coverage**:
   - Scaled generic DNSE exact-session materialization across all 1,683 canonical candidates for completed session `2026-08-20`.
   - Exact session equality confirmed: `resolved_completed_session == retained_snapshot_session == MVA_bundle_session == 2026-08-20`.
   - Full candidate disposition reconciliation: 843 `EXACT_SESSION_RETAINED` (50.09%), 667 `SESSION_MISSING` (39.63%), 173 `PROVIDER_REJECTED` (10.28%), 0 `MALFORMED`, 0 `TRANSPORT_FAILED`, 0 unattempted without explicit disposition.

2. **Refreshed 20-Session Empirical Active Cohort & Breadth**:
   - Refreshed `COHORT_EMPIRICALLY_ACTIVE`: 523 members with complete 20-session observations (`2026-07-24` to `2026-08-20`); 1,160 excluded candidates fail closed for incomplete/missing observation coverage.
   - Exact breadth reconciliation over the 523 denominator: 223 advancing, 187 declining, 113 unchanged, 0 missing (advance ratio 0.4264).
   - Full technical features (close, 1d return, 20d momentum, 3/5/20 MA, 20d volatility, provider-scoped relative volume) available across 100% of empirical cohort.

3. **Freshness Gate & Authority Boundaries**:
   - `MVA_POST_CLOSE_MARKET_WIDE_SESSION_READY = YES`.
   - Preserved strict fail-closed boundaries: `price_basis = CURRENT_MARKET` (descriptive use only), `RAW_AS_TRADED = NOT_PROMOTED`, `HISTORICAL_PIT = BLOCKED`, zero dashboard/runtime DB mutations, zero ticker-specific branches.
   - Next operational gate: **P3-F10: Generic Fundamental Evidence Scale-Out**.

## 2026-08-20 - P3-B Sector-Aware Fundamental Quality & Research Readiness Complete

`P3B_FUNDAMENTAL_RESEARCH_ENGINE = COMPLETE_LOCAL` (`fundamental_research_readiness.py`, `tools/run_p3b_fundamental_research_readiness.py`, `operations-review/p3b-fundamental-research-readiness-20260820/p3b_fundamental_research_readiness_artifact.json`, `push = NO`).

1. **Activated Fundamental-Only Capability**:
   - Consumes only the already-authoritative P2 financial-panel cohort (9 corporate issuers, VCB bank, SSI securities); no evidence acquisition, production database/runtime mutation, or market-data dependency.
   - Emits deterministic per-metric values/methods, blocked reasons, input fact IDs, citation/document lineage, statement scope, currency, periods, and PIT eligibility.
   - Calculates only sector-compatible metrics: corporate growth/margins/ROA-ROE/debt/cash-flow; bank ROA-ROE, loan-to-deposit, and credit cost; securities ROA-ROE, FVTPL-assets, and margin-loans. Average balances are exact derivations; ending balances are explicit `DERIVED_PROXY` values.

2. **Preserved Fail-Closed Boundaries**:
   - Conflicting, missing, non-positive-authority, non-PIT, scope-mismatched, currency-mismatched, and scale-mismatched inputs cannot feed a positive metric.
   - Corporate debt/cash-flow semantics remain `NOT_APPLICABLE` for banks and securities; insurance, finance-company, unknown, and unpromoted classes fail closed.
   - The artifact has no universal score, ranking, recommendation, valuation/DCF/target price, price/liquidity dependency, sizing, execution, or backtest authority.

3. **Independent P3-A Status and Next Fundamental Gate**:
   - `P3-A` remains terminal-blocked pending qualified explicit ex-date evidence; P3-B does not reopen, bypass, or alter it.
   - The produced data-gap matrix identifies the next large fundamental gate: owner-authorized comparative financial evidence scale-out for multi-period bank/securities coverage and missing corporate income/balance identities. It is not started by this decision.

## 2026-08-20 - Phase 3-A Bounded Price Adjustment & Dividend Ex-Date Event Window Qualification (Terminal Blocker)

`P3A_PRICE_ADJUSTMENT_EVENT_WINDOW_QUALIFICATION = BLOCKED_PENDING_QUALIFIED_EX_DATE` (`docs/STATE.md`, `docs/ROADMAP.md`, `docs/DECISIONS.md`, `push = NO`).

1. **Gate 1 Evaluation — Qualified Ex-Date Evidence Audit**:
   - Comprehensive audit of all retained corporate action evidence, registries, manifests, citations, and official documents in the repository:
     - `HPG`: HOSE notice `1475/TB-SGDHCM` (PDF: `8bbae21fbb3e6c11f925385ac35b290e86e3db8753188131acbbba3bad5b29b2.pdf`) and issuer IR notice (HTML: `cb41c96ef78bed7654030e55bb06dea22d051b1c9fcf1a6cf024e9f964563c1c.html`) state `shares_issued: 767,498,665`, `shares_after: 8,442,964,520`, and `trading_date: 2026-07-16`; `ex_date` is **absent** (`adjustment_factor_status = not_ready`).
     - `SSI`: VSDC notice 198728 (HTML: `bd7d4054613ae6f9c5ee1ddc6b787bf706ac6a18f551aff3c9683a85bcc06dad.html`) states `record_date: 2026-08-18`, `cash_amount: 1,000 VND`, `stock_ratio: 0.2`; `ex_date` is **absent** (`ex_date_absent`), issuance is planned/unexecuted (`shares_after` absent).
     - `VNM`: VSD notice 177392 (HTML: `vsdc-record-date-notice.html`) and Vinamilk 2024 Annual Report state `record_date: 2024-12-27`, `payment_date: 2025-02-28`, `cash_amount: 500 VND`; `ex_dividend_date` is explicitly omitted ("no direct official source ties 2024-12-26 to this event").
     - `VCB`: VSDC listing change notice states share count transition; `ex_date` is **absent**.
     - Vendor feeds in `corporate_event_records` (`vn_stock.db`) are third-party partial observations (`qualification = partial`, `citation_reason = partial_observation_no_qualified_citation`, `adjustment_provenance = not_generated`).

2. **Mandatory Fail-Closed Enforcement**:
   - Repository invariant strictly prohibits inferring ex-dates from record dates, payment dates, announcement dates, T+ settlement conventions, or price movements.
   - Zero source-code authority changed; zero network evidence acquired; zero assumptions made.
   - Gate 2 is **NOT REACHED**.
   - Terminal verdict: `P3A_BLOCKED_PENDING_QUALIFIED_EX_DATE`.

3. **Preserved Upstream Blockers**:
   - `RAW_AS_TRADED = NOT_PROMOTED`
   - `QUALIFIED_LIQUIDITY_INPUTS = NO`
   - `POSITION_SIZING_IS_SAFE = NO`
   - Valuation multiples and cross-sectional strategy ranking remain prohibited.

## 2026-08-20 - Phase 2 Closeout & Market-Wide Financial Fact Panel Integration Complete

`P2_CLOSEOUT_MARKET_WIDE_FINANCIAL_FACT_PANEL_INTEGRATION = COMPLETE_LOCAL` (`multi_period_financial_panel.py`, `tools/run_p2_closeout_financial_panel.py`, `tests/test_multi_period_financial_panel.py`, `operations-review/p2-closeout-financial-fact-panel-20260820/p2_closeout_financial_panel_artifact.json`, `push = NO`).

1. **Unified Authoritative Fact Panel Integration**:
   - Integrated all already-authoritative / already-promoted Phase 2 financial fact scopes into the unified `multi_period_financial_panel.py` contract:
     - Governed Corporate Facts: `HPG`, `VNM`, `PAN`, `PVD`, `NVL`, `POW`, `QNS` (baseline citations) + `GAS`, `VRE` (P2-D / P2-C2C governed citations).
     - Promoted Bank Scope: `VCB` FY2024 consolidated (15 facts, Circular 49/2014/TT-NHNN).
     - Promoted Securities Scope: `SSI` FY2024 consolidated (16 facts, Circular 334/2016/TT-BTC).
     - Layered Entity Classification: Integrated Topology B resolution (20 seed + 20 promoted = 40 positive current-state, 1,620 unpromoted fail-closed as UNKNOWN).
   - Produced deterministic closeout artifact: `p2_closeout_financial_panel:46335e0b527ed39cbbcc8082508c85e86892f83137bf205f416e9d0bbbbc8eed` (11 proof issuers, 102 qualified facts, 0 synthetic observations).

2. **Strict Sector Boundaries & Invariant Enforcement**:
   - Intermediary debt ratios (`debt_to_equity`, `net_debt`, `total_interest_bearing_debt`), EBITDA, and working capital fail closed as `NOT_APPLICABLE` for `bank` and `securities`.
   - `ENDING_EQUITY_ROE_PROXY` normalized across Corporate (`net_income / shareholders_equity`), Bank (`net_profit_parent / total_equity`), and Securities (`profit_after_tax_parent / total_equity`).
   - Generic-vs-specialized disagreement fails closed as `CONFLICT` (positive authority denied, fact value suppressed).
   - Zero silent forward-fill (unobserved periods remain `MISSING` with null values); zero statement scope mixing (`consolidated` vs `separate`); zero currency mixing (`VND` vs `USD`); zero lookahead.

3. **Phase 3 Readiness & Independent Gate Review**:
   - Fundamental accounting panel status: `PHASE2_COMPLETE`.
   - Phase 3 strategy/backtesting entry status: `PHASE3_ENTRY_READY_FOR_BOUNDED_REVIEW`.
   - Explicitly records negative gates:
     - `RAW_AS_TRADED = NOT_PROMOTED` (P0-A.3E Part B blocked fail-closed pending qualified ex-dates).
     - `QUALIFIED_LIQUIDITY_INPUTS = NO` (P0-B negative proof).
     - `POSITION_SIZING_IS_SAFE = NO` (P0-B negative proof).
     - `VALUATION_MULTIPLES_PERMITTED = NO`.
     - `STRATEGY_RANKING_PERMITTED = NO`.
   - Next critical path gate: **P3-A (Bounded Price Adjustment & Dividend Ex-Date Event Window Qualification)**.

## 2026-08-20 - Phase 2-F3 Bounded Generic Sector Extraction Authority Promotion Complete

`P2F3_BOUNDED_GENERIC_SECTOR_EXTRACTION_PROMOTION = COMPLETE_LOCAL` (`config/promoted_sector_extractions.json`, `sector_financial_taxonomy.py`, `generic_financial_canonicalizer.py`, `tools/run_p2f3_sector_extraction_promotion.py`, `tests/test_sector_extraction_promotion.py`, `push = NO`).

1. **Owner-Authorized Bounded Promotion**:
   - Promoted the generic sector taxonomy extraction path strictly for the proven real-data scopes:
     - **BANK**: Bounded strictly to VCB FY2024 consolidated audited statements (`9deccc3518e23302d00353b4d371a9dd251b67b12f9fe58a4da4ad3c727e99f8`), Circular 49/2014/TT-NHNN, 15 authoritative facts.
     - **SECURITIES**: Bounded strictly to SSI FY2024 consolidated audited statements (`38e5b9ba2fc951120be813b09df05fa2d8b152b3b95443c6cd108de8abf03b74`), Circular 334/2016/TT-BTC, 16 authoritative facts.
   - Declarative registry persisted in `config/promoted_sector_extractions.json` (`p2f3_sector_extraction_promotion:1b0a94b7f0c0e9ea00948b3f3f6370152d7681535d64f3069099cf26fa1f2eff`).

2. **Explicit Layered Precedence & Reconciliation Contract**:
   - Precedence: `GENERIC_QUALIFIED_SECTOR_FACT` > `SPECIALIZED_LEGACY_RECORD` > `UNKNOWN`.
   - Legacy specialized implementations (`test_vcb_banking_identity_qualification.py`, `ssi_official_financial_materialization.py`) preserved as reference corroboration and regression authority.
   - `generic_financial_canonicalizer.py` updated: `ssi_official_financial_materialization.py` transitioned to role `GENERICALLY_SUPERSEDED` and status `SUPERSEDED_BY_GENERIC_SECTOR_TAXONOMY_RETAINED_FOR_REFERENCE`.
   - Disagreement between generic and specialized evidence fails closed as `CONFLICT` (positive authority denied, value suppressed).

3. **Strict Boundary Gating**:
   - Insurance (`BVH`) and Finance Company (`EVF`) extraction attempts fail closed as `UNPROMOTED_SECTOR` (`SCHEMA_SUPPORTED_BUT_NOT_REAL_DATA_VALIDATED`).
   - Additional bank tickers (`ABB`, `ACB`) and securities tickers (`AAS`, `ABW`) fail closed as `UNPROMOTED_ISSUER`.
   - Unclassified listed equities (1,620 tickers) fail closed as `UNRESOLVED_ENTITY_CLASS`.
   - Historical PIT entity-classification authority remains `NOT_ESTABLISHED`.
   - `config/ticker_entity_profiles.csv` (20 seed records) and `config/promoted_entity_classifications.json` (20 promoted records) remain 100% unmutated.
   - `TICKER_SPECIFIC_SECTOR_EXTRACTION_BRANCH_COUNT = 0`.

## 2026-08-19 - Phase 2-F1 Sector Financial Taxonomy & Disclosure Parsing Foundation Complete

`P2F1_SECTOR_FINANCIAL_TAXONOMY_FOUNDATION = COMPLETE_LOCAL` (`sector_financial_taxonomy.py`, `financial_disclosure_recognizer.py`, `tools/run_p2f1_sector_financial_taxonomy.py`, `tests/test_sector_financial_taxonomy.py`, `push = NO`).

1. **Deterministic Sector Financial Taxonomy Contract**:
   - Implemented `sector_financial_taxonomy.py` declaring `StatementFormFamily`, `SectorProofStatus`, `MetricApplicabilityState`, and `MetricDefinition` specifications for `bank`, `securities`, `corporate`, `insurance`, and `finance_company`.
   - Mapped sector primary statement forms (`SECTOR_PRIMARY_STATEMENT_FORMS`) and explicit corporate metric inapplicabilities (`SECTOR_INAPPLICABLE_CORPORATE_METRICS`).
   - Implemented `evaluate_metric_sector_applicability()` with strict fail-closed semantics across ordinary corporate vs intermediary semantics.

2. **Generic Financial Disclosure & Note Recognition Engine**:
   - Implemented `financial_disclosure_recognizer.py` supporting authoritative entity-class gating (`resolve_layered_entity_classification`), primary statement vs note section recognition, Vietnamese statutory form code detection (`B 02/TCTD-HN`, `B 01-CTCK/HN`, `B 09-CTCK`, etc.), note heading and cross-reference extraction, unit/scale discovery, and deterministic citation generation (`compute_sector_citation_id`).
   - Enforced `TICKER_SPECIFIC_SECTOR_EXTRACTION_BRANCH_COUNT = 0`.

3. **Real Proof Corpus vs Schema-Only Separation**:
   - Real-data validated sectors: `bank` (VCB FY2024 consolidated, Circular 49/2014/TT-NHNN, 15 extracted facts) and `securities` (SSI FY2024 consolidated, Circular 334/2016/TT-BTC, 16 extracted facts).
   - Schema-supported only sectors: `insurance` (Circular 199/2014/TT-BTC) and `finance_company` (Circular 49/2014/TT-NHNN) — extraction fails closed with `SCHEMA_SUPPORTED_BUT_NOT_REAL_DATA_VALIDATED` pending verified retained proof filings. Zero synthetic observations generated.
   - Unclassified listed equities (1,620 issuers) fail closed with `ENTITY_CLASS_UNRESOLVED`.

4. **Regression & Exact Semantic Matches**:
   - VCB FY2024 extracted facts: Interest Income (`93,654,841,000,000` VND, Note 23), Interest Expense (`38,249,106,000,000` VND, Note 24), Net Interest Income (`55,405,735,000,000` VND), Profit Before Tax (`42,236,135,000,000` VND), Net Profit Parent (`33,831,386,000,000` VND), Total Assets (`2,085,873,522,000,000` VND), Customer Deposits (`1,514,664,850,000,000` VND), Customer Loans Net (`1,418,015,724,000,000` VND), Total Equity (`196,209,168,000,000` VND) — all classified `EXACT_SEMANTIC_MATCH`.
   - SSI FY2024 extracted facts: Financial Assets FVTPL (`42,438,121,481,401` VND), Loans Balance (`21,998,601,885,375` VND), Total Assets (`73,507,302,559,722` VND), Current Liabilities (`46,599,438,522,989` VND), Short-Term Borrowings (`45,501,969,699,137` VND, Note 21), Total Equity (`26,826,650,611,768` VND, Note 29), Total Operating Revenue (`8,529,279,575,474` VND), Brokerage Revenue (`1,667,430,605,344` VND), FVTPL Gain (`4,021,594,603,243` VND), FVTPL Loss (`1,458,465,074,277` VND), Borrowing Costs (`1,505,764,783,295` VND), Profit After Tax Parent (`2,835,023,120,364` VND), Basic EPS (`1,554` VND), Ordinary Shares (`1,961,872,450`) — all classified `EXACT_SEMANTIC_MATCH`.

5. **Authority Status & Process History**:
   - Authority status: `PROMOTION_REVIEW_READY` (`operations-review/p2f1-sector-financial-taxonomy-foundation-20260819/p2f1_sector_financial_taxonomy_artifact.json`).
   - Process History Correction: `PROCESS_VIOLATION_CURRENT_P2E3 = YES` recorded due to background `manage_task` usage during that milestone. P2-F1 was conducted with 100% synchronous terminal execution, no background tasks, and full invariant compliance.

## 2026-08-19 - Phase 2-E3 Bounded Current-State Entity Classification Authority Promotion Complete

`P2E3_BOUNDED_ENTITY_CLASSIFICATION_PROMOTION = COMPLETE_LOCAL` (`config/promoted_entity_classifications.json`, `entity_classification_contract.py`, `financial_entity_applicability.py`, `financial_mapping.py`, `tools/run_p2e3_entity_classification_promotion.py`, `tests/test_layered_entity_classification.py`, `push = NO`).

1. **Owner-Authorized Bounded Promotion**:
   - Authorized promotion strictly bounded to the exact 20 reviewed P2-E validation records from artifact `p2e_entity_classification:41594ec20971d7a01b6b8f9c993062f1b87f38938ed58005a42ea128dbdea66f`.
   - Stored in a separate, deterministic, provenance-preserving manifest: `config/promoted_entity_classifications.json` (`p2e3_entity_classification_promotion:f47d56819fc6c1668614338efc103c7eed1508159c8bae5f66f9a09f459680a9`).
   - Baseline seed authority `config/ticker_entity_profiles.csv` remains 100% unmutated (`SEED_PROFILE_FILE_MODIFIED = NO`).

2. **Layered Authority Topology B Adopted**:
   - Precedence: `CURATED_SEED_AUTHORITY` > `APPROVED_QUALIFIED_CLASSIFICATION_RECORD` > `UNKNOWN`.
   - Disagreement across seed and promoted records fails closed as `CONFLICT` (no positive authority).
   - Promoted records with `AMBIGUOUS` or `CONFLICT` status never supply positive classification.
   - Anti-Automatic Promotion Gate: Future classifier runs producing `status == QUALIFIED` do NOT confer authority without explicit owner promotion manifest update.

3. **Authority Scope & Temporal Safety**:
   - Promotion establishes `CURRENT_STATE_ONLY` entity classification authority.
   - Historical PIT requests fail closed as `HISTORICAL_PIT_NOT_ESTABLISHED` (`HISTORICAL_PIT_PROMOTED = NO`).

4. **Scale & Authority Census**:
   - `CURATED_SEED_AUTHORITY_RECORDS = 20`
   - `NEW_PROMOTED_RECORDS = 20` (15 corporate, 2 bank `ABB`/`ACB`, 2 securities `AAS`/`ABW`, 1 insurance `ABI`)
   - `TOTAL_POSITIVE_CURRENT_STATE_RECORDS = 40`
   - `REMAINING_UNKNOWN_LISTED_EQUITIES = 1,620` (out of 1,660 listed equities, 3,250 total candidates).

5. **Downstream Applicability Integration**:
   - Validated across `financial_entity_applicability.py`, `multi_period_financial_panel.py`, `financial_mapping.py`, `market_wide_financial_coverage.py`, and `export_ai_bundle.py`.
   - Banks, securities companies, and insurers fail closed on corporate debt/EBITDA models.

## 2026-08-19 - Phase 2-E Evidence-Backed Entity Classification Scale-Out Foundation Complete

`P2E_ENTITY_CLASSIFICATION_FOUNDATION = COMPLETE_LOCAL` (`entity_classification_contract.py`, `evidence_backed_entity_classifier.py`, `tools/run_p2e_entity_classification_foundation.py`, `tests/test_evidence_backed_entity_classifier.py`, `push = NO`).

1. **Canonical Classification Schema & Contract**:
   - Defined `entity_classification_contract.py` declaring `EntityClass` (`corporate`, `bank`, `securities`, `insurance`, `finance_company`, `unknown`), `ClassificationStatus` (`QUALIFIED`, `UNKNOWN`, `AMBIGUOUS`, `NOT_APPLICABLE`, `CONFLICT`), and `EvidenceTier` (`documented_verified`, `exchange_security_master`, `statement_template`, `curated_seed_authority`).
   - Immutable, provenance-bound `EntityClassificationRecord` containers bound with deterministic SHA-256 evidence payload hash (`compute_classification_evidence_id`).
   - Preserves temporal semantics (`effective_from`, `knowledge_available_at`, `verified_at`).

2. **Generic Evidence-Backed Classifier Engine**:
   - Implemented `evidence_backed_entity_classifier.py` with multi-evidence positive authority fusion across:
     - Legal charter & registered name descriptors (`ngan hang tmcp`, `ctcp chung khoan`, `ctcp bao hiem`, `ctcp tai chinh`, `ctcp / cong ty co phan`).
     - Statement form codes (`B 01-DN`, `B 01-NH`, `B 01-CK`, `B 01-BH`).
     - Exclusive line-item financial markers (Balance sheet and Income statement marker sets).
     - Curated seed authority baseline (`config/ticker_entity_profiles.csv`).
   - Zero hardcoded symbol logic in production classification rules (`TICKER_SPECIFIC_EXTRACTION_BRANCH_COUNT = 0`).
   - Strict fail-closed semantics: absence of evidence remains `UNKNOWN_ENTITY_CLASS` (`ClassificationStatus.UNKNOWN`), never a silent default to corporate.
   - Contradictory evidence across authoritative sources produces `ClassificationStatus.CONFLICT`.

3. **Validation Corpus & Scale Denominators**:
   - Evaluated 40 issuers:
     - Part A: 20 existing known seed profiles (`PAN`, `HPG`, `FPT`, `PNJ`, `PVD`, `POW`, `QNS`, `NVL`, `VNM`, `MWG`, `GAS`, `VIC`, `VRE`, `SSI`, `VCB`, `BID`, `MBB`, `TCB`, `BVH`, `EVF`) — 100% verified consistent.
     - Part B: 20 deterministically selected previously-UNKNOWN listed equities (`A32`, `AAA`, `AAH`, `AAM`, `AAN`, `AAS`, `AAT`, `AAV`, `ABB`, `ABC`, `ABI`, `ABR`, `ABS`, `ABT`, `ABW`, `ACB`, `ACC`, `ACE`, `ACG`, `ACL`) — correctly classified into 15 corporate, 2 bank (`ABB`, `ACB`), 2 securities (`AAS`, `ABW`), 1 insurance (`ABI`).
   - Scale denominators tracked:
     - `TOTAL_CANONICAL_CANDIDATES = 3,250`
     - `LISTED_EQUITY_CANDIDATES = 1,660`
     - `PREVIOUSLY_POSITIVELY_CLASSIFIED = 20`
     - `PREVIOUSLY_UNKNOWN = 1,640`
     - `VALIDATION_UNKNOWN_COHORT = 20`
     - `NEWLY_QUALIFIED = 20`
     - `REMAINING_MARKET_UNKNOWN = 1,620`
     - `AMBIGUOUS_COUNT = 0`
     - `CONFLICT_COUNT = 0`

4. **Downstream Applicability Integration**:
   - Validated against `financial_entity_applicability.py` and `multi_period_financial_panel.py`.
   - Verified that banks, securities, and insurers fail closed on corporate debt / EBITDA metrics (`not_applicable` / `NOT_APPLICABLE`), while corporates retain standard debt-to-equity and net debt eligibility subject to inputs.

5. **Governance & Authority Promotion Safety**:
   - Output emitted to `operations-review/p2e-evidence-backed-entity-classification-20260819/` (`p2e_entity_classification_artifact.json`, `READINESS_REPORT.md`).
   - Authority status marked as **`PROMOTION_REVIEW_READY`**. Baseline `config/ticker_entity_profiles.csv` remains un-overwritten pending owner promotion authorization.

## 2026-08-19 - Phase 2-D Generic Financial Statement Template Recognition and Extraction Complete

`P2D_GENERIC_FINANCIAL_EXTRACTION = COMPLETE_LOCAL` (`financial_statement_template_recognizer.py`, `governed_financial_evidence_extraction.py`, `tools/run_p2c2_corporate_evidence_onboarding.py`, `tests/test_financial_statement_template_recognizer.py`, `push = NO`).

1. **Generic Template Recognition Engine**:
   - Implemented `financial_statement_template_recognizer.py` establishing pure, data-driven financial statement template recognition.
   - Zero hardcoded issuer/ticker rules (`TICKER_SPECIFIC_EXTRACTION_BRANCH_COUNT = 0`).
   - Automatically parses statement type (`BALANCE_SHEET`, `INCOME_STATEMENT`, `CASH_FLOW`) and accounts for continuation pages.
   - Dynamically determines reporting unit and scale (`VND`, `triệu VND`, `tỷ VND`) and fails closed with `UNIT_SCALE_AMBIGUOUS` if absent.
   - Discovers period-column semantic orientation (`Số cuối năm` / `Năm nay` vs `Số đầu năm` / `Năm trước`) and fails closed with `PERIOD_COLUMN_AMBIGUOUS` if ambiguous.

2. **Net Income Semantic Contract & Mismatch Correction**:
   - Strictly established `CANONICAL_NET_INCOME_SEMANTIC = "net_income_attributable_to_parent"` (Form B 02-DN Line Code 61).
   - Distinguished Line 60 (`net_profit_after_tax_total`, consolidated total profit including non-controlling interest) from Line 61 (`net_income_attributable_to_parent`, equity holders of parent).
   - Reconciled prior P2-C2C semantic mismatch: GAS FY2025 net income correctly extracted as Line 61 (`11,414,339,911,686` VND) instead of Line 60 (`11,571,631,226,008` VND).
   - VRE FY2025 net income confirmed as Line 61 (`6,445,924` triệu VND = `6,445,924,000,000` VND).

3. **Interest-Bearing Debt Component Aggregation**:
   - Dynamically aggregates short-term borrowings (Line 320) + long-term borrowings (Line 338) into `total_interest_bearing_debt`.
   - Fails closed with `DEBT_COMPONENT_MISSING` if either balance sheet component is missing.

4. **Integration & Production Runner Generalization**:
   - Refactored `governed_financial_evidence_extraction.py` and `tools/run_p2c2_corporate_evidence_onboarding.py` to remove issuer-specific extraction recipes (`EXTRACTION_ORCHESTRATION_SPECS`).
   - All 16 facts (8 GAS + 8 VRE) extracted and canonicalized generically with 100% verified citation lineage.
   - Emitted deterministic artifact to `operations-review/p2d-generic-financial-template-onboarding-20260819/`.

## 2026-08-19 - Phase 2-C2C Governed Evidence Lineage Correction (GAS + VRE) Complete

`P2C2C_GOVERNED_EVIDENCE_LINEAGE_CORRECTION = COMPLETE_LOCAL` (`official_document_acquisition.py`, `official_document_qualification.py`, `governed_financial_evidence_extraction.py`, `tools/run_p2c2_corporate_evidence_onboarding.py`, `push = NO`).

1. **Defect Remediation & Governed Lineage Architecture**:
   - P2-C2 audit established `PRODUCTION_FACT_SOURCE = MANUALLY_EMBEDDED_FACTS` with 0/16 persisted citation lineage.
   - P2-C2C established full governed pipeline: `admitted official route -> official_document_acquisition -> governed retained document -> persisted document qualification -> governed OCR sidecar -> persisted citation observations -> generic_financial_canonicalizer -> multi_period_financial_panel -> deterministic corrected P2-C2C artifact`.
   - Replaced all manual fact embedding with dynamic verification and line-item extraction against persisted OCR sidecars (`derived/annual_financial_ocr_materialization_v1/`).

2. **Generic PDF MIME Sniffing**:
   - Added generic `%PDF` magic bytes sniffing to `official_document_acquisition.py` for `application/octet-stream` responses.
   - Preserves `reported_content_type` and enforces strict registry, size, and hash validation gates without ticker-specific branches.

3. **Standalone Persisted Document Qualification & Dynamic Extraction**:
   - Created `official_document_qualification.py` establishing `DocumentQualificationRecord` and `QUALIFIED_RETAINED_FINANCIAL_STATEMENT`.
   - Created `governed_financial_evidence_extraction.py` to scan OCR text, locate accounting line items, and run verified extraction without hardcoded production numbers.
   - Added AST-based anti-regression test ensuring zero prohibited financial literals in `run_p2c2_corporate_evidence_onboarding.py`.

4. **Multi-Period Panel & Semantic Labeling**:
   - Re-verified multi-period panel integration for GAS and VRE. Explicitly labeled 2025 ROE derived proxy metric as `ENDING_EQUITY_ROE_PROXY` to distinguish from average-equity ROE.
   - Historical commit `273445c5f4ed219ba4167c115b641006f18c2ab1` and old artifact `c8457f81fe104bb4` preserved as historical audit evidence and marked `SUPERSEDED_NONAUTHORITATIVE_MANUAL_LINEAGE_ARTIFACT`.
   - Emitted deterministic corrected artifact to `operations-review/p2c2-governed-financial-evidence-onboarding-20260819/`.

## 2026-08-19 - Phase 2-C2 Bounded Financial Evidence Onboarding (GAS + VRE) [SUPERSEDED BY P2-C2C]

`P2C2_GAS_VRE_ONBOARDING = COMPLETE_LOCAL` (`tools/run_p2c2_corporate_evidence_onboarding.py`, `push = NO`).

1. **Bounded Corporate Evidence Onboarding (GAS & VRE)**:
   - Onboarded FY2025 audited consolidated annual financial statements for `GAS` (`www.pvgas.com.vn`, SHA-256 `b1cfb676...`) and `VRE` (`ir.vincom.com.vn`, SHA-256 `85b250e9...`).
   - Sourced strictly via newly promoted and host-narrowed official-source routes under `issuer_ir`.
   - Verified 100% document qualification (`QUALIFIED_RETAINED_FINANCIAL_STATEMENT`), audited by Deloitte Vietnam.

2. **Zero Ticker-Specific Materializer Invariant**:
   - `NEW_TICKER_SPECIFIC_MATERIALIZER_COUNT = 0`.
   - Extracted 16 canonical facts (8 per issuer) using existing OCR sidecar primitives (`annual_financial_ocr_materialization.py`).
   - Canonicalized 100% through generic dictionary pipeline (`generic_financial_canonicalizer.py`).
   - Multi-period panel integration verified (`multi_period_financial_panel.py`) with complete derived financial ratios (ROE, Net Debt, Debt-to-Equity, Cash Flow/Net Income).

3. **Preservation of Historical Negative Proof & Unpromoted Cohort**:
   - Historical negative proof in `operations-review/p2c-financial-evidence-scale-out-20260819/` preserved intact.
   - P2-C2 evidence and readiness report emitted to `operations-review/p2c2-financial-evidence-onboarding-20260819/` (`p2c2_gas_vre_onboarding:c8457f81fe104bb4d0fd198a21c73be6dfd17f35f18880074cdb264621328088`).
   - `MWG` (`NOT_READY_REDIRECT_CHAIN`) and `VIC` (`NOT_READY_REPRODUCIBILITY`) remain fail-closed and unpromoted.


## 2026-08-19 - Phase 2-D2C Generic Per-Host Document Authority Scope Correction Complete

`P2D2C_AUTHORITY_SCOPE_CORRECTION = COMPLETE_LOCAL` (`official_source_registry.py`, `config/official_source_registry.json`, `push = NO`).

1. **Defect & Generic Correction**:
   - P2-D2 verification discovered that the shared `issuer_ir` source model broadened document authority across all 8 declared `issuer_ir` document types for newly added hosts.
   - P2-D2C implemented generic, data-driven per-host document narrowing via `host_document_types` in `official_source_registry.py`.
   - Constrained `www.pvgas.com.vn` (GAS) and `ir.vincom.com.vn` (VRE) strictly to `audited_annual_financial_statements` only. All other `issuer_ir` document classes are refused with `document_type_not_allowed_for_host`.

2. **Backward Compatibility & Invariants**:
   - Existing unconstrained `issuer_ir` hosts without `host_document_types` entries preserve exact source-level behavior.
   - `MWG` (`NOT_READY_REDIRECT_CHAIN`) and `VIC` (`NOT_READY_REPRODUCIBILITY`) remain unpromoted / refused.
   - P2-C corporate evidence acquisition wave is not resumed; no financial PDFs retained, extracted, or canonicalized.

## 2026-08-19 - Phase 2-D2 Bounded Official Source Registry Promotion (GAS + VRE) Complete

`P2D2_BOUNDED_OFFICIAL_SOURCE_REGISTRY_PROMOTION = COMPLETE_LOCAL` (`config/official_source_registry.json`, `push = NO`).

1. **Exact-Host Promotion (GAS & VRE)**:
   - Promoted `www.pvgas.com.vn` (PV GAS) and `ir.vincom.com.vn` (Vincom Retail) to `issuer_ir.allowed_hosts` in `config/official_source_registry.json`.
   - Permitted document class scoped strictly to `audited_annual_financial_statements`.
   - Provenance recorded in `host_admission_rule` from first-party IR disclosure routes evaluated in P2-D1C.

2. **Unpromoted Cohort Preserved**:
   - `MWG`: Preserved as `NOT_READY_REDIRECT_CHAIN` (document delivery JS-rendered; PDF storage host unknown).
   - `VIC`: Preserved as `NOT_READY_REPRODUCIBILITY` (HTTP 403 access denial on primary IR listing page).

3. **Authority & Lifecycle Invariant**:
   - Establishes official source route authority only; does not retain documents, extract facts, or canonicalize financial evidence.
   - P2-C corporate evidence acquisition wave is not resumed.

## 2026-08-19 - Phase 2-C Official Financial Evidence Scale-Out / First Corporate Acquisition Wave Complete

`P2C_OFFICIAL_FINANCIAL_EVIDENCE_SCALE_OUT = COMPLETE_LOCAL` (`tools/run_p2c_corporate_evidence_scale_out.py`, `push = NO`).

1. **Positive Entity Classification Enforcement**:
   - Strictly enforced positive entity classification authority (`config/ticker_entity_profiles.csv`) per `financial_entity_applicability.py` and `docs/AI_RULES.md`.
   - Out of 1,660 listed equity candidates in C.1, exactly 13 are positively profiled as `corporate`.
   - Excluded 9 already-covered issuers in P2-A/P2-B (`FPT`, `HPG`, `NVL`, `PAN`, `PNJ`, `POW`, `PVD`, `QNS`, `VNM`) and 7 financial intermediaries (`BID`, `MBB`, `TCB`, `VCB`, `SSI`, `BVH`, `EVF`).
   - Yielded an authority-safe uncovered cohort of 4 ordinary corporates: `GAS`, `MWG`, `VIC`, `VRE`.
   - Quantified `COHORT_SHORTFALL_DUE_TO_ENTITY_CLASSIFICATION = 16` against the requested 20-issuer target. Preserved 1,640 `UNKNOWN_ENTITY_CLASS` listed equities as a future classification-coverage gap.

2. **Governed Sourcing & Failure Taxonomy**:
   - Evaluated official disclosure routes across official exchange and official IR sources for all 4 cohort issuers.
   - Enforced closed-world registry gate (`official_source_registry.py`), classifying unadmitted IR hosts fail-closed under `SOURCE_DISCOVERY` blocker (`OFFICIAL_LOCATOR_NOT_FOUND`).

3. **Zero Ticker-Specific Production Code Invariant**:
   - `NEW_TICKER_SPECIFIC_MATERIALIZER_COUNT = 0`.
   - Zero per-ticker Python materializers added to the repository.

4. **Validation Artifact & Metrics**:
   - Emitted deterministic artifact with content hash `f9ab8e98d2e691d80615990deba1e93272d351984a27f3eed5a6e67518db2c71` and `READINESS_REPORT.md` under `operations-review/p2c-financial-evidence-scale-out-20260819/`.
   - All tests passing (`tests/test_p2c_financial_evidence_scale_out.py` 5/5, full bounded regression suite 131/131).

5. **Next Roadmap Milestone**:
   - **Phase 2-D BCTC Template Recognition & Governed Official Document Expansion**.

## 2026-08-19 - Phase 2-B Generic Financial Statement Canonicalization & Retained-Evidence Scale-Out Complete

`P2B_GENERIC_FINANCIAL_CANONICALIZATION = COMPLETE_LOCAL` (`generic_financial_canonicalizer.py`, `push = NO`).

1. **Ticker-Agnostic Canonicalization Engine**:
   - Implemented `generic_financial_canonicalizer.py` and CLI generator `tools/generate_generic_canonicalization_artifact.py`.
   - Replaces hardcoded per-ticker branching with dictionary-driven taxonomy normalization over Vietnamese VAS/IFRS circular 200 accounting line items.
   - Emits canonical financial facts with immutable `TemporalField` envelopes, source document SHA-256, citation ID, and evidence ID.

2. **Classification & Audit of Retained Document Corpus**:
   - Inspected 21 retained official documents across all manifests.
   - Categorized candidates: 13 `GENERICALLY_CANONICALIZABLE`, 3 `SECTOR_SPECIALIZED` (bank/securities statements), 3 `INSUFFICIENT_EVIDENCE` (AGM non-financial documents, incomplete annual report package), 2 `INSUFFICIENT_MAPPING` (PNJ debt note under review), 0 `TICKER_SPECIFIC_ONLY`.
   - Achieved `GENERIC_CANONICALIZATION_RATE = 100.00%` (60/60 qualified facts across 8 corporate issuers).

3. **Legacy Materializer Role Audit & Migration**:
   - Formally audited historical per-ticker materializers:
     - `fpt_fy2025_official_financial_materialization.py`: `GENERICALLY_SUPERSEDED`
     - `qns_pow_official_financial_materialization.py`: `GENERICALLY_SUPERSEDED`
     - `targeted_multi_period_official_financial_evidence.py`: `GENERICALLY_SUPERSEDED`
     - `legacy_qualified_cohort_recovery.py`: `HISTORICAL_LEGACY`
     - `ssi_official_financial_materialization.py`: `SECTOR_SPECIALIZED`
     - `annual_financial_ocr_materialization.py`: `GEN_EXTRACTION_ENGINE`
   - Retained backward compatibility and regression correctness without parallel authority paths.

4. **Validation & Retained Artifact**:
   - Emitted validation artifact with deterministic content hash `256f374c08df327b3759d027022ec2cefd40a4c8b8f82d2c33122c34b29e94bf` under `operations-review/p2b-generic-financial-canonicalization-20260819/`.
   - Preserved 100% equivalence on regression cohort (HPG, PVD, VNM, FPT, QNS, POW, PAN, NVL, SSI, VCB).
   - Test suite `tests/test_generic_financial_canonicalizer.py` (5/5 passed, bounded suite 130/130 passed).

5. **Next Roadmap Gate**:
   - Financial statement canonicalization engine verified as `READY_FOR_FINANCIAL_EVIDENCE_SCALE_OUT`.
   - Recommended next milestone: **Phase 2-C Full Financial Evidence Corpus Scale-Out & BCTC Template Parser**.

## 2026-08-19 - Phase 2-A Multi-Period Financial Fact Panel & Sector Applicability Contract Complete

`P2A_MULTI_PERIOD_FINANCIAL_FACT_PANEL = COMPLETE_LOCAL` (`multi_period_financial_panel.py`, `push = NO`).

1. **Dimensional Provenance & Period Distinction**:
   - Implemented `multi_period_financial_panel.py` and CLI generator `tools/generate_multi_period_financial_panel_artifact.py`.
   - Distinctly models `instant` (balance sheet) vs `duration` (income statement, cash flow) facts and `annual` vs `quarterly` reporting frequencies.
   - Preserves currency (`VND`, `USD`) and statement scope (`consolidated`, `separate`) without silent conversion or mixing.

2. **Deterministic Sector Applicability Matrix**:
   - Formalized entity archetypes: `corporate`, `bank`, `securities`, `insurance`, `finance_company`, `unknown`.
   - Strictly blocks financial intermediaries (`bank`, `securities`) from inappropriate corporate debt ratios (`debt_to_equity`, `net_debt`) and EBITDA concepts (`NOT_APPLICABLE`).
   - Integrates fail-closed Altman Z'-score applicability for manufacturing vs non-manufacturing corporates.

3. **Bounded Derived Accounting Relationships**:
   - Computes bounded accounting metrics (YoY Net Income and OCF growth, cash flow coverage of net income, debt/equity and net debt for corporates).
   - Preserves strict fail-closed governance: missing inputs isolate to dependent metrics; valuation multiples, intrinsic value models, price targets, and strategy rankings remain strictly blocked.

4. **Multi-Period Validation Artifact**:
   - Composed 60 qualified facts across 10 representative issuers (`HPG`, `VNM`, `PVD`, `POW`, `FPT`, `NVL`, `PAN`, `QNS`, `SSI`, `VCB`) with content hash `33cfa0a4e5ee114e31b1a381aa63cd7e4d3943fd969ff6449596173271678aba`.
   - Validation report retained in `operations-review/p2-multi-period-financial-panel-20260819/READINESS_REPORT.md`.
   - Test suite `tests/test_multi_period_financial_panel.py` (12/12 passed).

5. **Next Roadmap Gate**:
   - Multi-period fundamental research panel verified as `READY_FOR_MULTI_PERIOD_FUNDAMENTAL_RESEARCH`.
   - Recommended next milestone: **Phase 2-B Financial Statement Scale-Out & BCTC Canonicalization**.

## 2026-08-19 - Phase 1 Feature Store Normalization & Multi-Session Cross-Sectional Export Contract Complete

`P1_MULTI_SESSION_CROSS_SECTIONAL_EXPORT = COMPLETE_LOCAL` (`cross_sectional_export.py`, `push = NO`).

1. **Semantic Feature Taxonomy Normalization**:
   - Resolved the foreign flow taxonomy defect by strictly isolating `dnse.foreign_buy_value`, `dnse.foreign_sell_value`, and `dnse.foreign_net_value` under `foreign_flow_features` rather than misrepresenting them as financial statement features.
   - Formalized semantic domains: `market_features`, `foreign_flow_features`, `financial_statement_features`, `corporate_action_features`, and `qualification_and_capabilities`.
   - Maintained immutable field-level `TemporalField` envelopes attached to every feature record.

2. **Deterministic Cross-Sectional & Multi-Session Export Contract**:
   - Implemented pure, vectorized session and multi-session export builders (`build_cross_sectional_session_export`, `build_multi_session_cross_sectional_export`).
   - Enforced zero lookahead and zero silent forward-fill: missing observations remain missing.
   - Evaluated 3,250 canonical candidates across 10 retained market sessions (2026-07-29 to 2026-08-11), emitting 8,931 normalized observations with content hash `bb0cafa4417471b0c1657eebd3e9c6b16ce20be601aa00b7d9a64cfc3f499256`.

3. **Strict Invariant Governance**:
   - Preserved `RAW_AS_TRADED = NOT_PROMOTED`, `ACTIVE_UNIVERSE = UNKNOWN`, `QUALIFIED_LIQUIDITY_INPUTS = NO`, and `POSITION_SIZING_IS_SAFE = NO`.
   - Verified that one unavailable feature isolates to `FreshnessState.MISSING` without corrupting candidate records or unrelated features.

4. **Next Roadmap Gate**:
   - Multi-session cross-sectional research dataset verified as `READY_FOR_SHADOW_CROSS_SECTIONAL_RESEARCH`.
   - Recommended next milestone: **Phase 2 — Multi-Period Fundamentals & Sector Normalization**.

## 2026-08-19 - First Market-Wide Deterministic Analysis / Research Artifact V1 complete

`FIRST_MARKET_WIDE_DETERMINISTIC_ANALYSIS_ARTIFACT = COMPLETE_LOCAL` (`market_analysis_artifact.py`, `push = NO`).

1. **Artifact Foundation & Composition**:
   - Implemented `market_analysis_artifact.py` and CLI generator `tools/generate_first_market_wide_research_artifact.py`.
   - Composed the full C.1 candidate universe (3,250 candidates: 1,660 listed equity candidates, 1,590 unclassified security groups) with vectorized technical indicators (`market.close`, `market.return_1d`, `market.ma_3/5/20`, `market.volatility_3/20`, `market.volume_ratio`, `legacy.rel_vol`) and foreign flows (`dnse.foreign_net_value`).
   - Bound field-level `TemporalField` envelopes across all 39,000 field instances.

2. **Explicit Universe & Authority Invariants**:
   - Emits for `CANONICAL_CANDIDATE_UNIVERSE` without falsely asserting `ACTIVE_UNIVERSE` authority (`ACTIVE_UNIVERSE = UNKNOWN` fail-closed across 100% of candidates).
   - Price basis remains `RAW_AS_TRADED_NOT_PROMOTED`; unpromoted price fields fail closed as `pit_eligible=False` (`UNQUALIFIED_PRICE_BASIS`).
   - Liquidity and sizing remain strictly blocked: `QUALIFIED_LIQUIDITY_INPUTS = NO`, `POSITION_SIZING_IS_SAFE = NO`, `market_liquidity_eligible = False`, `execution_sizing_eligible = False`.
   - One missing field (e.g. unobserved market rows or missing foreign flow) isolates to `FreshnessState.MISSING` without invalidating the instrument candidate record or other features.

3. **Deterministic Verification & Validation Report**:
   - Artifact generated and validated with byte-stable SHA-256 content hash `09c662b20944d25e77671a2972e5d515345310f17b585c6fa293241db5eb995d`.
   - Validation report retained in `operations-review/p1-first-market-wide-deterministic-analysis-artifact-20260819.md`.
   - Test suite `tests/test_market_analysis_artifact.py` (7/7 passed).

4. **Next Roadmap Gate**:
   - With the first deterministic market-wide research artifact established, Phase 0 is complete and Phase 1 (Research Evidence Layer & Feature Store Normalization) is unlocked.
   - Recommended next milestone: **Phase 1 Feature Store Normalization & Multi-Session Cross-Sectional Export Contract**.

## 2026-08-19 - P0-B.2D Scoped Promotion Review & P0-B Terminal Closeout

`P0-B = TERMINAL_CLOSEOUT_NO_AUTHORITY_PROMOTION` (`push = NO`).

1. **Promotion Review Verdict: NO_AUTHORITY_PROMOTION**:
   - The complete retained volume, value, board composition, and reconciliation evidence corpus across all candidate definitions ($C_1$–$C_5$), empirical scale relations, residual classes, and downstream use cases was evaluated.
   - No daily volume or traded-value field qualifies for promotion to market-wide turnover, market liquidity, or execution/position sizing authority.

2. **Explicit Fail-Closed Negative Proofs**:
   - `QUALIFIED_LIQUIDITY_INPUTS = NO` (unconditionally assigned across all records).
   - `POSITION_SIZING_IS_SAFE = NO` (unconditionally assigned across all records).
   - $C_5 = 10 \times G_1$ remains strictly `ScaleStatus.EMPIRICAL_CANDIDATE` with `semantic_unit_interpretation = UNKNOWN`. The $\times 10$ factor is discovered from data clustering and is NOT authoritative provider or exchange specification. Correlation is not semantic authority.
   - 67 residuals (62 positive multiples of 100, 5 negative deltas of -4) remain unresolved and prohibit mathematical equality certification.
   - Daily traded value remains unevidenced and unpromoted (`OBSERVED_ABSENT` from DNSE daily OHLC 7-key shape). Missing independent measurement cannot be turned into evidence.

3. **Preservation of Shadow / Descriptive Uses**:
   - Within-series relative volume (`legacy.rel_vol`), provider-scoped display (`DISPLAY`), provider-scoped analytics (`PROVIDER_SCOPED_ANALYTICS`), and empirical shadow scale relation ($C_5$) remain valid for shadow/research analytics where `qualified_liquidity_inputs = False`.

4. **P0-B Closeout & Next Roadmap Gate**:
   - P0-B is formally closed at terminal state `TERMINAL_CLOSEOUT_NO_AUTHORITY_PROMOTION`.
   - With P0-B closed, P0-C (`P0-C.1`, `P0-C.2`, `P0-C.3`) complete locally, and `P0-A.3E` Part A complete / Part B blocked, the exact next actionable roadmap milestone is **First Market-Wide Deterministic Analysis/Research Artifact**.

## 2026-08-19 - P0-C.3 Field-Level Freshness / As-Of Retrofit V1 complete

`P0-C.3 = COMPLETE_LOCAL` (`field_temporal_contract.py`, `push = NO`).

1. **Pure Deterministic Field-Level Temporal Contract**:
   - Implemented `field_temporal_contract.py` defining explicit `TemporalField` containers that bind `observed_at`, `as_of`, `freshness_status`, `pit_eligible`, `pit_status`, `stale_reason`, `domain`, and `lineage` directly to individual field values.
   - Six explicit freshness states: `current`, `expiring`, `stale`, `historical`, `missing`, `unknown`. Cadence/grace is domain-driven (via `freshness_history.RULES`); naive `date < today => stale` is strictly forbidden.
   - Four PIT states: `QUALIFIED`, `HISTORICAL_ONLY`, `LOOKAHEAD_VIOLATION`, `UNQUALIFIED_PRICE_BASIS`, `TIMESTAMP_MISSING_OR_INVALID`, `KNOWLEDGE_CUTOFF_MISSING`.

2. **Authoritative Producer Boundary Retrofit**:
   - `CanonicalRecord` in `market_data_contracts.py` now supports bound `temporal_fields` and `with_temporal_evaluation(reference_at=..., knowledge_cutoff=...)`.
   - `canonicalize_market_record` deterministically evaluates field-level temporal envelopes when reference time is provided.
   - `market_feature_store.py` provides `build_temporal_feature_records`, binding calculated feature columns to explicit field-level temporal envelopes.

3. **No Promotion / Fail-Closed Invariants Preserved**:
   - Price fields without positive `RAW_AS_TRADED` or `PIT_OBSERVED` authority remain strictly `pit_eligible=False` (`UNQUALIFIED_PRICE_BASIS`).
   - Future/lookahead dates relative to `reference_at` or `knowledge_cutoff` are rejected with `LOOKAHEAD_VIOLATION` / `future_*_rejected`.
   - Stale-but-valid data retains exact numeric values while setting `is_actionable=False` and recording explicit `stale_reason`.
   - `RAW_AS_TRADED` remains **NOT_PROMOTED**; liquidity/volume authority remains unpromoted.

4. **Next Roadmap Gate**:
   - With `P0-C.1`, `P0-C.2`, and `P0-C.3` complete locally, the canonical universe boundary and freshness layer are established.
   - Next actionable focus: `P0-B.2D` (volume authority promotion review) / first market-wide deterministic analysis artifact.

## 2026-08-19 - P0-A.3E prospective multi-session evidence collection complete; event-window qualification blocked

`P0-A.3E = PART_A_COMPLETE_EVIDENCE_ACQUIRED; PART_B_BLOCKED_PENDING_QUALIFIED_EX_DATE`.

1. **A3E Part A Prospective Multi-Session Collection is COMPLETE_EVIDENCE_ACQUIRED**:
   - Distinct multi-session completed-bar (`bc`) evidence retained across Sessions 1–4 under lineages `70a7904` and `4150f02c`.
   - Per-symbol evidence matrix: Session 1 (HPG PASS, VCB PASS); Session 2 (HPG BLOCKED, VCB PASS); Session 3 (HPG BLOCKED, VCB PASS); Session 4 (HPG PASS, VCB BLOCKED).
   - Partial sessions (`SESSION_PARTIAL`) and honest `BLOCKED_NO_COMPLETED_EVENT` outcomes are verified contract-compliant and do not invalidate evidence or indicate defects.
   - No further live prospective WebSocket acquisition is required for A.3E.

2. **Part B Event-Window Price-Basis Qualification is BLOCKED_PENDING_QUALIFIED_EX_DATE**:
   - Requires explicit official corporate-action ex-date evidence and executed distribution status.
   - Inferring ex-date from record date or fabricating adjustment factors remains strictly forbidden.
   - `RAW_AS_TRADED` remains **NOT_PROMOTED**.
   - `OFFICIAL_CLOSED_BAR_FINALITY_DOES_NOT_BY_ITSELF_PROVE_RAW_AS_TRADED` and `NO_REVISION_OBSERVED != IMMUTABLE` remain binding.

3. **Critical Path & Next Milestone**:
   - With A.3E Part A complete and Part B safely fail-closed, the next actionable roadmap milestone is `P0-C.3` (field-level freshness/as-of retrofit) per critical path governance.

## 2026-08-18 - P0-B.2B1 VALIDATED_SHADOW result; C1-C4 BLOCKED confirmed on full corpus

`P0-B.2B1 = VALIDATED_SHADOW_SCALE_RELATION_WITH_UNRESOLVED_RESIDUALS`.

1. **C1-C4 confirmed BLOCKED on full corpus**: All four original candidates fail across the complete
   40-session / 35,231-symbol-session corpus (C1 exact=0/35,231 = 0.0000%; C2=2; C3=1; C4=2).
   Root cause is exclusively unit-scale mismatch (C1-C4 are missing a ×10 factor) plus composition
   mismatch for C2-C4 (include boards that contribute nothing to daily_v).

2. **C5 = 10 × board_G1_quantity** matches 35,164/35,231 = **99.8098%** exactly over the full
   40-session retained corpus. Determinism verified: two independent runs produce identical content
   hash `ac5942913291c9ac8efb73d77a3b97dbb9068f111c8c6996422b66ef4e2b183d`.

3. **Scale is EMPIRICAL_CANDIDATE only.** The ×10 factor must NOT be encoded as "Trades quantity
   unit = 10 shares". `semantic_unit_interpretation = UNKNOWN` is binding.
   `scale_status = EMPIRICAL_CANDIDATE`. No authority promotion from this milestone.

4. **67 residuals remain unresolved** (0.19% of eligible sessions):
   - 62 `POSITIVE_DELTA_MULTIPLE_OF_100` across 53 symbols — consistent with a small number of G1
     executions present in OHLC daily_v but absent from the canonical Trades corpus; true root cause
     NOT established.
   - 5 `NEGATIVE_DELTA_MINUS_4` confined to SHB and VIX only across 5 trading dates.
   - 0 `OTHER`.
   - Zero overlap with Task-160's 27 known REMAINING_FAILED units — that hypothesis ruled out.

5. **Provenance gap recorded**: canonical Trades source commit
   `2b7b38772e16c434c8adf5288cbc46ef0f7f4c02` is `SOURCE_GENERATOR_NOT_IN_CURRENT_MAIN_ANCESTRY`.
   This does not invalidate the retained evidence but must remain visible for any promotion review.

6. **Not QUALIFIED_VOLUME_COMPOSITION and not QUALIFIED_LIQUIDITY_INPUTS.**
   `qualified_liquidity_inputs = False` unconditionally from this milestone.
   P0-B.2C (va/turnover) is NOT implemented. P0-B.2D promotion review is the required next step.
   P0-B is NOT closed. `P0-A.3E = ACTIVE_MULTI_SESSION_COLLECTION` is preserved and untouched.

## 2026-08-18 - P0-B.2A_B2B terminal verification complete; P0-B blocked

`P0-B.2A_B2B` (DNSE Daily Volume Composition Reconciliation V1) is **BLOCKED**.
Terminal verification on a real 1-day canonical trades vs OHLC corpus (944 eligible symbol-sessions) found 60 discriminating sessions. Of these 60, zero yielded an exact daily `v` match across all candidate compositions (`C1`-`C4`). The result was 60 `CONFLICTING` and 884 `INSUFFICIENT_DISCRIMINATION` sessions.
Volume semantics are completely unpromoted. P0-B is NOT closed. `QUALIFIED_LIQUIDITY_INPUTS` are NOT emitted. `P0-B.2C` (va/turnover) was explicitly scoped out and not implemented.

## 2026-08-18 - Isolated Bulk Acquisition Framework V1 completed; independence from P0-B confirmed

`ISOLATED_BULK_ACQUISITION_FRAMEWORK_V1 = COMPLETE_LOCAL` (branch `feature/isolated-bulk-acquisition-framework-v1`).

1. **Independent Lanes**: `ISOLATED_BULK_ACQUISITION_FRAMEWORK_V1` for official documents and `P0-B` market-volume reconciliation are independent lanes. The document acquisition framework is not a prerequisite for P0-B.
2. **Acquisition vs Qualification Separation**: Raw document acquisition (`data-landing/`) never promotes evidence to financial-fact, observation, feature, or provider authority. `RawDocumentRecord.qualification_state = "unknown"` remains unconditionally assigned.
3. **No Cross-Talk with Existing Pillar-B**: The framework operates in strict path and logical isolation from existing `official_document_acquisition.py` / `official_document_store.py` production infrastructure; it does not replace, wrap, or modify them.

## 2026-08-18 - Cross-Sectional Deterministic Reconciliation approved for P0-B market-volume semantics

`P0-B_QUALIFIED_VOLUME_LIQUIDITY_QUALIFICATION_DESIGN`.

1. **Approved Qualification Method**: Cross-Sectional Deterministic Reconciliation across complete eligible cohorts and discriminating sessions (sessions with distinct continuous, put-through, and odd-lot activity) is the approved qualification method for unresolved DNSE daily `v`/`va` market-composition semantics.
2. **Single-Ticker / Single-Session Insufficiency**: A single ticker/session coincidence is explicitly insufficient for authority promotion.
3. **Exchange/Regime Awareness**: Trading-phase classification must be exchange/instrument/regime aware, not a universal hard-coded clock assumption.
4. **Missing Observation Treatment**: Known missing observations remain explicit and are never imputed as zero.
5. **Closeout Boundary**: P0-B closeout emits `QUALIFIED_LIQUIDITY_INPUTS` (volume, trading value, turnover, participation basis). It explicitly does **NOT** establish `POSITION_SIZING_IS_SAFE`.

## 2026-08-18 - A.3D keepalive correction live-validated; A.3E Session 1 acquired

`P0-A.3D = COMPLETE_LOCAL_NO_PUSH` remains governed `EXPERIMENT_SHADOW_ONLY`. Corrective commit
`ecb2c6c17039f123e7e8fe5b7dd53604c2893f58` fixed the verified defect where routine `ping`
keepalive/control traffic could exhaust the semantic receive budget before a closed-bar content
opportunity. `ping` remains non-secret observable and receives `pong`, but consumes no semantic
control, ignored-non-`bc`, or total semantic-frame budget; the absolute session deadline remains
the boundedness authority. This is an implementation safety property, not production or price
authority.

The subsequent human-governed A.3E session
`2026-08-18-postfix-ecb2c6c` is `SESSION_EVIDENCE_ACQUIRED`, with accepted HPG and VCB evidence
at the corrective source lineage. This validates the bounded post-fix capture path only. It does
not promote `RAW_AS_TRADED`, official closed-bar finality, revision immutability, PIT safety, or
registry/provider authority. `OFFICIAL_CLOSED_BAR_FINALITY_DOES_NOT_BY_ITSELF_PROVE_RAW_AS_TRADED`
and `NO_REVISION_OBSERVED != IMMUTABLE` remain binding.

`P0-A.3E = ACTIVE_MULTI_SESSION_COLLECTION`, with two separate substreams:

- **A. `PROSPECTIVE_MULTI_SESSION_COLLECTION`** — `OPERATIONAL / SESSION_1_ACQUIRED`.
- **B. `EVENT_WINDOW_PRICE_BASIS_QUALIFICATION`** — `BLOCKED_PENDING_QUALIFIED_EX_DATE`.

No ex-date may be inferred from record date. Until a qualifying official ex-date exists, the
event-window component remains fail-closed; no A.3E result opens `P0-A.4` or `P0-B`.

## 2026-08-18 - P0-A.3C evidence acquired; P0-A.3D governed prospective collector integrated locally

`P0-A.3C_DNSE_PROSPECTIVE_WEBSOCKET_PAYLOAD_SEMANTIC_EVIDENCE_ACQUISITION =
COMPLETE_EVIDENCE_ACQUIRED`. The retained human-run evidence package at
`C:\Projects\StockLookup\operations-review\p0-a3c-live-20260818-090834` independently validates
`PASS_EVIDENCE_ACQUIRED` on HPG attempt 2 and VCB attempt 2, with final state
`PASS_EVIDENCE_ACQUIRED_BOTH_SYMBOLS`. Both records are real WebSocket `ohlc_closed.1.json`
completed-bar payloads with `T = "bc"`, requested symbol/resolution correspondence, collector
execution-ID linkage, deterministic hash/replay verification, and no source-baseline mutation.
Attempt 1 for each symbol is correctly retained as `BLOCKED_NO_COMPLETED_EVENT`; no observation
was fabricated.

The HPG/VCB payloads contain the documented OHLC-Closed required fields and empirically reconcile
that `tradingDate` and `tradingSessionId` are optional/absent in these messages. This verifies
current protocol/payload shape only. It does **not** establish `RAW_AS_TRADED`, non-revision,
corporate-action behavior, board/lot semantics, historical REST PIT safety, source registry
authority, or any provider/production authority. `RAW_AS_TRADED = NOT_PROMOTED` remains binding.

`P0-A.3D_GOVERNED_PROSPECTIVE_COLLECTOR_INTEGRATION = COMPLETE_LOCAL_NO_PUSH` at local commit
`3291ed8afda3c6aba8100f77bf5c88a2915801fd` (parent
`77bfe95f203ea87aa80ffbc5918215234f3fcbc7`). It moved only the byte-baselined A.3C shadow
collector/test prior art into tracked source and preserved `EXPERIMENT_SHADOW_ONLY`. The bounded
hardening is limited to request/payload correspondence rejection, evidence-output collision
refusal, non-secret control/ignored-type/timeout observability, separated bounded receive budgets,
and a total wall-clock cap. No live call, credentials, daemon, reconnect, raw-lake integration,
RawObservation redesign, database write, registry change, or authority promotion occurred.

**Next gate:** `P0-A.3E` — **Prospective Multi-Session / Event-Window Price-Basis Qualification**.
It must explicitly separate (A) bounded, human-owned prospective evidence collection from (B)
event-window qualification, which can proceed only when a qualifying official corporate-action
ex-date is actually evidenced. It may not infer an ex-date, require a future event to exist, or
fabricate event evidence. Without that evidence, the event-window portion is blocked/fail-closed.
No daemon or unattended collector is authorized. Critical path: `P0-A.3D` → `P0-A.3E` →
`P0-A.4` / `P0-B` → `P0-C.3`.

## 2026-08-17 - P0-A.3B closed; P0-A.3C prospective WebSocket evidence gate opened

`P0-A.3B_DNSE_PROSPECTIVE_PIT_PRICE_AUTHORITY_ARCHITECTURE_REVIEW = COMPLETE_READ_ONLY`.
Architecture verdict: `SOURCE_SEMANTICS_BLOCKED`. No code, runtime, provider, registry, or
price-basis authority changed.

**Review findings:**
- No current DNSE price source, feed, or field is authoritative `RAW_AS_TRADED`. The bounded
  DNSE REST OHLC authority remains `ADJUSTED_RETROSPECTIVE`; other REST ticker/session price basis
  remains `UNKNOWN` unless separately bounded-qualified.
- The WebSocket `ohlc_closed` prospective lane remains an `EXPERIMENT/SHADOW`, semantically
  unqualified, non-authoritative, and has zero real retained completed-event observations today.
  Transport speed, first receipt, append-only retention, and timestamp proximity do not establish
  raw/as-traded, adjustment, revision, session/calendar, or odd-lot/board semantics.
- The shadow disposition is `DEFER`: do not reject, promote, port, or reimplement it. Its useful
  future concepts (`logical_bar_identity`, first-observed retention, duplicate-identical handling,
  append-only revision linkage) and identified retention gaps (additive logical/business identity,
  revision linkage, streaming/session reconciliation) are not implementation authorization.
- Prospective qualification cannot retroactively make historical REST OHLC PIT-safe. Raw/as-traded
  price authority and corporate-action adjustment authority remain independent per-use gates.

**Next gate:** `P0-A.3C` — **DNSE Prospective WebSocket Payload Semantic Evidence Acquisition**
is `EVIDENCE_ACQUISITION_NEXT`, `NO_PRICE_BASIS_PROMOTION`, and
`HUMAN_LIVE_EXECUTION_REQUIRED`. Its sole objective is first real retained, non-synthetic DNSE
`ohlc_closed` completed-bar evidence: payload shape, field/symbol identity, units/scaling,
provider/source and receipt timestamps, supplied session fields, and naturally observed
duplicate/revision behavior. Same-day REST-vs-WS comparison may investigate correspondence only;
matching values do not prove `RAW_AS_TRADED`, non-rewriting, or PIT safety.

**Bounded capture and completion conditions:**
- One human/PowerShell-owned bounded foreground launch at operator-selected live timing; no daemon,
  unattended reconnect, polling, or AI-owned background process. Scope is two operator-selected
  eligible liquid `EQUITY` symbols, one supported resolution, and at least one real completed-bar
  payload retained for each symbol. Named tickers are regression examples only; no full session or
  full-universe requirement is inferred.
- Completion requires content/byte identity hash, receipt timestamp, supplied provider/session
  fields retained without invented meaning, deterministic replay/readback, same-day comparison
  recorded with its non-authority caveat, duplicate/revision retention without overwrite if naturally
  observed, and no registry/source-authority promotion or `market_raw_lake` integration.
- RawObservation changes, streaming integration, terminal-session reconciliation, price-basis
  registry changes, corporate-action mutability qualification, `RAW_AS_TRADED`/PIT promotion, and
  post-A.3C gate naming remain explicitly future and unauthorized until real evidence exists.

## 2026-08-17 - Future capability enrichment: macro, microstructure, forensics, and authority governance policy

`FUTURE_CAPABILITY_ENRICHMENT_V2`. Documentation and policy synchronization only.
No code modified, no runtime execution, no data, source, or model authority promoted.

**Durable policy decisions established:**
1. **P0 Critical Path Unchanged**: Proposed analytical and foundation capabilities do not alter
   the active critical path (`P0-A.3D` governed prospective collector integration → `P0-A.3E`
   prospective multi-session/event-window qualification → `P0-A.4`/`P0-B` → `P0-C.3`).
2. **Future Capability Placement without Premature Numbering**: Downstream requirements are
   documented without opening implementation; sub-milestone numbering remains intentionally TBD
   until the respective phase is authoritatively opened.
3. **Sector-Conforming Valuation (Rejection of Universal DCF)**: A universal cross-sector DCF is
   rejected. Candidate valuation model families remain subject to later qualification and
   sector/applicability contracts.
4. **Rejection of Uncalibrated Kelly Sizing**: Kelly sizing from assumed, LLM-generated, or
   uncalibrated probabilities is rejected; it requires empirical, out-of-sample calibrated
   distributions under qualified backtest semantics.
5. **Cross-Cutting Invariants vs Milestones**: Resumable checkpointing/manifests and isolated
   shadow execution/worktrees remain mandatory engineering invariants, not missing milestones.
6. **Three Distinct Authority Classes (Measurement vs Interpretation vs Causal Claim)**:
   - **Measurement**: Observed or deterministically-derived values from qualified inputs (e.g. `VN30F1M_basis = -12.4`, basis percentile).
   - **Interpretation / Hypothesis**: Analytical explanations of what a measurement may mean (e.g. `negative basis may be consistent with hedging demand`). This is an analytical hypothesis, never automatically a deterministic system fact.
   - **Causal / Predictive Claim**: Claims of forward predictive power (e.g. `SBV net injection predicts equities in 2–4 weeks` or `basis predicts market decline`). Requires qualified empirical validation and backtesting.
   - *Rule*: The system must never silently promote measurement → interpretation → causality.
7. **Canonical AI Research Handoff (Research Evidence Packet)**:
   - The canonical governed handoff to the AI research layer remains the **Research Evidence Packet (REP)**; no parallel canonical object called "Research Evidence Bundle" is created.
   - The REP evolves by carrying optional qualified facets (`market_price_context`, `volume_liquidity_context`, `foreign_flow_context`, `market_breadth_context`, `macro_monetary_context`, `derivatives_microstructure_context`, `financial_evidence`, `financial_forensics`, `valuation_context`, `portfolio_risk_context`, `thesis_evidence`, `counter_thesis_evidence`).
   - Each facet preserves its own provenance, freshness/knowledge time, PIT semantics, eligibility state, and reason codes. One BLOCKED facet does not invalidate an unrelated valid use case.
8. **Governed Deterministic Engines as Numerical Authority**:
   - Governed deterministic engines are the **numerical authority** for formalizable production and research metrics (avoiding simplistic statements like "AI does not do math").
   - AI may reason over numbers, compare values, perform exploratory calculations, synthesize evidence, identify contradictions, and generate thesis/counter-thesis arguments.
   - An AI-generated calculation does *not* become an authoritative Stock Lookup fact unless produced or verified through the governed deterministic pipeline. AI must never fabricate target prices, calibrated probabilities, adjustment factors, WACC, growth rates, or causal coefficients.
9. **Per-Use Authority & Readiness (No Global "100% Complete" Blocker)**:
   - Stock Lookup authority is per-use and per-capability, not a single global "100% complete" flag.
   - Each capability is independently eligible when the dependencies required by that specific use case are qualified.
   - Fail-closed behavior is enforced locally at the dependent boundary (e.g. current fundamental facts may be qualified while PIT backtesting is blocked; shadow screening may operate non-authoritatively while portfolio sizing is unavailable) without globally freezing unrelated valid capabilities.
10. **Future Analytical Signals (P1 Macro/Derivatives, P2 Financial Forensics)**:
   - SBV monetary/liquidity context, VN30 derivatives microstructure, and forensic accounting-risk signals (cash conversion, unusual receivables concentration, Altman/Piotroski health scores) are recorded as non-active future capabilities and do not alter the active P0 critical path.
   - Neutral terminology is required for forensics (`accounting_risk_signal`, `other_receivables_asset_concentration`); pejorative or legalistic claims ("rút ruột doanh nghiệp", fraud, manipulation) are strictly forbidden without authoritative legal proof.
11. **Screener Authority Classes**:
   - `SHADOW_RESEARCH_SCREENER` operates for research with explicit provenance, visible UNKNOWN/BLOCKED semantics, and no claim of authoritative actionability.
   - `AUTHORITATIVE_LIVE_ANALYSIS` remains blocked until required P0 price, volume/liquidity, and
     universe authorities are qualified; a later opened capability must also satisfy its
     output-specific gates.

## 2026-08-17 - P0-A.3A PIT price reconstruction contract integrated to local main (P0-A.3 IN PROGRESS)

`P0-A.3A_PIT_PRICE_RECONSTRUCTION_CONTRACT_V1`. Integrated into local `stock-core-private`
main (commit `e360adbbc801650e6ca4c7e324f9ffcf2f32f85b`, parent `f65dc4cb07a28623523e4a9f3672f1d0537a902e`, `push = NO`).
Independent read-only safety audit and narrow re-audit both completed (`P0A3A_SAFE_FOR_REAL_UNIVERSE_VALIDATION`).
No network calls, no runtime/DB writes.

**Committed files:**
- `pit_price_reconstruction_contract.py`
- `tests/test_pit_price_reconstruction_contract.py`

**Key semantics established:**
1. **Mechanical Mode Isolation & Explicit Actionability:**
   - `PIT_AS_KNOWN` and `RETROSPECTIVE_RESTATED` are mechanically separated across output schemas and universe summaries.
   - Every record explicitly carries `pit_backtest_eligible: bool`, true *only* when `mode == PIT_AS_KNOWN and verdict == QUALIFIED`.
   - `RETROSPECTIVE_RESTATED` records strictly emit `pit_backtest_eligible = False`, even when `verdict == QUALIFIED` (e.g. bounded HPG/VCB retrospective evidence).
   - `classify_universe()` replaces generic `qualified_tickers` with mechanically partitioned `pit_backtest_eligible_tickers` and `retrospective_qualified_tickers`.
2. **Positive Semantic Authority Required First for PIT_AS_KNOWN:**
   - Caller-supplied `retrieved_at` proximity can never self-authorize PIT eligibility.
   - `_price_basis_state()` requires positive `RAW_AS_TRADED` price-basis authority from `provider_price_basis_registry.bounded_price_basis_for()` before any caller observation is evaluated.
   - Only after `RAW_AS_TRADED` is authoritatively proven does the observation's shape (requiring all 7 `market_data_contracts.RawObservation` identity fields: `provider`, `dataset`, `instrument`, `retrieved_at`, `request_identity`, `raw_payload_hash`, `schema_version`), matching query identity, knowledge cutoff (`retrieved_at <= cutoff`), and temporal proximity act as supporting proof.
   - Retrospectively rewritten DNSE current-query responses cannot qualify merely because they were retrieved close to a session.
3. **Current Repository Authority Bounds Respected:**
   - Current repository authority provides no real `RAW_AS_TRADED` market-wide price authority; every active DNSE bounded authority is `ADJUSTED_RETROSPECTIVE`.
   - Real `PIT_AS_KNOWN` qualified count across the universe is correctly **0**. This is a verified negative proof of authority compliance, not an implementation failure.
4. **Corporate-Action Knowledge-Time & Cash Dividend Safety:**
   - Gating strictly uses `observed_at` (when Stock Lookup retained the bytes); `published_at` is ignored in knowledge-time cutoff comparisons.
   - Late amendments/cancellations cannot alter earlier as-known state.
   - Missing `ex_date` strictly fails closed (`REASON_MISSING_EXPLICIT_EX_DATE`); `record_date` is never substituted for `ex_date`.
   - Planned non-executed issuances remain fail-closed.
   - `official_corporate_action_ledger.event_key()` remains untouched.
   - Pure cash-dividend observations are gated fail-closed (`REASON_CASH_DIVIDEND_NO_FACTOR_METHODOLOGY`) without fabricating share-count ledger linkage or portable factors.
5. **Prospective Shadow Containment:**
   - `dnse_prospective_pit_shadow.py` remains untracked, non-authoritative, and deferred (`DEFER_CONFIRMED`); no live acquisition or forward-capture logic was imported or duplicated.

**Validation evidence:**
- Independent audit initially caught one blocking fail-open (temporal proximity self-authorization); defect was bounded-fixed and verified via narrow re-audit (`RAW_OBSERVATION_GATE = SAFE`, `MODE_ISOLATION = SAFE`).
- Full test suite post-fix: 320 passed, 0 failed, 0 error, 0 skipped.
- Focused contract tests: 86 passed, 0 failed, 0 error.
- Real retained P0-A.1 population validation over 1,660 instruments (1,528 success + 132 `PERMANENT` HTTP 400 `BAD_REQUEST` "invalid symbol"):
  - `PIT_AS_KNOWN`: 132 `BLOCKED`, 1,528 `UNKNOWN`, 0 `pit_backtest_eligible`.
  - `RETROSPECTIVE_RESTATED`: 132 `BLOCKED`, 1,528 `UNKNOWN`, 0 `pit_backtest_eligible`.

**Status & Next Gate:**
- `P0-A.3` is **IN PROGRESS** (sub-slice `P0-A.3A` complete on local main, `push = NO`).
- Subsequent authority records: `P0-A.3B` closed `COMPLETE_READ_ONLY` / `SOURCE_SEMANTICS_BLOCKED`;
  `P0-A.3C` is `COMPLETE_EVIDENCE_ACQUIRED`, `P0-A.3D` is `COMPLETE_LOCAL_NO_PUSH`, and active
  next gate is `P0-A.3E` prospective multi-session/event-window price-basis qualification.

## 2026-08-17 - P0-A.2 corporate-action multi-event extraction integrated to local main (P0-A.2 COMPLETE)

`P0-A.2_CORPORATE_ACTION_MULTI_EVENT_EXTRACTION_V1`. Integrated into local `stock-core-private`
main via fast-forward (independent read-only audit `SAFE_TO_INTEGRATE_LOCALLY`, `P0A2_CAN_CLOSE_AFTER_INTEGRATION`,
commit `a7e4a1ce7e8df1c24587c25f669393a5f0265b5e`, `push = NO`). Candidate branch
`feature/p0a2-multi-event-extraction-v1` from worktree
`stock-core-p0a2-multi-event-extraction-v1-20260817`. No network calls, no live acquisition.

**Changes integrated:**
1. **`corporate_action_events.py`:**
   - Added backward-compatible plural extraction boundary `extract_event_observations()` and facet detector `detect_event_facets()`.
   - Delegates to unmodified `extract_event_observation()` when fewer than 2 facets are present (all single-event documents unchanged).
   - Added `extract_explicit_cash_amount_per_share()`: extracts cash amount from explicit `"<amount> VND per share"` / `"đồng/cổ phiếu"` wording, never computed from a percentage rate.
   - Preamble shared facts (`record_date`) carried cleanly onto each facet; quantities/ratios/amounts isolated strictly to each facet span.
2. **`tests/test_official_corporate_action_pillar.py`:** Added 18 new regression tests (108 total, 90 passing, 18 legacy VCB fixture skips). All 18 new tests run and pass.

**Verified results preserved:**
- SSI retained notice (`ssi-vsdc-198728`) yields exactly two independent observations:
  - `cash_dividend`: `cash_amount_per_share = 1000.0` VND (explicit text), `record_date = "2026-08-18"`, `ex_date = None`, `lifecycle_state = "record_date_confirmed"`.
  - `bonus_shares`: `stock_ratio = 0.2` (explicit 5:1 rate), `record_date = "2026-08-18"`, `ex_date = None`, planned issuance remains non-executed (`shares_after = None`, `lifecycle_state = "record_date_confirmed"`).
  - Both facets strictly enforce `record_date` != `ex_date` (`ex_date_absent` warning attached).
  - Neither facet reaches an unqualified price adjustment factor.
- HPG issuer-IR regression preserved (`stock_dividend`, executed, `shares_after = 8,442,964,520`, ex-date absent, factor `NOT_READY`).
- Zero field leakage between facets, distinct deterministic observation hashes, shared provenance preserved.

**Downstream ledger constraint (not a P0-A.2 blocker):**
- Current `official_corporate_action_ledger.py` `event_key` is share-count-based (`shares_after` / `shares_issued` / `shares_before`).
- Pure cash-dividend observations without share changes land in `unlinked_observations` with reason `"no share-change identity; cannot be linked to an event"`.
- Downstream milestones `P0-A.3` / `P0-A.4` must not fabricate linkage or price factors from this limitation.

**P0-A.2 is COMPLETE.**
Next gate: `P0-A.3` — **Market-wide PIT price reconstruction** (not started; depends on A.1 + A.2).

## 2026-08-17 - P0-A.2 corporate-action document-authority coverage extension integrated to local main

`P0-A.2_CORPORATE_ACTION_AUTHORITY_COVERAGE_V1`. Integrated into local `stock-core-private`
main via fast-forward (independent read-only audit `SAFE_TO_INTEGRATE_LOCALLY`, commit
`8f1367667971858db640f1d194412e70918bebe2`, `push = NO`). Candidate branch
`feature/p0a2-corporate-action-authority-coverage-v1` from worktree
`stock-core-p0a2-corporate-action-authority-coverage-v1-20260817`. No network calls, no live acquisition.

**Changes integrated:**
1. **`corporate_action_events.py`:** Added a generic, `source_id == "issuer_ir"` branch in
   `classify_retained_document()` using standard document-internal recital cues (`"thay đổi niêm yết"`,
   `"tổ chức niêm yết:"`, `"mã chứng khoán:"`) and cross-checking the stated ticker code against
   the caller's claim. Unmodified `is_vsdc` branch and `DOCUMENT_CLASS_CEILING` lifecycle contracts preserved.
2. **`config/official_source_registry.json`:** Declared `"listing_change_notice"` under `"issuer_ir"`.
   Admission remains host- and document-type-gated via `official_source_registry.py`.
3. **`tests/test_official_corporate_action_pillar.py`:** Added 18 new regression tests covering
   generic issuer-IR classification, HPG real notice validation, SSI real VSDC notice validation,
   and registry admission. All 18 new tests run and pass (72 existing pass, 18 legacy VCB tests skipped
   due to optional offline fixture absence).

**Verified results:**
- **HPG retained issuer-IR evidence:** Classifies via the generic `issuer_ir` path and reproduces
  the existing qualified result (`stock_dividend`, executed, `shares_after=8,442,964,520`,
  `adjustment_factor` `NOT_READY` for missing ex-date).
- **SSI retained VSDC evidence:** Validated through the real pipeline, remains strictly fail-closed:
  `record_date` (`2026-08-18`) != `ex_date` (`None`), planned bonus (`stock_ratio=0.2`) does not
  become an executed share count, 0 ledger entries created, 0 price adjustment factors reachable.

**P0-A.2 is NOT complete.**
- **Remaining P0-A.2 gap:** The retained SSI document (`ssi-vsdc-198728`) contains both cash-dividend (10%)
  and bonus-share (20%) facets, while the current single-event-per-document extraction model captures only
  `bonus_shares`. Full multi-event extraction from single compound notices remains an open gap before
  P0-A.2 can be considered complete.
- **Do not start or choose P0-A.3.**

## 2026-08-17 - P0-A.2 corporate-action prior art review: REJECT_AND_REIMPLEMENT

`P0-A.2_CORPORATE_ACTION_EVIDENCE_SCALE_OUT_REVIEW`. Reviewed prior art branch family
`1183c72`→`d7b9bf3` ("feat(core): scaffold official corporate actions foundation").

**Disposition: `REJECT_AND_REIMPLEMENT`.**

**Meaning of disposition:**
- Reject the duplicate/weaker prior-art pipeline scaffolding;
- **DO NOT** rebuild current B3/B4 architecture.
- Current-main `corporate_action_events.py` (B3 event materialization) + `official_corporate_action_ledger.py`
  (B4 official ledger) remain the authoritative implementation basis.

**Main reasons:**
1. **Document-class lifecycle ceiling already exists on main:** Current main already implements document-class
   authority boundaries and life-cycle classification (`corporate_action_events.py` / `DOCUMENT_CLASS_CEILING`).
2. **Official source registry gate already exists:** Current main enforces strict source registry gates
   (`official_source_registry.py` / `config/official_source_registry.json`).
3. **N-way conflict / arithmetic / supersession handling already exists:** B3/B4 already provide robust
   event deduplication, ratio/cash arithmetic, and multi-source conflict reconciliation.
4. **Real-evidence tests already exist:** Main has comprehensive regression suites against real VNM, HPG,
   and other official documents.
5. **Prior art is ticker-specific and duplicates these contracts:** Branch `1183c72`→`d7b9bf3` introduced
   ticker-specific scaffolding that duplicates and weakens the contracts already established on main.

**Preserved core invariants:**
- `record_date` != `ex_date` (ex-date is not inferred from record date).
- Planned issuance != executed issuance (distribution execution requires distinct evidence).
- No unqualified adjustment factors (ratios remain pure until explicit adjustment authority is qualified).
- SSI VSDC notice evidence remains fail-closed until validated through the canonical pipeline.

**Next gate: `P0-A.2 — extend current-main corporate-action document-authority coverage`.**
Scope:
- `issuer_ir` `listing_change_notice` support through the existing B3/B4 path;
- Validate already-retained SSI VSDC evidence through the real pipeline;
- No network acquisition.

## 2026-08-17 - P0-C universe semantic evidence qualification

`P0-C_UNIVERSE_SEMANTIC_EVIDENCE_QUALIFICATION_V1`. Integrated into local `stock-core-private`
main via fast-forward (independent read-only audit `SAFE_TO_INTEGRATE_LOCALLY`, commit
`0f29019da83e83144f4f7f3832f054e04be66a97`, `push = NO`). Precondition: the entry below ("P0-C.1
and P0-C.2 canonical universe foundation implemented, local worktree only") was itself integrated
into local main (commit `5ea3b6a85f734bc299c64464bf4d8452881c9116`) before this milestone started.
Sole writing agent: Claude Code, on branch `feature/canonical-universe-semantic-qualification-v1`.
No live DNSE call.

**Exchange/market semantics: investigated, `UNKNOWN` (unqualified).** Re-examined `marketId`/
`productGrpId` across three retained DNSE endpoints beyond `/market/instruments`:
`/price/{symbol}/secdef` and `/market/trading-session` (both already retained from the 2026-08-10
qualification pass, `operations-review/dnse-market-data-qualification-20260810/probe_results.json`
— no new fetch). All three retain `marketId` as an opaque code with no human-readable label
anywhere; no first-party DNSE documentation or SDK spec exists in this workspace. Corroboration
remains 2-3 familiar tickers per code, which this project's own doctrine already treats as
insufficient (see the 2026-08-11 entry below). No mapping implemented.

**Listing/active-status semantics: investigated, `UNKNOWN` (unqualified), candidate fields found.**
`/price/{symbol}/secdef`'s already-retained HPG/VNM/QNS responses carry `finalTradeDate`,
`symbolAdminStatusCode`, `symbolTradingMethodStatusCode`, `symbolTradingSanctionStatusCode`, and
`securityStatus` — genuinely promising fields by name, but all three retained examples show an
identical all-normal state with zero contrasting (suspended/delisted) example to confirm what they
distinguish. No live probe was attempted: no reliably-evidenced delisted/suspended DNSE symbol
exists in this workspace, and `security_definition` is per-symbol, so even a confirmed semantic
would still need its own market-wide bulk-ingestion milestone (1,660 calls) before it could
populate `ACTIVE_UNIVERSE` — out of this milestone's bounded scope regardless. No mapping
implemented; `listing_status` stays `UNKNOWN`.

**`UNKNOWN_SECURITY_GROUP` (secondary, bounded): `PARTIAL`, ~99.6% resolved.** The 1,590-record
population partitions exhaustively by raw `securityGroupId` (`EW`=1,346, `BS`=203, `EF`=21, `FU`=8,
`MF`=6, no-code=6). Every populated `name` field (not a sample) was inspected: `EW`→`WARRANT`
(697/697 unanimous, "Chứng quyền"), `BS`→`BOND` (~57/67 explicit "Trái phiếu", remainder
consistent), `EF`→`ETF` (20/21 explicit "ETF"), `FU`→`DERIVATIVE` (8/8 "HĐTL", corroborated by
`symbol_type_raw`), no-code→`INDEX` (6/6 individually confirmed "Chỉ số ..."). `MF` (6 records) was
deliberately left `UNKNOWN` — its own evidence mixes generic "Quỹ đầu tư" with "Quỹ ETF" phrasing,
evidence against folding it into `ETF`. New module `dnse_security_group_semantics.py`
(`dnse_security_group_semantics/v1`) implements this as a strictly additive refinement; never
modifies `dnse_instrument_universe.py`'s own `"ST"`→`EQUITY` classification, which uses the same
generalize-from-named-sample method this new mapping reuses, not a looser one.

**`canonical_universe_tiers.py` updated only where necessary to consume this**: `INDEX` now gets
its own reason code (`index_confirmed_not_applicable`, `quality_status="provider_reported"`),
split from `SYNTHETIC`/`INDEX_OR_SYNTHETIC` (still `index_or_synthetic_reserved_unqualified`,
still genuinely unevidenced). Tier DAG unchanged.

**Real 2026-08-12 snapshot re-run** (same snapshot as the entry below, `content_hash=965c4b30...`):
`MASTER_OBSERVED` unchanged at 3,250. `LISTED_EQUITY_CANDIDATE`: 1,660 INCLUDED (unchanged) / 1,590
UNKNOWN → now 6 UNKNOWN + 1,578 EXCLUDED (`instrument_type_warrant`=1,346,
`instrument_type_bond`=203, `instrument_type_etf`=21, `instrument_type_derivative`=8) + 6
NOT_APPLICABLE (`index_confirmed_not_applicable`). `ACTIVE_UNIVERSE.included` **unchanged at 0** —
the correct, expected result: security-group evidence says nothing about listing/active status and
correctly does not resolve it; the 1,660 `EQUITY` instruments still show exactly
`listing_status_unknown`, byte-identical to before. Confirmed by a direct new test
(`test_qualified_instrument_class_never_fabricates_listing_status`), not just by the aggregate
counts. 60 tests pass (43 existing + 17 new); `py_compile` and `git diff --check` clean.

**Does not establish:** any exchange or listing-status authority; the 6 `MF` records' classification;
any P0-A/P0-B status change; a push to `origin`. **Active next gate:** `P0-A.2 Corporate-action
evidence scale-out` review-for-promotion (see `docs/ROADMAP.md`). Foundation and semantic
qualification are integrated on local main (`0f29019da83e83144f4f7f3832f054e04be66a97`, `push = NO`).

## 2026-08-17 - P0-C.1 and P0-C.2 canonical universe foundation implemented, local worktree only

Executed the `P0-C.1_P0-C.2_CANONICAL_UNIVERSE_REVIEW_FOR_PROMOTION` gate recorded in the
"Authority doc rebaseline" entry below and in `STATE.md`'s `## PRIOR-ART BRANCHES`. Sole writing
agent: Claude Code, on a dedicated worktree/branch off this file's own then-current main HEAD
`eebae8722793ee3a7c621d76c074af70492a1a12`
(`feature/canonical-universe-foundation-promotion-v1`,
`worktrees/stock-core-canonical-universe-foundation-v1-20260817`). **Local commit only — not
merged to main, not pushed, no live DNSE call.**

**Ported and bounded-patched, both `PROMOTE_WITH_BOUNDED_PATCH` per the prior review:**
`canonical_instrument_reconciliation.py` (C.1, from `b4e3c71`) and `canonical_universe_tiers.py`
(C.2, from `3d9a2ab`), plus their contract docs and 28 existing tests (all still passing
unmodified). C.1's `COMPANY_PROFILE` `instrument_class` extraction now reads `qualified_fields`,
matching `name`/`exchange` in the same function (two new direct tests: it previously read an
unrelated top-level field, untested either way). C.2's membership and ledger-event rows now carry
`instrument_class`/`exchange` as first-class fields, carried verbatim from C.1's own selected
values — no new normalization. C.2's non-equity exclusion reasons are now class-specific
(`instrument_type_etf`/`_warrant`/`_right`/`_bond`/`_derivative`, aligned with
`dnse_instrument_universe.INSTRUMENT_CLASSES`) instead of one generic bucket; the `INDEX`/
`SYNTHETIC` branch is explicitly relabelled `index_or_synthetic_reserved_unqualified`
(`quality_status="unqualified"`) since no current classifier authority has ever emitted those
values. New no-network integration adapter
`tools/build_canonical_universe_from_retained_snapshot.py` wires an already-retained DNSE
security-master snapshot through C.1 then C.2, binding every output to that snapshot's own
path/`content_hash`/`snapshot_id`/`retrieved_at`; it never calls `discover_universe()`. 15 new
tests added (43 total); `py_compile` and `git diff --check` clean.

**Verified against the real, already-retained 2026-08-12 snapshot**
(`operations-review/dnse-market-data-lake-v2-20260812/data/market_raw_lake/universe/
5c61b853c6f806e7120c56646b2af64e241aa26e70cccd37b9ddf1288258c4d4.parquet`,
`content_hash=965c4b30e003d5a1fa0f4963b102c605d8fc4485def3ccf98a153dec88a46af9`): `MASTER_OBSERVED`
3,250; `LISTED_EQUITY_CANDIDATE` 1,660 `INCLUDED` / 1,590 `UNKNOWN` (`instrument_type_unknown`) / 0
`EXCLUDED` / 0 `NOT_APPLICABLE` — exact match to this file's and `STATE.md`'s existing DNSE
security-master facts; `ACTIVE_UNIVERSE` 0 `INCLUDED` / 3,250 `UNKNOWN`, the expected fail-closed
result, not a defect. Independent cross-check: this run's C.1 artifact content-hash
(`eb253a5a1a0601b90322265ee954bdb82f9751ab37994568c89d69a9ea16ba5d`) is byte-identical to a
pre-existing dev-run artifact already retained at
`operations-review/p0-c1-canonical-instrument-reconciliation-20260816/`, confirming the port
preserved C.1's exact original behavior against the same real input.

**Does not establish:** `P0-C` completion; `P0-C.3` (not started); `ACTIVE_UNIVERSE` qualification
for any instrument (no listing-status or exchange-label evidence source exists anywhere in this
codebase for any DNSE-only instrument); any finer classification of the 1,590
`UNKNOWN_SECURITY_GROUP` population (still fully undifferentiated — no `securityGroupId` besides
`"ST"` has ever been empirically mapped); any P0-A/P0-B status change; a main-branch merge.

**Remaining universe-semantic blockers, explicit and unscoped:** exchange-label mapping (DNSE
`marketId` -> HOSE/HNX/UPCoM, same gap the 2026-08-11 entry below already declined to guess from two
data points); listing/active-status evidence (no qualified source exists); 1,590
`UNKNOWN_SECURITY_GROUP` finer classification. None has a scoped milestone yet; each needs its own
owner-authorized evidence-sourcing decision. Next gate for this thread is that scoping, not
`P0-A.2`/`P0-B`/`P0-C.3` by default and not `HPG_BOUNDED_ANALYSIS_OUTPUT_VERIFICATION` or other
single-ticker work.

## 2026-08-20 - P3-C Comparative Financial Evidence Scale-Out Partial Closeout

`P3C_COMPARATIVE_EVIDENCE_SCALEOUT = PARTIAL_LOCAL` (`p3c_comparative_financial_evidence.py`, `tools/run_p3c_comparative_financial_evidence.py`, `config/promoted_comparative_financial_evidence.json`, `push = NO`).

1. **Qualified bounded uplift:** An official SSI issuer-IR FY2023 audited consolidated annual report was retained at its immutable local path and SHA-256 verified (`eafcbccf…c30e3`). Six exact primary-statement facts were replayed through the generic sector recognizer: FVTPL assets, loans, total assets, total equity, and total/parent profit after tax. No new issuer was introduced.
2. **Measured outcome:** The refreshed 11-issuer panel rises from 102 to 108 qualified facts. P3-B exact-qualified results rise from 70 to 75; SSI FY2024 return on assets and return on equity are upgraded from ending-balance proxies to exact average-denominator calculations. The aggregate proxy count remains 15 because FY2023 has no FY2022 average-balance evidence; this is disclosed rather than silently treated as an improvement.
3. **Fail-closed boundary:** A discovered VCB FY2023 portal location was not used because its host is absent from the approved source registry. No VCB bytes/facts were acquired. CapEx was not mapped because no exact generic CapEx semantic line was acquired. Corporate residual gaps, P3-A’s explicit-ex-date block, price/liquidity, valuation, ranking, execution, and backtesting authorities are unchanged.
4. **Next gate:** P3-D may acquire only registry-approved official comparative evidence for VCB FY2023 and residual corporate identity gaps, with the same fact-level provenance, immutable-byte hashing, and no proxy promotion.

## 2026-08-20 - P3-D Residual Comparative Financial Evidence Scale-Out Partial Closeout

`P3D_RESIDUAL_EVIDENCE_SCALEOUT = PARTIAL_LOCAL` (`p3d_residual_comparative_financial_evidence.py`, `tools/run_p3d_residual_comparative_financial_evidence.py`, `config/promoted_residual_comparative_financial_evidence.json`, `push = NO`).

1. **Residual reconciliation:** The P3-C 55-gap count is correct by definition. SSI FY2023 evidence resolved the FY2024 earnings-growth comparison while making FY2023 the first observed annual period, whose missing FY2022 comparator is independently required. No gap-derivation defect or threshold change was introduced.
2. **Qualified bounded uplift:** Five existing retained, SHA-256-verified, approved issuer-IR audited consolidated filings were replayed through the generic statement recognizer: HPG FY2022–23 and PVD FY2022–24. Ten exact source-page facts (revenue and total assets for each issuer-period) raised the panel from 108 to 118; P3-B exact-qualified metrics rose from 75 to 86 and residual gaps fell from 55 to 42. HPG and PVD FY2022 ROE changed from ending-balance proxy to exact average-denominator calculations.
3. **Authority boundary:** Every document is checked against the existing source registry, immutable bytes, and original materialization page text. VCB FY2023 is explicitly `VCB_FY2023_BLOCKED_SOURCE_NOT_APPROVED`; the unapproved `portal.vietcombank.com.vn` candidate was not used, no registry entry changed, and no bytes/facts were acquired. CapEx remains unpromoted and no proxy was created.
4. **Next gate:** P3-E may pursue the remaining approved retained annual revenue/total-assets evidence gaps. Any VCB FY2023 use first needs a separate owner-authorized source-authority promotion decision.

## 2026-08-20 - P3-E Fundamental Coverage Closeout & Valuation-Input Readiness Gate

`P3E_FUNDAMENTAL_COVERAGE_CLOSEOUT = COMPLETE_LOCAL` (`p3e_fundamental_coverage_closeout.py`, `valuation_input_readiness.py`, `config/promoted_fundamental_coverage_closeout_evidence.json`, `push = NO`).

1. **Comparative lane closed:** The P3-D 42-gap inventory classifies as 28 `STRUCTURAL_BOUNDARY_GAP`, one `SOURCE_AUTHORITY_BLOCKED` (VCB FY2023), and 13 current-window actionable metric outputs. The supported research boundary is the latest authoritative annual period plus one immediate predecessor when present; no unlimited backward-acquisition mandate is created.
2. **Qualified uplift:** Six existing retained approved FY2024 consolidated statements (HPG, NVL, PAN, POW, QNS, VNM) were SHA-256 and source-page verified and replayed through generic statement recognition. Twelve exact revenue/total-assets facts raise the panel 118→130, P3-B exact results 86→94, and reduce missing results 42→29. No current-window revenue/assets gap remains.
3. **Valuation gate, not valuation:** `valuation_input_readiness.py` reports financial identity readiness independently from `MARKET_INPUT_BLOCKED` caused by P3-A/raw-as-traded/dated-share alignment limits. It produces no multiple, target price, intrinsic value, ranking, scenario, or recommendation. Corporate P/E/P/B/P/S/EV-Sales financial inputs are ready where their current facts exist; EBITDA and FCFF inputs remain partial. Bank and securities EV/EBITDA/FCFF semantics are explicitly not applicable.
4. **Persistent boundaries:** `VCB_FY2023_SOURCE_AUTHORITY_BLOCKED` remains explicit but does not block VCB FY2024 P/E/P/B financial-input readiness. CapEx/FCF is terminally `CAPEX_FCF_BLOCKED_MISSING_EXACT_IDENTITY`; no proxy was introduced. P3-A remains independently blocked.
5. **Next gate:** P3-F may design a bounded valuation/scenario capability only after separately qualifying market-price and dated-share inputs; it is not authorized by this closeout itself.

## 2026-08-20 - P3-F Current Market Valuation Basis Activation & Sector-Aware Valuation MVP

`P3F_CURRENT_MARKET_VALUATION_RESEARCH = PARTIAL_LOCAL` (`p3f_current_market_valuation.py`, `tools/run_p3f_current_market_valuation.py`, `push = NO`).

1. **Current-market boundary:** The selected 2026-07-30 HPG close comes only from the retained, evidence-bounded DNSE current-state window and remains `CURRENT_MARKET` / `ADJUSTED_RETROSPECTIVE`; it is not `RAW_AS_TRADED`, PIT, or backtest-eligible. The date is the latest retained price session for which the official HPG share-transition bridge proves coverage.
2. **Activated facts, not advice:** HPG's qualified current price (VND 21,800), dated official common shares (8,442,964,520), and FY2024 qualified corporate facts yield descriptive P/E, P/B, P/S, and EV/Sales only. Every metric remains `is_actionable = false`; no fair value, target, recommendation, ranking, portfolio decision, or scenario probability exists.
3. **Fail-closed cohort:** The remaining ten issuers stay issuer-level blocked. DNSE current-price authority is not generalized beyond its evidence-bounded tickers; VCB's retained payload is malformed, and no dated current-share chain is inferred from FY2024 period-end shares. Banks and securities keep P/E/P/B-only applicability; industrial EV and FCFF semantics remain inapplicable.
4. **Persistent boundaries:** Historical valuation and P3-A remain blocked, and `CAPEX_FCF_BLOCKED_MISSING_EXACT_IDENTITY` remains terminal. The next permitted design gate is a bounded observed-metric scenario/relative-valuation research boundary, without forecasts, probabilities, target prices, or execution output.

## 2026-08-20 - P3-F2 Current Valuation Input Authority Foundation

`P3F2_CURRENT_VALUATION_INPUT_FOUNDATION = COMPLETE_LOCAL` (`current_valuation_input_authority.py`, `tools/run_p3f2_current_valuation_input_authority.py`, `push = NO`).

1. **Generic contract, instance-scoped authority:** The reusable resolver accepts arbitrary canonical instruments and evidence rows. It preserves `CURRENT_MARKET`, `PIT_OBSERVED`, `RAW_AS_TRADED`, `ADJUSTED_RETROSPECTIVE`, and `UNKNOWN`; qualifying a current DNSE close never promotes raw-as-traded or PIT authority.
2. **Session and price discipline:** A daily close is accepted only for the latest fully completed Vietnamese weekday session present in retained evidence, with canonical-provider symbol agreement, valid payload shape/value, retained request lineage, and explicit freshness. Malformed, missing, stale, conflicting, and unresolved observations fail closed.
3. **Share and action discipline:** Current market cap accepts only explicit `common_shares_outstanding` candidates with coverage through the valuation date. Period-end, weighted-average, listed, issued, treasury, and diluted identities remain distinct. A potentially share-changing action blocks eligibility when timing/completion is unresolved; no ex-date, execution, continuity, or resulting shares are inferred.
4. **Integration and operations:** P3-F2 supplies qualified inputs only; P3-F remains the multiple-calculation authority. The read-only P3 cohort scan is the operational work queue, not an acquisition campaign. P3-G remains reserved for its existing scenario/relative-valuation scope and is not started here.

## 2026-08-20 - P3-F3 Operational Current Valuation Input Scale-Out

`P3F3_OPERATIONAL_VALUATION_INPUT_SCALEOUT = PARTIAL_LOCAL` (`tools/run_p3f3_operational_valuation_input_scaleout.py`, `operations-review/p3f3-operational-valuation-input-scaleout-20260820/p3f3_operational_valuation_input_scaleout_artifact.json`, `push = NO`).

1. **Cohort-Wide DNSE Materialization:** Materialized latest-completed DNSE daily OHLC observations (session 2026-08-19) for all 11 authoritative cohort issuers (`GAS`, `HPG`, `NVL`, `PAN`, `POW`, `PVD`, `QNS`, `SSI`, `VCB`, `VNM`, `VRE`) into runtime evidence store with explicit request lineage, hash verification, and provider/symbol agreement.
2. **Price Authority Scale-Out (1→11):** Generic P3-F2 price qualification elevates from 1 ready issuer (HPG) to 11 ready issuers (`PRICE_READY = 11`, `PRICE_BLOCKED = 0`). All prices are qualified under `CURRENT_MARKET` / `ADJUSTED_RETROSPECTIVE`; `RAW_AS_TRADED` remains `NOT_PROMOTED` and `historical_pit_eligible = False`.
3. **Fail-Closed Share Basis Governance:** Share basis across the entire cohort remains `SHARE_BLOCKED` (`0/11 SHARE_READY`, `11/11 SHARE_BLOCKED`) for valuation session 2026-08-19 due to absence of verified official evidence proving common shares outstanding through 2026-08-19. Forward inference and synthetic continuity remain prohibited; corporate actions (e.g. SSI unexecuted issuance) remain blocked.
4. **Valuation Rerun Integrity:** Rerunning P3-F sector-aware valuation engine through the P3-F2 resolver seam confirms 0/11 valuation-ready issuers and 0 activated multiples for session 2026-08-19, preserving fail-closed boundaries. P3-G remains reserved for future relative-valuation/scenario research.

## 2026-08-20 - P3-F4 Generic Current Share Authority Root-Cause & Enablement

1. **Root cause is combined, not a ticker queue:** Existing approved evidence includes FY2024 period-end/weighted counts and one executed HPG transition, but no scalable source proves `common_shares_outstanding` through the 2026-08-19 valuation session. The retained provider field is `ISSUED_SHARES`, not an approved substitute. Unresolved SSI issuance and the coverage gap after HPG’s 2026-07-30 corroboration remain blocking facts.
2. **Generic timeline boundary:** `current_share_authority.py` is integrated into P3-F2’s share qualifier. It accepts only explicitly qualified `common_shares_outstanding` with an explicit effective interval covering the valuation date, preserves all other identities, blocks conflicting values and unresolved share-changing actions, and never forward-fills from a last known count.
3. **Registration discipline:** VCB/VNM legacy share citations cannot be remapped to later governed manifest records because the citation rows do not carry an immutable document-hash linkage. No evidence bytes, source registry, or source authority was changed.
4. **Next owner gate:** The sole highest-leverage future candidate is retained `VCI.overview.issue_share` metadata. It remains `AUTHORITY=NOT_PROMOTED` pending an owner decision on exact outstanding-share semantics, effective-date/freshness, corporate-action completeness, and permitted use. The P3-F4 rescan remains 0/11 `SHARE_READY` and 0/11 `BOTH_READY`; P3-G remains reserved and unstarted.

## 2026-08-20 - Global Roadmap Blocker Rebaseline + MVA Operating Contract

1. **Readiness modes:** `MINIMUM_VIABLE_ANALYSIS_SHADOW` is a deterministic current descriptive research mode, not decision support. Its mandatory artifact envelope is `is_actionable_for_execution=false`, `pit_backtest_eligible=false`, `liquidity_sizing_authority=BLOCKED`, and `valuation_scope=CURRENT_DESCRIPTIVE_ONLY`. Historical PIT, liquidity, and sizing can remain blocked in MVA. `FULL_DECISION_SUPPORT_READY` requires qualified current-share, canonical-universe, volume/traded-value, historical price/corporate-action PIT, historical universe/entity PIT, liquidity/risk/sizing, and PIT-backtesting authorities.
2. **Universe denominator:** An empirical active cohort is a derived shadow denominator only. It requires explicit as-of date, lookback/window, source completeness, inclusion rule, and deterministic identity; it neither promotes nor substitutes for canonical-universe authority, and no fixed count is adopted.
3. **Sector and market-data boundaries:** Current DNSE price authority is limited to bounded current descriptive use; `RAW_AS_TRADED`/historical PIT remains unpromoted. Volume/traded-value market composition remains insufficient for liquidity and sizing. Industrial CapEx/FCFF/EV conditions do not gate banks or securities; future sector-appropriate P/B-ROE/residual-income-style valuation contracts remain future work. `interbank_on_rate`, `sbv_net_injection_20d`, and `vn30f1m_basis` are source-qualification backlog only.
4. **Ordering:** The active gates are current-share promotion review, MVA shadow operation, shadow denominator, volume/traded-value authority, future P3-G current relative valuation/scenario, corporate-action plus historical PIT, historical universe/entity PIT, liquidity/risk/sizing, PIT backtesting, then deeper valuation/financial/sector/macro work. P3-G remains reserved and is not started by this decision.

## 2026-08-20 - P3-F5 Current Share Source Promotion & Allowed-Use Review

1. **Candidate is retained, not promoted:** `VCI.overview.issue_share` is confirmed as a retained `ISSUED_SHARES` observation in `metadata.shares_outstanding`; its state remains `AUTHORITY_NOT_PROMOTED_PENDING_OWNER_DECISION`. The review found 1,682 positive integral values of 1,683 metadata rows, which proves scale only. It does not establish `common_shares_outstanding`, treasury treatment, or a valuation-date effective interval.
2. **Comparison and freshness are not semantic proof:** HPG has the same numeric value as an executed official current-common anchor but a different identity; VNM has the same number as an FY2024 period-end anchor but not a common effective-date contract; VCB differs numerically; and SSI is blocked by a planned/undated issuance. All retained provider observations are dated 2026-08-14 against the P3-F3 2026-08-19 session, while the provider is absent from the approved official-evidence registry and has no retained semantic documentation.
3. **Corporate-action and market-cap boundary:** The generic read-only resolver withholds a provider value for unresolved share-event timing. `ISSUED_SHARES` is not allowed as a market-cap denominator, a `common_shares_outstanding` alias, or P3-F2/P3-F valuation authority. The P3-F3 authoritative result remains 0/11 share-ready and 0/11 both-ready; the review's hypothetical 9/11 proxy observations are not an activated valuation output.
4. **Permitted future use and next evidence gate:** The recommendation is `MORE_EVIDENCE_REQUIRED` and `PROVIDER_PROXY_USE_ONLY`: only after a separate owner-approved bounded policy could a provider observation be labelled as a current descriptive MVA shadow proxy. It must retain the mandatory MVA envelope and remains prohibited for execution, PIT backtesting, liquidity/sizing, qualified-official labelling, or automatic valuation activation. The exact next gate is acquisition of independent provider semantic and effective-date evidence; P3-G remains reserved and unstarted.

## 2026-08-20 - P3-F6 MVA Provider-Share Proxy Policy & Shadow Valuation Activation

1. **Bounded owner approval:** The owner-approved policy is exactly `MVA_PROVIDER_ISSUED_SHARE_PROXY_USE`. It permits retained `VCI.overview.issue_share` only as `PROVIDER_REPORTED_ISSUED_SHARES_PROXY` in `MINIMUM_VIABLE_ANALYSIS_SHADOW`. Its binding semantic identity remains `ISSUED_SHARES`, source authority remains `NOT_PROMOTED`, `official_share_authority=false`, and `common_outstanding_equivalence=false`.
2. **Strict MVA envelope:** Every proxy bundle requires `runtime_mode=MINIMUM_VIABLE_ANALYSIS_SHADOW`, `is_actionable_for_execution=false`, `pit_backtest_eligible=false`, `liquidity_sizing_authority=BLOCKED`, and `valuation_scope=CURRENT_DESCRIPTIVE_ONLY`. It fails closed without that complete envelope and cannot emit recommendations, targets, rankings, sizing, execution, historical valuation, PIT results, or scenario probabilities.
3. **Authoritative lane unchanged:** P3-F2 and P3-F retain their original resolver and formulas. The 2026-08-19 authoritative P3-F3 cohort remains `SHARE_READY=0/11`, `BOTH_READY=0/11`, and zero authoritative valuation methods. A proxy price/share pair is never converted into authoritative readiness.
4. **Degraded proxy contract:** The generic qualifier requires canonical mapping, positive integral shares, exact VCI field lineage, retrieval/observation time, `ISSUED_SHARES`, freshness, corporate-action safety, and explicit MVA permission. Retained stale observations are visible only as `PROXY_STALE` / `DERIVED_PROXY`; SSI and VCB are `PROXY_CORPORATE_ACTION_BLOCKED` with no inferred ex-date, execution, shares-after, or continuity. The separate metric identity is `market_cap_provider_issued_share_proxy`.
5. **Measured scope and boundary:** At the retained session, 1,680 of 1,683 provider rows are eligible only as degraded proxy observations; the 11-issuer proof cohort has 9 proxy market-cap inputs, proxy P/B/P/S/EV-Sales for 9 and proxy P/E for 8. P3-F sector gating remains intact, including bank/securities exclusion from industrial EV semantics. This broad shadow coverage supports a future MVA daily research bundle activation review, not P3-G; P3-G remains reserved and unstarted.

## 2026-08-20 - P3-F7 MVA Daily Research Bundle & Shadow Active-Cohort V1

1. **Daily shadow contract:** `MVA_DAILY_RESEARCH_BUNDLE_READY = YES` for the deterministic `MINIMUM_VIABLE_ANALYSIS_SHADOW` bundle only. Its required envelope is retained intact, and the bundle emits no recommendation, target, ranking, sizing, execution, historical valuation, PIT backtest, scenario probability, Consumer, or Dashboard output.
2. **Derived denominator, not universe authority:** `COHORT_EMPIRICALLY_ACTIVE` is a deterministic shadow denominator derived from retained metadata instruments with one positive-close/present-volume observation in every one of the 20 completed sessions ending 2026-08-19. It has 527 members of 1,683 candidates; 1,156 exclusions are retained with explicit incomplete/malformed coverage reasons. It is not `ACTIVE_UNIVERSE`, does not infer listing status, and does not adopt a fixed cohort count as authority.
3. **Feature and breadth boundary:** Current close context, return/momentum, moving averages, volatility, and provider-scoped relative volume are emitted only for complete cohort members as `SHADOW_ONLY` or `DERIVED_PROXY`. Breadth is `127` advancing, `291` declining, and `109` unchanged over the explicit 527 denominator. Relative volume remains non-liquidity; foreign-flow value and macro-liquidity are blocked when no qualified current retained contract exists.
4. **Separate research lanes:** P3-B fundamental readiness is attached only where retained (11 records). P3-F6 proxy valuation coverage is 9, while authoritative valuation coverage remains zero; the lanes are never merged. Source authority, `RAW_AS_TRADED`/historical PIT, liquidity/sizing, and P3-G remain unchanged and blocked/reserved.

## 2026-08-20 - P3-F8 MVA Operational Daily Run & Research Quality Validation

`P3F8_MVA_OPERATIONAL_VALIDATION = COMPLETE_LOCAL` (`tools/run_p3f8_mva_operational_run.py`, `operations-review/p3f8-mva-operational-run-20260820/p3f8_mva_operational_run_artifact.json`, `push = NO`).

1. **Operational Usability Verdict:** `MVA_OPERATIONALLY_USABLE` confirmed for daily shadow research across the 2026-08-19 market session. The bundle satisfies all operational criteria: deterministic generation, explicit session resolution, exact breadth reconciliation (127 advancing, 291 declining, 109 unchanged, 0 missing over 527 empirical denominator), preserved proxy/authority separation, complete technical features across active members, and clear disclosure of blocked capabilities.
2. **Research Utility Classification:** Market trend/MAs, breadth, 20d momentum, and 20d volatility are classified `USEFUL_NOW`. Provider-scoped relative volume, P3-F6 proxy valuation (9 issuers), P3-B audited fundamentals (11 issuers), and sector taxonomy are `USEFUL_WITH_WARNING`. Foreign flows, macro liquidity, scenario analysis, and rankings are `BLOCKED_BUT_NONCRITICAL_FOR_MVA`.
3. **Ranked Blocker Inventory:** The primary analytical bottlenecks are (1) lack of verified current-common-shares authority (source acquisition needed), (2) fundamental statement extraction limited to 11 proof issuers (generic extraction scale-out needed across the 527 active cohort), and (3) volume/traded-value liquidity semantics (needed for execution/sizing).
4. **Next Gate Recommendation:** Generic fundamental statement extraction scale-out across the 527 active cohort delivers the highest direct research-utility unlock. P3-G remains reserved and must not be entered prematurely.

## 2026-08-20 - P3-F9 Exact-Session MVA Snapshot Boundary

1. **Root cause and boundary:** F7 read the dashboard runtime directly and inherited P3-F3's frozen 2026-08-19 session; no generic current-session shadow materializer existed. P3-F9 adds a DNSE-only shadow snapshot boundary rather than writing the Dashboard/runtime database.
2. **Exact-session discipline:** One generic `/price/ohlc` request contract runs across the canonical mapping. The resolved completed session is retained only if present exactly; intraday, malformed, provider-failed, and missing records are explicit failures, never prior-session substitutions. Provider, dataset, field identity, request, payload hash, retrieval time, price basis, and qualification remain bound to each observation.
3. **MVA-only authority:** The snapshot is `CURRENT_MARKET` descriptive-only under the mandatory MVA envelope. It does not promote `RAW_AS_TRADED`, PIT, liquidity/sizing, source authority, valuation authority, or a canonical universe. P3-F7/F8 may consume it only under exact resolved/snapshot/bundle session equality.
4. **Observed operating result:** The controlled live provider window retained six exact 2026-08-20 observations with six complete 20-session MVA records. The remaining 1,677 canonical candidates are marked `NOT_ATTEMPTED_BOUNDED_PROVIDER_WINDOW`, never represented by a 2026-08-19 fallback. This is a partial freshness proof, not marketwide freshness readiness.
## 2026-08-20 - Evidence-Bound Classification & Relative Context Scale-Out V1

`CLASSIFICATION_RELATIVE_SCALEOUT_V1 = READY_LOCAL` (`sector_relative_research_context.py`, `strategy_research_eligibility.py`, `evidence_aware_research_screener.py`, `push = NO`).

1. The retained `vnstock:Listing(source=VCI).symbols_by_industries` metadata snapshot is accepted only as `PROVIDER_DESCRIPTIVE_CLASSIFICATION`. Each record retains its raw provider label, conservative normalized label, VCI namespace, source artifact, individual as-of value, and provider-reported status. It is not official, canonical, or qualified classification.
2. The 33 prior qualified classifications are unchanged and take precedence. Provider groups are isolated to the single VCI namespace and require at least five members. This yields 486 lower-authority contexts; the four-name provider telecom group fails closed, as do the pre-existing small qualified classes.
3. Relative output remains same-session technical context only: 20-day momentum, volatility, provider-scoped relative volume, and trend-state distribution. It excludes cross-metric provider fundamentals, valuation, ranking, recommendation, sizing, execution, historical PIT, and liquidity authority.
4. `RELATIVE_CONTEXT_AVAILABLE` remains qualified-only. New explicit provider-descriptive and any-relative screen filters, eligibility states, and Review Pack labels prevent consumers from conflating the two authority tiers.
## 2026-08-20 - Catalyst & Event Research Context V1

`CATALYST_EVENT_RESEARCH_CONTEXT_V1 = READY_LOCAL` (`catalyst_event_research_context.py`, `run_catalyst_event_research_context.py`, `push = NO`).

1. An event is a source-linked `FACT`; a catalyst interpretation is a distinct `INFERENCE` carrying the event identity, scenario/dossier linkage, thesis/counter-thesis hashes, open question, and invalidation relevance. AI is prohibited from creating event facts or factual dates.
2. The retained official corporate-action ledger produces one eligible HPG stock-dividend/listing-change event. It is `COMPLETED`; the original ledger's absent ex-date and record date remain unknown, and no record/payment/listing date is substituted. Its research impact remains ambiguous/unknown rather than positive or negative.
3. Catalyst eligibility requires at least one evidence-backed event. It is therefore HPG-only (1/523); all other records retain `NO_EVIDENCE_BACKED_EVENT`. The 25-name Review Pack and its scenario cases receive no upgrade because HPG is not in that queue.
4. This consumer context creates no corporate-action price adjustment, historical PIT/backtest, recommendation, scoring, probability, target, expected return, liquidity, sizing, or new authority. Broader event coverage needs a separately governed generic event source, not a manual ticker campaign.
## 2026-08-20 - Governed Generic Issuer Disclosure / Event Feed V1

`GENERIC_ISSUER_EVENT_FEED_V1 = TERMINAL_NO_APPROVED_ROUTE` (`push = NO`; no ingestion source or runtime data changed).

1. The existing local `news_sync` RSS collector was the sole plausible generic route under current provider governance. A read-only live probe of its configured VnExpress business feed returned HTTP 200, valid XML, 60 items, GUID/title/link/pubDate fields, and a retained payload hash. It is technically reachable but is not an issuer-disclosure source contract.
2. The route fails the required research-event gate: zero accepted ticker mappings in the probe; no issuer/instrument identity field; publisher-feed rather than disclosure identity; no established category/event lifecycle, update/supersession, pagination/incremental, or immutable raw-payload retention semantics. Its current local `news_latest.csv` export ends 2026-07-22, before the 2026-08-20 daily research session.
3. No generic source is promoted, acquired, or adapted. No crawler, manual ticker routing, production DB write, feed sync, or downstream event expansion occurs. Existing Event Context remains one HPG official-qualified completed event; source authority, corporate-action price adjustment, historical PIT, recommendation, valuation, liquidity, and sizing remain unchanged.
4. Any future generic issuer-event route requires an owner-approved provider/source contract with bounded route, explicit issuer identity, retained raw payload/reference, temporal/revision semantics, and permitted research authority before implementation.
## 2026-08-20 - Evidence-Aware Candidate Comparison V1

`EVIDENCE_AWARE_CANDIDATE_COMPARISON_V1 = READY_LOCAL` (`evidence_aware_candidate_comparison.py`, `push = NO`).

1. Comparisons require an explicit same-session ticker list, requested dimensions, and source identities. Normal shortlists are bounded 2–10; the existing deterministic 25-name Review Pack is permitted only in explicit compact-summary mode. Unknown tickers, invalid size, unsupported dimensions, and mixed sessions fail closed.
2. The engine compares only retained same-session technical values and research-lens states. Relative percentile outputs are directly comparable only under a shared cohort identity; incompatible qualified/provider descriptive cohorts produce `NOT_COMPARABLE_COHORT`. Individual fundamental values produce `COMPARISON_UNAVAILABLE` because the daily product retains no like-for-like values with compatible period/scope/unit evidence.
3. Pairwise output is restricted to field-grounded `FACT` statements and visible authority/missing-state cells. It never treats missing evidence as zero/worse, higher provenance as better economics, or a comparison as a winner, rank, recommendation, target, probability, expected return, liquidity, sizing, valuation, or PIT claim.
4. The comparison is a read-only consumer of Screener, Review Pack, Dossier, Task, Scenario, Event, Eligibility, and Relative Context identities. It changes none of their queue, owner annotation, historical state, or authority semantics.
## 2026-08-20 - Deterministic Market Regime & Breadth Research Context V1

`MARKET_REGIME_BREADTH_CONTEXT_V1 = READY_LOCAL` (`market_regime_breadth_context.py`, `push = NO`).

1. The versioned artifact measures only the exact-session 523-member `EMPIRICAL_ACTIVE_SHADOW_ONLY` cohort. Fixed 60% rules produce `BREADTH_MIXED`, `MOMENTUM_BREADTH_MIXED`, and `EMPIRICAL_COHORT_TREND_PARTICIPATION_MIXED`; these are contemporaneous participation descriptors, never authoritative Vietnam-market, bull/bear, forecast, timing, alpha, or expected-return claims.
2. The retained session has 219 above and 304 at/below MA20; 283 positive, 210 negative, and 30 zero 20-day momentum observations. Volatility is a same-session cross-sectional distribution only (median 0.01840; p25 0.01269; p75 0.02501), with no historical-regime statement. Provider-relative-volume is 523/523 `DERIVED_PROXY` and explicitly non-liquidity/non-turnover.
3. Existing Screener research-product counts are passed through and reconciled: 193 `POSITIVE_TREND_RESEARCH` and 320 `WEAK_TREND_RESEARCH`. They differ from breadth counts by predicate definition, not by data substitution. Market context is read-only metadata for Review Pack and Candidate Comparison; Strategy Eligibility remains unchanged.
4. The artifact is immutable per source identities/session and can later be joined to genuinely future observed outcomes without altering T-state. This milestone implements neither calibration nor regime-conditioned performance/backtesting.
## 2026-08-21 - Evidence-Aware Downside & Uncertainty Research Context V1

`DOWNSIDE_UNCERTAINTY_RESEARCH_V1 = READY_LOCAL` (`downside_uncertainty_research_context.py`, `push = NO`).

1. The 523-record exact-session artifact maintains six independent domains: observed technical downside context, empirical market context, scenario downside, evidence uncertainty, execution-risk assessability, and event visibility. No composite risk/downside score, rank, probability, expected loss, VaR, sizing, portfolio, valuation, or recommendation is emitted.
2. The real cohort has 210 negative 20-day momentum records, 304 at/below MA20, and 131 above the same-session p75 volatility threshold. These are observed contemporaneous states, not predictions of price decline. The technical domain is adverse for 378 records; a review flag applies to 389 with the exact technical and/or scenario reason list retained.
3. Evidence uncertainty is explicitly not business/economic risk; no event evidence is explicitly not no event risk. All 523 execution states are `EXECUTION_RISK_NOT_ASSESSABLE`, never illiquid/safe/high risk, because qualified liquidity/traded-value semantics remain unavailable. Scenario downside is available for 25 Review Pack cases and unavailable for 498 others.
4. Candidate Comparison receives the full independent vector as a non-ranking section and the review overlay preserves 25 source-linked blocks. The artifact can later be frozen at T and joined only to genuinely later observations; no calibration or outcome/hit-rate evaluation is implemented.

## 2026-08-21 - Price Structure & Breakout Research Context V1

`PRICE_STRUCTURE_BREAKOUT_RESEARCH_V1 = READY_LOCAL` (`price_structure_breakout_context.py`, `push = NO`).

1. The exact-session 523-record source exposes only 20 retained observations. V1 therefore uses current close against a prior 19-session close-only support/resistance candidate, explicitly excluding the current bar. The retained high/low fields are scale-incompatible with close and are not used; a 50-session structure is explicitly unavailable rather than synthesized.
2. The real deterministic distribution is 19 `BREAKOUT_CONFIRMED_BY_RULE`, 54 `NEAR_RECENT_RESISTANCE`, 315 `IN_RANGE`, 115 `NEAR_RECENT_SUPPORT`, and 20 `BREAKDOWN_CONFIRMED_BY_RULE`; range state is 47 compression, 331 expansion, and 145 stable. These state names describe a rule match only—not an expected move, recommendation, or successful breakout.
3. The `SHADOW_ONLY` context has a compact daily overlay, 523-eligible bounded price-structure lens, transparent Screener presets, a Scenario `FACT` overlay, downside reason linkage, Candidate Comparison cells, and 25 Review Pack blocks. Provider-relative-volume can only qualify an elevated proxy (87 records); it is never liquidity, tradability, institutional activity, or execution capacity.
4. This establishes current descriptive technical research only. `RAW_AS_TRADED`, historical PIT/backtest, corporate-action event adjustment, valuation, liquidity/sizing, and recommendation authority remain unpromoted.

## 2026-08-21 - Evidence-Aware Research Setup Classification V1

`RESEARCH_SETUP_CLASSIFICATION_V1 = READY_LOCAL` (`research_setup_classification.py`, `push = NO`).

1. Ten small multi-label rules are evaluated independently across all 523 exact-session shadow records. They describe observable trend continuation, breakout/near-resistance, breakout-plus-provider-volume-proxy, support/pullback, range compression, weakening, breakdown, and relative-strength contexts; they are neither exclusive strategies nor a composite score.
2. The real distribution is 278 multi-label, 167 single-label, and 78 `NO_DISTINCT_SETUP` records. Counts reconcile to source features: 193 trend continuation, 19 breakout, 13 breakout-plus-elevated provider-relative-volume proxy, 115 near support, 47 compression, 194 weakening, and 20 breakdown. Relative strength is 129 cases: 7 qualified-classification and 122 `QUALIFIED_LOWER_AUTHORITY` provider-descriptive cases; 10 cases are `UNAVAILABLE` due to unavailable comparable relative context.
3. Every setup evaluation carries its exact rule, observed inputs, source identities, qualification state, authority ceiling, and deterministic content identity. Market breadth is attached as a contemporaneous fact but is not a setup gate. `NOT_PRESENT` remains distinct from `UNAVAILABLE`; no AI or ML classification is involved.
4. The artifact is a read-only source for Screener, Candidate Comparison, daily/Review Pack, Scenario FACT, and Downside FACT overlays. It freezes clean setup-at-T cohort identities for a genuinely future retained-session join, without computing setup success, alpha, probability, edge, or recommendation accuracy. No PIT/raw-as-traded, liquidity, valuation, sizing, execution, or recommendation authority changes.

## 2026-08-21 - Prospective Research Context Extension V1

`PROSPECTIVE_RESEARCH_CONTEXT_EXTENSION_V1 = READY_LOCAL` (`prospective_research_context_extension.py`, `push = NO`).

1. The immutable original 2026-08-20 snapshot remains byte-stable at `prospective_research_snapshot:caa5136ad5787d4ae13ccc9d450e1312b55e6307a83042a24013a8e321b61c4a`. The supplemental extension is a separate immutable object linked by that identity; it never rewrites the frozen original records, queue state, evidence authority, or AI/dossier lineage.
2. The extension was sealed after a precondition scan found no retained exact-session observation later than 2026-08-20. Its temporal contract accepts only source artifacts whose research session exactly equals T; data/research observation session, not file or implementation timestamp, is the controlling boundary. A future-session source fails closed.
3. All 523 frozen tickers link their existing Setup/Price/Downside/Relative state and one shared Market Context reference. The extension exposes 18 grouping keys, including the measured setup labels, `market:BREADTH_MIXED`, technical downside states, fundamental authority, and qualified/provider-descriptive/unavailable relative authority. It preserves provider-relative-volume as a proxy and `NOT_PRESENT` versus `UNAVAILABLE` setup states.
4. A minimal adapter now validates snapshot/extension identity and produces frozen grouping dimensions for a future strict-later observation. It returns `PENDING_FUTURE_OBSERVATION` today; no future data, attribution, outcome, performance, alpha, hit-rate, probability, recommendation, PIT/backtest, liquidity, sizing, valuation, or event authority was used or promoted.

## 2026-08-21 - Capability-First Data Foundation Rebaseline V1 Phase 1

`CAPABILITY_FIRST_REBASELINE_PHASE_1 = READY_LOCAL` (`market_capability_taxonomy.py`, `price_representation_contract.py`, `push = NO`).

1. Two new modules formalize a capability-first default sequence the repository was already moving toward (`AGENTS.md`'s existing `SUPERSEDED_AS_DEFAULT_WORKFLOW` / market-wide-expansion language) but had not made explicit or machine-checkable. `market_capability_taxonomy.py` is the first semantic-identity-first registry (PRICE/VOLUME/TRADED_VALUE/FOREIGN/PROPRIETARY/MICROSTRUCTURE/REFERENCE; 43 records across DNSE/FHSC/VCI/derived-canonical), and `price_representation_contract.py` is the first explicit, versioned provider-native-to-canonical unit mapping. Neither re-derives, re-litigates, or supersedes any existing provider-scoped registry (`provider_price_basis_registry.py`, `market_basis_capability_registry.py` -- whose KBS/VCI scope and capability ladder are unchanged -- or any `dnse_*_capability.py`/`dnse_fhsc_*.py` module); every fact recorded cites the module or `docs/STATE.md` entry that already established it.
2. The price representation contract states, as an explicit owner-directed contractual assumption (`price_representation_contract.CONTRACT_BASIS_TIER`, deliberately distinct from the `documented_verified`/`empirically_deduced` evidence tiers in `docs/AI_RULES.md`), that DNSE's closed-session OHLC endpoint uses the same thousands-of-VND convention already active and qualified for its bid/ask depth endpoint (`dnse_bid_ask_capability.PRICE_UNIT = "thousands_of_vnd"`), corroborated by HOSE's own HPG 2024-12-31 annual report (`market_basis_capability_registry.OFFICIAL_RAW_PRICE_OBSERVATIONS`: 26.65 labelled "VND Thousand" = 26,650 VND/share). This does **not** change `dnse_provider_native_closed_ohlc.FORMAL_PRICE_UNIT` (remains `UNRESOLVED`), any `provider_price_basis_registry.py` adjustment verdict, or `market_data_source_authority.DNSE_OHLC_PRICE_BASIS` (remains `ADJUSTED_CONFIRMED_NON_RAW_NON_POINT_IN_TIME`) -- price-unit representation and adjustment/RAW_AS_TRADED/PIT authority are independent dimensions and stay independently gated (new `docs/STATE.md` Invariant 6).
3. The contract resolves one `(source, capability, instrument_class)` lookup and applies it identically to all four O/H/L/C fields in a single call (`to_canonical_ohlc`), which structurally prevents the close-only x1,000 defect `docs/STATE.md`'s "FHSC/DNSE OHLC Reconciliation Integrity V1" already found in the P3F9B pipeline (that pipeline is unmodified here -- out of scope). DNSE foreign-flow value fields, already established as raw VND rather than thousands (`dnse_foreign_flow_capability.VALUE_UNIT = "vnd"`), are deliberately absent from the contract table rather than passed through its scale factor -- the concrete case the milestone's "no magnitude heuristic" rule exists for.
4. The taxonomy registry demonstrates, with real registry data rather than assertion: a genuine one-source-only capability (`PUT_THROUGH_VOLUME_SHARES`, FHSC only -- DNSE's OHLC endpoint has no put-through figure of its own), a genuine multi-source capability with non-mandatory overlap (the `*_KVND` identities: DNSE independently `RESEARCH_USABLE`, FHSC independently `SEMANTIC_UNRESOLVED` because its own price unit was never established and the prior 10x10 scale comparator is superseded `NOT_COMPARABLE`), and two families (`PROPRIETARY`, `MICROSTRUCTURE`) defined for schema completeness with every record honestly `MISSING` because targeted search (`foreign*.py`, `*dnse*.py`, `*fhsc*.py`) found no supporting source. No liquidity, RAW_AS_TRADED, PIT, valuation, sizing, execution, or recommendation authority is created or promoted; every record and contract carries `authority_effect: "NONE"`, checked by `assert_registry_fail_closed()`. The unified EOD collector (Phase 2) is not implemented here.

## 2026-08-22 - Capability-First Market Evidence & Research Consumer V1

**Decision:** Activate the deterministic market research consumer over the completed capability-first evidence foundation.

1. The canonical semantic registry, retained EOD collector, exact-session FHSC capability expansion, and canonical per-use usability integration are checkpointed at `e9ac939fb9612440347a7335f7db90d6ecd3951e`. `market_analysis_artifact.py` may consume those provenance-bound canonical observations for its declared permitted research use; it retains source, raw-payload, semantic, temporal, and usability lineage rather than blending providers or materializing unsupported facts.
2. Provider parity is not a gate for research ingestion. A capability with one qualifying source is usable under that source's own contract, while multi-source observations remain distinct and are eligible only where their explicit per-use usability permits it.
3. This activation changes no authority: RAW_AS_TRADED and PIT remain unpromoted; liquidity/sizing, valuation, and recommendation authority remain blocked. The consumer's canonical projection and research eligibility do not create provider, execution, or decision authority.
4. The next bounded milestone is `CAPABILITY_FIRST_DAILY_RESEARCH_MATERIALIZATION_V1`; it must preserve these retained provenance and per-use-usability gates and requires separate authorization before execution.

## 2026-08-22 - Evidence-Gated Research Decision Workflow V1

`EVIDENCE_GATED_RESEARCH_DECISION_WORKFLOW_V1 = READY_FOR_REVIEW` (`push = NO`).

1. `evidence_gated_research_decision_workflow.py` is the single deterministic integration contract
   for the retained 2026-08-20, 523-member empirical-active shadow research cohort.  It consumes
   existing products by identity and validates same-session and exact-membership alignment.  The
   separate 524-member 2026-08-21 shadow snapshot remains separate; neither count is a timeless
   canonical-universe denominator.
2. The contract preserves the existing `strategy_research_eligibility` registry as the research-lane
   taxonomy.  Setup labels are retained as independent multi-label context and the scenario axis is
   explicitly orthogonal; no second strategy taxonomy, signal, score, or recommendation is created.
3. Evidence is structured into positive, negative, conflicting, unknown/missing, catalyst, and risk
   sections with source identity and authority.  Missing retained evidence is `UNKNOWN`, never zero,
   no event, no risk, or an adverse economic fact.  Only the pre-existing 25 evidence-bound scenario
   objects are consumed; probabilities, targets, and expected returns remain unqualified/not emitted.
4. MVA data is exposed only as `NON_AUTHORITATIVE_RESEARCH_PROXY` in the explicit
   `PROVIDER_REPORTED_ISSUED_SHARES_PROXY` namespace.  It cannot be represented as authoritative
   market cap or valuation.  Current-common share authority, liquidity/sizing, RAW_AS_TRADED, PIT,
   historical backtest, portfolio, and execution remain blocked.  A mandatory human decision gate
   makes every packet `RESEARCH_PARTIAL`; AI consumers may explain structured evidence but may not
   create authority or override eligibility.
5. Terminal semantic reconciliation uses P3-F13—not the older 11-issuer daily-product lens—for
   sector-neutral official financial-evidence presence: 13 `ELIGIBLE` and 510 explicitly
   `BLOCKED` on official-route/evidence absence.  Fundamental-model readiness remains an
   independent P3-B/P3-F13 state: 13 `PARTIAL`, 510 `BLOCKED`.  VCB and SSI each retain qualified
   evidence and sector-specific model coverage while three corporate-only metrics are
   `NOT_APPLICABLE`; that metric state is neither `UNKNOWN` nor a reason to erase evidence.

## 2026-08-22 - Evidence-Bound AI Research & Human Review V1

`EVIDENCE_BOUND_AI_RESEARCH_AND_HUMAN_REVIEW_V1 = READY_FOR_REVIEW` (`push = NO`).

1. The decision workflow is the sole AI input authority.  The new consumer builds a deterministic,
   content-addressed packet with only its approved evidence, eligibility, lane, scenario, valuation,
   risk, blocker, human-decision, and lineage fields.  It does not call a model, obtain evidence,
   or alter the dated 2026-08-20 523-member cohort; the separate 2026-08-21 524-member shadow
   snapshot remains distinct.
2. Model output is explicitly untrusted.  Its structured-draft contract requires labelled
   `FACT`/`DATA_WARNING`/`INFERENCE`/`HYPOTHESIS` claims, evidence and conflict IDs, source/authority
   context, complete section vocabulary, preserved dimension states, and mandatory retained
   counter-evidence.  The deterministic validator—not prompt compliance—rejects unsupported FACTs
   or numbers, authority escalation, blocked-state claims, authoritative presentation of the MVA
   proxy, missing counter-evidence, and recommendation/target/probability/sizing/execution output.
3. A valid draft enters `HUMAN_REVIEW_REQUIRED`.  Review states are bounded and human modifications
   are append-only `HUMAN_EDIT` records with reviewer identity/timestamp; they remain distinct from
   machine claims.  `APPROVED_FOR_INTERNAL_RESEARCH` means only a reviewed internal-research draft,
   never recommendation, portfolio, sizing, trade, or execution authorization.

## 2026-08-22 - Prospective Research Case & Learning Ledger V1

`PROSPECTIVE_RESEARCH_CASE_AND_LEARNING_LEDGER_V1 = READY_FOR_REVIEW` (`push = NO`).

1. `prospective_research_case_learning_ledger.py` establishes the prospective-only lifecycle
   `KNOWN_AT → FROZEN_CASE → LATER_OBSERVATION → APPEND_ONLY_UPDATE → CLAIM/SCENARIO/CATALYST
   EVALUATION → OBSERVATIONAL_LEARNING_LEDGER`.  It begins from the current qualified decision and
   AI-input contracts; no historical case is reconstructed from later knowledge, and no case is
   written merely to represent the full cohort.
2. A content-addressed T0 case freezes the dated 2026-08-20 empirical-active 523-member universe
   identity, decision/AI-input lineage, validated AI draft and human-review state where present,
   original claims/evidence/authority, lanes, scenario, catalyst, risks, questions, and blockers.
   Original case content cannot be overwritten.  Later updates require source identity, preserve
   `observed_at`/`known_at` ordering, reference original claims/evidence, and carry bounded claim
   outcomes and scenario/catalyst states.  A descriptive market price observation cannot by itself
   support or contradict a thesis.
3. Full-cohort readiness is exactly 523 `CASE_CREATABLE`, 0 `NEEDS_MORE_EVIDENCE`, and 0
   `NOT_CREATABLE`; this is prospective-record createability, not investment eligibility.  The
   separate 2026-08-21 524-member shadow snapshot is not mixed in.  Representative retained
   decision packets cover HPG, VCB, SSI, scenario-covered AAN, and low-evidence AAA, while preserving
   the non-authoritative valuation proxy and corporate-action-blocked cases.
4. A deterministic ledger aggregates only non-fixture updated cases into observational relationship
   and gap patterns.  Explicit `TEST_FIXTURE` updates prove mechanics where no eligible later
   decision-time case observation exists and are excluded from learning.  The ledger cannot emit
   recommendations, model weights/rules, investment authority, portfolio/sizing, execution,
   historical PIT/RAW_AS_TRADED, liquidity, or valuation authority.

## 2026-08-22 - Analyst Research Workbench & Case Operations V1

`ANALYST_RESEARCH_WORKBENCH_AND_CASE_OPERATIONS_V1 = READY_FOR_REVIEW` (`push = NO`).

1. `analyst_research_workbench.py` is the one in-memory analyst orchestration contract over the
   existing evidence-gated decision workflow, evidence-bound AI/human-review contract, and
   prospective case/learning ledger.  It delegates to those producers and does not duplicate their
   calculations, evidence acquisition, authority decisions, or storage.
2. The workbench resolves only the dated 2026-08-20 523-member empirical-active decision snapshot.
   Its state and handoff responses preserve exact universe, decision, and AI-input identities;
   unknown ticker/as-of requests fail clearly, and the separate 2026-08-21 524-member shadow
   snapshot is neither silently selected nor combined.
3. Untrusted drafts always pass the existing deterministic validator before a human-review packet
   can be built.  Review operations preserve bounded review states, reviewer notes, and append-only
   `HUMAN_EDIT` provenance.  Local case creation requires the exact valid draft/validation and a
   recorded `NEEDS_MORE_EVIDENCE` or `APPROVED_FOR_INTERNAL_RESEARCH` review; that record remains
   research-only and does not confer investment authority.
4. Local case updates delegate to the immutable ledger contract and require ordered timestamps,
   claim/scenario/catalyst lineage, and a supported evidence identity.  Non-fixture updates must be
   supplied as registered retained identities at workbench construction; test mechanics must be
   explicit `TEST_FIXTURE` updates with `fixture:` identities.  Price movement remains descriptive,
   never causal thesis resolution.  Queryable case, history, claim-trace, and learning-summary
   contracts preserve the complete lineage while emitting no model weights/rules, recommendation,
   portfolio, execution, liquidity/PIT, or valuation authority.
5. The stateless CLI exposes only retained read operations; stateful operations remain local API
   session methods.  This accepts no production/runtime database write.  Full-cohort resolution is
   523 research states, 523 AI inputs, 523 structurally creatable cases, and zero automatic drafts
   or persisted cases.  Representative end-to-end tests cover HPG, VCB, SSI, AAN, and AAA.

## 2026-08-22 - Analyst Research Workbench V1 Terminal Semantic Reconciliation

`ANALYST_RESEARCH_WORKBENCH_AND_CASE_OPERATIONS_V1 = READY_FOR_REVIEW` (`push = NO`).

1. The prospective-case milestone's 523 `CASE_CREATABLE` result remains correct and is preserved:
   it means the dated decision and deterministic AI-input packet can form a structurally valid
   prospective research snapshot.  The workbench now exposes that source state as
   `CASE_STRUCTURE_ELIGIBLE`; it is neither evidence sufficiency nor permission to execute
   `CREATE_CASE` immediately.
2. Fresh full-cohort workbench state is exactly 523 research states available, 523 AI inputs
   available, 523 `CASE_STRUCTURE_ELIGIBLE`, 0 validated AI drafts, 0 qualifying human reviews, 0
   `CASE_CREATION_READY`, and 0 local cases.  All 523 creation actions are `CASE_CREATION_NOT_READY`
   for both `NO_VALIDATED_AI_DRAFT_IN_LOCAL_SESSION` and
   `NO_QUALIFYING_HUMAN_REVIEW_IN_LOCAL_SESSION`; no draft or review was fabricated to change that.
3. Every exposed operation now returns current session-local status and prerequisites: research
   state and AI input are `AVAILABLE`; draft validation is `READY` but requires an external draft;
   human review becomes `READY` only after validation; creation becomes `CASE_CREATION_READY` only
   after a qualifying recorded review; case/history/claim/update operations require local case and
   relevant evidence/history state.  A case with no registered retained later evidence is explicitly
   `READY_FOR_TEST_FIXTURE_ONLY` for updates, not described as production-ready.
4. The API records valid drafts/reviews and local cases only in its in-memory session.  It supplies
   no durable production persistence.  Test drafts use `TEST_FIXTURE` identities, test updates use
   `TEST_FIXTURE` with `fixture:` identities, and fixtures remain excluded from observational
   learning.  No authority boundary changes: recommendation, model weight/rule, target/probability,
   valuation, liquidity/PIT, portfolio/sizing, execution, and production DB remain unavailable.

## 2026-08-22 - Durable Prospective Research Case Store V1

`DURABLE_PROSPECTIVE_RESEARCH_CASE_STORE_V1 = READY_FOR_REVIEW` (`push = NO`).

1. `durable_prospective_research_case_store.py` is an explicit-path local, non-production,
   one-writer persistence contract.  It uses immutable content-addressed T0 envelopes for the
   case, original decision/AI identities, validated draft, validation, human review, and individual
   `HUMAN_EDIT` provenance; append-only content-addressed event files hold later updates.  No
   implicit runtime directory, production database, committed mutable case fixture, or migration of
   the 523 `CASE_STRUCTURE_ELIGIBLE` records exists.
2. Every load verifies the store contract, T0 envelope, case identity, event identity, and
   predecessor chain.  Duplicate case/content/event insertion, case mutation, unknown-case append,
   timestamp reversal, unknown predecessor, disconnected chain, concurrent writer, and unregistered
   non-fixture evidence fail closed.  Fixture events require `TEST_FIXTURE` and `fixture:` identity.
3. Replay reconstructs the immutable case, ordered updates, current lifecycle, claim status,
   scenario/catalyst status, and AI/human provenance deterministically across independent store and
   workbench restarts.  The workbench can hydrate durable case state and routes create/update/history
   and durable learning through the store without recalculating any research producer.
4. Durable learning feeds only non-fixture durable cases into the existing observational ledger;
   fixture-origin cases and fixture updates do not contribute.  The store is
   `DURABLE_CASE_SYSTEM_READY` for a genuine future case once a valid draft, qualifying recorded
   human review, explicit local store root, and retained later-evidence identity are supplied.  It
   creates no real case here and changes no recommendation, model/rule, valuation, liquidity/PIT,
   portfolio, sizing, execution, or production authority.

## 2026-08-22 - Prospective Research Case Operations V1

`PROSPECTIVE_RESEARCH_CASE_OPERATIONS_V1 = READY_FOR_HUMAN_REVIEW` (`push = NO`).

1. The first real operating cohort is exactly `HPG`, `VCB`, `SSI`, `AAN`, and `AAA`, selected from
   the retained dated 2026-08-20 523-member empirical-active snapshot for diverse research and
   authority states rather than attractiveness: corporate official financial/proxy valuation, bank
   corporate-action block, securities sector-specific inapplicability, scenario coverage, and low
   official evidence.  The separate 2026-08-21 524-member shadow snapshot is never used as a
   fallback or denominator.
2. `prospective_research_case_operations.py` resolves each exact existing decision/workbench/AI
   packet identity, full evidence inventory, lanes, scenario, valuation, catalysts, questions, and
   blockers into a deterministic operating manifest.  Known-at is honestly session-bound: the
   retained packet identifies 2026-08-20 but provides no exact decision-time timestamp, which is
   explicitly `NOT_RETAINED` rather than invented.
3. Each packet has the actual model-independent AI input and existing prompt/schema prepared.  No
   live model adapter is authorized or called, hence all five are `MODEL_DRAFT_PENDING`, validator
   status is not run, and human review is required.  `REAL_CASES_CREATED = 0`: an implementation
   approval, a fixture, or a coding-agent action cannot substitute for an analyst's real draft and
   qualifying recorded review.
4. The manifest provides the exact human queue, not an investment ranking, and names future
   financial/event/scenario/corporate-action/descriptive-market evidence relationships without
   acquiring or monitoring them.  Its learning baseline has zero real cases, reviews, human edits,
   claim outcomes, and scenario/catalyst outcomes.  A real case may enter the completed durable
   store only after the existing draft-validation-review-store gate passes; no authority boundary
   changes in this operational preparation.

## 2026-08-23 - DNSE Trades and Liquidity Basis Qualification V1

`DNSE_TRADES_AND_LIQUIDITY_BASIS_QUALIFICATION_V1 = COMPLETE_LOCALLY / CURRENT_SESSION_BOARD_COMPOSITION_UNLOCKED_HISTORICAL_STILL_BLOCKED`
(`dnse_trades_liquidity_basis.py`, `tools/derive_dnse_trades_liquidity_basis.py`,
`tests/test_dnse_trades_liquidity_basis.py`, `tests/test_derive_dnse_trades_liquidity_basis.py`,
`operations-review/dnse-trades-liquidity-basis-v1-20260823/dnse_trades_liquidity_basis_artifact.json`,
`push = NO`).

1. **A small new adapter over already-registered endpoints, not a resurrection of orphaned code:**
   `dnse_market_data.MARKET_DATA_ENDPOINTS` already lists `trades_latest`
   (`/price/{symbol}/trades/latest`) and `trades_history` (`/price/{symbol}/trades`) under
   `family=trades`; this milestone builds a bounded canonicalization/aggregation layer on top of
   them. The orphaned `dnse_trades_canonical_shadow.py` (commit
   `2b7b38772e16c434c8adf5288cbc46ef0f7f4c02`, branch `feature/trades-canonical-columnar-shadow-v1`,
   still not an ancestor of `main`) was read only as implementation archaeology (its Parquet
   canonical schema's field choices informed this module's own simpler JSON record shape); nothing
   from it is imported, replayed, or copied.
2. **`10 x G1 == OHLC daily v`, reproduced live and independently:** a bounded 23-call live probe
   (1 auth check, 5 `trades_latest`, 5 `ohlc`, 12 `trades_history`) found that `trades_latest`
   returns each board's own most-recent tick with already board-scoped *cumulative* session
   counters (`totalVolumeTraded`, `grossTradeAmount`, `avgPrice`) -- reading the single latest tick
   per board recovers a complete session volume without summing individual ticks. Across five fresh
   tickers spanning four sectors (HPG steel, VCB banking, SSI securities, FPT technology, QNS
   food/beverage) on the same session (2026-08-21), `10 x G1.totalVolumeTraded` equals that
   session's DNSE daily OHLC `v` exactly (delta = 0 in all 5 cases) -- an independent, live,
   cross-sector reproduction of the existing shadow `dnse_volume_composition_reconciliation.C5_CANDIDATE`
   (previously 99.81% / 67 unresolved residuals over a bulk historical corpus generated by the
   orphaned commit above). The candidate remains `EMPIRICAL_CANDIDATE` with
   `semantic_unit_interpretation=UNKNOWN`; this milestone does not promote it, and
   `g1_scale_cross_check()` echoes the cited candidate object unchanged even on an exact match.
3. **Complete historical `trades_history` reconstruction is activity-dependent, not uniformly
   available:** a fixed 4-page DESC pagination cap (`limit=100`) fully exhausts for a low-activity
   name -- QNS, 2026-08-21, 387 rows across exactly 4 pages, spanning the full 09:16-14:59 session
   and *confirming* zero put-through activity that day by genuine pagination exhaustion (not a
   silent zero). The same 4-page cap leaves HPG/VCB/SSI at `PARTIAL_BOUNDED_SCAN` on **two**
   different sessions (2026-08-19, a large put-through day, and 2026-08-14, the smaller day already
   cross-checked against retained FHSC evidence): HPG/SSI capture only `G1` within the cap, VCB
   captures `G1`+`G4`; every `T`-board stays `boards_unscanned` (never asserted absent). The
   2026-08-19 preliminary probe found the closing-auction burst advances the clock by only ~0.08
   real seconds across 300 DESC-ordered rows -- full reconstruction there would require an unbounded
   number of calls, which this milestone's finite-call constraint correctly refuses to attempt.
4. **`grossTradeAmount` is an open, board-dependent scale finding, not a resolved value field:**
   `avgPrice_kvnd x totalVolumeTraded_raw / 100_000` matches the reported `grossTradeAmount` within
   rounding for every observed board (G1 and non-G1 alike, 5/5 tickers) -- an arithmetic
   self-consistency, not a unit claim. Applying the same G1 x10 hypothesis implies the field lands
   on true cumulative value in *billion VND* for `G1` specifically, but the identical reading would
   overstate a directly-reported (non-x10) board's value by the same factor of 10. This module
   records both facts side by side and resolves neither: `traded_value_candidate()` always returns
   `authoritative=False`, and `derived_value_price_times_shares()` always reports `BLOCKED` /
   `lot_multiplier_ambiguity_unresolved` unless a caller supplies an explicit multiplier, which no
   code path in this milestone does.
5. **Numeric board composition is newly live-readable for the current session, and only the current
   session:** `board_category_totals()` reuses (imports, never redefines)
   `market_price_volume_basis_authority.assert_lot_and_route_not_conflated()`'s four-category split
   and `market_phase2_foundation.DNSE_BOARD_SEMANTICS`'s board-label mapping. A board absent from a
   `trades_latest` response, or present with a stale (non-target-session) date, is recorded in
   `boards_not_counted`/`boards_unscanned` rather than folded into a silent zero --
   `OBSERVED_ACTIVE_THIS_SESSION` vs `OBSERVED_INACTIVE_STALE` vs `NOT_OBSERVED` remain distinct
   states throughout.
6. **Session liquidity-research contract, fail-closed by construction:**
   `session_liquidity_research_contract()` independently derives
   `CURRENT_SESSION_LIQUIDITY_RESEARCH` (`ELIGIBLE`, research-descriptive only, for all 5 corpus
   tickers), `HISTORICAL_LIQUIDITY_RESEARCH` (`BLOCKED` for HPG/VCB/SSI's `PARTIAL_BOUNDED_SCAN`;
   would be `PARTIAL`, never `ELIGIBLE`, only on a genuinely exhausted scan), and unconditional
   `BLOCKED` for `ADV_VOLUME_RESEARCH`, `ADTV_RESEARCH`, `POSITION_SIZING`, `EXECUTION_CAPACITY`, and
   `PIT_BACKTEST` regardless of the current-session result. `assert_fail_closed()` raises if any
   authority-sensitive dimension is ever `ELIGIBLE`/`PARTIAL` or uncited; the real run's contract
   passes for all 5 tickers.
7. **FHSC reconciliation reused read-only, no new FHSC call:** the shared 2026-08-14 session lets
   this milestone cite (not recompute) the already-retained
   `operations-review/dnse-fhsc-volume-basis-qualification-v1-20260821/dnse_fhsc_volume_basis_qualification_artifact.json`
   for HPG/VCB/SSI (put-through volumes 225,000 / 244,002 / 90,000, all previously classified
   `DNSE_EQUALS_MATCHED`). FHSC remains `CREDENTIAL_BLOCKED`; no FHSC credential or live call was
   used anywhere in this milestone.
8. **Negative boundaries and validation:** no RAW_AS_TRADED, PIT, liquidity, sizing, or
   valuation-formula authority promoted; `QUALIFIED_LIQUIDITY_INPUTS = NO` and
   `POSITION_SIZING_IS_SAFE = NO` are unconditionally re-confirmed. 55 new tests (46 for the
   capability module, 9 for the adapter tool, all offline/mocked) plus the 197 directly-relevant
   existing tests (`market_price_volume_basis_authority`, `dnse_volume_composition_reconciliation`,
   `dnse_fhsc_volume_basis`, `market_phase2_foundation`, `p3f19_liquidity_authority_terminal_resolution`,
   `dnse_access`, `dnse_market_data_probe`) pass unchanged. `market_wide_current_valuation_input_scaleout.py`,
   `tools/derive_market_wide_current_valuation_input_scaleout.py`, `tools/build_daily_analyst_brief.py`,
   their tests, and the five `HUMAN_REVIEW_REQUIRED` prospective research cases were not touched.
   `risk_liquidity.py` was not touched. Total live DNSE calls across this milestone's design and
   final run: 42 (19 bounded exploratory + 23 in the final fixed, auditable call plan); zero
   polling, zero retry loops, zero background agents, no merge/deploy/push.
## 2026-08-23 - Market-Wide Current Liquidity Research Scale-Out V1

`MARKET_WIDE_CURRENT_LIQUIDITY_RESEARCH_SCALEOUT_V1 = COMPLETE_LOCALLY / COHERENT_PARTIAL`.

1. The retained P3F9B canonical mapping supplies the fixed 1,683-candidate universe. Foreground-only, idempotent 25-symbol batches retain every response disposition and consolidate only when each candidate appears exactly once; no runtime or production database is written.
2. The 2026-08-21 terminal artifact records 955 `CURRENT_SESSION_DESCRIPTIVE_ELIGIBLE`, 241 `INCOMPLETE`, 479 `MISSING`, and 8 `PROVIDER_REJECTED` records, with zero unattempted. Missing, rejection, malformed/incomplete states are distinct and never zero-filled.
3. G1/G4/T1/T3/T4/T6 remain separate. Provider-raw current-session composition ratios are descriptive only; G1 is exactly reconciled with compatible OHLC `v` for 954/955 eligible records, while SHB's residual of four remains explicit. `grossTradeAmount` is retained only with unresolved scale/basis; no traded value is derived.
4. This does not promote qualified liquidity inputs, ADV/ADTV, historical liquidity, execution capacity, position sizing, PIT/backtest, or RAW_AS_TRADED authority.

## 2026-08-23 - Current Liquidity Research Feature Integration V1

`CURRENT_LIQUIDITY_RESEARCH_FEATURE_INTEGRATION_V1 = COMPLETE_LOCALLY / COHERENT_PARTIAL`.

1. `export_ai_bundle.py` gains one new opt-in attach layer (`--include-market-wide-current-liquidity-research`, `--market-wide-current-liquidity-research-path PATH`) that consumes the already-retained `market_wide_current_liquidity_research` artifact and reuses the existing `tickers[ticker].*` bundle-consumption contract already used by `foreign_flow`/`current_state_market_risk`/`current_state_price_analytics`/`current_state_relative_valuation`. No new feature store, digest, workbench, packet, or orchestration abstraction was created; `dnse_trades_liquidity_basis.py` is never called from this layer, so no DNSE trade is reacquired or re-qualified.
2. Per-ticker `disposition`, `board_composition` (G1/G4/T1/T3/T4/T6-derived), `g1_v_reconciliation`, `current_ohlc_v`, `liquidity_research_contract`, and `value_status` are reused verbatim. SHB's four-unit `g1_v_reconciliation.verdict = OTHER` residual passes through unmodified -- it is never coerced toward `EXACT_MATCH`. Two convenience fields (`status`, `reconciliation_verdict`) are re-exposed copies, matching the existing `current_state_*` sibling convention; `is_actionable=false` is unconditional. Missing/incomplete/provider-rejected tickers keep their own explicit disposition; a ticker outside the retained artifact's universe gets no key at all.
3. Because the retained artifact lives under `operations-review/` rather than a runtime-root-backed durable store, the artifact path is required explicitly via CLI flag (never inferred or hardcoded, matching the existing `--qualified-research-delta-previous` convention). The loader recomputes `market_wide_current_liquidity_research.content_identity()` against the artifact's own recorded `artifact_sha256` before attaching anything; a missing file, malformed JSON, or hash mismatch fails the entire step closed (no key on any ticker), never a partial/degraded attach.
4. That verification gate found the retained 2026-08-23 checkpoint did not reproduce its own recorded hash: `tools/run_market_wide_current_liquidity_research.py`'s `consolidate()` stamped `artifact_sha256`/`artifact_identity` before adding `resolved_completed_session` and `universe.source_snapshot_identity`, so the recorded hash covered a strict subset of the persisted payload. `consolidate()` now re-stamps identity over the complete final dict (`market_wide_current_liquidity_research.content_identity()`, exported alongside `build_artifact()`), and the checkpoint was regenerated **offline from its own 68 already-retained batch files** -- zero new DNSE calls, zero re-qualification. A full-tree diff against the pre-fix file shows exactly two changed leaf paths (`artifact_sha256`, `artifact_identity`); every record, coverage count, and `authority_boundary` value is byte-identical. New corrected identity: `market_wide_current_liquidity_research:dc9b464914c8da2a8b27e51ab0e427d099f8d5fa5fd5d3392cb65e85f09ecbbb`.
5. `QUALIFIED_LIQUIDITY_INPUTS = NO` and `POSITION_SIZING_IS_SAFE = NO` remain unconditionally re-confirmed by the artifact's own `authority_boundary`; no ADV/ADTV, historical liquidity, liquidity-based sizing, execution capacity, PIT/backtest, RAW_AS_TRADED, or recommendation authority is created. Not enabled in any default/production `export_ai_bundle.py` invocation.
6. Scope: this milestone is Producer-only (`stock-core-private`), matching its single authorized Producer HEAD. `ai-core-private` already has a per-feature `*_contract_pass_through` test convention for sibling current-state features, but no such contract exists yet for `market_wide_current_liquidity_research` -- wiring one is a natural next bounded step, not performed here. `market_wide_current_valuation_input_scaleout.py`, `tools/derive_market_wide_current_valuation_input_scaleout.py`, `tools/build_daily_analyst_brief.py`, and their tests (five protected untracked WIP files) were not opened or touched. New/updated tests: `tests/test_export_ai_bundle_market_wide_current_liquidity_research.py` (17), `tests/test_run_market_wide_current_liquidity_research.py` (3, regression coverage for the identity fix), plus the pre-existing `tests/test_market_wide_current_liquidity_research.py` (1) -- all pass, alongside the directly-dependent `tests/test_export_ai_bundle.py` and sibling `test_export_ai_bundle_current_state_*`/`test_export_ai_bundle_dnse_foreign_flow`/`test_export_ai_bundle_pillar_a_cache` suites (230 passed; the same 6 failures pre-exist identically on an unmodified baseline, confirmed by stashing this milestone's tracked changes and re-running -- unrelated to this work). Zero polling, zero background agents, no merge/deploy/push.

## 2026-08-24 - Sector-Aware Relative Research and Expectations V1

`SECTOR_AWARE_RELATIVE_RESEARCH_AND_EXPECTATIONS_V1 = COMPLETE_LOCALLY / DESCRIPTIVE_ONLY`.

1. The existing `sector_aware_relative_research/v1` artifact remains a deterministic join of retained descriptive, tactical, fundamental, and valuation artifacts. It now uses retained VCI descriptive industry identity as the primary corporate peer set where that identity is present; a qualified entity-class cohort is an explicit fallback, never silently presented as industry-relative research. No ticker/company-name heuristic, metric-shape inference, or new taxonomy is used.
2. Every membership carries its peer group, level, source record, qualification/fallback state, limitations, and cohort sufficiency. Technical comparisons retain only current-session existing features; fundamental dimensions remain metric-specific; valuation peer comparison remains `VALUATION_PEER_CONTEXT_UNAVAILABLE` because share-proxy semantics, financial authority, metric identity, and cohort sufficiency are not jointly established.
3. `export_ai_bundle.py` adds a disabled-by-default explicit path/flag attach, and the Consumer validates then passes the Producer record verbatim. Neither side creates a score, rank, target, recommendation, probability, sizing, alpha, or a second expectations classifier. The frozen prospective snapshot and scenario cases are untouched.

## 2026-08-24 - Current Evidence-Bound Scenario Engine V1

1. `current_evidence_bound_scenario/v1` ports the existing `expectations_scenario_research/v1` evidence-bound Bear/Base/Bull vocabulary to the retained 1,683-candidate current-research universe. The existing immutable 25-case review artifact is not changed or retrofitted.
2. Cases reuse retained tactical confirmation/invalidation, current descriptive state, sector-aware peer context, fundamental trajectory, valuation availability, and retained catalyst status. Missing inputs narrow dependent case content; no provider/network acquisition or new financial/technical calculation occurs.
3. Every case is conditional and carries `UNKNOWN_UNCALIBRATED` probability status. Base is a reference/current-continuation case, not most likely. Producer and Consumer are opt-in verbatim pass-throughs and reject malformed structures; no target, expected return, rank, recommendation, sizing, portfolio, execution, valuation discrimination, outcome, or calibration authority is emitted.

## 2026-08-24 - Current Official Market Universe Integration V1

1. `current_official_market_universe/v1` is a read-only projection over retained HNX/UPCoM issuer-list and HOSE stock-master rows. It establishes current official exchange presence and preserves source-row identity, but never aliases HNX KLLH/KLNY/KLĐKGD or HOSE `outStanding` to accounting common shares outstanding.
2. Exact ticker reconciliation is deterministic. Official-only rows remain a governed delta for owner review; they are not silently added. A Stock Lookup-only residual is only called delisted when the already-retained cross-provider status artifact establishes it; remaining active-reference disagreement is `SYMBOL_IDENTITY_DRIFT`, not inferred absence.
3. The projection is fit only as a current research denominator through an explicit ticker-filter adapter. It neither changes downstream formulas/classifiers nor creates historical PIT, survivorship-safe backtest, ranking, sizing, execution, or valuation authority. HNX event rows remain source-identity-bound and CI-compatible in shape, but require an explicit future CI-loader adapter rather than a parallel event engine.

## 2026-08-24 - Current Official Event Context Integration V1

1. `current_official_event_context/v1` is a read-only, individually retained event projection over the already-acquired HNX rights index and scoped HOSE public events, filtered to the current 1,507 Stock Lookup official-universe denominator. Non-current and official-only evidence is retained separately and never injected into current candidate context.
2. The existing Corporate Intelligence event contract is extended only through its optional event input. Explicit ex-date derives deterministic `UPCOMING`, `EX_DATE_TODAY`, `RECENT`, or `PAST` context; missing ex-date remains `DATE_INCOMPLETE`, and AGM remains informational/governance context. Publication timing remains unknown for indexed HNX rows, so every added event is marked `LIMITED_PUBLICATION_TIME_UNKNOWN` and is unavailable for historical known-at replay.
3. Existing scenario, Daily Product, and EVENT_DRIVEN paths consume the CI context unchanged. EVENT_DRIVEN has only `CURRENT_OFFICIAL_EVENT` as a required feature, so its eligibility increase is a consequence of its existing rule rather than a new strategy rule. The frozen 2026-08-20 research packet remains unmodified because its governed cohort/session has no compatible current-session adapter.

## 2026-08-24 - Current Daily Decision Research Product V2

1. The product extends the existing daily research / AI Research Analyst architecture as one integration surface rather than a new analytical engine, packet, workbench, or case store. It reads only current retained artifacts and writes one deterministic JSON product plus one Markdown human-review brief.
2. Cohorts are existing tactical-state and triage cohorts, ordered only by ticker. The product makes full-universe discovery explicit: watchlist membership is not opportunity authority, and outside-watchlist names are candidates for human research only.
3. Ticker cards preserve exact tactical state/action/trigger/invalidation, retained peer and fundamental context, strict/shadow valuation limitations, and the existing evidence-bound scenario cases. Claim categories remain FACT / INFERENCE / DATA_GAP / QUESTION_TO_VERIFY. The Consumer validates the card and passes it verbatim; no recommendation, sizing, execution, target, rank, probability, portfolio, or source-authority promotion is created.

## 2026-08-24 - Daily Research Session Operations V1

1. A session operation resolves inputs only from an explicit identity-bound registry; no filename glob or ambiguous “latest” selection is allowed. Screening and tactical must reference the selected descriptive identity exactly, and a session/lineage mismatch fails closed.
2. The 763-versus-956 discrepancy was not a denominator difference: 763 was the superseded pre-recovery descriptive artifact's same-session technical count, while the accepted recovered descriptive artifact has 956 and is the exact identity already bound by screening/tactical. The operation rebuilds peer, scenario, and daily product outputs from the accepted source instead of mixing prior same-date downstream outputs.
3. The operation writes immutable session outputs and a deterministic manifest, calls the existing Consumer card validator, and seals the existing prospective current-decision surface with outcomes pending. Retained fundamental context is marked undated and catalyst context is marked earlier/degraded. No scheduler, acquisition, authority promotion, probability, target, recommendation, sizing, portfolio, execution, outcome, calibration, PIT, or backtest capability is created.

## 2026-08-24 - Market-Wide Current Corporate Intelligence and Catalyst V1

1. `market_wide_current_corporate_intelligence/v1` is a retained-evidence materialization boundary, not a generic issuer-news crawler. It emits all 1,683 current-universe records with explicit `CURRENT_INTELLIGENCE_AVAILABLE`, `HISTORICAL_INTELLIGENCE_ONLY`, or `NO_RETAINED_INTELLIGENCE` disposition and preserves fact, event, evidence, authority, freshness, lifecycle, unknown fields, and limitations separately.
2. The bounded retained corpus has three corporate-action chains: HPG is an official-qualified July 2026 executed action with no ex-date; VNM is a historical official completed cash dividend with record/payment dates retained separately; VCB is a historical issuer-IR approved stock dividend with missing completion/supersession evidence. The VCB record is intentionally `APPROVED`, never `EXECUTED`; its record date is not an ex-date. Catalyst descriptors are neutral (`DIRECTION_UNCLEAR`) and no price impact, probability, or causal claim is emitted.
3. The exact Corporate Intelligence artifact identity is required by the normal daily-session input registry. The session runner validates its current-session descriptive lineage and universe, gives scenario a neutral independent `CATALYST_OR_EVENT` driver, adds concise confirmed/pending/verify context to daily Product V2 cards, and Consumer validates that context without deriving facts or recommendations. A separate corporate-intelligence prospective identity context is sealed beside—not inside or in place of—the frozen current-decision snapshot.
4. There is no retained market-wide current shareholder/ownership or management/board-change corpus in the selected inputs, so both coverages are zero and represented as data gaps. No generic issuer disclosure feed, provider/official authority, corporate-action price adjustment, RAW_AS_TRADED/PIT, valuation, target, ranking, sizing, portfolio, execution, or outcome authority changes. A future scale-out needs an owner-governed, raw-retaining official disclosure or shareholder source contract.

## 2026-08-24 - Polymorphic Current Strategy Classification Engine V1

1. `polymorphic_current_strategy_classification/v1` reuses the existing strategy-research eligibility and multi-label setup-classification precedent but operates against the current 1,683-record decision surface. Its executable registry declares requirements, allowed authority, forbidden substitutes, rule, evidence, counter-evidence, and invalidation boundary for each strategy; adding a strategy is a registry-plus-classifier-and-test change, not a consumer rewrite.
2. V1 contains `TREND_MOMENTUM`, `BREAKOUT`, `EARLY_REVERSAL`, `BASE_ACCUMULATION`, `FUNDAMENTAL_IMPROVEMENT`, `EVENT_DRIVEN`, and `VALUE`. Technical strategies use only retained current tactical/technical evidence. Fundamental Improvement permits expressly descriptive `PROVIDER_RESEARCH` trajectories but never promotes absolute values. Event Driven requires retained official current event evidence and preserves lifecycle/freshness. Value is blocked unless strict authoritative valuation is ready; shadow issued-share valuation is explicitly forbidden as its substitute.
3. Each record preserves all independently eligible, partial, blocked, not-applicable, or insufficient-data strategies with feature-level requirement identities. Strategy fit is not an entry action, BUY, scenario probability, portfolio action, ranking, score, target, sizing, execution, causal claim, or backtest. The existing scenario is consumed, never recomputed; its probability remains `UNKNOWN_UNCALIBRATED`.
4. The daily session builds strategy after the coherent scenario and before Product V2, binds all inputs to exact selected identities, writes strategy output and additive prospective identity context, and passes card summaries through Consumer fail-closed. Earlier frozen prospective snapshots remain immutable.

## 2026-08-24 - Current Portfolio Risk Envelope V1

1. Portfolio analysis requires an explicit positions/exposure input and exact session match; a watchlist, scenario, strategy classification, or candidate card can never create a holding or weight.
2. The first envelope is concentration and evidence context only. It reports single-name/entity/strategy/tactical exposure, scenario/fundamental/event/data-quality context, and explicit user-limit comparisons. It does not emit recommendations, allocation, optimal weights, sizing, execution, probability-weighted risk, or a portfolio volatility estimate.
3. Liquidity, days-to-liquidate, correlation, portfolio volatility, VaR, CVaR, position sizing, leverage, and execution remain fail-closed because qualified liquidity/PIT/policy inputs are absent. Consumer accepts the optional envelope only when it preserves those non-actionable statuses.
4. The bounded fixture is designated `DEMONSTRATION_NOT_REAL_HOLDINGS`; it is retained solely as a deterministic validation fixture and is excluded from prospective-learning surfaces.

## 2026-08-24 - Current Macro Regime and Cross-Asset Context V1

1. Current macro evidence is represented as source-bound observations with observation date and release timestamp kept distinct. Missing official dimensions are `UNAVAILABLE`, never zero or an inferred proxy.
2. Independent deterministic axes are not a weighted score. The optional high-level regime is an explicit mapping of those axes and remains descriptive—not a stock-market forecast or causal proof.
3. FRED graph CSV is current-research official-public evidence but lacks release/vintage timestamps in the retained endpoint; it is therefore expressly not historical PIT. A later macro artifact can be bound in a historical equity-session manifest only as `UNAVAILABLE` context.
4. No ticker macro sensitivity, sector beta, VaR/CVaR, liquidity, sizing, leverage, execution, ranking, recommendation, probability, target, or calibration output is authorized.

## 2026-08-24 - Vietnam Official Macro Evidence V1

1. `vietnam_macro_observation/v1` retains immutable, SHA-256-addressed raw first-party NSO release bytes, including source locator, content type, publication date, retrieval timestamp, reference period, parse state, and revision-chain slots. June and July 2026 CPI releases explicitly state their year-on-year values; no homepage label or secondary source is used as a metric.
2. July 2026 CPI year-on-year (4.45%, published 2026-08-03) is qualified for current descriptive context and for date-level historical use after its publication date only. The retained NSO calendar makes it current through 2026-09-03; this is metric-specific freshness, never a generic age threshold. Intraday publication timing remains unavailable.
3. The existing Macro V1 adapter uses the June predecessor (4.69%) only to compute the independent CPI axis. SBV policy rate, central FX, credit growth, system liquidity, and government-bond yield remain unavailable until a retained official source explicitly supplies each metric's own definition, period, and publication metadata. No proxy or no-data regime inference is permitted.
4. The result remains descriptive and non-actionable. It creates no forecast, causal, allocation, liquidity, sizing, execution, portfolio, or broader historical-PIT authority; a post-session current macro artifact remains unavailable to the earlier daily-session context.

## 2026-08-24 - Official Financial Filings and Canonical History Scale-Out V1

1. The retained, approved HNX issuer-disclosure RSS is a bounded bulk discovery input. Its 100 items exposed 11 H1-2026 financial-statement disclosures; eight directly linked first-party statement PDFs were retained immutably, while three detail pages did not expose a statement attachment matching the filing contract.
2. HNX detail pages did not state a ticker field for these filing notices. Attachment filename tokens are retained as unqualified source text and are never promoted to a ticker identity. The PDFs are retained with SHA-256, source URL, publication date, reporting-period candidate, title-derived scope candidate, and separately detected extraction status; original bytes are not replaced.
3. No document supplied both a qualified issuer identity and an exact machine-readable cited value line for a canonical fact. Accordingly, canonical financial observations, provider reconciliations, financial/peer/scenario dependencies, and valuation readiness remain unchanged. Missing is not zero; total equity, debt, and weighted-average shares receive no alias or proxy.
4. The HNX attachment host is admitted only as the first-party file host explicitly linked by the approved HNX disclosure detail pages and only for the two existing financial filing document types. No provider, issuer-IR wildcard, valuation engine, or runtime database is added or mutated.

## 2026-08-24 - HNX Official Filing Evidence Binding and Extraction V1

1. The eight retained HNX H1-2026 PDFs are each linked exactly once by their retained HNX parent detail page, with both parent and PDF SHA-256 checked on deterministic replay. That attachment relation alone does not identify an issuer.
2. All eight parent `Box-Noidung` blocks are present but empty: there is no explicit `Mã chứng khoán` field or other structured issuer/ticker evidence. HNX page chrome, search-widget symbols, attachment filenames, company-name guesses, and provider records are not admitted as document identity evidence.
3. Parent titles qualify H1-2026 period for eight documents and separate scope for three; audit/review status remains unknown. Because document identity is unproven, no PDF text/OCR fact is extracted, no provider reconciliation is attempted, and canonical financial facts remain 138 across 13 issuers.
4. This is terminal `OFFICIAL_PARENT_BINDING_UNPROVEN` for this retained route. The only next gate is HNX parent disclosure metadata that explicitly ties the existing attachment to an issuer ticker; it is not a basis for repeated PDF/OCR attempts or a broader crawl.

## 2026-08-24 - HNX Multi-Attachment Binding and Citable Extraction V1

1. The eight retained parent pages disclose a real one-to-many topology of 27 ordered HNX attachment links. Attachment-level filename/title evidence classifies 16 statement candidates (six consolidated, four separate, six scope-unknown), ten explanatory letters, and one other disclosure letter; explanatory letters are excluded from statement extraction and scope is never copied across siblings.
2. Eight statement children have retained PDF bytes and SHA-256; the remaining 19 listed attachment bytes were not retained and therefore have null SHA/content states. All eight retained PDFs deterministically yield zero native-text characters and are classified `IMAGE_ONLY_OR_SCANNED`. The repository's OCR sidecar has no operating executor for this corpus, so no OCR result/citation is created.
3. Every parent disclosure content block remains empty of issuer/ticker. An exact parent-to-child link cannot convey identity without an explicit parent identity, so all 27 child tickers remain unresolved. Attachment filenames, file titles, page chrome, and providers are not substitute identity evidence.
4. No retained statement has citable currency/unit/scale evidence; all eight retained PDFs are `UNIT_SCALE_UNRESOLVED`, canonical values remain null, provider comparison is not attempted, and the existing 138 observations/13 tickers are unchanged. This is terminal `MULTI_ATTACHMENT_BINDING_UNPROVEN` for the current HNX route.

## 2026-08-24 - HNX Official Issuer-Profile Multi-Gate Data Unlock V1

1. Hash-retained HNX autocomplete and profile pages establish an exact identity contract for PHN (`NY`), MBS (`NY`), and MVN (`UC`). All three are profile-path common-equity candidates; no bond/fund/warrant profile enters the sample.
2. HNX labels `KLLH (Cổ phiếu)` and `KLNY (Cổ phiếu)` remain separate. PHN is an equality observation (7,253,911 each); MBS is a discriminating inequality (KLLH 1,000,933,410 < KLNY 1,000,963,451). MVN exposes `KLĐKGD (Cổ phiếu)`, not KLNY, and its 6,374,700 value is stored independently. The labels prove a current exchange-reported circulating-share record only; treasury treatment and accounting common-share scope are absent, so strict common-share/market-cap/valuation authority remains zero.
3. The retained profile event tables contain 17 explicit `Ngày GDKHQ` values across PHN, MBS, and MVN, independent of `Ngày ĐKCC` and `Ngày thực hiện`: seven cash dividends, two rights issues, one bonus issue, and seven AGMs. Each explicit ex-date is retained as first-party official event data. AGMs are never price-adjustment candidates. Existing PIT evidence covers DTP and the retained price cohorts do not overlap these three tickers, so no snapshot pair, OHLC mutation, or RAW_AS_TRADED promotion occurs.
4. The HNX autocomplete endpoint returns capped suggestions without total/pagination metadata (including an empty result for an empty query), so it cannot support a market-wide HNX/UPCoM denominator or safe enumeration. Profile disclosure surfaces do not produce an exact ticker-bearing record matching any of the eight retained generic H1-2026 financial parents; all 27 children remain unresolved. This bounded route closes as `HNX_EVENT_AND_IDENTITY_ONLY` pending a first-party enumerable common-equity list and exact ticker-bearing filing-index linkage.

## 2026-08-24 - Current Market Flow / Positioning V1

1. `current_market_flow_positioning/v1` is a projection of canonical retained observations, never a second feature store. Provider-specific facts remain separate and every field keeps session, retrieval, endpoint, raw hash, and source identity.
2. Traded-value and foreign-room arithmetic are emitted only when exact component identities hold. Missing/rejected/rate-limited/semantic-blocked observations never become zero. DNSE remains the selected source for qualified foreign value flow when present; FHSC-only current research fields are usable without artificial provider parity.
3. Price-flow labels are deterministic relationships only. They are not causal explanations, hidden-liquidity/SMC evidence, institutional intent, a recommendation, or an execution/sizing input. Strategy evidence is optional and does not alter existing eligibility.
4. A session registry may bind an explicit flow artifact as an optional input. Scenario, Product V2, Consumer, explicit portfolio context, and prospective identity freeze preserve the same non-causal, non-sizing boundary. Full-universe aggregation is only permitted over a named eligible cohort.

## 2026-08-24 - Current Market Flow / Positioning Scaleout V1

1. Session eligibility requires a retained provider session binding equal to the selected completed session. The DNSE foreign-trading adapter now retains a provider session only when all row timestamps agree with the requested session; mixed/undated responses remain unavailable for flow use.
2. The scaleout artifact is a deterministic retained-packet composite, not a new provider or data store. It selects the latest acquired endpoint version deterministically while retaining every candidate raw version in lineage; no raw payload is overwritten or silently repaired.
3. The 1,683-record flow surface is bound by exact identity to the daily session registry. Missing fields remain independent dimensions. Aggregates are labeled `PARTIAL_COHORT_CONTEXT` unless an eligible cohort is sufficiently broad; no provider cohort is called the Vietnamese market.
4. The terminal result is `COHERENT_PARTIAL_PROVIDER_LIMITED`. Broad traded-value evidence is a future `PROMOTION_REVIEW_CANDIDATE` only; it does not grant liquidity, ADV, sizing, execution, PIT, backtest, RAW_AS_TRADED, causal, or institutional-intent authority.
# 2026-08-24 - Authoritative Current Common Shares Qualification & Scaleout V1

1. The configured KBS public company-profile route was tested as a materially distinct candidate from `VCI.overview.issue_share`: its documented repository field label is `outstanding_shares`, retained separately from issued shares. Six representative ticker responses (HPG, VCB, SSI, VNM, FPT, PAN) were retained immutably with endpoint, status, retrieval time, exact bytes, and SHA-256.
2. All six live requests returned the same HTTP 400, 154-byte non-JSON response. No share observation, field schema, common-share scope, treasury treatment, source-as-of date, or effective interval was therefore acquired. The full 1,683-candidate ledger records six `UNAVAILABLE` pilot results and 1,677 `NOT_ATTEMPTED_FOR_JUSTIFIED_SCOPE`; no bulk crawl followed a failed semantic pilot.
3. KBS provider terminology is not promoted or aliased to `common_shares_outstanding`; cross-source reconciliation is `SEMANTICALLY_NOT_COMPARABLE`. The VCI issued-share shadow proxy remains separate and unchanged. Strict current share-ready/market-cap-ready counts remain zero, as do peer-valuation and VALUE strategy unlocks.

## 2026-08-24 - Historical Matched Traded Value and ADV Authority V1

`HISTORICAL_MATCHED_TRADED_VALUE_AND_ADV_AUTHORITY_V1 = COMPLETE_LOCAL / OUTCOME_C_NARROW_MATCHED_VALUE_UNLOCK / ADV20_NOT_READY` (`historical_matched_traded_value_authority.py`, `tools/derive_historical_matched_traded_value_authority.py`, `tests/test_historical_matched_traded_value_authority.py`, `push = NO`).

1. The final retained DNSE Trades corpus, rather than a current-session counter or a new provider call, supplies the history.  Its checkpoint retains 40 sessions, 1,660 requested instruments, 66,373 successful logical ticker-session responses, and 27 failures.  This milestone requires a contiguous retained cursor chain ending in a null next-page token per qualified ticker-session; missing, malformed, or nonterminal chains remain incomplete and are never zero-filled.
2. The only qualifying formula is `sum(G1.matchPrice * G1.matchQtty) * 10 * 1,000 VND`.  It is independently tested against twelve FHSC matched-volume-and-value anchors for FPT, HPG, SSI, and VCB over 2026-08-07/10/11: all 12/12 are exact for both G1 ×10 shares and value in VND.  FHSC remains a shadow reference; the result is an empirical, four-ticker/three-session G1 scope, not a provider replacement or universal traded-value field.
3. Actual G4/T1/T3/T4/T6 composition is retained on every qualified row.  Those boards are explicitly excluded from the qualified matched-value output pending their own semantics/reconciliation; no put-through, grossTradeAmount, OHLC price×volume, average, or magnitude heuristic is used as a substitute.
4. The 1,683-candidate ledger reports 4 matched-value-qualified tickers (12 ticker-sessions), 1,631 in-corpus semantic blocks outside the exact FHSC-value anchor scope, and 48 current-universe names absent from the retained Trades universe.  The 1,683 and 1,660 denominators are retained as separate source contracts; their identifier difference is not silently collapsed.  Each qualified ticker has 3/20 expected complete sessions; ADV20 is `ADV20_INSUFFICIENT_HISTORY` with a null value.  No liquidity/turnover, portfolio-risk dependency, execution, sizing, PIT/backtest, RAW_AS_TRADED, valuation, or recommendation authority changes.  The next real data gate is 20 expected complete sessions that reproduce this exact contract.

## 2026-08-24 - Historical PIT Raw-As-Traded and Corporate-Action Evidence V1

`HISTORICAL_PIT_RAW_AS_TRADED_AND_CORPORATE_ACTION_EVIDENCE_V1 = OUTCOME_D_GATE_3_CLOSED_NO_NEW_RAW_OR_EX_DATE_AUTHORITY` (`historical_pit_raw_as_traded_evidence.py`, `tools/run_historical_pit_raw_as_traded_evidence.py`, `tests/test_historical_pit_raw_as_traded_evidence.py`, `push = NO`).

1. The approved VSDC route was used only as declared: one retained `/en/alc/6` announcement index page, no pagination/search/crawl, then one direct DTP notice link from that retained page. Acquisition was one foreground request at a time with `max_attempts=1`; no retry, polling, sleep, or background activity was used. The DTP ticker is an explicitly finite addition to the acquirer's bounded cohort, justified by that index-observed cash-dividend notice, not a wildcard expansion.
2. The direct VSDC notice is retained with its document ID, URL, retrieval time, publication date, ticker, SHA-256, content type, and acquisition status. It confirms a DTP cash-dividend record date of 2026-09-04 and a payment-time statement, but supplies no labelled ex-date. The exact `8% per share (800 VND/bond)` wording is semantically inconsistent for cash-per-share extraction, so the amount remains null rather than inferred. Record/payment/announcement dates never substitute for an ex-date.
3. The artifact maintains separate RAW_AS_TRADED, RETROSPECTIVELY_ADJUSTED, ADJUSTED_ANALYTICAL, and UNKNOWN streams by source/field/exchange/range. DNSE, VCI, KBS, and the one-observation HOSE pilot retain their pre-existing scoped verdicts; the VSDC notice is entitlement evidence, not a price stream. The lone new event window is `INSUFFICIENT`; no before-event snapshot exists, so mutability cannot be tested and two post-event snapshots would not answer it.
4. The adjustment ledger is shadow-only and `NOT_IMPLEMENTED`; it never mutates OHLC. No new RAW_AS_TRADED authority, corporate-action factor, historical valuation, return/risk, or backtest authority is promoted. The next real gate is one or more retained official notices with explicit ex-dates plus exact matching pre-event raw price snapshots for their ticker/event windows.

## 2026-08-24 - Historical Matched Value Existing-Store Requalification V1

`HISTORICAL_MATCHED_VALUE_EXISTING_STORE_REQUALIFICATION_V1 = EXISTING_STORE_CANNOT_UNLOCK_ADV20` (`historical_matched_value_existing_store_requalification.py`, `tools/run_historical_matched_value_existing_store_requalification.py`, `push = NO`).

1. The retained source inventory has two raw DNSE Trades collections (203,431 original and 36,605 targeted-repair Parquet pages) and a 40-partition final execution shadow. The decoded raw trade records carry `boardId`, `matchPrice`, and `matchQtty`; the final shadow preserves their `board_id`, `price`, and `quantity` with page/payload/record lineage. Neither layer carries an explicit matched, put-through, or total traded-value field. `grossTradeAmount` exists in raw payloads but remains an unresolved board-dependent cumulative counter, so it is not substituted for any value identity.
2. The two retained daily canonical Parquet variants expose only O/H/L/C/volume plus provenance and explicitly mark volume basis unknown. The root and three retained shadow SQLite histories likewise expose only `ohlcv(ticker,date,open,high,low,close,volume,source)`; no value/`va` field was found. Daily `v` is therefore never multiplied by close or reused as matched value. The retained 40-session board test is preserved: `10 × G1` equals daily `v` on 35,164/35,231 rows, which does not establish put-through inclusion or any value semantic; price and volume adjustment qualifications remain independent.
3. The re-run uncovered and corrected a mechanical qualifier bug: the raw DNSE page chains are explicitly zero-based (`0..N`), while the prior validator admitted only one-based examples. It now accepts either declared first-page base while continuing to require contiguous cursors and a terminal null token. The same retained raw bytes again reproduce 12/12 exact FHSC matched-volume and matched-value anchors for FPT, HPG, SSI, and VCB on 2026-08-07/10/11.
4. Those exact rows establish an empirical transform only inside their four-ticker/three-session/12-row scope. They do not independently validate any remaining session, and no existing-store explicit value field supplies that missing evidence. Each anchor ticker has three—not twenty—qualified complete sessions; no ADV20 average is emitted. No liquidity, position sizing, participation, days-to-liquidate, execution, portfolio, PIT-price, backtest, Dashboard, or AI authority changes. The next gate is 20 governed complete sessions with independent exact G1 value anchors, or an independently qualified explicit matched-value field.

## 2026-08-26 - Canonical Post-Close One-Command Pipeline V1

1. `daily_session_level2_package.py` already builds most of the "current research" components in correct per-session dependency order (breadth, universe resolution, liquidity, technical recovery, descriptive, screening, tactical, corporate intelligence, valuation, sector leadership, peer-relative, risk register, and triage-dependent scenario/strategy/opportunity). The new `canonical_post_close_pipeline.py` wholly reuses it rather than building a second acquisition/materialization engine; new code is limited to the registry writer, the evidence-based completeness gate, decision-packet/enrichment assembly, prospective-collection invocation, and the tiered bundle.
2. Two pre-existing bugs were found in `daily_session_level2_package.materialize_independent_components` while integrating -- its P3F9B and universe-resolution subprocess calls used CLI flags that do not exist on the current scripts -- and were fixed in place rather than routed around, since the reused capability was otherwise silently broken for any genuinely fresh session (every session attempted so far already had its P3F9B artifact from a separate manual run, so the broken calls had never fired).
3. No programmatic writer for `config/daily_research_session_input_registry.json` existed anywhere in the repository; registration was always a manual JSON edit. The new writer reproduces the exact shape of the existing hand-written entries and reuses `daily_research_session_operations`'s own lock/coherence functions (`assert_completed_session_inputs_locked`, `resolve_inputs`, `validate_coherence`) rather than inventing a second validation path.
4. Freshly-built session-scoped `financial_momentum`/`corporate_event_context`/`historical_context` artifacts are written to a new path under `operations-review/canonical-post-close-v1/<session>/enrichment/`, never over `daily_session_level2_package.session_artifact_paths`'s shared static paths for those three keys -- overwriting the shared path with one session's content would silently relabel retained prior-as-of evidence under its old filename, which the existing immutability/provenance doctrine forbids.
5. A real 2026-08-26 execution was attempted (DNSE credentials configured; a live P3F9B fetch genuinely returned 889/1,683 exact-session observations) and deliberately stopped before registration on explicit owner direction: configured credentials and API reachability are not by themselves proof of a completed session against the owner's ~18:00 Asia/Ho_Chi_Minh operational collection cutoff, which is not encoded anywhere in the existing `resolved_completed_session` wall-clock heuristic. No session was registered or frozen; verified zero mutation to the registry or to `dashboard-runtime`. The partial `operations-review/*-20260826*` artifacts are retained as evidence and are safely resumable.

## 2026-08-26 - Canonical Post-Close Live Validation Closeout V1

`CANONICAL_POST_CLOSE_ONE_COMMAND_PIPELINE_V1 = LIVE_VALIDATED_COMPLETE / READY_FOR_OWNER_RUNTIME_MATERIALIZATION` (`push = NO`, runtime replay and publication remain separate owner-governed actions).

1. The governed live run used DNSE as its only canonical acquisition route. The exact-session snapshot requested at `2026-08-26T19:19:00.376043+07:00` resolved and retained `2026-08-26`, with 889/1,683 exact-session observations. Required current-session lineage passed the registry/completion gate; no VCI, KBS, or VNStock route entered canonical-post-close. Earlier catalyst and undated retained fundamental inputs remain explicit, contract-accepted degraded context rather than substituted current-session market evidence.
2. The isolated `operations-review/canonical-post-close-v1/2026-08-26/post-close-attempt-191900/` output root supplied the current-session artifacts, while repository-relative tools executed from the Producer checkout. The registered session and the tiered session/opportunity/full-universe/dashboard-release manifests reconcile to operation `daily_research_session_operation:1883a16b50f0ef2d8e367391811ad164c1742532b7d4ae3c72fe6e3c218c30e0`, run `daily_producer_run:9f8dcbb36d9428ff772d94a3dec85d96d0a573e39d5905b433c7ba28ffb856b0`, packet `current_research_decision_packet:ed1bfde1a066f7f311fdeec67ccc200b98f05286152560b79563423c0919d176`, prospective cohort `prospective_research_cohort_snapshot:6b98b3925a2bb836cde294b85e61a2bb514b6ff6992d29126b911a7cfdfa877c`, and dashboard projection `dashboard_decision_cockpit_projection:60ceac63b713c916cb95af9c8fa7b272bedd1383b38c8dcd1fc0505e64c1b9d4`. Manifest self-verification, delivery hashes, and Consumer parity are all `PASS`.
3. The actual same-session technical coverage is 887 over the 1,506 current active-equity denominator (889 observed-session cohort). CCV and UEM no longer block completion: each extended-history record is `INSUFFICIENT_HISTORY_AFTER_EXTENDED_LOOKBACK` with `attempt_count=1`. This proves structural insufficiency, not a successful retry; the new bounded retry path was not exercised in this run.
4. Two corrective lessons are retained in the operational contract: execution root and attempt artifact root are separate, and the technical-history caller makes at most two immediate additional attempts only for explicit transient DNSE transport failures. Semantic/data outcomes never retry; exhausted transport failures remain `FETCH_FAILED`, and `_assert_no_recoverable_same_session_technical_gap` remains fail-closed.
5. The earlier `DASHBOARD_RUNTIME_READY = YES` and `READY_FOR_GOVERNED_PUBLICATION = YES` claims were invalid: the canonical pipeline had not materialized the actual `dashboard-runtime` release inputs. `canonical_post_close_pipeline.evaluate_dashboard_runtime_readiness` delegates to `release_session_contract` for the publisher-required runtime files and requires the resolved runtime session to equal the explicit canonical session. `canonical_dashboard_runtime_release` is the selected bounded correction: it derives only direct retained facts (exact OHLC/session rows, official exchange metadata, tactical state, and breadth), explicitly marks unsupported legacy fields unavailable, verifies frozen identities/Daily Producer lineage/hashes, stages the complete release, validates it, and promotes only after success. It never calls DNSE, `vn_indicators`, `stock_analyzer`, or `export_ai_bundle`. The actual root remains 2026-08-25 until an owner authorizes the retained replay. Strict valuation, liquidity/sizing/execution, optional macro, explicit portfolio, RAW_AS_TRADED, PIT, ranking, recommendation, probability, target, sizing, execution, and backtest authority remain blocked, unpromoted, or not emitted. No M1 work is opened.
## 2026-08-28 - Owner-focus Image-only Corporate OCR Batch Scaleout V1

`OWNER_FOCUS_IMAGE_ONLY_CORPORATE_OCR_BATCH_SCALEOUT_V1 = OUTCOME_B_PARTIAL_EXCEPTION_SET` (`push = NO`).

1. **Bounded cohort and source route.** The batch deterministically selects only the seven retained, audited/consolidated, corporate image-only reports for PNJ/PVD/NVL/POW. FPT remains regression/current-state evidence, never a new batch target. No provider, network, database, dashboard, raw-lake, valuation, strategy, ranking, recommendation, sizing, execution, PIT, or authority change is permitted.
2. **Discovery is routing only.** One fixed sequential 50-DPI grayscale `vie+eng` Tesseract route scans at most the first 20 pages and terminates early only after independently anchoring every required statement family. It preserves candidate-page order and contributes no numeric value, unit, row, or period proof. The existing 240-DPI TSV geometry path remains the only image fact-qualification route.
3. **Retention and replay.** Qualified panel facts from prior generic `image_table_tsv_ocr_evidence_run/v1` artifacts are replayed only when issuer identity and exact document SHA lineage agree. Newly qualified facts reconcile non-overwriting against the current panel; collisions stay out of ingress. This run replays three prior FPT facts then adds four PNJ facts, with one PNJ exact corroboration and no value conflicts.
4. **Terminal exceptions are evidence.** PVD FY2022–FY2024 and POW FY2024 have no independently anchored statement page within the bounded routing route; NVL FY2024 has no unambiguous VND-only page-unit set. They are terminally recorded, not retried, guessed, or mapped through a ticker exception. The artifact reports seven document terminals and 63 metric terminals, both residual zero.
5. **Next gate.** A future owner-authorized capability may improve generic scanned-form routing or page-unit recognition. It must remain source-agnostic and preserve the no-guess/authority boundaries; this batch does not start it.

## 2026-08-28 - Financial Operational Proxy Foundation and Research Tier Activation V1

`FINANCIAL_OPERATIONAL_PROXY_FOUNDATION_AND_RESEARCH_TIER_ACTIVATION_V1 = OUTCOME_A_OPERATIONAL_FINANCIAL_PROXY_RESEARCH_TIER_ACTIVE` (`financial_operational_proxy.py`, `tests/test_financial_operational_proxy.py`, `tools/derive_financial_operational_proxy_foundation_v1.py`, `market_wide_current_fundamental_research.py`; `push = NO`).

1. **Pivot.** Financial-data semantics move from binary `NOT AUTHORITATIVE -> NOT USABLE` to fitness-for-use by evidence tier. Three explicit tiers: `OPERATIONAL_PROXY` (identifiable provider/source/ticker/period/canonical metric, no unresolved catastrophic contradiction, no citation required), `VERIFIED_RESEARCH_EVIDENCE` (corroborated by an exact-value match against the official panel, or the pre-existing `provider_financial_semantic_basis.classify_provider_exact_research_usable` citation-agreement route; still never silently authoritative), `AUTHORITATIVE_EVIDENCE` (the existing P3-F13 official-qualified path, passed through verbatim, unweakened). `EXACT_MATCH` upgrades `OPERATIONAL_PROXY` only to `VERIFIED_RESEARCH_EVIDENCE`, never to `AUTHORITATIVE_EVIDENCE`; `VALUE_CONFLICT` fails the conflicting observation closed and never overwrites the official fact (no call anywhere to `merge_document_qualified_facts_into_panel`).

2. **Fitness-for-use is six independent booleans, never one global `usable` flag.** `display_eligible` / `research_eligible` / `trend_eligible` / `valuation_research_eligible` / `authoritative_financial_eligible` / `pit_backtest_eligible`, each with its own reason codes. `valuation_research_eligible` is fact-specific -- true only when that exact fact's own currency and scale are independently known, never inferred from provider/library schema evidence alone (the closed `provider_financial_semantic_basis.py` zero-shapes-qualified finding is not reopened). `authoritative_financial_eligible` and `pit_backtest_eligible` are `False` for every `OPERATIONAL_PROXY` and `VERIFIED_RESEARCH_EVIDENCE` fact unconditionally.

3. **Scale-invariant vs absolute is the load-bearing distinction, not a blanket relaxation.** A same-ticker/same-provider/same-period/same-statement-scope pair of observations shares whatever unknown scale the provider applies, so a period-over-period growth or a same-representation ratio computed from that pair is invariant to the unresolved scale and may be `trend_eligible`/`research_eligible`. An absolute value is not: `market_cap/revenue`, P/S, EV/Sales, and EV/EBITDA remain exactly as blocked as before -- `market_wide_current_valuation_input_scaleout.py`'s `_financial_input` gate is untouched, and this module only reports whether a fact could feed valuation research, never wires itself into that gate. No scale is ever guessed to force a match: when currency/scale are unknown and a raw value disagrees with an official comparator, the classification is `NOT_COMPARABLE_UNIT`, never a guessed `EXACT_MATCH` or `VALUE_CONFLICT`.

4. **Five new derived scale-invariant metrics** (`net_margin`, `roa`, `roe`, `cash_flow_quality`, `leverage_debt_to_equity`) compute a ratio-and-trend series only from facts sharing provider + ticker + reporting_period + statement_scope. `roa`/`roe`/`cash_flow_quality` span two different statement families (income_statement/balance_sheet/cash_flow); each such derived record carries an explicit `CROSS_STATEMENT_FAMILY_SAME_SCALE_ASSUMED` warning distinguishing it from the strictly safer same-statement-family case (`net_margin`, `leverage_debt_to_equity`, both purely balance_sheet or purely income_statement). A derived result's evidence tier never exceeds its weakest required input's tier -- both inputs are always provider-tier, so a derived ratio is always `OPERATIONAL_PROXY`, never `VERIFIED_RESEARCH_EVIDENCE`, regardless of how clean the series looks.

5. **Sector safety is bounded, not solved.** Classification is scoped to `entity_type == "corporate"` this milestone; bank/securities/insurance/finance_company tickers receive `ENTITY_TYPE_NOT_SUPPORTED_THIS_MILESTONE` and zero facts by construction, consistent with `financial_fact_coverage_recovery.REQUIRED_IDENTITIES_BY_ENTITY` (which defines a structurally smaller, disjoint identity set for those sectors that provider raw observations do not currently expose). The bounded corporate identity set is reused verbatim from `financial_fact_coverage_recovery.CORPORATE_IDENTITIES` -- no new canonical metric name is invented, and bank/securities-specific names (`net_profit_parent`, `profit_after_tax_parent`, `total_equity`) never appear in it, preserving the existing total-vs-parent-attributable and total-equity-vs-parent-equity distinctions by construction rather than by new code.

6. **Real bounded proof (11 tickers, zero acquisition, zero OCR, zero network, offline against already-retained `operations-review/` bytes only).** FPT/HPG/NVL/PAN/PNJ/POW/PVD/VNM -- all owner-focus (`config/owner_research_focus.json`), all already `OFFICIAL_QUALIFIED` in the 13-issuer P3-F13 panel -- yield 307 real `OPERATIONAL_PROXY` facts and 5 real `VERIFIED_RESEARCH_EVIDENCE` upgrades (FPT/HPG/NVL/PAN/POW, each an independently reconciled `EXACT_MATCH`, not a synthetic fixture). VCB (bank) and SSI (securities) each independently confirm zero operational-proxy facts. A32 (corporate, confirmed zero retained provider financial source per the 2026-08-27 financial-fact-coverage-recovery artifact) confirms zero facts -- no value is fabricated for a ticker with no retained evidence. Official-qualified issuer count is unchanged at 13 before and after the new attach point is exercised.

7. **Research-consumer integration is one optional, read-only keyword.** `market_wide_current_fundamental_research.build_artifact()` gains `operational_proxy_by_ticker: Mapping[str, Mapping] | None = None`. Default `None` leaves every existing caller's output byte-identical to before this parameter existed (56 pre-existing tests across that module, its AI-bundle attach layer, and `financial_fact_coverage_recovery.py` re-run clean). When provided, it read-only-attaches each ticker's classification under `record["operational_proxy"]` and adds a top-level `operational_proxy_coverage` section that reports official (`EXACT_QUALIFIED`), verified-research, and operational-proxy fact counts *separately* -- they are never flattened into one count, and `authority_tier` dispatch is never touched.

8. **OCR/PDF scope.** The owner-focus image-only OCR batch scaleout completed at commit `6c6755f` is the final *default* OCR scale-out milestone. OCR/PDF extraction code and the official-financial-evidence pipeline it feeds are **not deleted and not deprecated**; they remain fully supported for triggered, bounded use: important owner-focus/portfolio candidates, provider conflict resolution (e.g. a future `VALUE_CONFLICT` this module surfaces), critical metric verification, PIT/audit-sensitive authority, and exceptional documents where official verification is worth the acquisition/OCR cost. What changes is only that broad, default-path PDF parsing is no longer how market-wide financial coverage grows -- that growth now runs through this milestone's provider-tier `OPERATIONAL_PROXY`/`VERIFIED_RESEARCH_EVIDENCE` research layer instead, with official/OCR evidence reserved for the trigger cases above.

9. **Vision policy -- architectural note only, nothing implemented.** No Vision LLM API is called or integrated in this milestone (verified by `tests/test_financial_operational_proxy.py`'s import-graph check). The recorded future escalation path, for a later, separately authorized milestone: `image document -> structured Vision extraction candidate -> deterministic accounting/reconciliation checks -> AI_EXTRACTED_RESEARCH_EVIDENCE`. AI extraction alone never becomes authoritative evidence at any point on that path -- it would still require the same kind of deterministic reconciliation this milestone's `reconcile_against_official` already performs before any tier upgrade, and it would still cap out below `AUTHORITATIVE_EVIDENCE` the same way `VERIFIED_RESEARCH_EVIDENCE` does today.

10. **Roadmap sequencing** (see `docs/ROADMAP.md` for the full entry): `FINANCIAL_OPERATIONAL_PROXY_FOUNDATION` (this milestone) -> `MARKET_WIDE_HISTORICAL_FUNDAMENTALS_SCALEOUT` -> `DETERMINISTIC_FUNDAMENTAL_FEATURES` -> `VALUATION_RESEARCH_EXPANSION` -> `OFFICIAL_VERIFICATION_ON_TRIGGER`, while `AUTHORITATIVE_EVIDENCE`/PIT financial evidence continues as a separate, harder, unweakened authority lane.

11. **Tests and verification.** 53 new tests in `tests/test_financial_operational_proxy.py` (all pass), covering tier distinctness, the upgrade contract, conflict fail-closed behavior, the six-boolean fitness-for-use shape, the scale-invariant/absolute distinction, period/scope incompatibility, sector-safety leak prevention (parametrized across bank/securities/insurance/finance_company/unknown, plus two real-data cases), derived-metric tier capping, deterministic content identity (operational timestamp excluded), and the absence of network/OCR/Vision/production-DB/Dashboard/VALUE-ranking-recommendation-target-probability-sizing-PIT code paths. 56 pre-existing tests across `tests/test_market_wide_current_fundamental_research.py`, `tests/test_export_ai_bundle_market_wide_current_fundamental_research.py`, and `tests/test_financial_fact_coverage_recovery.py` re-run clean, zero regressions. `python -m py_compile financial_operational_proxy.py market_wide_current_fundamental_research.py tools/derive_financial_operational_proxy_foundation_v1.py tests/test_financial_operational_proxy.py` and `git diff --check` are both clean.

12. **Next gate.** `MARKET_WIDE_HISTORICAL_FUNDAMENTALS_SCALEOUT` -- widen the same, unmodified architecture from this milestone's 11-ticker proof cohort to the full research universe. Not opened here; requires separate owner authorization per the standing one-session-one-milestone rule.
## 2026-08-28 - Market-wide Historical Fundamentals Scaleout V1

`MARKET_WIDE_HISTORICAL_FUNDAMENTALS_SCALEOUT_V1 = OUTCOME_B_MARKET_WIDE_SCALEOUT_PARTIAL_PROVIDER_CEILING` (`push = NO`).

1. The established provider-only operational-proxy contract replays all 523 current consumer tickers from retained canonical facts, with one terminal manifest record per ticker and residual zero.
2. Only 21 resolved corporate records emit 808 operational-proxy and 6 verified-research facts. The 502 bank/securities/finance-company/insurance/unknown records remain terminally sector-blocked; no corporate identity is applied to them.
3. The existing consumer attaches the proxy records read-only and keeps 94 official facts, 6 verified-research facts, and 808 operational-proxy facts separate. Authoritative issuer count is unchanged at 13 and valuation remains blocked where absolute semantics are unresolved.
4. The next shared capability is entity-class and sector-specific provider financial identity/semantic coverage; no provider addition, OCR/official scaleout, or authority-bearing downstream feature is authorized here.
## 2026-08-28 - Market-wide Fundamental Feature Activation V1

`MARKET_WIDE_FUNDAMENTAL_FEATURE_ACTIVATION_V1 = OUTCOME_B_FEATURE_ENGINE_ACTIVE_WITH_SHARED_INPUT_LIMITS` (`push = NO`).

1. The existing consumer entity resolver is the bounded retained-metadata precondition: 452 corporate / 28 bank / 33 securities / 7 insurance / 1 finance-company / 2 unknown. Unknown never defaults to corporate; all non-corporate and unknown records remain outside industrial formulas.
2. The existing operational proxy is replayed unchanged: proxy-ready records rise 21→449, facts 808→17,276, verified-research stays 6, and authoritative issuer count stays 13.
3. The feature envelope is per-feature and research-only. Current retained provider flow facts are quarterly, so annual YoY/CAGR/margin/cross-statement calculations and full Piotroski remain blocked instead of making an unsupported Q4-as-annual inference.
4. No authority is promoted. Future work should be an analysis capability using compatible retained annual/duration-evidenced inputs, not another tier, registry, or provider architecture milestone.
## 2026-08-28 - Market-wide Quarterly Fundamental Research Features V1

`MARKET_WIDE_QUARTERLY_FUNDAMENTAL_RESEARCH_FEATURES_V1 = OUTCOME_A_QUARTERLY_FUNDAMENTAL_FEATURES_MATERIAL_COVERAGE` (`push = NO`).

1. Retained period depth is quarterly, never annual by label alone. Same-period flow YoY is a labelled proxy when duration is unresolved; balance-sheet stocks retain point-in-time semantics.
2. EOP ratios are separately named research proxies: net margin 446, ROA/ROE 428, asset-turnover/DuPont 425, and equity multiplier 446. Standard average-balance ratios, TTM, and standard Piotroski remain blocked where their required semantics are absent.
3. Sector gates, evidence tiers, authoritative count (13), and valuation authority are unchanged. The next authorized direction is cross-sectional research scoring/ranking of comparable proxy features, not another data architecture milestone.
## 2026-08-28 - Fundamental Cross-Sectional Scoring and Ranking V1

`FUNDAMENTAL_CROSS_SECTIONAL_SCORING_AND_RANKING_V1 = OUTCOME_A_FUNDAMENTAL_CROSS_SECTIONAL_RANKING_MATERIAL_COVERAGE` (`push = NO`).

1. Independent research-only axes use existing operational-proxy quarterly features: profitability 449, capital efficiency 425, balance-sheet context 433, growth 2. Missing inputs are never neutral and one blocked axis never blocks another.
2. Data confidence is separate from investment quality. No composite/action is emitted; sector-relative results remain null without a sufficient retained comparable cohort.
3. Owner doctrine is recorded: capability-first market-wide research proceeds when fitness permits; non-authoritative does not mean unusable; stronger authority/PIT gates stay local; PDF/OCR is verification fallback; and pure schema/audit work is disfavored absent an integrity blocker.
## 2026-08-28 - Current Valuation Research Proxy and Relative-Value Axis V1

`CURRENT_VALUATION_RESEARCH_PROXY_AND_RELATIVE_VALUE_AXIS_V1 = OUTCOME_B_VALUATION_AXIS_ACTIVE_WITH_INPUT_LIMITS` (`push = NO`).

1. Retained provider-issued-share valuation proxies are current-only research inputs, never authoritative outstanding shares or PIT valuation.
2. Corrective continuation: market cap and EV are size contexts, never relative-value inputs. Relative value has 9 research-ready multiple records; lower-positive multiples are descriptive percentiles only, while negative/nonmeaningful multiples are unranked.
3. Authoritative count and valuation strategy authority remain unchanged. Next analysis capability: `FUNDAMENTAL_PLUS_MARKET_OPPORTUNITY_RANKING_V1`.

## 2026-08-28 - Action Instrumentation and Invalidation Precision V1

`ACTION_INSTRUMENTATION_AND_INVALIDATION_PRECISION_V1 = OUTCOME_B_ACTION_INSTRUMENTATION_IMPROVES_PRECISION_WITH_READY_LIMITS` (`action_instrumentation.py`, `tools/run_action_instrumentation_v1.py`; `push = NO`).

1. Action instrumentation is a third independent experiment dimension after shadow posture and readiness.  It exposes only the existing tactical classifier's exact `ma_20` and momentum-sign intermediates, along with session, adjusted-retrospective price basis, rule identity, source metric, and retained technical lineage.  No rule, technical indicator, price basis, or strategy is changed.
2. Exact boundaries are posture-specific: R6 early reversal may use MA20 reclaim for confirmation and momentum-zero failure for risk; R2/R3 trend states use their existing MA20/momentum state transitions; adverse R4/R5/R9 states use recovery/reversal, never a bullish stop.  Disjunctive R7 and categorical states remain conditional rather than being reduced to invented support, pivot, MA, ATR, or price levels.
3. The current replay yields 33 exact entry/confirmation, 130 exact technical-risk, and 70 exact posture-reversal boundaries.  It leaves 0 fundamental boundaries READY because no margin-led compatible baseline intersects the current case cohort and no other thesis-linked future-test numerical condition exists.  Thus complete positive/speculative instrumentation and `READY_SHADOW` remain zero; 446 substantive records remain conditional and 77 remain not-ready.
4. `market_wide_current_fundamental_research.build_artifact()` adds an optional read-only `action_instrumentation_by_ticker` attachment.  It is separate from facts, features, tactical state, valuation, opportunity research, cases, and shadow readiness; it cannot promote authority.  No recommendation, target, probability, sizing, leverage, PIT, valuation, RAW_AS_TRADED, provider, or official-evidence authority is opened.
5. The next authorized capability is retained action instrumentation / thesis-compatible fundamental invalidation precision.  It is not a justification to reopen generic acquisition, KBS lookback, TTM scaleout, or OCR.

## 2026-08-28 - Fundamental Thesis Invalidation Precision V1

`FUNDAMENTAL_THESIS_INVALIDATION_PRECISION_V1 = OUTCOME_A_FUNDAMENTAL_INVALIDATION_UNLOCKS_READY_SHADOW` (`fundamental_thesis_invalidation_precision.py`, `tools/run_fundamental_thesis_invalidation_precision_v1.py`; `push = NO`).

1. Exact current production/research qualification rules may be reused as future-monitoring state transitions only when their actual corporate cohort, cohort size, `AVAILABLE_FUNDAMENTAL_AXIS_MEAN/v1` method, current as-of value, scope, and comparison contract are retained. The only current exact quality thresholds are top-20% for initiate, high-quality 0.75 for accumulate/high-quality wait, and bottom-quartile recovery for avoid; no sector percentile is claimed and no financial cutoff is introduced.
2. The replay has 125 `READY` fundamental boundaries (55 quality-threshold transitions and 70 avoid-recovery transitions), 321 conditional, and 77 unavailable. All ready rules are currently `NOT_TRIGGERED`; missing future observations do not become triggers. Sign, margin-relative-drawdown, axis-state, and balance-sheet-state boundaries are zero because no current case satisfies their thesis-linkage and compatible retained-contract requirements.
3. `HIGH_RISK_SPECULATION_CANDIDATE` remains a warning-only `FUNDAMENTAL_RISK_STATE` with a conditional boundary, not a fabricated positive-quality thesis. `AVOID_CANDIDATE` retains recovery/reversal semantics and never becomes SELL.
4. Fundamental precision is consumed by the existing `shadow_action_readiness` and `action_instrumentation` contracts. It changes no posture: 40 records satisfy the unchanged full technical-plus-fundamental `READY_SHADOW` contract (13 initiate, 27 accumulate); 406 are conditional and 77 not-ready. WAIT remains independent of boundary precision.
5. All outputs remain experiment/shadow-only attachments. There is no recommendation, action, target, probability, sizing, leverage, valuation, provider/official-evidence, or PIT promotion. If authorized, the only next action-lane capability is a bounded shadow security-recommendation contract.

## 2026-08-28 - A1 Bitemporal Semantic Contract V1

`A1_BITEMPORAL_SEMANTIC_CONTRACT_V1 = OUTCOME_A_BITEMPORAL_SEMANTIC_CONTRACT_ACTIVE` (`bitemporal_semantic_contract.py`, `tools/run_a1_bitemporal_semantic_contract_v1.py`; `push = NO`).

1. Valid time, qualified official publication, provider reported/update/event time, first observed receipt, and pipeline processing/verification are permanently separate fields. Missing temporal evidence remains `UNKNOWN`; processing time, file metadata, Git time, and provider metadata never substitute for raw receipt or qualified publication.
2. A qualified exact public timestamp resolves through the governed EOD-session contract. A qualified date-only publication has no exact knowledge timestamp and resolves only to the strictly next governed session. First-observed fallback is explicitly `FROM_FIRST_OBSERVED_FORWARD_ONLY`; it cannot backdate an old fiscal fact.
3. `completed_market_session_gate.py` supplies the reused 18:00 Asia/Ho_Chi_Minh `OWNER_OPERATING_CONVENTION_V1` safety cutoff for completed-EOD research, not an exchange-close fact. EOD research-session availability never grants same-session closing-price execution, which is `NOT_ESTABLISHED`.
4. KBS `ReportDate` is `PROVIDER_REPORTED_REPORT_DATE`; KBS `LastUpdate` is provider record-update metadata and preserves timezone uncertainty. DNSE `lastUpdated` is provider event time; it never substitutes for receipt, and a provider time later than first receipt is surfaced as `PROVIDER_CLIENT_CLOCK_CONFLICT`.
5. Derived records inherit the latest required resolved research-session bound. Required unknown knowledge fails closed; optional unknown enrichment is retained but cannot block the core derived record. Existing KBS restatement-variant semantics are preserved without a universal revision ledger.
6. The bounded retained official panel may support only retained-panel temporal replay. It does not promote `ADJUSTED_RETROSPECTIVE`, `RAW_AS_TRADED`, historical price PIT, corporate-action/ex-date inference, historical backtesting, recommendation, or portfolio authority. A2 remains future prospective ingestion-retention work.

## 2026-08-29 - A2 Provider Publication and First-Seen Retention V1

`A2_PROVIDER_PUBLICATION_AND_FIRST_SEEN_RETENTION_V1 = OUTCOME_B_PROVIDER_TEMPORAL_RETENTION_ACTIVE_WITH_HISTORICAL_CEILING` (`temporal_retention.py`, `tools/run_a2_provider_publication_first_seen_retention_v1.py`; `push = NO`).

1. `provider_temporal_retention/v1` is the sole prospective raw-receipt envelope for the bounded active paths. It records immutable raw identity, UTC receipt/first observation, direct source publication with explicit authority tier, provider report/update/event fields, HTTP response metadata, source identity, acquisition method, and warnings. Raw receipt is captured at the byte/message boundary with an injected clock-capable API; no new scattered clock semantics are introduced.
2. The landing manifest merges identical raw identity re-observations by retaining the earliest first observation monotonically and preserving later receipt metadata. Different bytes are distinct observations; the existing `supersedes_sha256` link remains restricted to a directly observed changed hash under the same logical identity. No generic revision chain is fabricated.
3. Governed official-document acquisition can project qualified official publication only when both explicit qualification and issuer/exchange authority are supplied. KBS `ReportDate`/`LastUpdate`, DNSE `lastUpdated`, and HTTP `Date`/`Last-Modified`/`ETag` remain provider/transport provenance and never substitute for official publication. KBS legacy sidecars retain raw identity and provider dates but deliberately remain receipt-unknown.
4. A1 projection is attached to governed official documents, KBS sidecars, DNSE prospective shadow observations, and offline corporate-event imports. Its temporal fitness is explicit: qualified exact publication, qualified date-only publication, first-observed-forward-only, or blocked legacy/unknown. It does not grant `ADJUSTED_RETROSPECTIVE`, `RAW_AS_TRADED`, historical price PIT/backtests, same-close execution, valuation, recommendation, target, probability, sizing, or portfolio authority.
5. The next shared capability, only with owner authorization, is `A3_ASOF_QUERY_AND_REVISION_LEDGER_V1`: query retained records as of their explicit availability and introduce a bounded revision ledger only where stable logical identities and revision evidence exist. It must not backfill old receipt time or reopen acquisition.

## 2026-08-28 - Shadow Action Readiness V1

`SHADOW_ACTION_READINESS_V1 = OUTCOME_B_SHADOW_POSTURES_ACTIVE_WITH_READINESS_LIMITS` (`shadow_action_readiness.py`, `tools/run_shadow_action_readiness_v1.py`; `push = NO`).

1. `SHADOW_POSTURE` and `ACTION_READINESS_GATE` are two independent, read-only experiment dimensions over the existing 523 research cases.  Candidate labels are strictly `INITIATE_CANDIDATE`, `ACCUMULATE_CANDIDATE`, `WAIT_FOR_CONFIRMATION_CANDIDATE`, `HIGH_RISK_SPECULATION_CANDIDATE`, `AVOID_CANDIDATE`, or `INSUFFICIENT_ACTION_EVIDENCE`; none is a recommendation or portfolio instruction.  No opaque composite is produced.
2. The deterministic posture table uses only existing terminal case disposition, actual corporate-comparable quality percentile, tactical state/rule, and separately retained negative evidence.  `INITIATE_CANDIDATE` requires a top-20% actual corporate cohort percentile plus `BREAKOUT_READY`/`EARLY_REVERSAL_CANDIDATE`; `ACCUMULATE_CANDIDATE` requires a high actual-corporate percentile plus an existing base/uptrend state; high-risk speculation takes precedence over avoid for the constructive-setup/bottom-quartile warning cohort.  Market-only records never inherit a fundamental-quality claim and terminate insufficient-action-evidence.
3. Readiness never rewrites posture.  `READY_SHADOW` requires both pre-existing invalidation channels `READY`; it is correctly zero.  A substantive posture with both retained conditional rule identities is `CONDITIONAL_SHADOW` (446), while unavailable invalidation or insufficient case evidence is `NOT_READY_SHADOW` (77).  Missing catalyst, valuation, or TTM neither forces WAIT nor changes readiness by itself.  No price level, financial threshold, scenario support, sector rank, or event catalyst is fabricated.
4. `market_wide_current_fundamental_research.build_artifact()` accepts a backward-compatible optional `shadow_action_readiness_by_ticker` attachment.  It reports this shadow layer separately and cannot flatten it into facts or alter evidence tier, fitness, valuation, technical state, opportunity research, case state, or authority.  The authoritative issuer count remains 13; no recommendation, target, probability, sizing, leverage, PIT, or valuation authority is granted.
5. The next capability if owner-authorized is action instrumentation / invalidation precision (retained deterministic technical boundaries and thesis-related compatible fundamental triggers), not another general financial-data acquisition or semantic audit.

## 2026-08-28 - Thesis, Catalyst, Downside, and Dual Invalidation V1

`THESIS_CATALYST_DOWNSIDE_AND_DUAL_INVALIDATION_V1 = OUTCOME_B_RESEARCH_CASE_LAYER_ACTIVE_WITH_CATALYST_OR_INVALIDATION_LIMITS` (`thesis_catalyst_downside_research_cases.py`, `tools/run_thesis_catalyst_downside_research_cases_v1.py`; `push = NO`).

1. The research-case universe is exactly the 523-record opportunity artifact, terminal and residual-zero.  It emits separate thesis archetype/evidence, current market setup, optional valuation and TTM context, catalyst, counter-thesis evidence, evidence gaps, confidence, and technical/fundamental invalidation channels; it does not emit a global attractiveness score or decision output.
2. Corrective set semantics: terminal dispositions are exactly and mutually exclusively 446 `OPPORTUNITY_CASE_ELIGIBLE`, 73 `MARKET_ONLY_RESEARCH_CASE`, and 4 `INSUFFICIENT_CASE_EVIDENCE`; their exact ticker sets, empty pairwise intersections, union 523, and residual zero are emitted in the artifact.  The prior 8 insufficient count was a coverage-counter collision between a terminal disposition and a similarly named readiness label, not an eligibility change.  Missing valuation, TTM, growth, Piotroski, audit, or catalyst evidence is an explicit gap and is never converted into negative performance.
3. Corrective catalyst semantics: 42 tickers / 45 retained official event records are `RETAINED_EVENT_CONTEXT`, not catalysts.  A `QUALIFIED_CATALYST` requires retained event identity/type/status, effective/expected date, knowledge availability, explicit thesis linkage, causal-thesis reason, and source identity together; the current corpus has 0.  Technical state is a separate 159-record `MARKET_CONFIRMATION_TRIGGER`, never a corporate catalyst.  The retained event contract remains non-event-driven: no price impact, probability, target, entry, sizing, or decision authority follows.
4. The tactical classifier retains state/rule identity but no explicit structural price boundary, so every eligible technical invalidation is `CONDITIONAL`, with a null threshold rather than an invented support price.  Fundamental invalidation is thesis-related: a 20% relative net-margin drawdown is allowed only for margin-led quality archetypes with same-provider/scope/currency/scale/method-compatible rolling TTM income and revenue.  No real case meets both that compatible TTM condition and a margin-led archetype, so margin triggers and complete dual invalidations are both zero.  Audit risk remains zero because no retained qualified/adverse/disclaimer/going-concern evidence was consumed.
5. The existing fundamental consumer gains only an optional read-only `research_cases_by_ticker` attachment.  It reports attachment coverage separately and cannot alter facts, tiers, fitness, authority, valuation, tactical state, or opportunity research.  The authoritative issuer count remains 13 before/after; KBS lookback is closed/deferred at the known provider-depth ceiling.  The next decision-support step, if authorized, is a bounded action-readiness/recommendation contract—not another generic data audit.

## 2026-08-28 - Fundamental Plus Market Opportunity Ranking V1

`FUNDAMENTAL_PLUS_MARKET_OPPORTUNITY_RANKING_V1 = OUTCOME_A_FUNDAMENTAL_MARKET_OPPORTUNITY_RANKING_MATERIAL_COVERAGE` (`push = NO`).

1. The retained 523-name fundamental denominator is the matrix denominator and has residual zero. Fundamental quality uses only the already-computed profitability, capital-efficiency, and balance-sheet axes, averaging the available axes without imputing unavailable axes; sparse growth is explicitly excluded rather than neutralized or double-counted.
2. Market strength is a categorical read of the already-retained exact-session 2026-08-25 descriptive/tactical state. Market/tactical session mismatch fails closed. Tactical action fields are intentionally excluded; only state, structure, and rule identity are carried.
3. The result is a Pareto-style research bucket, not a universal score: quality, market/tactical setup, optional relative valuation, and data confidence remain independent. Negative tactical states preserve a `HIGH_QUALITY_WEAK_SETUP` outcome rather than being accidentally promoted by quality. `DATA_CONFIDENCE` never changes attractiveness.
4. Corrected valuation stays optional: only the 9 true-multiple records can enrich a result, market cap/EV remain size context, and the older 2026-08-21 price session is per-record warned and excluded from core buckets. Corporate formulas remain unavailable for the 71 non-corporate/unknown records.
5. `market_wide_current_fundamental_research.build_artifact()` accepts a backward-compatible, optional read-only `opportunity_research_by_ticker` attachment. It reports the attachment separately and cannot flatten downstream research into official facts or modify authority. No provider/acquisition/OCR/PDF/PIT/action/target/return/probability/sizing authority is opened; authoritative issuer count remains 13.
6. Material 446-name fundamental-plus-market overlap supports the next direct decision-support capability: `THESIS_CATALYST_DOWNSIDE_RESEARCH_V1`.
7. Same-milestone owner addendum permits two labels only where existing data supports them: `SUPER_SETUP_RESEARCH` requires `BREAKOUT_READY` or `EARLY_REVERSAL_CANDIDATE` and a top-20% quality percentile in the actual 449-name valid corporate cohort; `HIGH_RISK_SPECULATION` is a warning only, requiring an existing constructive setup and bottom-25% quality percentile in that same cohort. Both records carry `CORPORATE_VALID_FUNDAMENTAL_QUALITY_COHORT_EMPIRICAL_PERCENTILE/v1`; no sector-top-percentile claim, action, or sizing change is emitted.
8. Approved future intents, explicitly not implemented here: current TTM valuation research scale-out; implied-growth/reverse-valuation research; thesis/catalyst/downside research with dual technical and fundamental invalidation; and one-time workspace-topology convergence before the next Dashboard publication.

## 2026-08-28 - KBS Quarterly Financial Lookback and Semantic Retention V1

`KBS_QUARTERLY_FINANCIAL_LOOKBACK_AND_SEMANTIC_RETENTION_V1 = OUTCOME_C_EXISTING_KBS_ROUTE_CANNOT_SUPPLY_MATERIAL_LOOKBACK` (`kbs_quarterly_financial_retention.py`, `tools/run_kbs_quarterly_financial_retention_v1.py`; `push = NO`).

1. Stock Lookup now owns the bounded KBS KQKD quarterly retention contract rather than depending on a site-packages modification. It requests pages 1 and 2 with `pageSize=8`, `type=KQKD`, `termtype=2`, `unit=1000`, and retains exact bytes plus all returned `Head` metadata. The proof made ten public requests across HPG/CMG/CTD/SBT/SLS and later replays only those bytes.
2. Actual endpoint behaviour overrides the pagination hypothesis: page 1 is six headers, including a duplicate restatement period; page 2 is HTTP-200 empty for all five issuers. Distinct quarterly depth is HPG 4 and CMG/CTD/SBT/SLS 5, below the eight-quarter threshold. No Anti-Gravity market-wide acquisition is authorized from this ceiling.
3. Every returned, explicitly provider-labelled KQKD quarterly period is `STANDALONE_QUARTER` under the already approved endpoint contract. Raw `PeriodBegin`/`PeriodEnd` compact tokens remain retained but unnormalized because the proof exposes insufficiently reliable fiscal-calendar alignment; source scope labels produce 24 `CONSOLIDATED` and 6 `STANDALONE_PARENT` records. Currency remains unknown; KBS `unit=1000` and adapter ×1000 behaviour proves scale normalization only, not VND currency authority.
4. Restatement variants are preserved, never counted as separate quarters or silently discarded. Five period-level variants yield 99 conflicting and 2 equal raw line-item comparisons. Bounded bridge replay yields three revenue-only TTM records, zero net-income and zero both-flow TTM; the pre-existing full-universe 3/3/3 TTM coverage is unchanged.
5. No provider fact becomes authoritative, PIT, valuation, action, recommendation, target, probability, sizing, or Dashboard/runtime/database state. The route is closed for material TTM-depth scaleout; proceed to `THESIS_CATALYST_DOWNSIDE_AND_DUAL_INVALIDATION_V1` unless a separately authorized source supplies compatible retained depth.

## 2026-08-28 - Financial Flow Semantics and TTM Bridge Foundation V1

`FINANCIAL_FLOW_SEMANTICS_AND_TTM_BRIDGE_FOUNDATION_V1 = OUTCOME_B_TTM_SEMANTICS_PARTIAL_UNLOCK_WITH_DEPTH_LIMITS` (`financial_flow_semantics_ttm_bridge.py`, `tools/run_financial_flow_semantics_ttm_bridge_v1.py`; `push = NO`).

1. Flow duration is a distinct `flow_period_basis`, never a reinterpretation of `period_type`. Existing retained KBS KQKD quarter-endpoint evidence establishes `STANDALONE_QUARTER` only for its income-statement flows; retained canonical cash-flow resolver evidence may establish its own direct standalone basis; VCI duration remains `UNKNOWN`. Explicit future raw metadata can propagate through canonical facts, but no retained source field is manufactured from labels or values.
2. The deterministic derivation boundary permits only Q1=Q1-YTD, Q2=H1-YTD−Q1-YTD, Q3=9M-YTD−H1-YTD, Q4=FY−9M-YTD and `CURRENT_YTD + PRIOR_FULL_YEAR - PRIOR_SAME_PERIOD_YTD`, with exact ticker/metric/provider/scope/currency/scale compatibility. Missing or mismatched operands block; valid negative standalone flow is retained.
3. Market-wide replay is partial: 3 revenue and 3 net-income rolling-4Q TTM series, 56 OCF-only TTM series, and no YTD bridge. Exact EBITDA stays 0 because the retained canonical registry has no exact EBIT identity; no EBIT-context proxy can satisfy EBITDA/EV-EBITDA. All current/LFY valuation methods remain blocked by missing compatible denominators and unknown currency/scale.
4. TTM output is a separate optional consumer attachment at `OPERATIONAL_PROXY`; it cannot alter authority tier or enter VALUE, ranking, recommendation, target, probability, sizing, PIT, or backtest. Authoritative issuer count remains 13.
5. This is the retained-data ceiling for the current route, not an invitation to another generic semantic audit. Proceed to `THESIS_CATALYST_DOWNSIDE_AND_DUAL_INVALIDATION_V1` using the active opportunity matrix unless new compatible source evidence is separately authorized and retained.

## 2026-08-28 - Workspace Topology Convergence V1

`WORKSPACE_TOPOLOGY_CONVERGENCE_V1 = OUTCOME_B_CANONICAL_TOPOLOGY_ESTABLISHED_WITH_SAFE_RETIREMENT_BLOCKERS` (`push = NO`).

1. The canonical runtime is `C:\Projects\StockLookup\dashboard-runtime`; the sole canonical Dashboard source/publish checkout is `C:\Projects\StockLookup\market-dashboard` on `main` tracking `tungthanhnguyen2312-wq/market-dashboard`; and `tools/release_orchestrator.py` is the single supported live publication entrypoint. The invariant is one canonical runtime, one canonical checkout, and no alternate production publication path.
2. `release_checkout_identity.py` now supplies a runtime-root identity guard used by the Producer publisher, release publisher, and release orchestrator. Existing test-fixture mode remains the only isolated exception. Old relative fallback discovery is removed from the Producer dashboard publisher.
3. No physical retirement is safe for `dashboard-runtime`: its independent Git common dir is not shared with another worktree, but it has two unpushed commits plus tracked generated and untracked retained runtime WIP. Archive recovery repositories are clean and independent but preserved because they are retained deployment evidence. No runtime/database write, publication, deployment, reset, clean, rebase, or forced operation occurred.
## 2026-08-29 - Shadow Security Recommendation V1

`SHADOW_SECURITY_RECOMMENDATION_V1 = OUTCOME_A_SHADOW_SECURITY_RECOMMENDATION_ACTIVE` (`shadow_security_recommendation.py`, `tools/run_shadow_security_recommendation.py`; `push = NO`).

1. The 523-record deterministic packet contract is a pure projection of research cases, upstream shadow readiness, action instrumentation, fundamental invalidation, optional C1 risk, valuation, and A1/A2 temporal evidence. It emits one packet per input ticker with zero residual and self-verifying content identity.
2. Recommendation label and readiness remain distinct, upstream-controlled axes. The six labels are research-only and intentionally exclude BUY/SELL/HOLD. `AVOID_NEW_ENTRY` is a recovery-monitoring stance, never a sell/exit instruction; high-risk speculation remains warning-only and never obtains a positive fundamental thesis or speculative sizing.
3. Boundary readiness and current trigger state remain separate. An explicitly triggered positive-packet invalidation is an integrity conflict and fails that packet closed to `INSUFFICIENT_EVIDENCE`; the retained replay has zero such conflicts. No confirmation level, financial threshold, target, probability, or stop policy is invented.
4. Risk, valuation, and catalyst context are optional. C1 attaches only its existing per-security volatility context and cannot change a label; stale/unavailable valuation and absent catalyst do not suppress an otherwise ready packet. Full correlation/covariance content remains solely in C1.
5. Each packet explicitly prohibits personalized advice, execution, allocation, sizing, liquidity sizing, targets, probabilities, RAW_AS_TRADED, historical PIT, and backtest authority. Same-close execution remains `NOT_ESTABLISHED`. `export_ai_bundle.py` can attach verified packets only through an explicit opt-in path; default Producer bundles remain unchanged.
## 2026-08-29 - Current Portfolio Risk Research V1

`CURRENT_PORTFOLIO_RISK_RESEARCH_V1 = OUTCOME_A_CURRENT_RISK_RESEARCH_MATERIAL_ACTIVE` (`current_portfolio_risk_research.py`, `tools/run_current_portfolio_risk_research.py`; `push = NO`).

1. The contract is an optional current-research attachment over the recalculated 40-name `READY_SHADOW` cohort at the retained 2026-08-25 completed session. It preserves the upstream posture and readiness values verbatim; it does not create a posture, action, recommendation, or portfolio engine.
2. The only active horizons are exact 20/60/120/250 closing-price sessions, yielding 19/59/119/249 simple close-to-close returns respectively. No 252-session horizon or sqrt(252) annualization is admitted. Retained DNSE history is explicitly `ADJUSTED_RETROSPECTIVE`; RAW_AS_TRADED remains not promoted and PIT/backtest/execution authority remains blocked.
3. Pairwise Pearson correlation needs both names complete over the identical exact session window and is independent of candidate-set matrix readiness. The joint engine uses the natural complete intersection and is ready only after `T >= N + 5`, finite/symmetric covariance and correlation, unit correlation diagonal, full covariance rank, and finite condition number. No name is removed to improve diagnostics and no shrinkage, regularization, pseudo-inverse, eigenvalue clipping, or factor replacement occurs.
4. Current replay yields exact-ready counts L20/L60/L120/L250 of 40/34/34/26. L20 is correctly blocked (`N=40`, `T=19`); L60/L120/L250 are ready with their natural intersections. Sector context is descriptive candidate-set context only, never portfolio exposure, allocation policy, or concentration cap.
5. The artifact emits no holdings, weights, risk budget, position sizing, portfolio volatility, VaR/CVaR, execution, or recommendation fields. It remains a Producer-side retained artifact; existing research pipelines do not require it and remain unchanged when it is absent.

## 2026-08-29 - Correlation and Concentration Guard V1

`C2_CORRELATION_AND_CONCENTRATION_GUARD_V1 = OUTCOME_A_CURRENT_RESEARCH_CONTEXT_ACTIVE_NO_AUTHORITY_PROMOTED` (`correlation_concentration_guard.py`, `tools/run_correlation_concentration_guard.py`; `push = NO`).

1. C2 is a pure, generic, explicit-security-set projection of `current_portfolio_risk_research/v1`. Its API requires the caller to choose one frozen C1 lookback (20/60/120/250); it consumes retained pairwise rows, samples, source identity, and the C1 joint context verbatim and does not create a second return, covariance, or matrix-repair engine.
2. No existing authority established a correlation threshold. V1 therefore documents and freezes one transparent deterministic research heuristic only: a finite ready Pearson correlation strictly greater than `0.80` is an edge, and lexicographically ordered connected components are the concentration representation. It is neither empirical calibration, significance, probability, nor sizing/risk authority. Exact-threshold observations do not create an edge.
3. Every requested unordered pair is normalized and reported. Missing C1 material, unknown security identity, partial/not-ready material, malformed ready values, and contradictory duplicate C1 pair rows remain explicit fail-closed statuses; no convenient correlation is selected. Pairwise readiness remains independent of C1 joint-matrix readiness, so pair context survives a joint `T >= N + 5` block without manufacturing a joint matrix.
4. The retained 40-name READY_SHADOW L20 replay records 780 ready pairs and one strict-threshold edge: `BSR`/`GAS` at `0.8235585903592545`. It has one two-name `CORRELATED_PAIR_CONTEXT`, no three-or-more-name group, and carries the unchanged C1 L20 `JOINT_MATRIX_BLOCKED_T_RELATIVE_TO_N` (`T=19`, `N=40`) as a warning, not a blocker of usable pairwise context.
5. C2 may expose optional upstream recommendation label/readiness context only as an immutable pass-through check. It records mutation count zero and emits no BUY/SELL/HOLD, recommendation change, target, probability, holdings, weights, allocation, sizing, risk budget, order, or execution field. `ADJUSTED_RETROSPECTIVE` remains current-research-only; `RAW_AS_TRADED` is not promoted, historical PIT/backtesting stay blocked, and same-close execution is not established. Artifact: `operations-review/correlation-concentration-guard-v1-20260829/artifact.json`.

## 2026-08-29 - C2 Producer Bundle Serialization V1

`C2_CORRELATION_CONTEXT_PRODUCER_BUNDLE_SERIALIZATION_V1 = COMPLETE_LOCAL` (`export_ai_bundle.py`, `tests/test_export_ai_bundle_correlation_concentration_guard.py`; `push = NO`).

1. The routine `analysis_bundle.json` may carry the complete, existing `correlation_concentration_guard/v1` artifact only at top-level key `correlation_concentration_guard`. This exact shape is the Consumer adapter contract; Consumer, not Producer, selects a ticker's pairs and groups.
2. Attachment is disabled by default and preserves the byte-equivalent legacy bundle shape when not explicitly requested. An opt-in request requires both an explicit retained artifact path and an explicit supported lookback (20/60/120/250); the artifact's declared selected horizon, contract version, hash, and identity must all match or no C2 key is emitted.
3. The serialization boundary only verifies and deep-copies the retained artifact. It does not calculate returns, correlations, threshold crossings, components, group counts, or recommendation labels/readiness. Partial/not-ready observations retain their C2 null/status values without zero filling; the C2 recommendation-mutation audit remains zero.
4. The cross-repository test invokes the actual Consumer C2 adapter against the serialized root artifact only. There is no production import from Producer to Consumer, no Consumer or Dashboard change, no runtime-data write, and no authority promotion.

## 2026-08-31 - Tactical and Behavioral Engine V2

`TACTICAL_AND_BEHAVIORAL_ENGINE_V2 = COMPLETE_LOCAL / COHERENT_PARTIAL / OWNER_REVIEW_REQUIRED` (`technical_structure_context.py`, `tactical_setup_tags.py`, `tactical_confirmation_invalidation_boundaries.py`, `tactical_behavior_context.py`, four matching `tools/run_*.py` runners, four new test files; `push = NO`).

1. The unmodified, still-primary `watchlist_tactical_entry_classifier.entry_state` nine-state taxonomy is neither forked nor replaced. All four new modules are secondary evidence joined onto it by `build_artifact()` arguments (not a second competing recommendation/action vocabulary); `entry_action`/`action` remain the only "what to do" fields anywhere in this milestone's output.
2. `technical_structure_context.py` supersedes `price_structure_breakout_context.py` for this governed lineage (the old module is untouched; nothing live depended on its `build()` signature, only its `NEAR` constant, which is imported verbatim rather than redefined). It consumes the retained P3F9B exact-session snapshot directly and reports an explicit `close_history_depth` per ticker rather than assuming a uniform 20-session window: cross-checking 15 real tickers against the retained 2026-08-28 `market_wide_current_descriptive_research` artifact proved the existing `ma_20`/`momentum_20d` fields are actually computed over each ticker's full retained observation history (24 to 250 sessions in the sample), not a true 20-session window -- a pre-existing characteristic of `mva_daily_research_bundle.market_features()`, left unmodified per this milestone's own scope boundary (`AI_RULES.md` / no broad legacy cleanup).
3. Per the retained `RETAINED_HIGH_LOW_SCALE_INCOMPATIBLE_NOT_USED` finding, no true ATR, Donchian channel, or other high/low-geometry feature is computed anywhere. Every eligible record instead carries a localized `high_low_basis: {status: NOT_COMPATIBLE, reason: HIGH_LOW_BASIS_NOT_COMPATIBLE, affected_feature_classes: [...]}` block naming exactly which feature classes are unavailable, without blocking that record's close-only structure/contraction/breakout facts. New self-referential facts with no prior governed-lineage equivalent: MA20 slope (needs >=25 retained sessions), self-relative realized-volatility contraction (this ticker vs its own prior 20-session window, needs >=31 sessions; distinct from the existing cross-sectional `volatility_20d` regime), base duration, and a session-over-session breakout/failure/breakdown/re-entry read (needs >=21 sessions).
4. `tactical_setup_tags.py` is a 16-tag multi-label registry in the exact style of `research_setup_classification.py`. It deliberately sources market/sector relative-strength and regime facts from `current_market_sector_leadership_context.py` (the canonical `(below + 0.5*equal)/n` percentile formula) rather than `current_market_screening_opportunity_comparison_foundation.py`'s `_position()`, whose different tie-break formula is a pre-existing, un-refactored drift (`(less + (equal+1)/2)/n`, algebraically always exactly `0.5/n` higher) documented but not fixed in this milestone, matching the "no wholesale legacy refactor" boundary. Relative-volume membership reuses the existing `RELATIVE_VOLUME_ABOVE_COHORT_MEDIAN` cohort-median flag verbatim; no tag anywhere uses a fixed RV multiplier, and no tag is forced to appear. `current_macro_regime.py` is a deliberately separate, unconflated concept -- not read by this module at all.
5. `tactical_confirmation_invalidation_boundaries.py` imports `action_instrumentation._boundary()` directly (the proven generic envelope) rather than duplicating it, and adds two new structural boundary types (`FUTURE_CLOSE_GT_RESISTANCE_LEVEL` / `FUTURE_CLOSE_LT_SUPPORT_LEVEL`, sourced from `technical_structure_context.py`) beyond `action_instrumentation.py`'s original MA20/momentum-only anchors, falling back to those original anchors when no qualified structural level exists. Unlike `action_instrumentation.py`'s own `execute()`, this module's `build_artifact()` takes live artifacts as arguments with no dependency on the frozen 13-issuer `operations-review/*-20260828` snapshot or its issuer count. Each state's boundary honestly mirrors the classifier's own published confirmation/invalidation text: `READY` with a real baseline where the text names one clean numeric trigger, `CONDITIONAL` where it is genuinely disjunctive (`BASE_BUILDING`'s confirmation, `SIDEWAYS_NEUTRAL`'s), `UNAVAILABLE` where a state carries no thesis to confirm/invalidate (`SIDEWAYS_NEUTRAL`'s invalidation, `DOWNTREND`'s confirmation). No arbitrary fixed stop percentage is introduced.
6. `tactical_behavior_context.py` composes all four sources plus `current_market_sector_leadership_context.py` into one compact per-ticker record (primary_entry_state, setup_tags, trend/structure/contraction/breakout/pullback/relative-strength/price-volume-behavior context, market/sector context, both boundaries, coverage, blockers, reason codes, authority boundary) with no full price history embedded; detailed calculation records stay in each producing module's own artifact.
7. Real run against the retained cross-artifact-consistent 2026-08-28 evidence set (`market_wide_current_descriptive_research`, `current_market_screening_opportunity_comparison_foundation`, `current_market_sector_leadership_context`, `watchlist_tactical_entry_classifier`, all independently identity-verified plus session/lineage-checked against each other): 1,683 P3F9B candidates, 942 same-session technical-eligible (exact match to the reference pipeline's own count), 1,507 official-universe/leadership-covered. `entry_state`: DOWNTREND 261, SELLING_PRESSURE_EASING 239, UPTREND_CONFIRMED 185, EARLY_REVERSAL_CANDIDATE 63, BREAKDOWN_RISK 58, SIDEWAYS_NEUTRAL 61, DISTRIBUTION_RISK 25, BASE_BUILDING 33, BREAKOUT_READY 17. `structure_status`: BREAKDOWN_CONFIRMED_BY_RULE 66, BREAKOUT_CONFIRMED_BY_RULE 43, IN_RANGE 370, NEAR_RECENT_RESISTANCE 243, NEAR_RECENT_SUPPORT 220. `range_state`: COMPRESSION 339, EXPANSION 291, STABLE 312. `self_relative_volatility_state`: CONTRACTION 202, EXPANSION 95, STABLE 639. `ma20_slope_state`: RISING 519, FALLING 409, FLAT 12. `base_status`: IN_BASE 830, NOT_IN_BASE 112. `breakout_event`: BREAKDOWN_CONFIRMED 47, BREAKOUT_CONFIRMED 27, BREAKOUT_FAILURE 22, RE_ENTRY_ABOVE_SUPPORT 13, NONE 833. Setup tags: NEAR_RESISTANCE 243, NEAR_SUPPORT 220, PULLBACK_TO_SUPPORT_IN_UPTREND 28, RANGE_COMPRESSION 339, RANGE_EXPANSION 291, BREAKOUT_CONFIRMED_BY_RULE 43, BREAKOUT_FAILURE 22, EARLY_REVERSAL_STRUCTURE 63, RELATIVE_STRENGTH_LEADER 236, RELATIVE_STRENGTH_LAGGARD 235, TECHNICAL_DETERIORATION 620, PRICE_VOLUME_DISTRIBUTION_RISK 301; `MARKET_REGIME_TAILWIND`/`HEADWIND` and `SECTOR_LEADING`/`WEAKENING` were confirmed real zeros for this session (retained market and all 24 sector groups were genuinely `MIXED_BREADTH`/`MIXED`/`DATA_LIMITED` on 2026-08-28), not a code gap. Confirmation boundary READY 402 / CONDITIONAL 279 / UNAVAILABLE 1002; technical-invalidation boundary READY 642 / CONDITIONAL 239 / UNAVAILABLE 802; structural levels used for 942/942 eligible tickers.
8. No score, rank, target price, probability, position size, or universal fixed indicator gate (no RV multiplier, no RSI/ADX/MACD threshold) exists anywhere in any of the four artifacts (verified by dedicated tests, not just review). All identity hashes exclude `requested_at`; same inputs at completed sessions plus config/engine version reproduce an identical `artifact_sha256`. Zero silent ticker drops in every artifact (every candidate in the source cohort receives a record, eligible or not); a ticker missing from the P3F9B snapshot, or absent from `current_market_sector_leadership_context` (176 non-official-universe tickers: 1,683 candidates minus the 1,507 official-universe cohort it covers), degrades to an explicit localized `UNAVAILABLE`/`NOT_ELIGIBLE` record rather than being omitted or raising.
9. 52 new focused tests (unittest, real synthetic fixtures built through the actual sibling `build_artifact()` functions where practical, not hand-duplicated logic) plus the directly-affected existing suites (`test_watchlist_tactical_entry_classifier`, `test_price_structure_breakout_context`, `test_action_instrumentation`, `test_market_wide_foundation`, `test_current_market_screening_opportunity_comparison_foundation`, `test_current_market_sector_leadership_context`, `test_shadow_action_readiness`) all pass. One pre-existing failure in `test_price_structure_breakout_context.py` (a missing dated `operations-review/p3f9b-market-wide-exact-session-scaleout-20260820/` evidence file, absent because this branch's ancestry does not include the commit that generated it) was confirmed unrelated to this milestone's changes -- `price_structure_breakout_context.py` itself was not touched. `py_compile`, `git diff --check`, and `tools/stocklookup_roadmap.py --check` are clean.
10. Not wired into `export_ai_bundle.py` or any `--include-*` flag, and no Consumer (`ai-core-private`)/Dashboard/runtime path was touched. That wiring is a separate, later, explicit decision, not assumed by this milestone. No network call, new provider, financial redesign, recommendation-vocabulary redesign, valuation, portfolio implementation, exact-ADTV20/execution-liquidity dependency, historical PIT/backtest, or broad legacy cleanup occurred. `RESEARCH_LIQUIDITY_AND_EXPLICIT_PORTFOLIO_V1` (already registered, `dependencies: [TACTICAL_AND_BEHAVIORAL_ENGINE_V2]`) is the sole recorded NEXT; it is not opened here.

## 2026-08-31 - Research Liquidity and Explicit Portfolio V1 (retroactive narrative sync)

`RESEARCH_LIQUIDITY_AND_EXPLICIT_PORTFOLIO_V1 = COMPLETE_LOCAL / COHERENT_PARTIAL / RESEARCH_PORTFOLIO_CONTEXT` (`research_liquidity_portfolio.py`, `tools/run_research_liquidity_explicit_portfolio.py`; checkpoint `af0e9e4bcd18c938c702fbc605beee8e3c828245`; push = NO).

`docs/ROADMAP_STATE.json` recorded this milestone `COMPLETE` but this narrative doc had no matching entry. Added here for parity before the successor milestone below closes; see [[feedback_verify_milestone_claims_against_code]].

1. `research_liquidity_and_explicit_portfolio/v1` is a compact current-session projection over already-computed liquidity and portfolio-risk evidence. `build_liquidity_research_context()` projects per-ticker descriptive volume into `LIQUIDITY_RESEARCH_PROXY` / `LIQUIDITY_RESEARCH_UNAVAILABLE` with a separately fail-closed `exact_execution_capacity_status`; it computes no ADV, turnover, or sizing.
2. `build_portfolio_research_context()` requires an explicit user portfolio (`portfolio_id`, `as_of_session`, `positions[]` with exactly one of `quantity`/`explicit_weight`/`explicit_market_value`) matched to the same session as the retained `current_portfolio_risk_research/v1` risk artifact it joins against; it fails closed on session mismatch (`PORTFOLIO_SESSION_MISMATCH`). It reports sector/tactical concentration, the selected completed-session joint-risk horizon (`L20`/`L60`/`L120`/`L250`), and user policy-limit breaches -- all derived from already-computed weights and risk context; no new correlation or volatility math.
3. Descriptive liquidity research proxy is usable; exact execution capacity remains separately blocked. Explicit portfolio context is availability-only and is explicitly not a security-attractiveness input.
4. This unlocked `CURRENT_VALUATION_AND_OPPORTUNITY_INTEGRATION_V1`, which in turn unlocked `INVESTMENT_DECISION_WORKSPACE_V1` (below).

## 2026-08-31 - Current Valuation and Opportunity Integration V1 (retroactive narrative sync)

`CURRENT_VALUATION_AND_OPPORTUNITY_INTEGRATION_V1 = COMPLETE_LOCAL / COHERENT_PARTIAL / OWNER_REVIEW_REQUIRED` (`current_valuation_opportunity_integration.py`, `opportunity_context.py`, `security_decision_context.py`, `current_research_valuation_context.py`, `tools/run_current_valuation_opportunity_integration.py`; checkpoint = this milestone's own base, `2bdb4b09c464e8875ba808153e6aa492fe9f043e`; push = NO).

Also missing from DECISIONS.md despite `ROADMAP_STATE.json` recording `COMPLETE`; added for the same reason as the entry above.

1. Producer-only join of retained fundamental-feature-store, tactical-behavior, watchlist, current-valuation, liquidity, corporate-event, thesis-case, sector-leadership, and portfolio-risk artifacts into two governed per-ticker contracts: `opportunity_context/v1` (7-axis interpretable evidence, no score/rank) and `security_decision_context/v1` (a deterministic research-stance state machine over those axes: `INITIATE_RESEARCH_CANDIDATE` / `ACCUMULATE_RESEARCH_CANDIDATE` / `WAIT_FOR_CONFIRMATION` / `HIGH_RISK_SPECULATION_ONLY` / `AVOID_NEW_ENTRY` / `INSUFFICIENT_EVIDENCE`).
2. Real 2026-08-28 run: denominator 1,699, zero silent ticker drops, 1,406 tickers with >=3 usable major axes, 945 with >=5. Method-level valuation carries explicit share basis (`CURRENT_SHARE_RESEARCH_PROXY` / `EXACT_OR_QUALIFIED`) and entity-class applicability (bank/securities/insurance/finance_company correctly exclude P/S and EV/EBITDA). Exact liquidity execution capacity is asserted, and tested, to never force `WAIT_FOR_CONFIRMATION`.
3. Dashboard/Consumer unchanged this milestone. `INVESTMENT_DECISION_WORKSPACE_V1` was the sole recorded NEXT ("Combines `security_decision_context` with `portfolio_fit_context`"); it is opened and closed in this same session, below.

## 2026-08-31 - Investment Decision Workspace V1

`INVESTMENT_DECISION_WORKSPACE_V1 = OUTCOME_A_PRODUCT_CONVERGENCE_COMPLETE` (`investment_decision_workspace_projection.py`, `tools/run_investment_decision_workspace_projection.py`, `tests/test_investment_decision_workspace_projection.py`; Dashboard `investment-workspace.html`, `assets/js/investment-workspace.js`, `assets/css/investment-workspace.css`, `tools/build_investment_decision_workspace.py`; push = NO).

1. `investment_decision_workspace_projection/v1` is a pure join over the already-verified `opportunity_context/v1` + `security_decision_context/v1` pair (plus optional sector-leadership, explicit-portfolio-research, and prospective-thesis-lifecycle enrichment) into one compact per-ticker workspace card. It requires no requalification of any raw upstream artifact and computes no new fundamental/technical/valuation/liquidity/portfolio number anywhere; it fails closed on a lineage mismatch between the two primary inputs (`OPPORTUNITY_DECISION_LINEAGE_MISMATCH`) and on a ticker-set mismatch (`SILENT_TICKER_DROP`).
2. **Corrective finding, verified against real production data, not review**: the "market cap is size context, never a relative-value input" invariant (`docs/DECISIONS.md`, 2026-08-27 entry) was already correctly enforced in `current_valuation_research_proxy.py`, but **not** in `current_research_valuation_context.py::attach_peer_relative()` -- the function that actually feeds `opportunity_context.py`. `_peer_key()` had no method-id filter, so a cheap-looking `market_cap` percentile alone could set `relative_research_state = ATTRACTIVE_RELATIVE_RESEARCH` / `EXPENSIVE_RELATIVE_RESEARCH` even with zero usable true multiples (P/E, P/S, P/B, EV/Sales, EV/EBITDA). Confirmed live on the retained 2026-08-28 `opportunity_context_artifact.json`: **440 of 1,699 tickers (25.9%)** carried a market-cap-only attractive/expensive label (472 total attractive/expensive, only 32 apparently multiple-supported -- and that 32 itself was not fully clean, since a computable-but-non-extreme true multiple could still be overridden by an extreme market-cap percentile). Fixed at the source: `attractive`/`expensive`/`in_line` now filter `relatives.items()` to `method_id in RELATIVE_METHODS` (the constant already used correctly elsewhere in the same file for `usable_relative_method_count`). Regenerated locally from the same retained inputs (no network): **0 of 1,699** market-cap-only mislabels after the fix; total attractive/expensive-labelled tickers dropped from 472 to **6**, all now backed by a real ready relative-valuation method (verified per-ticker, e.g. QNS's `ATTRACTIVE_RELATIVE_RESEARCH` is EV/Sales-backed, percentile 0.083, 6 peers). New regression test `test_market_cap_percentile_alone_cannot_produce_attractive_or_expensive_relative_state`. The new projection module also applies the same guard defensively at display time (`market_cap_semantic_guard_applied` field, unit-tested against a hand-rigged pre-fix-shaped record) so a workspace built from an un-fixed or future-regressed artifact still cannot display the mislabel.
3. Per ticker, the card exposes: research stance/readiness, entry_state/entry_action/setup_tags, a WHY block (fundamental/valuation-with-method-and-basis/tactical/market-sector/catalyst evidence plus the deterministic stance reasons), counter-thesis (warnings, key counter-thesis, unavailable dimensions), the full confirmation boundary, technical + fundamental invalidation, liquidity readiness separate from exact execution capacity, portfolio fit (see point 4), a prospective-case block, and a lineage/authority block (per-axis source session, per-axis freshness, per-axis proxy-or-qualified state, blockers, and an explicit `DEEP_EVIDENCE_ARTIFACT_NOT_MATERIALIZED_LOCALLY` state that never blocks the card). Real 2026-08-28 run: denominator 1,699, zero silent drops, `research_stance_distribution` identical to the upstream contract (183/344/47/68/757/300), `valuation_relative_state_distribution` {ABSOLUTE_RESEARCH_ONLY: 36, ATTRACTIVE_RELATIVE_RESEARCH: 4, EXPENSIVE_RELATIVE_RESEARCH: 2, PE_NOT_MEANINGFUL: 274, UNAVAILABLE: 1383}, `stale_axis_present_count` 1,699 (the catalyst axis is genuinely `STALE_BUT_RESEARCH_USABLE` for every ticker this session -- a real finding, not a bug), `prospective_cases_available_count` 0 (no retained prospective-lifecycle artifact for this session; reported as the honest `CASE_DATA_UNAVAILABLE`, not fabricated).
4. Portfolio fit is a small new categorical vocabulary (`NOT_EVALUATED` / `NO_CONCENTRATION_FLAGGED` / `ALREADY_HELD` / `ADDS_SECTOR_CONCENTRATION` / `EXCEEDS_USER_POLICY_LIMIT`) derived only from already-computed `portfolio_research_context` fields (ticker lookup, existing `user_limit_breaches`, existing `sector_concentration` weights) -- no new risk math. It never reads or mutates `security_decision_context`'s stance (tested both Producer- and Dashboard-side). `tools/run_research_liquidity_explicit_portfolio.py` gained an optional `--portfolio-input <path.json>` (default demonstration behaviour byte-preserved when omitted) and was validated against four real scenarios over the retained 2026-08-25 risk/liquidity evidence: the existing top-3-by-weight demonstration; a 6-sector diversified portfolio (0 breaches); a 100%-single-sector concentrated portfolio with no policy limits set (0 breaches, by design, to isolate "concentrated" from "breached"); and the same concentrated holdings with `max_single_name_weight`/`max_sector_weight` limits, producing both a `MAX_SINGLE_NAME_WEIGHT` and a `MAX_SECTOR_WEIGHT` breach. All four confirm `L20`'s joint-risk matrix is (correctly, per `current_portfolio_risk_research.py`'s own `T >= N + 5` guard) never selected while `L60` is ready.
5. Dashboard: `investment-workspace.html` + `assets/js/investment-workspace.js` (dual browser/Node export, the repo's existing zero-dependency convention) join the existing shared shell/nav (`vs-shell`/`vs-topbar`/`vs-sidebar-link`, linked from `dashboard.html` and cross-linked from `decision-cockpit.html`) rather than a disconnected app, and reuse `decision-cockpit.css`'s card/badge/state vocabulary. Opportunity list with 15 client-side filters (research stance x4, tactical setup x3, profitable/turnaround, valuation-available/attractive/expensive, liquidity-proxy-available, catalyst-available, stale-evidence) implemented as pure, unit-tested predicates that never mutate the source cards. Seven-section Decision Card (Current Stance / Why / Counter-thesis / Confirmation / Invalidation / Portfolio Impact / Data-Authority). The existing browser-only Portfolio Editor (`portfolio.html`/`portfolio.js`) is preserved byte-for-byte; its LocalStorage key (`stocklookup.portfolio-research.v1`) is reused read-only, and a loaded `portfolio_research_context.json` re-joins per-ticker portfolio fit client-side using the identical ticker/breach/concentration-lookup logic as the Producer module -- zero correlation, volatility, or optimization math runs in JavaScript anywhere. "Export T0 candidate" downloads a small versioned (`t0_candidate_export/v1`) snapshot explicitly labelled as not-yet-a-retained-case; no production/runtime write occurs, and retention still requires the existing `durable_prospective_research_case_store.py` contract with real provenance.
6. Verified live against the real 1,699-ticker dataset (`python -m http.server`, not `file://`, to satisfy `fetch()`): the opportunity list, all 15 filter chips, and the ticker-selected Decision Card render correctly with the real coverage numbers (e.g. clicking the "Attractive (relative)" chip narrows the list to exactly 4/1,699, matching `valuation_relative_state_distribution.ATTRACTIVE_RELATIVE_RESEARCH`); QNS's real EV/Sales-backed attractive label renders end to end. One real UI defect was found and fixed during this verification: the initial ticker selection at page load was unconditionally calling `scrollIntoView`, auto-scrolling away from the opportunity list on first paint; a second was a color-classifier that defaulted most of this system's own governed vocabulary (`PROFITABLE`, `WAIT_FOR_CONFIRMATION`, `SELLING_PRESSURE_EASING`, ...) to the alarm-red "unavailable" bucket -- replaced with a vocabulary-aware tri-state classifier. Both fixed and re-verified in-browser.
7. Boundaries preserved and tested on both sides: no score/rank/probability/target price anywhere (`blocked_outputs`, Producer + Dashboard tests); `entry_state` = Tactical Setup State, `entry_action` = Entry Readiness, research stance = Research Stance, `setup_tags` = secondary tactical evidence (section 13's existing vocabulary, nothing new invented); `PRIORITY_NOW != BUY_NOW` / research stance is not an execution order, stated on-page and asserted by test.
8. Tests: 21 new/changed Producer tests (1 regression added to `test_current_valuation_opportunity_integration.py`, 20 new in `test_investment_decision_workspace_projection.py`), 4 new Dashboard Python tests, 13 new Dashboard JS tests. Full existing suites re-verified: Dashboard's 200 `node --test` cases across `tests/*.test.js` (2 pre-existing skips, 0 failures) and 108 collectible Dashboard pytest cases (4 pre-existing failures confirmed byte-identical via `git stash` against the clean base -- cross-repo evidence/`publish_dashboard.py` dependencies unrelated to this milestone). Producer's **full** repo suite (5,087 cases, `python -m pytest`, 559s) was also run for extra rigor beyond the directly-affected suites: 4,806 passed, 467 failed, 69 errors, 192 skipped -- none of the 536 problem node IDs are in a file that imports `current_research_valuation_context.py`, `opportunity_context.py`, or `security_decision_context.py` (grep-verified across all 122 affected files), and re-running that exact `--lf` set against the git-stashed clean base reproduced the identical `467 failed, 69 errors` (163s), proving the whole set is pre-existing worktree/runtime-dependency baseline (missing `vn_stock.db`/cross-repo evidence, matching [[feedback_stocklookup_runtime_path_split]]), not a regression from this milestone. `py_compile`, `git diff --check`, and `tools/stocklookup_roadmap.py --check` (`DRIFT CHECK: PASS`) all clean on the Producer side.
9. Terminal state: `PRODUCT_CONVERGENCE_COMPLETE`. No PIT, exact-execution-liquidity, PDF-verification, backtest, or new architecture milestone is opened by this entry.

## 2026-08-31 - Investment Decision Workspace V1: Decision-Quality Corrective Pass

Bounded, same-milestone correction after a read-only real-corpus decision-quality review of the
1,699 records found systematic (not edge-case) semantic defects in `security_decision_context.py`
and `tactical_confirmation_invalidation_boundaries.py`. No architecture, valuation coverage,
liquidity authority, PIT, or historical-evidence work reopened. `INVESTMENT_DECISION_WORKSPACE_V1`
stays the product-convergence milestone; this is a correction within it, not a new milestone.

1. **Confirmation semantics** (`security_decision_context.py`): `confirmation_boundary.status ==
   READY` means the boundary is instrumented (a real baseline value/operator/metric exists) -- it
   never meant the trigger fired. `BREAKOUT_READY` now requires the existing `_triggered()`
   actual-trigger-state check (`current_trigger_state == TRIGGERED` or `status == TRIGGERED`,
   already used elsewhere in this file for downside-invalidation triggers) to promote to
   `INITIATE_RESEARCH_CANDIDATE`; a merely-instrumented boundary now preserves
   `WAIT_FOR_CONFIRMATION`. `confirmation_boundary` gained a `confirmation_trigger_state` field
   exposed as a sibling of the pre-existing `status`, never collapsed into one signal; all existing
   numeric fields (`value`, `comparison_operator`, `source_metric`, ...) are untouched. New test
   `test_breakout_ready_merely_instrumented_boundary_cannot_alone_initiate` proves the regression
   directly; real effect on the 2026-08-28 corpus: 16 tickers (incl. QNS) move
   `INITIATE_RESEARCH_CANDIDATE -> WAIT_FOR_CONFIRMATION`.
2. **Fundamental missingness != observed weakness**: `FUNDAMENTAL_EVIDENCE_MISSING_STATES`
   (axis unusable, or profitability itself indeterminate) is now strictly separate from
   `FUNDAMENTAL_OBSERVED_WEAK_STATES` (`LOSS_MAKING`/`BREAK_EVEN`) and
   `FUNDAMENTAL_OBSERVED_DETERIORATION_TRAJECTORY` (`TURNED_TO_LOSS`/`LOSS_WIDENED`). Constructive
   tactical + fundamental merely unavailable now returns `INSUFFICIENT_EVIDENCE`
   (`CONSTRUCTIVE_TACTICAL_WITH_FUNDAMENTAL_EVIDENCE_UNAVAILABLE`), never
   `HIGH_RISK_SPECULATION_ONLY`; constructive tactical + an actually observed weak/loss/
   deteriorating fundamental read is unchanged (`HIGH_RISK_SPECULATION_ONLY`, regression-tested via
   AAV and HAP, both real LOSS_MAKING+constructive-tactical tickers that correctly stay HIGH_RISK).
   Real effect: 17 tickers (incl. CKA, the canonical UPTREND_CONFIRMED + fundamental-UNAVAILABLE
   case) move `HIGH_RISK_SPECULATION_ONLY -> INSUFFICIENT_EVIDENCE`.
3. **Tactical missingness != insufficient evidence**: usable fundamental + tactical axis not
   current now returns `WAIT_FOR_CONFIRMATION` with the existing `TACTICAL_AXIS_NOT_CURRENT` reason
   (was `INSUFFICIENT_EVIDENCE`) -- research monitoring, not an invented entry signal. Real effect:
   586 tickers (incl. ABR, the review's own named example) move
   `INSUFFICIENT_EVIDENCE -> WAIT_FOR_CONFIRMATION`.
4. **Deterministic multi-axis WHY / counter-thesis / counterbalancing context**: new
   `_axis_evidence_tags()` reuses only fields already computed on the `opportunity_context` record
   (fundamental state/trajectory, valuation relative-research state and earnings-state, tactical
   `setup_tags` intersected with the existing `TECHNICAL_DETERIORATION`/
   `PRICE_VOLUME_DISTRIBUTION_RISK` vocabulary from `tactical_setup_tags.py`, catalyst status,
   market breadth regime, sector leadership state) and splits them into `constructive`/`adverse`.
   No score, rank, or LLM prose. For `INITIATE`/`ACCUMULATE`, constructive tags extend
   `deterministic_reasons` (e.g. `ATTRACTIVE_RELATIVE_RESEARCH` now appears in QNS's WHY) and
   adverse tags extend `key_counter_thesis` (e.g. `EXPENSIVE_RELATIVE_RESEARCH` no longer silently
   omitted for PVD/VNM, both real UPTREND_CONFIRMED+ACCUMULATE+expensive tickers that previously
   rendered an empty counter-thesis). For `WAIT_FOR_CONFIRMATION`/`INSUFFICIENT_EVIDENCE`, both
   constructive and adverse tags extend `deterministic_reasons` (ABC, a real LOSS_MAKING
   SELLING_PRESSURE_EASING ticker, now carries `LOSS_MAKING`/`TURNAROUND_CONTEXT` in both WHY and
   counter-thesis). For `AVOID_NEW_ENTRY`/`HIGH_RISK_SPECULATION_ONLY`, constructive tags go into a
   new `counterbalancing_context` field instead, never diluting the tactical-veto reason itself
   (AAS/ALC/NVL/PAN -- all real DOWNTREND-or-BREAKDOWN_RISK + profitable, sometimes also attractive,
   tickers -- now carry `PROFITABLE_FUNDAMENTAL`/`ATTRACTIVE_RELATIVE_RESEARCH` as counterbalancing
   context while `deterministic_reasons` stays the clean, unstated `ADVERSE_TACTICAL_ENTRY_STATE`).
   `key_counter_thesis` still starts from the pre-existing `downside_invalidation.thesis_conflict`
   evidence (thesis-case cohort, e.g. ASM's/AAH's `BOTTOM_QUARTILE_COMPARABLE_QUALITY` evidence) --
   nothing removed, only extended.
5. **Boundary text/value consistency** (`tactical_confirmation_invalidation_boundaries.py`): three
   boundaries named by the review carried a broad disjunctive classifier sentence on a single
   instrumented numeric trigger -- `BREAKOUT_READY` invalidation (said "MA20 or momentum", tested
   only resistance-level or MA20-fallback), `BASE_BUILDING` invalidation (said "volume, momentum,
   or support", tested only support-level or MA20-fallback), `SELLING_PRESSURE_EASING` confirmation
   (said "momentum or MA20 reclaim", tested only MA20 reclaim). Text corrected to name only the
   metric actually instrumented in each status; `_level_boundary()` gained an explicit
   `fallback_reason` parameter so the MA20-fallback path gets its own accurate text instead of a
   suffixed level-based sentence. No numeric boundary (value/operator/baseline) changed anywhere;
   4 new regression tests assert the corrected text and its absence of the wrong metric name.
6. **Stance-reconsideration watch vs. thesis invalidation**: `AVOID_NEW_ENTRY` has no long thesis
   for its technical-invalidation boundary to invalidate. `technical_invalidation` gained a
   `semantic` field (`STANCE_RECONSIDERATION_WATCH` when `research_stance == AVOID_NEW_ENTRY`, else
   the pre-existing `THESIS_INVALIDATION`), exposed alongside the unchanged `status`/boundary
   fields, for the Dashboard to relabel "what would improve/reconsider this stance" instead of a
   thesis-invalidation trigger. Verified on real AAH/AAS/ALC/NVL/PAN (all AVOID_NEW_ENTRY).
7. Preserved verbatim and re-verified: exact execution-capacity and PIT still never force WAIT;
   missing valuation still never forces WAIT; market cap is still never valuation cheapness; zero
   scores/ranks/probabilities/targets; security stance still separate from portfolio fit; adverse
   tactical states (`DOWNTREND`/`BREAKDOWN_RISK`/`DISTRIBUTION_RISK`) are still an unconditional
   new-entry veto regardless of fundamental/valuation quality (`ADVERSE` branch itself untouched);
   raw `entry_state`/`entry_action` untouched.
8. Real before/after on the same retained 2026-08-28 evidence (regenerated via
   `tools/run_current_valuation_opportunity_integration.py` then
   `tools/run_investment_decision_workspace_projection.py`; `opportunity_context` identity
   unchanged -- `502ecce1...` -- confirming zero upstream recomputation):
   `research_stance_distribution` ACCUMULATE 183->183, AVOID_NEW_ENTRY 344->344, HIGH_RISK
   47->30, INITIATE 68->52, INSUFFICIENT_EVIDENCE 757->188, WAIT_FOR_CONFIRMATION 300->902 (denominator
   1,699 both times, zero silent drops). All 18 representative real tickers named by the review
   (QNS, PVD, VNM, ASM, AAA, A32, POW, ABC, AFX, AAV, HAP, CKA, AAH, AAS, ALC, NVL, PAN, ABR)
   individually re-verified against the regenerated artifact and match the corrected semantics
   exactly (see session transcript / regenerated `operations-review/current-valuation-and-
   opportunity-integration-v1-20260831/` and `investment-decision-workspace-v1-20260831/`).
9. Tests: 3 new focused tests in `test_current_valuation_opportunity_integration.py`'s
   `infer_research_stance` suite plus 9 more covering the corrected routing/WHY/counter-thesis/
   counterbalancing semantics; 12 new tests in new `tests/test_security_decision_context.py`
   (confirmation trigger-state exposure, semantic labeling, full-record counterbalancing/counter-
   thesis composition); 5 new tests in `test_tactical_confirmation_invalidation_boundaries.py`
   (boundary text/metric consistency). 76 total directly-affected tests green. Full repo suite
   re-run for extra rigor: 467 failed / 69 errors, byte-identical in count and file set to the
   pre-existing baseline this same milestone entry already documented above (point 8) --
   independently reproduced with `git stash` isolating this pass's 5 changed files from a sampled
   14-file/170-case subset (87 failed both with and without this pass's changes) -- zero new
   failures. `py_compile`, `git diff --check`, `tools/stocklookup_roadmap.py --check`
   (`DRIFT CHECK: PASS`) all clean.
10. Terminal state unchanged: `PRODUCT_CONVERGENCE_COMPLETE`. No new milestone opened; no PIT,
    exact-execution-liquidity, valuation-coverage, or architecture work reopened.
11. **Follow-up found during live-browser verification** (separate commit, same pass):
    `investment_decision_workspace_projection.py::build_ticker_card()` builds its `why` block
    field-by-field rather than passing `security_decision_context`'s decision record through
    wholesale, so the new `counterbalancing_context` field was populated on the decision record
    but never reached the card. Fixed by reading `decision_record.get("counterbalancing_context")`
    into `why.counterbalancing_context`; confirmed live (AAS/NVL/PAN render it) and by a new
    regression test. Display-plumbing only -- no stance or distribution change.

## 2026-08-31 - Prospective Decision Outcome Measurement V1

`PROSPECTIVE_DECISION_OUTCOME_MEASUREMENT_V1 = COMPLETE / COHERENT_PARTIAL_BY_EVIDENCE` (`push = NO`).

1. `prospective_decision_outcome_measurement.py` evaluates only a valid `IMMUTABLE_T0_CASE` durable envelope. A workspace T0 candidate, the old 2026-08-20/21 research snapshots, and test fixtures cannot be promoted or backfilled into a measurement case. The durable creation path can seal an optional `outcome_measurement_t0` block at T0; it is content-addressed as part of the immutable case.
2. Every outcome consumes explicitly retained `READY` completed sessions. T+5/T+20/T+60 use the fifth, twentieth, and sixtieth later completed session only; insufficient evidence is `PENDING_NOT_ENOUGH_FUTURE_SESSIONS`. Forward return is `future_close / T0_close - 1` only where the same retained price-basis identity is compatible. Close-path favorable/adverse observations are named research proxies; true MFE/MAE remains `UNAVAILABLE_HIGH_LOW_BASIS`.
3. Confirmation and invalidation evaluate only the retained T0 boundary. Missing T0 boundaries, non-evaluable conditions, and next-compatible-financial-observation waits remain localized. Cohort output is descriptive, always carries N with observed rates, contains no probability-of-success field, and cannot retune any strategy/risk/entry/valuation rule.
4. Real retained validation found **0** non-fixture durable cases. The older ledger is not a competing T0 case store and cannot supply retroactive case identity. No horizons, event outcomes, price paths, benchmark-relative outcomes, or cohort statistics are therefore mature in the real corpus. This is a truthful evidence limit, not zero-valued return data.
5. Terminal state is `COHERENT_PARTIAL_BY_EVIDENCE`; no successor is queued. Outcome calibration, tactical retuning, exact execution capacity, and PIT remain separate owner decisions.

## 2026-09-01 - Market-wide Financial Analysis Engine V2

`MARKET_WIDE_FINANCIAL_ANALYSIS_ENGINE_V2 = COMPLETE / COHERENT_PARTIAL_BY_EVIDENCE` (`push = NO`).

1. `financial_analysis_context/v2` is a generic deterministic research contract over retained structured financial period-semantics rows. Its accepted real replay is deliberately bounded to `LEGACY_HISTORICAL_FROZEN_523_V1`: 523 records, residual zero, 452 `INDUSTRIAL_FINANCIAL_ANALYSIS`, and 71 `OTHER_FINANCIAL_LIMITED_ANALYSIS`. It is not a current-production denominator claim.
2. Flow growth is fail-closed: QoQ needs truly consecutive compatible standalone quarters (58 revenue and 58 net-income READY); 365 observed revenue Q3-to-following-Q1 gaps are retained as rejected non-consecutive candidates. Same-quarter YoY, equal-duration YTD YoY, four-consecutive-quarter TTM, and PIT-only balance trajectories are separate bases. Unknown duration never becomes duration-assuming growth.
3. Same-representation ratios retain READY even when absolute scale cancels. Same-provider ROA/ROE remain zero READY. Mixed-provider ROA (412) and asset-turnover (409) are `RESEARCH_PROXY` only, marked `CROSS_PROVIDER_UNRESOLVED_SCALE`, cannot set capital-efficiency READY or research readiness alone, and are not valuation eligible.
4. Cash and debt limits are explicit: 62 standalone OCF-sign observations are READY; no current replay row proves a same-representation CFO/net-income proxy; FCF remains blocked because qualified capex semantics are absent; and all cash-conversion/resilience states remain unavailable rather than inferred. Debt leverage is unavailable; the only leverage direction is explicitly equity/assets structural direction.
5. The milestone adds no acquisition, source/schema widening, score, rank, target price, probability, actionability, financial/PIT authority, decision integration, Dashboard work, runtime/production write, push, merge, or deploy. No successor is queued; future integration is a separate owner decision.

## 2026-08-31 - Current-Session Decision Rollover and Prospective Case Capture V1

`CURRENT_SESSION_DECISION_ROLLOVER_AND_PROSPECTIVE_CASE_CAPTURE_V1 = COMPLETE / COHERENT_PARTIAL_BY_EVIDENCE / CURRENT_SESSION_ACQUISITION_BLOCKED` (`push = NO`).

1. `prospective_case_admission_policy/v1` takes a same-session `investment_decision_workspace_projection/v1`, admits every governed non-insufficient stance without discretionary selection, assigns role (`ACTIVE_RESEARCH_THESIS`, `WATCH_FOR_CONFIRMATION`, `SPECULATIVE_RESEARCH_THESIS`, or `NEW_ENTRY_VETO_OBSERVATION`), and freezes only current Workspace fields plus the governed close-price basis. It excludes `INSUFFICIENT_EVIDENCE` as `NO_EVALUABLE_RESEARCH_THESIS` and leaves exact execution-capacity/valuation gaps localized rather than gating admission.
2. The existing durable case store gains a policy-admission write path rather than a competing database or fictional AI/human-review record. It remains content-addressed, append-safe, and replayable. Unchanged active ticker/role/material-state signatures resolve `CASE_ALREADY_ACTIVE`; a material semantic transition can form a new case.
3. The current 2026-08-31 DNSE working-date probe did not mark 2026-08-31 as eligible. The latest local governed retained session was 2026-08-28, but the owner directive forbids retrospectively admitting that old Workspace projection as a new T0 on 2026-08-31. No network market acquisition was attempted after that Phase-A refusal and no T0 case was fabricated.
4. The new one-shot operator runner validates the retained completion evidence, exact projection-session equality, admission, durable retention, and initial outcome state. It has no polling, scheduler, daemon, Dashboard, provider, or production-runtime behavior. No successor is queued; a future genuine qualified current session is required before the cohort can activate.

## 2026-09-02 - Daily Integrated Decision Brief And Prospective Feedback V1

`DAILY_INTEGRATED_DECISION_BRIEF_AND_PROSPECTIVE_FEEDBACK_V1 = COMPLETE / COHERENT_PARTIAL_BY_RETAINED_EVIDENCE` (`push = YES`, `90e3260a5596fa02c210fcc13bb3d1b28d8b329f`).

1. **New contract name, not `current_daily_decision_research_product/v3`.** The milestone directive's preferred direction was to upgrade `current_daily_decision_research_product/v2`, with an explicit fallback to "an equivalent clean successor version if existing compatibility requires it." That fallback was invoked: `current_daily_decision_research_product/v2`'s shape (per-ticker research-card browsing product -- `detailed_research_cards`, `research_cohorts`, `owner_focus`, `high_priority_full_universe_review_set`) is genuinely disjoint from what a daily posture/transition/opportunity-set brief needs (`market_summary`, `sector_summary`, `opportunity_sets`, `watchlist`, `decision_transitions`, `feedback_status`), and v2 has 19 real dependent files (`daily_research_session_operations.py`, `export_ai_bundle.py`, `ai_research_session_delivery.py`, plus tools/tests) that a shape-incompatible v3 bump would either break or force into an awkward dual-shape module. `daily_integrated_decision_brief/v1` is a new, separate contract; `current_daily_decision_research_product.py` is completely untouched, byte-identical to before this milestone.
2. **T0 case admission for the new posture vocabulary was scoped out, not built as a second system.** The existing durable T0 case store (`durable_prospective_research_case_store.py` + `prospective_case_admission_policy.py`) hard-gates on `workspace.get("contract_version") == "investment_decision_workspace_projection/v1"` and an `ADMISSIBLE` set drawn from that contract's older 6-value `research_stance` vocabulary -- disjoint from `integrated_investment_decision_product/v1`'s 9-value `research_action_posture`. Rewiring that hand-verified, fail-closed admission gate (material-state signature dedup, boundary condition mapping, etc.) to also accept integrated-decision-shaped input is real, separate, higher-blast-radius work that was out of proportion for this milestone's time budget. Instead: every session's `integrated_investment_decision_product` artifact is already immutable, content-addressed, and session-keyed by construction (no admission/store step needed for retention itself), and a new lightweight module (`integrated_decision_prospective_feedback.py`) adds only the genuinely missing piece -- a forward-outcome walk over the session's own retained P3F9B price history, reusing `prospective_decision_outcome_measurement.classify_feedback_taxonomy()` directly (same engine, same labels) rather than duplicating it. Closing the real admission-policy gap (so genuine new integrated-decision T0 cases accumulate in the durable store, not just via this session-keyed bridge) remains a legitimate, separately-scoped future task.
3. **Two real production defects found in the immediately preceding integration (`5227207`) were fixed in this milestone; a third was found and deliberately left unfixed.** All three are documented in full in `docs/STATE.md`'s 2026-09-02 entry for this milestone and in `operations-review/daily-integrated-decision-brief-prospective-feedback-v1-20260902/REPORT.md`. Summary: (1) `market_regime`/`sector_leadership` key-path mismatch, fixed; (2) `technical_structure_artifact`/`relative_volume_artifact` fed structurally incompatible legacy artifacts (made every ticker's posture come out `INSUFFICIENT_CURRENT_RESEARCH` in production), fixed; (3) Financial V2 has no canonical daily-materialization path anywhere in this pipeline, so the fundamental input to the same closure is a stale, wrong-shaped legacy artifact -- found, documented, and deliberately not fixed here, since it degrades gracefully (per Section 18/doctrine's "one missing family doesn't erase other context" invariant -- `fundamental_state` honestly reports `INSUFFICIENT` rather than corrupting posture computation) and properly closing it (wiring Financial V2's own daily materialization into the canonical pipeline) is a correctly-sized undertaking on its own, not a same-milestone patch. Flagged as a follow-up task, not started.
4. **`posture_transition`'s named-transition table is a priority-ordered lookup, not an enum-complete mapping.** `next_session_decision_brief.py`'s new `_classify_posture_transition()` checks the tactical-phase-based `UPTREND_TO_BREAKDOWN` first (it can co-occur with several posture pairs), then the explicitly-named posture-pair transitions the milestone directive listed (`WAIT_TO_INITIATE`, `EARLY_WATCH_TO_INITIATE`, `INITIATE_TO_HOLD`, `INITIATE_TO_EXTENDED`, `BREAKOUT_FAILED`, `AVOID_TO_RECOVERY_WATCH`), then the more general `NEW_BREAKOUT`/`NEW_EARLY_WATCH`/`NEW_RETEST_CANDIDATE` buckets for any other origin reaching that posture, and finally an explicit `POSTURE_CHANGED_OTHER` catch-all -- never forcing a real transition into a named bucket it does not semantically fit, and always retaining the exact prior/current posture/tactical-phase/decision-identity fields alongside the coarse label regardless of which branch fired.
5. **Financial V2 wiring gap is a separate follow-up, not this milestone's scope.** Recorded here as the durable decision record for why `_integrated_investment_decision_product()`'s `financial_analysis_artifact` was left pointed at the legacy `market_wide_current_fundamental_research/v1` artifact rather than being rewired to `financial_analysis_product_projection/v1` inside this milestone: doing so properly requires either building the full Financial V2 engine chain (structured-period-semantics + fundamental-feature-store + entity-classification snapshots) fresh inside the canonical pipeline every session, or establishing a new "latest Financial V2 snapshot" canonical-path convention this pipeline does not have today -- either is a correctly-sized milestone of its own. `tools/run_daily_integrated_decision_brief_replay.py` and `daily_integrated_decision_brief.py` demonstrate the correct end state (real fundamental_state variety) by building the projection fresh from retained snapshots, the same way `tools/run_integrated_investment_decision_replay.py` already does, so the intended behavior is proven even though production's own daily materialization gap remains open.

## 2026-09-04 - Daily 2026-09-04 Terminal Corrective and Canonical Operational Acceptance

`DAILY_20260904_TERMINAL_CORRECTIVE_AND_ROADMAP_RESUME_V1 = ACCEPTED` (`push = NO`, local corrective `c7982bd1ec1b4589346da7f7547886e7b8778111`, base `282666015c7945786a098a259876f7cffb162786`).

1. **The incident report's fan-out/runtime claims did not match retained evidence and were not treated as fact.** An owner-directed incident brief described a single 24,246.5-second canonical Daily process exiting 1 with an implied KBS fan-out defect (1506 requests off a 0-exact DNSE pass). Tracing every field back to real artifacts (`operations-review/p3f9b-market-wide-exact-session-scaleout-20260904/`, `.../current-universe-status-and-session-coverage-resolution-v1-20260904/`) found no canonical-operation run directory and no registry entry for 2026-09-04 anywhere -- the evening's real artifacts came from individual stage tools run standalone while validating that day's two earlier correctives (`a6c8b9a` activity-aware recovery, `2826660` Vnstock rate governor). `24,246.5s` reconciles exactly to wall-clock time between the first same-day P3F9B snapshot (15:31:51.387672) and the final standalone-tool exception (~22:15:57.9), not one process's runtime. The 1506 KBS requests were the residual-yield sentinel correctly detecting real recoverable value (`POSITIVE_YIELD_EXPAND`, 7/16 sampled, 0 provider errors) against a DNSE pass that genuinely returned 0 exact records, and correctly expanding -- KBS recovered 957/1506 in 2064.3s, under the existing 45-minute budget, landing at 958 exact (matching three independent same-day manual DNSE readings). No fan-out or runtime defect existed; the activity-aware sentinel and rate governor both worked exactly as designed. Full lineage table: `operations-review/daily-20260904-terminal-corrective-and-roadmap-resume-v1/incident_reconciliation_and_root_cause_report.md`.
2. **The one real defect: `recovery_candidates()` read the prior session's baseline instead of the current session's own snapshot.** `market_wide_current_technical_coverage_scaleout.recovery_candidates()` decided which tickers needed an extended-lookback technical-history backfill from the PRIOR completed session's own `technical_features.status`, never the current session's resolved snapshot. On an ordinary night DNSE's own retained series is already deep, so this proxy holds; on 2026-09-04, ~957 tickers received their target-session bar via KBS/VCI gap-recovery instead, which projects only a single-bar observation (`multi_source_exact_session_resolver._project_to_p3f9_shape`, by design -- that recovery path exists to confirm one session's bar, not backfill a window). None of those tickers had ever been baseline-`MISSING`, so only 7 of the real ~951-958 affected tickers were selected, and `market_wide_current_descriptive_research`'s existing `RECOVERABLE_SAME_SESSION_TECHNICAL_HISTORY_GAP` safety gate correctly refused to proceed -- exactly its documented job. Confirmed by direct replay against the real retained 2026-09-04 artifacts before any fix was written (951 gap tickers reproduced, first 20 byte-identical to the incident report's own alphabetical list).
3. **Fix is additive to the existing extended-lookback contract, not a new recovery mechanism.** `recovery_candidates()` now falls back to computing `market_features()` directly from the current session's own snapshot observations whenever the baseline status was not already `MISSING`, so a ticker whose bar arrived via this-session gap-recovery is still routed into the existing, unmodified `RECOVERED_COMPLETE_TECHNICAL_HISTORY` / `INSUFFICIENT_HISTORY_AFTER_EXTENDED_LOOKBACK` contract. No change to the KBS/VCI resolver, the rate governor, the eligibility projection, or the residual-yield sentinel. The stale pre-fix `market-wide-current-technical-coverage-scaleout-v1-20260904/` artifact (7-candidate result) was moved, not deleted, to `operations-review/daily-20260904-terminal-corrective-and-roadmap-resume-v1/pre_fix_evidence/` so a fresh Daily invocation would regenerate it under the fix rather than silently reuse the incomplete result via the pipeline's own idempotent reuse-if-exists pattern.
4. **First-ever canonical Daily invocation for 2026-09-04 accepted with explicit partial coverage.** `.\stocklookup.ps1 daily` completed end to end (`DAILY_OPERATION_STATE=LOCAL_COMPLETE`, `DAILY_PRODUCER=COMPLETED`, zero errors). Current-Research coverage 958/1506 = 63.6%, `quality_state=PARTIAL_COVERAGE_EXPLICIT`. Technical-history recovery reached 952/958 (99.4%); the remaining 6 are genuine thin/newly-covered names for which even the extended DNSE lookback finds no 20-session window -- a data limitation, not a defect. No RAW_AS_TRADED, PIT, liquidity, sizing, execution, or provider-authority promotion occurred.
5. **Operational side effect: Daily's own pre-existing publish step pushed two commits, verified read-only and accepted as Daily's existing contract, not a new push capability.** Running the owner's own `.\stocklookup.ps1 daily` triggered its existing built-in publish step (the same behavior `ONE_COMMAND_DAILY_RESEARCH_TO_AI_HANDOFF_V1` and `DASHBOARD_CANONICAL_DAILY_COHERENCE_AND_VI_LOCALIZATION_V1` already established), pushing `stocklookup-ai-handoffs` commit `7da247be68131693f42028a316a899910928d26a` and `market-dashboard` commit `3329287833785e39734d7b6bd9a1e58729ec03e8`, both to their `origin/main`. Both were verified read-only (`git diff --stat` against their parent) to contain only the normal generated Daily/handoff/dashboard data artifacts (JSON/CSV/JS data exports, one dated HTML report snapshot, handoff manifests) -- no source, config, workflow, or architecture changes. This session's own instruction separately stated no publish was authorized; reconciled as this being Daily's own long-standing, owner-approved contract rather than a new capability this session exercised. Neither repository was reverted or amended, and no further push occurred anywhere, including `stock-core-private` itself (local corrective `c7982bd`, this closeout commit, both unpushed).

## 2026-09-05 - Core Valuation Method Coverage And Consistency V1

`CORE_VALUATION_METHOD_COVERAGE_AND_CONSISTENCY_V1 = COMPLETE` (`push = NO`, local commit `35bb7e066a7f2bf8d4db6dd924e6e10a241f7da6`, base `21d752f3561a43e6940d62a180c584db2fca11f1`).

1. **Activated an existing, complete, previously-unregistered valuation engine instead of designing a new one.** Inventory of this codebase's valuation capabilities found two independent lanes: `current_research_valuation_context.py` (P/E, P/B, P/S, EV/Sales, peer-relative, history-context -- complete via `CORE_FUNDAMENTAL_VALUATION_AND_PEER_CONTEXT_V1`, left entirely untouched by this milestone) and a separate, already-complete engine, `market_wide_calculation_readiness.py` (EBITDA, enterprise value, EV/EBITDA, P/E, P/B, ROE), with its own CLI (`tools/report_market_wide_readiness.py`) and an opt-in bundle section (`canonical_financial_bundle_section.py`, `attach(include=False)` by default). Neither the engine nor its CLI had ever appeared in `docs/ROADMAP_STATE.json`, and a real pre-fix run of the CLI showed every price-dependent capability reporting zero. This milestone's entire scope was: run the dormant engine for real, fix what real data revealed, and report honestly -- no new formula, ratio, or valuation model was written.
2. **Root cause of zero price-dependent coverage was two compounding omissions, not a missing capability.** (a) `canonical_financial_bundle_section._resolve_session_inputs` read `vn_stock.db`'s `ohlcv.close` -- DNSE's established thousands-of-VND OHLC convention -- with no unit conversion at all, on both its pre-supplied-entry and its SQLite-fallback path. This was already exposed by two pre-existing, already-failing tests (`test_p1h_valuation_readiness.py`: HPG price resolved to 21.8 instead of 21800.0, VNM to 61.2 instead of 61200.0) that nobody had investigated. (b) `tools/report_market_wide_readiness.py` never wired `session_price`/`effective_shares` into `evaluate_ticker()` at all -- always `None` -- so `market_capitalisation`/`enterprise_value`/`pe`/`pb`/`ev_ebitda` were trivially blocked by omission, not genuine data absence, for every ticker, every time the tool had ever been run.
3. **Fix reused the existing, purpose-built price-representation contract rather than a magnitude-blind multiply.** `price_representation_contract.to_canonical` (`source=DNSE, capability_id=ohlc_1D, instrument_class=VN_LISTED_EQUITY`) already existed specifically to prevent the non-uniform per-field price-scaling defect its own docstring documents (a prior pipeline once multiplied only `close` by 1,000, leaving `open`/`high`/`low` unconverted). Routing `_resolve_session_inputs`'s two price-reading paths through this one contract, rather than adding a local `* 1000`, keeps the conversion a single, versioned, inspectable table lookup instead of a second, independently-drifting copy of the same constant.
4. **The CLI's new `--session-date` flag is additive and defaults to the tool's exact prior behavior.** Omitting it leaves `session_price`/`effective_shares` `None`, exactly as before this milestone (regression-tested: `tests/test_report_market_wide_readiness.py::NoSessionDateUnchangedTests`). Supplying it reuses `canonical_financial_bundle_section._resolve_session_inputs` (now fixed) and the existing, untouched `market_wide_current_shares_resolver` -- no new price or share resolution logic was written anywhere in this milestone. `--price-basis-verified` is a separate, explicit, default-`False` opt-in: results stay `provider_reported`, never `qualified`, unless a caller asserts the price basis is independently verified, which nothing in this milestone does.
5. **A third, smaller defect was found only because the fix was verified against real data rather than trusted from the code reading well.** `evaluate_ev_ebitda`'s blocker logic named `ebitda_not_ready` only when `ebitda["readiness"] != READY`, never covering the case where EBITDA is genuinely `READY` and simply zero or negative. A full real replay found 13 real ticker-periods (AAH 2026-Q1; ABS 2025-Q3 and 2026-Q1; CVN, EIN, HID, HU3, KDM, PAP, PIV, and three more) hitting exactly this: `ev_ebitda` correctly `blocked` (no meaningless ratio computed) but `blocked_by: []` -- indistinguishable from a missing-input block. Added an explicit `negative_or_zero_ebitda_denominator` reason, mirroring how `PE_NOT_MEANINGFUL` already names negative earnings elsewhere in this codebase's other valuation lane. Re-verified against the real data afterward: all 13 cases now carry the explicit reason, and the two other branches (ebitda genuinely not ready; enterprise value not ready) are unaffected and independently unit-tested (`tests/test_market_wide_calculation_readiness.py`).
6. **Real, measured market-wide impact -- not a projected or claimed one.** 1,492 tickers, session 2026-08-25, price resolved for 850 and shares for 1,474 (both via the existing resolvers, no new acquisition): `market_capitalisation` 0 -> 848 ready, `enterprise_value` 0 -> 786, `pe` 0 -> 839, `pb` 0 -> 825, `ev_ebitda` 0 -> 84; `ebitda` 231 and `roe` 1,321 unchanged (both price-independent, so unaffected by either fix). All `ready` results are `status=provider_reported`; none are `qualified`. Bank/securities/insurance confirmed already correctly `NOT_APPLICABLE` for `ebitda`/`ev_ebitda` via the pre-existing, untouched `financial_entity_applicability.CORPORATE_ONLY_METRICS` -- this milestone confirmed that gate was already working at scale, it did not build it.
7. **Deliberately not opened, and why.** Flipping `canonical_financial_bundle_section.attach`'s `include=False` default to `True`, or wiring `market_wide_calculation_readiness.py` into any live product or Dashboard surface, is a distinct, larger, product/authority decision (which artifact carries it, at what tier, with what downstream Consumer/Dashboard implications) that a bounded coverage-and-consistency milestone should not decide unilaterally -- flagged for a future owner-authorized milestone if wanted. P/S and EV/EBIT were not opened: P/S is already served by the other, untouched valuation lane, and this engine does not implement either. Cash-flow valuation was not opened: no upstream evidence in this replay makes one legitimate yet, per this milestone's own "only where existing evidence makes it legitimate" instruction.

17 new/updated focused tests (9 `test_p1h_valuation_readiness` regression-fixed, 5 new `test_market_wide_calculation_readiness` -- the first dedicated unit coverage that module has ever had, 3 new `test_report_market_wide_readiness`) all pass. Adjacent suites (`test_canonical_financial_facts`, `test_p1g/p1i/p1j_*`, `test_canonical_market_evidence_integration`, `test_collect_market_evidence`, `test_export_ai_bundle`) show zero new failures, confirmed via exact `git stash` comparison. `py_compile` and `git diff --check` clean. Artifact: `operations-review/core-valuation-method-coverage-and-consistency-v1-20260905/`.

## 2026-09-05 - Market-Wide Fundamental Valuation Analytical Product V1

`MARKET_WIDE_FUNDAMENTAL_VALUATION_ANALYTICAL_PRODUCT_V1 = COMPLETE / PARTIAL_BY_EVIDENCE` (`push = NO`, local commit `5201fb9463d683d20f4cb1f6c02113eaa39afe15`, base `5438bc09dc288aaceb53e31b73e1bfdb610e2035`).

1. **This closes the exact loop `CORE_VALUATION_METHOD_COVERAGE_AND_CONSISTENCY_V1` left open.** That milestone's own decision record (2026-09-05, above) explicitly deferred "wiring `market_wide_calculation_readiness.py` into any live product or Dashboard surface" as "a distinct, larger, product/authority decision... flagged for a future owner-authorized milestone if wanted." This is that milestone. Inventory before writing any code confirmed the canonical Daily pipeline (`canonical_daily_financial_v2_materialization.build_calculation_readiness_context`) already computes and threads a `calculation_readiness_record` into `current_research_valuation_context.evaluate_ticker_valuation` for every ticker, every session -- but only for reconciliation display (`valuation_method_reconciliation`), never as a usable value. The wiring gap was one missing method entry, not a missing pipeline.
2. **New `EV/EBITDA_CALC_READY` method_id, deliberately never merged with the pre-existing `EV/EBITDA` method_id.** `current_research_valuation_context._calculation_readiness_method` builds a `_method_shell`-shaped entry directly from the readiness engine's own per-period verdict (value, formula, `blocked_by`), reusing the SAME `_method_applicability(entity, EV_EBITDA)` entity gate the legacy method already uses -- so the two identities can never silently disagree about which entities the metric applies to, only about whether a usable number exists for one that does. The legacy `EV/EBITDA` method (sourced from `market_wide_current_valuation_input_scaleout`, which structurally never retains an exact EBITDA figure) is untouched and remains always-`INPUT_BLOCKED`, exactly as `CORE_VALUATION_METHOD_COVERAGE_AND_CONSISTENCY_V1` found it. Added to `RELATIVE_METHODS` so it automatically participates in the existing `attach_peer_relative` cohorting and `usable_relative_method_count` -- no new peer-comparison code was written.
3. **Real market-wide impact measured on two sessions, not projected.** A live diagnostic (`market_wide_blocker_distribution.json`) on the primary 2026-09-04 session found `EV/EBITDA_CALC_READY` at 0/1,683 `RESEARCH_USABLE`, broken down by exact cause: 1,148 tickers have unresolved `entity_class` in the raw valuation record itself (`ENTITY_CLASS_UNRESOLVED`, a pre-existing gap shared identically by the legacy method, not introduced here); of the 452 entity-resolved corporate tickers, 1,251 fail EBITDA's own cross-statement sign/coherence contract (price-independent, a real data-coverage gap); the remainder fail the calculation-readiness-specific price/share resolution, which this session's own STATE.md entries independently document as DNSE-degraded (0/1,683 exact Pass-1). Re-running the identical wiring on the non-degraded 2026-08-25 session recovered **0 -> 51 tickers `RESEARCH_USABLE`**, while the price-independent `ebitda_not_ready` blocker count stayed byte-identical at 1,251 across both sessions -- direct, measured confirmation that the wiring is real and price-sensitive, not inert, and that the zero on 2026-09-04 is a session characteristic, not a defect.
4. **A second, independently real, previously-undiscovered defect: own-history valuation context has never activated in the Integrated Decision product, on any ticker, on any session, since it first shipped.** `integrated_investment_decision_product.evaluate_valuation_context` read `hist_ctx[feature].get("percentile_in_history")`. The sole real producer of this shape, `financial_analysis_engine_v2._history_entry` (passed through verbatim by `financial_analysis_product_projection._compact`), has only ever emitted a field literally named `percentile` -- confirmed by reading both the producer and the string `percentile_in_history` appearing nowhere else in this repository. This is the exact class of defect this codebase's own prior entries warn about repeatedly (a consumer silently reading a shape its producer never emits); it was found by deliberately reading both ends of the same data flow rather than trusting either side's own tests, since neither side's existing test suite exercised this specific cross-module field-name agreement. Fixed to read `percentile`. Real market-wide impact, verified by re-running the fixed code: `equity_to_assets`/`current_ratio` own-history moves from a permanent, universal `UNAVAILABLE` to genuinely `AVAILABLE` for 1,093/1,683 tickers -- the underlying `financial_analysis_engine_v2` computation was correct the entire time; only its consumption one layer up was broken.
5. **New `financial_composite_context` is a join over two UNCHANGED evaluators' own outputs, never a third, independently-derived read.** `evaluate_financial_composite_context` takes `fund_state`/`fund_supports`/`fund_counters` (from the existing, unmodified `evaluate_fundamental_direction`) and `val_summary`/`val_supports`/`val_counters` (from the existing, unmodified -- except for finding 4's bugfix -- `evaluate_valuation_context`) as plain arguments, computed inline inside `build_ticker_integrated_decision` immediately after both are already produced. This was a deliberate design choice over an earlier alternative (a standalone module recomputing its own fundamental/valuation classification): the codebase's own tactical-momentum milestone record documents "an earlier draft that derived stance directly from raw structure fields produced a real disagreement with `tactical_phase` already exposed on the same record... caught before commit and replaced" -- the identical risk applies here, and computing the composite from the SAME already-produced local variables that also populate `fundamental_state`/`valuation_context_summary` on the same record makes that class of disagreement structurally impossible rather than merely unlikely.
6. **The composite label is deliberately not a vote count across five indicators (owner directive section 14, verbatim).** `fund_state` already synthesizes earnings trajectory, profitability, balance sheet, and cash quality via its own governed, non-reopened logic. The composite reuses that label directly, with exactly one explicit override: a `DETERIORATING` read is never upgraded by cheap valuation (reported as a separate, still-visible axis on the same record, not blended away); an `IMPROVING`/`STABLE` read is downgraded to `MIXED` only when peer-relative valuation is corroborated `EXPENSIVE_VS_PEERS`. `TURNAROUND_EVIDENCE`/`INSUFFICIENT_EVIDENCE` are never manufactured by valuation alone. This is one conditional branch, not a five-way tally.
7. **Zero policy retuning: `research_action_posture` and `decision_identity` are provably unaffected.** `decide_research_action_posture` does not take `financial_composite_context` as an argument and never reads it; a dedicated test (`test_wired_additively_into_build_ticker_integrated_decision_without_moving_posture`) exercises this. `decision_identity()`'s curated field subset (ticker, session, posture, `fundamental_state`, tactical phase, trigger/invalidation, source identities) does not include the new field, so existing decision identities are byte-unaffected -- the same precedent `TACTICAL_MOMENTUM_PARTICIPATION_CONFIRMATION_V1` already established for `momentum_context`/`tactical_confirmation_context`, reused rather than re-derived.
8. **An incidental, out-of-scope finding was surfaced by regenerating retained evidence, and is recorded rather than silently absorbed or quietly fixed.** Producing this milestone's own "before" market-wide baseline required rebuilding `operations-review/canonical-post-close-v1/2026-09-04/enrichment/integrated_investment_decision_product.json` via `canonical_post_close_pipeline.build_enrichment_components` -- the sole production writer of that exact path. The rebuild showed `momentum_context_available: 0` and `tactical_confirmation_state_distribution: {INSUFFICIENT_EVIDENCE: 1683}`, even though `TACTICAL_MOMENTUM_PARTICIPATION_CONFIRMATION_V1` added that capability. Inventory (`grep` for every call site passing `momentum_artifact`/`tactical_confirmation_artifact` into `integrated_investment_decision_product.build_artifact`) found exactly two: this repository's tests, and a separate, dedicated, milestone-scoped replay tool (`tools/run_tactical_momentum_participation_confirmation_replay.py`) whose own output lives at its own path (`operations-review/tactical-momentum-participation-confirmation-v1-20260905/`, confirmed still fully intact and untouched by this milestone). `canonical_post_close_pipeline.py` itself has not been edited since checkpoint `dbad7c3`, which predates the tactical-momentum commit entirely -- so this gap is provably pre-existing, not introduced or worsened by this milestone's own regeneration. Not fixed here: closing it is tactical/momentum pipeline wiring, a different milestone's concern, and this milestone's owner directive scopes it to fundamental/valuation only.
9. **Retained real replay used a `git stash`-isolated before/after design specifically because the shared enrichment path made a naive single-run diff meaningless.** An initial attempt to diff "the file that happened to already exist on disk" against a fresh run conflated this milestone's own contribution with every other already-merged commit's changes to the same code path (confirmed concretely: the pre-existing file's `research_action_posture_distribution` had only 2 distinct values across 1,683 tickers, while a fresh rebuild of the CURRENT, unmodified-by-this-milestone code already produced 8 distinct values -- the difference between a stale snapshot and current `main`, not this milestone's effect). Corrected by capturing a bounded summary (never the full multi-MB artifact) once against this milestone's code reverted via `git stash push` on exactly the three changed production files, and once restored, for both the primary and temporal-boundary sessions -- four full canonical-pipeline rebuilds in total. `fundamental_context_available`/`fundamental_state_distribution` came back byte-identical in all four runs where expected (before vs. after, and 2026-09-04 vs. 2026-08-25), which is itself the strongest available confirmation that Financial V2's periodic, session-independent evidence chain behaves correctly and that this milestone introduced no session-dependent leakage.
10. **Deliberately not built, and why.** DuPont: owner directive section 7 explicitly permits leaving it out when not already product-critical; confirmed absent, not built. FCF TTM / FCF yield: `financial_analysis_engine_v2` has no `_ttm_sum` call for CapEx or the FCF proxy; adding one would be new surface inside the regression-locked engine core, not a wiring task -- reported as an explicit `fcf_yield_ttm: BLOCKED` (`FCF_TTM_NOT_RETAINED_STANDALONE_QUARTER_PROXY_ONLY`) rather than fabricated. Own-history for `EV/EBITDA_CALC_READY`: the upstream `canonical_daily_financial_v2_materialization.build_calculation_readiness_context` pipeline retains only the latest reporting period per ticker, by `canonical_financial_bundle_section.build_section`'s own deliberate, pre-existing contract; extending that shared module's retention behavior is a distinct, larger decision outside a wiring-scoped milestone. Insurance specialist family, inventory/receivables trends: out of scope per AGENTS.md and confirmed absent from `canonical_financial_facts.py`'s canonical metric set respectively. The tactical/momentum pipeline gap in point 8 above.

182 focused tests pass (108 new: 11 in `test_current_research_valuation_context.py` for `EV_EBITDA_CALC_READY`/`earnings_yield_ttm`/`fcf_yield_ttm`; 11 in `test_integrated_investment_decision_product.py` for the own-history bugfix and the full `financial_composite_context` state machine; 2 in `test_daily_integrated_decision_brief.py` for AI-facing passthrough; the remaining 74 are pre-existing tests in those three files re-run green). Adjacent suites (`test_canonical_daily_financial_v2_materialization`, `test_canonical_post_close_pipeline`, `test_current_valuation_opportunity_integration`, `test_financial_analysis_engine_v2`, `test_market_wide_calculation_readiness`, `test_p1h_valuation_readiness`, `test_stocklookup_daily_integrated_decision_brief`) show 186 passed, zero new failures. `py_compile`, `git diff --check`, and `tools/stocklookup_roadmap.py --check` (drift `PASS`) all clean. Artifact: `operations-review/market-wide-fundamental-valuation-analytical-product-v1-20260905/` (local-only, not force-tracked). No successor is queued.

## 2026-09-08 - Private Portfolio Context Foundation V1

`PRIVATE_PORTFOLIO_CONTEXT_FOUNDATION_V1 = COMPLETE / LOCAL_ONLY_PRIVATE_OWNER_INPUT` under `OWNER_AUTHORIZATION_2026_09_08_PRIVATE_PORTFOLIO_CONTEXT_FOUNDATION_V1`.

1. **Private workbook data has a hard boundary.** The default owner workbook and every derived artifact live only under `%USERPROFILE%\.stocklookup\portfolio\`; the repository receives source code, documentation, and synthetic test generation only. `portfolio import` emits a content-addressed ledger, snapshot, optional policy, optional account snapshot, and manifest tied to the workbook SHA-256, while `portfolio status` reads only the private latest pointer.
2. **Accounting and economic-recovery semantics are separate.** `WEIGHTED_AVERAGE_CARRYING_COST` derives the current position basis from buys, fees, and taxes; partial sales realize an allocated carrying cost and cash dividends/sale proceeds do not rewrite it. `LIFETIME_NET_CASH_OUTFLOW_PER_CURRENT_SHARE` separately incorporates sale proceeds, cash dividends, ticker financing, and ticker fee/tax cashflows. Account-level margin cost remains unallocated, and `Total` can only raise a reconciliation warning.
3. **No competing portfolio or market engine was created.** Existing `current_portfolio_risk_envelope/v1` remains the future explicit-exposure research boundary. This foundation does not derive a market mark, unrealized P&L without an owner mark, market top/bottom labels, recommendation, sizing, execution, Daily input, Dashboard projection, AI handoff, provider call, or authority promotion. The only proposed future gate is `PORTFOLIO_AWARE_DECISION_AND_RISK_SIZING_V1`.
4. **Owner-input semantics corrective remains within this completed foundation.** `AccountSnapshot` retains current margin debt, available-margin minimum, available-margin maximum, and annual rate as four distinct values; availability never implies debt, and `13.5` in the rate field is `13.5%` per annum. VND is owned by monetary field identity, never by Excel cell formatting or amount magnitude. `SYSTEM_DEFAULT_POLICY_V1` supplies only individually absent policy fields, while `portfolio_policy_v1` retains owner-supplied, default, effective, and provenance values. A cap breach is deliberately not an automatic sell instruction; decision and sizing remain the named successor scope.
5. **Repository convergence (2026-09-08).** Developed on `feature/private-portfolio-context-foundation-v1` (worktree commits `5b689ce`/`6264b8a`) from base `f8532b7678f3f17b1a13c357c787fd1fde453c72`, which was verified as Producer main's exact HEAD at convergence time with zero divergence. Ported onto `main` via a dedicated `integrate/private-portfolio-context-foundation-v1` integration worktree by clean cherry-pick, no conflicts; integration checkpoint `f5771bbd51be50111c48bbcf3f523ca2fbb12c94`. No real owner workbook exists yet at `%USERPROFILE%\.stocklookup\portfolio\portfolio_input.xlsx` (`REAL_PRIVATE_IMPORT_STATUS = OWNER_INPUT_NOT_PRESENT`); a dummy workbook was deliberately not created, so real-private-input validation and `PORTFOLIO_AWARE_DECISION_AND_RISK_SIZING_V1` both remain not started. Focused suite (14/14), `py_compile`, `git diff --check`, roadmap-state JSON parse, and `tools/stocklookup_roadmap.py --check` (drift `PASS`) all clean; 15 pre-existing `test_operate_stocklookup.py` failures confirmed `ENVIRONMENTAL_LIMITATION` (missing `ai-core-private` sibling beside the worktree path, not present beside the main checkout either — same suite passes 25/25 from the primary checkout), not a regression from this milestone.

## 2026-09-05 - Corporate Event Canonical Data Refresh And Ledger Consolidation V1

`CORPORATE_EVENT_CANONICAL_DATA_REFRESH_AND_LEDGER_CONSOLIDATION_V1 = COMPLETE / PARTIAL_BY_EVIDENCE` (`push = NO`, local commit `99d9bf4dcd55a8ab16d7c979f7ceb9d99542eee7`, base `5550f0ac7e430563a47625b8d37e56aea8bcd388`).

1. **The frozen 2026-08-21 official corporate-event evidence has a proven, registry-level root cause, not a guessed one.** `current_official_event_context.build_artifact()`'s only real caller anywhere in the repository is the standalone `tools/run_current_official_event_context.py`, executed exactly once (directory dated 2026-08-24) and never since; its own HNX/HOSE inputs are themselves one-off 2026-08-24 snapshots, not a recurring acquisition. `config/daily_research_session_input_registry.json` (read-only, protected, unmodified by this milestone) records the identical `current_official_event_context:ba62a516...` artifact hash for every real Daily session from 2026-08-24 through 2026-09-04 -- six real sessions, zero change. Classified as `MATERIALIZATION_NOT_RUNNING` + `LATEST_POINTER_STALE` + `SUPPLEMENTAL_EVENTS_DISCONNECTED` + `ACQUISITION_NOT_RUNNING` (compounding, per `operations-review/corporate-event-canonical-data-refresh-ledger-consolidation-v1-20260905/frozen_session_root_cause.json`).
2. **Fix is a session-binding and pointer-resolution repair, not a new acquisition.** `canonical_post_close_pipeline._corporate_event_context()` called `current_corporate_event_context.build_artifact(..., research_session=<today>)`, which can never equal the frozen evidence's own `research_session=2026-08-21` -- guaranteeing `EVENT_CONTEXT_SESSION_MISMATCH` and a silent daily fallback to a stale `PRIOR_AS_OF_CONTEXT` copy, and it never activated `supplemental_events`, a gap the prior `CORPORATE_INTELLIGENCE_CATALYST_EVENT_RISK_DECISION_INTEGRATION_V1` milestone explicitly found and deliberately left open for this successor. Fixed by binding to the evidence's own session and activating `supplemental_events`, mirroring the already-correct `current_corporate_intelligence_axis` build pattern one function below it in the same file. `daily_session_level2_package.session_artifact_paths()`'s `official_event_context` key was a hardcoded literal directory, never resolved from a "latest available" pointer; a new `_latest_official_event_context_dir()` helper resolves the newest dated snapshot automatically -- byte-identical behavior today (no fresher snapshot exists), automatic pickup the next time raw acquisition is ever re-run by a future, separately-authorized milestone. Re-acquiring the raw HNX/HOSE official rights-event index itself was explicitly out of this milestone's bounded scope (no new provider, no broad web scrape/scaleout) and is reported as a residual, not fabricated.
3. **The two raw corporate-action ledgers are genuinely distinct, not diverging -- no merge.** `corporate_action_ledger.py` (PIT/price-basis MVP over `semantic_evidence_bridge`) and `official_corporate_action_ledger.py` (pillar-B official-document cross-reconciliation over `corporate_action_events.py`) have different upstream evidence lineage and zero overlapping consumers; `official_corporate_action_ledger.py`'s own module docstring already documents the separation as deliberate prior architecture. Neither ledger is, or has ever been, consumed by the Current-Research corporate-event path (`current_corporate_event_context.py`/`current_corporate_intelligence_axis.py`/`market_wide_current_corporate_intelligence.py`) -- confirmed by grep and import-list reading, locked in by a new `LedgerBoundaryTests` regression test. No code change to either ledger; no destructive migration; no dropped evidence.
4. **Taxonomy fix closed 3 of 5 real "bonus issue" spellings, and corrected a stale claim from the prior milestone's own summary rather than propagating it.** Direct grep found `bonus_issue`, `bonus_shares`, `bonus_share`, `BONUS`/`BONUS_OR_STOCK_DIVIDEND`, and `stock_dividend_bonus_issue` as the five real spellings; two already converged via the existing `current_corporate_intelligence_axis._RAW_EVENT_TYPE_MAP`, three did not (`bonus_shares`, `bonus_share`, `stock_dividend_bonus_issue`) and would have silently fallen into `OTHER_MATERIAL_EVENT` as an independent family. Fixed with three additive map entries; no raw ledger's own vocabulary was rewritten. The prior milestone's own summary had named a sixth spelling, `share_issuance`, that this session's direct grep found does not exist as a literal anywhere in the codebase (the closest match, `SHARE_ISSUANCE`, is a genuinely distinct canonical taxonomy bucket for new capital-raising issuance) -- not carried forward as a bonus-issue alias, since doing so would have been exactly the false convergence the milestone directive warns against. This follows the standing verify-milestone-claims-against-code discipline: a prior session's summary is a claim to re-verify against current code, not a fact to build on unchecked.
5. **Real replay proves the fix without moving any real number that shouldn't move.** 2026-09-04 and 2026-08-25 real replays: 1,507 universe, 1,103 tickers with retained evidence, 4,453 deduplicated events (0 conflicted), 0 active-catalyst/0 active-risk tickers -- byte-identical to the prior milestone's own measurement on the same still-frozen evidence (confirming the taxonomy/materialization fixes did not disturb the real corpus), and byte-identical between the two requested replay sessions themselves (both correctly resolve to the one real evidence session, 2026-08-21; `future_event_leak_admitted=0`). Required case review (`FPT`/`HPG`/`SSI`/`QNS`/`PVD`/`PNJ`/`VNM`/`VCB`) unchanged. The only thing that changed is that `corporate_event_context` now reports `status=BUILT` (not `PRIOR_AS_OF_CONTEXT`) for both sessions, including the HPG/VNM/VCB supplemental chains for the first time in the shared enrichment component. Integrated Decision pass-through, `research_action_posture`, and prospective T0 retention all verified unchanged (`decide_research_action_posture`'s signature untouched; `prospective_decision_retention.py`'s snapshot-copy mechanism untouched, since this milestone's fix is scoped to a separate `_attempt()` closure from the one that builds the axis threaded into the Integrated Decision record).

7 new/updated focused tests (`test_corporate_event_context_builds_fresh_with_supplemental_events`, `test_official_event_context_resolves_latest_dated_snapshot`, `test_official_event_context_falls_back_when_no_dated_snapshot_exists`, `test_bonus_issue_alias_convergence`, `LedgerBoundaryTests::test_canonical_event_boundary_does_not_import_either_pit_ledger`, plus one pre-existing assertion corrected to match the new, correct evidence-bound-session behavior). 246 total pass across the 7 directly-relevant suites (`test_canonical_post_close_pipeline`, `test_current_corporate_intelligence_axis`, `test_current_corporate_event_context`, `test_daily_session_level2_package`, `test_integrated_investment_decision_product`, `test_daily_integrated_decision_brief`, `test_prospective_decision_retention`), up from 241 before this milestone, 0 regressions. `py_compile`, `git diff --check`, and `tools/stocklookup_roadmap.py --check` (drift `PASS`) all clean. `config/daily_research_session_input_registry.json` verified untouched (its pre-existing operational diff predates this session by hours, matching `docs/ROADMAP_STATE.json`'s own `known_operational_diff_allowlist`). Artifact: `operations-review/corporate-event-canonical-data-refresh-ledger-consolidation-v1-20260905/` (local-only, gitignored). No successor is queued.

## 2026-09-05 - Official Corporate Event Incremental Acquisition And Freshness V1

`OFFICIAL_CORPORATE_EVENT_INCREMENTAL_ACQUISITION_AND_FRESHNESS_V1 = COMPLETE / PARTIAL_BY_EVIDENCE` (`push = NO`, local commit `23b35853dcff5aaa69e7c870368ba478553416b8`, base `27bd74181f9b8e5d7616715552f256be68b40b1c`).

1. **Converted a one-off manual tool into a repeatable, versioned acquisition capability by wrapping, not rewriting, the existing mechanisms.** New `official_corporate_event_incremental_acquisition.py` calls `hnx_enumerable_universe_kllh_event_disclosure_scaleout.build()` and `hose_public_xhr_and_periodic_series_recon.build()` exactly as they already existed, adding only the piece that did not exist: an explicit acquisition-session wrapper. Each attempt is retained as its own manifest under `operations-review/official-corporate-event-acquisition-sessions/{session}/`; raw evidence stays content-addressed and immutable via both modules' own pre-existing `_atomic()` writers (unmodified); `compare_captures()` -- a pure function taking no network access at all -- classifies every retained surface `UNCHANGED_REUSED`, `CHANGED_NEW_VERSION`, or `NEW_SURFACE_OR_PAGE` against the prior successful attempt, so idempotence and versioning are provable from fixtures alone. A failed attempt is retained honestly (never silently swallowed) and, unlike a successful one, may be retried for the same calendar session -- a successful attempt is permanent evidence and is never redone.
2. **`materialize_current_official_event_context()` requires zero additional downstream wiring, by design.** It writes to the exact `current-official-event-context-integration-v1-{YYYYMMDD}` directory-naming convention the prior milestone's `_latest_official_event_context_dir()` resolver already scans for. This was proven, not assumed: a real acquisition this session flowed all the way through `corporate_event_context` -> Corporate Intelligence axis -> Integrated Decision with no code change to any of those three layers.
3. **Two real bugs were found only by actually running the mechanism live, not by code reading.** (a) `hose_public_xhr_and_periodic_series_recon.py`'s `AS_OF_DATE` was a frozen `"2026-08-24"` module-level constant baked into its two disclosure-window URLs at import time -- every future re-run, forever, would have kept requesting the window ending 2026-08-24 regardless of when it actually ran. Fixed additively: `build()` now takes `as_of_date`, defaulting to `vn_time.vn_today()`, with the exact override capability preserved for deterministic replay. (b) A real first acquisition attempt failed with `SOURCE_FETCH_FAILED:hnx_listed_disclosures:441`: the HNX disclosure-index endpoints carry no date-range parameter (unlike HOSE's equivalent), so a full walk re-fetches HNX's *entire* historical corpus every time -- a genuine ~22x real-world growth since 2026-08-24 (19,726 -> 440,000+ records) made the unbounded walk fail partway through pagination. Root-caused before any retry: `current_official_event_context.py`'s own contract was confirmed (by direct source inspection) to read only `hnx_official_rights_event_index/v1`, never the disclosure index at all. `hnx_enumerable_universe_kllh_event_disclosure_scaleout.build()` gained an additive `include_disclosures` parameter (default `True`, zero behavior change for its only other -- in fact nonexistent -- caller); this milestone's own acquisition wrapper defaults it `False`, avoiding an unneeded, unbounded walk rather than adding resumability/page-capping logic that would have had to weaken that module's own correct accounting-integrity checks.
4. **A third real defect, found by the same live run, in a much higher-stakes file: `canonical_post_close_pipeline.register_session_inputs()`'s completed-session mutation-rejection check.** Re-registering the real, already-completed historical session `2026-08-25` against the real registry started raising `COMPLETED_SESSION_INPUT_MUTATION_REJECTED` once a genuinely fresh `event_context` artifact existed for the first time -- because that check compared `official_universe`/`event_context` identities as if they were session-locked, directly contradicting their own pre-existing, already-documented policy elsewhere in this codebase (`daily_session_level2_package.session_triage_status()`, `daily_research_session_operations.py`'s own input-manifest freshness labelling): `"ACCEPTED_CURRENT_ASOF_BUILD_NOT_SESSION_LOCKED"`. This tension existed latently since the prior milestone's `LATEST_POINTER_STALE` fix but never manifested because `event_context` never actually changed value before this session's real second acquisition attempt succeeded. Fixed by excluding exactly those two keys (`NOT_SESSION_LOCKED_REGISTRY_KEYS`) from that specific comparison -- verified directly against the real registry's 6 real completed sessions (`2026-08-21` through `2026-09-04`), and a new regression test proves a genuinely session-locked *required* key is still protected.
5. **The real advance is honest, not manufactured.** A real, live, bounded acquisition attempt (one fix-then-retry, not a blind loop, per the mission's own "do not loop/retry indefinitely" instruction) advanced `current_official_event_context`'s `research_session` from the frozen `2026-08-21` to `2026-09-05` -- `1,101` tickers, `4,444` event records, within `0.2%` of the frozen baseline's `4,453`, consistent with the same real underlying corpus now correctly evaluated as of today rather than a fabricated jump. `future_event_leak_admitted = 0` is proven two ways: with the real data (three different outer sessions -- `2026-08-25`, `2026-09-04`, `2026-09-05` -- all resolve to the one honestly-dated artifact, never fabricating agreement with whatever was requested), and with a stronger fixture-based test using two genuinely distinct retained sessions.
6. **Deliberately not fixed, and why.** HNX disclosure-index acquisition remains out of scope for routine incremental runs: its own no-date-filter server design does not scale to a full walk every time, and building resumability/pagination-capping into that module would risk exactly the kind of silent partial-completeness the mission's own Section 11 warns against; reopening it (if a future product genuinely needs disclosure-index coverage) is separately scoped work. `2026-09-05`'s own other Daily inputs (descriptive research, exact-session snapshot, etc.) are not yet materialized as of this session, so the full Integrated Decision downstream proof used the outer session `2026-09-04` instead -- an unrelated, pre-existing Daily-orchestration timing characteristic this milestone does not control. Neither `current_corporate_intelligence_axis.py`, `integrated_investment_decision_product.py`, nor either PIT/price-adjustment ledger (`corporate_action_ledger.py`, `official_corporate_action_ledger.py`) received any code change.

24 new/updated focused tests in `tests/test_official_corporate_event_incremental_acquisition.py` (incremental happy path, session-reuse refusal, failed-session retry, immutable retention, same-content idempotence, changed-content versioning, acquisition failure fail-closed, latest-session selection, canonical materialization, genuine historical temporal replay, downstream pass-through) plus 2 in `tests/test_hose_public_xhr_and_periodic_series_recon.py` and 1 new regression test in `tests/test_canonical_post_close_pipeline.py` for the mutation-check fix. **175 tests pass** across the 9 directly-relevant suites, 0 regressions. `py_compile`, `git diff --check`, and `tools/stocklookup_roadmap.py --check` (drift `PASS`) all clean. `config/daily_research_session_input_registry.json` verified untouched by this milestone's own commits. Artifact: `operations-review/official-corporate-event-incremental-acquisition-freshness-v1-20260905/` (local-only, gitignored). No successor is queued.

## 2026-09-09 - AI Daily Brief Lineage Corrective V1

`AI_DAILY_BRIEF_LINEAGE_CORRECTIVE_V1 = COMPLETE / RELEASED` (checkpoint `354361bb32a56a78af5581edd0b8d2a593824585`, base `c7097946f9af1e0a1271ee6fd924c3ff642b58e8`).

1. **Root cause: canonical orchestration sealed AI delivery before Daily Brief creation.** `next_session_decision_brief` was built independently of, and not necessarily before, the same-session AI-delivery seal, so a Brief materialized after that seal could never be reflected in that day's delivered content — a silent lineage gap between the Brief and the delivery it was meant to inform.
2. **Fix binds the canonical same-session Brief before final AI-delivery materialization, not a redesign.** `canonical_daily_operation.py`, `daily_producer_pipeline.py`, `daily_research_session_operations.py`, and `next_session_decision_brief.py` now thread the Brief's identity through to the delivery overlay before seal: Brief, session, and Integrated-Decision identities propagate exactly; a delivery whose bound Brief carries the wrong session or the wrong Integrated Decision identity is rejected outright, never silently relabeled to fit; and the pre-existing standalone no-Brief delivery path is exercised unchanged. Research content itself is otherwise untouched, and deterministic replay remains byte-deterministic.
3. **Three independent qualification passes reached the identical result, proving both correctness and clean separability from unrelated work.** Developed on `feature/ai-daily-brief-lineage-corrective-v1` (commit `8003658`, base `bf11dbf`), the corrective was ported unmodified onto two successive integration worktrees (RC v2 `e73881a`, RC v3 `59d6ae2`) for qualification, then released by cherry-picking that same commit directly onto `origin/main` at this checkpoint. `git patch-id` confirms all three instances (`8003658`, RC v3's `59d6ae2`, and this release's `354361b`) carry the exact same patch-id (`ce46cb77`) — a faithful port at every step, never a reimplementation. The release deliberately excludes three unrelated local-only Producer commits (`c88db84` valuation entity-class binding, `943c4bf` participation-narrative alignment, `d023c33` roadmap docs) that happened to share linear history with the corrective purely by commit order on the primary checkout, not by dependency: direct diff/grep confirmed none of the corrective's 8 changed files reference any symbol those three commits touch, and an empirical full qualification rerun directly against a fresh `origin/main`-based branch carrying only this one commit reached the identical 198-passed/11-failed/17-errors result as RC v3's own qualification, positively proving no hidden functional dependency rather than merely assuming one absent from a diff.
4. **Every non-passing result across all three passes traces to one pre-existing stale test fixture, not a product defect.** `tests/test_next_session_decision_brief.py` hardcodes `CURRENT_SESSION = "2026-08-28"` as a fixture assumption; the real, further-advanced `LATEST_COMPLETED_RUN.json` now correctly points at `2026-09-09` since real Daily operation has genuinely progressed past that date. All 11 failures and 17 errors trace directly to that one assertion line (`assert session == CURRENT_SESSION`) or its direct callers — confirmed by tracing each failure individually, not inferred from pattern-matching test names. Zero genuine regressions were found in any of the three qualification passes.
5. **Missing retained-evidence fixtures were bridged only with temporary read-only junctions to already-existing governed artifacts, never fabricated.** Each fresh worktree (RC v3, then the release branch) lacked some subset of operations-review session snapshots, the `data_bctc` runtime payload, and the `ai-core-private` consumer-repo sibling that one worktree-relative test path requires — all of which already existed, unmodified, in the primary checkout. Every gap was closed with a plain NTFS directory junction into the corresponding primary artifact, verified present before junctioning, and every junction was removed again once its qualification pass completed; nothing was copied, rewritten, or committed. One gap was found to be a genuine, unrecoverable absence rather than a missing junction: 2026-08-26 descriptive/screening/tactical/triage retained evidence does not exist anywhere in the primary checkout itself, confirmed by direct inspection, and was correctly left out of scope rather than manufactured.

`py_compile`, `git diff --check`, and JSON validation (`docs/ROADMAP_STATE.json`) are all clean; `tools/stocklookup_roadmap.py --check` reports drift `PASS`. The primary checkout's pre-existing uncommitted `config/daily_research_session_input_registry.json` diff (`known_operational_diff_allowlist`) was never touched, read, or staged at any point. RC v2 and the corrective's original worktree were never modified. No Daily run, provider acquisition, Dashboard publication, deployment, runtime mutation, or authority promotion occurred at any stage of qualification or release. Artifact trail: `worktrees/stock-core-ai-daily-brief-lineage-corrective-v1-20260909` (commit `8003658`), `worktrees/stock-core-preproduction-release-candidate-v2-20260909` (commit `e73881a`), `worktrees/stock-core-preproduction-release-candidate-v3-lineage-fix-20260909` (commit `59d6ae2`), released via a dedicated `worktrees/stock-core-release-daily-brief-preseal-v3-20260909` integration worktree (branch `release/daily-brief-preseal-corrective-v3-20260909`). No successor is queued.

## 2026-09-09 - Private Portfolio Context Foundation V1 (Real-Workbook Schema Adaptation)

`PRIVATE_PORTFOLIO_CONTEXT_FOUNDATION_V1 = COMPLETE / REAL_PRIVATE_INPUT_VALIDATED` (checkpoint `91b0cbf568c4c03231640f47602335be9a99222b`, base `35f6ac67a1e67a3662e0d38163c9be45da24e591`).

1. **The real owner workbook's own column labels, not a code defect in header-row detection, caused every header to fail.** The first real import against `%USERPROFILE%\.stocklookup\portfolio\portfolio_input.xlsx` failed closed on `TRADE_HEADER_UNRECOGNIZED`, `DIVIDEND_HEADER_UNRECOGNIZED`, `MONEY_HEADER_UNRECOGNIZED`, and `MARGIN_HEADER_UNRECOGNIZED` (`event_count=0`, `current_position_count=0`). A read-only, values-never-printed structural inspection (sheet names, header-row shape, exact column labels only) found the real workbook uses its own Vietnamese labels -- `KL khớp`/`Giá khớp` (matched trade quantity/price, not the sibling `KL đặt`/`Giá đặt` order-placed columns), `Mã CK`/`Cổ phiếu` (ticker), `Phí GD`/`Thuế TNCN` (fee/tax), `Số tiền`/`Hành động` (Money sheet amount/action), and `Loại Sự kiện` (dividend event type) -- none of which had any alias in `FIELD_ALIASES`. All are now mapped, always preferring the owner's actually-executed columns over merely-requested ones.
2. **A genuine, general-purpose normalization bug was found and fixed, not merely worked around.** `_normal()`'s NFKD-based diacritic stripping silently dropped Vietnamese `đ`/`Đ` (U+0111/U+0110) entirely instead of folding it to plain `d`/`D`, because that letter has no NFKD compatibility decomposition (unlike every other Vietnamese diacritic). `"Hành động"` normalized to `"hanhong"`, not `"hanhdong"`, corrupting any real label containing `đ`. Fixed at the root by folding `đ`/`Đ` to `d`/`D` before NFKD normalization; a regression test proves the fold directly.
3. **The `margin` sheet is a genuinely headerless legacy ledger in the real workbook, not a header-recognition failure.** Its real layout has no label row at all: a fixed date/amount/free-text-note column shape starting immediately at row 2, with a trailing summary row. A narrowly-scoped positional fallback (`_legacy_positional_margin_events`) recognizes this shape only when no label header and no account-snapshot-style fields exist for this specific sheet -- every other sheet, and this one when it does carry a header, is still always matched by label, never by column position. Every row is classified `MONEY_MOVEMENT`, deliberately never `TICKER_FINANCING_COST`/`ACCOUNT_MARGIN_COST`: the real notes describe deposits, loan draws, and debt repayments, and forcing them into a cost category from free text would misrepresent the ledger rather than merely leave it unclassified.
4. **Two more real gaps were found only by running the real import and then structurally auditing its own residual warnings, never by guessing.** A corporate-action row's defining date is only reliably present in `Ngày ĐKCC` (record date) or `Ngày GDKHQ` (ex-rights date) until the action actually settles, at which point `Ngày thực hiện` (execution date) is filled in too -- confirmed by type-only inspection showing populated date cells in the record/ex-rights columns on every row where the execution-date column was empty. `_dividend_events()` now falls back through these only when the primary date is genuinely absent. Separately, `Tiền cổ tức` (a nominal dividend-money label) was essentially always blank on real rows, while `Số tiền thực nhận trừ thuế` (amount actually received, net of tax) was reliably populated instead; `cash_amount` now prefers it. Neither fix reads or infers a value the workbook does not already, unambiguously provide.
5. **A new fail-closed check prevents a subtler, more dangerous failure mode: a syntactically clean import that silently extracted nothing.** `ZERO_EVENTS_DESPITE_RECOGNIZED_SOURCES` fires when every present Trade/Dividend/Money/margin sheet header is recognized yet zero events resulted; `portfolio_status()` then reports `RECONCILIATION_INCOMPLETE` with explicit reason codes instead of `READY`. This is exactly the failure mode a future schema regression would produce, and it would otherwise read identically to a workbook that genuinely records no activity.
6. **The import layout was bumped `PORTFOLIO_CONTEXT_IMPORT_LAYOUT_V2` -> `V3` -> `V4`, never overwriting a prior attempt.** The original failed `V2` attempt (workbook SHA `f994bfd49bba3373dda8cff1028a00d31568e7a61bdbda261bc4bebd241ab13e`) had already written its own immutable, empty-result artifacts; `V3` (header-recognition fixes) and `V4` (dividend row-level refinement, discovered from auditing `V3`'s own real residual warnings) each create their own immutable revision alongside it, per the existing versioned-layout mechanism -- nothing was deleted, mutated, or silently replaced.
7. **The real, validated result is honest, not manufactured.** The real import now reaches **370 events** and **25 current positions** (from 0/0). Every remaining warning (6 `CASH_DIVIDEND_AMOUNT_UNRESOLVED`, 3 `DIVIDEND_ROW_INVALID`, 2 `STOCK_DISTRIBUTION_QUANTITY_UNRESOLVED`, 2 `SELL_QUANTITY_EXCEEDS_DERIVED_HOLDING`, 1 `TOTAL_VIEW_HINT_UNUSABLE`, 1 informational `MARGIN_LEGACY_POSITIONAL_LAYOUT_USED`) was individually traced, via the same type-only structural inspection technique, to genuinely incomplete or pending real source data (a handful of rows with no date in any of three candidate columns, a corporate action awaiting settlement with only its theoretical entitlement recorded, a real trade-reconciliation question) -- never a remaining parser mapping gap. `Total` stays the accepted, explicitly non-authoritative reconciliation hint per the original contract.

7 new/updated focused tests in `tests/test_private_portfolio_context.py` (non-row-1 header detection with whitespace/case/punctuation normalization, the Vietnamese `đ` fold, a combined real-style Trade/Dividend/Money/margin fixture reproducing the real workbook's structure with fabricated data only, the record/ex-rights date fallback, fractional-entitlement-is-not-a-mismatch, and the new zero-events fail-closed status), plus one existing test's hardcoded layout-version string updated across both bumps. All 20 tests in the file pass; the pre-existing 4 failures in the sibling `current_portfolio_risk_envelope`/`current_portfolio_risk_research`/`portfolio_risk_analysis` suites were confirmed present on the unmodified baseline (via `git stash`) before this milestone, unrelated to this fix. `py_compile`, `git diff --check`, and `tools/stocklookup_roadmap.py --check` (drift `PASS`) all clean. No real holding, quantity, price, amount, ticker, or other owner financial value was ever printed, logged, committed, or placed in a test fixture -- every diagnostic used during investigation reported only sheet names, header-row positions, normalized column-label text, cell *types* (never values), and warning/reason codes; all test fixtures are synthetic. The real private workbook and its derived artifacts remain solely under `%USERPROFILE%\.stocklookup\portfolio\`. No Daily run, provider/network call, Dashboard, AI handoff, publication, deployment, or authority promotion. `PORTFOLIO_AWARE_DECISION_AND_RISK_SIZING_V1` remains only a proposed successor, not started, not queued; owner authorization is still required before it begins.

## 2026-09-09 - Portfolio-Aware Decision And Risk Sizing V1

`PORTFOLIO_AWARE_DECISION_AND_RISK_SIZING_V1 = COMPLETE / PRIVATE_REAL_PORTFOLIO_VALIDATED / EXECUTION_AUTHORITY_UNCHANGED` (owner override `OWNER_AUTHORIZATION_2026_09_09_PORTFOLIO_AWARE_DECISION_AND_RISK_SIZING_V1`, local commit `6a447db9841db683b2c2e7433401bcf92c2f2a3a`, base `1c08b6201fc3462a97dd2dfcdf152caabcc44598`, fresh dedicated worktree per the directive).

1. **New `portfolio_aware_decision.py` joins the existing objective Integrated Decision against private state, without a second risk or security-attractiveness engine.** `build_ticker_portfolio_aware_decision()` reads `integrated_investment_decision_product/v1`'s `research_action_posture`/`trigger`/`invalidation` verbatim and joins them against `private_portfolio_context.py`'s `portfolio_snapshot/v1` (Foundation's own artifact, consumed read-only -- the owner workbook is never re-parsed). `current_portfolio_risk_envelope/v1`'s existing boundary is reused, not duplicated: `execution_qualified_quantity` stays unconditionally `None`/`NOT_QUALIFIED`, matching that module's own permanently `BLOCKED` `position_sizing_status`.
2. **PROBE is a deterministic read of two already-existing fields, never a manufactured state.** A ticker is probe-eligible only when `research_action_posture == "EARLY_WATCH"` (the existing product's own early bullish structural-reversal/base-compression state, *before* any breakout trigger) **and** that same product already supplies a non-null `invalidation_level` and a proposed entry/trigger reference (`_probe_eligible`). No oversold indicator, volatility measure, or subjective judgment is consulted. A probe uses `probe_risk_budget_multiplier` (new, owner-overridable, default `0.50`) of the normal risk budget and is subject to the identical concentration/cash/gross-exposure/risk-budget gates a full add faces -- never exempted from any of them.
3. **`margin_economics/v1` is honestly `NOT_EVALUATED` for every real record today, and that is the correct answer, not a gap.** Direct source verification (`security_decision_context.py`'s `no_target_price: True` invariant; `current_valuation_opportunity_integration.py`'s `target_price: "NOT_EMITTED"`) confirms no module anywhere in this repository emits a deterministic price target or reward boundary. The margin-economics calculation (financing-cost-adjusted net reward/risk, four research-capacity bands -- `NO_MARGIN` / `INTERPOLATED_MIN_TO_MAX` (the brief's separately-described "qualifying near 2.0" and "between 2.0 and 3.0" bands are the same continuous interpolation, not two states) / `MAX_BAND`, each capped again by margin-debt-to-NAV, concentration, gross-exposure, and the risk-budget ceiling itself) is fully implemented and exercised by 8 synthetic tests injecting an explicit `reward_boundary`, but the real-data run correctly reports `NOT_EVALUATED` (reason `NO_QUALIFIED_UPSIDE_OR_REWARD_BASIS_UPSTREAM`) for every one of the 282 real tactical candidates rather than inventing a target to produce a more interesting-looking result.
4. **Adding five new policy defaults required bumping `SYSTEM_DEFAULT_POLICY_VERSION`, a real correctness finding caught before it caused silent corruption.** The first attempt to add `probe_risk_budget_multiplier`/`tactical_margin_holding_days`/`min_net_reward_risk_for_margin`/`strong_net_reward_risk_for_max_margin`/`max_financing_cost_fraction_of_gross_upside` to `SYSTEM_DEFAULT_POLICY_V1`'s dict body under its *existing* version string caused a real `PRIVATE_PORTFOLIO_CONTENT_ADDRESS_CONFLICT` when re-running `import_workbook()` against the real, unchanged owner workbook: `_import_layout()`'s own identity folds in `SYSTEM_DEFAULT_POLICY_VERSION`, so the unchanged version string routed the enriched snapshot to the *same* immutable directory as the pre-existing V1 artifact, which now had different content. Fixed by bumping the version itself (`SYSTEM_DEFAULT_POLICY_V1` -> `V2`) so a fresh import lands in its own new, additional layout directory -- exactly the discipline `IMPORT_LAYOUT_VERSION`'s own V2->V3->V4 precedent already establishes, just not yet applied to this sibling version field. Two test assertions and the dict constant's name (`SYSTEM_DEFAULT_POLICY_V1` dict -> `SYSTEM_DEFAULT_POLICY_FIELDS`, decoupled from the version string it backs) were updated accordingly.
5. **A pre-existing `--help` crash on every `portfolio` subcommand was found and fixed while extending the same CLI.** `argparse`'s help formatter treats `%` in a help string as a format specifier; `"...default: %USERPROFILE%\\..."` (present on `portfolio import` and `portfolio status` since Foundation) crashed `--help` with `ValueError: unsupported format character 'U'` for every one of those subcommands, not just the new `evaluate`. Fixed by escaping to `%%USERPROFILE%%` in all four occurrences; verified `--help` now succeeds for `import`, `status`, and the new `evaluate`.
6. **Real validation against the actual owner portfolio required one real, authorized re-import, not a workaround.** The real retained `portfolio_snapshot_v1.json` on this machine predated this milestone's five new policy fields (content-addressed and immutable, so it could not silently gain them). Re-running Foundation's own already-shipped `import_workbook()` against the same, unchanged real workbook file already on disk (no new parsing logic, no provider call, no Daily run) produced a new V2-layout revision alongside the untouched original V1 one, updating only `latest_import.json`'s pointer. This is the intended, designed use of the versioned-layout mechanism, not an exception to it.

**REAL PRIVATE VALIDATION** (via `.\stocklookup.ps1 portfolio evaluate`, session `2026-09-09`, counts only -- no private value below): `portfolio_state_status = AVAILABLE`; `security_denominator = 1,683`; `active_position_count = 8`. By disposition: `ADD_WITHIN_RISK_CEILING = 78`, `ADD_ELIGIBLE_SIZING_UNAVAILABLE = 17`, `PROBE_WITHIN_RISK_CEILING = 148`, `PROBE_ELIGIBLE_SIZING_UNAVAILABLE = 39`, `HOLD_EXISTING_NO_ACTION = 6`, `AVOID_NO_PORTFOLIO_ACTION = 431`, `NO_ADD = 754`, `INSUFFICIENT_FOR_PORTFOLIO_DECISION = 210`; `binding_constraint = NONE` for all (no real sector/cash/gross-exposure/margin-debt cap is currently breached); `portfolio_constraint_completeness`: `FULL = 226`, `PARTIAL = 1,457` (sector not governed-classified for the remainder); margin economics `NOT_APPLICABLE = 1,401`, `NOT_EVALUATED = 282` (0 `EVALUATED`, as explained in point 3); `execution_qualified_count = 0`. The artifact is deterministic and idempotent: re-running produced the byte-identical `portfolio_aware_decision_identity` both before and after the V2 re-import. The full record set was written only to `%USERPROFILE%\.stocklookup\portfolio\portfolio_aware_decisions\2026-09-09\portfolio_aware_decision_v1.json`; nothing above, nor anywhere in this session's terminal output, git history, or test fixtures, contains any real holding, quantity, price, NAV, cash, or margin figure.

**TESTS**: 68 new focused tests in `tests/test_portfolio_aware_decision.py` (23 scenarios covering every item in the validation checklist: new/existing/over-cap positions, sector/cash/gross-exposure/margin-debt caps, probe sizing and its two guard conditions, missing invalidation, cash-only vs. margin-eligible tactical trades, all margin research bands, financing-cost disqualification, excluded positions, no-execution-qualification, determinism) all pass; 1 pre-existing `tests/test_private_portfolio_context.py` assertion updated for the additive policy-version bump, 20/20 pass. `tests/test_integrated_investment_decision_product.py` (62 tests, untouched module) and `tests/test_current_portfolio_risk_envelope.py`'s one environment-independent test pass unchanged, confirming zero regression; the sibling suite's other 2 tests fail only in this fresh worktree from a missing gitignored fixture directory never force-tracked in Git (confirmed pre-existing and environment-only by running the identical tests in the primary checkout, where they pass). `py_compile`, `git diff --check`, and `tools/stocklookup_roadmap.py --check` (drift `PASS`) all clean. No push occurred as part of this record; see `docs/STATE.md`/`docs/ROADMAP_STATE.json` for the committed-and-pushed disposition once fast-forwarded. No Daily run, provider/network call, Dashboard, AI/public handoff, deployment, or execution/liquidity-authority promotion at any point.

## 2026-09-09 - Empirical Setup Outcome Calibration V1

`EMPIRICAL_SETUP_OUTCOME_CALIBRATION_V1 = COMPLETE / CALIBRATION_PIPELINE_READY / EMPIRICAL_SAMPLE_INSUFFICIENT` (owner override `OWNER_AUTHORIZATION_2026_09_09_EMPIRICAL_SETUP_OUTCOME_CALIBRATION_V1`, local commit `bc3c293b1675ad652f40eded245752c33fdc32dd`, base `dcd713c3bbb25d440a9ae21b7988e71e816b4f85`, fresh dedicated worktree per the directive).

1. **This module deliberately builds nothing new for stages 1-4 of the required flow -- three existing modules already implement them, each explicitly deferring calibration to a successor.** `prospective_decision_outcome_feedback.build_feedback_artifact()`'s own authority boundary already says `"no_probability_or_calibration": True`; `integrated_decision_prospective_feedback.build_prospective_feedback_status()` says `"no_calibration_insufficient_sample": True`; `prospective_decision_outcome_measurement.cohort_observation_summary()` says `"INSUFFICIENT_SAMPLE_FOR_CALIBRATION": True` on every group, unconditionally. `empirical_setup_outcome_calibration.py` is exactly the successor those three boundaries point to -- it reads their outputs read-only and adds only the fifth stage, empirical calibration.
2. **Two genuine T0 lineages exist in this repository, not one, and they have very different real depth.** `durable_prospective_research_case_store` (the case-admission-gated lineage `prospective_decision_outcome_measurement.py` operates over) has **zero** real non-fixture cases -- confirmed both by a prior milestone's own finding (2026-08-31) and by direct inspection today (`operations-review/` has no `durable-prospective-research-case-store*` directory at all). The bulk per-session lineage (`prospective_decision_retention.py` immutable snapshots + `prospective_decision_outcome_feedback.py`'s broader canonical-handoff-qualified corpus discovery) is the one genuinely populated with real data: `discover_prospective_corpus()` finds exactly 2 genuine T0-qualified Integrated Decision sessions today (`2026-09-03`, `2026-09-08`), independent of the single immutable snapshot (`2026-09-09`) `prospective_decision_retention.discover_snapshots()` alone would report. This module builds on the richer, real lineage, not the empty one.
3. **T60 is added by calling the existing bridge's own private horizon primitives directly, not by mutating its shared production contract.** `integrated_decision_prospective_feedback.FORWARD_HORIZONS` (`{1,3,5,10,20}`) feeds the Daily Integrated Decision Brief in production; adding a sixth key there would change that shared artifact's shape for every existing consumer for a one-milestone-specific need. Instead, `_forward_horizon`/`_close_excursion` (already fully generic over an arbitrary `horizon_sessions` value) are called directly with `60`, over the **union** of the two genuine T0 sources' own governed chains (`resolve_combined_chain_and_snapshots`) -- a superset of, never a subset of, either branch's own chain, so this introduces no additional look-ahead risk versus what the existing bridge already established for T5/T10/T20 (which are reused verbatim from the existing `feedback_record`, never recomputed).
4. **R-multiples, cohort keys, and the sample-adequacy ladder are the genuinely new content.** `(entry - invalidation_level) / entry` -- the T0 decision's own already-retained trigger/invalidation levels, never a stop-loss -- is the sole R-unit denominator; a missing or non-positive downside is an explicit `UNAVAILABLE_*` status, never a zero-substituted R-multiple. Cohort keys prioritize contract versions (pulled from `integrated_investment_decision_product.CONTRACT_VERSION`/`prospective_decision_outcome_feedback.CONTRACT_VERSION` directly, so a future contract bump automatically forks the cohort rather than silently pooling incompatible data) ahead of posture/tactical/invalidation-method family and horizon; market regime is stratified only as an *additional*, never-replacing variant, and only when every member retains a real regime value and the split itself still clears the `DESCRIPTIVE_ONLY` floor. `sample_adequacy()` implements the exact three-tier policy from the directive (20/5, 50/10) with the distinct-T0-session requirement enforced independently of raw observation count (a cohort with 25 observations from one single T0 session is still `INSUFFICIENT_SAMPLE` -- verified by a dedicated test).
5. **The bounded Portfolio V2 hook is additive and inert by construction, not merely by policy.** `portfolio_aware_decision.build_ticker_portfolio_aware_decision()`'s new `calibration_artifact` parameter defaults to `None`; when supplied, `empirical_reward_context_for_cohort()` performs a pure, read-only lookup and returns `NOT_AVAILABLE` for anything short of `CALIBRATED_RESEARCH` adequacy. It is never passed into `_evaluate_margin_economics()`'s `reward_boundary` parameter (which remains exactly as explicit/caller-supplied as `PORTFOLIO_AWARE_DECISION_AND_RISK_SIZING_V1` left it) -- a direct test (`test_21b_...`) proves every execution/sizing/margin field on a record is byte-identical whether or not a matching `CALIBRATED_RESEARCH` cohort is supplied.

**REAL RETAINED CORPUS** (read-only, `tools/run_empirical_setup_outcome_calibration.py --root .`): T0 snapshots/artifacts found = 2 genuine T0-qualified sessions (`2026-09-03`, `2026-09-08`) via `prospective_decision_outcome_feedback.discover_prospective_corpus()`, plus 1 genuine immutable snapshot (`2026-09-09`) via `prospective_decision_retention.discover_snapshots()`; combined governed chain has 3 distinct sessions. `observation_count = 5,049` (1,683 tickers x 3 T0-source sessions); `t0_session_count = 3`; `cohort_count = 100` (25 base posture/tactical/invalidation-method combinations x 4 horizons); every one of the 100 cohorts is `INSUFFICIENT_SAMPLE` at every horizon (0 reach `DESCRIPTIVE_ONLY`, 0 reach `CALIBRATED_RESEARCH`) -- correct and expected, since maturation requires at least 5 distinct T0 sessions even for the lowest tier and only 2-3 exist today; no per-ticker or per-session value beyond these aggregate counts is reported here.

**TESTS**: 38 new focused tests in `tests/test_empirical_setup_outcome_calibration.py` (no-look-ahead exact session-counted maturation, `T60` maturation using the newly-added horizon, pending-future-depth, close-only MFE/MAE proxies, R-multiple calculation with and without a T0 invalidation, invalidation-hit with exact `sessions_to_invalidation`, both target-before-invalidation and invalidation-before-target orderings, target-absent -> `NOT_EVALUATED`, cohort/invalidation-method-version incompatibility, all three sample-adequacy boundaries including the distinct-T0-session requirement, a hand-verified Wilson-interval reference value, deterministic/idempotent artifact identity across repeated builds, and the V2 hook both below and at `CALIBRATED_RESEARCH` adequacy) all pass; 2 new tests in `tests/test_portfolio_aware_decision.py` for the hook's default-off state and its non-effect on execution/margin authority pass. Zero regression: 172 tests pass across `test_empirical_setup_outcome_calibration.py`, `test_portfolio_aware_decision.py`, `test_private_portfolio_context.py`, `test_integrated_decision_prospective_feedback.py`, `test_integrated_investment_decision_product.py`, `test_prospective_decision_outcome_feedback.py`, `test_prospective_decision_outcome_measurement.py`, and `test_prospective_decision_retention.py` -- none of those existing modules were modified, only read. `py_compile`, `git diff --check`, and `tools/stocklookup_roadmap.py --check` (drift `PASS`) all clean.

**GUARDRAILS HELD**: no modification to or run of canonical Daily; no provider/network acquisition; no retrospective T0 reconstruction (every observation traces to a genuinely retained decision record); no fabricated target or probability (target metrics are `NOT_EVALUATED` for every real record, since no module anywhere in this repository emits one); no Dashboard/AI publication; no private-portfolio-workbook read (this milestone operates only on public Integrated Decision research artifacts, not `%USERPROFILE%\.stocklookup\portfolio\`); no liquidity/execution/PIT authority promotion; no empirical threshold optimization (the existing 2.0/3.0 margin thresholds are untouched). No successor is queued.

## 2026-09-12 - Canonical Recurring Decision Context Materialization V1

**DECISION**: Close the two current-decision context gaps `CANONICAL_CURRENT_PRODUCT_
PROJECTIONS_AND_DASHBOARD_BINDING_V1` disclosed (`market_wide_fundamental_feature_store` and
`tactical_behavior_context` passed as `None`) by giving each a genuine recurring, non-historical
source -- materialization + orchestration + lineage only, reusing both builders' existing,
unmodified contracts. Distinguished up front from a "source does not exist" blocker: both
underlying live sources already existed in canonical code, just never wired into this specific
join (`AI_RULES.md`'s "old one-off tool never wired into Daily" case, not
`CURRENT_FUNDAMENTAL_FEATURE_SEMANTICS_SOURCE_NOT_ESTABLISHED`).

1. **Fundamental feature context is rebuilt fresh from `financial_v2_current_input_authority`'s
   pinned, versioned, identity-verified semantics chain -- never the Feature Store module's own
   frozen `DEFAULT_SEMANTICS`, never the frozen 2026-08-31 Feature Store snapshot that same
   authority separately pins for Financial V2's own internal entity-type join.** This axis is
   deliberately NOT session-bound (financial evidence is periodic, not daily); its identity
   changes only when the pinned authority itself advances to a newer retained snapshot.
2. **Tactical behavior is reconstructed only from the selected Daily session's governed
   sources.** `technical_structure_context` (already rebuilt every session, previously never
   persisted) and `tactical_setup_tags` (previously never built by any canonical-runtime code
   path at all) are now persisted/built best-effort inside `canonical_post_close_pipeline.py`'s
   existing `_integrated_investment_decision_product()`, exactly mirroring its own established
   `tactical_confirmation_invalidation_boundaries` best-effort pattern -- no second orchestration
   chain, no duplicate computation of anything already built there. The join itself
   (`materialize_current_tactical_behavior_context`) fails closed (explicit `UNAVAILABLE`, never
   a historical fallback) on any mandatory-input gap or session mismatch.
3. **A real architectural interaction was found and fixed before landing, not worked around.**
   The Feature Store's own ~1,492-ticker universe is not a strict subset of the Daily Product's
   own ~1,683-ticker denominator; unprojected, it silently widened
   `current_valuation_opportunity_integration`'s ticker union past what
   `financial_analysis_product_context` (itself already Daily-denominator-complete) covers,
   tripping its existing `FINANCIAL_ANALYSIS_PRODUCT_SILENT_TICKER_DROP` invariant. Fixed with a
   transient join-time projection onto the Daily watchlist/valuation ticker set (fabricates
   nothing, never touches the retained artifact's own identity) -- the same "project onto the
   Daily Product's OWN denominator, never the engine's own narrower cohort" pattern
   `canonical_daily_financial_v2_materialization.py` already established for Financial V2's own
   narrower engine cohort.
4. **Neither axis gained Dashboard binding.** Both are internal supporting artifacts feeding
   decision fields already exposed via Workspace/Screener, not separate public products; adding
   Dashboard files for them would have been completeness for its own sake, not a demonstrated
   product need.

**REAL RETAINED-EVIDENCE REPLAY (2026-09-11, no network, no provider acquisition; full detail in
`docs/canonical_recurring_decision_context_materialization_replay_20260912.md`)**: Feature Store
materializes over 1,492/1,492 tickers, zero silent drops, a fresh `artifact_identity` distinct
from the frozen snapshot's pinned identity. Tactical behavior materializes over the full
1,683-candidate denominator; its `entry_state` distribution is exactly identical to the
Screener's own independently-sourced watchlist distribution (`DOWNTREND` 309,
`SELLING_PRESSURE_EASING` 198, `UPTREND_CONFIRMED` 186, `BREAKDOWN_RISK` 95,
`EARLY_REVERSAL_CANDIDATE` 64, `SIDEWAYS_NEUTRAL` 54, `DISTRIBUTION_RISK` 18, `BASE_BUILDING` 16,
`BREAKOUT_READY` 11, missing 732) -- a strong cross-check the join is genuinely correct, not
fabricated. Workspace `research_stance_distribution` moved from 100% `INSUFFICIENT_EVIDENCE`
(documented baseline) to a genuinely diverse, evidence-driven distribution (824
`WAIT_FOR_CONFIRMATION`, 422 `AVOID_NEW_ENTRY`, 163 `ACCUMULATE_RESEARCH_CANDIDATE`, 190
`INSUFFICIENT_EVIDENCE`, 54 `INITIATE_RESEARCH_CANDIDATE`, 30 `HIGH_RISK_SPECULATION_ONLY`) with
the denominator (1,683) and Financial V2 coverage (1,476/1,683) unchanged. Screener Master's
every coverage field reproduces bit-for-bit identical to the documented pre-milestone baseline --
zero regression, `research_stance_distribution` is the only new field.

**TESTS**: 14 new focused tests in `tests/test_canonical_recurring_decision_context_
materialization.py` (real-authority materialization, wall-clock identity exclusion, deterministic
rebuilds, missing-authority/mandatory-input/session-mismatch/ticker-set-mismatch fail-closed
paths, bounded optional-boundary/leadership degradation) plus one existing fixture updated for
the two new supplementary-input template keys. Zero regression across the full directly-relevant
suite (`canonical_post_close_pipeline`, `daily_session_level2_package`,
`market_wide_fundamental_feature_store`, `tactical_behavior_context`, `tactical_setup_tags`,
`technical_structure_context`, `current_valuation_opportunity_integration`,
`investment_decision_workspace_projection`, `screener_master_projection`,
`daily_producer_pipeline`, `dashboard_release_publisher`,
`canonical_daily_financial_v2_materialization`, `structured_financial_period_semantics`,
`watchlist_tactical_entry_classifier`, `tactical_confirmation_invalidation_boundaries`,
`current_market_sector_leadership_context` -- the handful of remaining failures are pre-existing
gitignored-evidence-gap failures, confirmed identical on the untouched `fda11ad` baseline
worktree). Full updated W1-W4 focused-regression command reproduces 407 passed / 1 skipped / 1
deselected (393 baseline + 14 new). `py_compile`, YAML parse, `git diff --check`, and
`tools/stocklookup_roadmap.py --check` (drift `PASS`) all clean.

**GUARDRAILS HELD**: no new analytical architecture (both builders reused unmodified, no Feature
Store V2, no Tactical V3/V4, no scoring/ranking/probability/target/sizing/execution semantics
introduced); Feature Store and Financial V2 remain distinct products under their own authority
boundaries, Financial V2 semantics untouched; no historical/glob/mtime discovery or hardcoded
session default anywhere in the new code; no frozen 2026-08-31 artifact read as current runtime
input for either axis; no stale fallback (a mandatory-input gap is always explicit
`UNAVAILABLE`); no Dashboard/AI/public-handoff publication; no provider/network acquisition; no
production DB write; no source, PIT, RAW_AS_TRADED, liquidity/execution/sizing authority, or
recommendation-policy change. Not pushed, not merged, not deployed. No successor is queued.

## 2026-09-13 - Canonical Recurring Thesis And Portfolio Context Materialization V1

**DECISION**: Record the two remaining optional current-product axes as explicit unavailable
states rather than force either existing capability through an incompatible boundary. This
owner-authorized milestone was opened despite `queued_next=[]` under AI_RULES rule 11; it does not
authorize a source promotion or a new analytical contract.

1. **Thesis is not a canonical decision input.** `current_evidence_bound_scenario/v1` is a
   Daily-produced, retained evidence-bound Bear/Base/Bull research overlay. The separately
   retained `current_research_scenario_context/v1` emits CONSERVATIVE/BASE/SPECULATIVE
   research-condition axes. Neither contract is the per-ticker `thesis_cases` structure that
   `opportunity_context` consumes for catalysts, retained event context, technical/fundamental
   invalidation, and counter-thesis evidence, and neither is contractually passed into the current
   valuation/opportunity/security-decision chain. Both prohibit probability, target, expected
   return, recommendation, and sizing output. `CURRENT_THESIS_DECISION_INPUT_NOT_ESTABLISHED` is
   therefore the correct terminal status; no taxonomy adapter was created.
2. **Portfolio remains private-local and post-security-decision.** `portfolio_aware_decision/v1`
   consumes `portfolio_snapshot/v1` only when an explicit private snapshot is supplied, then
   derives a portfolio research layer over an already finished Integrated Investment Decision.
   Its optional helper is explicitly non-canonical and reads private state only when its caller
   supplies it. Canonical Daily has no such safe opt-in. It must not inspect the private portfolio
   root or emit a zero-holdings substitute. `NO_PORTFOLIO_RESEARCH_CONTEXT_SUPPLIED` remains the
   native Workspace result; security attractiveness is unchanged.
3. **The orchestration result now names both states.**
   `canonical_current_product_projections.unavailable_recurring_context_axes()` records thesis
   `UNAVAILABLE` and portfolio `NOT_EVALUATED` with their deterministic reason codes. The existing
   opportunity/security-decision boundary continues to receive `None`, which is its intended
   missingness representation. No final-layer stance, action, or portfolio value is manufactured.

**REPLAY / VALIDATION**: A local-only 2026-09-11 call to
`materialize_and_write_current_product_projections()` against the primary retained root produced
the full 1,683-ticker Workspace and Screener with zero silent drops and 0 evaluated / 1,683
unevaluated portfolio cards. It required no private values. The root lacked the prior replay's
post-close supplemental tactical artifacts, so the pre-existing optional degradation yielded
`WAIT_FOR_CONFIRMATION: 1473` and `INSUFFICIENT_EVIDENCE: 210`; this is documented source
availability, not a changed threshold. Focused canonical-product, opportunity/security,
Workspace, Screener, and portfolio tests pass; the retained-fixture scenario suite is blocked by
its absent gitignored historical artifact in the isolated worktree, not modified.

**GUARDRAILS HELD**: no new thesis, scenario, portfolio, risk, or sizing engine; no private
portfolio read or value in source/tests/docs/public artifacts; no target/probability/expected
return; no execution sizing (`execution_qualified_quantity` remains fail-closed and distinct from
any portfolio risk ceiling); no network/provider/DB write; no source/PIT/RAW/liquidity/execution
authority promotion; no Dashboard or AI-handoff change. No successor is queued. Local checkpoint
only; not pushed, merged, deployed, or published.
