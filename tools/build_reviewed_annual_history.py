"""Build config/reviewed_annual_history_v1.json from one or more comma-separated CSV files."""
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

from stocklookup_core.decision import reviewed_annual_history as history  # noqa: E402

REQUIRED_COLUMNS = (
    "ticker",
    "checked_on",
    "fiscal_year",
    "period_end",
    "scope",
    "revenue_vnd",
    "gross_profit_vnd",
    "parent_profit_vnd",
    "operating_cash_flow_vnd",
    "equity_vnd",
    "minority_vnd",
    "borrowings_vnd",
    "restated",
    "source_url",
    "page",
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


def _parse_bool(raw: str) -> bool:
    text = (raw or "").strip().casefold()
    if text in ("true", "1", "yes"):
        return True
    if text in ("false", "0", "no"):
        return False
    raise ValueError(f"not a boolean: {(raw or '').strip()!r}")


def _dump_config(payload: dict) -> str:
    items = payload["items"]
    lines = [
        "{",
        f'  "contract_version": {json.dumps(payload["contract_version"], ensure_ascii=False)},',
        f'  "policy": {json.dumps(payload["policy"], ensure_ascii=False)},',
    ]
    if not items:
        lines.append('  "items": []')
    else:
        lines.append('  "items": [')
        for idx, item in enumerate(items):
            comma = "," if idx < len(items) - 1 else ""
            lines.append(f"    {json.dumps(item, ensure_ascii=False)}{comma}")
        lines.append("  ]")
    lines.append("}")
    return "\n".join(lines) + "\n"


def _build_ticker_item(ticker: str, rows: list[dict[str, str]]) -> dict:
    checked_dates = sorted({(r.get("checked_on") or "").strip() for r in rows})
    if len(checked_dates) != 1 or not checked_dates[0]:
        raise ValueError("missing or inconsistent checked_on")
    checked_on = checked_dates[0]

    parsed_years: list[dict] = []
    seen_years: set[int] = set()
    for row in rows:
        fy = _parse_int(row.get("fiscal_year") or "")
        if fy is None or fy in seen_years:
            raise ValueError(f"duplicate fiscal_year {fy}")
        seen_years.add(fy)
        year_entry = {
            "fiscal_year": fy,
            "period_end": (row.get("period_end") or "").strip(),
            "scope": (row.get("scope") or "").strip(),
            "revenue_vnd": _parse_int(row.get("revenue_vnd") or "", allow_blank=True),
            "gross_profit_vnd": _parse_int(row.get("gross_profit_vnd") or "", allow_blank=True),
            "parent_profit_vnd": _parse_int(row.get("parent_profit_vnd") or "", allow_blank=True),
            "operating_cash_flow_vnd": _parse_int(row.get("operating_cash_flow_vnd") or "", allow_blank=True),
            "equity_vnd": _parse_int(row.get("equity_vnd") or "", allow_blank=True),
            "minority_vnd": _parse_int(row.get("minority_vnd") or "", allow_blank=True),
            "borrowings_vnd": _parse_int(row.get("borrowings_vnd") or "", allow_blank=True),
            "restated": _parse_bool(row.get("restated") or ""),
            "source_url": (row.get("source_url") or "").strip(),
            "page": _parse_int(row.get("page") or ""),
        }
        parsed_years.append(year_entry)

    parsed_years.sort(key=lambda y: y["fiscal_year"])
    item = {
        "ticker": ticker,
        "checked_on": checked_on,
        "years": parsed_years,
    }
    return history.validate_item(item)


def build_config(
    csv_paths: list[Path] | tuple[Path, ...],
) -> tuple[dict, list[tuple[str, str]]]:
    rows_by_ticker: dict[str, list[dict[str, str]]] = {}
    files_by_ticker: dict[str, set[str]] = {}
    refused: list[tuple[str, str]] = []
    for raw_path in csv_paths:
        path = Path(raw_path)
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            fields = set(reader.fieldnames or ())
            missing = [col for col in REQUIRED_COLUMNS if col not in fields]
            if missing:
                raise ValueError(f"{path}: missing required columns: {', '.join(missing)}")
            for row in reader:
                extra = row.pop(None, None)
                if all(not (val or "").strip() for val in row.values()) and not extra:
                    continue
                ticker = (row.get("ticker") or "").strip()
                if not ticker:
                    refused.append(("<blank>", "blank ticker"))
                    continue
                if extra:
                    raise ValueError(f"{path}: line {reader.line_num}: more values than columns ({ticker})")
                rows_by_ticker.setdefault(ticker, []).append(row)
                files_by_ticker.setdefault(ticker, set()).add(str(path))

    accepted: list[dict] = []
    for ticker in sorted(rows_by_ticker):
        if len(files_by_ticker[ticker]) > 1:
            refused.append((ticker, "duplicate ticker across input files"))
            continue
        try:
            item = _build_ticker_item(ticker, rows_by_ticker[ticker])
        except ValueError as exc:
            refused.append((ticker, str(exc)))
            continue
        accepted.append(item)

    payload = {
        "contract_version": history.CONTRACT_VERSION,
        "policy": history.POLICY,
        "items": accepted,
    }
    history.validate_payload(payload)
    return payload, refused


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Build reviewed_annual_history_v1.json from one or more comma-separated CSV files."
    )
    parser.add_argument("csv_files", nargs="+", type=Path, help="Input comma-separated CSV file(s)")
    parser.add_argument(
        "--config-dir",
        type=Path,
        default=REPO_ROOT / "config",
        help="Directory holding config files",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=None,
        help="Output JSON path (defaults to <config-dir>/reviewed_annual_history_v1.json)",
    )
    args = parser.parse_args(argv)
    output_path = args.output if args.output is not None else args.config_dir / history.CONFIG

    payload, refused = build_config(args.csv_files)
    for ticker, reason in refused:
        print(f"REFUSED {ticker}: {reason}")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(_dump_config(payload), encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
