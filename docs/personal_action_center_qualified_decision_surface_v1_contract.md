# Personal Action Center qualified decision surface V1

Milestone `PERSONAL_ACTION_CENTER_QUALIFIED_DECISION_SURFACE_V1`, presentation wave.
Contract `qualified_decision_surface/v1`. Authority effect NONE.

It builds on:
- [monetary-unit integrity](portfolio_monetary_unit_integrity_v1_contract.md) (R1);
- the [retained-evidence root safety](action_center_retained_evidence_root_safety_v1_contract.md)
  corrective (S1).

Activation waits for the first qualified live T: Daily acceptance.

## Gap

The ordinary Action Center rebuilt its own discovery lanes and listed 344 names in
alphabetical order, with no tier and no conditions. Its watchlist and holding lines
printed only the remapped action, so `EARLY_WATCH` read as `WAIT_FOR_CONFIRMATION`.

The sealed Daily Integrated Brief already owns the decision summary. It provides:
- the opportunity sets, from `classify_opportunity_set`, with their documented
  `ordering_method`;
- what changed against the previous qualified session;
- watchlist posture transitions.

The Brief was consumed by the AI handoff, but not by the Owner's Action Center.

## Source binding

`resolve_sealed_daily_brief` requires all of the following:
- **Registry.** The governed registry records `COMPLETED_RETAINED_EVIDENCE` with
  `trading_day_valid`.
- **Operation record.** Exactly one `LOCAL_COMPLETE` canonical operation record names
  the sealed Producer operation.
- **Manifest.** That operation's manifest has the same session and names the loaded
  Integrated Decision identity and the Brief identity.
- **Brief identity.** The Brief's content identity is recomputed with
  `daily_integrated_decision_brief.content_identity`.
- **Wrapper.** The wrapper's session, operation and Integrated Decision bindings match.
- **Strict decode.** Each file is size-bounded, and duplicate keys or non-finite
  numbers refuse.

Each displayed row's `decision_identity` is recomputed with the Integrated Decision's
own function, and a mismatch withholds the row. The full 1.4 GB Integrated Decision is
not re-hashed in phase 8. It is materialized once and shared with the portfolio
decision (`integrated_decision_artifact=`), which avoids the earlier second full load.

Any failure yields `qualified_decision_surface.status = UNAVAILABLE` with its reason and
`NO_RECONSTRUCTED_CLASSIFICATION_SUBSTITUTED`. The rest of the Action Center is
produced as before.

## Content

- **`today`** passes through the Brief: market regime and posture distribution, the
  what-changed lists with counts, transition counts, risk summary and comparison
  metadata.
- **`holdings` and `watchlist`** restate each Integrated Decision record:
  - canonical posture and condition class, with `EARLY_WATCH` kept distinct, beside
    the unchanged action remap;
  - Brief opportunity set and priority tier (research attention only);
  - why-now, setup, evidence currency and price freshness;
  - trigger and invalidation, where numbers follow the existing PR157 withholding
    rule;
  - counter-thesis, material uncertainties, missing-evidence effect and axis fitness;
  - portfolio truth from R1: weight status, sleeve share and binding state.

  Transitions come from the Brief watchlist record and `watchlist_posture_changes`.
  The status is one of `AVAILABLE`, `NOT_COMPARABLE_POLICY_CHANGE`,
  `UNAVAILABLE_NOT_IN_PRODUCER_WATCHLIST`, `UNAVAILABLE` (no previous qualified
  session) or `BRIEF_DECISION_IDENTITY_MISMATCH`.
- **`opportunities`** has two groups:
  - research now: `ACTIONABLE_NOW`, `RETEST_CANDIDATES`;
  - awaiting confirmation: `EARLY_SETUPS`, `CONSTRUCTIVE_NO_NEW_ENTRY`.

  Each set keeps the Brief's order and count. It shows the first 10 after owner
  exclusions, and its `selection_rule` explains why a name is shown or not. Context
  counts cover risk/avoid, extended, hold/manage and insufficient research. The Brief's
  highest-risk names are listed.
- **Capital rotation** destinations follow the Brief ordering when the Brief is bound.
- **Quant risk display** compares risk shares with capital weights on the
  equity-sleeve basis, where both sum to one. NAV-scaled sensitivity appears only with
  qualified NAV weights. Unavailable exposure is printed with its status.

## Boundaries

There is no new posture, score, rank, probability, target, size or AI text.
`PRIORITY_NOW` and the sets are research attention, not BUY/SELL. A transition is a
label, not an outcome. A future trigger is not an observed event. Invalidation is
analytical, not a stop order. Output stays private and local.

## Validation

The synthetic tests in `tests/test_personal_investment_decision_action_center.py`
(`test_qualified_*`, `test_resolve_sealed_brief_*`, `test_retained_resolver_*`) cover:
- a default-identity guard;
- the posture and `EARLY_WATCH` rendering;
- Brief order, counts, exclusions and the display limit;
- the transition states;
- counter-thesis and numeric withholding;
- strong stock in weak breadth;
- the deterioration veto;
- tampered identities and an unavailable source;
- holding unit truth;
- sealed-Brief binding and its fail-closed cases;
- a single Integrated Decision load;
- retained-root reading.

The 19 initially failing tests were caused by two fixture bugs in the tests
themselves: a duplicated `evidence_currency` keyword, and a watchlist naming a ticker
absent from the fixture. No assertion was relaxed.
