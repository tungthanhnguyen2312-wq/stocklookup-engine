"""Offline import of the private operating-context workbook."""
import argparse
import hashlib
import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stocklookup_core.research.operating_context import publish, FACT_COLUMNS, SOURCE_COLUMNS, EVENT_COLUMNS


def read_sheet(workbook, name, columns):
    rows = iter(workbook[name].values)
    header = next(rows)
    if len(header) != len(set(header)) or not set(columns).issubset(header):
        raise ValueError(f"{name}: invalid columns")
    return [{key: row[header.index(key)] for key in columns} for row in rows
            if any(v is not None for v in row)]


def import_workbook(input_path, root):
    from openpyxl import load_workbook
    raw = input_path.read_bytes()
    workbook = load_workbook(io.BytesIO(raw), read_only=True, data_only=False)
    try:
        snapshot = dict(schema=1, input_sha256=hashlib.sha256(raw).hexdigest(),
                        facts=read_sheet(workbook, "FACTS", FACT_COLUMNS),
                        sources=read_sheet(workbook, "SOURCES", SOURCE_COLUMNS))
        for sheet, key, columns in (
            ("DRIVER_SERIES", "series", (*FACT_COLUMNS, "series_id")),
            ("CATALYST_CALENDAR", "events", EVENT_COLUMNS),
        ):
            if sheet in workbook.sheetnames:
                snapshot[key] = read_sheet(workbook, sheet, columns)
        return publish(root, snapshot)
    finally:
        workbook.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--retained-root", type=Path, required=True)
    args = parser.parse_args()
    try:
        print(import_workbook(args.input, args.retained_root))
    except Exception as exc:
        print(f"Operating context import failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
