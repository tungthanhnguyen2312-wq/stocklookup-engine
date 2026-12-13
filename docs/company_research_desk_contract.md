# Private company research desk v1

This offline view consumes [company cards](company_research_cards_contract.md)
and [condition results](company_research_conditions_contract.md). It has no PIT,
strategy, execution, publication or Daily authority. It performs no acquisition,
valuation, screening or cross-company ordering by performance.

## Inputs and reproduction

Run `python -B tools/run_company_research_desk.py --cards RUN --conditions FILE --groups FILE --out .stocklookup/scratch/desk-new`.
Use a fresh output directory each time. RUN contains a cards directory or is
that directory. The runner reads ticker JSON files, rejects duplicate JSON keys,
requires v1 inputs and verifies the entire card set against the condition
report's current SHA-256 map. Refresh conditions after refreshing cards.
The Python API `build_research_desk(cards, conditions, groups)` accepts decoded
objects with cards keyed by ticker. Direct callers verify raw bytes upstream.

The private UTF-8 groups object has exactly these four keys.

```json
{
  "holdings": ["HPG"],
  "candidates": ["ACV"],
  "red_flag_review": ["ACV"],
  "research_notes_vi": {
    "HPG": [
      {"text": "Theo dõi dòng tiền sau đầu tư.", "source": "RESEARCH_DESK_20261213.md · mục 1"}
    ]
  }
}
```

Each array may be empty. Use unique uppercase ASCII alphanumeric card tickers.
Holdings and candidates are disjoint. Review may overlap either. Note keys
must appear in a group and map to nonempty arrays of objects with exactly
two nonblank strings. Use an empty object for no notes. Authors supply
verifiable references and keep notes descriptive. Text is reproduced verbatim
inside fenced blocks, never interpreted as instructions or engine inputs.

## Output semantics

`research_desk.json` uses schema `company_research_desk/v1`.
`render_markdown_vi(desk)` produces `research_desk.md`. Both use UTF-8 and
LF, with no clock or host paths added. JSON keys are sorted. Table and note
arrays preserve supplied order. Other tickers are alphabetical. Empty sections
are omitted from Markdown.

- Holdings and candidates show actual FY keys including gaps. Use the longest
  parent PAT CAGR and alternate starts with original sensitivity flags,
  latest FY average parent ROE and CFO after reported capex, summary CFO/PAT
  with its actual window and first/last debt. No backfilling. Show parent P/B
  from books, full-window ROE, operating-margin and EPS P/E, investment cycle,
  within-company positions, audit flags, replacement counts and sector cells.
  Position 1/n means the highest observation in that company's own sample.
- Review includes named tickers plus all supplied cards with audit flags,
  non-calendar FY flags or observed real-estate liquidity or inventory measures.
  The latter are context without any new materiality threshold. A named ticker
  without a signal is explicitly marked. Audit metadata does not establish the
  content of the original report.
- Conditions include MET observations and audit triggers across the input set,
  plus NO_LONGER_MET transitions. Retain roles, tests, operands, previous
  observations and upstream transition labels. Never infer changes.
- Limits cover every card. JSON retains paths, statuses and reasons, source
  tiers, vintage, reconciliation counts and replacement records. Markdown
  groups repeated limits by status and reason across years. Condition hashes
  and audit tier are retained separately.
- Numbers retain upstream status and reason when supplied. Decimal commas
  and two-place rounding apply only to display. Only explicit VND billion
  units receive the tỷ đồng label. Unmarked ratios use source scale.
  A dash indicates missing data. An explicit empty audit list means no
  supplied flags and does not imply a clean opinion.
- Notes remain isolated under the qualitative heading. Keep groups and both
  outputs in private scratch. No desk output feeds an engine.
