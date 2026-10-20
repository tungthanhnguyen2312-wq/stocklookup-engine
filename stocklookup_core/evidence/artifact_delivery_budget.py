"""Advisory delivery sizes outside sealed payloads and their content identities."""
from __future__ import annotations

from pathlib import Path
from typing import Mapping


def delivery_budget(files: Mapping[str, Path | bytes], *, total_limit: int) -> dict:
    sizes = {}
    warnings = []
    for name, source in files.items():
        try:
            sizes[name] = len(source) if isinstance(source, (bytes, bytearray)) else source.stat().st_size
        except OSError:
            warnings.append({"reason": "SIZE_UNAVAILABLE", "path": name})
    total = sum(sizes.values())
    for name, size in sizes.items():
        if size > 50 * 1024 * 1024:
            warnings.append({"reason": "LARGE_DELIVERY_FILE", "path": name, "bytes": size})
    if total > total_limit:
        warnings.append({"reason": "DELIVERY_BUDGET_EXCEEDED", "bytes": total})
    return {"status": "WARN" if warnings else "PASS", "mode": "ADVISORY_ONLY",
            "delivery_bytes": total, "total_limit_bytes": total_limit,
            "warnings": warnings, "measurement_scope": "Payload bytes, not unique Git blobs or packed growth"}
