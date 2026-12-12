"""Synthetic annual observations only."""
import json
import unittest

from stocklookup_core.decision import fy_opportunity_discovery as fy
from stocklookup_core.decision import vowner_fy_cash_quality as cash
from stocklookup_core.decision.opportunity_thesis_delta import PRIVATE, compare_opportunity_snapshots
from tools import compare_opportunity_snapshots as runner


def snapshot(*, year=2025, unit="1 VND", profit=12, cfo=10, prior=10, paid=-6, ticker="AAA"):
    data = []
    for period in (year - 1, year):
        values = dict(parent_pat=profit if period == year else prior,
                      cfo=cfo if period == year else 10, short=3, long=4, reported_capex=-5,
                      ms36=paid if period == year else -12, total_equity=90, nci=0)
        for name, value in values.items():
            metric, code = cash.LINES[name]
            data.append(dict(metric=metric, printed_ms_code=code, period_year=period, unit=unit,
                             period_kind="FY", period_basis="cumulative_ytd", audit_status="Kiểm toán",
                             value=value, is_blank=value is None, observation_id=f"{period}-{name}"))
    report = dict(schema="vowner_fy_cash_quality/1", surface="LOCAL", snapshot_identity="fixture",
                  authority="display", tier="research", source_class="synthetic", attribution="fixture",
                  distribution_boundary=PRIVATE, knowledge_clock="fixture", basis="fixture",
                  rows=[cash._ticker(ticker, "corporate", {"bank"}, data)])
    return fy.build_fy_opportunity_discovery(report, year=year)


def change(a, b, lens=fy.GROWTH):
    result = compare_opportunity_snapshots(b, previous=a)
    return next(r for r in result["rows"] if r["lens"] == lens)


class DeltaTests(unittest.TestCase):
    def test_baseline_and_union(self):
        base = compare_opportunity_snapshots(snapshot())
        self.assertEqual(base["status"], "BASELINE_ESTABLISHED")
        self.assertTrue(all(r["before"] is None and r["status"] == base["status"] for r in base["rows"]))
        result = compare_opportunity_snapshots(snapshot(ticker="BBB"), previous=snapshot())
        self.assertEqual([(r["ticker"], r["status"]) for r in result["rows"][:2]],
                         [("AAA", "EVIDENCE_LOST"), ("BBB", "NEWLY_EVALUABLE")])

    def test_crossings(self):
        a, b = snapshot(cfo=9), snapshot()
        row = change(a, b)
        self.assertEqual(row["status"], "NEW_MATCH")
        self.assertEqual(row["changed_clauses"], [
            dict(clause="CFO không giảm", before=False, after=True)])
        self.assertEqual(change(b, a)["status"], "LOST_MATCH")
        self.assertEqual(change(a, a)["status"], "STILL_NOT_MATCH")
        self.assertEqual(change(b, snapshot(profit=13))["status"], "STILL_MATCH")
        self.assertEqual(change(b, a, fy.CONVERSION)["status"], "NEW_MATCH")
        self.assertEqual(change(b, snapshot(paid=-11), fy.PRESSURE)["changed_clauses"][0]["clause"],
                         "FY2025.DISTRIBUTION_EXCEEDS_CFO")

    def test_missing_cash_and_recovery(self):
        a, b = snapshot(prior=0), snapshot(prior=0, cfo=None)
        self.assertEqual(change(a, b)["status"], "EVIDENCE_LOST")
        self.assertEqual(change(b, a)["status"], "NEWLY_EVALUABLE")
        self.assertEqual(change(a, b, fy.RECOVERY)["status"], "STILL_MATCH")

    def test_basis_overrides_crossing(self):
        a = snapshot()
        for key, b in [("units", snapshot(unit="1 USD")), ("fiscal_years", snapshot(year=2026)),
                       ("basis", dict(snapshot(), basis="revised"))]:
            row = change(a, b)
            self.assertEqual(row["status"], "BASIS_CHANGED")
            self.assertIn(key, row["basis_changes"])
        b = json.loads(json.dumps(snapshot(cfo=9)))
        cells = b["lenses"][fy.GROWTH]["rows"][0]["operands"]["FY2025"]
        x, y = cells["cfo"], cells["parent_pat"]
        x["observation_ids"], y["observation_ids"] = y["observation_ids"], x["observation_ids"]
        self.assertEqual(change(a, b)["status"], "BASIS_CHANGED")
        self.assertEqual(change(a, b)["basis_changes"], ["observation_ids"])

    def test_refusals(self):
        a = snapshot()
        with self.assertRaisesRegex(ValueError, "RULE_VERSION_MISMATCH"):
            change(a, dict(a, rule_version="other"))
        for b in (dict(a, surface="PUBLIC"), dict(a, snapshot_identity=""),
                  dict(a, distribution_boundary="other"), dict(a, lenses={})):
            with self.assertRaises(ValueError):
                change(a, b)
        b = snapshot()
        b["lenses"][fy.GROWTH]["rows"] *= 2
        with self.assertRaises(ValueError):
            change(a, b)

    def test_markdown(self):
        result = compare_opportunity_snapshots(snapshot(), previous=snapshot(cfo=9))
        md = runner.summary(json.loads(json.dumps(result)))
        for phrase in ("Luận điểm thay đổi", "CFO=9", "CFO=10", "CFO không giảm", "FY2025"):
            self.assertIn(phrase, md)


def test_runner(tmp_path, monkeypatch):
    import pytest

    monkeypatch.setenv("STOCK_LOOKUP_RUNTIME_ROOT", str(tmp_path / "runtime"))
    current = tmp_path / "current.json"
    current.write_text(json.dumps(snapshot()), encoding="utf-8")
    output = tmp_path / "private"
    args = ["--current", str(current), "--output-dir", str(output)]
    runner.main(args)
    path = output / "opportunity_thesis_delta.json"
    assert json.loads(path.read_text(encoding="utf-8"))["status"] == "BASELINE_ESTABLISHED"
    assert (output / "opportunity_thesis_delta.md").exists()
    with pytest.raises(SystemExit):
        runner.main(args)
