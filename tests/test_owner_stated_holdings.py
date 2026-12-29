import json

import pytest

from stocklookup_core.decision.private_owner_surface import _resolve_holdings


def _write(root, day, rows, as_of=None):
    folder = root / "owner_statements"
    folder.mkdir(exist_ok=True)
    (folder / f"{day}.json").write_text(json.dumps({"as_of": as_of or day, "rows": rows}), encoding="utf-8")


def test_each_session_uses_the_statement_known_then(tmp_path):
    _write(tmp_path, "2026-01-05", [{"ticker": "aaa", "quantity": 100, "cost": 10000}])
    _write(tmp_path, "2026-02-02", [{"ticker": "BBB", "quantity": 200, "cost": 20000}])
    held = lambda day: [(r["ticker"], r["quantity"]) for r in _resolve_holdings(portfolio_root=tmp_path, session=day)["confirmed"]]
    assert held("2026-01-30") == [("AAA", 100)]
    assert held("2026-02-02") == [("BBB", 200)]
    assert _resolve_holdings(portfolio_root=tmp_path, session="2026-01-02")["confirmed"] == []


@pytest.mark.parametrize("rows, as_of", [
    ({}, None),
    ([None], None),
    ([{"ticker": None, "quantity": 1}], None),
    ([{"ticker": "AAA", "quantity": -1}], None),
    ([{"ticker": "AAA", "quantity": float("inf")}], None),
    ([{"ticker": "AAA", "quantity": 1, "cost": "1"}], None),
    ([{"ticker": "AAA", "quantity": 1, "cost": -1}], None),
    ([{"ticker": "AAA", "quantity": 1, "cost": float("nan")}], None),
    ([{"ticker": "AAA", "quantity": 1, "cost": "\ud800"}], None),
    ([{"ticker": "AAA", "quantity": 1}, {"ticker": "AAA", "quantity": 2}], None),
    ([{"ticker": "AAA", "quantity": 1}], "2026-01-04"),
])
def test_a_damaged_statement_is_never_replaced_by_older_holdings(tmp_path, rows, as_of):
    _workbook(tmp_path)
    _write(tmp_path, "2026-01-04", [{"ticker": "BBB", "quantity": 5}])
    _write(tmp_path, "2026-01-05", rows, as_of)
    result = _resolve_holdings(portfolio_root=tmp_path, session="2026-01-05")
    assert result["confirmed"] == [] and result["is_portfolio_holdings"] is False
    assert result["reason"] == "OWNER_STATEMENT_INVALID"


def _workbook(tmp_path):
    folder = tmp_path / "imports" / "one"
    folder.mkdir(parents=True)
    (tmp_path / "latest_import.json").write_text(json.dumps({"relative_directory": "imports/one"}), encoding="utf-8")
    (folder / "portfolio_import_manifest_v1.json").write_text(json.dumps({"artifact_identity": "m", "workbook_sha256": "w"}), encoding="utf-8")
    (folder / "portfolio_snapshot_v1.json").write_text(json.dumps({"reconciliation": {"warning_counts": {}}, "as_of_date": "2025-12-01",
        "positions": [{"ticker": "OLD", "current_position_status": "CURRENT_CONFIRMED", "current_quantity": 5}]}), encoding="utf-8")


def test_the_older_workbook_import_is_history_once_a_statement_exists(tmp_path):
    from stocklookup_core.portfolio.private_portfolio_context import portfolio_status, public_status_summary
    _workbook(tmp_path)
    assert portfolio_status(portfolio_root=tmp_path)["status"] == "READY"
    _write(tmp_path, "2026-01-05", [{"ticker": "AAA", "quantity": 100, "cost": 10000}])
    current = portfolio_status(portfolio_root=tmp_path)
    assert current["status"] == "SUPERSEDED_BY_OWNER_STATEMENT" and current["statement_date"] == "2026-01-05"
    assert public_status_summary(current)["status"] == "SUPERSEDED_BY_OWNER_STATEMENT"
    # A session before the statement keeps the holdings that were known then.
    assert portfolio_status(portfolio_root=tmp_path, session="2026-01-02")["status"] == "READY"
    held = lambda day: [r["ticker"] for r in _resolve_holdings(portfolio_root=tmp_path, session=day)["confirmed"]]
    assert held("2026-01-02") == ["OLD"] and held("2026-01-05") == ["AAA"]


def test_current_statement_precedes_broken_import_and_closed_rows(tmp_path):
    from stocklookup_core.portfolio.private_portfolio_context import portfolio_status, public_status_summary
    from stocklookup_core.portfolio.private_portfolio_research_handoff import build_artifact

    _write(tmp_path, "2026-01-05", [{"ticker": "AAA", "quantity": 0}, {"ticker": "BBB", "quantity": 2, "cost": 0}])
    assert portfolio_status(portfolio_root=tmp_path)["status"] != "NOT_IMPORTED"
    (tmp_path / "latest_import.json").write_text("{")
    status = portfolio_status(portfolio_root=tmp_path)
    assert public_status_summary(status) == {"status": "SUPERSEDED_BY_OWNER_STATEMENT", "statement_date": "2026-01-05"}
    assert [r["ticker"] for r in _resolve_holdings(portfolio_root=tmp_path)["confirmed"]] == ["BBB"]
    assert [r["ticker"] for r in build_artifact(portfolio_root=tmp_path)["holdings"]] == ["BBB"]
    _write(tmp_path, "2026-01-06", [])
    result = _resolve_holdings(portfolio_root=tmp_path)
    assert result["status"] == "READY" and result["confirmed"] == []


def test_future_statement_and_historical_risk_keep_workbook(tmp_path):
    from stocklookup_core.portfolio import personal_portfolio_quant_risk_decomposition as risk
    from stocklookup_core.portfolio.private_portfolio_context import portfolio_status

    _workbook(tmp_path)
    _write(tmp_path, "2099-01-01", [])
    assert portfolio_status(portfolio_root=tmp_path)["status"] == "READY"
    _write(tmp_path, "2026-01-05", [])
    with pytest.raises(FileNotFoundError, match="NO_RETAINED_PRICE_HISTORY"):
        risk.evaluate_from_retained_artifacts(repo_root=tmp_path, portfolio_root=tmp_path,
                                              session="2026-01-04", requested_at="2026-01-04")


@pytest.mark.parametrize("day", ["2026-02-30", "2026-01-0x", "2026-01-05"])
def test_invalid_date_or_duplicate_key(tmp_path, day):
    _write(tmp_path, day, [{"ticker": "AAA", "quantity": 1}])
    if day == "2026-01-05":
        (tmp_path / "owner_statements" / (day + ".json")).write_text(
            '{"as_of":"2026-01-05","rows":[{"ticker":"AAA","quantity":1,"quantity":2}]}')
    assert _resolve_holdings(portfolio_root=tmp_path, session="2026-03-01")["reason"] == "OWNER_STATEMENT_INVALID"


def test_explicit_null_cost_is_accepted_as_missing_cost_basis(tmp_path):
    _write(tmp_path, "2026-01-05", [{"ticker": "AAA", "quantity": 100, "cost": None}])
    result = _resolve_holdings(portfolio_root=tmp_path, session="2026-01-05")
    assert result["status"] == "READY"
    assert result["confirmed"] == [{
        "ticker": "AAA", "position_state": "OWNER_STATED", "quantity": 100,
        "average_cost_basis": None, "as_of_date": "2026-01-05",
    }]
