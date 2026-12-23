"""Private, reviewed income items printed in original filings."""
import calendar
import json
import re
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

CONFIG = "reviewed_one_off_earnings_items_v1.json"
KEYS = set("ticker period_start period_end label_vi effect amount_vnd pbt_period_vnd page review published_date source_url source_sha256".split())


def iso_date(value):
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ValueError("Invalid ISO date")
    return date.fromisoformat(value)


def https_url(value):
    if not isinstance(value, str) or any(c.isspace() or c in '\\"<> ' for c in value):
        return False
    try:
        parsed = urlsplit(value)
        return parsed.scheme == "https" and bool(parsed.hostname) and not parsed.username
    except ValueError:
        return False


def load_reviewed_one_off_items(path: Path):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Duplicate JSON key")
            result[key] = value
        return result

    data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)
    if (not isinstance(data, dict) or set(data) != {"contract_version", "policy", "items"}
            or data["contract_version"] != "reviewed_one_off_earnings_items/v1"
            or not isinstance(data["policy"], str) or not data["policy"].strip()
            or not isinstance(data["items"], list)):
        raise ValueError("Invalid reviewed one-off contract")
    seen = set()
    for item in data["items"]:
        if not isinstance(item, dict) or set(item) != KEYS:
            raise ValueError("Invalid item keys")
        for key in ("ticker", "label_vi", "review"):
            if not isinstance(item[key], str) or not item[key].strip():
                raise ValueError("Invalid item text")
        if (not re.fullmatch(r"[A-Z0-9]+", item["ticker"])
                or item["review"] not in ("HEAD_LEADER_READ_ORIGINAL", "TWO_INDEPENDENT_READINGS")
                or item["effect"] not in ("GAIN", "LOSS")
                or any(type(item[k]) is not int or item[k] <= 0 for k in ("amount_vnd", "page"))
                or type(item["pbt_period_vnd"]) is not int
                or not https_url(item["source_url"])
                or not isinstance(item["source_sha256"], str)
                or not re.fullmatch(r"[0-9a-fA-F]{64}", item["source_sha256"])):
            raise ValueError("Invalid reviewed item")
        if not iso_date(item["period_start"]) <= iso_date(item["period_end"]) <= iso_date(item["published_date"]):
            raise ValueError("Invalid period order")
        key = tuple(item[k] for k in ("ticker", "period_start", "period_end", "label_vi"))
        if key in seen:
            raise ValueError("Duplicate reviewed item")
        seen.add(key)
    return data["items"]


def period_label(start, end):
    first, last = iso_date(start), iso_date(end)
    whole_quarters = (first.day == 1 and first.month % 3 == 1 and last.month % 3 == 0
                      and first.year == last.year
                      and last.day == calendar.monthrange(last.year, last.month)[1])
    if whole_quarters and last.month - first.month == 2:
        return f"quý {last.month // 3}/{last.year}"
    if whole_quarters and first.month == 1:
        return f"{last.month} tháng đầu năm {last.year}" if last.month < 12 else f"năm {last.year}"
    return f"{first:%d/%m/%Y} đến {last:%d/%m/%Y}"


def one_off_summary(items, ticker, session):
    cutoff = iso_date(session)
    groups = {}
    for item in items:
        if item["ticker"] == ticker and iso_date(item["published_date"]) <= cutoff:
            key = tuple(item[k] for k in ("period_start", "period_end", "pbt_period_vnd"))
            groups.setdefault(key, []).append(item)
    result = []
    for (start, end, pbt), rows in sorted(groups.items()):
        gains = sum(r["amount_vnd"] for r in rows if r["effect"] == "GAIN")
        losses = sum(r["amount_vnd"] for r in rows if r["effect"] == "LOSS")
        result.append(dict(period_start=start, period_end=end, pbt_period_vnd=pbt,
                           period_label=period_label(start, end), items=rows, gains_total_vnd=gains,
                           losses_total_vnd=losses, gain_share_of_pbt=gains / pbt if pbt > 0 else None))
    return result


def inside_ttm(summary, reporting_period):
    if not isinstance(reporting_period, str) or not re.fullmatch(r"\d{4}-Q[1-4]", reporting_period):
        return False
    year, quarter = int(reporting_period[:4]), int(reporting_period[-1])
    if year < 2:
        return False
    month = quarter * 3
    start = date(year - 1, month + 1, 1) if quarter < 4 else date(year, 1, 1)
    end = date(year, month, calendar.monthrange(year, month)[1])
    return start <= iso_date(summary["period_start"]) <= iso_date(summary["period_end"]) <= end
