"""Additive IID record-reference contract (PHASE0B_SPARSE_IID_20261205).

Each IID record keeps one full copy of a nested evidence object at record level; the exact
nested duplicates are written as verified pointers. Readers resolve them here. Historical
records carrying full nested copies resolve unchanged.
"""
from __future__ import annotations

import hashlib
import json
from typing import Mapping

SPARSE_REFERENCE_CONTRACT = "iid_record_reference/v1"
# Only these exact nested duplicates are eligible. Historical full values remain legal.
_REFERENCE_PATHS = (
    (("evidence_axes", "VALUATION", "context", "intrinsic_scenario_valuation"), "intrinsic_scenario_valuation"),
    (("evidence_axes", "VALUATION", "context", "balance_sheet_divergence"), "valuation_balance_sheet_divergence"),
    (("current_research_decision_input", "dimensions", "VALUATION", "intrinsic_scenario_valuation"), "intrinsic_scenario_valuation"),
    (("current_research_decision_input", "dimensions", "VALUATION", "balance_sheet_divergence"), "valuation_balance_sheet_divergence"),
)


def _reference_digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                    separators=(",", ":"), allow_nan=False).encode("utf-8")).hexdigest()


def _replace_path(record, path, value):
    """Copy only ancestors; the caller owns values and must treat the view as read-only."""
    result = dict(record)
    source, target = record, result
    for key in path[:-1]:
        target[key] = dict(source[key])
        source, target = source[key], target[key]
    target[path[-1]] = value
    return result


def _path_value(record, path):
    value = record
    for key in path:
        if not isinstance(value, Mapping) or key not in value:
            return False, None
        value = value[key]
    return True, value


def resolve_iid_record(record):
    """Resolve the additive IID reference contract, or return a historical full view.

    No guessed defaults, external paths, chains or unverified targets are accepted.
    The returned view shares unmodified objects and is read-only by contract.
    """
    result = record
    digests = {}
    for path, field in _REFERENCE_PATHS:
        present, value = _path_value(result, path)
        if not present or not isinstance(value, Mapping) or "ref" not in value:
            continue
        if (value.get("contract_version") != SPARSE_REFERENCE_CONTRACT
                or value.get("ref") != "record." + field or field not in record):
            raise ValueError("IID_REFERENCE_INVALID")
        target = record[field]
        expected = {"contract_version": SPARSE_REFERENCE_CONTRACT, "ref": "record." + field,
                    "content_sha256": digests.setdefault(field, _reference_digest(target)),
                    "summary": {k: target[k] for k in ("state", "overall_state", "readiness", "assessment")
                                if isinstance(target, Mapping) and k in target}}
        if value != expected:
            raise ValueError("IID_REFERENCE_CONTENT_MISMATCH")
        result = _replace_path(result, path, target)
    return result


def sparse_iid_record(record):
    """Pure, idempotent serializer projection; replace only proven equal copies.

    Unequal historical nested evidence is retained verbatim, never overwritten.
    This representation changes neither decision identity nor any evidence value.
    """
    result = resolve_iid_record(record)
    references = {}
    for path, field in _REFERENCE_PATHS:
        present, value = _path_value(result, path)
        if not present or field not in result or value != result[field]:
            continue
        if field not in references:
            target = result[field]
            references[field] = {
                "contract_version": SPARSE_REFERENCE_CONTRACT, "ref": "record." + field,
                "content_sha256": _reference_digest(target),
                "summary": {k: target[k] for k in ("state", "overall_state", "readiness", "assessment")
                            if isinstance(target, Mapping) and k in target},
            }
        result = _replace_path(result, path, references[field])
    return result
