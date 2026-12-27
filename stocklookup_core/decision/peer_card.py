"""Private dossier comparison using reviewed principal businesses."""
from collections import defaultdict
from datetime import date
from html import escape
from pathlib import Path
import re
from statistics import median

from stocklookup_core.decision import valuation_card as valuation
from stocklookup_core.decision.reviewed_annual_history import load_for_session
from stocklookup_core.decision.reviewed_bank_asset_quality import _read_json
from stocklookup_core.decision.reviewed_one_off_earnings import https_url, iso_date

POLICY_CONFIG = "reviewed_policy_changes_v1.json"
CONFIG = "reviewed_peer_groups_v1.json"
FINANCE = {"bank": "Ngân hàng", "securities": "Chứng khoán", "insurance": "Bảo hiểm"}
METRICS = tuple(item for item in valuation._METRICS if item[0] in ("pe_ttm", "pb", "roe_ttm"))
# The wording of calculation_basis differs by source for one and the same formula, and a company without
# subsidiaries files company statements only. What must match is the period and whose equity is counted.
FORMULAS = {"pe_ttm": ("current_market_cap / ", "parent"), "pb": ("current_market_cap / reported_equity", ""),
            "roe_ttm": ("TTM_parent_profit / ending_equity", "")}
HARMLESS = {"EARNINGS_QUALITY:REVIEWED_TTM_BRIDGE_ONLY", "WARNING:PRICE_LAST_TRADE_NOT_SESSION"}


def reviewed_groups(items, profiles, revenue, entities):
    groups = {}
    seen = set()
    for item in items:
        ticker, group, basis, words = (item[key] for key in ("ticker", "group", "basis", "evidence"))
        if (ticker in seen or not re.fullmatch(r"[A-Z0-9]+", ticker)
                or not isinstance(group, str) or not group.strip()
                or not isinstance(words, str) or not words.strip()):
            raise ValueError("Invalid peer group")
        seen.add(ticker)
        if basis == "ENTITY_CLASS":
            if FINANCE.get(words) != group:
                raise ValueError("Invalid financial group")
            if entities.get(ticker) == words:
                groups[ticker] = group
            continue
        if group in FINANCE.values() or basis not in ("DESCRIPTION", "REVENUE_MIX"):
            raise ValueError("Invalid peer basis")
        source = profiles if basis == "DESCRIPTION" else revenue
        if ticker not in source or entities.get(ticker) != "corporate":
            continue
        if basis == "DESCRIPTION":
            valid = words in source[ticker]["what_it_does"]
        else:
            lines = sorted(source[ticker]["lines"], key=lambda line: line["vnd"], reverse=True)
            valid = (lines[0]["vnd"] > 0 and words == lines[0]["name"]
                     and (len(lines) == 1 or lines[0]["vnd"] > lines[1]["vnd"]))
        if valid:
            groups[ticker] = group
    return groups


def _values(row, session):
    cells = row["metrics"]
    if row.get("review_hold") or row.get("row_warnings") or row.get("price_basis_review"):
        return {}
    if any((valuation._value(row, key) or 0) < 0 for key in ("bvps", "eps_ttm", "roe_ttm", "roa_ttm")):
        return {}
    if (cells.get("pe_ttm") or {}).get("status") == "PE_NOT_MEANINGFUL":
        return {}
    codes = [code for cell in cells.values() if cell
             for field in ("warnings", "screen_ineligible_reasons") for code in cell.get(field, [])]
    profit_warning = ((row.get("earnings_quality") or {}).get("reviewed_one_off_items")
                      or any(marker in code for marker, _ in valuation._NOTES[:4] for code in codes))
    if any(marker in code for marker, _ in valuation._NOTES[4:] for code in codes):
        return {}
    for cell in cells.values():
        if cell and cell.get("last_trade_session"):
            age = (session - date.fromisoformat(cell["last_trade_session"])).days
            if not 0 <= age <= valuation._STALE_TRADE_DAYS:
                return {}
    values = {}
    for key, _, _, _, _ in METRICS:
        if profit_warning and key != "pb":
            continue
        cell = cells.get(key) or {}
        number = valuation._value(row, key)
        if not number or number < 0 or cell.get("status") != "RESEARCH_USABLE":
            continue
        if key == "roe_ttm" and number > valuation._MAX_ROE:
            continue
        reasons = set(cell.get("screen_ineligible_reasons") or ())
        if reasons - HARMLESS or (cell.get("screen_eligible") is not True and not reasons):
            continue
        warnings = set(cell.get("warnings") or ())
        if warnings - {"PRICE_LAST_TRADE_NOT_SESSION"}:
            continue
        trade_warning = "PRICE_LAST_TRADE_NOT_SESSION" in warnings or "WARNING:PRICE_LAST_TRADE_NOT_SESSION" in reasons
        if trade_warning and not cell.get("last_trade_session"):
            continue
        end = cell.get("period_end")
        if not end or not 0 <= (session - date.fromisoformat(end)).days <= valuation._STALE_DAYS:
            continue
        prefix, word = FORMULAS[key]
        basis = cell.get("calculation_basis") or ""
        if not basis.startswith(prefix) or word not in basis:
            continue
        if not cell.get("earnings_attribution") and key != "pb":
            continue
        if key == "pb" and not cell.get("equity_basis"):
            continue
        signature = (end, cell.get("equity_basis"))
        values[key] = (signature, number)
    return values


def _growth_lines(groups, history):
    cohorts = defaultdict(dict)
    for ticker, item in history.items():
        years = [y for y in item["years"] if 2022 <= y["fiscal_year"] <= 2025]
        if ticker not in groups or len(years) != 4 or any(y["restated"] for y in years):
            continue
        first = years[0]
        for key, label in (("revenue_vnd", "Doanh thu"), ("parent_profit_vnd", "Lợi nhuận thuộc cổ đông công ty mẹ")):
            amounts = [y[key] for y in years]
            if any(not amount or amount < 0 for amount in amounts):
                continue
            if key == "parent_profit_vnd" and amounts[0] < 10_000_000_000:
                continue
            cohort = (groups[ticker], first["scope"], first["period_end"][5:], label)
            cohorts[cohort][ticker] = 100 * ((amounts[-1] / amounts[0]) ** (1 / 3) - 1)

    lines = defaultdict(list)
    for (*_, label), rates in cohorts.items():
        if len(rates) < 9:
            continue
        for ticker, rate in rates.items():
            peers = [value for name, value in rates.items() if name != ticker]
            current = round(rate, 1)
            middle = round(median(peers), 1)
            relation = "bằng" if current == middle else "cao hơn" if current > middle else "thấp hơn"
            lines[ticker].append(
                f"<p>{label} thay đổi bình quân {valuation._vn(current, 1)}% mỗi năm "
                f"tính từ hai mốc 2022 và 2025, {relation} mức giữa của nhóm là "
                f"{valuation._vn(middle, 1)}% (tính trên {len(peers)} công ty khác).</p>"
            )
    return lines


def _render(ticker, group, members, middles, growth):
    cap, own = members[ticker]
    if not own:
        return ""
    others = {name: data for name, data in members.items() if name != ticker}
    matches = {}
    for name, (_, values) in others.items():
        comparable = {key: value for key, (signature, value) in values.items()
                      if key in own and signature == own[key][0]}
        if comparable:
            matches[name] = comparable
    if len(matches) < 4:
        return ""
    lines = []
    for key, label, digits, factor, unit in METRICS:
        numbers = [data[key] for data in matches.values() if key in data]
        if len(numbers) < 8:
            continue
        midpoint = median(numbers)
        middles[key] = midpoint
        middle = valuation._vn(midpoint * factor, digits) + unit
        current = valuation._vn(own[key][1] * factor, digits) + unit
        relation = "bằng" if current == middle else "cao hơn" if own[key][1] > midpoint else "thấp hơn"
        lines.append(f"<p>{label} {current}, {relation} mức giữa của nhóm là {middle} (tính trên {len(numbers)} công ty có số so sánh được).</p>")
    lines.extend(growth.get(ticker, ()))
    if lines:
        lines.append("<p>Mức giữa: một nửa số công ty kia cao hơn, một nửa thấp hơn.</p>")
    nearest = sorted(matches, key=lambda name: (abs(others[name][0] - cap), name))[:5]
    shown = [item for item in METRICS if any(item[0] in matches[name] for name in nearest)]
    rows = []
    for name in nearest:
        link = f'<a href="investment-workspace.html?ticker={name}&amp;view=dossier">{name}</a>'
        cells = [link]
        for key, _, digits, factor, unit in shown:
            value = matches[name].get(key)
            cells.append(valuation._vn(value * factor, digits) + unit if value else "—")
        rows.append("<tr>" + "".join(f"<td>{cell}</td>" for cell in cells) + "</tr>")
    return (
        '<section data-peer-card style="overflow-wrap:anywhere;min-width:0;margin:0 0 16px;'
        'padding:14px 16px;border:1px solid rgba(148,163,184,.45);border-radius:12px">'
        f'<h3 style="font-size:1.05rem;margin:0 0 8px">So với nhóm {escape(group)} ({len(members)} công ty)</h3>'
        + "".join(lines)
        + '<table style="width:100%;table-layout:fixed;font-size:.85rem;white-space:normal;overflow-wrap:anywhere">'
        '<caption style="caption-side:top;text-align:left">Công ty cùng nhóm có vốn hóa gần nhất</caption>'
        '<thead style="text-align:left"><tr><th>Mã</th>' + "".join(f"<th>{item[1]}</th>" for item in shown) + '</tr></thead><tbody>'
        + "".join(rows) + "</tbody></table></section>"
    )


def _groups(root, rows, profiles, revenue):
    payload = _read_json(Path(root) / "config" / CONFIG)
    if payload["contract_version"] != "reviewed_peer_groups/v1":
        raise ValueError("Invalid peer contract")
    entities = {row["ticker"]: row["entity_class"] for row in rows}
    if len(entities) != len(rows):
        raise ValueError("Duplicate company")
    items = payload["items"]
    return reviewed_groups(items, profiles, revenue, entities), {item["group"] for item in items}


def _policy_lines(path, names, day):
    data = _read_json(path)
    if (set(data) != {"contract_version", "policy", "items"}
            or data["contract_version"] != "reviewed_policy_changes/v1"
            or data["policy"] != "Private display only." or not isinstance(data["items"], list)):
        raise ValueError("Invalid policy contract")
    lines = defaultdict(list)
    seen = set()
    for item in data["items"]:
        if set(item) != {"effective_date", "groups", "text", "source_url", "source_sha256", "checked_on"}:
            raise ValueError("Invalid policy fields")
        start = iso_date(item["effective_date"])
        iso_date(item["checked_on"])
        groups = item["groups"]
        text = item["text"]
        url = item["source_url"]
        if (not isinstance(groups, list) or not groups or not set(groups) <= names
                or not isinstance(text, str) or not text.strip() or "?" in text or "�" in text
                or not https_url(url) or not re.fullmatch(r"[0-9a-f]{64}", item["source_sha256"])):
            raise ValueError("Invalid policy change")
        for group in groups:
            key = (group, start, text)
            if key in seen:
                raise ValueError("Duplicate policy change")
            seen.add(key)
            if -60 <= (day - start).days <= 120:
                lines[group].append((start, f'<p>{escape(text)} <a href="{escape(url)}" '
                                            'target="_blank" rel="noopener noreferrer">Nguồn</a></p>'))
    return lines


def policy_blocks(index, session, root, profiles, revenue):
    """Private display by reviewed business, independent of peer comparison eligibility."""
    try:
        day = iso_date(session)
        groups, names = _groups(root, index["rows"], profiles, revenue)
        lines = _policy_lines(Path(root) / "config" / POLICY_CONFIG, names, day)
        return {
            ticker: ('<section data-policy-card style="overflow-wrap:anywhere;margin:0 0 16px;'
                     'padding:14px 16px;border:1px solid rgba(148,163,184,.45);border-radius:12px">'
                     f'<h3 style="font-size:1.05rem;margin:0 0 8px">Thuế và quy định mới · {escape(group)}</h3>'
                     + "".join(line for _, line in sorted(lines[group])) + "</section>")
            for ticker, group in groups.items() if group in lines
        }
    except (OSError, ValueError, KeyError, TypeError, AttributeError, OverflowError, RecursionError):
        return {}


def build(index, session, root, profiles, revenue, comparisons=None):
    try:
        if index.get("session") != session or index.get("status") != "AVAILABLE":
            return {}
        day = date.fromisoformat(session)
        rows = index["rows"]
        groups, _ = _groups(root, rows, profiles, revenue)
        growth = _growth_lines(groups, load_for_session(root, session))
        cohorts = defaultdict(dict)
        for row in rows:
            ticker = row["ticker"]
            cap = valuation._number(row.get("market_cap_vnd"))
            if ticker in groups and (row.get("industry") or "").strip() and cap and cap > 0:
                cohorts[groups[ticker]][ticker] = (cap, _values(row, day))
        blocks = {}
        details = {ticker: (group, {}) for ticker, group in groups.items()}
        for group, members in cohorts.items():
            for ticker in members:
                block = _render(ticker, group, members, details[ticker][1], growth)
                if block:
                    blocks[ticker] = block
        if comparisons is not None:
            comparisons.update(details)
        return blocks
    except (OSError, ValueError, KeyError, TypeError, AttributeError, ArithmeticError, RecursionError):
        return {}
