# Repository guardrails

Head Leader and Integration Owner are transferable Owner-appointed roles (exactly one Integration Owner is
bound by native state; succession uses `--transfer-integration-owner` and preserves lanes, leases and history).
Read the live coordinator for the current Integration Owner. Daily starts by the Owner's click or the qualified schedule only (see "Daily launch").

**New here? Owner direction of 2026-12-27:** a private research assistant for one investor. It must say, in plain
Vietnamese and in minutes, what matters today, whether a company is cheap, whether to buy, wait or avoid, and what would
change that view. Read [the goal](docs/PRODUCT_NORTH_STAR.md), then the phases and their status (item 6 below).
Conclusions come before new indicators, data or frameworks. The public Dashboard gets fixes only.

## Reading contract — start here

Ordinary work runs `python tools/stocklookup_roadmap.py --check --json`, then opens the relevant entry below. The navigation set remains, in this order:

1. This file (`AGENTS.md`).
2. [`docs/ACTIVE_STATE.md`](docs/ACTIVE_STATE.md) — what is true now: gate, launch conditions, blockers, next action.
3. [`docs/CAPABILITIES.md`](docs/CAPABILITIES.md) — every capability's status, contract, authority and blocker.
4. [`docs/AUTHORITY.md`](docs/AUTHORITY.md) — who may speak for what, with the controlling contract.
5. [`docs/DAILY_PIPELINE.md`](docs/DAILY_PIPELINE.md) — what runs Daily, in order.
6. [`docs/ROADMAP_CURRENT.md`](docs/ROADMAP_CURRENT.md) — NOW / NEXT EVIDENCE GATE / AFTER / LATER.
7. Only the specific contract, code and tests the task names (`docs/*_contract.md`, relevant modules).

`docs/STATE.md` (~920 KB), `docs/DECISIONS.md` (~1 MB) and `docs/ROADMAP.md` (~300 KB) are **preserved
history and deep-reference sources, not mandatory full reads and not the default current-state source**.
Search them with `git grep` when a task needs the history of one thing; see
[`docs/HISTORICAL_INDEX.md`](docs/HISTORICAL_INDEX.md). A task that changes authority, history-sensitive
semantics or a machine-parsed file may read the relevant historical sections in full. Do not ignore them
entirely, and never edit them without checking the consumers listed in the index.
`docs/ROADMAP_STATE.json` (~540 KB) is machine state: query it with `python tools/stocklookup_roadmap.py`
rather than reading it whole.

**Authority by domain** (one rule, no ladder and no new authority layer; identical in `docs/ACTIVE_STATE.md`):
- *Milestone execution state* (current / queued / blocked / startable, checkpoint verification):
  `docs/ROADMAP_STATE.json`, queried with `python tools/stocklookup_roadmap.py` (AI_RULES rule 11).
- *Capability semantics and authority limits*: the controlling contract (`docs/*_contract.md`, cited in
  `AUTHORITY.md`) and the code and tests that implement it.
- *Compact current-state docs* (`ACTIVE_STATE`, `CAPABILITIES`, `AUTHORITY`, `DAILY_PIPELINE`,
  `ROADMAP_CURRENT`): maintained navigation views of the two items above. They add **no** authority; if one
  disagrees with the first two, the first two govern and the view is corrected in the same change.
- *Preserved `STATE.md` / `ROADMAP.md` / `DECISIONS.md`*: history, rationale and recorded invariants; not the
  default current-state source. A compact view never overrides a recorded invariant: surface the conflict
  and obtain an explicit owner decision.

Routine conflicts: the recorded 2026-11-29 standing delegation (below) makes the HL the deciding Owner voice; ask the Owner only for reserved decisions.

Chat memory and an agent's own recollection are **never** project authority. When you change current state, update `ACTIVE_STATE.md` (and the capability/pipeline files if they change) in the same change.

## Current direction

The Owner's 2026-12-27 phases in [ROADMAP_CURRENT](docs/ROADMAP_CURRENT.md) set the priority: a light automatic Daily and one
company (HPG) analysed end to end, then sector by sector. The native roadmap supplies current/queued state; completed records remain preserved. The Head Leader selects and
natively admits work under the standing delegation below; queued work never starts itself. Historical completions and supersessions are preserved in
[the original direction section](docs/archive/agent_bootstrap_context_20261014.md), outside ordinary bootstrap.

The architecture remains market universe → immutable raw lake → canonical/semantic/PIT →
feature-level measurements and eligibility → strategy policy → portfolio/risk → AI research
and human decision. Feature engines own measurements; strategy owns thresholds and policy.
See [the product feature spec](docs/ANALYTICS_AND_DECISION_FEATURE_SPEC.md).

Current Research is separate from Audit/PIT/Exact Mode. Missing audit authority blocks the
dependent exact use. Research proxies retain method, provenance, fitness and limitations;
never infer currency/scale, compatible units, PIT or execution authority. Peer methods/scopes
must be comparable; technical structure is deterministic inference, not institutional-flow proof.
Do not open specialist micro-milestones unless they directly block the core analytical product.

Capability-first acquisition, preserved raw evidence, and use-scoped qualification remain
binding. Provider parity is optional; retain existing evidence and route each capability to
sources that actually expose it. The doctrine below governs; no universal scoring system
or independent authority layer is introduced.

## Stable project doctrine

[`docs/DATA_FIRST_DOCTRINE.md`](docs/DATA_FIRST_DOCTRINE.md) is the stable owner doctrine for
Stock Lookup. It defines the non-negotiable direction:

`ACQUIRE BROADLY → PRESERVE RAW → EXTRACT → UNDERSTAND → CANONICALIZE → LABEL FITNESS FOR USE → DETERMINISTIC ANALYSIS → AI RESEARCH → HUMAN DECISION`.

`docs/STATE.md`, `docs/ROADMAP.md` and `docs/DECISIONS.md` are the preserved narrative (recorded
invariants, sequencing history and implementation rationale); current state is read through the Reading
contract and its **Authority by domain** rule. None of them, and no compact current-state doc, may silently
redefine the doctrine. If current operational state appears to conflict with the doctrine, surface the conflict
instead of following the most recent technical thread by inertia.

The doctrine also establishes capability-first source routing: DNSE/Livespeed is the primary
market-data direction, FHSC may supply complementary capabilities, and overlapping DNSE/FHSC
claims should be used for cross-validation rather than artificial provider-parity requirements.
Approved agents may use bounded online discovery/extraction when the task permits it, but retained
source evidence—not AI-generated text—is factual authority.

## Default lightweight bootstrap

For a normal bounded implementation milestone:

1. Run `python tools/stocklookup_roadmap.py --check --json`; when an Owner-designated coordinator exists, pass its exact `--state-file` and your `--repo`. Copied state grants no lane admission. `GIT_NOT_CHECKED` is not a live Git pass.
2. Read the authority section of this file. Use the reading contract above.
   Read [`docs/DATA_FIRST_DOCTRINE.md`](docs/DATA_FIRST_DOCTRINE.md) when the task touches evidence or authority.
3. Open `STATE.md`, `DECISIONS.md`, or `ROADMAP.md` only for a heading the JSON or the task names.
   `python tools/handoff.py` skips those files; `--historical` reads them.
4. Do **not** read `STATE.md`, `DECISIONS.md` or `ROADMAP.md` in full, and do not scan all handoffs, all
   decisions, or the full roadmap, by default.

Perform a full authority refresh (the active set **plus** the relevant historical sections of `STATE.md`,
`ROADMAP.md`, `DECISIONS.md`, `AI_RULES.md` and the current handoff) only when changing architecture, program
priority, governance, or authority; entering a new major program; promoting/demoting a source or
capability; resolving a conflict with/staleness in the active set; finding contradictory repository
docs; or when the owner explicitly requests a rebaseline/governance audit. A new session, a new
agent, or a normal bounded milestone is not by itself a trigger.

Operations reviews, handoffs and historical roadmaps are evidence/reference, not competing current authority.

## Standing execution authority — 2026-11-29

Owner directive `PRODUCT_COMPLETION_AND_EXECUTION_AUTONOMY`, recorded in
[DECISIONS](docs/DECISIONS.md#2026-11-29--product-completion-and-execution-autonomy-d3d4d5d6),
supersedes conflicting per-item approval rules, including historical instructions.
The Owner-appointed Head Leader decides roadmap, sequencing, architecture, implementation,
agent assignment, milestones, code, config, contracts, docs and reasonable dependencies
from trusted sources in suitable environments. Delegates execute only their admitted scope. Head Leader is an Owner-appointed role, not permanently attached to an agent.
The HL commits, pushes, opens PRs, merges, releases and performs guarded Production ff-only;
accepted research capabilities may be activated within granted data rights. This standing
delegation supplies authorization; native admission and exact evidence remain required.

Keep exact-head review/CI and verify post-merge CI `completed|success` immediately before
native release. Preserve protected registry changes, session-input freezes and WIP; stop on
conflict. Production ff-only requires ancestry, review of the full delta, valid preflight,
capacity pins and frozen-identity/source-transition chains, no running Daily/PIT/runtime
writer, and recorded before/after heads/checks. Never bypass tool confirmations or guards.
Dependencies do not justify global Python or Production-environment changes without need.

Ask the Owner only for cost/purchases, licences or information only the Owner holds,
expanded computer/account/security access, investment goal/risk changes, or irreversible
or out-of-scope actions. Real trading stays with the Owner. When blocked,
continue independent work; report the exact blocker. No fabricated rights or evidence.

## Daily launch

- Two starters are allowed: the Owner's click on the Desktop `Stock Lookup Daily.cmd`, and one Windows task at 16:15
  Vietnam time on trading days, which calls that same launcher. The Owner authorized the task on 2026-12-27, to be
  switched on by the Head Leader once its safety is shown. Its present state is in [`docs/ACTIVE_STATE.md`](docs/ACTIVE_STATE.md) section 2.
- An agent never starts Daily by hand, from a wrapper, test or recovery command, and never reruns PIT, overwrites a sealed
  session or repeats a completed Daily. The click stays as the fallback.
- Host-preflight conditions and the RAM-headroom rule are unchanged. Never lower memory thresholds, change pagefile
  policy, close the Owner's applications or delete data to pass them.

## AI context hygiene

- **No recursive `operations-review/` scan** by default; read **exact evidence paths only** when required.
- **Source placement:** implementation in `stocklookup_core/`, reusable tools in `tools/`; no root helpers. CI enforces `config/repository_layout.json`; root exceptions need a reviewed compatibility reason.
- **Temporary helpers:** outside repo or in `.stocklookup/scratch/`.
- **Single production workflow:** `stocklookup.ps1 daily` and the Desktop launcher call the same workflow; add no other entrypoint.
- **No blanket scans:** use [`docs/SYSTEM_MAP.md`](docs/SYSTEM_MAP.md) rather than scanning all handoffs/decisions/tests.
- **Edit over proliferate:** edit an existing capability module unless a distinct contract boundary exists.

## AI commit attribution

Add a `Co-authored-by:` trailer only to commits whose content an AI actually helped write. Never add one for review-only, research-only or relayed work. Never create empty or cosmetic commits for attribution, and never rewrite history or force-push to add or remove trailers.

| AI | Trailer (exact form, one per line in the final trailer block) |
| --- | --- |
| Claude (Anthropic) | `Co-authored-by: Claude <noreply@anthropic.com>` → GitHub `claude`; a model name is fine, e.g. `Claude Opus 5.5` |
| Codex (OpenAI) | `Co-authored-by: Codex <noreply@openai.com>` → GitHub `codex` |
| GitHub Copilot | `Co-authored-by: Copilot <198982749+Copilot@users.noreply.github.com>` → GitHub `Copilot` (bot); omit it when Copilot itself is the commit author |
| Google Antigravity / Gemini, Grok (xAI) | No trailer: no official GitHub identity. Record real contributions in the README section "Đóng góp của AI". |

Never invent addresses (for example `grok@x.ai`, a Google address, or a name without an email): GitHub can attach an unrelated person's account to the commit.

## Repository boundaries

### First-party source-route qualification

Classify each source surface by role (universe enumeration, lookup, issuer detail, disclosure index, event calendar, attachment, bulk download) before concluding. Inspect bounded adjacent first-party surfaces before closing a source family. Retain supported raw observations with route provenance, then resolve/promote each use-case authority fail-closed; search/autocomplete is never universe-enumeration evidence. Upstream parent metadata proves provenance only via exact linkage. Closures name sibling surfaces checked and reopening evidence.

Implementation agents execute only their admitted scope. Producer owns raw-source contracts, canonicalization, and artifact authority. For cross-repo tasks, read the sibling guardrail and Producer active set (`docs/ACTIVE_STATE.md` + named contract); never reconstruct truth from chat memory or old handoffs.

- Work only inside this repo unless explicitly given another workspace; use `STOCK_LOOKUP_RUNTIME_ROOT` (never hard-code runtime paths).
- Keep repo docs portable (relative links only); machine-specific steps go in local operator docs.
- Never edit databases, generated artifacts, backups, credentials, or deploy outputs unless requested.
- Preserve raw observations/provenance when semantics are unknown; mark `UNKNOWN` and fail closed only where required.
- DNSE/Livespeed stays primary; EODHD rejected and Vnstock runtime retired. The HL decides source routing within verified rights and access; new cost, licences or access need the Owner.
- Internal records: [`docs/internal/`](docs/internal/); decision archives: [`docs/archive/decisions/`](docs/archive/decisions/).
