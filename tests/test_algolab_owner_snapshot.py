from pathlib import Path
from stocklookup_core.financial import algolab_owner_snapshot as algo
from stocklookup_core.valuation import provider_research_valuation as d3
import pytest

ROOT = Path(__file__).resolve().parents[1]

@pytest.mark.parametrize("form", ["NON_FINANCE", "BANK", "SECURITIES"])
def test_mapping(form):
    periods = ["2026-Q3", "2026-Q2", "2026-Q1", "2025-Q4"]
    data = {"symbol": "TEST", "statement": "income", "period": "quarter", "form": form,
            "periods": periods, "lines": {"columns": ["code", "name", "level", "parent", *periods],
            "rows": [[23000, "parent", 1, None, 8, 8, 8, 8],
                     [23003, "total", 1, None, 10, 10, 10, 10],
                     [23500, "NCI", 1, None, 2, 2, 2, 2],
                     [23001, "EPS", 1, None, 0, 0, 0, 0]]}}
    entry = {"ticker": "TEST", "statement": "income", "sha256": "a"*64,
             "fetched_utc": "2026-12-22T01:00:00Z"}
    rows, flags = algo.normalize(data, entry)
    assert not flags
    assert {r["reported_value"] for r in rows if r["canonical_metric"] == "attributable_net_income"} == {8, 32}
    assert all("eps" not in r["canonical_metric"] for r in rows)
    data["periods"][-1] = data["lines"]["columns"][-1] = "2025-Q3"
    rows, _ = algo.normalize(data, entry)
    assert not any(r["period_semantic_state"] == "TTM" for r in rows)
    if form != "SECURITIES":
        data["lines"]["rows"][0][4] = 12
        rows, flags = algo.normalize(data, entry)
        assert flags
        assert not any(r["canonical_metric"] == "attributable_net_income" for r in rows)


def test_public_and_missing(tmp_path):
    assert algo.load(tmp_path, repo_root=ROOT) == ([], None)
    item = {"provider": "AlgolabOwner", "tier": d3.TIER, "value": 123, "rights_grant_ids": [algo.GRANT]}
    assert d3.project_surface(item)["value"] is None
    assert d3.project_surface(item)["distribution_status"] == "DENY"

def test_snapshot_determinism_and_corruption(tmp_path):
    source = tmp_path / "input"
    raw = source / "raw" / "TEST" / "income_quarter.json"
    raw.parent.mkdir(parents=True)
    periods = ["2026-Q3", "2026-Q2", "2026-Q1", "2025-Q4"]
    data = {"symbol": "TEST", "statement": "income", "period": "quarter", "form": "NON_FINANCE",
            "periods": periods, "lines": {"columns": ["code", "name", "level", "parent", *periods],
            "rows": [[23000, "parent", 1, None, 1, 1, 1, 1], [23003, "total", 1, None, 2, 2, 2, 2]]}}
    payload = algo.encode({"status": "ok", "data": data})
    raw.write_bytes(payload)
    (source / "ledger.jsonl").write_bytes(algo.encode({"status": "OK", "ticker": "TEST", "statement": "income",
        "form": "NON_FINANCE", "sha256": algo.sha(payload), "bytes": len(payload), "fetched_utc": "2026-12-22T01:00:00Z"}))
    store = tmp_path / algo.STORE
    first = algo.build(source, store, repo_root=ROOT, activate=True)
    assert first == algo.build(source, store, repo_root=ROOT, activate=True)
    rows, pin = algo.load(tmp_path, repo_root=ROOT)
    assert rows and pin == first
    history, history_pin = algo.load(tmp_path, repo_root=ROOT, pin=pin, quality_history=True)
    assert history_pin == pin
    assert len(history) == 4
    assert all(r["period_semantic_state"] == "STANDALONE_QUARTER" for r in history)
    quality_path = store / "snapshots" / pin["snapshot_identity"] / "quality_rows.jsonl"
    quality_path.write_bytes(b"corrupt")
    assert algo.load(tmp_path, repo_root=ROOT, pin=pin, quality_history=True) == ([], None)
    (store / "snapshots" / pin["snapshot_identity"] / "rows.jsonl").write_bytes(b"corrupt")
    assert algo.load(tmp_path, repo_root=ROOT) == ([], None)


@pytest.mark.parametrize("form,entity", [("BANK", "bank"), ("BANK", "finance_company"),
                                         ("SECURITIES", "securities"), ("BANK", "insurance")])
def test_sector_parent_ttm_and_signed_nci(form, entity):
    from test_provider_research_valuation import case
    periods = ["2026-Q3", "2026-Q2", "2026-Q1", "2025-Q4"]
    data = {"symbol": "TEST", "statement": "income", "period": "quarter", "form": form,
            "periods": periods, "lines": {"columns": ["code", "name", "level", "parent", *periods],
            "rows": [[23000, "parent", 1, None, 12, 8, 8, 8],
                     [23003, "total", 1, None, 10, 10, 10, 10],
                     [23500, "NCI", 1, None, -2, 2, 2, 2]]}}
    rows, flags = algo.normalize(data, {"ticker": "TEST", "statement": "income", "sha256": "a"*64,
                                       "fetched_utc": "2026-12-22T01:00:00Z"})
    assert not flags
    ttm = next(r for r in rows if r["period_semantic_state"] == "TTM")
    assert ttm["reported_value"] == 36
    assert ttm["period_start"] == "2025-10-01"
    assert ttm["scope_evidence"] == algo.SCOPE_EVIDENCE
    args = case()
    args.update(entity=entity, session="2026-12-22", rows=rows, rights=d3.load_rights())
    args["share"]["observation_date"] = "2026-12-21"
    before = d3.evaluate(**args)
    after = {}
    d3.apply(after, **args)
    if entity == "insurance":
        assert before["P/E_TTM"]["value"] is None
        assert "PROVIDER_SECTOR_PARENT_PROFIT_LINE_UNMAPPED:insurance" in before["P/E_TTM"]["blocker_reason_codes"]
    else:
        assert after["P/E_TTM"]["value"] == pytest.approx(1000 / 36e9)
        assert after["EPS_TTM_PROXY_CURRENT_SHARES"]["value"] == pytest.approx(36e9 / 10)
        args["market_cap"] = {}
        args["share"] = {}
        blocked = {}
        d3.apply(blocked, **args)
        assert blocked["P/E_TTM"]["blocker_reason_codes"] == ["MARKET_CAP_MONETARY_BASIS_UNAVAILABLE"]


def test_depreciation_evidence():
    periods = ["2026-Q3", "2026-Q2", "2026-Q1", "2025-Q4"]
    data = {"symbol": "TEST", "statement": "cash", "period": "quarter", "form": "NON_FINANCE",
            "periods": periods, "lines": {"columns": ["code", "name", "level", "parent", *periods],
            "rows": [[22230, "D&A", 1, None, 4, 3, 2, 1]]}}
    rows, _ = algo.normalize(data, {"ticker": "TEST", "statement": "cash", "sha256": "a"*64,
                                    "fetched_utc": "2026-12-22T01:00:00Z"})
    assert all(r["reported_metric_method"] == algo.DA_EVIDENCE for r in rows)
    assert {r["reported_value"] for r in rows} == {4, 10}


@pytest.mark.parametrize("pat,cfo,entity,expected", [
    ([100, 10, 10, 10, 10], [100, 100, 100, 100], "corporate", {"spike"}),
    ([11, 10, 10, 10, 10], [1, 1, 1, 1], "corporate", {"cash"}),
    ([11, 10, 10, 10, 10], [100, -5, -5, -5], "corporate", {"cash"}),
    ([11, 10, 10, 10, 10], None, "bank", set()),
    ([11, 10, 10, 10, 10], None, "corporate", {"missing"}),
    ([11, 10, 10, 10], [10, 10, 10, 10], "corporate", {"missing"}),
    ([11, 10, 10, 10, 10], [10, 10, 10, 10], "unknown", {"missing"}),
])
def test_algolab_earnings_quality(tmp_path, monkeypatch, pat, cfo, entity, expected):
    from stocklookup_core.decision import private_local_valuation_index as lvi
    identity = "a" * 64
    periods = ["2026-Q3", "2026-Q2", "2026-Q1", "2025-Q4", "2025-Q3"]
    history = []
    def add(statement, lines, labels):
        data = {"symbol": "TEST", "statement": statement, "period": "quarter",
                "form": "BANK" if entity == "bank" else "NON_FINANCE",
                "periods": labels, "lines": {"columns": ["code", "name", "level", "parent", *labels],
                "rows": [[code, "", 1, None, *values] for code, values in lines]}}
        facts, _ = algo.normalize(data, {"ticker": "TEST", "statement": statement,
            "sha256": "b"*64, "fetched_utc": "2026-12-22T01:00:00Z"}, quality_history=True)
        history.extend(facts)
    add("income", [(23000, pat), (23003, pat),
                   (421701 if entity == "bank" else 21001, [100]*len(pat))], periods[:len(pat)])
    if cfo is not None:
        add("cash", [(32000, cfo)], periods[:4])
    def load(*args, **kwargs):
        assert kwargs["pin"]["snapshot_identity"] == identity
        assert kwargs["quality_history"]
        return history, kwargs["pin"]
    monkeypatch.setattr(algo, "load", load)
    cell = {"provider": algo.PROVIDER, "algolab_snapshot_identity": identity,
            "reporting_period": "2026-Q3", "statement_scope": "consolidated",
            "earnings_attribution": "PARENT_ATTRIBUTABLE",
            "calculation_basis": "current_market_cap / retained_TTM_parent_profit",
            "value": 10, "screen_eligible": True}
    payload = {"status": "AVAILABLE", "session": "2026-12-22",
               "rows": [{"ticker": "TEST", "entity_class": entity,
                         "metrics": {name: dict(cell) for name in lvi.TTM_EARNINGS_COLUMNS}}]}
    result = lvi.apply_earnings_quality(payload, None, retained_root=tmp_path, repo_root=ROOT)
    mapping = {"spike": lvi.EQ_SPIKE, "cash": lvi.EQ_CASH, "missing": lvi.EQ_NOT_EVALUATED}
    for name, actual in result["rows"][0]["metrics"].items():
        assert actual["screen_eligible"] == (not expected)
        assert set(actual.get("screen_ineligible_reasons", [])) == {mapping[k] for k in expected}
        if name == "pe_ttm" and "spike" in expected:
            assert actual["normalized_value"] == pytest.approx(32.5)
            assert actual["normalized_basis"] == "SPIKE_QUARTER_REPLACED_BY_MEDIAN_OF_OTHER_TTM_QUARTERS"
        if cfo == [100, -5, -5, -5]:
            assert actual["earnings_quality"]["cash_backing"]["reason"] == "OCF_BACKING_DEPENDS_ON_SINGLE_QUARTER"
    absent = lvi.apply_earnings_quality(payload, None)
    assert absent["rows"][0]["metrics"]["pe_ttm"]["screen_ineligible_reasons"] == [lvi.EQ_NOT_EVALUATED]
