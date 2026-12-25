import copy
import json
from pathlib import Path

import pytest

from stocklookup_core.decision import private_owner_surface as pos
from stocklookup_core.decision import securities_fvtpl_warning as fvtpl
from stocklookup_core.decision.private_company_research_view import MOUNT_ANCHOR
from stocklookup_core.financial import algolab_owner_snapshot as algo

REPO_ROOT = Path(__file__).resolve().parents[1]
FORBIDDEN_ADVICE = ("mua", "bán", "nên", "khuyến nghị", "tránh")


def make_statement(
    *,
    form="SECURITIES",
    periods=("2026-Q3", "2026-Q2", "2026-Q1", "2025-Q4", "2025-Q3"),
    columns=None,
    g41=(20, 20, 20, 20, 0),
    l48=(5, 5, 5, 5, 0),
    pbt=(25, 25, 25, 25, 100),
    g40=(0, 0, 0, 0, 0),
    g42=(0, 0, 0, 0, 0),
    l47=(0, 0, 0, 0, 0),
    l49=(0, 0, 0, 0, 0),
    labels=None,
):
    periods = list(periods)
    lbl = {
        700040: "Lãi bán các tài sản tài chính PVTPL",
        700041: "Chênh lệch tăng đánh giá lại các TSTC thông qua lãi/lỗ",
        700042: "Cổ tức, tiền lãi phát sinh từ tài sản tài chính PVTPL",
        700047: "Lỗ bán các tài sản tài chính",
        700048: "Chênh lệch giảm đánh giá lại các TSTC thông qua lãi/lỗ",
        700049: "Chi phí giao dịch mua các tài sản tài chính FVTPL",
        23800: "Lợi nhuận kế toán trước thuế",
    }
    if labels:
        lbl.update(labels)
    rows = [
        [700040, lbl[700040], 3, 700039, *g40],
        [700041, lbl[700041], 3, 700039, *g41],
        [700042, lbl[700042], 3, 700039, *g42],
        [700047, lbl[700047], 3, 700046, *l47],
        [700048, lbl[700048], 3, 700046, *l48],
        [700049, lbl[700049], 3, 700046, *l49],
        [23800, lbl[23800], 1, None, *pbt],
    ]
    return {
        "symbol": "SHS",
        "statement": "income",
        "period": "quarter",
        "form": form,
        "periods": periods,
        "lines": {
            "columns": list(columns) if columns is not None else ["code", "name", "level", "parent", *periods],
            "rows": rows,
        },
    }


def _check_wording(warning):
    words = warning["text"].split()
    assert len(words) <= 30, f"Too many words ({len(words)}): {warning['text']}"
    assert "Algolab" in warning["text"]
    assert "%" in warning["text"]
    assert warning["period_vi"] in warning["text"]
    lowered = f" {warning['text'].lower()} "
    for bad in FORBIDDEN_ADVICE:
        assert f" {bad} " not in lowered


@pytest.mark.parametrize("net_total,should_warn,direction", [
    (40.0, False, None),
    (40.1, True, "Lãi"),
    (-40.0, False, None),
    (-40.1, True, "Lỗ"),
    (85.0, True, "Lãi"),
    (-90.0, True, "Lỗ"),
])
def test_threshold_both_sides(net_total, should_warn, direction):
    assert fvtpl.FVTPL_REVAL_TO_PBT_THRESHOLD == 0.40
    g41 = (net_total, 0, 0, 0, 0) if net_total >= 0 else (0, 0, 0, 0, 0)
    l48 = (0, 0, 0, 0, 0) if net_total >= 0 else (-net_total, 0, 0, 0, 0)
    data = make_statement(g41=g41, l48=l48, pbt=(25, 25, 25, 25, 999))
    result = fvtpl.evaluate(data, "2026-Q3", entity="securities")
    if not should_warn:
        assert result is None
    else:
        assert result is not None
        assert result["period_vi"] == "Q4/2025–Q3/2026"
        assert result["trigger"] == "POSITIVE_PBT_OVER_THRESHOLD"
        assert result["text"].startswith(direction)
        _check_wording(result)


def test_realised_gains_and_dividends_do_not_trigger():
    # Huge realised trading gains (700040) and FVTPL interest/dividends (700042), zero unrealised reval
    data = make_statement(
        g40=(200, 200, 200, 200, 0),
        g42=(500, 500, 500, 500, 0),
        g41=(10, 10, 10, 10, 0),
        l48=(10, 10, 10, 10, 0),
        pbt=(250, 250, 250, 250, 0),
    )
    assert fvtpl.evaluate(data, "2026-Q3", entity="securities") is None


@pytest.mark.parametrize("pbt_total,net_reval,should_warn,expected_trigger", [
    (-100.0, -150.0, True, "NEGATIVE_PBT_EXPLAINED_BY_FVTPL_LOSS"),
    (-100.0, -40.1, True, "NEGATIVE_PBT_EXPLAINED_BY_FVTPL_LOSS"),
    (-100.0, -40.0, False, None),
    (-100.0, -10.0, False, None),
    (-100.0, 80.0, False, None),
    (0.0, -25.0, True, "ZERO_PBT_EXPLAINED_BY_FVTPL_LOSS"),
    (0.0, 0.0, False, None),
    (0.0, 25.0, False, None),
])
def test_negative_and_zero_profit(pbt_total, net_reval, should_warn, expected_trigger):
    g41 = (net_reval, 0, 0, 0, 0) if net_reval >= 0 else (0, 0, 0, 0, 0)
    l48 = (0, 0, 0, 0, 0) if net_reval >= 0 else (-net_reval, 0, 0, 0, 0)
    data = make_statement(g41=g41, l48=l48, pbt=(pbt_total, 0, 0, 0, 100))
    result = fvtpl.evaluate(data, "2026-Q3", entity="securities")
    if not should_warn:
        assert result is None
    else:
        assert result is not None
        assert result["trigger"] == expected_trigger
        assert result["text"].startswith("Lỗ chưa thực hiện do đánh giá lại danh mục tự doanh (FVTPL)")
        _check_wording(result)


def test_missing_quarter_and_incomplete_data():
    # Only 3 quarters present
    three = make_statement(
        periods=("2026-Q3", "2026-Q2", "2026-Q1"),
        g41=(50, 50, 50), l48=(0, 0, 0), pbt=(50, 50, 50),
        g40=(0, 0, 0), g42=(0, 0, 0), l47=(0, 0, 0), l49=(0, 0, 0),
    )
    assert fvtpl.evaluate(three, "2026-Q3", entity="securities") is None

    # 4 quarters with a gap (missing 2026-Q1)
    gapped = make_statement(
        periods=("2026-Q3", "2026-Q2", "2025-Q4", "2025-Q3"),
        g41=(50, 50, 50, 50), l48=(0, 0, 0, 0), pbt=(50, 50, 50, 50),
        g40=(0, 0, 0, 0), g42=(0, 0, 0, 0), l47=(0, 0, 0, 0), l49=(0, 0, 0, 0),
    )
    assert fvtpl.evaluate(gapped, "2026-Q3", entity="securities") is None

    # Missing cell (None / NaN / bool) in one of the 4 quarters
    for bad_val in (None, float("nan"), True):
        bad = make_statement(g41=(50, bad_val, 50, 50, 0), l48=(0, 0, 0, 0, 0), pbt=(25, 25, 25, 25, 0))
        assert fvtpl.evaluate(bad, "2026-Q3", entity="securities") is None

    # Wrong label fails closed
    wrong_lbl = make_statement(labels={700041: "Doanh thu môi giới chứng khoán"})
    assert fvtpl.evaluate(wrong_lbl, "2026-Q3", entity="securities") is None


@pytest.mark.parametrize("form,entity", [
    ("NON_FINANCE", "corporate"),
    ("NON_FINANCE", None),
    ("BANK", "bank"),
    ("INSURANCE", "insurance"),
    ("SECURITIES", "corporate"),
    ("SECURITIES", "bank"),
])
def test_non_securities_ticker_returns_none(form, entity):
    data = make_statement(form=form, g41=(80, 0, 0, 0, 0), l48=(0, 0, 0, 0, 0), pbt=(25, 25, 25, 25, 0))
    assert fvtpl.evaluate(data, "2026-Q3", entity=entity) is None


def test_wrong_period_order():
    # 1. Ascending order (oldest first): must still select latest 4 consecutive quarters, NOT first 4
    asc_periods = ("2025-Q3", "2025-Q4", "2026-Q1", "2026-Q2", "2026-Q3")
    asc = make_statement(
        periods=asc_periods,
        g41=(0, 20, 20, 20, 20),
        l48=(0, 5, 5, 5, 5),
        pbt=(999, 25, 25, 25, 25),
    )
    res_asc = fvtpl.evaluate(asc, entity="securities")
    assert res_asc is not None
    assert res_asc["period_vi"] == "Q4/2025–Q3/2026"
    assert res_asc["ratio"] == pytest.approx(0.60)
    _check_wording(res_asc)

    # 2. Shuffled order (matching columns): must index by quarter, never by slice position
    shuf_periods = ("2026-Q1", "2025-Q3", "2026-Q3", "2025-Q4", "2026-Q2")
    shuf = make_statement(
        periods=shuf_periods,
        g41=(20, 0, 20, 20, 20),
        l48=(5, 0, 5, 5, 5),
        pbt=(25, 999, 25, 25, 25),
    )
    res_shuf = fvtpl.evaluate(shuf, entity="securities")
    assert res_shuf is not None
    assert res_shuf["period_vi"] == "Q4/2025–Q3/2026"
    assert res_shuf["ratio"] == pytest.approx(0.60)

    # 3. Columns period order disagrees with data["periods"]: must fail closed
    mismatched = make_statement(
        periods=("2026-Q3", "2026-Q2", "2026-Q1", "2025-Q4", "2025-Q3"),
        columns=["code", "name", "level", "parent", "2025-Q3", "2025-Q4", "2026-Q1", "2026-Q2", "2026-Q3"],
    )
    assert fvtpl.evaluate(mismatched, "2026-Q3", entity="securities") is None


def _build_pinned_snapshot(tmp_path, statements):
    store = tmp_path / algo.STORE
    ledger_lines = []
    for ticker, form, fetched_utc, data in statements:
        raw_dir = store / "raw" / ticker
        raw_dir.mkdir(parents=True, exist_ok=True)
        body = {"status": "ok", "data": {**data, "symbol": ticker, "form": form}}
        raw = algo.encode(body)
        (raw_dir / "income_quarter.json").write_bytes(raw)
        ledger_lines.append(json.dumps({
            "ticker": ticker,
            "statement": "income",
            "status": "OK",
            "form": form,
            "sha256": algo.sha(raw),
            "bytes": len(raw),
            "fetched_utc": fetched_utc,
        }))
    (store / "ledger.jsonl").write_text("\n".join(ledger_lines) + "\n", encoding="utf-8")
    return algo.build(store, store, repo_root=REPO_ROOT, activate=True)


def test_private_dossier_mount_and_surface_isolation(tmp_path):
    shs_data = make_statement(g41=(0, 0, 0, 0, 0), l48=(100, 100, 100, 100, 0), pbt=(125, 125, 125, 125, 100))
    ssi_data = make_statement(g41=(5, 5, 5, 5, 0), l48=(5, 5, 5, 5, 0), pbt=(250, 250, 250, 250, 100))
    hpg_data = make_statement(form="NON_FINANCE", g41=(100, 100, 100, 100, 0), l48=(0, 0, 0, 0, 0), pbt=(25, 25, 25, 25, 100))
    late_data = make_statement(g41=(100, 100, 100, 100, 0), l48=(0, 0, 0, 0, 0), pbt=(25, 25, 25, 25, 100))

    pin = _build_pinned_snapshot(tmp_path, [
        ("SHS", "SECURITIES", "2026-12-22T01:00:00Z", shs_data),
        ("SSI", "SECURITIES", "2026-12-22T01:00:00Z", ssi_data),
        ("HPG", "NON_FINANCE", "2026-12-22T01:00:00Z", hpg_data),
        ("CTS", "SECURITIES", "2026-12-26T01:00:00Z", late_data),  # after cutoff
    ])

    local_valuation = {
        "session": "2026-12-25",
        "source": {
            "requested_at": "2026-12-25T15:00:00+07:00",
            "algolab_knowledge_cutoff": "2026-12-25T15:00:00+07:00",
            "algolab_owner_snapshot": pin,
        },
        "rows": [
            {"ticker": "SHS", "entity_class": "securities", "metrics": {"pe_ttm": {"value": 10.0, "reporting_period": "2026-Q3"}}},
            {"ticker": "SSI", "entity_class": "securities", "metrics": {"pe_ttm": {"value": 15.0, "reporting_period": "2026-Q3"}}},
            {"ticker": "HPG", "entity_class": "corporate", "metrics": {"pe_ttm": {"value": 12.0, "reporting_period": "2026-Q3"}}},
            {"ticker": "CTS", "entity_class": "securities", "metrics": {"pe_ttm": {"value": 11.0, "reporting_period": "2026-Q3"}}},
            {"ticker": "APS", "entity_class": "securities", "metrics": {}},  # missing in Algolab
        ],
    }
    before = copy.deepcopy(local_valuation)

    dest = tmp_path / "private_dashboard"
    dest.mkdir()
    (dest / "investment-workspace.html").write_text(f"<html><body>{MOUNT_ANCHOR}</div></body></html>", encoding="utf-8")

    pos._mount_reviewed_one_off_block(
        dest,
        local_valuation,
        repo_root=REPO_ROOT,
        session="2026-12-25",
        retained_evidence_root=tmp_path,
    )

    # Valuation payload is completely untouched (never reaches valuation/screens/scores)
    assert local_valuation == before

    js = (dest / "assets/js/private-reviewed-one-off.js").read_text(encoding="utf-8")
    blocks_json = js.split("const reviewedOneOffBlocks = ", 1)[1].split(";\n", 1)[0]
    blocks = json.loads(blocks_json)
    assert "data-securities-fvtpl-warning" in blocks.get("SHS", "")
    assert "80,0%" in blocks["SHS"] and "Q4/2025–Q3/2026" in blocks["SHS"] and "Algolab" in blocks["SHS"]
    assert "data-securities-fvtpl-warning" not in blocks.get("SSI", "")
    assert "data-securities-fvtpl-warning" not in blocks.get("HPG", "")
    assert "data-securities-fvtpl-warning" not in blocks.get("CTS", "")
    assert "data-securities-fvtpl-warning" not in blocks.get("APS", "")


def test_render_block_escapes_html():
    html = fvtpl.render_block({"text": "<script>alert(1)</script>"})
    assert "<script>" not in html and "&lt;script&gt;" in html
    assert fvtpl.render_block(None) == ""
