"""Isolated demonstration: real PUBLIC 2026-09-08 Integrated Decision evidence +
SYNTHETIC portfolio/account data only.

The security-level records below (FPT, DCM, PNJ, QNS, HPG, VNM) are read from a
small extract of the retained, real, PUBLIC
``integrated_investment_decision_product/v1`` artifact for session 2026-09-08
(``.stocklookup/scratch/public_security_decisions_20260908_extract.json``, or the
retained producer evidence directly if the extract is absent). Every portfolio,
account, cash, and margin figure in this file is fabricated. The two are never
combined with the owner's real private financial values -- the owner's real
workbook is OWNER_INPUT_NOT_PRESENT (docs/DECISIONS.md, 2026-09-08).

Skips (does not fail) when neither the extract nor the retained producer evidence
is present on this machine, matching the repository's `tests/_runtime_root.py`
`require_runtime_path` skip convention for generated/retained evidence.
"""
from __future__ import annotations

import json
import unittest
from pathlib import Path

import portfolio_aware_investment_decision as pad

SOURCE_ROOT = Path(__file__).resolve().parents[1]
EXTRACT_PATH = SOURCE_ROOT / ".stocklookup" / "scratch" / "public_security_decisions_20260908_extract.json"
FULL_EVIDENCE_PATH = (
    SOURCE_ROOT / "operations-review" / "integrated-investment-decision-product-v1-20260908"
    / "integrated_investment_decision_product_artifact.json"
)
_EXTRACT_TICKERS = ("FPT", "DCM", "PNJ", "QNS", "HPG", "VNM")


def _load_public_security_decisions() -> dict:
    if EXTRACT_PATH.exists():
        return json.loads(EXTRACT_PATH.read_text(encoding="utf-8"))["records"]
    if FULL_EVIDENCE_PATH.exists():
        full = json.loads(FULL_EVIDENCE_PATH.read_text(encoding="utf-8"))
        return {ticker: full["records"][ticker] for ticker in _EXTRACT_TICKERS if ticker in full["records"]}
    raise unittest.SkipTest(
        "retained 2026-09-08 integrated_investment_decision_product evidence is not present on this "
        "machine (neither the scratch extract nor the full retained artifact was found); this "
        "demonstration requires real retained PUBLIC producer evidence and is skipped, not faked."
    )


def _snapshot(*, positions=None, account=None, policy=None):
    account_fields = {
        "as_of_date": "2026-09-08", "currency": "VND",
        "cash_available": None, "cash_reserved": None, "margin_debt": None,
        "margin_available_minimum": None, "margin_available_maximum": None,
        "annual_margin_rate_percent": None, "accrued_margin_interest": None,
        "net_asset_value": None, "gross_market_value": None,
    }
    account_fields.update(account or {})
    effective_fields = {
        "risk_budget_per_investment_decision_to_nav": "0.01",
        "max_single_position_weight": "0.30",
        "max_sector_weight": "0.45",
        "max_gross_exposure_to_nav": "1.15",
        "max_margin_debt_to_nav": "0.15",
        "minimum_cash_reserve_to_nav": "0.05",
        "max_margin_rate_percent_for_new_leveraged_exposure": "15.0",
    }
    effective_fields.update(policy or {})
    return {
        "schema_version": "portfolio_snapshot_v1", "contract_version": "portfolio_snapshot/v1",
        "artifact_identity": "portfolio_snapshot:synthetic-demonstration",
        "snapshot_as_of_date": "2026-09-08", "positions": positions or [],
        "account_snapshot": {"fields": account_fields},
        "portfolio_policy": {"effective_fields": effective_fields},
    }


def _position(ticker, quantity):
    return {"ticker": ticker, "current_quantity": str(quantity), "current_position_cost_basis_per_share": None}


class TestSameSecurityDifferentPortfolioActions20260908(unittest.TestCase):
    """FPT is ACCUMULATE_ON_RETEST in the real 2026-09-08 evidence (trigger 73.2, invalidation
    70.7, a genuine ~2.5 downside) -- the same attractive, add-eligible security throughout.
    Only the (synthetic) portfolio side changes across scenarios below."""

    @classmethod
    def setUpClass(cls):
        cls.records = _load_public_security_decisions()
        cls.fpt = cls.records["FPT"]
        assert cls.fpt["research_action_posture"] == "ACCUMULATE_ON_RETEST"
        assert cls.fpt["trigger"]["trigger_level"] == 73.2
        assert cls.fpt["invalidation"]["invalidation_level"] == 70.7

    def _decide(self, snapshot, **prices_kwargs):
        state = pad.derive_portfolio_state(portfolio_snapshot=snapshot, **prices_kwargs)
        return pad.build_ticker_portfolio_aware_decision(ticker="FPT", portfolio_state=state, security_decision=self.fpt)

    def test_low_concentration_allows_the_add(self):
        # Scenario A: low concentration + known (governed) sector.
        snapshot = _snapshot(account={"cash_available": "5000000000", "net_asset_value": "5000000000"})
        record = self._decide(snapshot, sector_by_ticker={"FPT": "TECHNOLOGY"})
        self.assertEqual(record["portfolio_action_research"], "ADD_WITHIN_RISK_CEILING")
        self.assertEqual(record["portfolio_constraint_completeness"], "FULL")
        self.assertGreater(record["portfolio_risk_quantity_ceiling"], 0)

    def test_sector_missing_is_explicit_partial_not_unconstrained(self):
        # Scenario D: sector genuinely unavailable -- proves the output is explicit partial
        # constraint qualification, never described as "unconstrained" or fully qualified.
        snapshot = _snapshot(account={"cash_available": "5000000000", "net_asset_value": "5000000000"})
        record = self._decide(snapshot)  # no sector_by_ticker, no governed_sector_snapshot
        self.assertEqual(record["sector_constraint"]["status"], "NOT_EVALUATED_MISSING_SECTOR")
        self.assertNotEqual(record["sector_constraint"]["status"], "UNCONSTRAINED")
        self.assertEqual(record["portfolio_constraint_completeness"], "PARTIAL")
        self.assertEqual(record["constraints_not_evaluated"], ["SECTOR"])
        self.assertEqual(record["portfolio_action_research"], "ADD_WITHIN_EVALUATED_CONSTRAINTS")
        self.assertNotEqual(record["portfolio_action_research"], "ADD_WITHIN_RISK_CEILING")
        # Independently evaluable constraints (single-position, cash reserve, risk budget) are untouched.
        self.assertEqual(record["single_position_constraint"]["status"], "WITHIN_LIMIT")
        self.assertGreater(record["portfolio_risk_quantity_ceiling"], 0)

    def test_sector_cap_binding_blocks_the_add(self):
        # Scenario C: sector cap binding -- FPT is added to an already sector-saturated book.
        snapshot = _snapshot(
            positions=[_position("CTG", 40_000_000)],  # a synthetic same-sector holding for this scenario only
            account={"cash_available": "5000000000", "net_asset_value": "5000000000"},
        )
        record = self._decide(
            snapshot, prices={"CTG": 90}, sector_by_ticker={"FPT": "TECHNOLOGY", "CTG": "TECHNOLOGY"},
        )
        self.assertEqual(record["sector_constraint"]["status"], "LIMIT_BREACH")
        self.assertEqual(record["portfolio_action_research"], "NO_ADD")
        self.assertEqual(record["binding_constraint"], "SECTOR")

    def test_core_holding_plus_tactical_add_respects_total_concentration(self):
        # Scenario G: an existing CORE holding plus a contemplated TACTICAL add on the same
        # ticker -- both lanes are represented, but total exposure still counts toward the
        # single-position cap (never collapsed, never exempted).
        snapshot = _snapshot(
            positions=[_position("FPT", 10_000_000)],
            account={"cash_available": "5000000000", "net_asset_value": "5000000000"},
        )
        record = self._decide(
            snapshot, prices={"FPT": 73.2}, sector_by_ticker={"FPT": "TECHNOLOGY"},
            position_lanes={"FPT": {"CORE": 10_000_000}},
        )
        self.assertEqual(record["existing_position_lane_context"], {"CORE": 10_000_000.0})
        self.assertEqual(record["position_lane"], "TACTICAL")
        self.assertEqual(record["current_quantity"], 10_000_000)  # full existing exposure still counted
        # Tactical invalidation (from the security decision) does not redefine the core thesis --
        # the core holding's own lane label is untouched by the tactical add's risk sizing.
        self.assertIn("CORE", record["existing_position_lane_context"])
        self.assertGreater(record["single_position_constraint"]["observed_weight"], 0)

    def test_excluded_inactive_holding_does_not_participate(self):
        # Scenario H: an excluded/inactive holding never enters an active-portfolio decision.
        snapshot = _snapshot(
            positions=[_position("FPT", 1_000_000)],
            account={"cash_available": "5000000000", "net_asset_value": "5000000000"},
        )
        record = self._decide(snapshot, prices={"FPT": 73.2}, excluded_tickers=["FPT"])
        self.assertEqual(record["position_state"], "EXCLUDED_INACTIVE")
        self.assertEqual(record["portfolio_action_research"], "EXCLUDED_FROM_ACTIVE_PORTFOLIO")

    def test_high_concentration_blocks_the_same_security(self):
        # Already holding FPT at ~35% of NAV (24,000,000 shares * 73.2 / 5,000,000,000) --
        # above the 30% single-position cap.
        snapshot = _snapshot(
            positions=[_position("FPT", 24_000_000)],
            account={"cash_available": "5000000000", "net_asset_value": "5000000000"},
        )
        record = self._decide(snapshot, prices={"FPT": 73.2})
        self.assertEqual(record["position_state"], "HELD_ABOVE_POLICY_CAP")
        self.assertEqual(record["portfolio_action_research"], "OVER_LIMIT_REVIEW")
        self.assertNotIn(record["portfolio_action_research"], {"SELL", "REDUCE"})

    def test_cash_rich_allows_full_cash_funding_of_the_ceiling(self):
        snapshot = _snapshot(account={"cash_available": "5000000000", "net_asset_value": "5000000000"})
        record = self._decide(snapshot, sector_by_ticker={"FPT": "TECHNOLOGY"})
        self.assertEqual(record["portfolio_action_research"], "ADD_WITHIN_RISK_CEILING")
        capacity = record["cash_funding_capacity"]
        self.assertEqual(capacity["status"], "AVAILABLE")
        self.assertGreaterEqual(capacity["max_cash_fundable_quantity"], record["portfolio_risk_quantity_ceiling"])

    def test_cash_constrained_blocks_the_same_security(self):
        # Cash already below the 5% NAV reserve floor.
        snapshot = _snapshot(account={"cash_available": "10000000", "net_asset_value": "5000000000"})
        record = self._decide(snapshot)
        self.assertEqual(record["cash_reserve_constraint"]["status"], "LIMIT_BREACH")
        self.assertEqual(record["portfolio_action_research"], "NO_ADD")
        self.assertEqual(record["binding_constraint"], "CASH_RESERVE")

    def test_margin_expensive_is_not_declared_justified(self):
        snapshot = _snapshot(account={
            "cash_available": "5000000000", "net_asset_value": "5000000000",
            "margin_available_minimum": "200000000", "margin_available_maximum": "500000000",
            "annual_margin_rate_percent": "20.0",  # above the 15% policy ceiling
        })
        record = self._decide(snapshot, sector_by_ticker={"FPT": "TECHNOLOGY"})
        self.assertEqual(record["new_margin_economic_status"], "RATE_EXCEEDS_POLICY_NOT_JUSTIFIED")
        # Cash-funded action is still not blocked merely because leverage economics are unqualified.
        self.assertEqual(record["portfolio_action_research"], "ADD_WITHIN_RISK_CEILING")

    def test_margin_within_policy_still_never_declared_justified(self):
        # Scenario F: margin capacity available but economics unqualified.
        snapshot = _snapshot(account={
            "cash_available": "5000000000", "net_asset_value": "5000000000",
            "margin_available_minimum": "200000000", "margin_available_maximum": "500000000",
            "annual_margin_rate_percent": "12.0",  # within the 15% policy ceiling
        })
        record = self._decide(snapshot, sector_by_ticker={"FPT": "TECHNOLOGY"})
        self.assertEqual(record["new_margin_economic_status"], "UNQUALIFIED_NO_REWARD_BASIS")
        self.assertNotIn("JUSTIFIED", record["new_margin_economic_status"].replace("NOT_JUSTIFIED", ""))
        self.assertEqual(record["margin_capacity_minimum"], 200000000)
        self.assertEqual(record["margin_capacity_maximum"], 500000000)

    def test_security_posture_itself_is_never_mutated_across_any_scenario(self):
        for snapshot in (
            _snapshot(account={"cash_available": "5000000000", "net_asset_value": "5000000000"}),
            _snapshot(positions=[_position("FPT", 24_000_000)], account={"cash_available": "5000000000", "net_asset_value": "5000000000"}),
            _snapshot(account={"cash_available": "10000000", "net_asset_value": "5000000000"}),
        ):
            record = self._decide(snapshot, prices={"FPT": 73.2}) if snapshot["positions"] else self._decide(snapshot)
            self.assertEqual(record["security_research_action_posture"], "ACCUMULATE_ON_RETEST")
            self.assertEqual(record["trigger"], self.fpt["trigger"])
            self.assertEqual(record["invalidation"], self.fpt["invalidation"])

    def test_other_public_tickers_from_the_same_session_retain_their_own_postures(self):
        # HPG is AVOID and QNS is HOLD_DO_NOT_ADD in the real 2026-09-08 evidence -- confirms this
        # module reads, never recomputes, the security-level posture for every ticker, not just FPT.
        snapshot = _snapshot(account={"cash_available": "5000000000", "net_asset_value": "5000000000"})
        state = pad.derive_portfolio_state(portfolio_snapshot=snapshot)
        hpg = pad.build_ticker_portfolio_aware_decision(ticker="HPG", portfolio_state=state, security_decision=self.records["HPG"])
        qns = pad.build_ticker_portfolio_aware_decision(ticker="QNS", portfolio_state=state, security_decision=self.records["QNS"])
        self.assertEqual(hpg["security_research_action_posture"], "AVOID")
        self.assertEqual(hpg["portfolio_action_research"], "AVOID_NO_PORTFOLIO_ACTION")
        self.assertEqual(qns["security_research_action_posture"], "HOLD_DO_NOT_ADD")
        self.assertEqual(qns["portfolio_action_research"], "NO_ADD")


if __name__ == "__main__":
    unittest.main()
