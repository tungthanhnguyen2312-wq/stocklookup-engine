"""Offline official income bridge extraction; no Daily/runtime integration."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from stocklookup_core.evidence.official_income_bridge_extraction import run_batch, sha256


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path)
    parser.add_argument("--output-dir", type=Path, default=ROOT / ".stocklookup/scratch/official-9m-bridge")
    parser.add_argument("--year", type=int, default=2026, help="Calendar year of target Q3")
    parser.add_argument("--annual-year", type=int, help="At audited FY release, use FY directly as TTM")
    parser.add_argument("--render-document", type=Path, help="Render retained page for second reader only")
    parser.add_argument("--render-page", type=int, help="One-based PDF page")
    args = parser.parse_args(argv)
    output = args.output_dir.resolve()
    allowed = (ROOT / ".stocklookup/scratch").resolve()
    if not output.is_relative_to(allowed):
        parser.error("Output must stay inside this worktree's .stocklookup/scratch")
    if args.render_document:
        if not args.render_page or args.render_page < 1:
            parser.error("--render-page requires a positive one-based page")
        import pymupdf
        directory = output / "images" / sha256(args.render_document)
        directory.mkdir(parents=True, exist_ok=True)
        with pymupdf.open(args.render_document) as doc:
            if args.render_page > len(doc):
                parser.error("Page outside document")
            target = directory / f"page-{args.render_page}.png"
            doc[args.render_page - 1].get_pixmap(dpi=110).save(target)
        print(str(target))
    else:
        if args.input_dir is None:
            parser.error("--input-dir required for extraction")
        manifest = run_batch(args.input_dir, output, year=args.year, annual_year=args.annual_year)
        print(json.dumps({"manifest": str(output / "manifest.json"), "rows_file": manifest["rows_file"],
                          "rows_sha256": manifest["rows_sha256"], "row_count": manifest["row_count"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
