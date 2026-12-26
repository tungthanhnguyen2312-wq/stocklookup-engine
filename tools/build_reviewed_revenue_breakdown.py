"""Build config/reviewed_revenue_breakdown_v1.json from one or more segments.csv files.

Filing metadata (URL, SHA-256, published date, fiscal year end) comes from
config/reviewed_company_debt_v1.json and config/reviewed_ttm_profit_v1.json.
Revenue totals are cross-checked against config/reviewed_revenue_v1.json when present.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from stocklookup_core.decision import (  # noqa: E402
    reviewed_company_debt,
    reviewed_revenue,
    reviewed_revenue_breakdown as breakdown,
    reviewed_ttm_profit,
)
from stocklookup_core.decision.reviewed_one_off_earnings import https_url, iso_date  # noqa: E402

REQUIRED_COLUMNS = (
    "ticker",
    "kind",
    "name_vi",
    "ytd_vnd",
    "prior_ytd_vnd",
    "page",
    "status",
    "note",
)
_INT_RE = re.compile(r"-?\d+")


def _parse_int(raw: str, *, allow_blank: bool = False) -> int | None:
    text = (raw or "").strip()
    if not text:
        if allow_blank:
            return None
        raise ValueError("blank integer")
    if not _INT_RE.fullmatch(text):
        raise ValueError(f"not an integer: {text!r}")
    return int(text)


def _load_metadata(config_dir: Path):
    debts: dict[str, dict] = {}
    debt_path = config_dir / reviewed_company_debt.CONFIG
    if debt_path.exists():
        for row in reviewed_company_debt.load(debt_path):
            prev = debts.get(row["ticker"])
            if prev is None or row["as_of_date"] > prev["as_of_date"]:
                debts[row["ticker"]] = row

    profits: dict[str, dict] = {}
    profit_period_end: str | None = None
    profit_path = config_dir / reviewed_ttm_profit.CONFIG
    if profit_path.exists():
        profit_data = reviewed_ttm_profit.load(profit_path)
        profit_period_end = profit_data["period_end"]
        profits = {row["ticker"]: row for row in profit_data["items"]}

    revenue_data: dict | None = None
    revenue_path = config_dir / reviewed_revenue.CONFIG
    if revenue_path.exists():
        revenue_data = reviewed_revenue.load(revenue_path)

    return debts, profits, profit_period_end, revenue_data


def _filing_metadata(ticker: str, debts: dict, profits: dict, profit_period_end: str | None) -> dict:
    debt = debts.get(ticker)
    profit = profits.get(ticker)
    if debt is None and profit is None:
        raise ValueError("missing filing metadata in reviewed_company_debt_v1.json and reviewed_ttm_profit_v1.json")

    if debt is not None:
        period_end = debt["as_of_date"]
        source_url = debt["source_url"]
        source_sha256 = debt["source_sha256"].lower()
        available_from = debt["published_date"]
    else:
        period_end = profit_period_end
        source_url = profit["ytd_url"]
        source_sha256 = profit["ytd_sha256"].lower()
        available_from = profit["published_date"]

    end_month = iso_date(period_end).month
    if profit is not None and "fiscal_year_end" in profit:
        fye_month = int(profit["fiscal_year_end"][:2])
        months = (end_month - fye_month) % 12 or 12
    elif debt is not None and "flow_months" in debt:
        months = debt["flow_months"]
    else:
        months = (end_month - 12) % 12 or 12

    if months not in breakdown.VALID_MONTHS:
        raise ValueError(f"unsupported fiscal months {months}; expected 3, 6, 9 or 12")
    if not https_url(source_url):
        raise ValueError("filing metadata source_url is not https")
    if not re.fullmatch(r"[0-9a-f]{64}", source_sha256):
        raise ValueError("filing metadata source_sha256 is invalid")
    if iso_date(period_end) > iso_date(available_from):
        raise ValueError("filing metadata published_date precedes period_end")

    return {
        "period_end": period_end,
        "months": months,
        "available_from": available_from,
        "source_url": source_url,
        "source_sha256": source_sha256,
    }


def _build_ticker_item(
    ticker: str,
    rows: list[dict[str, str]],
    debts: dict,
    profits: dict,
    profit_period_end: str | None,
    revenue_data: dict | None,
) -> dict:
    if not re.fullmatch(r"[A-Z0-9]+", ticker):
        raise ValueError(f"invalid ticker {ticker!r}")

    statuses = sorted({(r.get("status") or "").strip() or "<blank>" for r in rows})
    if statuses == ["OK"]:
        quarter_only = False
    elif statuses == ["QUARTER_ONLY"]:
        quarter_only = True
    elif set(statuses) == {"OK", "QUARTER_ONLY"}:
        raise ValueError("mixed status: OK, QUARTER_ONLY")
    else:
        raise ValueError(f"unsupported status: {', '.join(statuses)}")

    total_rows = [r for r in rows if (r.get("kind") or "").strip() == "TOTAL"]
    line_rows = [r for r in rows if (r.get("kind") or "").strip() != "TOTAL"]
    if len(total_rows) != 1:
        raise ValueError("missing TOTAL row" if not total_rows else "multiple TOTAL rows")

    kinds = sorted({(r.get("kind") or "").strip() for r in line_rows})
    if not kinds:
        raise ValueError("no breakdown lines")
    invalid_kinds = [k for k in kinds if k not in breakdown.BASES]
    if invalid_kinds:
        raise ValueError(f"invalid kind: {', '.join(invalid_kinds)}")
    if len(kinds) != 1:
        raise ValueError(f"mixed basis kinds: {', '.join(kinds)}")
    basis = kinds[0]

    if not 2 <= len(line_rows) <= 6:
        raise ValueError(f"line count {len(line_rows)} outside 2..6")

    for r in rows:
        page_val = _parse_int(r.get("page") or "")
        if page_val is None or page_val <= 0:
            raise ValueError(f"invalid page {(r.get('page') or '').strip()!r}")
    page = _parse_int(total_rows[0].get("page") or "")

    total_vnd = _parse_int(total_rows[0].get("ytd_vnd") or "")
    prior_total_vnd = _parse_int(total_rows[0].get("prior_ytd_vnd") or "", allow_blank=True)
    if total_vnd is None or total_vnd <= 0:
        raise ValueError("TOTAL ytd_vnd must be positive")
    if prior_total_vnd is not None and prior_total_vnd < 0:
        raise ValueError("TOTAL prior_ytd_vnd must be non-negative")

    lines = []
    seen_names: set[str] = set()
    for r in line_rows:
        name = (r.get("name_vi") or "").strip()
        if not name:
            raise ValueError("blank line name_vi")
        key = name.casefold()
        if key in seen_names:
            raise ValueError(f"duplicate line name: {name}")
        seen_names.add(key)

        vnd = _parse_int(r.get("ytd_vnd") or "")
        prior_vnd = _parse_int(r.get("prior_ytd_vnd") or "", allow_blank=True)
        if prior_total_vnd is None and prior_vnd is not None:
            raise ValueError("line prior_ytd_vnd present without TOTAL prior_ytd_vnd")
        if prior_total_vnd is not None and prior_vnd is None:
            raise ValueError("missing prior_ytd_vnd on line")
        if (vnd < 0 or (prior_vnd is not None and prior_vnd < 0)) and not breakdown.is_explained_negative(name):
            raise ValueError(f"unexplained negative line: {name}")
        lines.append({"name": name, "vnd": vnd, "prior_vnd": prior_vnd})

    cur_sum = sum(line["vnd"] for line in lines)
    if cur_sum != total_vnd:
        raise ValueError(f"line sum {cur_sum} != TOTAL {total_vnd}")
    if prior_total_vnd is not None:
        prior_sum = sum(line["prior_vnd"] for line in lines)
        if prior_sum != prior_total_vnd:
            raise ValueError(f"prior line sum {prior_sum} != prior TOTAL {prior_total_vnd}")

    max_vnd = max(line["vnd"] for line in lines)
    for line in lines:
        if line["vnd"] == max_vnd and breakdown.is_other(line["name"]) and line["vnd"] * 2 > total_vnd:
            pct = line["vnd"] / total_vnd * 100
            raise ValueError(
                f"largest line {line['name']!r} is other at {pct:.1f}% (> 50%)"
            )

    meta = _filing_metadata(ticker, debts, profits, profit_period_end)

    if (revenue_data is not None
            and revenue_data.get("period_end") == meta["period_end"]
            and ticker in revenue_data["items"]):
        rev_item = revenue_data["items"][ticker]
        if meta["months"] == 12:
            ref_rev = rev_item[0]
            ref_label = "reviewed full-year net revenue"
        else:
            ref_rev = rev_item[1]
            ref_label = "reviewed YTD net revenue"
        if ref_rev <= 0:
            raise ValueError(f"{ref_label} is 0")
        if quarter_only:
            if total_vnd * 100 > ref_rev * 112:
                pct = total_vnd / ref_rev * 100
                raise ValueError(
                    f"TOTAL {total_vnd} is {pct:.2f}% of {ref_label} {ref_rev} (quarter-only must be <= 112%)"
                )
        else:
            if total_vnd < ref_rev or total_vnd * 100 > ref_rev * 112:
                pct = total_vnd / ref_rev * 100
                raise ValueError(
                    f"TOTAL {total_vnd} is {pct:.2f}% of {ref_label} {ref_rev} (must be 100%..112%)"
                )

    item = {
        "ticker": ticker,
        "period_end": meta["period_end"],
        "months": meta["months"],
        "quarter_only": quarter_only,
        "available_from": meta["available_from"],
        "source_url": meta["source_url"],
        "source_sha256": meta["source_sha256"],
        "page": page,
        "basis": basis,
        "total_vnd": total_vnd,
        "prior_total_vnd": prior_total_vnd,
        "lines": lines,
    }
    return breakdown.validate_item(item)


def build_config(
    csv_paths: list[Path] | tuple[Path, ...],
    *,
    config_dir: Path | None = None,
) -> tuple[dict, list[tuple[str, str]]]:
    cfg_dir = Path(config_dir) if config_dir is not None else REPO_ROOT / "config"
    debts, profits, profit_period_end, revenue_data = _load_metadata(cfg_dir)

    rows_by_ticker: dict[str, list[dict[str, str]]] = {}
    files_by_ticker: dict[str, set[str]] = {}
    for raw_path in csv_paths:
        path = Path(raw_path)
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            fields = set(reader.fieldnames or ())
            missing = [col for col in REQUIRED_COLUMNS if col not in fields]
            if missing:
                raise ValueError(f"{path}: missing required columns: {', '.join(missing)}")
            for row in reader:
                if all(not (val or "").strip() for val in row.values()):
                    continue
                ticker = (row.get("ticker") or "").strip()
                rows_by_ticker.setdefault(ticker, []).append(row)
                files_by_ticker.setdefault(ticker, set()).add(str(path))

    accepted: list[dict] = []
    refused: list[tuple[str, str]] = []
    for ticker in sorted(rows_by_ticker):
        if len(files_by_ticker[ticker]) > 1:
            refused.append((ticker, "duplicate ticker across input files"))
            continue
        try:
            item = _build_ticker_item(
                ticker,
                rows_by_ticker[ticker],
                debts,
                profits,
                profit_period_end,
                revenue_data,
            )
        except ValueError as exc:
            refused.append((ticker, str(exc)))
            continue
        accepted.append(item)

    payload = {
        "contract_version": breakdown.CONTRACT_VERSION,
        "policy": breakdown.POLICY,
        "items": accepted,
    }
    breakdown.validate_payload(payload)
    return payload, refused


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Build reviewed_revenue_breakdown_v1.json from one or more segments.csv files."
    )
    parser.add_argument("csv_files", nargs="+", type=Path, help="Input segments.csv file(s)")
    parser.add_argument(
        "--config-dir",
        type=Path,
        default=REPO_ROOT / "config",
        help="Directory holding reviewed_company_debt_v1.json, reviewed_ttm_profit_v1.json, reviewed_revenue_v1.json",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=None,
        help="Output JSON path (defaults to <config-dir>/reviewed_revenue_breakdown_v1.json)",
    )
    args = parser.parse_args(argv)
    output_path = args.output if args.output is not None else args.config_dir / breakdown.CONFIG

    payload, refused = build_config(args.csv_files, config_dir=args.config_dir)
    for ticker, reason in refused:
        print(f"REFUSED {ticker}: {reason}")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
