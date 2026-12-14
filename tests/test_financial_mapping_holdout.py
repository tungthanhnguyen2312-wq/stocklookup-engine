import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools import financial_mapping_holdout_benchmark as bench


class FixtureSelectionTests(unittest.TestCase):
    folder = bench.FIXTURES / "v2"
    manifest = folder / "heldout_v2_manifest.json"
    template = folder / "labels_v2_TEMPLATE.json"
    plan = folder / "PAGES_TO_OCR_v2.txt"

    def test_v1_defaults(self):
        manifest = bench.FIXTURES / "heldout_manifest.json"
        template = bench.FIXTURES / "labels_TEMPLATE.json"
        labels = bench.gb.load(bench.FIXTURES / "labels_v1.json")
        self.assertEqual(bench.validate(labels), bench.validate(labels, template, manifest))
        plan = bench.FIXTURES / "PAGES_TO_OCR_v1.txt"
        self.assertEqual(bench.ocr_jobs(plan), bench.ocr_jobs(plan, manifest))
        with patch("sys.argv", ["bench", "--sources", ".", "--prepare-ocr", str(plan),
                                "--ocr-cache", "cache"]), patch.object(bench, "prepare_ocr") as prepare:
            bench.main()
            prepare.assert_called_once_with(plan, Path("."), Path("cache"), manifest)

    def test_v2_queries_and_plan(self):
        docs = bench.gb.load(self.manifest)["documents"]
        labels = bench.gb.load(self.template)
        jobs = bench.ocr_jobs(self.plan, self.manifest)
        expected = {"DGC": [8, 9, 10], "DPM": [10, 11, 12], "GMD": [9, 10, 11],
                    "MBB": [11, 13, 14], "VND": [11, 15, 16]}
        self.assertEqual(len(docs), 7)
        self.assertEqual(len(jobs), 5)
        self.assertEqual(len(labels["records"]), 25)
        self.assertEqual(labels["source_files"], [dict(file=d["path"], sha256=d["sha256"]) for d in docs])
        for d in docs:
            issuer = d["issuer"]
            if issuer in expected:
                self.assertEqual(jobs[d["path"]], (d["sha256"], expected[issuer]))
                self.assertEqual(list(d["candidate_pages"].values()), expected[issuer])
            fields = {"total_equity", "npat", "cfo"}
            if issuer in {"DGC", "DPM", "GMD", "REE"}:
                fields.add("net_revenue")
            rows = [r for r in labels["records"] if r["issuer"] == issuer]
            self.assertEqual({r["field"] for r in rows}, fields)
            for r in rows:
                self.assertEqual(r["record_id"], "|".join([issuer, d["period"], r["field"]]))
                self.assertEqual(r["source"]["file_sha256"], d["sha256"])
                self.assertEqual(r["source"]["file"], d["path"])
                self.assertEqual(r["verification"]["status"], "PENDING_INDEPENDENT_LABEL")
                self.assertIsNone(r["value_base_unit"])
        with self.assertRaisesRegex(ValueError, "PENDING"):
            bench.validate(labels, self.template, self.manifest)
        # Isolate query registration from the independent value verification gate.
        with patch.object(bench.gb, "validate", return_value=[]):
            manifest = bench.validate(labels, self.template, self.manifest)
            counts = bench.entity_counts([dict(sha256=d["sha256"], family="UNKNOWN",
                                                counts={"missing": 1}) for d in docs], manifest)
            self.assertEqual({k: v["missing"] for k, v in counts.items()},
                             {"DN": 4, "CTCK": 1, "TCTD": 1, "BH": 1})
            labels["records"].pop()
            with self.assertRaisesRegex(ValueError, "HELDOUT_QUERY_SET_CHANGED"):
                bench.validate(labels, self.template, self.manifest)
            with self.assertRaisesRegex(ValueError, "HELDOUT_SOURCE_SET_CHANGED"):
                bench.validate(labels, bench.DEFAULT_TEMPLATE, self.manifest)

    def test_plan_limits_and_layout(self):
        docs = {d["issuer"]: d for d in bench.gb.load(self.manifest)["documents"]}
        with tempfile.TemporaryDirectory() as tmp:
            plan = Path(tmp) / "plan.txt"
            for issuer, page in (("REE", 9), ("BVH", 303), ("DGC", 11)):
                extra = f"{docs[issuer]['path']}\t{page}\n"
                plan.write_text(self.plan.read_text("utf8") + extra, encoding="utf8")
                with self.assertRaisesRegex(ValueError, "INVALID_OCR_PLAN"):
                    bench.ocr_jobs(plan, self.manifest)
            synthetic = [dict(path=f"{i}.pdf", layout_class="scan", sha256=str(i)) for i in range(9)]
            lines = [f"{d['path']}\t{n}\n" for d in synthetic for n in (1, 2, 3)]
            with patch.object(bench.gb, "load", return_value={"documents": synthetic}):
                plan.write_text("".join(lines[:25]), encoding="utf8")
                with self.assertRaisesRegex(ValueError, "NEED_1_TO_24"):
                    bench.ocr_jobs(plan)


class HoldoutTests(unittest.TestCase):
    def test_native_statement_routing(self):
        stamp = "Van ban duoc tai len he thong eoffice. So dinh danh 12/2026"
        native = {1: stamp, 2: stamp + "\nBao cao luu chuyen tien te", 3: stamp,
                  4: "10 Doanh thu thuan 100.000 200.000", 5: stamp}
        cached = {n: dict(route="NATIVE_TEXT_AVAILABLE_USE_NATIVE_PATH") for n in range(1, 5)}
        cached[3] = dict(route="IMAGE_ONLY_TSV_OCR", ocr_derived_text_evidence={"tokens": [{}]})
        self.assertEqual(bench.native_gaps(native, cached), {1: "NATIVE_TEXT_UNUSABLE_OCR_REQUIRED"})

    def test_freeze(self):
        docs = bench.gb.load(bench.FIXTURES / "heldout_manifest.json")["documents"]
        labels = bench.gb.load(bench.FIXTURES / "labels_TEMPLATE.json")
        golden = bench.gb.load()
        self.assertEqual(len(docs), 10)
        self.assertEqual(len({d["sha256"] for d in docs}), 10)
        self.assertTrue(set(labels["issuers"]).isdisjoint(golden["issuers"]))
        self.assertTrue({d["sha256"] for d in docs}.isdisjoint(f["sha256"] for f in golden["source_files"]))
        self.assertEqual(len(labels["records"]), 40)
        for d in docs:
            rows = [r for r in labels["records"] if r["source"]["file"] == d["path"]]
            self.assertEqual({r["field"] for r in rows}, bench.generalized.TARGETS)
            for row in rows:
                self.assertEqual(row["source"]["file_sha256"], d["sha256"])
                self.assertEqual(row["verification"]["status"], "PENDING_INDEPENDENT_LABEL")
                self.assertIsNone(row["value_base_unit"])
            self.assertLessEqual(len(d["candidate_pages"]), 3)
        with self.assertRaisesRegex(ValueError, "PENDING"):
            bench.validate(labels)
        plan = (bench.FIXTURES / "PAGES_TO_OCR.txt").read_text("utf8")
        self.assertLessEqual(sum(bool(s) and not s.startswith("#") for s in plan.splitlines()), 24)

    def test_duplicate_sha(self):
        golden = bench.gb.load()
        golden["source_files"].append(dict(file="duplicate.pdf", sha256=golden["source_files"][0]["sha256"]))
        with self.assertRaisesRegex(ValueError, "DUPLICATE_SOURCE_SHA"):
            bench.validate(golden)

    def test_cache(self):
        sha = "a"*64
        page = dict(page_number=1, route="IMAGE_ONLY_TSV_OCR", ocr_derived_text_evidence={"tokens": []},
                    source_image_evidence=dict(document_sha256=sha, source_page=1))
        mat = dict(contract_version="official_financial_ocr_table_evidence/v1", document_sha256=sha,
                   pages=[page], materialization_id=bench.materialization_id(sha, [page]))
        data = dict(contract=bench.CACHE, file="sample.pdf", pages={"1": mat})
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"sample.pdf.json"
            path.write_text(json.dumps(data))
            self.assertEqual(bench.checked_cache(path, sha), {1: page})
            with self.assertRaisesRegex(ValueError, "HASH"):
                bench.checked_cache(path, "b"*64)
            page["page_number"] = 2
            path.write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError, "CONTENT_HASH"):
                bench.checked_cache(path, sha)
            mat["materialization_id"] = bench.materialization_id(sha, [page])
            path.write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError, "PAGE_BINDING"):
                bench.checked_cache(path, sha)

    def test_runner_and_comparator(self):
        labels = bench.gb.load(bench.FIXTURES / "labels_TEMPLATE.json")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            records = []
            files = []
            for i in range(2):
                r = labels["records"][4*i+1]
                name = f"{i}.pdf"
                payload = name.encode()
                (root/name).write_bytes(payload)
                sha = hashlib.sha256(payload).hexdigest()
                files.append(dict(file=name, sha256=sha))
                r["source"].update(file=name, file_sha256=sha)
                r.update(value_state="PRINTED", value_as_printed="200.000", value_normalized="200000",
                         value_base_unit="200000", scale_factor=1, period="FY2025",
                         record_id=r["issuer"]+"|FY2025|net_revenue")
                r["verification"]["status"] = "DUAL_READ_AGREE"
                records.append(r)
            labels.update(records=records, source_files=files,
                          summary=dict(total_records=2, by_value_kind={"NUMERIC": 2},
                                       by_value_state={"PRINTED": 2}, by_verification_status={"DUAL_READ_AGREE": 2}))
            path = root/"labels.json"
            path.write_text(json.dumps(labels))
            sample = "B02-DN Bao cao ket qua hoat dong kinh doanh\nDon vi: VND\nNam 2025 Nam 2024\n10 Doanh thu thuan 200.000 100.000"
            noisy = sample.replace("B02-DN", "B O 2 ‐ D N")
            for engine, text, correct in (("baseline", sample, 1), ("generalized", sample, 1),
                                          ("baseline", noisy, 0), ("generalized", noisy, 1)):
                with patch.object(bench.runner, "document_pages", side_effect=[{1: text}, {1: ""}]):
                    report = bench.score(path, root, None, engine)
                self.assertEqual(report["docs_processed"], 2)
                self.assertEqual(report["fields"], dict(correct=correct, missing=2 - correct, wrong=0, fabricated=0))
                self.assertEqual(report["by_family_and_layout"]["UNKNOWN/scan"]["correct"], 0)
                self.assertEqual(report["share_needing_ai_or_human"], 1 - correct / 2)
                self.assertGreaterEqual(report["p95_seconds_per_pdf"], report["median_seconds_per_pdf"])
                self.assertIs(bench.runner.lines, bench.generalized.base)
