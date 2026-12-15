"""One checkout scan per pytest process. Synthetic roots are always scanned directly."""
from functools import cache
from pathlib import Path

from tools import check_architecture as guard


@cache
def repository_graph():
    return guard.scan(Path(__file__).resolve().parents[1])
