# Vietstock automated collection and publication stop

Task `HL-20261129-CODEX-VIETSTOCK-STOP`, delegated by the Head Leader on
2026-11-29. This implements the supplied HL rights determination: automated
Vietstock collection and Vietstock-derived publication are denied. It does not
claim a new legal review or a licence. See [AUTHORITY](AUTHORITY.md).

## Collection

The single switch is `automated_collection_enabled` in
[config/vietstock_collection.json](../config/vietstock_collection.json).
Its checked-in value is **false**. Only literal JSON `true` enables collection;
missing, unreadable, invalid, string or numeric values disable it. There is no
environment, CLI or per-client override.

The shared [policy](../stocklookup_core/acquisition/vietstock_policy.py)
recognizes Vietstock source identifiers and URLs (including finance/static
subdomains). RSS, official-document/route adapters and bounded source probes
admit the initial URL and each redirect before sending the next request. A stop
returns an empty body or a source-local unavailable disposition with reason
`VIETSTOCK_AUTOMATED_COLLECTION_DISABLED_TERMS_OF_USE`. No retry, alternate
provider, credential request or Daily launch is used to recover that source.
Independent sources retain their existing routing and authority.

The Owner's canonical Daily selects `run_canonical_daily_operation` before the
legacy RSS steps. It does not run a Vietstock financial client or the RSS sync.
The legacy noncanonical pipeline/scheduler and direct `news_sync.py` calls share
the guarded RSS implementation. No installed Windows tasks were inspected or
changed; the repository's capture-only scheduled tool has no Vietstock source.

## Retained evidence and downstream views

Retained raw files, manifests, databases and completed-session artifacts are
never deleted, relabelled in place, rewritten or made writable by this control.
Restricted local research views carry
`LOCAL_READ_ONLY_RESTRICTED_NO_PUBLICATION`. A restricted source in an output
view is `UNAVAILABLE`, carries the exact collection-stop reason, and has
`replacement_provider: null`. Collection permission does not open publication.

The news CSV export, news ticker mapping, AI news prompt and DataHub exclude
restricted rows without deleting the database/CSV input. Previously built
Consumer context packages are withheld on re-export. Structured financial
Daily/AI projections publish only an unavailable envelope. The handoff builder
also checks core, previous-session and optional artifacts, so a replay cannot
reintroduce an old restricted bundle. A tainted artifact is replaced **in the
publication package only** with a status-only view, whose bytes/hash differ
from the retained original; it does not reuse the source artifact identity.
The package lineage records withheld filenames. Unrestricted package bytes are
unchanged.

Dashboard publication copies and final allowlisted JSON/JS/Markdown artifacts
receive the same status-only treatment before egress. JSON status replaces all
original values; JS retains only its fallback global and status; Markdown is
status-only. Raw evidence is not a publication destination. The old VCB mirror
document is also denied by retained hash when its record omitted the hosting
URL; an independently acquired official copy needs its own recorded route and
rights. Hash equality alone supplies neither provenance nor a licence.

These controls govern future builds/replays. This edit-only task neither
changes nor removes historical local/remote publications, and does not claim
to recover missing lineage from an unattributed historical narrative. Such a
surface requires HL review before republication. Source attribution must be
preserved; removing it cannot establish independent provenance.

## Re-enable after a licence

The Owner supplies the licence/consent. The HL records its permitted endpoints,
automated uses, retention and target surfaces and reviews the implementation
against that scope. If collection is covered, change the existing JSON switch
to literal `true` in a reviewed change; restore `false` for immediate rollback.
Run offline switch/redirect/retention regressions and the required native
release checks. The Owner keeps the next Daily launch.

This switch grants **collection only**. Publication remains withheld, even with
the switch true. Releasing retained or newly licensed content to Consumer, AI
Handoff or Dashboard needs a separate scope-specific rights implementation and
HL review; there is no second distribution switch or implied licence grant.

## Validation and release

Offline regressions are in
[test_vietstock_collection_stop.py](../tests/test_vietstock_collection_stop.py).
They cover default/invalid/missing config, disabled adapters and redirects,
licensed collection without publication permission, retained-byte preservation,
news/financial/Consumer/handoff/Dashboard degradation and independent official
provenance. No test launches Daily or calls a provider.

The delegated interpreter's pytest attempt was blocked at shared fixture setup:
`run_owner_daily.bind_active_workspace` rejected this DEV checkout as not the
active production writer. No test body ran; the guard was not bypassed. See the
[task inventory and digest report](internal/VIETSTOCK_COLLECTION_STOP_20261129.md).
Capacity receipt and preflight test remain untouched. HL must chain any capacity
compatibility corrective after `governance_rebaseline_corrective`; this task
provides changed pinned paths and LF SHA-256 values, not a capacity approval.
