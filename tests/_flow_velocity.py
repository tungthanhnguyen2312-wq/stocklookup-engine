"""Sealed, synthetic evidence for current-flow and presentation regressions."""


def velocity(session, ticker="HPG", *, version="v1.2"):
    # Explicit synthetic source binding, sealed with the genuine producer digest.
    from stocklookup_core.research.multi_session_signal_velocity import _identity
    return _identity({
        "schema_version": "1.2.0", "contract_version": "multi_session_signal_velocity/" + version,
        "source_inventory": [{"session": session, "snapshot_identity": "synthetic:presentation:t0", "classification": "QUALIFIED"}],
        "records": [] if ticker is None else [{"ticker": ticker, "session": session, "overall_transition_state": "MIXED_TRANSITION",
                     "source_snapshot_identity": "synthetic:presentation:t0",
                     "evidence_quality": {"state": "COMPLETE_RETAINED_EVIDENCE"},
                     "axes": {"structural_repair": {"state": "REPAIRING", "source_identity": "synthetic:technical"},
                              "setup_maturation": {"state": "EARLY"},
                              "participation_confirmation": {"state": "NEUTRAL"},
                              "market_support": {"state": "MIXED"}, "sector_support": {"state": "MIXED"},
                              "fundamental_trajectory": {"trajectory": {"latest_transition": "UNCHANGED", "recent_direction": "UNCHANGED", "policy_epoch_excluded_observation_count": 0}}},
                     "independent_supporting_axes": [], "contradicting_axes": [], "is_actionable": False}],
    })
