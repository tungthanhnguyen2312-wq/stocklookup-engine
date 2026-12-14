# Private company research view v1

The LOCAL investment workspace displays [cards](company_research_cards_contract.md),
[proposed conditions](company_research_conditions_contract.md) and the
[desk](company_research_desk_contract.md) in the existing dossier. This is private
retrospective research on a selected sample. Latest restatements can introduce
hindsight. Vendor audit metadata requires checking original reports. Notes remain
qualitative and attributed. No PIT, investment advice, execution, publication,
new valuation model, threshold or Daily authority follows.

## Private Dashboard refresh

Opening the default private Dashboard mounts the newest complete retained company
research batch dated on or before the Dashboard session. In the production layout,
the opener reads the workspace's sibling private-research/company-research directory.
The dated folder contains cards-run/cards, conditions/conditions.json and
desk/research_desk.json. A custom Dashboard directory can opt in with
--company-research-root. Check-only mode remains read-only.

The opener verifies the retained reports before writing and leaves the Dashboard
available if research refresh is rejected. The Daily build has no research
regeneration or provider dependency. A reused batch still shows its original
valuation session.

After regenerating cards, conditions and desk, the offline tool can also refresh
an isolated LOCAL surface directly.

```text
python -B tools/refresh_private_company_research.py --cards RUN --conditions conditions.json --desk research_desk.json --private-dashboard PRIVATE_DIR
```

Use a directory containing ticker JSON or its parent RUN. Refresh conditions
and then the desk when cards change. The Python builder takes these three input
paths, checks the current raw card SHA-256 map against both reports and replays
the desk builder. The desk records upstream hashes, not a digest of the entire
condition report. The projection records both report file digests separately.

Writes require LOCAL data/build_info.json outside Git. Use `--dry-run` to
preview bytes and new mounts without writes, including on a scratch copy.
The one-line result hashes the compact ticker-sorted JSON card digest map
and reports both file hashes. An empty mounted_pages means no new insertion.
Check for an existing marker or a missing dossier anchor.

## Output

`data/company_research.json` and its `data/company_research.js` global
`window.STOCK_LOOKUP_COMPANY_RESEARCH` share schema
`private_company_research_view/v1`. Plain FY core, metrics and sector cells
serialize in cell_fields order [value, status, reason]. Annotated cells retain
their objects. Raw inputs and repeated discovery diagnostics are omitted.
Keep original units, signs, gaps, flags, and reasons. The valuation price
session is independent of fiscal years. The view formats growth and return
fractions as percentages, and renders P/E, P/B and other named multiples with ×.

`assets/js/private-company-research.js` checks LOCAL before loading the JS
copy for offline use. Open `investment-workspace.html?ticker=HPG&view=dossier`.
The desk links follow supplied membership, including automatic review entries.
Keep the entire directory private. The display guard is not access control.
