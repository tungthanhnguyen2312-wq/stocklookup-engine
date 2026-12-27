"""Private display only. Read the retained DNSE snapshot and hash-bound HOSE pages."""
import calendar
import hashlib
import json
import re
from datetime import date, datetime
from html import escape
from pathlib import Path

from stocklookup_core.evidence import official_exchange_trading_statistics as official
from stocklookup_core.evidence import scheduled_venue_transfer

ERRORS = (OSError, ValueError, KeyError, TypeError, OverflowError, RecursionError)
BASIS = "CURRENT_DESCRIPTIVE_DNSE_REST_ADJUSTED_RETROSPECTIVE_RAW_AS_TRADED_NOT_PROMOTED"
SOURCE = official.SOURCE_HOSE_TRADING_RESULT
PREFIX = "official-exchange-liquidity-acquisition-v1-"
# The retained 294 MB snapshot is pretty-printed. Bound the whole file, each
# ticker (about 250 bars), metadata, ledger and individual 20-row response.
MIB = 1024 * 1024


def _read(path, limit):
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError("oversized input")
    return data


def _day(value):
    day = date.fromisoformat(value)
    if day.isoformat() != value:
        raise ValueError("invalid session")
    return day


def _number(value, *, allow_zero=False):
    if type(value) not in (int, float) or not 0 <= value <= 1e16 or (not allow_zero and not value):
        raise ValueError("invalid number")
    return value


def _vn(value):
    return format(value, ",.1f").translate(str.maketrans(",.", ".,"))


def _percent(value, base):
    change = 100 * (value / base - 1)
    if abs(change) < .05:
        return "0,0%"
    return f"{'+' if change > 0 else ''}{_vn(change)}%"


def _against(value, base, name):
    change = round(100 * (value / base - 1), 1)
    if not change:
        return f"bằng {name}"
    return f"{'cao' if change > 0 else 'thấp'} hơn {name} {_vn(abs(change))}%"


def _anniversary(day, months):
    year, month = divmod(day.year * 12 + day.month - 1 - months, 12)
    return date(year, month + 1, min(day.day, calendar.monthrange(year, month + 1)[1]))


def price_lines(record, ticker, session, vintage):
    if record["disposition"] != "EXACT_SESSION_RETAINED" or record["status"] != "OBSERVED":
        return ()
    bars = record["observations"]
    if not 2 <= len(bars) <= 512 or bars[-1]["session"] != session:
        return ()
    dates = []
    for bar in bars:
        day = _day(bar["session"])
        if (dates and day <= dates[-1]) or (
            bar["provider"] != "DNSE" or bar["price_basis"] != BASIS
            or bar["price_unit"] != "SOURCE_PRICE_UNIT_UNDOCUMENTED"
            or bar["retrieved_at"] != vintage or bar["request"] != record["request"]
            or bar["request"]["symbol"] != ticker
            or not _number(bar["low"]) <= _number(bar["close"]) <= _number(bar["high"])
        ):
            return ()
        dates.append(day)
    today = dates[-1]
    close = bars[-1]["close"]
    changes = []
    for months in (1, 3, 12):
        anniversary = _anniversary(today, months)
        for index in range(len(dates) - 2, -1, -1):
            if dates[index] <= anniversary:
                if (anniversary - dates[index]).days <= 10:
                    changes.append(f"{months} tháng {_percent(close, bars[index]['close'])}")
                break
    window = bars[-252:]
    if len(window) == 252:
        span = "một năm qua"
    else:
        months = round((today - dates[0]).days / 30.44)
        span = f"khoảng {months} tháng qua" if months else "chưa đầy 1 tháng qua"
    high = max(bar["high"] for bar in window)
    low = min(bar["low"] for bar in window)
    lines = ["Giá thay đổi: sau " + " · ".join(changes)] if changes else []
    against = ", ".join((_against(close, high, "đỉnh"), _against(close, low, "đáy")))
    lines.append(f"Trong {span}: {against}")
    lines.append("Tính trên giá đã điều chỉnh của nguồn giá")
    return tuple(lines)


def _records(path):
    # Split only at the snapshot writer's top-level record boundaries.
    # Reject other layouts rather than guessing field boundaries.
    if path.stat().st_size > 512 * MIB:
        raise ValueError("oversized snapshot")
    with path.open("rb") as stream:
        chunk = bytearray()
        for line in iter(lambda: stream.readline(MIB + 1), b""):
            if line.rstrip() == b'  "records": {':
                break
            chunk.extend(line)
            if len(chunk) > MIB:
                raise ValueError("oversized header")
        header = json.loads(chunk.rstrip().removesuffix(b",") + b"}")
        yield header
        chunk.clear()
        last_record = False
        for line in iter(lambda: stream.readline(MIB + 1), b""):
            if line.rstrip() == b"  },":
                if chunk or not last_record:
                    raise ValueError("incomplete record")
                break
            if last_record:
                raise ValueError("missing record separator")
            chunk.extend(line)
            if len(chunk) > MIB:
                raise ValueError("oversized record")
            if line.rstrip() in (b"    },", b"    }"):
                last_record = line.rstrip() == b"    }"
                entry = json.loads(b"{" + chunk.rstrip().removesuffix(b",") + b"}")
                if len(entry) != 1:
                    raise ValueError("ambiguous record")
                yield next(iter(entry.items()))
                chunk.clear()
        footer = stream.read(MIB + 1)
        if len(footer) > MIB:
            raise ValueError("oversized footer")
        yield None, json.loads(b"{" + footer)


def _snapshot(path, session):
    parts = _records(path)
    header = next(parts)
    if header["artifact_type"] != "P3F9_MVA_EXACT_SESSION_SNAPSHOT":
        raise ValueError("wrong snapshot")
    prices = {}
    observed = set()
    vintage = header["observed_at"]
    if datetime.fromisoformat(vintage).date() != _day(session):
        raise ValueError("wrong vintage")
    for ticker, record in parts:
        if ticker is None:
            footer = record
            break
        if ticker in prices or len(prices) >= 5000 or not re.fullmatch("[A-Z0-9]{3,8}", ticker):
            raise ValueError("invalid universe")
        try:
            lines = price_lines(record, ticker, session, vintage)
            if lines:
                observed.update(bar["session"] for bar in record["observations"][-25:])
        except ERRORS:
            lines = ()
        prices[ticker] = lines
    sessions = footer["sessions"]
    if not isinstance(sessions, list) or not 20 <= len(sessions) <= 512:
        raise ValueError("invalid calendar")
    for value in sessions:
        _day(value)
    if (len(prices) != header["candidate_count"] or footer["target_session"] != session
            or footer["retained_snapshot_session"] != session or footer["resolved_completed_session"] != session
            or footer["source"]["provider"] != "DNSE" or footer["source"]["observed_at"] != vintage
            or sessions != sorted(set(sessions)) or sessions[-1] != session):
        raise ValueError("inconsistent snapshot")
    # The snapshot calendar covers 20 sessions. Extend it with earlier
    # observed market sessions for pages ending up to five sessions ago.
    if any(day >= sessions[0] and day not in sessions for day in observed):
        return prices, []
    earlier = sorted(day for day in observed if day < sessions[0])
    return prices, earlier[-5:] + sessions


def _page(probe, receipt, ticker):
    digest = receipt["sha256"]
    if not re.fullmatch("[0-9a-f]{64}", digest):
        raise ValueError("invalid hash")
    raw = _read(probe / "raw" / (digest + ".bin"), 256 * 1024)
    if len(raw) != receipt["bytes"] or hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError("unbound response")
    parsed = official.parse_hose_trading_result(raw, symbol=ticker)
    rows = parsed["rows"]
    if parsed["rejected"] or len(rows) != 20:
        raise ValueError("incomplete page")
    days, values = [], []
    for row in rows:
        source = row["raw_row"]
        if (row["row_integrity"] != "COMPONENTS_SUM_TO_TOTAL"
                or any(source.get(key, "VND") != "VND"
                       for key in ("currency", "unit", "value_unit", "valueUnit", "mainValueUnit"))):
            raise ValueError("invalid exchange figures")
        value = row["components"][official.MATCHED_ROUND_LOT]["value_vnd"]
        days.append(row["session"])
        values.append(_number(value, allow_zero=True))
    if days[0] > datetime.fromisoformat(receipt["retrieved_at"]).date().isoformat():
        raise ValueError("future session")
    return days, values


def turnover_lines(page, sessions):
    days, values = page
    if len(days) != 20 or len(values) != 20 or days[0] not in sessions[-6:]:
        return ()
    end = sessions.index(days[0]) + 1
    if days != sessions[max(0, end - 20):end][::-1]:
        return ()
    average = sum(values) / 20
    if not average:
        return ()
    amount = f"{_vn(average / 1e9)} tỷ" if average >= 1e8 else f"{_vn(average / 1e6)} triệu"
    return (f"Khớp lệnh bình quân 20 phiên đến {_day(days[0]):%d/%m}: {amount} đồng mỗi phiên",
            f"Riêng phiên {_day(days[0]):%d/%m}: {_against(values[0], average, 'mức bình quân')}")


def _pages(root, session):
    receipts = {}
    batches = sorted(root.glob(PREFIX + "????????"))
    found = False
    for batch in batches:
        if not batch.name[-8:].isdigit() or batch.name[-8:] > session.replace("-", ""):
            continue
        if (_day(session) - datetime.strptime(batch.name[-8:], "%Y%m%d").date()).days > 14:
            continue
        probe = batch / "probe"
        found = True
        for line in _read(probe / "request_ledger.jsonl", 2 * MIB).splitlines():
            receipt = json.loads(line)
            request = receipt["request"]
            if request["source"] != SOURCE or request["exchange"] != "HOSE":
                continue
            ticker = request["symbol"]
            if not re.fullmatch("[A-Z0-9]{3,8}", ticker) or len(receipts) >= 5000:
                raise ValueError("invalid ledger universe")
            if receipt["outcome"] != "OK" or receipt["http_status"] != 200:
                continue
            if request["page"] != 1 or request["rows_requested"] != 20:
                continue
            if datetime.fromisoformat(receipt["retrieved_at"]).date() > _day(session):
                continue
            receipts[ticker] = probe, receipt
    if not found:
        raise ValueError("missing exchange evidence")
    pages = {}
    for ticker, (probe, receipt) in receipts.items():
        try:
            pages[ticker] = _page(probe, receipt, ticker)
        except ERRORS:
            pages[ticker] = None
    return pages


def load(root, session):
    if root is None:
        return {}
    try:
        day = _day(session)
        root = Path(root)
        if root.name == "operations-review":
            root = root.parent
        transfers = scheduled_venue_transfer.load_transfers()
        snapshot = (root / "operations-review" / f"p3f9b-market-wide-exact-session-scaleout-{day:%Y%m%d}"
                    / "dnse_only_exact_session_snapshot.json")
        prices, sessions = _snapshot(snapshot, session)
    except ERRORS:
        return {}
    try:
        pages = _pages(root / "private-official-liquidity-v1", session)
    except ERRORS:
        pages = None
    result = {}
    for ticker, lines in prices.items():
        transfer = scheduled_venue_transfer.transfer_for(ticker, transfers)
        if transfer and session in transfer.scheduled_no_trading_sessions:
            # The scheduled-pause card already explains the day without trades.
            continue
        if pages is not None and lines:
            if ticker not in pages:
                lines += ("Chưa có số liệu giá trị giao dịch từ sàn cho mã này.",)
            elif pages[ticker]:
                lines += turnover_lines(pages[ticker], sessions)
        if lines:
            result[ticker] = lines
    return result


def render_block(item):
    if not item:
        return ""
    body = "".join(f"<div>{escape(line)}</div>" for line in item)
    return ('<section data-price-liquidity style="min-width:0;overflow-wrap:anywhere;'
            'margin:0 0 16px;padding:12px;border:1px solid #94a3b873;border-radius:12px;'
            'font-size:14px;line-height:1.5"><h3 style="margin:0 0 6px;font-size:16px">'
            'Giá và giá trị giao dịch</h3>' + body + '</section>')
