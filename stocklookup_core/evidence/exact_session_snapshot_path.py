"""Pure locator for an exact-session market snapshot."""
from pathlib import Path


def exact_session_snapshot_path(root: Path, session: str) -> Path:
    nodash = session.replace("-", "")
    return root / "operations-review" / f"p3f9b-market-wide-exact-session-scaleout-{nodash}" / "p3f9b_mva_exact_session_snapshot.json"
