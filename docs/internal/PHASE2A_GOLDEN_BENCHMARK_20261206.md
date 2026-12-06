# Phase 2-A — Golden financial benchmark in CI (2026-12-06)

Lane `STOCKLOOKUP_PHASE2A_GOLDEN_BENCHMARK_20261206`. Tests only: no Daily source, capacity pin or
analytical authority changes.

- Fixture `tests/fixtures/golden_benchmark/golden_benchmark_v1.json` (LF sha256 `c67d5aae…dcd941`; CRLF build `cb343cbe…6da19`): 311
  records, 8 issuers (HPG, SSI, PAN, POW, EVF, NVL, HAH, VCB), 19 retained official filings bound by
  SHA-256. Values read by two independent readers (Gemini/Antigravity, Codex), two disagreements
  adjudicated by footing; v1 separates the printed form code from the derived form category, keeps
  as-printed and normalized values, and distinguishes `PRINTED`, `PRINTED_DASH`, `NOT_PRINTED`,
  `NOT_APPLICABLE`. Builder and v0/adjudication evidence are kept outside the repo in the program
  evidence folder; the 193 MB of PDFs are not committed.
- `tests/_golden_benchmark.py`: schema validator and comparator. Decimal-only base-unit comparison
  with tolerances fixed per unit before any engine evaluation (shares and percent of par exact, VND
  relative 0.1 %, VND/share ±0.5). Absent states must stay null; a printed dash may be zero only with
  `PRINTED_DASH` provenance where the record allows it. Every observed value must name the exact source
  document hash. Acceptance is every record `PASS`; no aggregate percentage.
- `tests/test_golden_benchmark.py`: protected fixture digest, schema validation, tolerance pins and
  comparator boundary tests (self-check passes 311/311).

Next (2-B): an offline engine runner that reads the retained filings with the existing financial
extraction and writes a `golden_benchmark_observations/v1` file bound to the benchmark digest and the
engine code identity; CI compares the committed observations, and the Phase 2 exit is 100 % `PASS`.
