# Bounded EVF / SSI form support — HL-20261128-CODEX-EVF-SSI-FORMS

Development-only extension of [Decision 2](dual_reader_reviewed_transcription_v1_contract.md).
No actual facts were admitted. Common-owner integration is implemented in DEV;
native lane admission, capacity corrective and conforming evidence remain pending.
This note does not activate the research config or promote operational authority.

## Contract

The new immutable [form contract](../stocklookup_core/evidence/dual_reader_form_contract.py)
is called only for non-corporate forms. Corporate B02/B02a-DN/HN codes 10/60/61
retain their existing gate and serialized results. Nine corporate FY2025/H1-2025/
H1-2026 metric combinations match golden bytes generated from baseline a7e399fa.

SSI's exact retained forms are `B02-CTCK/HN` and `B02a-CTCK/HN`. Code/label pairs
90, 200, 201 and 202 map respectively to `securities_profit_before_tax`,
`securities_profit_after_tax`, `securities_profit_allocated_to_owners`, and
`securities_profit_appropriated_to_funds`. Roman section prefixes remain significant;
only the existing numeric outline split applies. Annual and interim labels differ.
There is no corporate revenue or parent-profit alias. P/S and EV/EBITDA carry
`NOT_APPLICABLE` in the verifier result; no downstream engine is changed.

EVF's coded identities (I, IX, X, XI, XIII) retain credit-native net interest
income, operating profit before provisions, provision expense, PBT and PAT.
Under **Owner Decision, 2026-11-28 — EVF Alternative Form Identity**, explicit
`form_identity_basis: DERIVED_FROM_STRUCTURE` uses the literal statement title,
verified issuer/source binding and the ordered, unique code/label anchors of
`EVF_TCTD_INCOME_ROMAN_I_IX_X_XI_XIII/v1`. Its allowlist is EVF plus the two
retained legal-name literals; the existing issuer registry must say finance_company
and metadata/source ticker and issuer must bind. Other institutions cannot opt in.
This is distinct from `PRINTED_FORM_CODE`: `form_reference_literal` remains
null/absent; no printed `B02/TCTD` is claimed. Provenance includes title, all
anchor literals, template, PDF/image/page, agreement and raw hashes, registry and
source/metadata issuer proof. Common admission retains it in evidence_classification.
Exact retained annual/H1 captions and current headings bind only their declared
periods; contrary/undated columns, scope, currency and all other D2 gates remain.
Both cold readers retained null scope; the derived path never supplies scope.
The unnumbered total operating income row stays unsupported, with no invented
code, corporate revenue mapping or parent-PAT alias. Other-row amount disagreement
does not withhold an independently identified selected cell.

All existing Decision 2 conditions persist: independent model families and reader
IDs, precomparison recording/retention chronology, exact shared/selected literals,
document/image/source-rights bindings, metadata/issuer/assurance qualification,
scope/period/current-column and unit/value/sign checks, completion-time knowledge
floor/cutoff, and research-only use with original conflict/restatement safeguards.
Balance sheets, admitted note facts, comparative columns, nine-month facts, EPS,
weighted/diluted/outstanding share bases and Production/PIT are not extended.

## Code 201 basis and TTM hand-off

No default basis exists. The row must declare `appropriation_basis`, and its
sealed agreement proof must reference `appropriation_note = {page_image, readings}`.
The loader reads those same-PDF note bytes only for the securities owner-profit
metric, under the existing proof-root path rules. Each note reading must replay
its hash, image/source binding, actual timestamp chronology, independent family,
issuer, note form, period caption, current column, literal disclosure and identical
numerator. Both income-reader families must agree. Notes classify basis only;
they do not admit EPS or note financial facts.

Only the exact FY2025 note85 and H1-2026 note82 printed disclosures that fund
appropriation was not estimated are registered. A successful verifier result
returns source-bound `appropriation_basis` with basis
`PRE_FUND_APPROPRIATION_UNESTIMATED`, original-current-column vintage, document,
period/column, note image/literal and both note hashes. A conflicting row claim
is `DUAL_READER_APPROPRIATION_BASIS_MISMATCH`; absent/unsupported proof is
`DUAL_READER_APPROPRIATION_BASIS_UNPROVEN`. No AGM fund percentage is applied to
another earnings period. Restated H1-2025 and approved fund amounts remain distinct.

**DEV continuation — HL-20261128-CODEX-SSI-COMMON-ADMISSION:**
`official_financial_filing_evidence.py` now delegates its template check only for SSI
rows whose full Decision 2 verifier returned the registered form contract and family.
There is no generic metric registration or reason-removal hook. All other source,
metadata, issuer, assurance, conflict, numeric, cutoff and use checks still run.
Only `CURRENT_RESEARCH_FACTUAL_AUTHORITY` is eligible for this extension.
The admission result retains form identity and valuation applicability in its
classification, and code201's verified `appropriation_basis` object (including note
provenance) both at the result's top level and in `evidence_classification`. Input
rows remain immutable; a caller's scalar basis claim is never returned as proof.

The form contract additionally recognizes only the exact retained CTCK H1/2025 and
H1/2026 full Vietnamese current-column heading and caption spellings. It never
repairs or changes the literals; contrary years, restated headings, corporate forms
and other forms remain refused. Current code202 dashes stay nonnumeric and cannot
be treated as zero. EVF's later derived path above does not enable a printed form.

The later H1 engine lane must consume the native metric explicitly, require identical
proven basis classifications across FY / H1-current / H1-prior, and retain each
operand's source/vintage and common-owner admission. Document-specific provenance
is preserved rather than compared as if different documents should have equal hashes.
`SECURITIES_BONUS_WELFARE_BASIS_UNPROVEN` is unchanged. Original H1-2025 has no
registered basis proof in this change, so a three-operand TTM is still withheld.

## Retained replay and missing inputs

[Read-only replay tool](../tools/replay_dual_reader_form_support.py):
`--sealed-root <clean-readers> --neutral-root <neutral_inputs>`; optional
`--rows-file <existing candidates.jsonl> --evidence-root <existing landing root>`
replays common admission only when its raw hashes bind to the exact cold pair.
It never constructs agreement proofs, invents timestamps, converts sealed schemas,
copies artifacts into a landing, or calls a model/network. Exit 1 means refusals;
exit 2 means malformed/unreadable inputs. JSON includes every observed cell,
source/hash references, reason codes and missing proof inputs.

Six income pages replayed: **ADMIT 0 / REFUSE 282** (EVF198; SSI84), including
comparative and note-reference cells. Index SHA256:
`96fc7a618f3c1cd64c25c301c0f0e6a0c3219bdb0c75ae9fd6fb8b9585c0215a`.
The comparison report is research evidence, not an agreement proof; its HPG
qualification review does not qualify EVF/SSI. The referenced remote reader-2
report was inaccessible in this sandbox.

Missing supplied proof inputs: Decision 2 agreement with PDF/document ID, image,
raw hashes and actual comparison/completion times; eligible actual raw recording/
retention provenance (Gemini `recorded_at` is null); supported raw family strings
and current-column schema (cold records use `current_period`, not `current`);
manifest-selected explicit rights/issuer/image bindings; qualified metadata and
assurance/legal scope; source-bound code201 note proofs; EVF scope and document
ID/source binding. A printed EVF form is no longer required. Original records remain immutable. Seal time is not substituted
for recording time, and no unrelated rights/assurance proof is borrowed.

## Validation and integration impact

**EVF identity continuation — HL-20261128-CODEX-EVF-FORM-IDENTITY:** 110 direct
cases passed using a temporary standard-library harness (deleted after), including
15 positive EVF verifier cases across five metrics/three periods, 21 EVF negative
conditions, absent-code preservation and other-row independence. Test table/title/
issuer/amount literals come from the existing sealed-literal fixture; scope,
timestamps, document/image bytes and proofs are explicitly owned synthetic inputs.
No sealed raw record is converted; these are not issuer admissions. Actual proof
bytes/hash loading runs without a stub. Corporate/bank: 90 common-admission plus
90 verifier byte comparisons with starting HEAD f1122f5d pass. SSI: 12 common plus
12 verifier comparisons pass; 4 standard-library replay tests pass. Full pytest
is unavailable (`No module named pytest`); no environment or guard changes.

Repeated sealed replay remains **ADMIT 0 / REFUSE 282: EVF198 / SSI84**, same index
SHA256 above. Each EVF cell reports prior and remaining reasons and whether its
form-code refusal is resolvable. **Form-code-only refusals: 0; structure matches
with other D2 blockers: 198.** Of these, 45 are supported coded candidates across
current/comparative/note columns (15 per page); 153 lack a registered item identity.
All198 have unsupported family strings, non-current-v1 roles, null document IDs,
missing scope/recording/agreement/common-owner proofs. 33 additionally have selected
value/sign disagreements; 2 carry uncertainty (counts overlap). Only the 15 original
current metric cells could be candidates after full qualification. SSI cells are
byte-identical to the previous replay. This diagnostic structure match does not
claim a verified source binding or admission.

[EVF missing-input spec](evf_decision2_missing_inputs_spec.json) requests only three
existing income images (PDF11 each) and six new conforming raw records because
neither sealed family meets v1. Reuse all PDFs/images/literals/seals; no printed-code,
note, balance-sheet or Q3 reread is requested. It lists actual missing ID/source,
scope, chronology, rights, metadata, assurance and citation proofs. If statement-page
scope is absent, rereading cannot fix it under unchanged D2. This branch also lacks
an admitted EVF issuer host; the common owner still refuses that source gate. HL's
separate source-binding integration and actual qualification remain necessary.

EVF continuation LF SHA256 transitions (prior = f1122f5d; protected capacity
receipts/tests untouched; the new form module must join the source closure):

| File | Prior LF SHA256 | New LF SHA256 |
|---|---|---|
| `official_financial_filing_evidence.py` (capacity-pinned) | `6754a7e486f80836f18a813e592784834bf84e7382d51f87bd0c7bbd880d49a7` | `a3cb8b80f707334c97ecafb5570d57ea79a0b2d0a60689492cbb2a80084bcfe8` |
| `stocklookup_core/evidence/dual_reader_transcription.py` (capacity-pinned) | `5ff824e02d1053b8c223b9579cabd31b7cf9416da12d1a0723c76192a9af62f9` | `69d3ebef667f680f9991b68fbcf297099ee879a391d1dcafcae1d358d64216b9` |
| `stocklookup_core/evidence/dual_reader_form_contract.py` (source closure) | `a415cb4de5e8f8ae35db80c0e7b0b0165a626a06076cff0e2abcca3e0fe3d01d` | `d784d889251c4278a435fd27f7792151c014c5feb2b3288c2862b3fce11e00ea` |

The SSI continuation validation below is preserved history:

Continuation validation: **72 direct assertion cases**, **90 complete common-admission
and 90 verifier byte comparisons with starting HEAD 0373a161** (PNJ corporate / VCB bank, three periods,
three metrics and five proof/cutoff variants), and **4 standard-library replay tests**
passed using a temporary harness, deleted after validation. The 72 include 11 positive
SSI cases through pure and retained common admission; nine corporate golden cases;
missing/mismatched basis, single family, corporate code on CTCK, unsupported original
H1/2025 basis, rights/assurance/conflict/cutoff failures, research-only use, exact interim
headings and nonnumeric fund dashes. Positive values/row literals come from the sealed
literal fixture; code202 positives explicitly use owned synthetic `123`, since the real
current cells are dashes. No actual cold reading was converted. PDF text loading is the
only stub in retained positive tests; raw/proof bytes, hashes and all admission gates
are replayed. Full pytest remains unavailable (`No module named pytest`); this
interpreter also lacks pypdf. Syntax and diff checks pass.

Cold replay remains **ADMIT 0 / REFUSE 282**, SSI84 / EVF198 across six income pages,
with the same sealed-index SHA above. The [answer-free reading spec](ssi_decision2_reading_package_spec.json)
was built only from the neutral input manifest, independently hash-checking all five
image/PDF bindings: three income pages and same-PDF FY2025/H1-2026 basis notes. It
requests ten new raw records from two blind families. It contains no answers, expected
values, labels, note disclosures or existing reader output. Original H1/2025 basis
and a compatible three-operand TTM remain unproven.

The earlier implementation validation at 0373a161 is preserved below:

54 direct checks passed through a temporary standard-library harness, including
nine original-verifier byte comparisons, five original rejection comparisons,
and nine committed golden checks; four
standard-library replay tests passed. Row/form literals are extracted from the
sealed files with original hashes; other positive-test metadata/readings are owned
synthetic fixtures, not issuer admissions. Full pytest was attempted but cannot
run: this interpreter lacks pytest and PDF dependencies. No environment/guard
configuration was changed. Syntax and diff checks pass.

No E-tier frozen source fixture names `dual_reader_transcription.py`; capacity
does pin it. HL must chain the capacity corrective (including the new module's
source closure); protected capacity config/tests are untouched. Changed pinned file:

| File | Prior LF SHA256 | New LF SHA256 |
|---|---|---|
| `stocklookup_core/evidence/dual_reader_transcription.py` | `226b4b89001fc473e6dd4283a189a34fd7e2d109b17d29b00f50995dd8dd856d` | `464355d0a815b04387b7576a69f3e80458b091fdf66d3d26c8a18375403fb85a` |

Continuation LF identities (prior = task starting HEAD 0373a161; not a capacity
receipt amendment):

| File | Prior LF SHA256 | New LF SHA256 |
|---|---|---|
| `official_financial_filing_evidence.py` (capacity-pinned) | `88bc2c0ebbffcb21488dd871742eb7ec160badc6f420a8fc2aa63befea2842a3` | `6754a7e486f80836f18a813e592784834bf84e7382d51f87bd0c7bbd880d49a7` |
| `stocklookup_core/evidence/dual_reader_transcription.py` (capacity-pinned) | `464355d0a815b04387b7576a69f3e80458b091fdf66d3d26c8a18375403fb85a` | `5ff824e02d1053b8c223b9579cabd31b7cf9416da12d1a0723c76192a9af62f9` |
| `stocklookup_core/evidence/dual_reader_form_contract.py` (source closure; not yet pinned) | `51a668ea3ee8bf13b36b8484d71e1ac5feaf1e299c45f7a2a83e86b8a49247f3` | `a415cb4de5e8f8ae35db80c0e7b0b0165a626a06076cff0e2abcca3e0fe3d01d` |

No E-tier frozen source is touched. Capacity receipt and protected capacity tests
remain untouched. HL must retain the prior 226b… → 4643… transition as well as
this continuation, include the form module's closure, and run the normal corrective;
these development checks do not grant capacity/release authority.

HL next: admit the native lane for this exact development scope; review/commit the
candidate and chain the capacity corrective; obtain only the missing conforming
readings/proofs in the SSI and EVF specs; integrate the authorized EVF source binding and replay
common admission. Missing original H1/2025 basis still blocks compatible TTM.
Daily/config activation and any authority promotion remain separate gates.

No commits, branch changes, Daily, runtime, production or registry writes were made.


## Admission enablement DEV continuation (2026-11-28)

`HL-20261128-CODEX-D2-ADMISSION-ENABLEMENT` adds nine exact SSI/EVF/PAN
specs in immutable `config/dual_reader_admissions/r0002.json`. Every r0001
entry, including HAH/POW/NVL, is conserved. The runner selects SSI 90/200/201/202,
EVF I/IX/X/XI/XIII, or corporate 10/60/61. SSI basis is never defaulted;
`document_level_evidence.json.appropriation_basis` is only a candidate claim.
The existing exact same-PDF note predicate remains mandatory for code 201.
Missing/unsupported cells produce local refusals. Identical column IDs remain
mandatory; no reader relabeling or role-based remapping was introduced.

The successor shared issuer and layout snapshots are r0002. Legal names retain
exact statement-page/image/PDF/reader hashes without inferred folded aliases.
The nine new layouts are `DECISION2_DOCUMENT_METADATA_ONLY_20261128`: they
allow retained metadata/assurance OCR replay and explicitly reject numeric OCR
row qualification. EVF layout scope is `UNKNOWN`, never guessed standalone.
Its qualified scope must come from evidence. The capacity receipt selects and
hash-anchors both shared revisions through Registry migration A's existing gate.
Original snapshots and every historical corrective remain immutable.

Only the three exact governed EVF document identities may use a supplementary
`document_scope = {literal, page_image, readings}` in the sealed D2 proof.
Both income-family readers must independently retain the exact explicit scope
quote from a cover/report page (PDF 1-8) of that same document. The image and raw
hashes, document ID, source bindings, uncertainties and precomparison chronology
must replay; the quote/page/hash must equal the qualified document metadata
scope span. Scope vocabulary remains the existing `consolidated` / `standalone`.
The original statement-page nulls stay null. An explicit quote is never inferred
from a company name or absence of consolidation wording. Other issuers and
replacement EVF PDFs cannot opt in. Common admission still replays metadata,
assurance and every other gate; only the metadata-only layout's non-asserting
`UNKNOWN` scope may defer to this verified same-document proof.

The runner accepts `--supplementary-evidence` containing the existing
`appropriation_note = {page_image, readings}` for SSI or the EVF-only
`document_scope` above. Paths are relative to `--reader-root`; the runner copies
all referenced bytes unchanged beneath the existing D2 proof root, adds exact
image bindings and seals them with the agreement. Hashes are required, never
filled from guessed content. Supplementary inputs do not admit note facts.

Retained package manifests/reading specs may supply the render binding through
one unique document-SHA/page entry in `pages`. The original bytes are copied;
no render timestamp is invented. The source PDF, image and reader bindings are
still independently checked.

This DEV continuation has no real admission result. EVF explicit scope and
column-ID agreement, PAN issuer-literal agreement, SSI 201 note conformity,
qualified metadata/assurance OCR proofs and native validation remain evidence
or integration gates. Pytest setup was refused by the active-workspace guard;
no guard or workspace binding was changed. See the
[implementation report](internal/D2_ADMISSION_ENABLEMENT_20261128.md).
