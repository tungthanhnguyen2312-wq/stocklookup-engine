import hashlib
import json
from datetime import date, timedelta

import pytest

from stocklookup_core.decision import price_liquidity_card as card
from stocklookup_core.decision import private_owner_surface as surface

SESSION = "2026-12-25"
VINTAGE = SESSION + "T15:00:00+07:00"
DAYS = [(date.fromisoformat(SESSION) - timedelta(days=i)).isoformat() for i in range(30)][::-1]


def record(days):
    request = {"symbol": "ZZZ"}
    bars = [
        dict(session=day, provider="DNSE", price_basis=card.BASIS, request=request,
             price_unit="SOURCE_PRICE_UNIT_UNDOCUMENTED", retrieved_at=VINTAGE,
             close=10, high=12, low=8)
        for day in days
    ]
    bars[-1]["close"] = 11
    return dict(disposition="EXACT_SESSION_RETAINED", status="OBSERVED",
                observations=bars, request=request)


def snapshot(root, records):
    path = (root / "operations-review/p3f9b-market-wide-exact-session-scaleout-20261225"
            / "dnse_only_exact_session_snapshot.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    data = dict(artifact_type="P3F9_MVA_EXACT_SESSION_SNAPSHOT", observed_at=VINTAGE,
                candidate_count=len(records), records=records, sessions=DAYS,
                target_session=SESSION, resolved_completed_session=SESSION,
                retained_snapshot_session=SESSION, source=dict(provider="DNSE", observed_at=VINTAGE))
    path.write_text(json.dumps(data, indent=2), encoding="utf8")
    return path


def test_anniversaries_and_short_history():
    data = record(["2025-12-15", "2026-09-14", "2026-11-15", "2026-11-26", SESSION])
    lines = card.price_lines(data, "ZZZ", SESSION, VINTAGE)
    assert lines[0] == "Giá thay đổi: sau 1 tháng +10,0% · 12 tháng +10,0%"
    assert lines[1] == "Trong khoảng 12 tháng qua: thấp hơn đỉnh 8,3%, cao hơn đáy 37,5%"
    assert card._anniversary(date(2024, 3, 31), 1) == date(2024, 2, 29)
    assert "chưa đầy 1 tháng" in card.price_lines(record(DAYS[-2:]), "ZZZ", SESSION, VINTAGE)[0]


def test_range_and_bad_basis():
    days = [(date.fromisoformat(SESSION) - timedelta(days=i)).isoformat() for i in range(253)][::-1]
    data = record(days)
    data["observations"][0]["high"] = 1000
    lines = card.price_lines(data, "ZZZ", SESSION, VINTAGE)
    assert "một năm qua: thấp hơn đỉnh 8,3%" in lines[1]
    assert card._against(10, 10, "đỉnh") == "bằng đỉnh"
    for key in ("price_basis", "price_unit", "retrieved_at"):
        data = record(days)
        data["observations"][1][key] = "unknown"
        assert not card.price_lines(data, "ZZZ", SESSION, VINTAGE)


def test_window():
    values = [0] + [1000000] * 19
    assert "thấp hơn mức bình quân 100,0%" in card.turnover_lines((DAYS[-25:-5][::-1], values), DAYS)[-1]
    assert not card.turnover_lines((DAYS[-26:-6][::-1], values), DAYS)
    assert not card.turnover_lines((DAYS[-21:-2] + [SESSION], values), DAYS)
    assert not card.turnover_lines((DAYS[-20:][::-1], [0] * 20), DAYS)
    assert card._vn(1234.5) == "1.234,5"


@pytest.mark.parametrize("unit", ["VND", "USD"])
def test_retained_page(tmp_path, unit):
    snapshot(tmp_path, {"ZZZ": record(DAYS)})
    probe = tmp_path / "private-official-liquidity-v1" / (card.PREFIX + "20261225") / "probe"
    (probe / "raw").mkdir(parents=True)
    rows = []
    for day in DAYS[-20:]:
        dt = date.fromisoformat(day)
        row = dict(symbol="ZZZ", month=dt.month, year=dt.year, unit=unit,
                   reportDate=(dt - date(1970, 1, 1)).days * 86400)
        for fields in card.official.HOSE_COMPONENT_FIELDS.values():
            for field in fields:
                row[field] = 0
        row.update(mainValue=1000000, totalValue=1000000, mainVolume=100, totalShare=100)
        rows.append(row)
    raw = json.dumps(dict(success=True, data=dict(list=rows))).encode()
    digest = hashlib.sha256(raw).hexdigest()
    path = probe / "raw" / (digest + ".bin")
    path.write_bytes(raw)
    receipt = dict(request=dict(symbol="ZZZ", exchange="HOSE", source=card.SOURCE,
                                page=1, rows_requested=20), outcome="OK", http_status=200,
                   retrieved_at=VINTAGE, sha256=digest, bytes=len(raw))
    (probe / "request_ledger.jsonl").write_text(json.dumps(receipt), encoding="utf8")
    lines = card.load(tmp_path, SESSION)["ZZZ"]
    assert any("1,0 triệu" in line for line in lines) == (unit == "VND")
    path.write_bytes(raw + b" ")
    assert len(card.load(tmp_path, SESSION)["ZZZ"]) == 2


def test_transfer_cohort(tmp_path, monkeypatch):
    transfer, = card.scheduled_venue_transfer.load_transfers()
    assert len(transfer.tickers) == 299
    assert transfer.scheduled_no_trading_sessions >= {SESSION}
    snapshot(tmp_path, {"ZZZ": record(DAYS)})
    pause = {SESSION}
    monkeypatch.setattr(card.scheduled_venue_transfer, "transfer_for",
                        lambda ticker, transfers: type("T", (), {"scheduled_no_trading_sessions": pause}))
    assert not card.load(tmp_path, SESSION)  # the scheduled-pause card covers that day
    pause.clear()
    assert "ZZZ" in card.load(tmp_path, SESSION)  # prices return once the stock trades again


def test_fail_soft(tmp_path):
    assert not card.load(tmp_path, SESSION)
    path = snapshot(tmp_path, {"ZZZ": record(DAYS)})
    path.write_bytes(b"{")
    assert not card.load(tmp_path, SESSION)
    with path.open("wb") as stream:
        stream.truncate(512 * card.MIB + 1)
    assert not card.load(tmp_path, SESSION)


def test_escape_and_private_shell(tmp_path, monkeypatch):
    web = tmp_path / "web"
    web.mkdir()
    (web / "dashboard.html").write_text("public", encoding="utf8")
    target = tmp_path / "private"
    target.mkdir()
    monkeypatch.setattr(card, "load", lambda *args: pytest.fail("shell must not load private cards"))
    surface._copy_dashboard_app_shell(web, target)
    assert (target / "dashboard.html").read_text(encoding="utf8") == "public"
    assert "data-price-liquidity" not in (web / "dashboard.html").read_text(encoding="utf8")
    assert "&lt;script&gt;" in card.render_block(("<script>",))
    assert not card.render_block(None)
