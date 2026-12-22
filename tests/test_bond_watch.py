import json
from pathlib import Path

import pytest

from stocklookup_core.decision import bond_watch as bonds

CONFIG = Path(__file__).resolve().parents[1] / "config" / bonds.CONFIG


def late(**changes):
    return {"ticker": "AAA", "issuer": "", "bond_code": "AAAH2126001", "principal_unpaid_vnd": 200 * 10**9,
            "interest_unpaid_vnd": None, "as_of": "2026-11-20", "source_url": "https://a.vn/n.pdf",
            "source_sha256": "a" * 64} | changes


def due(**changes):
    return {"ticker": "BBB", "issuer": "", "bond_code": "BBBH2127001", "outstanding": 300 * 10**9, "currency": "VND",
            "issue_date": "2022-01-05", "maturity_date": "2027-01-05", "source_url": "https://a.vn/b",
            "source_sha256": "b" * 64} | changes


def load(tmp_path, late_rows=(), due_rows=()):
    path = tmp_path / "bonds.json"
    path.write_text(json.dumps({"contract_version": "reviewed_bond_watch/v1", "policy": "x",
                                "checked_date": "2026-12-23", "maturity_until": "2027-06-30",
                                "late": list(late_rows), "due": list(due_rows)}), encoding="utf-8")
    return bonds.load(path)


def test_repository_rows_are_valid_and_visible():
    data = bonds.load(CONFIG)
    assert bonds.select(data, "2026-12-22") != ([], [])
    assert [len(x) for x in bonds.select(data, "2026-12-22")] == [len(data["late"]), len(data["due"])]


@pytest.mark.parametrize("change", [
    {"principal_unpaid_vnd": None}, {"principal_unpaid_vnd": 0}, {"interest_unpaid_vnd": 1.5}, {"as_of": "20/11/2026"},
    {"source_url": "http://a.vn"}, {"source_sha256": "a"}, {"ticker": "aa"}, {"bond_code": "<b>"}, {"extra": 1}])
def test_bad_late_rows_are_refused(tmp_path, change):
    with pytest.raises(ValueError):
        load(tmp_path, [late(**change)])


@pytest.mark.parametrize("change", [
    {"outstanding": 0}, {"currency": "EUR"}, {"maturity_date": "2027-07-01"}, {"issue_date": "2027-02-01"}])
def test_bad_maturities_are_refused(tmp_path, change):
    with pytest.raises(ValueError):
        load(tmp_path, (), [due(**change)])


def test_duplicate_bond_is_refused(tmp_path):
    with pytest.raises(ValueError):
        load(tmp_path, [late(), late()])


def test_nothing_from_the_future_and_matured_bonds_drop_out(tmp_path):
    data = load(tmp_path, [late()], [due()])
    assert bonds.select(data, "2026-11-19")[0] == []
    assert len(bonds.select(data, "2027-01-05")[1]) == 1
    assert bonds.select(data, "2027-01-06")[1] == []


def test_wording(tmp_path):
    rows = bonds.select(load(
        tmp_path, [late(interest_unpaid_vnd=9 * 10**9, issuer="Công ty <X>")],
        [due(), due(ticker="AAA", bond_code="AAAD2126009", outstanding=267 * 10**6, currency="USD")]), "2026-12-22")
    block = bonds.render_block(*rows, "AAA")
    assert "Chưa trả 200 tỷ đồng tiền gốc và 9,0 tỷ đồng tiền lãi" in block and "20/11/2026" in block
    assert "267 triệu USD" in block and "&lt;X&gt;" in block and "<X>" not in block
    assert "Chưa trả" not in bonds.render_block(*rows, "BBB")
    table = bonds.render_table(*rows, "2026-12-23")
    assert "1 công ty có khoản chậm trả, 2 công ty có lô đến hạn" in table and "chưa đầy đủ" in table
    assert bonds.render_block(*rows, "ZZZ") == "" and bonds.render_table([], [], None) == ""
