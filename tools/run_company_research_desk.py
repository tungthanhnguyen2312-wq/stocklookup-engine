"""Render private research files inside this checkout's scratch area."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRATCH = ROOT / ".stocklookup" / "scratch"
if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))

from stocklookup_core.decision.company_research_desk import build_research_desk, render_markdown_vi


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Duplicate JSON key")
    return obj


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("cards", "conditions", "groups", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args(argv)
    out = args.out.resolve()
    if SCRATCH.resolve() != SCRATCH or SCRATCH not in out.parents or out.exists():
        parser.error("Expected a fresh directory under .stocklookup/scratch")
    directory = args.cards / "cards" if (args.cards / "cards").is_dir() else args.cards
    conditions = json.loads(args.conditions.read_bytes(), object_pairs_hook=_unique)
    groups = json.loads(args.groups.read_bytes(), object_pairs_hook=_unique)
    if conditions.get("schema") != "company_research_condition_results/v1":
        parser.error("Unsupported conditions")
    cards, hashes = {}, {}
    for path in sorted(directory.glob("*.json")):
        raw = path.read_bytes()
        card = json.loads(raw, object_pairs_hook=_unique)
        if card.get("schema") != "company_research_cards/v1" or path.stem in cards:
            parser.error(f"Invalid card {path.name}")
        cards[path.stem] = card
        hashes[path.stem] = hashlib.sha256(raw).hexdigest()
    if not cards or hashes != conditions.get("sha256", {}).get("current"):
        parser.error("Card hashes differ from condition inputs")
    desk = build_research_desk(cards, conditions, groups)
    data = json.dumps(desk, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False)
    md = render_markdown_vi(desk)
    out.mkdir(parents=True, exist_ok=False)
    (out / "research_desk.json").write_bytes((data + "\n").encode())
    (out / "research_desk.md").write_bytes(md.encode())


if __name__ == "__main__":
    main()
