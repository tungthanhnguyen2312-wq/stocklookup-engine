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
    ([{"ticker": "AAA", "quantity": 0}], None),
    ([{"ticker": "AAA", "quantity": 1}, {"ticker": "AAA", "quantity": 2}], None),
    ([{"ticker": "AAA", "quantity": 1}], "2026-01-04"),
])
def test_a_damaged_statement_is_never_replaced_by_older_holdings(tmp_path, rows, as_of):
    _write(tmp_path, "2026-01-05", rows, as_of)
    result = _resolve_holdings(portfolio_root=tmp_path, session="2026-01-05")
    assert result["confirmed"] == [] and result["is_portfolio_holdings"] is False


def test_the_older_workbook_import_is_history_once_a_statement_exists(tmp_path):
    from stocklookup_core.portfolio.private_portfolio_context import portfolio_status, public_status_summary
    folder = tmp_path / "imports" / "one"
    folder.mkdir(parents=True)
    (tmp_path / "latest_import.json").write_text(json.dumps({"relative_directory": "imports/one"}), encoding="utf-8")
    (folder / "portfolio_import_manifest_v1.json").write_text(json.dumps({"artifact_identity": "m", "workbook_sha256": "w"}), encoding="utf-8")
    (folder / "portfolio_snapshot_v1.json").write_text(json.dumps({"reconciliation": {"warning_counts": {}}, "as_of_date": "2025-12-01",
        "positions": [{"ticker": "OLD", "current_position_status": "CURRENT_CONFIRMED", "current_quantity": 5}]}), encoding="utf-8")
    assert portfolio_status(portfolio_root=tmp_path)["status"] == "READY"
    _write(tmp_path, "2026-01-05", [{"ticker": "AAA", "quantity": 100, "cost": 10000}])
    current = portfolio_status(portfolio_root=tmp_path)
    assert current["status"] == "SUPERSEDED_BY_OWNER_STATEMENT" and current["statement_date"] == "2026-01-05"
    assert public_status_summary(current)["status"] == "SUPERSEDED_BY_OWNER_STATEMENT"
    # A session before the statement keeps the holdings that were known then.
    assert portfolio_status(portfolio_root=tmp_path, session="2026-01-02")["status"] == "READY"
    held = lambda day: [r["ticker"] for r in _resolve_holdings(portfolio_root=tmp_path, session=day)["confirmed"]]
    assert held("2026-01-02") == ["OLD"] and held("2026-01-05") == ["AAA"]
