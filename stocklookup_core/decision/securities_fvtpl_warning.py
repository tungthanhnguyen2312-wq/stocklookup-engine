"""Private dossier warning when a securities company's 4-quarter profit is dominated by FVTPL revaluation.

Display only on the LOCAL private dossier. Reads pinned Algolab quarterly income statements
(form SECURITIES) and separates unrealised FVTPL revaluation (700041 minus 700048) from
realised gains, dividends/interest and transaction costs. Never feeds Git data, PUBLIC output,
AI handoff, screens, scores or valuation.
"""
from __future__ import annotations

import json
import math
import re
import unicodedata
from html import escape
from pathlib import Path

from stocklookup_core.decision import profit_mix_hint as hint
from stocklookup_core.financial import algolab_owner_snapshot as algo
from stocklookup_core.valuation.provider_research_valuation import observed_by_cutoff

# Analyst threshold, not a rule: warns when 4-quarter net unrealised FVTPL revaluation
# exceeds this share of pre-tax profit (or of a pre-tax loss when FVTPL revaluation is negative).
FVTPL_REVAL_TO_PBT_THRESHOLD = 0.40

REVAL_GAIN_CODE = 700041
REVAL_LOSS_CODE = 700048
PBT_CODE = 23800
LABEL_GUARDS = {
    REVAL_GAIN_CODE: ("tăng", "đánh giá lại"),
    REVAL_LOSS_CODE: ("giảm", "đánh giá lại"),
    PBT_CODE: ("trước thuế",),
}
ERRORS = (OSError, ValueError, TypeError, KeyError, AttributeError, OverflowError, RecursionError)


def _norm_label(text):
    return unicodedata.normalize("NFC", " ".join(str(text or "").casefold().split()))


def _label_matches(code, label):
    norm = _norm_label(label)
    return all(token in norm for token in LABEL_GUARDS[code])


def _finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def _quarter_vi(index):
    year, quarter = divmod(index, 4)
    return f"Q{quarter + 1}/{year}"


def _quarter_iso(index):
    year, quarter = divmod(index, 4)
    return f"{year:04d}-Q{quarter + 1}"


def _pct_vi(fraction):
    return f"{fraction * 100:,.1f}%".translate(str.maketrans(",.", ".,"))


def evaluate(data, window=None, *, entity=None):
    """Evaluate 4 consecutive standalone quarters of a SECURITIES income statement.

    Returns a warning dict when triggered, or None when below threshold, inapplicable,
    incomplete, or malformed (missing data yields no warning and no false reassurance).
    """
    try:
        if entity is not None and str(entity).strip().lower() != "securities":
            return None
        if not isinstance(data, dict) or data.get("form") != "SECURITIES":
            return None
        periods = data.get("periods")
        if not isinstance(periods, list) or not periods or len(periods) > 20:
            return None
        indices = [algo.quarter_index(p) for p in periods]
        if len(indices) != len(set(indices)):
            return None
        lines = data.get("lines")
        if not isinstance(lines, dict) or lines.get("columns") != ["code", "name", "level", "parent", *periods]:
            return None
        rows = lines.get("rows")
        if not isinstance(rows, list):
            return None
        end = max(indices) if window is None else algo.quarter_index(window)
        quarters = [end - 3, end - 2, end - 1, end]
        if any(q not in indices for q in quarters):
            return None

        series = {}
        for line in rows:
            if not isinstance(line, list) or len(line) != 4 + len(indices):
                return None
            code = int(line[0])
            if code not in LABEL_GUARDS:
                continue
            if code in series or not _label_matches(code, line[1]):
                return None
            series[code] = {idx: val for idx, val in zip(indices, line[4:]) if _finite(val)}

        if any(code not in series or any(q not in series[code] for q in quarters) for code in LABEL_GUARDS):
            return None

        reval_gain = sum(series[REVAL_GAIN_CODE][q] for q in quarters)
        reval_loss = sum(series[REVAL_LOSS_CODE][q] for q in quarters)
        net_reval = reval_gain - reval_loss
        pbt = sum(series[PBT_CODE][q] for q in quarters)
        if not (math.isfinite(net_reval) and math.isfinite(pbt)):
            return None

        period_vi = f"{_quarter_vi(quarters[0])}–{_quarter_vi(quarters[-1])}"
        base = {
            "period_start_quarter": _quarter_iso(quarters[0]),
            "period_end_quarter": _quarter_iso(quarters[-1]),
            "period_vi": period_vi,
            "pbt_4q": pbt,
            "reval_gain_4q": reval_gain,
            "reval_loss_4q": reval_loss,
            "net_reval_4q": net_reval,
            "source": "Algolab",
        }

        if pbt > 0:
            ratio = net_reval / pbt
            if not math.isfinite(ratio) or abs(ratio) <= FVTPL_REVAL_TO_PBT_THRESHOLD:
                return None
            direction = "Lãi" if net_reval > 0 else "Lỗ"
            text = (f"{direction} chưa thực hiện do đánh giá lại danh mục tự doanh (FVTPL) bằng {_pct_vi(abs(ratio))} "
                    f"lợi nhuận trước thuế 4 quý ({period_vi}; nguồn: Algolab).")
            return {**base, "ratio": ratio, "trigger": "POSITIVE_PBT_OVER_THRESHOLD", "text": text}

        if net_reval >= 0:
            return None
        if pbt == 0:
            text = (f"Lỗ chưa thực hiện do đánh giá lại danh mục tự doanh (FVTPL) xóa hết 100% lãi trước thuế còn lại 4 quý "
                    f"({period_vi}; nguồn: Algolab).")
            return {**base, "ratio": None, "trigger": "ZERO_PBT_EXPLAINED_BY_FVTPL_LOSS", "text": text}

        loss_share = abs(net_reval) / abs(pbt)
        if not math.isfinite(loss_share) or loss_share <= FVTPL_REVAL_TO_PBT_THRESHOLD:
            return None
        text = (f"Lỗ chưa thực hiện do đánh giá lại danh mục tự doanh (FVTPL) bằng {_pct_vi(loss_share)} "
                f"lỗ trước thuế 4 quý ({period_vi}; nguồn: Algolab).")
        return {**base, "ratio": loss_share, "trigger": "NEGATIVE_PBT_EXPLAINED_BY_FVTPL_LOSS", "text": text}
    except ERRORS:
        return None


def _snapshot_securities_entries(retained_root, repo_root, *, pin=None):
    _, resolved = algo.load(retained_root, repo_root=repo_root, pin=pin)
    if resolved is None:
        return {}
    identity = resolved["snapshot_identity"]
    raw = algo.bounded(Path(retained_root) / algo.STORE / "snapshots" / identity / "manifest.json", 16 * 1024 * 1024)
    if algo.sha(raw) != identity:
        return {}
    return {
        e["ticker"]: e
        for e in json.loads(raw)["inputs"]
        if e.get("statement") == "income" and e.get("form") == "SECURITIES"
    }


def collect(local_valuation, *, retained_root, repo_root):
    """Collect {ticker: warning_dict} for securities rows in a private local valuation payload."""
    if retained_root is None or not isinstance(local_valuation, dict):
        return {}
    try:
        source = local_valuation.get("source") or {}
        cutoff = source.get("algolab_knowledge_cutoff") or source.get("requested_at")
        pin = source.get("algolab_owner_snapshot") if isinstance(source.get("algolab_owner_snapshot"), dict) else None
        entries = _snapshot_securities_entries(retained_root, Path(repo_root), pin=pin)
    except ERRORS:
        return {}

    found = {}
    for row in local_valuation.get("rows") or ():
        try:
            if row.get("entity_class") != "securities":
                continue
            ticker = row.get("ticker")
            entry = entries.get(ticker)
            if not entry:
                continue
            if cutoff and not observed_by_cutoff({"knowledge_available_at": entry["fetched_utc"]}, cutoff):
                continue
            data = hint._income(retained_root, ticker, entry)
            metrics = row.get("metrics") or {}
            window = next(
                (
                    metrics[k]["reporting_period"]
                    for k in ("pe_ttm", "eps_ttm", "roe_ttm", "roa_ttm")
                    if (metrics.get(k) or {}).get("value") is not None
                    and re.fullmatch(r"\d{4}-Q[1-4]", str(metrics[k].get("reporting_period")))
                ),
                None,
            )
            warning = evaluate(data, window, entity=row.get("entity_class"))
            if warning is not None:
                found[ticker] = warning
        except ERRORS:
            continue
    return found


def render_block(warning):
    """Render one private dossier warning card; returns empty string when missing/not triggered."""
    if not warning or not warning.get("text"):
        return ""
    return (
        '<section data-securities-fvtpl-warning style="overflow-wrap:anywhere;min-width:0;'
        'margin:0 0 16px;padding:14px 16px;border:1px solid rgba(251,191,36,.6);border-radius:12px">'
        '<h3 style="font-size:1.05rem;margin:0 0 8px">Lợi nhuận chịu ảnh hưởng lớn từ danh mục tự doanh</h3>'
        f'<p style="margin:0">{escape(warning["text"])}</p></section>'
    )
