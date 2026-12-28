"""Graph loading over the unchanged frozen JSON parser; no verification authority.

Keep this allocation adapter outside E4's frozen source identities. Callers retain
their existing artifact/session/content qualification and their required graph.
"""
import json

from stocklookup_core.evidence.artifact_stream import ObjectStream


# These envelopes contain independent record universes, not individual records.
# Do not recurse through arbitrary objects: one record and ordinary metadata must
# still fit the unchanged ObjectStream member limit.
_RECORD_ENVELOPES = {
    "financial_analysis_product",
    "valuation_balance_sheet_divergence_context",
    "metric_research_context",
}

# List-valued record universes stored under a key other than ``records``/``cards``.
# The prospective research cohort snapshot keeps one frozen record per cohort ticker
# under ``frozen_records``; a large cohort (158 tickers on 2026-11-27, ~20 MB) must
# be decoded one record at a time, never as a single member. Each record must still
# fit the unchanged ObjectStream member limit.
_RECORD_LISTS = {"frozen_records"}


def shared_string_decoder():
    """Native JSON decoder with bounded per-reader immutable-string sharing."""
    # raw_decode clears the stdlib scanner's key memo after each record. Without
    # a per-artifact memo, repeated schema keys become independent strings in
    # every retained row. Repeated labels/lineage strings also need no separate
    # allocation. Share only immutable strings; containers stay independently
    # owned. Bound both memos and release them with this loader, never globally.
    keys, strings = {}, {}
    def intern_list(values):
        for index, item in enumerate(values):
            t = type(item)
            if t is str and len(item) <= 2048:
                existing = strings.get(item)
                if existing is not None:
                    values[index] = existing
                else:
                    if len(strings) >= 8192:
                        strings.clear()
                    strings[item] = item
            elif t is list:
                intern_list(item)
    def shared_object(obj):
        result = {}
        for key, value in obj.items():
            if len(key) <= 256:
                shared = keys.get(key)
                if shared is not None:
                    key = shared
                elif len(keys) < 4096:
                    keys[key] = key
            t = type(value)
            if t is str and len(value) <= 2048:
                existing = strings.get(value)
                if existing is not None:
                    value = existing
                else:
                    if len(strings) >= 8192:
                        strings.clear()
                    strings[value] = value
            elif t is list:
                intern_list(value)
            result[key] = value
        return result
    return json.JSONDecoder(object_hook=shared_object)


def load_record_artifact(path, *, record_tickers=None, record_sink=None, retain_cards=True):
    """Decode without whole-file text, optionally retaining selected keyed records.

    Selection is a read projection, never identity verification. Every record is
    still decoded and checked by the same parser, including discarded records.
    Metadata and list-valued collections retain their original JSON types.
    ``record_sink(ticker, row)``, when given, sees every keyed ``records`` row in the
    same single pass before selection discards it (a compact read projection only).
    """
    selected = None if record_tickers is None else frozenset(record_tickers)
    validate_only = selected is not None and not selected and record_sink is None and not retain_cards
    def object_value(parser):
        result = {}
        for key in parser.members():
            if key in {"records", "cards"} and parser.peek() == "{":
                records = {}
                keep_all = (key == "cards" and retain_cards) or (key == "records" and selected is None)
                keep_some = key == "records" and selected
                for ticker in parser.members():
                    row = parser.value()
                    if record_sink is not None and key == "records":
                        record_sink(ticker, row)
                    if keep_all or (keep_some and ticker in selected):
                        records[ticker] = row
                    del row
                result[key] = records
            elif (key in {"records", "cards"} or key in _RECORD_LISTS) and parser.peek() == "[":
                records = []
                parser.take("[")
                while parser.peek() != "]":
                    if records:
                        parser.take(",")
                    records.append(parser.value())
                parser.take("]")
                result[key] = records
            elif key in _RECORD_ENVELOPES and parser.peek() == "{":
                result[key] = object_value(parser)
            else:
                result[key] = parser.value()
        return result

    try:
        with path.open(encoding="utf-8") as source:
            parser = ObjectStream(source, sorted_required=False)
            if not validate_only:
                parser.decoder = shared_string_decoder()
            result = object_value(parser)
            if parser.peek():
                raise ValueError("ACCEPTANCE_TRAILING_JSON")
        return result
    finally:
        # Recursive object_value owns a closure cycle. Release its optional sink
        # immediately, including on parser errors, instead of waiting for cyclic GC.
        record_sink = None
        object_value = None
