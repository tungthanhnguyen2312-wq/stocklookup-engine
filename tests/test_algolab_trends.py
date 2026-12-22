import json
from pathlib import Path

from stocklookup_core.decision import vowner_fundamental_trends as vft
from stocklookup_core.financial import algolab_owner_snapshot as algo

ROOT = Path(__file__).resolve().parents[1]


def test_algolab_trends_extension(tmp_path, monkeypatch):
    raw = tmp_path / "raw_source"
    entries = []
    periods = ["2026-Q3", "2026-Q2", "2026-Q1", "2025-Q4", "2025-Q3", "2025-Q2", "2025-Q1", "2024-Q4"]
    profiles = {"ONLY": "corporate", "BOTH": "corporate", "BANK": "bank",
                "SEC": "securities", "GAP": "corporate"}
    monkeypatch.setattr(vft, "load_layered_entity_profiles", lambda: profiles.copy())
    for ticker, entity in profiles.items():
        form = {"corporate": "NON_FINANCE", "bank": "BANK", "securities": "SECURITIES"}[entity]
        labels = periods if ticker != "GAP" else periods[:2]
        count = len(labels)
        for statement, lines in [
            ("income", [(421701 if entity == "bank" else 21001, [200]*4+[100]*4),
                        (23000, [20]*4+[10]*4), (23003, [25]*4+[15]*4), (23500, [5]*8)]),
            ("balance", [(14000, [105]*8), (14240, [5]*8)]),
            ("cash", [(32000, [30]*8)]),
        ]:
            body = algo.encode({"status": "ok", "data": {
                "symbol": ticker, "form": form, "period": "quarter", "statement": statement,
                "periods": labels, "lines": {"columns": ["code", "name", "level", "parent", *labels],
                    "rows": [[code, "", 1, None, *values[:count]] for code, values in lines]}}})
            path = raw / "raw" / ticker / (statement + "_quarter.json")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(body)
            entries.append({"ticker": ticker, "statement": statement, "form": form, "status": "OK",
                            "sha256": algo.sha(body), "bytes": len(body), "fetched_utc": "2026-12-22T01:00:00Z"})
    (raw / "ledger.jsonl").write_bytes(b"".join(map(algo.encode, entries)))
    pin = algo.build(raw, tmp_path / algo.STORE, repo_root=ROOT)
    existing = {"ticker": "BOTH", "entity_class": "corporate", "statement_scope": "consolidated",
                "warnings": [], "warning_checks": {}, "metrics": {}}
    base = vft._unavailable_payload(session="2026-12-22", reason="fixture")
    base.update(status="AVAILABLE", rows=[existing], ticker_count=1)
    before = algo.encode(existing)
    from stocklookup_core.decision import private_local_valuation_index as lvi
    path = tmp_path / "evaluated.json"
    path.write_bytes(algo.encode({"contract_version": lvi.SOURCE_CONTRACT,
                                 "requested_at": "2026-12-22T15:00:00+07:00",
                                 "algolab_owner_snapshot": pin, "records": {}}))
    local = lvi.build_local_valuation_index(tmp_path, base["session"], path=path)
    assert local["rows"] == []
    assert local["source"]["algolab_owner_snapshot"] == pin
    full = vft.extend_algolab_trends(base, tmp_path, local, repo_root=ROOT)
    assert algo.encode(full["rows"][0]) == before == algo.encode(base["rows"][0])
    by_ticker = {r["ticker"]: r for r in full["rows"]}
    assert list(by_ticker) == ["BOTH", "BANK", "GAP", "ONLY", "SEC"]
    row = by_ticker["ONLY"]
    assert row["provider"] == algo.PROVIDER
    assert row["snapshot_identity"] == pin["snapshot_identity"]
    metrics = row["metrics"]
    assert metrics["revenue_latest_q_yoy"]["value"] == 1
    assert metrics["parent_pat_latest_q_yoy"]["value"] == 1
    assert metrics["parent_pat_ttm_yoy"]["value"] == 1
    assert metrics["parent_pat_margin_latest_q"]["value"] == .1
    assert metrics["roe_ttm"]["value"] == .8
    assert row["series"]["parent_profit_after_tax"]["ttm"]["current"]["value"] == 80e9
    for name in ("BANK", "SEC"):
        assert by_ticker[name]["metrics"]["ocf_to_parent_pat_ttm"]["status"] == vft.NOT_APPLICABLE_ENTITY_CLASS
        assert by_ticker[name]["metrics"]["parent_pat_latest_q_yoy"]["value"] == 1
    missing = by_ticker["GAP"]["metrics"]["parent_pat_ttm_yoy"]
    assert missing["status"] == "NOT_AVAILABLE" and missing["reason"] and missing["value"] is None
    assert vft.extend_algolab_trends(base, tmp_path / "missing", local, repo_root=ROOT) == base
    assert vft.extend_algolab_trends(base, tmp_path, {"session": base["session"]}, repo_root=ROOT) == base
    unavailable = {**pin, "status": "UNAVAILABLE", "reason": "ALGOLAB_OWNER_SESSION_SNAPSHOT_DRIFT"}
    path.write_bytes(algo.encode({"contract_version": lvi.SOURCE_CONTRACT,
                                 "requested_at": "2026-12-22T15:00:00+07:00",
                                 "algolab_owner_snapshot": unavailable, "records": {}}))
    blocked = lvi.build_local_valuation_index(tmp_path, base["session"], path=path)
    assert blocked["source"]["algolab_owner_snapshot"] == unavailable
    assert vft.extend_algolab_trends(base, tmp_path, blocked, repo_root=ROOT) == base
    profiles["ONLY"] = "bank"
    conflict = vft.extend_algolab_trends(base, tmp_path, local, repo_root=ROOT)
    assert "ONLY" not in {row["ticker"] for row in conflict["rows"]}
    assert conflict["algolab_form_conflicts"]["ONLY"] == "ALGOLAB_ENTITY_STATEMENT_FORM_CONFLICT"
    assert json.loads(vft.js_fallback(full).split(" = ", 1)[1].rstrip(";\n")) == full
