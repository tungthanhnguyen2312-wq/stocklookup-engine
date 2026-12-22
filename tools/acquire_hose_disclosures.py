"""Scheduled, bounded HOSE disclosure acquisition outside Daily."""
import argparse
from datetime import date, datetime, timedelta
import hashlib
import json
from pathlib import Path
import sys
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stocklookup_core.acquisition.artifact_io import atomic_write_file
from stocklookup_core.research.hose_official_disclosures import DIRECTORY, ICT, ROUTE, posted_time, validate


def acquire(start, end, fetch=None):
    if fetch is None:
        def fetch(url):
            request = Request(url, headers={"Accept": "application/json", "User-Agent": "StockLookup-HOSE-Public-XHR/1.0"})
            with urlopen(request, timeout=30) as response:
                return json.load(response)
    rows = []
    expected = None
    for page in range(1, 6):
        if page > 1:
            time.sleep(1)
        url = ROUTE + "?" + urlencode(dict(pageIndex=page, pageSize=1000, startDate=start, endDate=end))
        payload = fetch(url)
        if payload["success"] is not True:
            raise ValueError("HOSE request failed")
        data = payload["data"]
        count, pages = data["paging"]["totalCount"], data["paging"]["totalPages"]
        if not 1 <= pages <= 5 or count <= 0 or (expected is not None and expected != (count, pages)):
            raise ValueError("empty, inconsistent or truncated paging")
        expected = (count, pages)
        rows.extend(data["list"])
        if page == pages:
            break
    if len(rows) != count:
        raise ValueError("truncated paging")
    return rows


def publish(root, rows, as_of, start, end):
    snapshot = validate(dict(schema=1, source=ROUTE, as_of=as_of.isoformat(),
                             start_date=str(start), end_date=str(end), total_count=len(rows), items=rows))
    raw = json.dumps(snapshot, ensure_ascii=False, sort_keys=True).encode("utf-8")
    digest = hashlib.sha256(raw).hexdigest()
    directory = Path(root) / DIRECTORY
    target = directory / (digest + ".json")
    if target.exists():
        if target.read_bytes() != raw:
            raise ValueError("existing immutable snapshot differs")
    else:
        atomic_write_file(target, raw)
    atomic_write_file(directory / "ACTIVE", (digest + "\n").encode("ascii"))
    return digest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--retained-root", type=Path, required=True)
    parser.add_argument("--input-json", type=Path)
    parser.add_argument("--end-date", type=date.fromisoformat)
    parser.add_argument("--window-days", type=int, default=45)
    args = parser.parse_args()
    now = datetime.now(ICT)
    end = args.end_date or now.date()
    start = end - timedelta(days=args.window_days - 1)
    try:
        if args.window_days < 1 or end > now.date():
            raise ValueError("invalid acquisition window")
        rows = json.loads(args.input_json.read_text(encoding="utf-8-sig")) if args.input_json else acquire(start, end)
        # Offline captures lack an acquisition timestamp; latest observed publication
        # is the conservative evidence cutoff, rather than an invented capture time.
        as_of = max(posted_time(row["postedDate"]) for row in rows) if args.input_json else datetime.now(ICT)
        print(publish(args.retained_root, rows, as_of, start, end))
    except Exception as exc:
        print(f"HOSE acquisition failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
