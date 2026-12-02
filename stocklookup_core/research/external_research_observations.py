"""Private, unverified AI-web observations; never an official/PIT fact store.

Admission preserves provenance, not the authority asserted by the submitting AI.
Each numeric field is bound to its own citation before normalization. No network,
runtime writes, implicit price/share defaults, or generated investment verdicts.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date, timedelta
from decimal import Decimal
import hashlib
import json
import math
from pathlib import Path
import re
from statistics import median
from urllib.parse import urlsplit

CONTRACT = "external_research_observations/v1"
TIER = "AI_WEB_RESEARCH_UNVERIFIED"
FAMILY = "FORWARD_BROKER_CONSENSUS_RESEARCH"
SIDECAR = "external_research_context.json"
MAX_BYTES = 512 * 1024
ROOT = Path(__file__).resolve().parents[2]
VENDORS = ("vietstock.vn", "cafef.vn", "fiingroup.vn", "fiingroup.com", "simplize.vn",
           "dchart.vndirect.com.vn", "dchart-api.vndirect.com.vn", "finfo-api.vndirect.com.vn")
LABELS = ["NOT_PIT", "PRIVATE_ONLY"]

# Exact input contracts, including nullable fields. Unknown fields fail closed.
TEXT, NUMBER = "text", "number"
def fields(names, kind=TEXT):
    return {key: kind for key in names.split()}

FORECAST = {**fields("fiscal_year"), **fields("revenue_vnd_bn npatmi_vnd_bn eps_vnd bvps_vnd dps_vnd", "number?"),
            "eps_basis": "text?"}
BROKER = {**fields("ticker broker report_date title url page confidence"), "recommendation": "text?",
          "target_price_vnd": "number?", "forecasts": [FORECAST], "key_assumptions": [TEXT],
          "shares_used_mn": "number?"}
KPI_FIELDS = "nim_pct npl_pct group2_pct llr_coverage_pct casa_pct car_pct ldr_pct credit_growth_ytd_pct cir_pct roe_pct"
KPI = {**fields("ticker period_end"), **fields(KPI_FIELDS, "number?"),
       "sources": [{**fields("metric url page")} ]}
READING_FIELDS = "fy2025_parent_pat fy2025_parent_equity q3_2026_parent_pat q3_2025_parent_pat ytd9m_2026_parent_pat ytd9m_2025_parent_pat parent_equity_2026_09_30 charter_capital_2026_09_30"
READING = {**fields("ticker"), "unit": "text?", **fields(READING_FIELDS, "number?"),
           "sources": [{**fields("field url page")} ]}
EVENT = {"type": TEXT, "ratio": "text?", **fields("record_date ex_date listing_date", "text?"),
         **fields("shares_before shares_after", "number?"), "source_url": TEXT}
SHARES = {"ticker": TEXT, **fields("listed_shares treasury_shares outstanding_shares", "number?"),
          **fields("shares_as_of shares_source_url", "text?"), "events": [EVENT],
          "pending": [{"type": TEXT, "description": TEXT, "expected_date": "text?", "source_url": TEXT}]}
MAPPING = {**fields("sector form statement vn_label canonical_field sign_convention scope pitfalls citation"),
           **fields("line_code derivation", "text?")}
METHOD = {**fields("id topic rule applies_to citation"), "edge_cases": [TEXT]}
SCHEMAS = {
    "stocklookup.broker_forecast_observation.v1": ("observations", BROKER),
    "stocklookup.bank_kpi_observation.v1": ("observations", KPI),
    "stocklookup.official_statement_reading.v1": ("readings", READING),
    "stocklookup.share_corporate_action_observation.v1": ("tickers", SHARES),
    "stocklookup.sector_line_mapping.v1": ("rules", MAPPING),
    "stocklookup.ttm_eps_method_spec.v1": ("rules", METHOD),
}

def encoded(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def scaled(value, factor):
    number = Decimal(str(value)) * Decimal(str(factor))
    return int(number) if number == number.to_integral_value() else float(number)

def validate(value, spec, path="row"):
    if isinstance(spec, dict):
        if not isinstance(value, dict) or set(value) != set(spec):
            raise ValueError("FIELDS:" + path)
        for key, kind in spec.items():
            validate(value[key], kind, path + "." + key)
    elif isinstance(spec, list):
        if not isinstance(value, list):
            raise ValueError("TYPE_LIST:" + path)
        for index, item in enumerate(value):
            validate(item, spec[0], path + f"[{index}]")
    elif value is None and spec.endswith("?"):
        return
    elif spec.rstrip("?") == NUMBER:
        if type(value) not in (int, float) or not math.isfinite(value):
            raise ValueError("TYPE_FINITE_NUMBER:" + path)
    elif not isinstance(value, str) or not value.strip():
        raise ValueError("TYPE_NONEMPTY_TEXT:" + path)

def day(value):
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ValueError("DATE_INVALID")
    return date.fromisoformat(value)

def source_class(url):
    if not isinstance(url, str):
        raise ValueError("SOURCE_URL_MISSING")
    parsed = urlsplit(url)
    if parsed.scheme not in {"https", "http"} or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("SOURCE_URL_INVALID")
    host = parsed.hostname.lower().rstrip(".")
    if any(host == vendor or host.endswith("." + vendor) for vendor in VENDORS):
        return "SECONDARY_VENDOR"
    # A plausible URL does not establish that a claim is primary-source verified.
    return "SOURCE_LINK_UNVERIFIED"

def _urls(citation):
    return re.findall(r"https?://[^\s<>\"\)]+", citation)

def admit_document(document, *, filename, input_sha256, conversation_url=None):
    if not isinstance(document, dict) or document.get("schema") not in SCHEMAS:
        raise ValueError("SCHEMA_UNSUPPORTED")
    schema = document["schema"]
    collection, spec = SCHEMAS[schema]
    extra = {"not_found"}
    if schema.endswith("sector_line_mapping.v1"):
        extra = {"valuation_notes", "open_questions"}
    if schema.endswith("ttm_eps_method_spec.v1"):
        extra = {"test_cases", "eps_definitions", "open_questions"}
    if schema.endswith("share_corporate_action_observation.v1"):
        extra.add("as_of")
    required = {"schema", "generated_by", collection} | extra
    if not required <= set(document) or set(document) - required - {"provenance"}:
        raise ValueError("DOCUMENT_FIELDS")
    validate(document["generated_by"], TEXT, "generated_by")
    if not isinstance(document[collection], list):
        raise ValueError("DOCUMENT_ROWS_TYPE")
    for key in extra:
        kind = dict if key in {"valuation_notes", "eps_definitions"} else str if key == "as_of" else list
        if not isinstance(document[key], kind):
            raise ValueError("DOCUMENT_METADATA_TYPE:" + key)
    provenance = document.get("provenance", {})
    if not isinstance(provenance, dict):
        raise ValueError("PROVENANCE_TYPE")
    provenance_types = {**fields("tool conversation retrieved transcribed_by status tier cross_check"),
                        "hl_review_flags": [TEXT], "labels": [TEXT]}
    if set(provenance) - set(provenance_types):
        raise ValueError("PROVENANCE_FIELDS")
    for key, value in provenance.items():
        validate(value, provenance_types[key], "provenance." + key)
    if "not_found" in document:
        selector = "metric" if spec is KPI else "field" if spec in (READING, SHARES) else None
        validate(document["not_found"], [{**fields("ticker reason"), **({selector: TEXT} if selector else {})}], "not_found")
    if "open_questions" in document:
        validate(document["open_questions"], [TEXT], "open_questions")
    if spec is MAPPING:
        validate(document["valuation_notes"], fields("BANK SECURITIES INSURANCE FINANCE_COMPANY"), "valuation_notes")
    if spec is METHOD:
        validate(document["eps_definitions"], fields("EPS_TTM_WEIGHTED_AVG EPS_TTM_PROXY_CURRENT_SHARES"), "eps_definitions")
        for case in document["test_cases"]:
            if not isinstance(case, dict) or set(case) != {"id", "description", "inputs", "expected"}:
                raise ValueError("TEST_CASE_FIELDS")
            validate(case["id"], TEXT)
            validate(case["description"], TEXT)
            if not isinstance(case["inputs"], dict) or not isinstance(case["expected"], dict):
                raise ValueError("TEST_CASE_TYPE")
    conversation = conversation_url or provenance.get("conversation")
    if conversation is not None:
        source_class(conversation)
    if "as_of" in document:
        day(document["as_of"])
    accepted, rejected = [], []
    for index, row in enumerate(document[collection]):
        locator = {"file": filename, "schema": schema, "row": index}
        def reject(reason, field=None, url=None):
            rejected.append({**locator, "ticker": row.get("ticker") if isinstance(row, dict) else None,
                             "field": field, "reason": reason,
                             "source_class": "SECONDARY_VENDOR" if reason == "SECONDARY_VENDOR" else None,
                             "source_url": url})
        def emit(kind, body, urls, field=None):
            try:
                if not urls:
                    raise ValueError("SOURCE_URL_MISSING")
                classes = [source_class(url) for url in urls]
                if "SECONDARY_VENDOR" in classes:
                    raise ValueError("SECONDARY_VENDOR")
                label = "ESTIMATE_NOT_FACT" if kind == "broker_forecast" else "THIRD_PARTY_REPORTED"
                item = {**body, "kind": kind, "schema": schema, "tier": TIER,
                        "labels": [label, *LABELS], "PUBLIC": "DENY", "is_actionable": False,
                        "source_urls": sorted(set(urls)), "source_class": "SOURCE_LINK_UNVERIFIED",
                        "provenance": {**locator, "input_sha256": input_sha256,
                                       "source_occurrence": len(accepted),
                                       "generated_by": document["generated_by"],
                                       "conversation_url": conversation,
                                       "research_provenance": provenance}}
                item["observation_id"] = sha(encoded(item))
                accepted.append(item)
            except ValueError as exc:
                reject(str(exc), field, urls[0] if urls else None)
        try:
            # Optional semantic metadata stays descriptive; never inferred from a URL.
            row_spec = {**spec, **{key: TEXT for key in ('statement_scope', 'knowledge_available_at') if key in row}}
            if spec is READING and 'q3_2025_parent_pat' not in row:
                row_spec.pop('q3_2025_parent_pat')
            validate(row, row_spec)
            if row.get('knowledge_available_at'):
                day(row['knowledge_available_at'])
            if "ticker" in row and not re.fullmatch(r"[A-Z0-9]{2,10}", row["ticker"]):
                raise ValueError("TICKER_INVALID")
            for key in ("report_date", "period_end", "shares_as_of"):
                if row.get(key) is not None:
                    day(row[key])
            if spec is SHARES:
                for event in row["events"] + row["pending"]:
                    for key in ("record_date", "ex_date", "listing_date", "expected_date"):
                        if event.get(key) is not None:
                            day(event[key])
                if any(row[k] is not None and (row[k] < 0 or int(row[k]) != row[k])
                       for k in ("listed_shares", "treasury_shares", "outstanding_shares")):
                    raise ValueError("SHARES_INVALID")
            if spec is BROKER:
                forecasts = []
                for forecast in row["forecasts"]:
                    if not re.fullmatch(r"FY\d{4}E", forecast["fiscal_year"]):
                        raise ValueError("FORECAST_YEAR_INVALID")
                    forecasts.append({key.replace("_vnd_bn", "_vnd"): (
                        scaled(value, 1000000000) if key.endswith("_vnd_bn") and value is not None else value)
                        for key, value in forecast.items()})
                emit("broker_forecast", {**{k: v for k, v in row.items() if k not in {"forecasts", "shares_used_mn", "url"}},
                     "forecasts": forecasts, "shares_used": scaled(row["shares_used_mn"], 1000000)
                     if row["shares_used_mn"] is not None else None,
                     "units": {"money": "VND", "per_share": "VND/share", "shares": "shares"}}, [row["url"]])
            elif spec is KPI or spec is READING:
                keys = KPI_FIELDS.split() if spec is KPI else READING_FIELDS.split()
                selector = "metric" if spec is KPI else "field"
                if any(s[selector] not in keys for s in row["sources"]):
                    raise ValueError("SOURCE_FIELD_UNKNOWN")
                factor = 0.01 if spec is KPI else {"VND": 1, "VNĐ": 1, "VND_THOUSAND": 1000,
                         "VND_MILLION": 1000000, "Triệu VND": 1000000, "VND million": 1000000,
                         "VND_BILLION": 1000000000}.get(row["unit"])
                if spec is READING and not any(row.get(k) is not None for k in keys):
                    reject("NO_SOURCED_OBSERVATION")
                    continue
                if factor is None:
                    raise ValueError("UNIT_UNKNOWN")
                if spec is READING and factor != 1 and any(
                        re.search(r'multiplied\s+by\s+1[ ,]?000[ ,]?000', s.get('page', ''), re.I)
                        for s in row['sources']):
                    # Contradictory submission: the locator explicitly says conversion
                    # has already occurred. Quarantine for source review, never guess
                    # scale from magnitude or silently divide the number.
                    raise ValueError('UNIT_ALREADY_NORMALIZED_REQUIRES_REVIEW')
                for key in keys:
                    if row.get(key) is None:
                        continue
                    citations = [s for s in row["sources"] if s[selector] == key]
                    emit("bank_kpi" if spec is KPI else "official_statement_reading",
                         {"ticker": row["ticker"], "field": key, "period_end": row.get("period_end"),
                          "reported_value": row[key], "reported_unit": "percent" if spec is KPI else row["unit"],
                          "value": scaled(row[key], factor),
                          "unit": "ratio" if spec is KPI else "VND", "citations": citations,
                          "computed": False,
                          **{k: row[k] for k in ('statement_scope', 'knowledge_available_at') if k in row}}, [s["url"] for s in citations], key)
            elif spec is SHARES:
                for key in ("listed_shares", "treasury_shares", "outstanding_shares"):
                    if row[key] is None:
                        continue
                    if row[key] < 0 or int(row[key]) != row[key]:
                        raise ValueError("SHARES_INVALID")
                    emit("current_shares", {"ticker": row["ticker"], "field": key, "value": row[key],
                         "unit": "shares", "as_of": row["shares_as_of"]},
                         [row["shares_source_url"]] if row["shares_source_url"] else [], key)
                for kind in ("events", "pending"):
                    for event in row[kind]:
                        for key in ("record_date", "ex_date", "listing_date", "expected_date"):
                            if event.get(key) is not None:
                                day(event[key])
                        emit("corporate_action" if kind == "events" else "pending_corporate_action",
                             {"ticker": row["ticker"], **{k: v for k, v in event.items() if k != "source_url"}},
                             [event["source_url"]], kind)
                if not any(row[k] is not None for k in ("listed_shares", "treasury_shares", "outstanding_shares")) and not row["events"] and not row["pending"]:
                    reject("NO_SOURCED_OBSERVATION")
            else:
                emit("mapping_candidate" if spec is MAPPING else "method_candidate", dict(row), _urls(row["citation"]))
        except ValueError as exc:
            reject(str(exc))
    return accepted, rejected

def write_snapshot(documents, output_root, *, base_pin=None, quarantines=(), research_conflicts=()):
    """Content address the exact canonical rows; refuse to replace any retained bytes."""
    rows, rejects, inputs = [], [], []
    if quarantines and base_pin is None:
        raise ValueError('QUARANTINE_REQUIRES_PREDECESSOR')
    predecessor = None
    if base_pin is not None:
        retained, predecessor = load_snapshot(base_pin)
        ids = [q['observation_id'] for q in quarantines]
        if len(set(ids)) != len(ids) or not set(ids) <= {r['observation_id'] for r in retained}:
            raise ValueError('QUARANTINE_IDENTITY_INVALID')
        for q in quarantines:
            if not q.get('reason') or not q.get('evidence_pointer'):
                raise ValueError('QUARANTINE_PROVENANCE_REQUIRED')
        rows.extend(r for r in retained if r['observation_id'] not in ids)
    for path, conversation in sorted(documents, key=lambda entry: str(entry[0])):
        path = Path(path)
        raw = path.read_bytes()
        input_sha = sha(raw)
        accepted, rejected = admit_document(json.loads(raw.decode("utf-8-sig")), filename=path.name,
                                            input_sha256=input_sha, conversation_url=conversation)
        rows.extend(accepted)
        rejects.extend(rejected)
        inputs.append({"name": path.name, "sha256": input_sha,
                       "admitted": len(accepted), "rejected": len(rejected)})
    # Exact repeated occurrences are idempotent; distinct reader/source occurrences
    # retain distinct identities. No numeric-value or ticker-only deduplication.
    unique = {}
    for row in rows:
        identity = row['observation_id']
        if identity in unique and unique[identity] != row:
            raise ValueError('OBSERVATION_IDENTITY_CONFLICT')
        unique[identity] = row
    rows = sorted(unique.values(), key=lambda row: row["observation_id"])
    raw_rows = b"".join(encoded(row) for row in rows)
    digest = sha(raw_rows)
    manifest = {"contract_version": CONTRACT, "rows_sha256": digest, "row_count": len(rows),
                "tier": TIER, "PUBLIC": "DENY", "inputs": inputs,
                "counts_by_schema": dict(sorted(Counter(r["schema"] for r in rows).items())),
                "rejected": rejects}
    if predecessor is not None:
        manifest.update(predecessor_rows_sha256=predecessor, quarantined=list(quarantines),
                        research_conflicts=list(research_conflicts),
                        predecessor_snapshot=json.loads(Path(base_pin).read_bytes()))
    # Versioned dispositions can change without changing the conserved row bytes.
    # Bind that review metadata into the new snapshot directory identity as well.
    target = Path(output_root) / (sha(encoded(manifest)) if predecessor is not None else digest)
    payloads = {"rows.jsonl": raw_rows, "manifest.json": encoded(manifest)}
    for name, raw in payloads.items():
        if (target / name).exists() and (target / name).read_bytes() != raw:
            raise ValueError("IMMUTABLE_OUTPUT_CONFLICT:" + name)
    target.mkdir(parents=True, exist_ok=True)
    for name, raw in payloads.items():
        if not (target / name).exists():
            with (target / name).open("xb") as stream:
                stream.write(raw)
    return target, manifest

def load_snapshot(pin_path=None):
    """Verify the pin, manifest, row identities and private policy before consumption."""
    pin_path = Path(pin_path or ROOT / "config/external_research_snapshot.json")
    pin = json.loads(pin_path.read_bytes())
    relative = pin["relative_path"]
    if Path(relative).is_absolute() or ".." in Path(relative).parts:
        raise ValueError("SNAPSHOT_PATH_INVALID")
    target = pin_path.parent.parent / relative
    if not target.resolve().is_relative_to(pin_path.parent.parent.resolve()):
        raise ValueError("SNAPSHOT_PATH_INVALID")
    raw = (target / "rows.jsonl").read_bytes()
    manifest_raw = (target / "manifest.json").read_bytes()
    manifest = json.loads(manifest_raw)
    if (sha(raw) != pin["rows_sha256"] or sha(manifest_raw) != pin["manifest_sha256"]
            or manifest["rows_sha256"] != pin["rows_sha256"] or manifest["contract_version"] != CONTRACT):
        raise ValueError("SNAPSHOT_HASH_MISMATCH")
    rows = [json.loads(line) for line in raw.splitlines()]
    if (pin.get("contract_version") != CONTRACT or len(rows) != manifest["row_count"]
            or len({r["observation_id"] for r in rows}) != len(rows)):
        raise ValueError("SNAPSHOT_COUNT_INVALID")
    for row in rows:
        if (row["tier"] != TIER or row["PUBLIC"] != "DENY" or row["is_actionable"] is not False
                or not set(LABELS) <= set(row["labels"])
                or row["observation_id"] != sha(encoded({k: v for k, v in row.items() if k != "observation_id"}))
                or not row["source_urls"] or any(source_class(u) == "SECONDARY_VENDOR" for u in row["source_urls"])):
            raise ValueError("SNAPSHOT_ROW_INVALID")
    return rows, pin["rows_sha256"]

def forward_consensus(rows, prices, *, as_of, price_session, surface="LOCAL"):
    """FY/broker cohorts stay separate. Price envelopes require explicit VND/share."""
    if surface not in {"LOCAL", "PRIVATE_AI_HANDOFF", "PRIVATE_CONSUMER"}:
        return {"tier": TIER, "method_family": FAMILY, "PUBLIC": "DENY", "status": "WITHHELD"}
    cutoff = day(as_of)
    day(price_session)
    groups, blocked = defaultdict(list), []
    latest, conflicts = {}, set()
    for row in rows:
        if row["kind"] != "broker_forecast":
            continue
        if (row.get("tier") != TIER or row.get("PUBLIC") != "DENY" or not row.get("source_urls")
                or any(source_class(u) == "SECONDARY_VENDOR" for u in row["source_urls"])):
            raise ValueError("FORWARD_ADMITTED_RESEARCH_REQUIRED")
        for f in row["forecasts"]:
            key = (row["ticker"], f["fiscal_year"], row["broker"])
            if key not in latest or row["report_date"] > latest[key][0]["report_date"]:
                latest[key] = row, f
                conflicts.discard(key)
            elif row["report_date"] == latest[key][0]["report_date"]:
                previous, previous_f = latest[key]
                if (row["shares_used"], f) != (previous["shares_used"], previous_f):
                    conflicts.add(key)
                if row["observation_id"] < previous["observation_id"]:
                    latest[key] = row, f  # deterministic diagnostics only; conflicts cannot calculate
    for (ticker, year, broker), (row, forecast) in sorted(latest.items()):
        report = day(row["report_date"])
        expiry = report + timedelta(days=180)
        price = prices.get(ticker, {})
        reasons = []
        if (ticker, year, broker) in conflicts:
            reasons.append("BROKER_REPORT_SAME_DATE_CONFLICT")
        if cutoff > expiry:
            reasons.append("ESTIMATE_EXPIRED")
        if report > cutoff:
            reasons.append("REPORT_AFTER_AS_OF")
        if (price.get("unit") != "VND/share" or price.get("session") != price_session
                or type(price.get("value")) not in (int, float) or not math.isfinite(price["value"]) or price["value"] <= 0
                or not price.get("source_identity")):
            reasons.append("EXACT_SESSION_VND_PRICE_MISSING")
        shares, npat, printed = row["shares_used"], forecast["npatmi_vnd"], forecast["eps_vnd"]
        if shares is None or shares <= 0:
            reasons.append("BROKER_PRINTED_SHARES_MISSING")
        if printed is not None and not forecast["eps_basis"]:
            reasons.append("BROKER_EPS_BASIS_MISSING")
        if printed is not None and any(token in (forecast["eps_basis"] or "").lower()
                                       for token in ("denominator not established", "denominator not explicitly")):
            reasons.append("BROKER_EPS_DENOMINATOR_UNESTABLISHED")
        eps_npat = npat / shares if npat is not None and shares and shares > 0 else None
        eps = printed if printed is not None else eps_npat
        if eps is None or eps <= 0:
            reasons.append("POSITIVE_BROKER_EPS_MISSING")
        detail = {"ticker": ticker, "fiscal_year": year, "broker": broker, "report_date": report.isoformat(),
                  "expires_on": expiry.isoformat(), "source_urls": row["source_urls"],
                  "observation_id": row["observation_id"], "provenance": row["provenance"],
                  "printed_eps_vnd": printed, "npatmi_per_broker_share_vnd": eps_npat,
                  "broker_shares": shares, "eps_basis": forecast["eps_basis"],
                  "basis_conflict": bool(printed and eps_npat is not None and abs(eps_npat / printed - 1) > .01)}
        if reasons:
            blocked.append({**detail, "reasons": reasons})
        else:
            groups[(ticker, year)].append({**detail, "forward_eps": eps,
                "forward_pe": price["value"] / eps, "price": price,
                "calculation_basis": "PRINTED_BROKER_EPS" if printed is not None else "BROKER_NPATMI_DIVIDED_BY_BROKER_PRINTED_SHARES"})
    records = []
    for (ticker, year), brokers in sorted(groups.items()):
        item = {"ticker": ticker, "fiscal_year": year, "brokers": brokers,
                "expires_on": min(b["expires_on"] for b in brokers)}
        for metric in ("forward_eps", "forward_pe"):
            values = [b[metric] for b in brokers]
            item[metric] = {"median": median(values), "min": min(values), "max": max(values)}
        records.append(item)
    return {"tier": TIER, "method_family": FAMILY, "PUBLIC": "DENY", "labels": ["ESTIMATE_NOT_FACT", *LABELS],
            "is_actionable": False, "as_of": as_of, "price_session": price_session,
            "records": records, "blocked": blocked}

def reconcile_shares(rows, *, current_shares=None, official_events=None, owner_charter=None):
    """Report-only comparison. None means the pillar is unavailable, not empty."""
    conflicts, missing, uncheckable = [], [], []
    ca_tickers = {r["ticker"] for r in rows if r["kind"] in
                  {"current_shares", "corporate_action", "pending_corporate_action"}}
    outstanding = {r["ticker"] for r in rows if r["kind"] == "current_shares" and r["field"] == "outstanding_shares"}
    uncheckable.extend({"ticker": ticker, "reason": "G1_OUTSTANDING_COUNT_UNAVAILABLE_LISTED_OR_EVENT_COUNTS_NOT_SUBSTITUTED"}
                       for ticker in sorted(ca_tickers - outstanding))
    for row in rows:
        ticker = row.get("ticker")
        if row["kind"] == "current_shares" and row["field"] == "outstanding_shares":
            if not row.get("as_of") or row["value"] <= 0:
                uncheckable.append({"ticker": ticker, "reason": "G1_SHARE_DATE_OR_COUNT_MISSING"})
                continue
            for name, values in (("EXISTING_SHARE_GATE", current_shares), ("V_OWNER_CHARTER_10000_PROXY", owner_charter)):
                reference = (values or {}).get(ticker)
                if not reference:
                    uncheckable.append({"ticker": ticker, "reason": name + "_UNAVAILABLE"})
                    continue
                expected = reference["value"] / 10000 if name.startswith("V_OWNER") else reference["value"]
                if expected > 0 and abs(expected / row["value"] - 1) > .01:
                    conflicts.append({"ticker": ticker, "comparison": name, "g1_outstanding": row["value"],
                        "g1_as_of": row["as_of"], "reference_as_of": reference.get("as_of"),
                        "reference_shares": expected, "difference_ratio": expected / row["value"] - 1,
                        "source_urls": row["source_urls"], "reference_identity": reference.get("source_identity")})
        elif row["kind"] == "corporate_action" and row.get("ex_date"):
            if official_events is None:
                uncheckable.append({"ticker": ticker, "reason": "OFFICIAL_CA_PILLAR_UNAVAILABLE", "ex_date": row["ex_date"]})
            elif not any(e.get("ticker") == ticker and e.get("ex_date") == row["ex_date"] and e.get("type") == row["type"] for e in official_events):
                missing.append({"ticker": ticker, "ex_date": row["ex_date"], "type": row["type"], "source_urls": row["source_urls"]})
    return {"tier": TIER, "PUBLIC": "DENY", "report_only": True, "authority_admitted": False,
            "share_basis_conflicts": conflicts, "ex_dates_missing_from_official_pillar": missing, "uncheckable": uncheckable}

def _compact_provenance(context):
    """Lossless document metadata dictionary; field locators and citations stay local."""
    documents, urls = {}, {}
    document_keys = {'file', 'schema', 'input_sha256', 'generated_by', 'conversation_url', 'research_provenance'}
    def project(value):
        if isinstance(value, list):
            return [project(v) for v in value]
        if isinstance(value, str) and value.startswith(('https://', 'http://')):
            reference = sha(encoded(value))[:16]
            if reference in urls and urls[reference] != value:
                raise ValueError('SOURCE_ATTRIBUTION_IDENTITY_CONFLICT')
            urls[reference] = value
            return {'source_ref': reference}
        if not isinstance(value, dict):
            return value
        result = {}
        for key, item in value.items():
            if key == 'provenance' and isinstance(item, dict):
                shared = {k: v for k, v in item.items() if k in document_keys}
                reference = sha(encoded(shared))[:16]
                if reference in documents and documents[reference] != shared:
                    raise ValueError('PROVENANCE_IDENTITY_CONFLICT')
                documents[reference] = shared
                result[key] = {**{k: v for k, v in item.items() if k not in document_keys}, 'document_ref': reference}
            else:
                result[key] = project(item)
        return result
    result = project(context)
    result['document_provenance'] = dict(sorted(documents.items()))
    result['source_attribution'] = dict(sorted(urls.items()))
    result['projection'] = 'LOSSLESS_DOCUMENT_PROVENANCE_DICTIONARY_V1'
    return result


def expand_context(context):
    """Hydrate existing private consumer interfaces; reject broken reference bindings."""
    documents = context.get('document_provenance', {})
    urls = context.get('source_attribution', {})
    for reference, url in urls.items():
        if sha(encoded(url))[:16] != reference:
            raise ValueError('SOURCE_ATTRIBUTION_REFERENCE_INVALID')
    for reference, document in documents.items():
        if sha(encoded(document))[:16] != reference:
            raise ValueError('PROVENANCE_REFERENCE_INVALID')
    def expand(value):
        if isinstance(value, list):
            return [expand(v) for v in value]
        if not isinstance(value, dict):
            return value
        if set(value) == {'source_ref'}:
            if value['source_ref'] not in urls:
                raise ValueError('SOURCE_ATTRIBUTION_REFERENCE_INVALID')
            return urls[value['source_ref']]
        result = {}
        for key, item in value.items():
            if key == 'provenance' and isinstance(item, dict) and 'document_ref' in item:
                reference = item['document_ref']
                if reference not in documents or set(documents[reference]) & (set(item) - {'document_ref'}):
                    raise ValueError('PROVENANCE_REFERENCE_INVALID')
                result[key] = {**documents[reference], **{k: v for k, v in item.items() if k != 'document_ref'}}
            else:
                result[key] = expand(item)
        return result
    return expand({k: v for k, v in context.items() if k not in ('document_provenance', 'source_attribution', 'projection')})


def build_context(rows, *, snapshot_sha256, as_of, prices=None, price_session=None, surface="LOCAL", research_conflicts=()):
    if surface not in {"LOCAL", "PRIVATE_CONSUMER", "PRIVATE_AI_HANDOFF"}:
        return {"contract_version": CONTRACT, "tier": TIER, "PUBLIC": "DENY", "status": "WITHHELD"}
    rows = sorted(rows, key=lambda row: row['observation_id'])
    context = {"contract_version": CONTRACT, "tier": TIER, "PUBLIC": "DENY", "labels": LABELS,
        "is_actionable": False, "snapshot_sha256": snapshot_sha256, "as_of": as_of,
        "attachment_role": "POST_SESSION_CURRENT_RESEARCH", "sealed_session_evidence": False,
        "forward_valuation": forward_consensus(rows, prices or {}, as_of=as_of, price_session=price_session or as_of),
        "bank_kpi_research": [r for r in rows if r["kind"] == "bank_kpi"],
        "corporate_action_research": [r for r in rows if r["kind"] in {"corporate_action", "current_shares", "pending_corporate_action"}],
        "statement_reading_research": [r for r in rows if r["kind"] == "official_statement_reading"]}
    selected = set()
    def identifiers(value):
        if isinstance(value, dict):
            if 'observation_id' in value:
                selected.add(value['observation_id'])
            for item in value.values(): identifiers(item)
        elif isinstance(value, list):
            for item in value: identifiers(item)
    identifiers(context)
    omitted = [{'observation_id': r['observation_id'], 'kind': r['kind'],
                'reason': 'SUPERSEDED_BROKER_VINTAGE' if r['kind'] == 'broker_forecast' else 'NO_CONTEXT_CONSUMER'}
               for r in sorted(rows, key=lambda r: r['observation_id']) if r['observation_id'] not in selected]
    context['coverage'] = {'retained_observations': len(rows), 'selected_observations': len(selected),
        'omitted_observations': len(omitted), 'omitted': omitted,
        'retained_tickers': len({r['ticker'] for r in rows if r.get('ticker')}),
        'selected_tickers': len({r['ticker'] for r in rows if r.get('ticker') and r['observation_id'] in selected})}
    if research_conflicts:
        context['research_conflicts'] = list(research_conflicts)
    if len(encoded(context)) + 86 > MAX_BYTES:
        context = _compact_provenance(context)
    context["context_sha256"] = sha(encoded(context))
    if len(encoded(context)) > MAX_BYTES:
        raise ValueError("EXTERNAL_CONTEXT_SIZE_CAP")
    return context

def load_context(*, as_of, prices=None, price_session=None, pin_path=None):
    pin = json.loads(Path(pin_path or ROOT / "config/external_research_snapshot.json").read_bytes())
    if (price_session or as_of) < pin["first_eligible_session"]:
        raise ValueError("EXTERNAL_RESEARCH_SESSION_INELIGIBLE")
    rows, digest = load_snapshot(pin_path)
    target = Path(pin_path or ROOT / 'config/external_research_snapshot.json').parent.parent / pin['relative_path']
    manifest = json.loads((target / 'manifest.json').read_bytes())
    return build_context(rows, snapshot_sha256=digest, as_of=as_of, prices=prices, price_session=price_session,
                         research_conflicts=manifest.get('research_conflicts', ()))


def prices_from_valuation_records(records, *, session):
    prices = {}
    for ticker, record in records.items():
        price = record.get("price_input") or {}
        if (price.get("status") == "PRICE_READY" and price.get("currency") == "VND"
                and price.get("price_unit") == "vnd_per_share" and price.get("session") == session
                and price.get("source_snapshot_identity")):
            prices[ticker] = {"value": price["value"], "unit": "VND/share", "session": session,
                              "source_identity": price["source_snapshot_identity"]}
    return prices


def attach_private_context(records, context):
    """Add research next to computed features; do not mutate method/feature selections."""
    context = expand_context(context)
    for ticker, record in records.items():
        forward = context["forward_valuation"]
        cohorts = [r for r in forward["records"] if r["ticker"] == ticker]
        blocks = [r for r in forward["blocked"] if r["ticker"] == ticker]
        if cohorts or blocks:
            record.setdefault("research_method_families", {})[FAMILY] = {
                **{k: v for k, v in forward.items() if k not in {"records", "blocked"}},
                "records": cohorts, "blocked": blocks}
        kpis = [r for r in context["bank_kpi_research"] if r["ticker"] == ticker]
        if kpis:
            record["bank_kpi_research_context"] = {"tier": TIER, "PUBLIC": "DENY",
                "labels": ["THIRD_PARTY_REPORTED", *LABELS], "computed": False,
                "observations": kpis, "snapshot_sha256": context["snapshot_sha256"]}


def review_parent_mappings(candidate_path=None):
    """Compare cited W1 parent formulas to the importer; disagreement never activates aliases."""
    from stocklookup_core.financial import vietstock_owner_export_import as importer
    from stocklookup_core.financial.structured_financial_research_input import _FLOW_LABELS
    table = json.loads(Path(candidate_path or ROOT / "config/sector_line_mapping_candidates_v1.json").read_bytes())
    checked, disagreements = [], []
    for rule in table["rules"]:
        validate(rule, MAPPING)
        if rule["citation"] == "UNVERIFIED" or rule["sector"] not in {"BANK", "SECURITIES"}:
            continue
        field = rule["canonical_field"]
        if field == "net_income_attributable_to_parent" and rule["derivation"]:
            if rule["sector"] == "BANK":
                labels = [label for metric, _, label in _FLOW_LABELS["BANK_STATEMENT"] if metric == "parent_profit_after_tax"]
                agrees = rule["derivation"].replace(" ", "") == "XIII-XIV" and any("XIII-XIV" in label for label in labels)
            else:
                def metric(code, label):
                    return importer._metric({"statement_family": "securities", "statement": "IS",
                                             "printed_ms_code": code, "item": label})
                agrees = (rule["derivation"].replace(" ", "") == "200-203"
                    and metric("200", "Lợi nhuận kế toán sau thuế TNDN (90-100)") == "group_profit_after_tax"
                    and metric("203", "Lợi nhuận thuần phân bổ cho lợi ích cổ đông không kiểm soát") == "noncontrolling_profit"
                    and metric("201", "Lợi nhuận sau thuế phân bổ cho chủ sở hữu") is None)
            checked.append({"sector": rule["sector"], "field": field, "formula": rule["derivation"],
                            "agrees": agrees, "citation": rule["citation"]})
        elif rule["sector"] == "SECURITIES" and field == "total_equity":
            actual = importer._metric({"statement_family": "securities", "statement": "BS",
                                        "printed_ms_code": rule["line_code"], "item": rule["vn_label"]})
            if actual != "total_equity":
                disagreements.append({"sector": "SECURITIES", "field": field, "candidate_code": rule["line_code"],
                    "importer_code": "410", "candidate_result": actual, "citation": rule["citation"],
                    "resolution": "REVIEW_REQUIRED_NO_AUTOMATIC_MAPPING_CHANGE"})
    return {"review_status": "REVIEWED_CANDIDATE_NOT_ACTIVATED", "parent_earnings_checks": checked,
            "disagreements": disagreements}
