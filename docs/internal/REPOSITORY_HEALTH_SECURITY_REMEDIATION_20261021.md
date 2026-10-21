# Repository health and security remediation — local implementation

Owner scope: `STOCKLOOKUP_REPOSITORY_HEALTH_AND_SECURITY_REMEDIATION`.
Baseline: Producer `de90c6b94c7bb2377bedd7e2a1c809498d22926a` (PR175).
This is a local development checkpoint; no source release or production run occurred.
The native roadmap, analytical authority and sealed October 19/20 sessions are unchanged.

## Delivery size and compatibility

The existing Daily launcher first seals Producer artifacts, commits the governed
session registry, publishes Dashboard from the retained operation, then publishes the
private AI handoff and verifies its remote receipt. Consumer validates the qualified handoff. Dashboard companions
carry that lineage; Pages deployment waits for Dashboard CI and verifies served bytes.
These paths are coordinated, not permission to reconstruct sealed data from public copies.

`workspace_public_read_model.build_public_read_model` retains its default v1 behavior.
The new `slim_detail=True` emits `workspace_detail_shard/v2`, omitting exactly
`why.financial_analysis.compact`. Every other card field, all 1,683 tickers, status,
supporting fields and source identity remain. Each v2 shard declares the omission and
the immutable Producer workspace as the retained full source. This is a presentation
projection; its identity is not a claim that it contains the whole source payload.

The public publisher uses v2 only when the target checkout's bounded
`config/public_artifact_contracts.json` advertises support. Missing capability keeps v1;
malformed capability fails validation. The Dashboard reader accepts both versions and
retains session/identity rejection. Source evidence, handoff transport hashes and old
Git artifacts are not altered. Recover the full field from the already-retained
Producer workspace selected by source identity; old v1 Git commits remain accessible.

Rollout order after separate source-release authorization: validate/release the
Dashboard reader and capability first, then Producer. The next authorized publication
uses v2 and its usual new asset-version tokens. Until then production remains on v1.
Rollback: revert the capability declaration to v1 before the next publication; the
Producer v1 implementation remains available. No existing public artifact is deleted
as part of this remediation.

Read-only shadow validation over the current 25 public v1 shards proved 1,683 identical
rendered decision cards, unchanged index cards and all other full-card values:

| Artifact | Current bytes | Candidate bytes | Saved per publication |
| --- | ---: | ---: | ---: |
| Detail shards | 124,396,606 | 50,380,009 | 74,016,597 |
| Screener JSON | 7,683,611 | 5,737,300 | 1,946,311 |
| Total | 132,080,217 | 56,117,309 | 75,962,908 |

Screener transport compaction changes whitespace only. Full source bytes, canonical
content identity and JS fallback values are preserved; repeat publication is a no-op.
The saving describes logical payload/new blob size, not compressed Git pack savings.
Historical Git history is untouched. Handoff remains about 30.46 MB of new endpoint
blobs for the observed latest session; no handoff migration is claimed.

`tools/check_git_artifact_budget.py` is advisory in existing Producer and Dashboard CI.
It reads two Git trees, caps the inventory at 10,000 entries, reports unique new endpoint
blobs and net tree size, and warns at 50 MiB/file, 200 MiB/new blobs or 1 MiB of new
documentation/operational evidence. Missing history is a warning, never a false PASS.
It excludes compressed-pack and intermediate-commit claims. Delivery budgets also report
40 MiB/handoff and 200 MiB/Dashboard, outside sealed content identities; they never
change Daily success/fail-closed authority gates. Duplicate previous-session blobs are
already deduplicated by Git and are not counted as new storage savings.

## Security and dependency changes

- `certifi` 2026.7.22 → 2026.10.19 in the existing exact core constraints, for
  [GHSA-6q48-6c7w-9gw2](https://github.com/advisories/GHSA-6q48-6c7w-9gw2)
  / `PYSEC-2026-4320`. The isolated pinned-closure audit is clean after the update.
- Optional Anthropic is bounded to the installed/reviewed `0.116` API series rather
  than resolving across major SDK versions. No live provider/API test occurred.
- Consumer gets a pinned pytest runner and constrained transitive test closure.
- All 19 action references in the four relevant workflows use verified immutable
  SHA references with readable version comments. Existing permissions/triggers and
  Pages exact-source CI gates remain. The launcher manifest records the reviewed
  workflow bytes, rather than weakening its checksum guard.
- Credential and source-backup defaults use the current user's home; existing explicit
  paths and environment overrides win. No real credential file was opened. The public
  owner-focus file explicitly identifies a research watchlist, not holdings; its active
  consumers require the file, so it remains. Historical path metadata remains in Git.

## Bounded numerical corrections

- Explicit PIT vintages no longer use an earlier declaration to bypass a later
  evidence publication date. Unknown/malformed publication metadata fails closed.
  Date cutoffs include the Vietnam civil day; date-only publication cannot prove
  same-day intraday knowledge. Offset-bearing timestamps compare as instants.
- Explicit price anchors exclude later price rows and later ex-date adjustments.
- Non-cash factors preserve fractional entitlement terms instead of truncating them;
  boolean/non-finite/overflowing numeric ratios are rejected.

These corrections do not qualify a corporate-action chain, raw-as-traded history,
PIT backtest or execution. Those evidence/authority gates remain blocked. Existing
historical artifacts are not regenerated. `vn_time` already specifies the Vietnam
zone and documents that civil days do not establish trading sessions; no change needed.

## Remaining owner gates

GitHub's current Producer safety ruleset blocks branch deletion and non-fast-forward
updates with no bypass actors. Consumer/Dashboard lack equivalent rules. Security
scanning, push protection, Dependabot updates/alerts and read-only Actions defaults
were already enabled on all three public repositories; no open secret/dependency
alerts were returned. No remote setting was changed.

Direct main pushes exist in the Daily registry and Dashboard publishers. Requiring
PRs or pre-push CI checks on those branches now would break publication. Exact owner
ruleset proposals and repository measurements are preserved in the local consolidated
handoff; activate only after corresponding owner authorization and publisher routing
qualification. No bypass identities are proposed. All repositories remain public.

All 182 Producer branches and PR167–169 remain. No branch deletion, PR closure,
history rewrite, production storage migration, push, merge, deploy or paid service
creation occurred. The separate recovery shadow and its retained evidence are untouched.

## Integration and release readiness — existing remediation scope

Remote main remains `de90c6b94c7bb2377bedd7e2a1c809498d22926a`; the original
`a96b2fc6` remediation is its direct child. Consumer `10313a7` and Dashboard
`51dfd96` likewise directly extend their unchanged remote mains. Original branches
and commits remain preserved; isolated `release/repository-remediation-20261021`
branches carry the review candidates. No rebase or cherry-pick was needed.

Integration hardening rejects capability versions encoded as a string, object or
null instead of the required list, and rejects integers outside float range without
raising from the ratio guard. Valid factor formulas and normal fixture outputs remain
unchanged. The Daily-order paragraph above is corrected to match the existing launcher.

Release validation: 234 focused Producer tests passed (1 platform skip), 108 structural
and canonical-operation tests passed (2 retained/provider deselections), 66 Consumer
tests passed (19 optional skips), and all 23 current Dashboard workflow test commands
passed. Pinned dependency audits are clean; the CPython 3.13 installed tier verifier
passes. Consumer Python 3.11 wheel resolution passes; actual 3.11 execution remains
part of hosted CI after an authorized push.

The shadow repeats the measured 75,962,908-byte payload saving. All 1,683 decision-card
HTML outputs and T0 candidate exports match v1. The omitted compact field matches the
retained sealed workspace for all 1,683 cards; the existing handoff binds that sealed
identity to the current presentation identity. Full evidence and historical artifacts
remain unchanged. This measures logical payload, not compressed Git pack growth.

Disposition: `READY_FOR_OWNER_RELEASE` locally. Release Dashboard reader/capability
before Producer; Consumer is independent. Hosted candidate CI, push/merge/deployment,
production environment updates and any publication require separate owner authorization.
No branch-protection setting is changed: strict PR/check requirements would still reject
the existing direct-main Daily publishers. Existing baseline fixture/path failures are
recorded in the consolidated local handoff and are not hidden by changing production guards.
