"""Build offline Algolab owner-account snapshot; explicit output and activation."""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from stocklookup_core.financial.algolab_owner_snapshot import build

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-store", type=Path, required=True)
    parser.add_argument("--output-store", type=Path, required=True)
    parser.add_argument("--activate", action="store_true")
    args = parser.parse_args()
    print(build(args.raw_store, args.output_store, repo_root=ROOT, activate=args.activate))
