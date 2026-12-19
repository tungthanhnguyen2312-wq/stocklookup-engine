"""Machine-neutral path references for PUBLIC artifact projections."""
from __future__ import annotations

import re
from pathlib import PurePosixPath, PureWindowsPath
from urllib.parse import urlsplit

_PUBLIC_PATH_ROOTS = (
    "retained-evidence", "stock-core-private", "market-dashboard",
    "private-dashboard", "operations-review",
)


def public_path_reference(value: str) -> str:
    """Keep URLs and relative references; replace absolute local roots with stable locators."""
    parsed = urlsplit(value)
    if parsed.scheme.lower() in {"http", "https"} and parsed.netloc:
        return value

    windows = PureWindowsPath(value)
    if windows.drive and windows.root:
        parts = [part for part in windows.parts if part != windows.anchor]
    elif value.startswith("/"):
        parts = [part for part in PurePosixPath(value).parts if part != "/"]
    else:
        return value

    lowered = [part.lower() for part in parts]
    for root in _PUBLIC_PATH_ROOTS:
        if root in lowered:
            return "/".join(parts[lowered.index(root):])
    return f"private-path/{parts[-1]}" if parts else "private-path"


def is_traceback_text(value: str) -> bool:
    """Recognize conventional Python traceback text without parsing or rewriting prose paths."""
    return bool(re.search(
        r"(?m)(?:Traceback \(most recent call last\):|^\s*File [\"'].*?[\"'], line \d+)",
        value,
    ))
