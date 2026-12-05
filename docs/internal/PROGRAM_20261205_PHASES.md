# Approved program 2026-12-05 — Phase 0–4 (handoff note)

Owner approval: 2026-12-05, after the independent strategic review
(`C:\StockLookupRemote\reports\STOCKLOOKUP_STRATEGIC_REVIEW_20261205\CLAUDE_INDEPENDENT_STRATEGIC_REVIEW.md`,
host-local evidence, not repository authority). This note lets any successor agent continue the
program without chat history. Execution state is native: run
`python tools/stocklookup_roadmap.py --state-file <coordinator>/docs/ROADMAP_STATE.json --repo <coordinator> --json`
with the tool from current `main` (the coordinator checkout's own tool predates succession).

## Product goal

After each session, on one personal machine, the Owner answers six questions from provenance-backed
numbers **without opening an AI**: (1) market state; (2) what changed for each held ticker; (3) which
investable tickers are unusually cheap/expensive and why; (4) earnings, cash-flow and dividend
quality of a company; (5) where portfolio risk concentrates; (6) how right past calls were (needs
years of data). AI is a value-add layer (critique, hard documents, new information), not the pipeline.
Progress metric: questions answered on the private surface, and for how many investable tickers.

## Phases and exit measurements

| Phase | Exit (measured on real Owner Dailies) |
|---|---|
| 0 Operational survival | 2 Dailies ≤ 6 GiB net growth each; `T:` ≥ 150 GiB free; preflight READY at ≥ 1,000 traded tickers or IID margin ≥ 15 %; decision data byte-identical apart from fields removed from the IID |
| 1 Lean Daily & AI-independent surface | Daily ≤ 45 min; Job Object peak commit ≤ 5 GiB; ≤ 1 GiB net growth/session; private surface current after each of 10 consecutive Dailies; questions 1–2 answered there |
| 2 Financial data automation | Golden benchmark (HPG, SSI, PAN, POW, EVF, NVL, HAH, one bank) in CI, 100 % pass; ≥ 80 % of Tier 1 with research P/E TTM, parent P/B, ROE, cash-dividend history; EPS WASO > 0 for the golden set; coverage reported on the Tier 1 denominator |
| 3 Investment decision workbench | Questions 3–5 answered for Tier 1 without AI (reverse DCF, own-history P/E–P/B bands, CFO/parent NPAT, dividend durability, real-position risk, watchlist alerts) |
| 4 Learning & calibration | Starts at ≥ 120 sessions of T+ depth incl. T+60 across regimes; before that only compact append-only accumulation |

Phase 2 rules: extend existing code (`corporate_action_events.py`, share-basis reconciliation, WASO
slots) rather than new schemas; form families (`CORPORATE`, `BANK`, `SECURITIES`, `INSURANCE`,
`FINANCE_COMPANY`) with a per-period template version, not circular numbers; printed-EPS cross-check
with a 2 % tolerance; golden expected values come from source documents and are reconciled by
someone other than the engine author. D3 screening for the investable universe, D4 for holdings,
watchlist and golden set.

## Not in the next six months

Market-wide parser/OCR expansion; multi-year DCF with default assumptions; a new storage engine;
paid data; universe-wide intrinsic payloads for BLOCKED tickers; full-universe NDJSON; cross-AI
review rounds.

## Working model

- One executor per scope; the Head Leader (integration owner) admits lanes, owns architecture,
  semantics, shared paths (capacity receipt, compact docs, Daily gate pins), integration, CI,
  merge and release. Implementation may be delegated; the delegate's validation path is fixed in
  its brief (same host, focused tests with empty `HOME`/`USERPROFILE`, bounded replays only).
- Agents on this host (2026-12-05): Antigravity (`agy`, Gemini and Claude models) runs shell and
  tests headless; Codex CLI currently cannot start its Windows sandbox; the standalone Gemini CLI is
  retired for this account (use Gemini models through Antigravity).
- Owner-reserved: launching Daily, real trading, risk/goal changes, costs/licences, deletion of PIT/T0.
- No new governance layer, no strategy documents beyond this note until Phase 1 ends.

## Pin-chain simplification (started in 0-D)

Capacity-receipt successors from Phase 0-D on follow one standard schema and are peeled generically
by `tests/_capacity_receipt_chain.py` (append the successor name to `STANDARD_SUCCESSORS`). They need
no bespoke `*_prior_bytes` block in `tools/verify_retention_reader_transition.py` as long as they do
not change an E4 source.

## Verification rules for optimization work (Owner supplement, 2026-12-05)

AI may change an implementation; it may not change the standard that proves it correct.

- Profile first, from existing progress logs and telemetry; unmeasured values are `NOT_MEASURED`
  (never wall minus CPU). Fix the 1-2 largest measured stages only. Technology order: remove
  redundant work, then Python streaming/incremental, then SQLite/I/O, then benchmarked native-backed
  libraries (orjson, Polars, DuckDB) under existing authority; custom Rust/PyO3 only for a proven
  CPU-bound batch boundary. No rewrite.
- Behavioral oracle: pinned baseline commit on the same retained immutable inputs, offline and
  sequential, no provider calls, no writes to PIT/T0/sealed sessions; keep digests and bounded
  mismatch records only. Financial oracle: source documents and independently reconciled golden
  values; a baseline business bug is recorded and fixed in its own scope, never reproduced or
  silently fixed in a performance patch.
- Parity levels: exact (identity, integers, money per contract, units, dates, PIT, provenance,
  eligibility, authority, missing states, contract bytes); numerical (per-metric tolerance fixed
  before evaluation, explicit null/NaN/near-zero rules, never widened to pass); decision (gates,
  classification, ranking/ties, posture, triggers). No aggregate parity percentage is an acceptance bar.
- Protected baseline: golden/contract/authority/PIT tests, fixtures, expected outputs, reference
  hashes and their helpers are not edited by the optimizing agent; a deliberate contract change goes
  through its approval with rationale and expected difference. Agents add tests freely; never remove
  assertions, loosen tolerances or fixtures, or add skip/xfail to hide a regression.
- Loops: inner (agent focused tests and diff), outer (bounded retained-session replay, resource
  measurement, CI/release gates), memory (a recurring failure becomes a test or invariant, not a document).
- Known trap: `daily_session_level2_package.py` and the other E4 sources feed the E4 v2 code digest;
  changing them resets incremental feedback reuse and needs an explicit E4 transition.
