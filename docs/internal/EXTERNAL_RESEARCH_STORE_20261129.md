# External AI-web research store — 2026-11-29

Task `HL-20261129-CODEX-WEB-RESEARCH-STORE`, delegated by the Head Leader.
Edit-only DEV base `c9fba8c70c3bf5a51256248dfec72dd6bf04e44c`.
No source-repository Git writes, branch changes, agents, acquisition, Daily launch,
Production/runtime writes, deployment or credential access. Native admission,
staging/review and release remain the HL's work.

Implementation and boundaries: [contract](../external_research_observations_contract.md).
Full rejection locators/reasons, forward blockers and reconciliation diagnostics:
[machine-readable task report](EXTERNAL_RESEARCH_STORE_20261129.json).

## Admission

Seven supplied result files use six schema identities. Counts below are normalized
observations, not tickers: individual KPI/statement fields and share/event claims
are independently source-bound. Null values are not observations. Every admitted
row remains AI_WEB_RESEARCH_UNVERIFIED, NOT_PIT, PRIVATE_ONLY, PUBLIC DENY.

| Input | Admitted observations | Rejection entries |
|---|---:|---:|
| C1 broker forecasts | 22 | 5 |
| C2 bank KPIs | 103 | 0 |
| C3 official-statement readings | 29 | 3 |
| G1 shares/corporate actions | 45 | 9 |
| W1 line-mapping candidates with URLs | 11 | 77 |
| W2 TTM/EPS method rules | 0 | 9 |
| W3 broker forecasts | 12 | 2 |
| Total | 222 | 105 |

By schema: broker forecasts **34**, bank KPIs **103**, statement readings **29**,
share/CA observations **45**, mapping candidates **11**, TTM/EPS method rules **0**.
All 88 W1 candidates are separately retained in the reviewed candidate table;
77 missing source URLs are excluded from the admitted observation store. W2's
nine textual citations contain no source URLs; none is admitted as an executable
or authoritative method. No guidance/nonrecurring result file was present.

Rejection reasons: `SECONDARY_VENDOR` **7**, `SOURCE_URL_MISSING` **86**,
`NO_SOURCED_OBSERVATION` **12**. The latter covers nine G1 ticker placeholders
and three entirely empty C3 readings; unknowns are not converted to zero.
The seven vendor-sourced forecast rows are C1 FPT/DGC/MWG/VIC/ACB and W3 SSI/PAN.
Six link to Vietstock, one to CafeF. Their values do not enter the store or handoff.
The report records each filename, zero-based row and URL/reason.

Pinned rows SHA-256:
`875e33ca735e484ee4becc98e47420a56d70c5e5aaa84d0f1282485e087b9814`.
Pinned manifest SHA-256:
`9229fcb2fa62df18d32c93ae36e0c7f0b886b08982e9ba39fabdc3e4a97c2615`.
Snapshot: [pin](../../config/external_research_snapshot.json).
Both immutable files use exact bytes across Git checkouts; `.gitattributes`
disables text translation for this store. Re-admission is byte-identical.

Generated-by provenance is retained throughout. W1's conversation is taken from
its supplied result pointer; W2/W3 retain their JSON conversation provenance.
C1/C2/C3/G1 supply no conversation URL, so their stored field remains null.
No citation or provenance URL was fabricated or independently verified.

## Private forward valuation and share reconciliation

The calculator and private D3/valuation-axis family are implemented, with broker
share counts, separate fiscal-year cohorts, latest report per broker, report dates,
180-day expiry and public withholding. Conflicting reports for the same broker,
year and date block use; hash order cannot resolve a numerical conflict.
Printed EPS and NPATMI/share calculations are separate, with basis differences
flagged. Our shares cannot substitute. The synthetic arithmetic test gives P/E
5–10, median 7.5, and verifies the inclusive expiry boundary and expired blocking.

**No 27/11 P/E result is claimed.** The delegated input folder contains research
results but no retained 2026-11-27 exact-session VND price artifact. All 60 latest
broker/year candidates therefore have `EXACT_SESSION_VND_PRICE_MISSING`.
Overlapping input blockers include missing broker printed shares (42), no positive
EPS operand (22), and explicitly unestablished printed EPS denominator (2).
The task report preserves ticker/broker/year/report-date/expiry and these blockers.
The task requested the read-only retained evidence root during implementation;
none was supplied before this report. Price values were not reverse-engineered
from existing ratios or substituted from targets/current quotes.

**Share-basis conflict list: not measured, not a clean reconciliation.** G1 has
only one explicit `outstanding_shares` value (VIC), and its `shares_as_of` is null.
No G1 outstanding count is both explicit and dated. Listed shares, event-after
counts and treasury shares remain distinct. The reference share-gate artifact,
V-OWNER charter observations and official CA pillar were not supplied. Thus no
confirmed >1% disagreement or missing-pillar event is asserted. FPT's candidate
ex-date 2026-09-21 and VHM's 2026-08-06 remain unchecked against the official
pillar. The diagnostic report explicitly distinguishes unavailable pillars from
an empty supplied pillar and records every comparable-count gap. G1 is never
auto-admitted or used to repair the existing gates.

The private handoff sidecar is **244,279 bytes**, below 524,288 bytes. It carries
research labels, provenance, periods and blocker states, without rejected vendor
values. The compact financial product attaches reported KPIs beside computed
features with `computed=false`; the engine values/fitness remain unchanged.
The sidecar built without prices reports missing-price blockers; price-bound
private valuation records retain their separate broker research family.

## W1 mapping review

Cited parent-earnings rules agree: bank `XIII - XIV`; securities `200 - 203`,
with line `201` excluded. A separate securities balance-sheet disagreement remains:
W1 cites total equity code `400` and parent equity `400 - 418`; the importer maps
total equity at `410`. The report records this disagreement and keeps all W1
rules as candidates. No importer alias was silently changed.

## Capacity and tests

The appended `external_research_store_corrective` follows
`vowner_d3_wiring_corrective`. Five changed pinned sources and five additions
have exact prior/active hashes; changed sources have exact base archives.
The transition helper, predecessor peel/successor lists, copy-boundary fixtures
and historical-pairing E4 link are updated. Prior receipt bytes peel identically
under LF and CRLF. E4 remains
`788006c176614dfd2f927ce35125ba65299a380ff6cfdf289dacc9c0c719c719`.
No capacity measurement, threshold or registry-selector change is claimed.

Tests used the delegated interpreter with USERPROFILE/HOME set to an initially
empty workspace temp directory. No Daily or runtime workflow was launched.

| Validation | Result |
|---|---|
| New external-research tests, final | 25 passed |
| Combined external/historical pairing/source-transition/repository-layout run | 91 passed; before the two final added adversarial tests |
| Provider research/current valuation/financial product/bank component regression | 182 passed |
| Existing historical source-transition archive/tamper tests | 4 passed |
| Selected pure AI Handoff packaging/privacy regressions | 8 passed |
| Host-preflight suite, final | 75 passed, 13 failed, 1 skipped, 2 deselected |
| `git diff --check` | passed |

Every final host-preflight failure is the expected consequence of five new
executable/config files still being untracked under the no-Git-writes delegation:
the real `capacity_source_paths` uses `git ls-files`, so `source_matches=false`,
the qualified profile/IID cap are withheld, and dependent READY assertions fail.
The two deselections avoid the real Windows/CIM inventory probe and a temporary
Git-init/commit fixture. All historical source-transition tests pass in a fresh
process. The new corrective test independently verifies **every planned source
pin** and asserts that real preflight remains closed until HL staging; production
inventory/guards were not weakened or mocked into a pass. HL must stage all five
additions, then rerun the unchanged real capacity assertions before release.

Test-scope deviation: the initial legacy preflight run included its disposable
Git-init/commit fixture under workspace scratch. It did not write the source
repository's Git state. The final run excludes that fixture to respect the
delegation's no-Git-writes constraint.

Requested output remains blocked on exact price/share/CA/charter inputs, G1's
missing dated outstanding counts, and HL staging for live capacity inventory.

BLOCKED:RETAINED_PRICE_SHARE_CA_INPUTS_AND_HL_STAGING_REQUIRED
