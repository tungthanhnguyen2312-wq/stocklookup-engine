# Company research conditions v1

These Owner-editable proposals describe observations on [company research cards](company_research_cards_contract.md).
The label is `RESEARCH_CONDITIONS_PROPOSED_NOT_STRATEGY`. The selected sample has
survivorship bias. Restatements can change past years. All results retain
`PRIVATE_RETROSPECTIVE_RESEARCH`, `LATEST_RESTATED_NOT_PIT` and authority `NONE`.
Keep reports local and outside Git. No score, verdict, historical knowledge claim,
automatic invalidation, publication or Daily integration follows.

## Local use

```text
python -I -B tools/run_company_research_conditions.py --cards <current> --conditions docs/company_research_conditions.example.json [--previous <prior>] --out .stocklookup/scratch/<fresh-name>
```

Each input directory can be the card runner's output or its `cards/` child.
Use matching card definitions and units. The caller supplies snapshot order.
No filesystem timestamps, live data, discovery of earlier snapshots or state writes
are used. The runner loads all alphanumeric ticker JSON files and rejects duplicate JSON
keys and requires a new output directory. It writes UTF-8 `conditions.json` with
SHA-256 digests of the configuration and consumed files by snapshot, and Vietnamese
`conditions.md`. Identical inputs produce identical bytes.

## Audit triggers

`audit_triggers.source_tier` is `VOWNER_PRIVATE_VENDOR_METADATA`. The separate
`audit_triggers.tickers` section covers the union of current, previous and
configured tickers. Three built-in PROPOSED RENEW_RESEARCH observations check
exact membership in the card's `audit_flags` list using internal FLAG_IN_LIST.
They share the snapshot transition rules below and never enter proposal counts.

- LATEST_ANNUAL_QUALIFIED and LATEST_REVIEW_QUALIFIED each prompt reading the
  basis for the qualification before relying on the reported figures.
- EMPHASIS_OF_MATTER_RECENT prompts reading the emphasis paragraph.
- NO_VOWNER_COVERAGE overrides every flag and yields DATA_UNAVAILABLE for all
  three checks. Missing or malformed lists and conflicting evidence tiers also
  yield DATA_UNAVAILABLE. An empty list yields three NOT_MET observations.

The list describes a snapshot, so its operand has no assigned FY. Vendor metadata
cannot establish the basis for an opinion or any legal conclusion.

## Editing the [example](company_research_conditions.example.json)

The JSON object has exactly `schema` equal to `company_research_conditions/v1`
and `conditions` mapping uppercase alphanumeric tickers to nonempty lists.
Each entry requires a ticker-local unique string `id`, matching `ticker`,
`role`, `metric_path`, `test`, nonempty text `rationale_vi` and `evidence_needed`,
and `status` equal to `PROPOSED`. Roles are STRENGTHEN, WEAKEN, RENEW_RESEARCH
or POTENTIAL_INVALIDATION. Extra fields, numeric thresholds, arbitrary expressions,
user-defined cross-metric comparisons and nested persistence are rejected.

Use `years.<FY>.core.cfo` for the latest fiscal year in each snapshot. Replace
`<FY>` with a four-digit year for an explicit anchor. The three supported annual
blocks for general tests are `core`, `metrics` and `sector`. These paths identify
a metric cell including its status. A `summary` cell such as
`summary.cfo_to_pat` supports a single sign or flag test. Summary operands retain
matched years, CAGR endpoints or years contributing to median parent ROE.
A null path always means DATA_UNAVAILABLE. Its test is inert until the proposal
has a supported metric. NPL, CAR and notes-only questions stay explicit.

| Test | Meaning |
|---|---|
| SIGN_POSITIVE / SIGN_NEGATIVE | Strictly above / below zero |
| FLAG_TRUE / FLAG_FALSE | Exact boolean, without numeric coercion |
| INCREASES_YOY / DECREASES_YOY | Strict rise / fall from the immediately preceding FY |
| `{"kind":"INCREASES_YOY","expected":false}` | Direction test with boolean expectation. Either direction accepts this form. Flat debt satisfies HPG's non-increase condition. |
| `{"kind":"CONSECUTIVE_FY","n":2,"inner":"FLAG_TRUE"}` | Every annual test through the anchor must hold. Integer n ranges from 1 to 3. A direction test uses n+1 observations. |

Four fixed tests accept only their example paths and cannot be nested.

- NEGATIVE_CFO_POSITIVE_PAT checks negative core CFO and positive core total PAT
  in the same latest FY. Both signs must hold.
- INVENTORY_OUTGROWS_SALES compares percentage growth of `inputs.inventory`
  and `core.sales` over adjacent years by cross multiplication. Nonpositive
  bases give NON_COMPARABLE. CIP_INCREASES_YOY checks a strict increase in
  `inputs.cip`. These two raw balances lack cell statuses and are retained as
  RAW_CARD_INPUT proxies for these checks only. A suspect year blocks comparison.
- TWO_QUALIFIED_ANNUALS checks unique annual `Năm/YYYY` entries in
  `audit_evidence.entries` for the latest card FY and its predecessor.
  Both must be QUALIFIED_EXCEPT_FOR. UNMODIFIED breaks persistence. Missing,
  ambiguous or unknown annual evidence yields DATA_UNAVAILABLE. A conflicting
  latest annual flag yields NON_COMPARABLE. Interim reviews never count.

HPG's two strengthening conditions are independent. SSI's loan ratio includes
other loans and remains a PROXY. EVF uses a decline in allowance to gross loans
as a separate research question. It cannot establish relative growth of loans
and equity. GAS gross margin and CTR operating cash flow prompt separate reviews
and cannot establish LNG volumes or related-party exposure.

## Results and comparison

`evaluate(conditions, current_cards, previous_cards=None)` accepts parsed config
and ticker-to-card maps. Cards must match the ticker, v1 schema, tier and vintage.
The `company_research_condition_results/v1` output groups proposals by ticker,
retains list order and counts each result separately by role. Each observation
includes the original proposal and chronological operands with FY, value, status
and source reason. Values retain card units and ratios remain fractions.

- VALID and PROXY cells can yield MET or NOT_MET. PROXY limitations remain visible.
- An explicit metric status outside those two, including UNAVAILABLE, produces
  NON_COMPARABLE, as do incompatible types and changes in annual closing quarter
  within the window. An excluded status takes precedence over a missing peer.
- Missing cards, absent years or cells, and null usable values yield DATA_UNAVAILABLE.
  No substitution of older years, zero filling or partial persistence is allowed.

With a prior snapshot, both sides use the same proposal. The prior result and
operands appear under `previous`. NOT_MET to MET gives NEWLY_MET, the reverse
gives NO_LONGER_MET, and identical results give UNCHANGED. A change involving
an unresolved result or a change in card template or unit gives a null transition.
Without a prior snapshot, both comparison fields are omitted. A transition may
reflect a restatement or a new FY and does not establish when information became known.
