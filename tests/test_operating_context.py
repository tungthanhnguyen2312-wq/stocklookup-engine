import copy
import re
from pathlib import Path

import openpyxl
import pytest

from stocklookup_core.research import operating_context as oc
from tools.import_operating_context import import_workbook


def fact(id_, **changes):
    row = dict(record_id=id_, entity_scope="POW_REPORTED_TOTAL", metric="generation",
               period="2026-11", period_basis="MONTH", value=2383, unit="million_kWh",
               yoy_pct_reported="", mom_pct_reported="", source_status="IR_REPORTED",
               published_date="2026-12-15", observed_date="2026-12-22", source_id="POW",
               source_url="https://example.org/source", locator="page 1", limitation="<script>alert(1)</script>",
               admission_status="NON_VOTING_CANDIDATE")
    row.update(changes)
    return row


def snapshot(rows):
    return dict(schema=1, input_sha256="a"*64, facts=rows,
                sources=[dict(source_id=id_, publisher="Publisher", published_date="2026-12-15",
                              source_url="https://example.org/source", description="source")
                         for id_ in ("POW", "VIS-held")])


def workbook(path, data):
    book = openpyxl.Workbook()
    book.remove(book.active)
    for name, columns, rows in (("FACTS", oc.FACT_COLUMNS, data["facts"]),
                                 ("SOURCES", oc.SOURCE_COLUMNS, data["sources"])):
        sheet = book.create_sheet(name)
        sheet.append(columns)
        for row in rows:
            sheet.append([row[k] for k in columns])
    book.save(path)


def test_bad_import_preserves_active(tmp_path):
    path = tmp_path / "input.xlsx"
    data = snapshot([fact("1")])
    workbook(path, data)
    digest = import_workbook(path, tmp_path)
    for bad in (fact("1"), fact("2", source_id="bad"), fact("2", value="nan"),
                fact("2", published_date="2026-12-23"), fact("2", observed_date="bad")):
        broken = copy.deepcopy(data)
        broken["facts"].append(bad)
        workbook(path, broken)
        with pytest.raises(ValueError):
            import_workbook(path, tmp_path)
        assert (tmp_path / oc.DIRECTORY / "ACTIVE").read_text().strip() == digest
    assert "events" not in oc.project(tmp_path, "2026-12-22", {"POW"}, set())


def test_projection(tmp_path):
    rows = [fact("actual", source_url="javascript:alert(1)"),
            fact("plan", metric="generation_plan", value=1912),
            fact("held", source_id="VIS-held", value=99999),
            fact("unknown", entity_scope="POW_UNKNOWN"),
            fact("future", observed_date="2026-12-23"),
            fact("ytd", period="2026-01/11", period_basis="YTD"),
            fact("older", period="2026-01/10", period_basis="YTD", value=20)]
    digest = oc.publish(tmp_path, snapshot(rows))
    result = oc.project(tmp_path, "2026-12-22", {"POW"}, set())
    cards = {r["record_id"]: r for r in result["cards"]["POW"]}
    assert set(cards) == {"actual", "plan", "ytd", "older"}
    assert "Tính từ hai số trên" in cards["actual"]["text"]
    assert "Tính từ hai số trên" not in cards["ytd"]["text"]
    assert cards["actual"]["url"] == ""
    assert result["unmapped_limitations"] == 4
    assert cards["actual"]["limitation"] == "Có lưu ý của nguồn (xem báo cáo gốc)"
    assert "Theo báo cáo" not in cards["actual"]["text"]
    assert result["later_snapshot"]
    assert result["held_counts"] == {"VIS-held": 1}
    assert result["unmapped"] == {"POW_UNKNOWN": 1}
    assert "esc(r.limitation)" in oc.JS and "&lt;" in oc.JS
    assert 'parsed.protocol === "https:"' in oc.JS
    (tmp_path / oc.DIRECTORY / (digest + ".json")).write_bytes(b"corrupt")
    assert oc.load_snapshot(tmp_path)["status"] == "UNAVAILABLE"


def test_materialization_keeps_operating_context_private(tmp_path):
    import test_private_owner_surface as fixture

    runtime, web, output, op_dir = fixture._make_runtime_fixture(tmp_path)
    retained = tmp_path / "retained"
    marker = "OPERATING_PRIVATE_TEST_MARKER"
    data = snapshot([fact("1", limitation=marker, published_date=fixture.SESSION,
                          observed_date=fixture.SESSION)])
    data["sources"][0]["published_date"] = fixture.SESSION
    data["sources"][0]["publisher"] = marker
    oc.publish(retained, data)
    fixture._materialize(session=fixture.SESSION, runtime_root=runtime, web_dir=web,
                         output_dir=output, operation_dir=op_dir, retained_evidence_root=retained,
                         explicit_held_tickers=["POW"], ensure_runtime=False, run_dashboard_tools=False)
    data = output / "data/private_operating_context.js"
    assert marker in data.read_text(encoding="utf-8")
    page = (output / "dashboard.html").read_text(encoding="utf-8")
    assert page.index('id="operating-context"') > page.index('id="hose-disclosures"')
    assert 'publication_surface !== "LOCAL"' in oc.JS
    for directory in (runtime, web, output):
        for path in directory.rglob("*"):
            if path.is_file() and path != data:
                assert marker.encode() not in path.read_bytes(), path
    root = Path(__file__).resolve().parents[1]
    allowed = {"stocklookup_core/decision/private_owner_surface.py",
               "stocklookup_core/research/operating_context.py", "tools/import_operating_context.py"}
    for directory in (root / "stocklookup_core", root / "tools"):
        for path in directory.rglob("*.py"):
            if path.relative_to(root).as_posix() not in allowed:
                assert not re.search(r"\boperating_context\b", path.read_text(encoding="utf-8")), path

def test_optional_sheets_and_event_window(tmp_path):
    data = snapshot([fact("1")])
    data["series"] = [fact("2", series_id="power", period="2026-10")]
    event = dict(event_id="e1", scope="POW_REPORTED_TOTAL", ticker="POW", event_type="IR",
                 date="2027-01-10", date_status="ESTIMATED", title_vi="<img onerror=alert(1)>",
                 why_it_matters_vi="Công bố vận hành", source_url="javascript:alert(1)",
                 published_date="2026-12-15", observed_date="2026-12-22", limitation="")
    data["events"] = [event, dict(event, event_id="e2", date="2027-03-01")]
    path = tmp_path / "optional.xlsx"
    workbook(path, data)
    book = openpyxl.load_workbook(path)
    for name, columns, rows in (("DRIVER_SERIES", oc.FACT_COLUMNS + ["series_id"], data["series"]),
                                 ("CATALYST_CALENDAR", oc.EVENT_COLUMNS, data["events"])):
        sheet = book.create_sheet(name)
        sheet.append(columns)
        for row in rows:
            sheet.append([row[k] for k in columns])
    book.save(path)
    import_workbook(path, tmp_path)
    result = oc.project(tmp_path, "2026-12-22", {"POW"}, set())
    assert len(result["cards"]["POW"]) == 2
    assert len(result["events"]) == 1
    assert result["events"][0]["url"] == ""
    assert result["events"][0]["date_status"] == "ESTIMATED"
    assert "esc(r.title)" in oc.JS


def test_partial_dates_gaps_held_point_and_market_events(tmp_path, monkeypatch):
    monkeypatch.setitem(oc.HELD_POINTS, ("POW_SYSTEM_FMP", "2025-11"), "fixture hold")
    data = snapshot([fact("1")])
    data["sources"][0]["published_date"] = "2026-11"
    base = fact("series", series_id="POW_LEGACY_GAS_GENERATION", published_date="2026-11")
    data["series"] = [base,
                      dict(base, record_id="gap", period="2026-10", value=None, source_id=None,
                           published_date=None, source_url=None, limitation="Source missing",
                           admission_status="MISSING_NOT_ADMISSIBLE"),
                      dict(base, record_id="held", series_id="POW_SYSTEM_FMP", period="2025-11", value=295,
                           unit="VND/kWh"),
                      dict(base, record_id="future", period="2026-12", published_date="2026-12", observed_date="2026-12-31")]
    event = dict(event_id="market", scope="MARKET", ticker="", event_type="IR",
                 date="2027-02-04/2027-02-10", date_status="WINDOW", title_vi="Market",
                 why_it_matters_vi="Calendar", source_url="https://example.org/event",
                 published_date="2026-11", observed_date="2026-12-22", limitation="")
    data["events"] = [event, dict(event, event_id="issuer", scope="ISSUER", ticker="POW", date="2027-01"),
                      dict(event, event_id="future", published_date="2026-12", observed_date="2026-12-31")]
    digest = oc.publish(tmp_path, data)
    projected = oc.project(tmp_path, "2026-12-22", {"POW"}, set())
    assert projected["held_counts"]["POW_SYSTEM_FMP|2025-11"] == 1
    assert projected["held_points"][0]["period"] == "2025-11"
    assert [e["date"] for e in projected["events"]] == ["2027-01", "2027-02-04/2027-02-10"]
    chart = projected["series"]["POW"][0]
    assert [s["period"] for s in chart["slots"]] == ["2026-10", "2026-11"]
    assert chart["slots"][0]["values"][0]["value"] is None
    assert chart["slots"][0]["values"][0]["reason"] == "Thiếu nguồn."
    for malformed in ("2027-13", "2027-02-30", "2027-03/2027-02"):
        broken = copy.deepcopy(data)
        broken["events"][0]["date"] = malformed
        with pytest.raises(ValueError):
            oc.publish(tmp_path, broken)
        assert (tmp_path / oc.DIRECTORY / "ACTIVE").read_text().strip() == digest

@pytest.mark.parametrize("failed", ["hose", "operating"])
def test_independent_mounts(tmp_path, monkeypatch, failed):
    import test_private_owner_surface as fixture
    from stocklookup_core.research import hose_official_disclosures as hose
    calls = []
    def fail(*args):
        raise ValueError("fixture mount failure")
    def succeed(*args):
        calls.append(True)
    monkeypatch.setattr(hose, "mount_hose_disclosures", fail if failed == "hose" else succeed)
    monkeypatch.setattr(oc, "mount_operating_context", fail if failed == "operating" else succeed)
    runtime, web, output, op_dir = fixture._make_runtime_fixture(tmp_path)
    fixture._materialize(session=fixture.SESSION, runtime_root=runtime, web_dir=web,
                         output_dir=output, operation_dir=op_dir, retained_evidence_root=tmp_path,
                         explicit_held_tickers=["POW"], ensure_runtime=False, run_dashboard_tools=False)
    assert calls == [True]
