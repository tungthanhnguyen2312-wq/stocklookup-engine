"""Private informational hints from pinned Algolab income statements."""
import calendar
import json
import math
import re
from pathlib import Path
from statistics import median

from stocklookup_core.financial import algolab_owner_snapshot as algo
from stocklookup_core.valuation.provider_research_valuation import observed_by_cutoff

FINANCE = {"bank", "finance_company", "securities", "insurance"}
LABELS = {"OTHER": "Lợi nhuận khác", "FINANCIAL": "Doanh thu hoạt động tài chính"}


def result(status, reason=None, flags=None):
    return dict(status=status, reason=reason, flags=flags or [])


def evaluate(data, window, reviewed=(), entity=None):
    try:
        if entity in FINANCE or data["form"] != "NON_FINANCE":
            return result("NOT_APPLICABLE")
        end = algo.quarter_index(window)
        periods = data["periods"]
        indices = [algo.quarter_index(p) for p in periods]
        if len(indices) != len(set(indices)) or len(indices) > 20:
            raise ValueError("Invalid periods")
        if data["lines"]["columns"] != ["code", "name", "level", "parent", *periods]:
            raise ValueError("Invalid columns")
        series = {}
        for line in data["lines"]["rows"]:
            if len(line) != 4 + len(indices):
                raise ValueError("Invalid line")
            kind = "pbt" if int(line[0]) in algo.MAPPINGS["NON_FINANCE"]["income"]["profit_before_tax"] else next(
                (k for k, label in LABELS.items() if line[1].strip().casefold() == label.casefold()), None)
            if kind is None:
                continue
            if kind in series:
                raise ValueError("Duplicate line")
            series[kind] = {i: v for i, v in zip(indices, line[4:])
                            if type(v) in (int, float) and math.isfinite(v)}
        quarters = range(end - 3, end + 1)
        pbt = series.get("pbt", {})
        if any(i not in pbt for i in quarters):
            return result("NOT_EVALUATED", "MISSING_PBT_QUARTERS")
        total = sum(pbt[i] for i in quarters)
        if not math.isfinite(total):
            raise ValueError("Invalid PBT")
        if total <= 0:
            return result("NOT_EVALUATED", "NON_POSITIVE_PBT_TTM")
        financial = series.get("FINANCIAL", {})
        history = [financial[i] for i in range(end - 15, end - 3) if i in financial]
        baseline = median(history) if len(history) >= 8 else None
        reasons, flags = [], []
        for kind, threshold in (("OTHER", .10), ("FINANCIAL", .15)):
            values = series.get(kind, {})
            if any(i not in values for i in quarters):
                reasons.append("MISSING_" + kind)
            if kind == "FINANCIAL" and baseline is None:
                reasons.append("SHORT_FINANCIAL_HISTORY")
                continue
            for i in quarters:
                if i not in values:
                    continue
                amount = values[i]
                base = baseline if kind == "FINANCIAL" else 0
                ratio = (amount - base if kind == "FINANCIAL" else abs(amount)) / total
                if not math.isfinite(ratio):
                    raise ValueError("Invalid ratio")
                if ratio < threshold:
                    continue
                year, q = divmod(i, 4)
                month = (q + 1) * 3
                start = f"{year:04d}-{month-2:02d}-01"
                finish = f"{year:04d}-{month:02d}-{calendar.monthrange(year, month)[1]:02d}"
                read = any(g["period_start"] <= start and g["period_end"] >= finish for g in reviewed)
                flags.append(dict(quarter=f"{year}-Q{q+1}", kind=kind, printed_amount=amount,
                                  ratio=ratio, baseline=base, filing_read=read))
        return result("NOT_EVALUATED" if reasons else "APPLIED", ",".join(reasons) or None, flags)
    except Exception as exc:
        return result("NOT_APPLIED", type(exc).__name__)


def _snapshot_entries(root, repo_root):
    # The loader validates rights and the active snapshot. The extra printed lines are absent
    # from its normalized rows, so each original is verified against the pinned input.
    _, pin = algo.load(root, repo_root=repo_root)
    if pin is None:
        raise ValueError("SNAPSHOT_UNAVAILABLE")
    identity = pin["snapshot_identity"]
    raw = algo.bounded(Path(root) / algo.STORE / "snapshots" / identity / "manifest.json", 16 * 1024 * 1024)
    if algo.sha(raw) != identity:
        raise ValueError("SNAPSHOT_MISMATCH")
    return {e["ticker"]: e for e in json.loads(raw)["inputs"] if e["statement"] == "income"}


def _income(root, ticker, entry):
    if not re.fullmatch(r"[A-Z0-9]{1,12}", ticker):
        raise ValueError("INVALID_TICKER")
    raw = algo.bounded(Path(root) / algo.STORE / "raw" / ticker / "income_quarter.json", 2 * 1024 * 1024)
    if len(raw) != entry["bytes"] or algo.sha(raw) != entry["sha256"]:
        raise ValueError("INCOME_SNAPSHOT_MISMATCH")
    body = json.loads(raw)
    data = body["data"]
    if (body["status"] != "ok" or data["symbol"] != ticker or data["statement"] != "income"
            or data["period"] != "quarter" or data["form"] != entry["form"]):
        raise ValueError("INCOME_RESPONSE_MISMATCH")
    return data


def apply(payload, *, retained_root, repo_root):
    """Independent of which provider supplied the P/E: the hint only reads the income statement."""
    source = payload.get("source") or {}
    cutoff = source.get("algolab_knowledge_cutoff") or source.get("requested_at")
    entries = _snapshot_entries(retained_root, repo_root)
    counts = {}
    for row in payload.get("rows") or ():
        try:
            entry = entries.get(row.get("ticker"))
            if row.get("entity_class") in FINANCE:
                hint = result("NOT_APPLICABLE")
            elif not entry:
                hint = result("NOT_EVALUATED", "NO_INCOME_STATEMENT")
            elif not observed_by_cutoff({"knowledge_available_at": entry["fetched_utc"]}, cutoff):
                hint = result("NOT_EVALUATED", "NO_INCOME_AT_CUTOFF")
            else:
                data = _income(retained_root, row["ticker"], entry)
                metrics = row.get("metrics") or {}
                window = next((metrics[k]["reporting_period"] for k in ("pe_ttm", "eps_ttm", "roe_ttm", "roa_ttm")
                               if (metrics.get(k) or {}).get("value") is not None
                               and re.fullmatch(r"\d{4}-Q[1-4]", str(metrics[k].get("reporting_period")))),
                              max(data["periods"]))
                reviewed = (row.get("earnings_quality") or {}).get("reviewed_one_off_items") or ()
                hint = {**evaluate(data, window, reviewed, row.get("entity_class")), "ttm_window": window}
        except Exception as exc:
            hint = result("NOT_APPLIED", type(exc).__name__)
        row["profit_mix_hint"] = hint
        counts[hint["status"]] = counts.get(hint["status"], 0) + 1
    payload["profit_mix_hint"] = {
        "status": "APPLIED", "counts": counts,
        "flagged_tickers": sum(bool(r["profit_mix_hint"]["flags"]) for r in payload.get("rows") or ())}
    return payload


def flag_label(flag):
    if flag["kind"] == "FINANCIAL":
        return "doanh thu tài chính cao hơn mức thường lệ, phần vượt"
    return "lỗ khác" if flag["printed_amount"] < 0 else "lãi khác"


def hint_lines(hint):
    lines = []
    for flag in sorted(hint.get("flags", ()), key=lambda f: f["quarter"], reverse=True):
        year, q = flag["quarter"].split("-Q")
        ratio = (f"bằng {flag['ratio'] * 100:.0f}%" if flag["ratio"] <= 1
                 else f"gấp {flag['ratio']:.1f} lần".replace(".", ","))
        read = "Đã đọc báo cáo gốc." if flag["filing_read"] else "Chưa đọc báo cáo gốc."
        lines.append(f"Quý {q}/{year}: {flag_label(flag)} {ratio} lợi nhuận trước thuế 4 quý. {read}")
    return lines
