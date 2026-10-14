# Image-bound financial metadata candidate replay V1

Owner milestone: `VRE_IMAGE_BOUND_METADATA_INDEPENDENT_REPLAY_V1`.
Contract: `image_bound_financial_metadata_candidate/v1`. **Offline, opt-in,
candidate-only. No financial admission, source promotion or production caller.**

## Existing trust boundary

The unchanged pure `qualify_document_metadata` checks complete hash-bound citation
envelopes. It does not authenticate a reader or reproduce a source image. Common
fact admission separately replays metadata, issuer, assurance, period, scope,
currency, scale and value against retained document pages. Persisted document
qualification independently extracts the original PDF's native text. The retained
VRE PDF has48image-only pages, so the existing native route remains blocked.

The existing TSV geometry route qualifies positioned statement cells and the
existing assurance resolver may bind an image review report. Neither supplies an
approved bridge from image metadata into native-text replay. The previous visual
review and its complete envelope do not change that boundary. Existing contracts:
[canonical statements](financial_statement_canonical_contract.md),
[metadata/admission ownership](e6_financial_extraction_admission_boundary_contract.md),
[financial research](vn30_financial_valuation_research_scaleout_v1_contract.md).

Four evidence classes stay distinct:

| Class | What it proves | Limit |
|---|---|---|
| Native machine-extractable PDF text | Original text-layer extraction under its existing parser | Unchanged source replay rules |
| Reproduced OCR transcription | Same derived transcription/image under pinned renderer, engine and models | Reproducibility alone is not independent confirmation |
| Independently attested original-image reading | A separately reviewed literal claim, region and observed OCR tied to the exact proof | Requires independent review evidence and an externally approved review context |
| Unsupported AI interpretation | A claim/proposal only | Never proof, never a source fact |

## Narrow executable route

`tools/replay_image_bound_financial_metadata.py` is an offline evidence runner,
not a new parser service or canonical adapter. It never calls financial admission
or writes a source record/overlay/database. Its required intended use is
`OFFLINE_CANDIDATE_REVIEW_ONLY`. Output cannot be passed as a text-backed metadata
envelope and is not a legacy fact. `canonical_admission_allowed` and
`asset_admission_eligible` are always false; new financial facts/ROA always zero.

A request declares exactly issuer legal name, reporting period, periodicity,
statement scope, currency, unit scale and audit/review status. Each claim carries
typed value, literal text, physical1-based page and integer pixel rectangle
`[left,top,right,bottom]` in the existing240DPI grayscale rendering, with its
original PDF rotation applied. Printed folio is distinct from physical PDF page.
Values are not inferred from filename, layout, prior periods or a familiar issuer.

The request binds exact immutable PDF SHA, document ID, source ID, official locator,
retained issuer binding, observation/knowledge time and explicit cutoff. The
independent source record must match. Source admission is checked at observation
time; this does not create new source authority. Knowledge must equal its retained
source resolution and be between observation and cutoff. Publication stays null
when unknown. Non-null publication claims are outside V1 and refuse rather than
being inferred from the signature or URL. Qualification time is not backdated into
a completed Daily or historical PIT claim.

The CLI independently re-reads the original bytes twice. Each pass creates a
temporary immutable snapshot, a fresh render and fresh OCR subprocesses. It records
PyMuPDF/MuPDF versions, fixed OCR parameters, Tesseract version/executable SHA and
vie/eng traineddata hashes. Page PNG identity, dimensions/rotation, crop PNG SHA,
raw TSV SHA and observed text remain separate. Identical region citations are
OCR'd once per pass; only period/periodicity or currency/scale may share the exact
same rectangle and literal. Partial/other overlap, missing or duplicate fields,
bad/out-of-page coordinates and over90%page crops refuse. The request permits at
most8distinct pages, seven metadata claims, no automatic retry or alternate mode.
OCR subprocesses time out after60seconds; version lookup after10seconds.

The complete two-pass evidence must match exactly. Exact observed literal matching
uses only NFC, whitespace collapse and case folding. Raw strings are retained;
there is no fuzzy matching, numeric repair or diacritic insertion. Typed
recognition may use up to3additional exact literal fragments within the same crop
(e.g. review title plus2410). Every fragment must occur in that observed crop;
this claim evidence is never supplied as native page text. Existing typed
period/scope/currency/unit/assurance recognizers must independently match the
declared values in both literal claim and observed OCR. A disagreement blocks the
candidate instead of selecting a winner or manufacturing native document text.

Two matching OCR passes establish reproducibility only. Missing independent visual
review returns `REVIEW_PENDING` if no other blocker exists. A review must identify
a different reader from the transcription author, original-PDF visual-review
method, review time/evidence locator, exact proof identity and all exact claims.
An external approval separately binds its digest/reviewer/evidence reference.
Self review, mismatched proof/claims/digest or absent approval stays pending.

**Trust limit:** digest binding and named reviewers do not authenticate humans.
The approval context must come from a separately verified Owner/review process.
Synthetic test review fixtures are explicitly not real attestations. Even an
internally valid supplied review produces only `CANDIDATE_REPLAY_CONFIRMED`, never
`QUALIFIED` or `ADMITTED`. A production review-authentication/admission policy is
not implemented, approved or implied by this candidate. No production consumer
imports this runner. Missing genuine independent review for VRE is reported honestly.

## Numerical reconciliation

The historical VN30 Retained acceptance prose said3,214,786,000,000VND. The
immutable official row, original PDF11/printed9 line60, retained ROE operand lineage
and ROE0.06519456751279788 all use3,214,788,000,000VND over ending total equity
49,310,673,000,000VND. The discrepancy is2,000,000VND in historical prose, not an
independently observed financial fact or an admitted input correction. The Owner
identified this exact provenance and authorized correcting only that sentence.
Both strings and their original lineage remain in the local reconciliation ledger.

No official row, ROE, output identity, pin or completed session changes. Documentary
numeric observations that actually disagree block with `NUMERICAL_SOURCE_CONFLICT`.
Historical prose is retained separately and cannot become a financial observation.
If a real admitted-input error is later demonstrated, correction needs separate
governance; this tool cannot revise it. ROA has no fabricated coverage gain.

## Validation and release boundary

Test source hash/page/region/profile, swapped pages, geometry overlap, malformed
claims, unsupported assurance, issuer/period/scope/currency/scale mismatch,
observation/publication/cutoff, missing/self/unbound review, OCR disagreement and
documentary numeric conflict. Real retained VRE replays are diagnostic; matched
OCR alone never satisfies independent visual review. Text-backed financial,
legacy pin, PIT, frozen identity and Daily regressions must remain unchanged.

Local checkpoint only. A defensible reproducible candidate may have a source PR
description prepared locally. Push or merge requires separate release authorization.
Future Owner decisions: review this candidate contract and supply/approve genuine
independent image review/authentication semantics before designing any separately
admitted canonical bridge. No ROA publication, Daily, acquisition, deploy, provider
change, authority promotion or next issuer cohort follows from this milestone.
