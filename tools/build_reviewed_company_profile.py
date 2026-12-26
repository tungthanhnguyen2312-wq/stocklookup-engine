"""Build config/reviewed_company_profile_v1.json from one or more pipe-separated CSV files."""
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

from stocklookup_core.decision import reviewed_company_profile as profile  # noqa: E402

REQUIRED_COLUMNS = (
    "ticker",
    "name",
    "what_it_does",
    "main_assets",
    "source_url",
    "source_kind",
    "page",
    "checked_on",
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


def _build_ticker_item(ticker: str, row: dict[str, str]) -> dict:
    item = {
        "ticker": ticker,
        "name": (row.get("name") or "").strip(),
        "what_it_does": (row.get("what_it_does") or "").strip(),
        "main_assets": (row.get("main_assets") or "").strip(),
        "source_url": (row.get("source_url") or "").strip(),
        "source_kind": (row.get("source_kind") or "").strip(),
        "page": _parse_int(row.get("page") or "", allow_blank=True),
        "checked_on": (row.get("checked_on") or "").strip(),
    }
    return profile.validate_item(item)


def build_config(
    csv_paths: list[Path] | tuple[Path, ...],
) -> tuple[dict, list[tuple[str, str]]]:
    rows_by_ticker: dict[str, list[dict[str, str]]] = {}
    refused: list[tuple[str, str]] = []
    for raw_path in csv_paths:
        path = Path(raw_path)
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle, delimiter="|")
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

    accepted: list[dict] = []
    for ticker in sorted(rows_by_ticker):
        rows = rows_by_ticker[ticker]
        if len(rows) > 1:
            refused.append((ticker, "duplicate ticker"))
            continue
        try:
            item = _build_ticker_item(ticker, rows[0])
        except ValueError as exc:
            refused.append((ticker, str(exc)))
            continue
        accepted.append(item)

    payload = {
        "contract_version": profile.CONTRACT_VERSION,
        "policy": profile.POLICY,
        "items": accepted,
    }
    profile.validate_payload(payload)
    return payload, refused


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Build reviewed_company_profile_v1.json from one or more pipe-separated CSV files."
    )
    parser.add_argument("csv_files", nargs="+", type=Path, help="Input pipe-separated CSV file(s)")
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
        help="Output JSON path (defaults to <config-dir>/reviewed_company_profile_v1.json)",
    )
    args = parser.parse_args(argv)
    output_path = args.output if args.output is not None else args.config_dir / profile.CONFIG

    payload, refused = build_config(args.csv_files)
    for ticker, reason in refused:
        print(f"REFUSED {ticker}: {reason}")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(_dump_config(payload), encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
