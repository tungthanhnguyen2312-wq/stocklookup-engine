import hashlib
import json
import re

import pytest

from stocklookup_core.decision.company_research_desk import build_research_desk, render_markdown_vi
from tools import run_company_research_desk as runner


def cell(value, status="VALID", reason=None):
    return dict(value=value, status=status, reason=reason)


@pytest.fixture
def inputs():
    groups = dict(holdings=["AAA"], candidates=["BBB"], red_flag_review=["CCC"],
                  research_notes_vi={"AAA": [{"text": "Đọc kỹ | dòng tiền\n```", "source": "BC năm"}]})
    cards = {t: dict(ticker=t, schema="company_research_cards/v1") for t in ("AAA", "BBB", "CCC")}
    cards["AAA"].update(
        unit="VND billion, EPS VND", source_tier="PRIVATE", audit_flags=["QUALIFIED"],
        years={"2021": {"core": {"total_debt": cell(400)}},
               "2023": {"core": {"average_parent_roe": cell(.125), "total_debt": cell(900),
                                 "cfo_after_reported_capex": cell(-1234.25)},
                        "sector": {"funding_papers": cell(.25, "PROXY")},
                        "metrics": {"investment_cycle": cell("RAMP", "PROXY")}}},
        summary={"parent_pat_cagr_longest": dict(cell(.1), start=2021), "cfo_to_pat": cell(.98)},
        start_years={"2021": {"parent_pat": cell(.1), "flags": ["DEPRESSED_BASE"]}},
        valuation={"books": {"parent_pb": cell(.72, "PROXY"), "consolidated_pb": cell(.42)},
                   "windows": {"full": {"years": [2021, 2023], "measures": {
                       "pe_roe": cell(11), "pe_margin": cell(12), "pe_eps": cell(13)}}},
                   "positions": {"parent_pat": dict(cell(2), n=6)}},
        reconciliation={"counts": {"replaced": 1}, "replaced_cells": [
            dict(field="pat", category="MAPPING_ERROR", fy=2021)]})
    cards["CCC"].update(
        reconciliation={"fiscal_year_flag": "FISCAL_YEAR_NOT_CALENDAR"},
        years={"2024": {"sector": {"liquidity_12m": cell(.22), "inventory_years": cell(18),
                                   "CAR": cell(None, "UNAVAILABLE", "NOTES_ONLY"),
                                   "cfo_to_pat_3y": cell(None, "NON_COMPARABLE", "DENOM")}}})
    item = dict(id="growth", role="WEAKEN", test="SIGN_POSITIVE", result="MET",
                operands=[dict(cell(5), fy=2023)], previous=dict(result="NOT_MET", operands=[]),
                transition="NEWLY_MET")
    conditions = dict(schema="company_research_condition_results/v1",
                      tickers={"AAA": {"conditions": [item, dict(item, id="hidden", result="NOT_MET",
                                                                 transition="UNCHANGED")]}},
                      audit_triggers={"tickers": {"AAA": [
                          dict(item, id="QUALIFIED", test="FLAG_IN_LIST",
                               operands=[cell(["QUALIFIED"], "METADATA")])]}})
    return cards, conditions, groups


def test_sections(inputs):
    desk = build_research_desk(*inputs)
    md = render_markdown_vi(desk)
    assert desk["schema"] == "company_research_desk/v1"
    assert md.count("## ") == 6
    for s in ("2021, 2023", "DEPRESSED_BASE", "12,50 %", "0,98 (VALID)",
              "-1.234,25 tỷ đồng (VALID)", "400,00 tỷ đồng (VALID) → 900,00",
              "0,72 (PROXY)", "ROE 11,00", "Biên 12,00", "EPS 13,00", "2/6 (VALID)",
              "funding_papers 25,00 % (PROXY)", "RAMP (PROXY)", "audit_flags = QUALIFIED",
              "liquidity_12m = 0,22", "inventory_years = 18,00 năm", "FISCAL_YEAR_NOT_CALENDAR",
              "WEAKEN", "SIGN_POSITIVE", "2023 5,00 (VALID)", "NEWLY_MET", "FLAG_IN_LIST",
              "QUALIFIED (METADATA)", "PRIVATE", "replaced=1", "MAPPING_ERROR",
              "UNAVAILABLE · NOTES_ONLY", "NON_COMPARABLE · DENOM"):
        assert s in md
    assert "hidden" not in md and "0,42" not in md
    numbers, notes = md.split("Ghi chú nghiên cứu (định tính, không phải số liệu engine)")
    assert "Đọc kỹ" not in numbers and "Đọc kỹ | dòng tiền\n```\nNguồn: BC năm" in notes
    assert not re.search(r"(?i)\b(buy|sell|target|mua|bán|giá mục tiêu|score|ranking)\b", md)
    assert render_markdown_vi(json.loads(json.dumps(desk, sort_keys=True))) == md


def test_missing_and_transition(inputs):
    cards, conditions, groups = inputs
    item = conditions["tickers"]["AAA"]["conditions"][0]
    item.update(result="NOT_MET", previous={"result": "MET"}, transition="NO_LONGER_MET")
    md = render_markdown_vi(build_research_desk(cards, conditions, groups))
    assert "NO_LONGER_MET" in md
    assert "|BBB|— (0 FY)" in md
    assert "Không có cờ" not in md


@pytest.mark.parametrize("bad", [
    {"holdings": "AAA"}, {"holdings": ["AAA", "AAA"]}, {"candidates": ["AAA"]},
    {"red_flag_review": ["XXX"]}, {"extra": []}, {"research_notes_vi": []},
    {"research_notes_vi": {"AAA": [{"text": "x"}]}},
    {"research_notes_vi": {"AAA": [{"text": "x", "source": " "}]}}])
def test_invalid_groups(inputs, bad):
    cards, conditions, groups = inputs
    with pytest.raises(ValueError):
        build_research_desk(cards, conditions, dict(groups, **bad))


def test_runner(inputs, tmp_path, monkeypatch):
    cards, conditions, groups = inputs
    scratch = tmp_path / "scratch"
    monkeypatch.setattr(runner, "SCRATCH", scratch)
    folder = tmp_path / "cards"
    folder.mkdir()
    hashes = {}
    for t, card in cards.items():
        data = json.dumps(card).encode()
        (folder / (t + ".json")).write_bytes(data)
        hashes[t] = hashlib.sha256(data).hexdigest()
    conditions["sha256"] = {"current": hashes}
    (tmp_path / "conditions").write_text(json.dumps(conditions))
    (tmp_path / "groups").write_text(json.dumps(groups))

    def run(out):
        runner.main(["--cards", str(tmp_path), "--conditions", str(tmp_path / "conditions"),
                     "--groups", str(tmp_path / "groups"), "--out", str(out)])

    run(scratch / "a")
    run(scratch / "b")
    for name in ("research_desk.md", "research_desk.json"):
        assert (scratch / "a" / name).read_bytes() == (scratch / "b" / name).read_bytes()
    for out in [scratch / "a", scratch, scratch / ".." / "outside"]:
        with pytest.raises(SystemExit):
            run(out)
    (folder / "AAA.json").write_text("{}")
    with pytest.raises(SystemExit):
        run(scratch / "stale")
    assert not (scratch / "stale").exists()
