"""Synthetic private card fixtures only."""
import json

import pytest

from stocklookup_core.decision import company_research_conditions as engine
from tools import run_company_research_conditions as runner


def config(test="SIGN_POSITIVE", **changes):
    row = dict(id="cash", ticker="ABC", role="STRENGTHEN", status="PROPOSED",
               rationale_vi="Dòng tiền", evidence_needed="Báo cáo năm",
               metric_path="years.<FY>.core.cfo", test=test)
    return dict(schema=engine.SCHEMA, conditions={"ABC": [{**row, **changes}]})


def cards(*values, status="VALID"):
    years = {str(y): {"core": {"cfo": dict(value=v, status=status)}}
             for y, v in enumerate(values, 2026-len(values))}
    return {"ABC": dict(schema="company_research_cards/v1", ticker="ABC", years=years,
                        source_tier=engine.TIER, vintage=engine.VINTAGE)}


def observe(cfg, current, previous=None):
    return engine.evaluate(cfg, current, previous)["tickers"]["ABC"]["conditions"][0]


@pytest.mark.parametrize("test,values,result", [
    ("SIGN_POSITIVE", [1], "MET"), ("SIGN_NEGATIVE", [-1], "MET"),
    ("SIGN_NEGATIVE", [0], "NOT_MET"), ("SIGN_POSITIVE", [True], "NON_COMPARABLE"),
    ("FLAG_TRUE", [True], "MET"), ("FLAG_FALSE", [False], "MET"),
    ("FLAG_TRUE", [1], "NON_COMPARABLE"), ("FLAG_FALSE", [True], "NOT_MET"),
    ("INCREASES_YOY", [-3, -2], "MET"), ("DECREASES_YOY", [1, 0], "MET"),
    ("INCREASES_YOY", [2, 2], "NOT_MET"),
    (dict(kind="INCREASES_YOY", expected=False), [2, 2], "MET"),
    (dict(kind="INCREASES_YOY", expected=False), [3], "DATA_UNAVAILABLE"),
])
def test_predicates(test, values, result):
    row = observe(config(test), cards(*values, status="PROXY"))
    assert row["result"] == result
    assert row["operands"][-1]["status"] == "PROXY"


def test_persistence_and_gaps():
    cfg = config(dict(kind="CONSECUTIVE_FY", n=3, inner="DECREASES_YOY"))
    current = cards(4, 3, 2, 1)
    row = observe(cfg, current)
    assert row["result"] == "MET"
    assert [o["fy"] for o in row["operands"]] == [2022, 2023, 2024, 2025]
    assert observe(cfg, cards(4, 3, 3, 1))["result"] == "NOT_MET"
    del current["ABC"]["years"]["2024"]
    assert observe(cfg, current)["result"] == "DATA_UNAVAILABLE"
    flags = config(dict(kind="CONSECUTIVE_FY", n=2, inner="FLAG_TRUE"))
    assert observe(flags, cards(False, True, True))["result"] == "MET"
    assert observe(flags, cards(True, False, True))["result"] == "NOT_MET"


def test_summary_and_anchor():
    current = cards(-2, 3)
    current["ABC"]["summary"] = {"cfo_to_pat": dict(value=2, status="VALID", years=[2024, 2025])}
    row = observe(config(metric_path="summary.cfo_to_pat"), current)
    assert row["operands"][0]["fy"] == [2024, 2025]
    assert row["result"] == "MET"
    assert observe(config(metric_path="years.2024.core.cfo"), current)["result"] == "NOT_MET"
    current["ABC"]["summary"]["sales_cagr_3y"] = dict(start=2022, status="VALID", value=0.1)
    row = observe(config(metric_path="summary.sales_cagr_3y"), current)
    assert row["operands"][0]["fy"] == [2022, 2025]


def test_missing_and_noncomparable():
    assert observe(config(metric_path=None), cards(1))["result"] == "DATA_UNAVAILABLE"
    assert observe(config(), {})["result"] == "DATA_UNAVAILABLE"
    assert observe(config(), cards(None))["result"] == "DATA_UNAVAILABLE"
    for status in ("UNAVAILABLE", "NOT_APPLICABLE", "NON_COMPARABLE", "SUSPECT"):
        assert observe(config(), cards(None, status=status))["result"] == "NON_COMPARABLE"
    current = cards(1, 2)
    current["ABC"]["years"]["2024"]["inputs"] = {"_close": 2}
    assert observe(config("INCREASES_YOY"), current)["result"] == "NON_COMPARABLE"


@pytest.mark.parametrize("old,new,change", [
    (-1, 1, "NEWLY_MET"), (1, 0, "NO_LONGER_MET"), (1, 2, "UNCHANGED"),
    (1, None, None), (None, 1, None)])
def test_explicit_order(old, new, change):
    row = observe(config(), cards(new), cards(old))
    assert row["previous"]["operands"][0]["value"] == old
    assert row["transition"] == change
    assert "transition" not in observe(config(), cards(new))


@pytest.mark.parametrize("changes", [
    dict(threshold=2), dict(test="GREATER_THAN"), dict(status="APPROVED"), dict(ticker="DEF"),
    dict(test=dict(kind="INCREASES_YOY", expected=0)),
    dict(test=dict(kind="CONSECUTIVE_FY", n=2, inner="FLAG_TRUE", threshold=1)),
    dict(test=dict(kind="CONSECUTIVE_FY", n=True, inner="FLAG_TRUE")),
    dict(test=dict(kind="CONSECUTIVE_FY", n=4, inner="FLAG_TRUE")),
    dict(metric_path="years.<FY>.inputs.cfo"),
    dict(metric_path="summary.cfo_to_pat", test="INCREASES_YOY"),
])
def test_closed_schema(changes):
    with pytest.raises(ValueError):
        engine.evaluate(config(**changes), {})


def test_private_identity():
    prior = cards(-1)
    prior["ABC"]["unit"] = "different"
    assert observe(config(), cards(1), prior)["transition"] is None
    for key in ("ticker", "schema", "source_tier", "vintage"):
        current = cards(1)
        current["ABC"][key] = "other"
        with pytest.raises(ValueError):
            observe(config(), current)


def test_runner(tmp_path, monkeypatch):
    monkeypatch.setattr(runner, "SCRATCH", tmp_path)
    path = tmp_path / "config.json"
    path.write_text(json.dumps(config()), encoding="utf-8")
    for folder, value in (("current", 1), ("prior", -1)):
        (tmp_path / folder).mkdir()
        (tmp_path / folder / "ABC.json").write_text(json.dumps(cards(value)["ABC"]), encoding="utf-8")

    def run(out):
        return runner.run(tmp_path / "current", path, out, tmp_path / "prior")

    report = run(tmp_path / "one")
    assert report["tickers"]["ABC"]["summary"]["STRENGTHEN"]["MET"] == 1
    assert report["label"] == "RESEARCH_CONDITIONS_PROPOSED_NOT_STRATEGY"
    assert "Mới đạt" in (tmp_path / "one/conditions.md").read_text(encoding="utf-8")
    run(tmp_path / "two")
    for name in ("conditions.json", "conditions.md"):
        assert (tmp_path / "one" / name).read_bytes() == (tmp_path / "two" / name).read_bytes()
    with pytest.raises(ValueError):
        run(tmp_path / "one")


def test_example():
    data = json.loads((runner.ROOT / "docs/company_research_conditions.example.json").read_bytes())
    engine.validate(data)
    assert len(data["conditions"]) == 10
    assert sum(row["metric_path"] is None for rows in data["conditions"].values() for row in rows) == 6
