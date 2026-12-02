# Private external AI-web research observations

## 2 December DEV integration and source-unit correction

The Owner-delegated `EXTERNAL_RESEARCH_INTEGRATION_AND_DATA_CORRECTNESS_V1`
candidate is based on `4e20c640`; it does not include or change the independent
HOSE reliability checkpoint `ba569d4d`. No release is claimed.

The existing store supports a verified `base_pin` plus explicit quarantine
identities. Every unaffected prior occurrence is conserved; corrected readings
are new source-reviewed research occurrences. Versioned snapshots address the
manifest as well as row hashes so a changed disposition cannot overwrite a
previous manifest with identical row bytes. The predecessor pin/store stays
immutable, with the complete predecessor pin retained in the successor manifest.
Quarantine without a predecessor is refused. The selected pin remains hash-verified
and private.

Source-page review found ten C3 double-scaled occurrences for EVF/TCB/VCB,
including two FY2025 equity fields beyond the eight initially reported.
[Exact review](../config/external_research_c3_unit_review.json) records source
PDF hashes, page selectors, units, scope, prior identities and replacement values.
The candidate manifest quarantines all ten originals. Explicit conversion text
in a submission's locator combined with a scaled declared unit fails closed as
`UNIT_ALREADY_NORMALIZED_REQUIRES_REVIEW`; no magnitude heuristic or automatic
division repairs ambiguous submissions. Corrected source readings remain
`AI_WEB_RESEARCH_UNVERIFIED`, never canonical/official/PIT facts.

The statement-reading schema adds the already compatible comparative field
`q3_2025_parent_pat`. Optional `statement_scope` and `knowledge_available_at`
metadata are preserved when supplied, never guessed from an issuer URL. Missing
scope/knowledge-time proof remains unavailable. Other arbitrary statement lines,
issuer guidance, sector KPIs and quantified tax/NCI bridges remain unsupported.

Coverage in the retained store is independent of sidecar size. The unchanged
512-KiB cap triggers a lossless projection: `document_provenance` shares repeated
document metadata and `source_attribution` shares URL strings. References use
deterministic hash prefixes with collision checks; every observation identity,
field locator, citation and value can be restored by `expand_context`. Broken
references fail closed. `attach_private_context` hydrates the existing consumer
interfaces, preserving full URLs and provenance beside computed fields.

`coverage` explicitly counts retained, selected and omitted observations/tickers.
Omitted identities name superseded broker vintages or kinds without a context
consumer. There is no implicit relevance truncation in this candidate: all
statement, share/CA and KPI observations are represented. Mapping candidates
stay retained as nonexecutable rules; older broker vintages stay in the store.
Research conflicts remain explicit. Resolved unit warnings link the review rather
than repeat quarantined numeric values in the current context.

Measured candidate: 620 observations / 52 tickers, including all 369 staged
observations, ten replacements and 29 comparative readings. Ten old occurrences
are quarantined in the predecessor chain; 15 comparative candidates lack page
selectors and stay staged. Context is 500,576 bytes without prices and 506,741
bytes with 788 retained 2 December price envelopes; 605 observations selected,
15 explicitly omitted. Source/provenance compaction round-trips without loss.

The ten existing-schema earnings-quality leads become prospectively available
from 2 December, with their earlier supplied dates preserved in source pointers.
They produce research warnings only. They never normalize earnings or change
headline/TTM/share selection. Direct bank/forward consumer validation and the
seven-ticker retained replay are described in the
[closeout](internal/EXTERNAL_RESEARCH_INTEGRATION_20261202.md).

The remainder below records the original PR312 contract. Its 222-row measurements
are the baseline, not the candidate's measured coverage.

Task `HL-20261129-CODEX-WEB-RESEARCH-STORE`, delegated by the Head Leader on
2026-11-29. This is candidate research, not a source/capability authority promotion.
The [data-first doctrine](DATA_FIRST_DOCTRINE.md) and
[AI boundary](AI_RULES.md#ai-boundary) continue to govern.

`stocklookup_core/research/external_research_observations.py` admits the six schema
identities actually supplied: sector mappings, TTM/EPS method rules, broker
forecasts, share/corporate actions, bank KPIs and official-statement readings.
Both broker files use the same schema. Unsupported schema identities fail closed;
no company-guidance or nonrecurring-item file was present in this task's input set.
Each contract requires its exact row fields and types; numbers must be finite and
cannot be booleans. Null source values remain missing. Dates and explicit units
are validated. KPIs and statement readings are split into individually cited fields.

Every admitted observation requires its own HTTP(S) source URL. A conversation URL
is provenance, never a replacement citation. Vietstock, CafeF, FiinGroup, Simplize
and VNDIRECT dchart data surfaces are `SECONDARY_VENDOR` and their values are
rejected. Direct broker reports on VNDIRECT's research site are a different surface.
Other URLs remain `SOURCE_LINK_UNVERIFIED`; a URL alone never establishes PRIMARY
or official authority. No request/download or source-verification claim is made.

Canonical units are VND, shares, VND/share and ratios (printed percent divided by
100). Scaling uses Decimal and preserves integral monetary values exactly. Every
row retains the source field, original unit where applicable, source URL/page,
input-file SHA-256, row/occurrence locator, generator and supplied conversation
provenance. Missing conversation URLs remain null; none are invented. Repeated G1
claims remain separate source occurrences, not proven distinct executed events.

The tier is `AI_WEB_RESEARCH_UNVERIFIED`, with `NOT_PIT`, `PRIVATE_ONLY` and
`PUBLIC=DENY`. Forecasts carry `ESTIMATE_NOT_FACT`; reported KPIs, actions and
readings carry `THIRD_PARTY_REPORTED`. Candidate mappings/methods are not executable
rules. No observation is actionable, a qualified official fact or a PIT record.

The immutable store under `config/external_research_observations/<rows-sha256>/`
contains canonical `rows.jsonl` and `manifest.json`. The manifest records per-input
hashes, admitted counts and every rejection locator/reason, without rejected vendor
values. `config/external_research_snapshot.json` binds both hashes and an earliest
eligible session. Loading checks both files and each row identity/policy. Conflicting
retained bytes cannot be overwritten. The CLI `tools/admit_external_research.py`
takes explicit input/output paths and optional filename-to-conversation provenance.
It writes only the requested local outputs; there is no acquisition or runtime writer.

Forward valuation is the separate family `FORWARD_BROKER_CONSENSUS_RESEARCH`.
It never enters TTM selection, headline methods, peer cohorts, rankings or policy.
Each cohort is ticker + fiscal year, with one latest retained report per broker.
The calculator uses printed broker EPS, or explicitly labelled NPATMI divided by
that broker's printed shares if EPS is absent. Our current shares never substitute.
Printed EPS and NPATMI/share results are retained separately; differences above
1% are flagged and no adjusted/unadjusted equality is invented. An explicitly
unestablished printed EPS denominator blocks that estimate. Nonpositive EPS,
missing broker shares, future reports and reports older than 180 days block use.
Expiry is report date + 180 days, inclusive; later dates are blocked. Prices need
an exact session, VND/share unit and retained source identity. The calculator emits
median/min/max EPS and P/E, broker report dates and expiry per fiscal-year cohort.
These are descriptive research estimates, not target prices or investment advice.

The existing DEV valuation materializer attaches this family privately after
existing method/peer evaluation. Its private valuation-axis projection carries it
separately. The compact financial product attaches `bank_kpi_research_context`
beside computed feature fields, with `computed=false`, source and period; it never
changes computed values, fitness, feature authority or engine identity. Existing
public D3 projection suppresses each complete external-research subtree.

`reconcile_shares` reports explicit G1 outstanding-count differences greater than
1% against existing share gates and the V-OWNER charter/10,000 proxy. It also
compares ticker/type/ex-date against an explicitly supplied official CA pillar.
Missing pillars are unavailable, not empty. Missing G1 outstanding counts, dates
and reference inputs are reported. Listed shares, event shares and treasury
counts cannot silently become current outstanding shares. The report does not
admit G1, repair a share gate, infer an executed factor or modify any CA pillar.

All 88 W1 rules are preserved in
`config/sector_line_mapping_candidates_v1.json`, reviewed as candidates only.
The cited bank/securities parent-earnings equations are compared with importer
behavior. Other mapping disagreements are reported; aliases are not auto-activated.
Uncited/unverified candidates cannot supply authoritative mappings.

The private AI Handoff builds `external_research_context.json` from the verified
store as post-session current research, with its own content hash and a hard
512 KiB serialized cap. It contains no rejected vendor values or raw/bulk vendor
tables. Current research observations are never attached as historical sealed
evidence. An absent, corrupt, oversized or ineligible store is optional absent,
and does not invalidate Core publication. A sidecar without explicit prices retains
forward-estimate blockers; private evaluated valuation still carries its own
price-bound research family. Historical package shapes before the eligible
session are preserved.

The `external_research_store_corrective` follows `vowner_d3_wiring_corrective`.
Its exact archives, source-transition fixture and predecessor peel preserve prior
capacity receipts and E4 identity. It claims no measurement, launch or release
authority. Git-index inventory remains fail closed before HL staging of new files.
See [task evidence](internal/EXTERNAL_RESEARCH_STORE_20261129.md).
