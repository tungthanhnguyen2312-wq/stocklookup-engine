"""Sequential offline Golden/holdout scoring and bounded OCR preparation."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import golden_benchmark_engine_runner as runner
from stocklookup_core.financial import statement_line_generalization as generalized
import _golden_benchmark as gb

FIXTURES = ROOT / "tests/fixtures/financial_mapping_holdout"
DEFAULT_MANIFEST = FIXTURES / "heldout_manifest.json"
DEFAULT_TEMPLATE = FIXTURES / "labels_TEMPLATE.json"
CACHE = "phase2b_engine_ocr_cache/v1"
VERDICTS = {"PASS": "correct", "FAIL_MISSING": "missing", "FAIL_VALUE": "wrong",
            "FAIL_FABRICATED": "fabricated", "FAIL_SOURCE_DOCUMENT": "wrong"}


def materialization_id(sha, pages):
    payload = json.dumps({"document_sha256": sha, "pages": pages}, ensure_ascii=False,
                         sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode()).hexdigest()


def checked_cache(path, sha):
    data = gb.load(path)
    if data["contract"] != CACHE or data["file"] != path.stem or not data["pages"]:
        raise ValueError(f"CACHE_IDENTITY:{path}")
    pages = {}
    for key, mat in data["pages"].items():
        number = int(key)
        if (str(number) != key or number < 1 or mat["document_sha256"] != sha
                or mat["contract_version"] != "official_financial_ocr_table_evidence/v1"
                or len(mat["pages"]) != 1):
            raise ValueError(f"CACHE_HASH_OR_PAGE:{path}:{key}")
        page = mat["pages"][0]
        # Phase 2 native-fallback caches predate per-page materialization IDs.
        if "materialization_id" in mat or page["route"] != "UNQUALIFIED_NATIVE_TSV_OCR":
            if mat.get("materialization_id") != materialization_id(sha, mat["pages"]):
                raise ValueError(f"CACHE_CONTENT_HASH:{path}:{key}")
        image = page.get("source_image_evidence", {})
        if page["page_number"] != number or (page.get("ocr_derived_text_evidence") and
                (image.get("source_page") != number or image.get("document_sha256") != sha)):
            raise ValueError(f"CACHE_PAGE_BINDING:{path}:{key}")
        pages[number] = page
    return pages


def native_gaps(native, cached):
    """Only assess pages selected for statement OCR and routed back to native."""
    gaps = {}
    for n, page in cached.items():
        if page["route"] != "NATIVE_TEXT_AVAILABLE_USE_NATIVE_PATH" or page.get("ocr_derived_text_evidence"):
            continue
        text = native[n]
        body = generalized.base.fold(text)
        if (body and not generalized._forms(body) and not generalized._titles(body)
                and not any(anchor in body for spec in generalized.base.LINE_SPECS["DN"].values()
                            for anchor in spec.anchors)
                and not any(generalized._structured(text, kind) for kind in generalized.FORM)):
            gaps[n] = "NATIVE_TEXT_UNUSABLE_OCR_REQUIRED"
    return gaps


def ocr_jobs(plan, manifest_path=DEFAULT_MANIFEST):
    manifest = gb.load(manifest_path)
    allowed = {d["path"]: d["sha256"] for d in manifest["documents"] if d["layout_class"] == "scan"}
    jobs = defaultdict(list)
    for line in plan.read_text("utf8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        name, page = line.split("\t")
        n = int(page)
        if name not in allowed or n < 1 or n in jobs[name] or len(jobs[name]) >= 3:
            raise ValueError("INVALID_OCR_PLAN")
        jobs[name].append(n)
    if not 0 < sum(map(len, jobs.values())) <= 24:
        raise ValueError("NEED_1_TO_24_EVIDENCED_PAGES")
    return {name: (allowed[name], numbers) for name, numbers in jobs.items()}


def prepare_ocr(plan, sources, cache, manifest_path=DEFAULT_MANIFEST):
    from stocklookup_core.financial.official_financial_ocr_table_evidence import materialize_tsv_pages
    jobs = ocr_jobs(plan, manifest_path)
    cache.mkdir(parents=True, exist_ok=True)
    for name, (digest, numbers) in jobs.items():
        filename = Path(name).name
        dest = cache / (filename + ".json")
        record = dict(relative_path=name, sha256=digest, document_id=filename)
        if not dest.exists():
            pages = {}
            for n in numbers:
                pages[str(n)] = materialize_tsv_pages(record, evidence_root=sources, pages=[n],
                                                      detect_orientation=True)
            with dest.open("x", encoding="utf8") as handle:
                json.dump(dict(contract=CACHE, file=filename, pages=pages), handle, ensure_ascii=False)
        cached = checked_cache(dest, digest)
        if set(cached) != set(numbers):
            raise ValueError("DIFFERENT_EXISTING_PLAN")
        if any(p["route"] == "NATIVE_TEXT_AVAILABLE_USE_NATIVE_PATH" for p in cached.values()):
            source = sources / name
            # PDF identity is binary. The benchmark JSON helper normalizes CRLF.
            if hashlib.sha256(source.read_bytes()).hexdigest() != digest:
                raise ValueError("SOURCE_HASH_MISMATCH")
            for n, reason in native_gaps(runner.document_pages(source, None), cached).items():
                print(f"{filename}\t{n}\t{reason}", file=sys.stderr)


def validate(benchmark, template_path=DEFAULT_TEMPLATE, manifest_path=DEFAULT_MANIFEST):
    problems = gb.validate(benchmark)
    if problems or not benchmark["records"]:
        raise ValueError(f"INVALID_OR_PENDING_LABELS:{problems[:3]}")
    files = benchmark["source_files"]
    if len({r["sha256"] for r in files}) != len(files):
        raise ValueError("DUPLICATE_SOURCE_SHA")
    for row in files:
        path = Path(row["file"])
        if path.anchor or ".." in path.parts:
            raise ValueError("NON_RELATIVE_SOURCE")
    if len({Path(r["file"]).name for r in files}) != len(files):
        raise ValueError("AMBIGUOUS_CACHE_NAME")
    template = gb.load(template_path)
    manifest = {d["sha256"]: d for d in gb.load(manifest_path)["documents"]}
    if manifest_path != DEFAULT_MANIFEST or template_path != DEFAULT_TEMPLATE:
        def identities(rows):
            return sorted((r["file"], r["sha256"]) for r in rows)
        expected_files = sorted((d["path"], sha) for sha, d in manifest.items())
        if identities(template["source_files"]) != expected_files or identities(files) != expected_files:
            raise ValueError("HELDOUT_SOURCE_SET_CHANGED")
    heldout = {r["sha256"] for r in template["source_files"]}
    if any(r["sha256"] in heldout for r in files):
        def queries(rows):
            return sorted((r["record_id"], r["field"], r["source"]["file_sha256"]) for r in rows)
        # Every pre-registered query is either labelled or explicitly excluded with a reason;
        # exclusions are reported as UNLABELED (never scored, never silently dropped).
        excluded = benchmark.get("excluded_queries", [])
        if any(not isinstance(e, dict) or not str(e.get("reason", "")).strip() for e in excluded):
            raise ValueError("HELDOUT_EXCLUSION_REASON_REQUIRED")
        excluded_ids = {e.get("record_id") for e in excluded}
        expected = [q for q in queries(template["records"]) if q[0] not in excluded_ids]
        if (queries(benchmark["records"]) != expected
                or not excluded_ids <= {r["record_id"] for r in template["records"]}
                or excluded_ids & {r["record_id"] for r in benchmark["records"]}):
            raise ValueError("HELDOUT_QUERY_SET_CHANGED")
    return manifest


def entity_counts(docs, manifest):
    classes = defaultdict(lambda: Counter(dict.fromkeys(VERDICTS.values(), 0)))
    for doc in docs:
        classes[manifest[doc["sha256"]]["form_family"]].update(doc["counts"])
    return classes


class Observer:
    """Adapter scoped to one sequential runner invocation."""
    recognize_form_family = staticmethod(generalized.recognize_form_family)

    def __init__(self, positioned, period):
        self.positioned = positioned
        self.period = period
        self.native_words = {}
        self.diagnostics = {}

    def __getattr__(self, name):
        return getattr(generalized.base, name)

    def observe_statement_field(self, pages, **kwargs):
        return generalized.observe_statement_field(pages, positioned=self.positioned,
                                                    diagnostics=self.diagnostics.setdefault(self.period, {}),
                                                   period=self.period, native_words=self.native_words, **kwargs)


def score(benchmark_path, sources, cache, engine, manifest_path=DEFAULT_MANIFEST,
          template_path=DEFAULT_TEMPLATE):
    benchmark = gb.load(benchmark_path)
    manifest = validate(benchmark, template_path, manifest_path)
    sha = gb.file_sha256(benchmark_path)
    groups = defaultdict(list)
    for r in benchmark["records"]:
        groups[r["source"]["file"]].append(r)
    empty = Counter(dict.fromkeys(VERDICTS.values(), 0))
    totals = empty.copy()
    breakdown = defaultdict(empty.copy)
    docs = []
    native_reader = runner.document_pages
    original_kind = runner.period_kind
    for name, records in sorted(groups.items()):
        start = perf_counter()
        digest = records[0]["source"]["file_sha256"]
        filename = Path(name).name
        cached = cache / (filename + ".json") if cache else None
        positioned = checked_cache(cached, digest) if cached and cached.is_file() else {}
        cache_sha = hashlib.sha256(cached.read_bytes()).hexdigest() if positioned else None
        stages = {"cache_check": perf_counter() - start}
        native = {}
        page_status = {}

        def read(path, _cache):
            before = perf_counter()
            native.update(native_reader(path, None))
            pages = native.copy()
            for n, page in positioned.items():
                if n not in pages:
                    raise ValueError("CACHE_PAGE_OUT_OF_RANGE")
                if page.get("ocr_derived_text_evidence"):
                    pages[n] = "\n".join(generalized.base.ocr_page_lines(page))
            page_status.update(native_gaps(native, positioned))
            if engine == "generalized":
                for n in page_status:
                    pages[n] = ""
                if any(r["period"].startswith("H1/") for r in records):
                    candidates = generalized.base.classify_statement_pages(native)
                    numbers = set(candidates["IS"] + candidates["CF"]) - positioned.keys()
                    if numbers:
                        import fitz
                        with fitz.open(path) as document:
                            for n in numbers:
                                observer.native_words[n] = document[n-1].get_text("words", sort=False)
            stages["read_and_overlay"] = perf_counter() - before
            return pages

        observer = Observer(positioned, "")
        def kind(period, field):
            observer.period = period
            if period.startswith("H1/") and field not in runner.INSTANT_FIELDS:
                return generalized.base.PERIOD_YEAR_TO_DATE
            return original_kind(period, field)

        query = {"records": [{k: r[k] for k in ("record_id", "period", "field")} |
                             {"source": {"file": name, "file_sha256": digest}} for r in records]}
        before = perf_counter()
        with patch.object(runner, "document_pages", read), patch.object(runner, "period_kind", kind), \
                patch.object(runner, "lines", observer if engine == "generalized" else generalized.base):
            result = runner.run(query, sources=sources, ocr_cache=None, benchmark_sha256=sha)
        stages["verify_and_observe"] = perf_counter() - before - stages["read_and_overlay"]
        before = perf_counter()
        cmp = gb.compare({"records": records}, result, benchmark_sha256=sha)
        stages["compare"] = perf_counter() - before
        seconds = perf_counter() - start
        family = result["diagnostics"][name]["family"] or "UNKNOWN"
        layout = manifest.get(digest, {}).get("layout_class")
        if not layout:
            if positioned:
                layout = "scan" if all(p["route"] == "IMAGE_ONLY_TSV_OCR" for p in positioned.values()) else "text"
            else:
                layout = "text" if any(t.strip() for t in native.values()) else "scan"
        counts = Counter(VERDICTS[v] for v in cmp["verdicts"].values())
        for key in (family, layout, f"{family}/{layout}"):
            breakdown[key].update(counts)
        totals.update(counts)
        docs.append(dict(file=name, sha256=digest, family=family, layout_class=layout, seconds=seconds,
                         stages_seconds=stages, cache_pages=sorted(positioned), cache_sha256=cache_sha,
                         observed=len(result["observations"]), counts={k: counts[k] for k in totals},
                         page_status=page_status, verdicts=cmp["verdicts"],
                         needs_review=bool(page_status) or not cmp["all_pass"]))
        if engine == "generalized":
            docs[-1]["diagnostics_by_period"] = observer.diagnostics
    times = sorted(d["seconds"] for d in docs)
    complete = sum(not d["needs_review"] for d in docs)
    return dict(engine=engine, benchmark_sha256=sha, baseline_identity=runner.engine_source_identity(),
                wrapper_sha256=gb.file_sha256(Path(__file__)),
                generalized_sha256=gb.file_sha256(Path(generalized.__file__)) if engine == "generalized" else None,
                docs_processed=len(docs), docs_with_observations=sum(d["observed"] > 0 for d in docs),
                docs_all_pass=complete, fields=totals, by_family_and_layout=breakdown,
                **({"by_entity_class": entity_counts(docs, manifest)} if manifest_path != DEFAULT_MANIFEST else {}),
                median_seconds_per_pdf=statistics.median(times), p95_seconds_per_pdf=times[math.ceil(.95*len(times))-1],
                pdf_per_hour=3600*len(times)/sum(times), share_needing_ai_or_human=(len(docs)-complete)/len(docs),
                ai_share=None, human_share=None, documents=docs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--benchmark", type=Path, default=gb.BENCHMARK_PATH)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--template", type=Path, default=DEFAULT_TEMPLATE)
    parser.add_argument("--sources", type=Path, required=True)
    parser.add_argument("--ocr-cache", type=Path)
    parser.add_argument("--engine", choices=("baseline", "generalized"), default="baseline")
    parser.add_argument("--prepare-ocr", type=Path, metavar="PLAN")
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    if args.prepare_ocr:
        if not args.ocr_cache:
            parser.error("--prepare-ocr requires --ocr-cache")
        prepare_ocr(args.prepare_ocr, args.sources, args.ocr_cache, args.manifest.resolve())
        return
    report = score(args.benchmark, args.sources, args.ocr_cache, args.engine,
                   args.manifest.resolve(), args.template.resolve())
    output = json.dumps(report, indent=2)
    if args.report:
        args.report.write_text(output + "\n", encoding="utf8")
    else:
        print(output)


if __name__ == "__main__":
    main()
