# Phase 1-C — retained official PDF parse cache (2026-12-05)

Lane `STOCKLOOKUP_PHASE1C_FINANCIAL_PARSE_CACHE_20261205`. Implementation: Codex; review, tests for the
native projection path, capacity successor and release: Claude HL.

## Measured cause (retained 2026-12-04 inputs, offline)

`_load_dual_reader_ttm_research_overlay` (Valuation B, POW/NVL/HAH): 302.9 s, of which instrumented PDF
work 281.7 s (93 %), non-PDF admission/feature work 21.2 s; peak RSS 0.33 GiB. The same nine retained
PDFs were re-decoded every Daily (74 parser calls).

## Change

`stocklookup_core/evidence/document_parse_cache.py` caches only session-independent parser output:
(1) pypdf page text for the pages a document's rows require, (2) the native verification projection
(artifact identity, empty-candidate flags, page text). Key = document SHA-256, parser version,
extraction code identity (cache module, or the native builder's source files and registry), config digest
with output kind. Entries are canonical JSON with a content digest, written once (`O_EXCL`), read with
strict validation; a miss, corruption or any cache error reparses and never adopts or overwrites the entry.
Bounded to 128 entries / 256 MiB under the runtime role (`evidence-cache/official-document-parse-v1`),
never inside a sealed session. Admission, proof replay, knowledge cutoff, caveat binding and every
decision-session step still run on every Daily; nested admissions reuse the verified pages through a
scoped context.

## Equivalence and effect (MEASURED, behavioral oracle on retained 2026-12-04)

| Run | Overlay wall | Overlay hash | Financial V2 artifact (854,715 canonical B) |
|---|---|---|---|
| No cache | 338.3 s | `864a18…51336` | `590b4022…01e4d6`, identity `…06402f5` |
| Cold (first Daily) | 51.3 s | identical | identical (18 writes) |
| Warm | 6.2 s (0 `PdfReader` calls, peak RSS 0.12 GiB) | identical | identical (18 verified hits) |

Exact parity (bytes and artifact identity); no numerical tolerance needed. Expected live effect on
`enrichment:integrated_investment_decision_product` (715 s on 2026-12-04): about -4.5 to -5.5 min from
the second Daily on; measured at the next Owner Dailies.
