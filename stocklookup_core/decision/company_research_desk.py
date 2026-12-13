"""Private retrospective desk. Preserve engine cells, never evaluate policy."""
import json
import re
from collections import defaultdict

GROUPS = ("holdings", "candidates", "red_flag_review")
NOTES = "research_notes_vi"
PE = ("pe_roe", "pe_margin", "pe_eps")
PROPERTY = ("liquidity_12m", "inventory_years")


def _validate(groups, cards):
    if not isinstance(groups, dict) or set(groups) != {*GROUPS, NOTES}:
        raise ValueError("Expected holdings, candidates, red_flag_review and research_notes_vi")
    for key in GROUPS:
        items = groups[key]
        if not isinstance(items, list) or any(
            not isinstance(t, str) or not re.fullmatch("[A-Z0-9]+", t) or t not in cards
            for t in items
        ) or len(set(items)) != len(items):
            raise ValueError(f"Invalid, unknown or duplicate ticker in {key}")
    if set(groups["holdings"]) & set(groups["candidates"]):
        raise ValueError("Holdings and candidates overlap")
    notes = groups[NOTES]
    if not isinstance(notes, dict):
        raise ValueError(NOTES)
    selected = {t for k in GROUPS for t in groups[k]}
    for t, entries in notes.items():
        if t not in selected or not isinstance(entries, list) or not entries:
            raise ValueError(f"Invalid notes for {t}")
        for note in entries:
            if not isinstance(note, dict) or set(note) != {"text", "source"} or not all(
                isinstance(s, str) and s.strip() for s in note.values()
            ):
                raise ValueError(f"Expected note text and source for {t}")


def _limits(tree, path=""):
    if isinstance(tree, dict):
        if tree.get("status") in ("NON_COMPARABLE", "UNAVAILABLE"):
            yield path, tree["status"], tree.get("reason")
        for k, v in tree.items():
            yield from _limits(v, f"{path}.{k}".lstrip("."))
    elif isinstance(tree, list):
        for i, v in enumerate(tree):
            yield from _limits(v, f"{path}[{i}]")


def _row(card):
    years = card.get("years", {})
    fy = sorted(years)
    latest = years[fy[-1]] if fy else {}
    core = latest.get("core", {})
    summary = card.get("summary", {})
    val = card.get("valuation") or {}
    window = val.get("windows", {}).get("full", {})
    return dict(
        ticker=card["ticker"], years=fy, unit=card.get("unit"),
        parent_basis=card.get("parent_basis"), session=val.get("session"),
        cagr=summary.get("parent_pat_cagr_longest"), starts=card.get("start_years", {}),
        roe=core.get("average_parent_roe"), cfo_to_pat=summary.get("cfo_to_pat"),
        after_capex=core.get("cfo_after_reported_capex"),
        debt={y: years[y].get("core", {}).get("total_debt") for y in fy},
        parent_pb=val.get("books", {}).get("parent_pb"),
        window=window.get("years", []),
        pe={k: window.get("measures", {}).get(k) for k in PE},
        positions=val.get("positions", {}),
        investment_cycle=latest.get("metrics", {}).get("investment_cycle"),
        audit_flags=card.get("audit_flags"), sector=latest.get("sector", {}),
        reconciliation=card.get("reconciliation") or {},
    )


def build_research_desk(cards, conditions, groups):
    """Accept ticker-keyed decoded cards and one condition results document."""
    _validate(groups, cards)
    audit = conditions.get("audit_triggers", {})
    desk = {"schema": "company_research_desk/v1", NOTES: groups[NOTES],
            "red_flag_review": {}, "conditions": {}, "data_limits": {},
            "condition_sources": {k: conditions.get(k) for k in
                                  ("source_tier", "vintage", "sha256")},
            "audit_source": audit.get("source_tier")}
    rows = {}
    for t, card in sorted(cards.items()):
        if card.get("ticker") != t:
            raise ValueError(f"Ticker mismatch for {t}")
        row = rows[t] = _row(card)
        rec = row["reconciliation"]
        signals = {}
        if row["audit_flags"]:
            signals["audit_flags"] = row["audit_flags"]
        if rec.get("fiscal_year_flag"):
            signals["reconciliation.fiscal_year_flag"] = rec["fiscal_year_flag"]
        for key in PROPERTY:
            if key in row["sector"] and (t in groups["red_flag_review"] or
                                         row["sector"][key].get("value") is not None):
                signals[f"years.{row['years'][-1]}.sector.{key}"] = row["sector"][key]
        if signals or t in groups["red_flag_review"]:
            desk["red_flag_review"][t] = signals

        hits = []
        for kind, items in (
            ("Điều kiện", conditions.get("tickers", {}).get(t, {}).get("conditions", [])),
            ("Kiểm toán", audit.get("tickers", {}).get(t, [])),
        ):
            for item in items:
                if item.get("ticker", t) != t:
                    raise ValueError(f"Condition mismatch for {t}")
                if item["result"] == "MET" or item.get("transition") == "NO_LONGER_MET":
                    hits.append(dict(item, kind=kind))
        if hits:
            desk["conditions"][t] = hits
        tiers = [card.get("source_tier"), (card.get("audit_evidence") or {}).get("source_tier"),
                 (card.get("valuation") or {}).get("books", {}).get("consolidated_pb", {}).get("tier")]
        desk["data_limits"][t] = dict(
            vintage=card.get("vintage"), unit=row["unit"], tiers=tiers,
            reconciliation=rec, issues=[list(issue) for issue in sorted(_limits(card))])
    for group in GROUPS[:2]:
        desk[group] = [rows[t] for t in groups[group]]
    return desk


def _value(cell, unit=""):
    if not cell:
        return "—"
    v = cell.get("value")
    if isinstance(v, bool):
        s = "Đúng" if v else "Sai"
    elif isinstance(v, (int, float)):
        number = v * 100 if unit == "%" else v
        s = f"{number:,.2f}".translate(str.maketrans(",.", ".,"))
        if unit:
            s += " " + unit
    elif isinstance(v, list):
        s = ", ".join(map(str, v)) or "∅"
    else:
        s = "—" if v is None else str(v)
    meta = ", ".join(str(cell[k]) for k in ("status", "reason") if cell.get(k))
    return f"{s} ({meta})" if meta else s


def _range(years):
    if not years:
        return "—"
    if int(years[-1]) - int(years[0]) + 1 != len(years):
        return ", ".join(map(str, years))
    return str(years[0]) if len(years) == 1 else f"{years[0]}–{years[-1]}"


def _money(row):
    return "tỷ đồng" if row["unit"] == "VND billion, EPS VND" else "¹"


def _cells(row):
    years = row["years"]
    yield row["ticker"]
    yield f"{_range(years)} ({len(years)} FY) · {row['parent_basis'] or '—'}"
    cagr = row["cagr"] or {}
    starts = row["starts"]
    first = str(cagr.get("start", "—"))
    growth = []
    if cagr:
        flags = starts.get(first, {}).get("flags", [])
        growth.append(f"{first} → {_value(cagr, '%')} {' '.join(flags)}".strip())
    for y, start in sorted(starts.items()):
        if y != first:
            flags = " ".join(start.get("flags", []))
            growth.append(f"{y} → {_value(start.get('parent_pat'), '%')} {flags}".strip())
    yield "<br>".join(growth) or "—"
    yield _value(row["roe"], "%")
    ratio = row["cfo_to_pat"] or {}
    yield _value(ratio) + (" · " + _range(ratio["years"]) if ratio.get("years") else "")
    yield _value(row["after_capex"], _money(row))
    yield " → ".join(_value(row["debt"][y], _money(row)) for y in dict.fromkeys(years[:1]+years[-1:])) or "—"
    yield f"{row['session'] or '—'} · {_value(row['parent_pb'])}"
    yield "<br>".join([_range(row["window"])] + [
        f"{label} {_value(row['pe'][key])}" for key, label in zip(PE, ("ROE", "Biên", "EPS"))])
    cycle = [_value(row["investment_cycle"])] if row["investment_cycle"] else []
    for k, v in sorted(row["positions"].items()):
        position = dict(v, value=f"{v['value']}/{v['n']}") if v.get("n") and v.get("value") else v
        cycle.append(f"{k} {_value(position)}")
    yield "<br>".join(cycle) or "—"
    yield "—" if row["audit_flags"] is None else ", ".join(row["audit_flags"]) or "Không có cờ"
    yield str(row["reconciliation"].get("counts", {}).get("replaced", "—"))
    yield "<br>".join(f"{k} {_value(v, '%' if k in ('NII_TO_AVG_ASSETS', 'gross_loan_growth', 'ALLOWANCE_TO_GROSS_LOANS', 'funding_papers') else '')}"
                      for k, v in sorted(row["sector"].items()) if v.get("value") is not None) or "—"


def _operands(item, money):
    field = (item.get("metric_path") or "").split(".")[-1]
    unit = money if field in {"cfo", "cfo_after_reported_capex", "total_debt", "inventory",
                              "cip", "pure_wc_cash_impact", "unearned_revenue"} else ""
    if field in {"delta_gross_margin", "incremental_roic_3y", "ALLOWANCE_TO_GROSS_LOANS"}:
        unit = "%"
    return ", ".join(" ".join(filter(None, [str(op.get('fy') or ''), op.get('field'), _value(op, unit)]))
                     for op in item.get("operands", [])) or "—"


def render_markdown_vi(desk):
    lines = ["# Bàn nghiên cứu riêng", "", "Nghiên cứu hồi cứu · Không phải PIT. "
             "Chỉ tiêu năm dùng FY cuối, nợ vay từ FY đầu đến FY cuối. "
             "P/E dùng toàn cửa sổ. ¹ Xem đơn vị nguồn ở mục 5.", ""]
    header = ("Mã|FY · cơ sở vốn mẹ|CAGR LNST mẹ theo năm đầu|ROE mẹ|ΣCFO/ΣLNST|"
              "CFO sau capex|Nợ vay|Phiên · P/B mẹ|P/E chuẩn hóa|Chu kỳ · vị trí lịch sử|"
              "Kiểm toán|Số ô thay|Chỉ tiêu ngành")
    for group, title in zip(GROUPS, ("1. Danh mục hiện có", "2. Ứng viên nghiên cứu")):
        if desk[group]:
            lines.extend(["## " + title, "", "|" + header + "|", "|---" * 13 + "|"])
            for row in desk[group]:
                lines.append("|" + "|".join(s.replace("|", "\\|") for s in _cells(row)) + "|")
            lines.append("")
    if desk["red_flag_review"]:
        lines.extend(["## 3. Cờ và chỉ tiêu cần rà soát", "",
                      "Thanh khoản và số năm tồn kho là quan sát, chưa áp ngưỡng.", ""])
        for t, signals in sorted(desk["red_flag_review"].items()):
            for k, v in sorted(signals.items()):
                s = _value(v, "năm" if k.endswith("inventory_years") else "") if isinstance(v, dict) else (
                    ", ".join(v) if isinstance(v, list) else v)
                lines.append(f"- **{t}** · {k} = {s}")
            if not signals:
                lines.append(f"- **{t}** · red_flag_review = {t} (chưa có chỉ tiêu tương ứng)")
    if desk["conditions"]:
        src = desk["condition_sources"]
        lines.extend(["", "## 4. Điều kiện nghiên cứu đề xuất", "",
                      f"{src['source_tier'] or '—'} · {src['vintage'] or '—'} · {desk['audit_source'] or '—'}", ""])
        for t, items in sorted(desk["conditions"].items()):
            for item in items:
                money = _money(desk["data_limits"][t])
                test = item["test"]
                if isinstance(test, dict):
                    test = json.dumps(test, sort_keys=True, ensure_ascii=False)
                line = (f"- **{t}** · {item['kind']} · {item['role']} · {item['id']} · "
                        f"`{test} {item.get('metric_path') or ''}` = {item['result']} "
                        f"· {_operands(item, money)}")
                prev = item.get("previous")
                if prev:
                    line += f" · Trước {prev['result']} ({_operands(dict(item, **prev), money)})"
                lines.append(line + (" · " + item["transition"] if item.get("transition") else ""))
    if desk["data_limits"]:
        lines.extend(["", "## 5. Giới hạn dữ liệu", "", "Nguồn theo thứ tự thẻ / kiểm toán / P/B hợp nhất.", ""])
        for t, info in sorted(desk["data_limits"].items()):
            rec = info["reconciliation"]
            tiers = " / ".join(x or "—" for x in info["tiers"])
            counts = ", ".join(f"{k}={v}" for k, v in sorted(rec.get("counts", {}).items()))
            lines.append(f"- **{t}** · {tiers} · {info['vintage'] or '—'} · {info['unit'] or '—'} · Đối soát {counts or '—'}")
            for r in rec.get("replaced_cells", []):
                lines.append(f"  - {r['fy']} {r['field']} · {r['category']}")
            issues = defaultdict(set)
            for path, status, reason in info["issues"]:
                issues[status, reason].add(path.split(".")[-1])
            for (status, reason), fields in issues.items():
                lines.append(f"  - {status} · {reason or '—'} · {', '.join(sorted(fields))}")
    if desk[NOTES]:
        lines.extend(["", "## 6. Ghi chú nghiên cứu (định tính, không phải số liệu engine)", ""])
        for t, entries in sorted(desk[NOTES].items()):
            for note in entries:
                body = note["text"] + "\nNguồn: " + note["source"]
                fence = "`" * (3 + max(map(len, re.findall(r"`+", body)), default=0))
                lines.extend([f"**{t}**", "", fence, body, fence, ""])
    return "\n".join(lines).rstrip() + "\n"
