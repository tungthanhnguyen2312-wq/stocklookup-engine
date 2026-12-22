import copy

import pytest

from stocklookup_core.decision import profit_mix_hint as hint


def statement():
    periods = [f"{2023 + i // 4}-Q{i % 4 + 1}" for i in range(16)]
    return {
        "form": "NON_FINANCE",
        "periods": periods,
        "lines": {
            "columns": ["code", "name", "level", "parent", *periods],
            "rows": [
                [23800, "PBT", 1, None, *([100] * 16)],
                [1, "Lợi nhuận khác", 1, None, *([0] * 12), 39, -40, 40, 0],
                [2, "Doanh thu hoạt động tài chính", 1, None, *([10] * 12), 69, 70, 10, -100],
            ],
        },
    }


def test_thresholds_and_review():
    reviewed = [{"period_start": "2026-04-01", "period_end": "2026-06-30"}]
    result = hint.evaluate(statement(), "2026-Q4", reviewed)
    assert result["status"] == "APPLIED"
    assert [(f["quarter"], f["kind"], f["ratio"], f["filing_read"]) for f in result["flags"]] == [
        ("2026-Q2", "OTHER", .10, True),
        ("2026-Q3", "OTHER", .10, False),
        ("2026-Q2", "FINANCIAL", .15, True),
    ]
    assert result["flags"][0]["printed_amount"] == -40
    assert result["flags"][-1]["baseline"] == 10
    lines = hint.hint_lines(result)  # newest quarter first
    assert lines[0].startswith("Quý 3/2026") and "Chưa đọc báo cáo gốc" in lines[0]
    assert lines[1].startswith("Quý 2/2026") and "Đã đọc báo cáo gốc" in lines[1]


def test_missing_lines():
    data = statement()
    data["lines"]["rows"].pop(1)
    result = hint.evaluate(data, "2026-Q4")
    assert result["status"] == "NOT_EVALUATED"
    assert result["reason"] == "MISSING_OTHER"
    assert [f["kind"] for f in result["flags"]] == ["FINANCIAL"]
    data["lines"]["rows"].pop(0)
    assert hint.evaluate(data, "2026-Q4")["reason"] == "MISSING_PBT_QUARTERS"


def test_missing_quarter_and_negative_pbt():
    data = statement()
    data["lines"]["rows"][0][-1] = None
    assert hint.evaluate(data, "2026-Q4")["reason"] == "MISSING_PBT_QUARTERS"
    data["lines"]["rows"][0][-1] = -400
    assert hint.evaluate(data, "2026-Q4")["reason"] == "NON_POSITIVE_PBT_TTM"


def test_short_history():
    data = statement()
    data["lines"]["rows"][2][4:9] = [None] * 5
    result = hint.evaluate(data, "2026-Q4")
    assert result["status"] == "NOT_EVALUATED"
    assert result["reason"] == "SHORT_FINANCIAL_HISTORY"
    assert {f["kind"] for f in result["flags"]} == {"OTHER"}
    data["lines"]["rows"][2][4] = 10
    assert hint.evaluate(data, "2026-Q4")["status"] == "APPLIED"


@pytest.mark.parametrize("form", ["BANK", "SECURITIES", "INSURANCE"])
def test_finance_forms(form):
    assert hint.evaluate({"form": form}, "2026-Q4")["status"] == "NOT_APPLICABLE"
    assert hint.evaluate(statement(), "2026-Q4", entity="insurance")["status"] == "NOT_APPLICABLE"


def test_malformed():
    assert hint.evaluate({}, "2026-Q4")["status"] == "NOT_APPLIED"
    assert hint.evaluate(statement(), "bad")["status"] == "NOT_APPLIED"


def _apply(monkeypatch, rows, fetched="2026-12-22T01:00:00Z", **source):
    monkeypatch.setattr(hint, "_snapshot_entries", lambda *a: {"XYZ": {"fetched_utc": fetched}})
    monkeypatch.setattr(hint, "_income", lambda *a: statement())
    payload = {"source": {"requested_at": "2026-12-22T15:00:00+07:00", **source}, "rows": rows}
    hint.apply(payload, retained_root=None, repo_root=None)
    return payload


@pytest.mark.parametrize("metrics", [
    {},
    {"pe_ttm": {"provider": "VietstockOwner", "value": 12, "reporting_period": "2026-Q4", "screen_eligible": True}},
    {"pe_ttm": {"provider": "official_issuer_ir", "value": 12, "reporting_period": "FY2026", "screen_eligible": True}},
])
def test_applies_whatever_provider_supplied_pe_and_never_touches_screening(monkeypatch, metrics):
    row = {"ticker": "XYZ", "entity_class": "corporate", "metrics": metrics}
    before = copy.deepcopy(row)
    payload = _apply(monkeypatch, [row])
    found = row.pop("profit_mix_hint")
    assert found["flags"] and found["ttm_window"] == "2026-Q4"
    assert row == before
    assert payload["profit_mix_hint"]["flagged_tickers"] == 1


def test_statement_fetched_after_cutoff_or_absent_is_silent(monkeypatch):
    rows = [{"ticker": "XYZ", "entity_class": "corporate"}, {"ticker": "NEW", "entity_class": "corporate"}]
    _apply(monkeypatch, rows, fetched="2026-12-22T09:00:00Z")
    assert [r["profit_mix_hint"]["reason"] for r in rows] == ["NO_INCOME_AT_CUTOFF", "NO_INCOME_STATEMENT"]
    assert not hint.hint_lines(rows[0]["profit_mix_hint"]) and not hint.hint_lines(rows[1]["profit_mix_hint"])


def test_a_loss_is_not_described_as_a_gain():
    flags = [{"quarter": "2026-Q2", "kind": "OTHER", "printed_amount": v, "ratio": .2, "filing_read": False}
             for v in (-40, 40)]
    loss, gain = hint.hint_lines({"flags": flags})
    big = hint.hint_lines({"flags": [{**flags[1], "ratio": 5.34}]})[0]
    assert "gấp 5,3 lần lợi nhuận" in big
    assert "lỗ khác bằng 20%" in loss and "lãi khác bằng 20%" in gain
