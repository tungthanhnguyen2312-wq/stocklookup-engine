from pathlib import Path
from stocklookup_core.financial import algolab_owner_snapshot as algo
from stocklookup_core.valuation import provider_research_valuation as d3
import pytest

ROOT = Path(__file__).resolve().parents[1]

@pytest.mark.parametrize("form", ["NON_FINANCE", "BANK", "SECURITIES", "INSURANCE"])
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

def test_snapshot_determinism_and_corruption(tmp_path, monkeypatch):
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
    from types import SimpleNamespace
    from stocklookup_core.research import canonical_daily_financial_v2_materialization as mat
    monkeypatch.setattr(d3, "load_owner_rows", lambda **kwargs: [])
    monkeypatch.setattr(mat, "_load_dual_reader_ttm_research_overlay", lambda **kwargs: {"state": "OFF"})
    monkeypatch.setattr(mat, "_official_equity_overlay", lambda root: [])
    monkeypatch.setattr(mat, "build_compact_product", lambda **kwargs: {})
    monkeypatch.setattr(mat, "build_peer_context", lambda **kwargs: {})
    engine = {"records": {}, "artifact_identity": "fixture"}
    session_args = dict(root=tmp_path, decision_session="2026-12-21", product_tickers=["TEST"],
                        requested_at="2026-12-21T15:00:00+07:00", engine_artifact=engine,
                        authority=SimpleNamespace(to_manifest=lambda: {}), vietstock_owner_snapshot={})
    legacy = mat.build_session_artifact(**session_args, bind_active_algolab=False)
    def evaluate(financial, requested_at):
        return mat.build_evaluated_valuation_artifact(
            engine_artifact=engine, raw_valuation_artifact=None, product_tickers=["TEST"],
            requested_at=requested_at, decision_session=requested_at[:10],
            vietstock_owner_retained_root=tmp_path, official_financial_facts=[],
            divergence_financial_materialization=financial)
    old_valuation = evaluate(legacy, session_args["requested_at"])
    first = algo.build(source, store, repo_root=ROOT, activate=True)
    from stocklookup_core.evidence.session_paths import fixed_session_artifact_paths
    legacy_path = fixed_session_artifact_paths(tmp_path, "2026-12-21")["financial_analysis_product"]
    legacy_path.parent.mkdir(parents=True)
    legacy_path.write_bytes(algo.encode(legacy))
    replay = mat.build_session_artifact(**session_args)
    assert replay["artifact_identity"] == legacy["artifact_identity"]
    assert "algolab_owner_snapshot" not in replay
    assert evaluate(replay, session_args["requested_at"])["artifact_identity"] == old_valuation["artifact_identity"]
    current_args = {**session_args, "decision_session": "2026-12-22",
                    "requested_at": "2026-12-22T15:00:00+07:00"}
    pinned = mat.build_session_artifact(**current_args, bind_active_algolab=True)
    assert pinned["algolab_owner_snapshot"] == first
    seen = []
    original_evaluate = mat.valuation_context.evaluate_ticker_valuation
    def capture_rows(**kwargs):
        seen.append([row for row in kwargs["provider_financial_rows"]
                     if row["source_lineage"]["provider"] == algo.PROVIDER])
        return original_evaluate(**kwargs)
    monkeypatch.setattr(mat.valuation_context, "evaluate_ticker_valuation", capture_rows)
    evaluate(pinned, current_args["requested_at"])
    assert seen[-1]
    early_args = {**current_args, "requested_at": "2026-12-22T07:00:00+07:00"}
    early = mat.build_session_artifact(**early_args)
    evaluate(early, early_args["requested_at"])
    assert seen[-1] == []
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
    assert algo.load(tmp_path, repo_root=ROOT) == ([], None)
    (store / "snapshots" / pin["snapshot_identity"] / "rows.jsonl").write_bytes(b"corrupt")
    assert algo.load(tmp_path, repo_root=ROOT) == ([], None)
    # A valid newer ACTIVE must never rescue the failed explicit pin.
    import json
    ledger_path = source / "ledger.jsonl"
    entry = json.loads(ledger_path.read_bytes())
    entry["fetched_utc"] = "2026-12-22T02:00:00Z"
    ledger_path.write_bytes(algo.encode(entry))
    replacement = algo.build(source, store, repo_root=ROOT, activate=True)
    assert replacement != first and algo.load(tmp_path, repo_root=ROOT)[0]
    evaluated = evaluate(pinned, current_args["requested_at"])
    marker = evaluated["algolab_owner_snapshot"]
    assert marker["snapshot_identity"] == first["snapshot_identity"]
    assert marker["status"] == "UNAVAILABLE"
    assert marker["reason"] == "ALGOLAB_OWNER_SESSION_SNAPSHOT_DRIFT"
    assert all(method.get("value") is None or method.get("provider") != algo.PROVIDER
               for method in evaluated["records"]["TEST"]["methods"].values())


@pytest.mark.parametrize("form,entity", [("BANK", "bank"), ("BANK", "finance_company"),
                                         ("SECURITIES", "securities"), ("BANK", "insurance"), ("BANK", "corporate")])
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
    if entity in {"insurance", "corporate"}:
        assert before["P/E_TTM"]["value"] is None
        assert "ALGOLAB_ENTITY_STATEMENT_FORM_CONFLICT" in before["P/E_TTM"]["blocker_reason_codes"]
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
    ([11, 10, 10, 10, 10], None, "insurance", set()),
    ([100, 10, 10, 10, 10], None, "insurance", {"spike"}),
    ([11, 10, 10, 10, 10], None, "corporate", {"missing"}),
    ([11, 10, 10, 10], [10, 10, 10, 10], "corporate", {"missing"}),
    ([11, 10, 10, 10, 10], [10, 10, 10, 10], "unknown", {"missing"}),
    ([11, 10, 10, 10, 10], [10, 10, 10, 10], "securities", {"missing"}),
])
def test_algolab_earnings_quality(tmp_path, monkeypatch, pat, cfo, entity, expected):
    from stocklookup_core.decision import private_local_valuation_index as lvi
    identity = "a" * 64
    periods = ["2026-Q3", "2026-Q2", "2026-Q1", "2025-Q4", "2025-Q3"]
    history = []
    def add(statement, lines, labels):
        data = {"symbol": "TEST", "statement": statement, "period": "quarter",
                "form": {"bank": "BANK", "insurance": "INSURANCE"}.get(entity, "NON_FINANCE"),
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
        if entity == "insurance":
            assert actual["earnings_quality"]["cash_backing"]["status"] == "NOT_APPLICABLE_ENTITY_CLASS"
        if entity == "securities":
            assert actual["earnings_quality"]["profit_spike"]["reason"] == "ALGOLAB_ENTITY_STATEMENT_FORM_CONFLICT"
        if cfo == [100, -5, -5, -5]:
            assert actual["earnings_quality"]["cash_backing"]["reason"] == "OCF_BACKING_DEPENDS_ON_SINGLE_QUARTER"
    absent = lvi.apply_earnings_quality(payload, None)
    assert absent["rows"][0]["metrics"]["pe_ttm"]["screen_ineligible_reasons"] == [lvi.EQ_NOT_EVALUATED]


def test_algolab_cutoff_and_handoff_projection():
    from stocklookup_core.decision.ai_research_session_delivery import _attach_pe_ttm_context
    from stocklookup_core.valuation.current_valuation_denominator_integrity import PE_TTM_CONTEXT_MEMBER, PE_TTM_CONTEXT_CONTRACT
    pin_value = 987654.321
    method = {"status": "RESEARCH_USABLE", "tier": d3.TIER, "provider": algo.PROVIDER,
              "rights_grant_ids": [algo.GRANT], "value": pin_value}
    member = {"source_evaluated_valuation_identity": "fixture", "records": {"TEST": {
        "contract_version": PE_TTM_CONTEXT_CONTRACT, "status": "AVAILABLE",
        "methods": {"D3_ALGOLAB_OWNER": method}, "comparisons": []}}}
    primary = {}
    _attach_pe_ttm_context(primary, {PE_TTM_CONTEXT_MEMBER: member}, surface="PRIVATE_AI_HANDOFF")
    primary["methods"] = {"fixture": method}
    primary["valuation_context_summary"] = {"pe_multiple": pin_value, "pe_basis": method}
    primary["comparison"] = {"methods": ["D3_ALGOLAB_OWNER", "OFFICIAL"], "earnings_gap_pct": pin_value}
    projected = d3.redact_algolab_handoff(primary)
    assert str(pin_value) not in str(projected)
    assert "D3_ALGOLAB_OWNER" not in str(projected)
    assert d3.project_surface(method, "LOCAL")["value"] == pin_value
    fact = {"knowledge_available_at": "2026-12-22T13:00:00Z"}
    assert not d3.observed_by_cutoff(fact, "2026-12-22T15:00:00+07:00")
    assert d3.observed_by_cutoff(fact, "2026-12-22T21:00:00+07:00")


def test_vietnamese_labels():
    import re
    path = ROOT / "stocklookup_core/decision/private_local_valuation_index.py"
    labels = path.read_text(encoding="utf-8").split('"EARNINGS_QUALITY:NOT_EVALUATED":', 1)[1].split("}", 1)[0]
    assert not re.search(r"[A-Za-z]\?[A-Za-z]", labels)
    assert "TTM" in labels


def test_mixed_statement_forms_are_conflicting():
    assert algo.entity_form_conflict([{"statement_form": "BANK"}, {"statement_form": "NON_FINANCE"}], "bank")
    assert not algo.entity_form_conflict([{"statement_form": "BANK"}], "finance_company")
    for form in ("BANK", "SECURITIES", "NON_FINANCE"):
        assert algo.entity_form_conflict([{"statement_form": form}], "insurance")


def test_retained_top_level_keys_reads_only_top_level_without_full_parse(tmp_path):
    import json as _json
    from stocklookup_core.research import canonical_daily_financial_v2_materialization as materialization
    payload = {
        "algolab_owner_snapshot": {"schema": "algolab_owner_snapshot/v1", "snapshot_identity": "abc"},
        "decision_session": "2026-12-22",
        "financial_analysis_product": {"rows": [{"requested_at": "nested", "algolab_owner_snapshot": "nested"}]},
        "requested_at": "2026-12-22T15:00:00+07:00",
    }
    path = tmp_path / "financial_analysis_product_artifact.json"
    path.write_text(_json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
    found = materialization._retained_top_level_keys(
        path, ("algolab_owner_snapshot", "algolab_knowledge_cutoff", "decision_session", "requested_at"))
    assert found == {"algolab_owner_snapshot": payload["algolab_owner_snapshot"],
                     "decision_session": "2026-12-22", "requested_at": "2026-12-22T15:00:00+07:00"}


def test_document_only_response_is_skipped_not_fatal(tmp_path):
    """Algolab answers some tickers with filing links and no statement table."""
    import json
    source, lines = tmp_path / "input", []
    periods = ["2026-Q3"]
    good = {"symbol": "TEST", "statement": "income", "period": "quarter", "form": "NON_FINANCE", "periods": periods,
            "lines": {"columns": ["code", "name", "level", "parent", *periods],
                      "rows": [[23000, "parent", 1, None, 1], [23003, "total", 1, None, 2]]}}
    for ticker, data in (("DOCS", {"symbol": "DOCS", "statement": "income", "documents": {}}), ("TEST", good)):
        raw = source / "raw" / ticker / "income_quarter.json"
        raw.parent.mkdir(parents=True)
        payload = algo.encode({"status": "ok", "data": data})
        raw.write_bytes(payload)
        lines.append(algo.encode({"status": "OK", "ticker": ticker, "statement": "income", "form": data.get("form"),
                                  "sha256": algo.sha(payload), "bytes": len(payload),
                                  "fetched_utc": "2026-12-22T01:00:00Z"}))
    (source / "ledger.jsonl").write_bytes(b"".join(lines))
    store = tmp_path / algo.STORE
    folder = store / "snapshots" / algo.build(source, store, repo_root=ROOT)["snapshot_identity"]
    manifest = json.loads((folder / "manifest.json").read_bytes())
    assert [row["ticker"] for row in manifest["inputs"]] == ["TEST"]
    assert b"NO_STATEMENT_TABLE" in (folder / "diagnostics.jsonl").read_bytes()

    lines[0] = lines[0].replace(b'"form":null', b'"form":"NON_FINANCE"')
    assert b"null" not in lines[0]
    (source / "ledger.jsonl").write_bytes(b"".join(lines))
    with pytest.raises(ValueError, match="ALGOLAB_RESPONSE_INVALID"):
        algo.build(source, store, repo_root=ROOT)


@pytest.mark.parametrize("entity, missing_code, blocked_methods", [
    ("insurance", None, ()),
    ("corporate", None, ()),
    ("bank", None, ()),
    ("securities", None, ()),
    ("finance_company", None, ()),
    ("insurance", 23000, ("P/E_TTM", "ROE_TTM", "ROA_TTM")),
    ("insurance", 23003, ("P/E_TTM", "ROE_TTM", "ROA_TTM")),
    ("insurance", 14000, ("P/B", "ROE_TTM", "BVPS")),
    ("insurance", 14240, ("P/B", "ROE_TTM", "BVPS")),
    ("insurance", 12700, ("ROA_TTM",)),
])
def test_insurance_facts_and_valuation(entity, missing_code, blocked_methods):
    from test_provider_research_valuation import case
    periods = ["2026-Q3", "2026-Q2", "2026-Q1", "2025-Q4"]
    rows = []
    for statement, lines in (
        ("income", [(23000, 8), (23003, 10), (23500, 2), (21001, 90), (23800, 12)]),
        ("balance", [(14000, 100), (14240, 10), (12700, 500)]),
    ):
        data = {"symbol": "BVH", "statement": statement, "period": "quarter", "form": "INSURANCE",
                "periods": periods, "lines": {"columns": ["code", "name", "level", "parent", *periods],
                "rows": [[code, "synthetic", 1, None, *([value] * 4)] for code, value in lines if code != missing_code]}}
        facts, flags = algo.normalize(data, {"ticker": "BVH", "statement": statement,
            "sha256": "a" * 64, "fetched_utc": "2026-12-22T01:00:00Z"})
        if missing_code != 23003:
            assert not flags
        rows.extend(facts)
    args = case()
    args.update(ticker="BVH", entity=entity, session="2026-12-22", rows=rows, rights=d3.load_rights())
    args["share"]["observation_date"] = "2026-12-21"
    result = d3.evaluate(**args)
    if missing_code is not None:
        for method in blocked_methods:
            assert result[method]["status"] == "INPUT_BLOCKED"
            assert result[method]["value"] is None
        return
    values = {(r["canonical_metric"], r["period_semantic_state"]): r["reported_value"] for r in rows}
    assert values[("attributable_net_income", "TTM")] == 4 * (10 - 2)
    assert values[("revenue", "TTM")] == 360
    assert values[("profit_before_tax", "TTM")] == 48
    balance = "POINT_IN_TIME_BALANCE_SHEET"
    assert values[("parent_equity", balance)] == values[("total_equity", balance)] - values[("non_controlling_interests", balance)] == 90
    assert values[("total_assets", balance)] == 500
    if entity != "insurance":
        assert result["P/E_TTM"]["value"] is None
        assert "ALGOLAB_ENTITY_STATEMENT_FORM_CONFLICT" in result["P/E_TTM"]["blocker_reason_codes"]
        return
    for method, expected in {"P/E_TTM": 1000 / 32e9, "P/B": 1000 / 90e9,
                             "ROE_TTM": 32 / 90, "ROA_TTM": 32 / 500,
                             "EPS_TTM_PROXY_CURRENT_SHARES": 32e9 / 10}.items():
        assert result[method]["status"] == "RESEARCH_USABLE"
        assert result[method]["provider"] == algo.PROVIDER
        assert result[method]["value"] == pytest.approx(expected)
    from stocklookup_core.decision.private_local_valuation_index import _cell
    cell = _cell("P/E_TTM", result["P/E_TTM"])
    assert cell["provider"] == algo.PROVIDER
    assert cell["value"] == pytest.approx(1000 / 32e9)
    for method in ("EV", "EV/Sales", "EV/EBITDA"):
        assert result[method]["status"] == "NOT_APPLICABLE"
        assert result[method]["value"] is None
