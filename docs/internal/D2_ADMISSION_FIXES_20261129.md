# D2 admission engineering fixes — DEV, 2026-11-29

Task `HL-20261129-CODEX-D2-ADMISSION-FIXES`, delegated by Head Leader. Starting
HEAD: `43b1c0883d894f8cb069c4a4b122da81e4ea1435`. Edit-only candidate; no commit,
lane admission, release, Production/runtime write, Daily or dependency installation.
The coordinator query observed revision 401, `ON_TRACK`, `git_verification=VERIFIED`,
and `SKIPPED_NON_COORDINATOR_CLONE`; this is not lane admission. The local
`operations-review/HEAD_LEADER_CONTRACT.md` was absent; the standing rules supplied
with the task were followed. The three named Owner directive/decision files were
read as evidence, without editing them.

## Files and implementation

- `config/dual_reader_admissions/r0003.json`: immutable successor candidate. The
  three EVF entries now select the original sealed Claude r2 and GPT bytes with
  shared current column `c2`. Hashes bind the reader IDs
  `claude-subagent-evf-d2-r2-20261128` and `codex-gpt-evf-d2-20261128` through the
  actual unchanged records. Claude r1 remains in r0002, ineligible for this pair.
  EVF and PAN have distinct `-r2` output directories and new comparison instants
  after retention/registration. All other entries are unchanged.
- `config/official_financial_issuers/r0003.json`: supersedes only PAN's exact-name
  entry. Six provenance records retain the two families' own header literals on
  each of three statements. Each has PDF/page/image/raw-reader hashes. No folded
  alias or unprinted common name is introduced. Entity families are unchanged.
- `stocklookup_core/evidence/dual_reader_transcription.py`: differing PAN header
  extents are accepted only when both exact unchanged reader records are bound to
  that same PDF/page/image by issuer r0003, and comparison does not predate the
  registration. Other selected fields still compare normally. The original first
  reader literal stays in the row/manifest; the verifier reports both literals and
  source/hash bindings. Other issuers retain literal equality.
- `tools/run_dual_reader_transcription_admission.py`: selects admission r0003,
  verifies available registered reader hashes before output, uses the same PAN
  predicate, and adds `--verify-release --released-commit FULL_SHA
  --required-ancestor FULL_SHA` (repeatable). The read-only Git check permits
  detached HEAD, requires exact HEAD, clean tracked files and every exact ancestor,
  disables replacement objects, and scopes `safe.directory` to the exact checkout
  for each Git invocation. It never writes Git configuration or trusts a moving
  main reference. The full released commit must come from HL's release receipt.
- Regression additions: `tests/test_d2_admission_enablement.py`,
  `tests/test_run_dual_reader_transcription_admission.py`, and
  `tests/test_dual_reader_transcription.py`.
- Navigation/contracts: `docs/ACTIVE_STATE.md`,
  `docs/financial_registry_snapshot_v1_contract.md`,
  `docs/dual_reader_reviewed_transcription_v1_contract.md`, and this report.

Entry supersedes digests use SHA256 of the predecessor entry encoded as UTF-8
JSON with `ensure_ascii=False`, `sort_keys=True`, compact separators. Top-level
supersedes digests use the complete predecessor snapshot's LF bytes. Released
r0001/r0002 files remain unchanged. Layouts remain r0002.

## LF SHA256 and HL capacity work

Exactly two **existing capacity-pinned files** changed:

| File | Prior LF SHA256 | New LF SHA256 |
|---|---|---|
| `stocklookup_core/evidence/dual_reader_transcription.py` | `167d838d9510f6bafc6749891d0aac2dc694b82ccaef66d65f812d5cdaf73cdf` | `1a98152d96f2617c68026fc0364aea89f5a61a0545ec1df7c6963e137ebff613` |
| `tools/run_dual_reader_transcription_admission.py` | `3943e626dc6691cf70f0624af72c85f162847fa2605b684b9db640034c84872b` | `fc416cd67ac736e53aa77b60f2e676359e7ab046baf69b31fa07d64b0644240f` |

| New immutable revision | LF SHA256 |
|---|---|
| `config/dual_reader_admissions/r0003.json` | `e6938eb00537dcfc9f1c0975e746ea2c373db785dd4e50392f489b368b6e7982` |
| `config/official_financial_issuers/r0003.json` | `7225337b11004bc42970b32df846fa1b06db98f9cbfd4a2c09d6d6674b0187ed` |

The admission registry remains offline-only. The new shared issuer snapshot must
be included in HL's capacity source closure and selected as issuer revision 3
through the existing Registry A gate; layouts stay revision 2. No additional
approval mechanism is added. The current protected capacity receipt still selects
r0002, so a bound Daily process refuses this explicit r0003 issuer load until HL
chains the corrective. No capacity pass is claimed. The two protected files
`config/owner_daily_capacity_qualification.json` and
`tests/test_owner_daily_host_preflight.py` were verified unchanged. No E-tier
source transition fixture was changed.

## Checks and tests

Using the specified acquisition venv:

```powershell
python -m pytest tests/test_run_dual_reader_transcription_admission.py -q --disable-warnings --maxfail=1
python -m pytest tests/test_d2_admission_enablement.py tests/test_run_dual_reader_transcription_admission.py tests/test_dual_reader_transcription.py tests/test_financial_registry_snapshots.py -q --maxfail=1
```

Both attempts exited 1 with one setup error, before any test body:
`ACTIVE_WORKSPACE_REFUSED:checkout is not the active production writer`, from the
existing autouse fixture importing `tools.run_owner_daily`. The active binding,
HOME/USERPROFILE, test fixture, markers and guards were not changed or bypassed.
No replacement test harness was used. The regressions are **unexecuted**.

Final collection succeeds: **459 tests collected** across those four files,
including 19 new cases. Added cases cover immutable revisions/conservation, EVF
r2 hashes and c2 paths, reader-byte substitution refusal, PAN exact provenance,
PDF/page/image/hash/literal/other-issuer/value/pre-registration refusals, and Git
detached-positive/wrong-HEAD/dirty/nonancestor/Git-error/short-pin cases.

Separate read-only engineering checks, not admission or regression certification:

- Both r0003 files pass the existing strict registry loader; all five changed
  Python files parse; `git diff --check` passes.
- All nine specs' original registered reader bytes pass input/hash/chronology
  validation against their actual retained observations and the check's current
  timestamp. All three PAN pairs match the new exact issuer provenance. No proof,
  completed admission, qualified metadata or admitted rows were generated.
- The new release checker returns `VERIFIED` against the supplied detached
  read-only prior release `81076ed4b0f4bd77c093367806504fb1b22b5c40`, with required
  ancestor `8047c443c5f51041c3b5a0a597c0c1cbcd42e4f9`. That checkout was not edited;
  this verifies the ownership fix, not release of this development candidate.
- The local post-release PowerShell sequence parses; it was not executed.

## Exact remaining OCR requirement

`official_financial_ocr_table_evidence.materialize_tsv_pages` imports **fitz**
unconditionally at line 238, opens the source PDF at line 246, and calls
`_render_image_bytes` (line 131, its own fitz import at line 133) for 240-DPI gray
page rendering. For every actual OCR page it imports **PIL.Image** at line 284
and reads the rendered PNG height for `retain_numeric_glyph_boxes`; this is not
conditional on a superscript being present. Optional orientation/crop paths also
use Pillow, but those options are unnecessary for the present blocker.

Both imports are absent in the supplied interpreter; `pypdf` is available. No
package was installed, dependency declaration changed, or OCR substitute invented.
The released materialization path strictly needs Owner-authorized availability of
PyMuPDF (the distribution providing `fitz`) and Pillow, plus a working Tesseract
binary with `vie+eng` models under the existing 240-DPI/gray/PSM-6 TSV contract.
Dependency availability by itself proves no financial claim.

The 36 cells need real retained OCR page/token/image/hash proofs and independently
qualified document metadata/assurance envelopes for all nine documents. The prior
attempt's bounded page sets are SSI 1–9 and 17, EVF 1–8 and 11, PAN 1–8 and 12;
assurance report/conclusion pages are SSI 8–9 and EVF/PAN 6–7. Preserve native-first
routing and all existing fallback restrictions. Do not rename the old blocked
envelopes as qualified. EVF additionally needs actual same-document independent
explicit scope readings; r2's statement-page scope nulls remain null. SSI code 201
still needs conforming same-PDF appropriation-note/basis evidence; this task does
not relax its predicate or infer a missing original-current H1 basis.

## Admission sequence after release

Machine-specific commands are in the local operator document
`.stocklookup/scratch/D2_ADMISSION_AFTER_RELEASE.md`; its exact nine-spec sequence
is `.stocklookup/scratch/admission_after_release.ps1`. The checks/digests are in
`.stocklookup/scratch/engineering_checks.json`. These are ignored local task
deliverables, not release files or qualification evidence.

HL must first admit/validate/release the candidate and chain capacity as above.
Then supply the exact new release commit and its detached checkout, and actual
qualified proof inputs. The sequence verifies that exact release and ancestry
from starting main and admission enablement, refuses an existing landing root,
copies only verified original PDFs/manifests into fresh scratch, and invokes all
nine specs using the unchanged original reader packages. It captures real exit
codes/stdout/stderr. SSI/EVF supplements are passed only as real files; EVF scope
is required. It neither manufactures proofs nor installs dependencies. No current
admission can complete while qualified OCR/source proofs are unavailable.

BLOCKED:ACTIVE_WORKSPACE_GUARD_PREVENTS_PYTEST;QUALIFIED_SOURCE_PROOFS_PENDING
