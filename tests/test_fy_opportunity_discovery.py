"""Synthetic P2 inputs only. No snapshot or rights files are read."""
import json
from unittest.mock import patch

import pytest

from stocklookup_core.decision import fy_opportunity_discovery as d
from stocklookup_core.decision import vowner_fy_cash_quality as p2
from tools import run_fy_opportunity_discovery as runner


def annual(year, unit="1 VND", **changes):
    values = dict(parent_pat=10, cfo=10, short=3, long=4, reported_capex=-5, ms36=-6,
                  total_equity=90, nci=0)
    values.update(changes)
    return [dict(metric=p2.LINES[key][0], printed_ms_code=p2.LINES[key][1],
                 period_year=year, unit=unit, period_kind="FY", period_basis="cumulative_ytd",
                 audit_status="Kiểm toán", value=value, is_blank=value is None,
                 observation_id=f"{year}-{key}") for key, value in values.items()]


def issuer(index, data, entity="corporate"):
    return p2._ticker(f"synthetic-{index}", entity, {"bank"}, data)


def report(*rows):
    return dict(schema="vowner_fy_cash_quality/1", surface="LOCAL", snapshot_identity="synthetic",
                authority="display", tier="research", source_class="synthetic", attribution="fixture",
                distribution_boundary="LOCAL_PRIVATE_ONLY_NO_GIT_NO_PUBLIC_PUBLISH",
                knowledge_clock="fixture", basis="fixture", rows=list(rows))


def evaluate(data, year=2025):
    payload = d.build_fy_opportunity_discovery(report(issuer(0, data)), year=year)
    return {key: group["rows"][0] for key, group in payload["lenses"].items()}


def test_independent_growth_and_debt_with_equal_positive_cash():
    rows = evaluate(annual(2024) + annual(2025, parent_pat=11, short=None, ms36=None))
    assert rows[d.GROWTH]["status"] == "PASS"
    assert rows[d.GROWTH]["observation_ids"] == [
        "2024-cfo", "2024-parent_pat", "2025-cfo", "2025-parent_pat"]
    assert rows[d.CONVERSION]["status"] == "FAIL"
    assert rows[d.DEBT]["status"] == rows[d.PRESSURE]["status"] == "INSUFFICIENT_DATA"
    assert rows[d.GROWTH]["diagnostics"]["FY2025"]["average_parent_roe"]["value"] == 11 / 90


@pytest.mark.parametrize("base,cash,confirmation", [(-1, None, "INSUFFICIENT_DATA"),
                                                    (0, 0, "FAIL"), (-2, 4, "PASS")])
def test_recovery_is_independent_of_cash(base, cash, confirmation):
    rows = evaluate(annual(2024, parent_pat=base) + annual(2025, cfo=cash))
    assert rows[d.RECOVERY]["status"] == "PASS"
    assert rows[d.RECOVERY]["cfo_confirmation"]["status"] == confirmation
    assert rows[d.GROWTH]["status"] == ("INSUFFICIENT_DATA" if cash is None else "FAIL")


def test_existing_flags_lineage_and_review_notes():
    rows = evaluate(annual(2024, ms36=-11) + annual(2025, parent_pat=12, cfo=8, short=5, ms36=-9))
    for lens in (d.CONVERSION, d.DEBT, d.PRESSURE, d.SHORTFALL):
        assert rows[lens]["status"] == "PASS"
        assert "SMALL_GROUP_DISTRIBUTION_VND" in rows[lens]["diagnostics"]["FY2025"]["notes"]
    assert "2024-reported_capex" in rows[d.SHORTFALL]["observation_ids"]
    assert "2025-long" in rows[d.DEBT]["observation_ids"]


def test_reconcile_matched_and_evaluable_counts_to_p2_flags():
    rows = [
        issuer(0, annual(2024, ms36=-11) + annual(2025, parent_pat=12, cfo=8, short=5, ms36=-9)),
        issuer(1, annual(2024) + annual(2025, short=None)),
        issuer(2, annual(2024, ms36=None) + annual(2025, cfo=0)),
        issuer(3, annual(2024, reported_capex=None) + annual(2025, parent_pat=None)),
    ]
    lenses = d.build_fy_opportunity_discovery(report(*rows))["lenses"]
    for lens, key, length in (
        (d.CONVERSION, "PAT_UP_CFO_DOWN", 1),
        (d.DEBT, "DEBT_UP_CFO_WEAK", 1),
        (d.PRESSURE, "DISTRIBUTION_EXCEEDS_CFO", 2),
        (d.SHORTFALL, "DISTRIBUTION_EXCEEDS_CFO_AFTER_CAPEX", 2),
    ):
        flags = [[y["flags"][key]["value"] for y in r["years"][-length:]] for r in rows]
        assert lenses[lens]["evaluable"] == sum(None not in pair for pair in flags)
        assert lenses[lens]["matched"] == sum(all(pair) for pair in flags)


def test_repeated_flags_require_two_evaluable_years():
    rows = evaluate(annual(2024) + annual(2025, ms36=-12))
    assert rows[d.PRESSURE]["status"] == "FAIL"
    assert rows[d.SHORTFALL]["status"] == "PASS"
    rows = evaluate(annual(2024, ms36=1) + annual(2025, ms36=-10))
    assert rows[d.PRESSURE]["status"] == rows[d.SHORTFALL]["status"] == "INSUFFICIENT_DATA"
    assert any("UNEXPECTED_OUTFLOW_SIGN" in r for r in rows[d.PRESSURE]["reasons"])
    rows = evaluate(annual(2024, reported_capex=None) + annual(2025))
    assert rows[d.PRESSURE]["status"] == "FAIL"
    assert rows[d.SHORTFALL]["status"] == "INSUFFICIENT_DATA"


@pytest.mark.parametrize("latest,reason", [
    ([], "MISSING_PERIOD"), (annual(2025, "unknown"), "UNKNOWN_UNIT"),
    (annual(2025, "1 USD"), "UNIT_MISMATCH"),
    (annual(2025) + annual(2025, "1 USD"), "AMBIGUOUS_UNIT"),
])
def test_no_substitution_of_older_pair(latest, reason):
    rows = evaluate(annual(2023) + annual(2024) + latest)
    for row in rows.values():
        assert row["status"] == "INSUFFICIENT_DATA"
        assert any(reason in code for code in row["reasons"])


def test_coverage_default_common_year_order_and_markdown():
    pair = annual(2024) + annual(2025, parent_pat=12)
    rows = [issuer(3, [], "bank"), issuer(2, annual(2023) + annual(2024)),
            issuer(1, pair), issuer(0, [], "unknown")]
    result = d.build_fy_opportunity_discovery(report(*rows))
    assert result == d.build_fy_opportunity_discovery(report(*reversed(rows)))
    assert list(result["lenses"]) == sorted(d.RULES)
    group = result["lenses"][d.GROWTH]
    assert [group[k] for k in ("total", "applicable", "evaluable", "matched",
                               "insufficient", "not_applicable")] == [4, 3, 1, 1, 2, 1]
    assert group["rows"][-1]["status"] == "NOT_APPLICABLE"
    markdown = runner.summary(result)
    for term in ("tiền phân phối hợp nhất", "dòng tiền sau chi mua tài sản",
                 "2024-parent_pat", "Khớp 1/1", "qua cả chu kỳ"):
        assert term in markdown


@pytest.mark.parametrize("key,value", [("surface", "PUBLIC"), ("schema", "other"),
                                       ("snapshot_identity", None)])
def test_reject_wrong_envelope(key, value):
    with pytest.raises(ValueError):
        d.build_fy_opportunity_discovery(dict(report(), **{key: value}), year=2025)


def test_runner_rights_before_output(tmp_path, monkeypatch):
    root = tmp_path / "runtime"
    monkeypatch.setenv("STOCK_LOOKUP_RUNTIME_ROOT", str(root))
    output = tmp_path / "private"
    with patch.object(p2.l4, "load_rights", return_value={}), \
            patch.object(p2.l4, "_check_surface_rights", return_value=(False, "denied")), \
            patch.object(p2.l4.owner_store, "resolve_active_snapshot") as resolve:
        with pytest.raises(PermissionError, match="denied"):
            runner.main(["--output-dir", str(output)])
        resolve.assert_not_called()
    assert not output.exists()


def test_runner_refuses_either_existing_file_and_runtime(tmp_path, monkeypatch):
    root = tmp_path / "runtime"
    monkeypatch.setenv("STOCK_LOOKUP_RUNTIME_ROOT", str(root))
    output = tmp_path / "private"
    args = ["--year", "2025", "--output-dir", str(output)]
    with patch.object(runner, "build_vowner_fy_cash_quality", return_value=report()) as build:
        with pytest.raises(SystemExit):
            runner.main(["--output-dir", str(root / "reports")])
        output.mkdir()
        md = output / "fy_opportunity_discovery.md"
        md.write_text("existing", encoding="utf-8")
        with pytest.raises(SystemExit):
            runner.main(args)
        assert md.read_text(encoding="utf-8") == "existing"
        assert not (output / "fy_opportunity_discovery.json").exists()
        build.assert_not_called()
        fresh = tmp_path / "fresh"
        runner.main([*args[:-1], str(fresh)])
        build.assert_called_once_with(root.resolve() / "retained-evidence")
        payload = json.loads((fresh / "fy_opportunity_discovery.json").read_text(encoding="utf-8"))
        assert payload["fiscal_years"] == [2024, 2025]
        assert (fresh / md.name).read_text(encoding="utf-8") == runner.summary(payload)
        with pytest.raises(SystemExit):
            runner.main([*args[:-1], str(fresh)])
