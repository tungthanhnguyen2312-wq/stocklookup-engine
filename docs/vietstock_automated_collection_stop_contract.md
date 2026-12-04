# Vietstock V-AUTO stop + V-OWNER private use

The Owner directive `OWNER_DIRECTIVE_VIETSTOCK_20261129.txt`, task
`HL-20261129-VIETSTOCK-RESCOPE`, and its HL policy supersede the earlier blanket
Vietstock-derived-use denial. The exact operator-local evidence reference is in
[the rights grant](../config/provider_research_valuation_rights.json). This contract
records that supplied scope; it claims no independent legal review or public licence.

The Owner's final 2026-11-29 decision keeps the Vnstock runtime **RETIRED**;
no reopening is pending. The three source directions are Vietstock Finance via the
Owner's paid account (V-OWNER) for structured financials, issuer original BCTC for
the Official 9M bridge, and DNSE/Livespeed for market data. This direction preserves
the private-use, official qualification and market-source contracts below.

## V-AUTO: automated collection stays stopped

The single switch `automated_collection_enabled` in
[config/vietstock_collection.json](../config/vietstock_collection.json) stays **false**.
Only literal JSON true enables collection; missing, unreadable or invalid config
fails closed. There is no environment, CLI or per-client override.

The shared [policy](../stocklookup_core/acquisition/vietstock_policy.py), RSS/news_sync
and generic fetchers admit the initial URL and every redirect before I/O. Vietstock
hosts and source labels stop with
`VIETSTOCK_AUTOMATED_COLLECTION_DISABLED_TERMS_OF_USE`. No retry, alternate provider,
credential request, bot or scheduler circumvents this stop. Canonical Owner Daily
bypasses legacy RSS; no finance collector or new Daily stage is introduced.

Official issuer, HOSE/HNX, VSDC and SSC sources are independent. Their URLs and
redirects to non-Vietstock hosts keep their existing admission/authority rules.
A Vietstock mention in an independent URL path/query is not a Vietstock host.

## V-OWNER: Owner-account files and structured import

Owner-account files manually downloaded at human pace through the supported account
workflow, including retained `VIETSTOCK_FINANCE_STANDARD` inputs, may be retained,
parsed, imported and computed locally by the existing structured import engine.
No credentials or account material enter a research export.

| Surface | Permitted scope |
|---|---|
| LOCAL | ALLOWED: retain, parse, import and compute |
| PRIVATE_CONSUMER | ALLOWED: derived metrics and labeled figures |
| PRIVATE_AI_HANDOFF | ALLOWED: derived metrics and labeled figures; no raw downloaded files or bulk statement tables |
| PUBLIC_DASHBOARD | DENY values: status and coverage only, no Vietstock-derived numbers |
| AI_WEB / external chat / status mirror | No raw Vietstock files or bulk tables; status and derived summary only |

Grant `HL_OWNER_20261129_VIETSTOCK_OWNER_ACCOUNT_PERSONAL_RESEARCH` records
`OWNER_CONFIRMED_PAID_ACCOUNT_PERSONAL_RESEARCH` with the restriction:
"Owner personal research; no public redistribution; no raw-file export; no automated
high-frequency collection". Collection permission and private permission never grant
public distribution.

Private structured-financial Daily contexts and conditional AI views retain their
selected metrics/figures, provenance and identities, labeled `PROVIDER_RESEARCH` and
attributed "Vietstock Finance (Owner personal account)". They never become official or
PIT. Official/D2 values retain precedence. Existing semantic, freshness, units,
knowledge-time and method gates still apply; the legacy structured context's
`valuation_use=CLOSED` remains separate from D3's field-qualified research valuation.

The private handoff accepts validated compact structured contexts and granted D3
metrics, including older valid contexts relabeled into new presentation bytes and
identities. Raw/bulk containers and unqualified replayed news/source bundles remain
withheld. Source bytes, raw files, databases and sealed artifacts are never rewritten.

## Public containment and independent evidence

Dashboard copies and final JSON/JS/Markdown egress retain `publication_bytes`
withholding. Source restriction is checked before D3 surface projection can erase
provenance. D3 provider projection still removes other provider numbers. Copy plans,
writes and manifest hashes use the same doubly-filtered bytes; an unchanged target
is skipped only on exact byte equality. `PUBLIC_DASHBOARD=DENY` is stronger than
D3 `STATUS_ONLY`: no Vietstock values or numeric freshness/operands survive.

Restricted news stays excluded from new prompts and re-exported old news packages.
The old VCB mirror hash still cannot establish official admission. An independently
acquired official copy needs its own recorded route and rights; hash equality alone
is neither provenance nor a licence. Nothing retracts historical remote publications.

## Validation and release

Offline tests cover the default-off switch, redirects, official routes, private
structured figures/attribution, raw/bulk exclusion, D3 grant scopes, public containment,
source preservation and exact copy/manifest bytes. No test launches Daily or calls a
provider. The HL-approved isolated empty HOME/USERPROFILE matches hosted CI; the real
workspace binding is untouched. See the [inventory](internal/VIETSTOCK_COLLECTION_STOP_20261129.md).

The capacity corrective follows `pe_unblock_provider_ttm_corrective` at base `d2089f93` (#310).
Only active pins advance; exact peeling restores the predecessor receipt byte for
byte. This is compatibility validation, not a capacity measurement or release grant.
HL review/native release remain necessary; the Owner retains Daily launch.


## P0 private handoff corrective — 2026-12-04 DEV checkpoint

Private transport distinguishes supported independent analytical observation metadata
from provider statement rows. The global acquisition/public raw-export prohibition
is unchanged. Unknown observation containers and attributed raw/bulk data still refuse
export. A headline P/E/P/S basis is accepted only in its fixed producer schema with
retained references and the existing reviewed private grant; a locally available full
method must agree. Compact method copies may inherit no rights merely from their
provider name: they need an exact same-record match to a fully granted method.

For the v1 session bundle only, unproven optional `valuation_methods` copies are replaced
with explicit status-only entries. Source files and analytical facts are never changed.
The new `private_handoff_method_projection/v1` provenance binds original bundle and
manifest SHA-256, projected bundle SHA-256 and withheld RFC 6901 fragment locations.
The projected manifest updates its own bundle file binding; source operation/product/
Producer identities remain parent provenance, not identities of the changed bytes.
Self-identifying envelopes are not silently rewritten by this projection.

Required unavailable content cannot yield `READY_FOR_AI`. Declared modern bundle,
manifest and supplied Brief must pass session, source/hash and identity checks; missing
declared Brief, unusable watchlist or malformed required data refuses readiness. Known
false-ready receipts with required withholding cannot be certified remotely. Existing
pre-schema transport compatibility is restricted to sessions before 2026-12-02; new
session packages must declare the modern schemas. It never relaxes a declared modern
contract gate.

The retained 4 December candidate is validated in isolation with the existing Consumer,
including its Bundle/annual-metric read path. This is no Production publication, data
rights expansion or capacity qualification. See the [P0 checkpoint](internal/P0_HANDOFF_AND_CAPACITY_RECOVERY_20261204.md).
