# AI authority and safety rules

Head Leader and Integration Owner are transferable Owner-appointed roles. Exactly one
Integration Owner is bound by native state at a time; succession uses the existing
`--transfer-integration-owner` mechanism, preserves prior lanes/checkpoints/leases/history,
and binds the successor to the same authority and safety contracts. The current binding is
read from the live coordinator, never from a dated note; past appointments (for example Codex on
2026-12-04) are history. Role model: [ACTIVE_STATE](ACTIVE_STATE.md) section 1, "Role binding".

## Bootstrap and authority

1. Implementation agents execute only their admitted scope. For a normal bounded milestone, read the active set in
   [AGENTS.md](../AGENTS.md) "Reading contract" in full (AGENTS, [ACTIVE_STATE.md](ACTIVE_STATE.md),
   [CAPABILITIES.md](CAPABILITIES.md), [AUTHORITY.md](AUTHORITY.md), [DAILY_PIPELINE.md](DAILY_PIPELINE.md),
   [ROADMAP_CURRENT.md](ROADMAP_CURRENT.md)), then only the contracts/sections/files the milestone directly
   needs, plus relevant code/tests. `STATE.md`, `DECISIONS.md` and `ROADMAP.md` are preserved history, not
   mandatory full reads ([HISTORICAL_INDEX.md](HISTORICAL_INDEX.md)).
2. Do not scan all handoffs, all decisions, or the full roadmap by default. Full authority
   refresh (the active set plus the relevant historical sections of STATE, ROADMAP, DECISIONS, AI_RULES and
   the current handoff) is only for architecture/program-priority/governance/authority changes, a new major
   program, stale/ambiguous/conflicting state, or an owner-requested rebaseline.
3. **Authority by domain** (the same rule as in [AGENTS.md](../AGENTS.md) "Reading contract" and
   [ACTIVE_STATE.md](ACTIVE_STATE.md); no new authority layer): milestone execution state is
   `ROADMAP_STATE.json` queried with its tool (rule 11); capability semantics are the controlling contract and
   its code/tests; the compact current-state docs are navigation views that add no authority and yield to those
   two; `STATE.md` / `ROADMAP.md` / `DECISIONS.md` are preserved history, rationale and recorded invariants,
   not the default current-state source. Do not reconstruct authority from chat memory. If a prompt
   conflicts with state, identify it; the recorded standing delegation supplies Owner direction
   for routine engineering. The HL corrects contracts/code/tests and compact views together;
   ask the Owner again only for the reserved decisions in rule 4.
4. The Owner's 2026-11-29 `PRODUCT_COMPLETION_AND_EXECUTION_AUTONOMY` delegates routine
   engineering to the Owner-appointed Head Leader: roadmap, sequencing, architecture,
   implementation, agent assignment, milestones, code, config, contracts, docs and reasonable
   trusted dependencies in suitable environments. It also authorizes commit, push, PR, merge,
   release, guarded Production ff-only and activation of accepted research within granted
   data rights. No per-item Owner approval is needed. Delegates stay within their task scope.
   `READY_FOR_NEXT_MILESTONE` does not itself start work: the HL decides and records native admission.

   Exact-head review/CI, post-merge CI verified `completed|success` immediately before native
   release, protected registry/freeze/WIP preservation, full-delta review, ff-only ancestry,
   valid preflight/capacity pins and frozen-identity/source-transition chains remain mandatory.
   No running Daily/PIT/runtime writer during Production update; record before/after heads
   and checks, stop on conflicts, and never bypass guards or mandatory tool confirmations.
   Do not change global Python or the Production environment without need.

   Ask the Owner only for cost/purchases, licences or information only the Owner holds,
   expanded computer/account/security access, investment goal/risk changes, or irreversible
   or out-of-scope actions. Real trading stays with the Owner; Daily starts as [AGENTS](../AGENTS.md) "Daily launch" says. Continue independent
   work when blocked. See [AGENTS.md](../AGENTS.md) and the dated [decision](DECISIONS.md#2026-11-29--product-completion-and-execution-autonomy-d3d4d5d6).

4a. `docs/NORTH_STAR.md` is strategic product/program intent, not execution authority. Read it only
    for architecture, program-priority, product-roadmap, or owner rebaseline work. Do not load or
    paste it into normal bounded milestone prompts. Milestone execution state is governed by
    `ROADMAP_STATE.json` and capability semantics by the controlling contracts (rule 3); `STATE.md`,
    `ROADMAP.md` and `DECISIONS.md` remain preserved history, rationale and recorded invariants.
    `NORTH_STAR.md` never overrides any of them or this file. Analytical reference frameworks it names (for example CFA/CMA-style
    concepts) guide method design only and are never an authority layer, engine or score.

## Market-data doctrine

5. **MARKET-WIDE INGEST-FIRST:** retain immutable, provenance-bearing raw observations before
   semantics are complete. `SUPERSEDED_AS_DEFAULT_WORKFLOW`: whole-ticker qualification before raw
   ingestion. Historical ticker cohorts are golden/regression evidence, not a default work queue.
6. Qualification is field/feature/use-case level. `UNKNOWN` is not rejection: preserve raw data
   and provenance, mark the affected semantic unknown, and fail closed only where it is required.
   Never turn a missing debt field or an unqualified price basis into global ticker rejection.
7. Feature/strategy use must declare accepted feature status, method, quality, provenance,
   freshness, PIT semantics, price/share basis, blockers, lineage, and sector/instrument
   applicability. Python/deterministic engines own formalizable calculations and eligibility.
8. DNSE/Livespeed remains primary; EODHD stays rejected and Vnstock runtime retired. The HL
   verifies provider terms and sets rights per target surface (local research, private Consumer,
   private AI Handoff, public Dashboard). Retention is not distribution; never invent grants.
   A restricted surface does not block permitted surfaces or unrestricted sources. Ask the Owner
   for contracts, accounts, licences or purchases. Do not reopen arbitrary evidence cohorts or
   ticker-by-ticker qualification merely to increase coverage.
9. Price basis, volume basis, current shares, corporate-action timing, and PIT remain persistent
   blockers only for dependent features. Resolve price basis at dataset/provider-contract/
   representative-cohort/corporate-action level; never fabricate or over-generalize a verdict.
10. Do not enable valuation, ranking, recommendations, sizing, execution, or backtesting from
    unqualified inputs. A fallback is a separately named `DERIVED_PROXY`, never an exact canonical
    metric.

## D3 research authority and data rights

`PROVIDER_RESEARCH`, `QUALIFIED_OFFICIAL` and `PIT_HISTORICAL` are distinct use tiers;
see [AUTHORITY.md](AUTHORITY.md). Provider financial data may support Current Research
valuation and analysis beyond P/E when semantics, provenance, freshness, reporting period,
calculation basis and DATA RIGHTS for the target surface qualify. A provider research result
does not become official or PIT. Historical-PIT limits block only PIT-dependent use.
Vietstock/CafeF automation and external-AI upload of Vietstock-derived data/documents remain
prohibited unless applicable rights are verified; retain existing evidence restricted.

## Evidence and semantic discipline

- Separate source discovery from authority promotion: retain first-party raw
  data whenever its route contract supports acquisition, then qualify each
  identity/semantic/use-case independently. Search helpers are `LOOKUP`, not
  `UNIVERSE_ENUMERATION`; terminal source conclusions must record the adjacent
  source surfaces checked and a concrete reopening gate.

- `documented_verified` is the only tier that can speak for a source. An
  `empirically_deduced` verdict is provider-, field-, ticker-, and window-scoped; preserve its
  methods, alternatives, falsifications, retained artifacts, timestamps, and scope limits.
- To test event-time rewriting, retain a snapshot from before the event. Two post-event snapshots
  measure only post-event stability; re-requesting an old post-event window is not a substitute.
- A ratio constrains only the ratio. Do not invent absolute terms without an independent anchor.
  A cross-provider magnitude anchor carries no composition, adjustment, or authority claim.
- Whole-window claims require `coverage_state = complete`. Otherwise expose
  `observed_rows_only`, covered/excluded sessions, and no imputation. Keep field-omitted,
  present-null, real-zero, malformed, and missing-row states distinct.
- Correlation is an observed association, not a causal explanation. Trace an actual data path
  before writing a consumer/capability contract; record absence when no consumer exists.
- Consumers pass through Producer verdicts. They may narrow a verdict but never widen it or drop
  a required warning.

## AI boundary

AI may research semantics, extract candidate evidence, explain deterministic outputs, identify
counter-theses, and surface anomalies. AI may **not** invent facts, convert `UNKNOWN` to
`QUALIFIED`, fabricate values/target prices/probabilities, infer source semantics from labels, or
override deterministic risk gates. Strategy/portfolio/dashboard output must preserve the source
status and lineage that bounds it.

## Roadmap execution authority

11. `docs/ROADMAP_STATE.json` is the machine-readable roadmap EXECUTION-STATE authority
    (current/active/next/blocked/deferred/superseded milestone sequencing and Git-checkpoint
    verification), queried via `python tools/stocklookup_roadmap.py` (`--check`,
    `--can-start MILESTONE_ID`). No new roadmap milestone may start unless it reports
    NEXT/ALLOWED or the HL records native admission/override under the standing delegation
    in rule 4. Preserve the CLI's existing receipt and override fields; copied state, a Git
    commit or a completed dependency alone never grants admission. A refused guard is a blocker,
    not permission to bypass it.
    It governs milestone execution state only; it does not restate or override the technical content, rationale
    or recorded invariants of `docs/ROADMAP.md`/`docs/STATE.md`/`docs/DECISIONS.md`.

11a. HL-admitted [development lanes](parallel_domain_development_control_plane_v1_contract.md)
     may coexist only under native admission, disjoint file/domain ownership and one
     integration coordinator in the same ROADMAP_STATE. Shadow/research/reviewer work
     is not release or runtime authority. Shared files require integration ownership;
     merge/publication and the single production writer remain separately gated.
