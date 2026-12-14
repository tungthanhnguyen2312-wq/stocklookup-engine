import hashlib
import json
import shutil
import subprocess

import pytest

from stocklookup_core.decision import private_company_research_view as view
from stocklookup_core.decision.company_research_desk import build_research_desk
from tools.refresh_private_company_research import main


def dump(path, obj):
    path.write_bytes(json.dumps(obj).encode())


@pytest.fixture
def inputs(tmp_path):
    cards = tmp_path / "cards"
    cards.mkdir()
    cells = {
        "sales": dict(value=0, status="VALID", reason=None),
        "parent_pat": dict(value=None, status="UNAVAILABLE", reason="MISSING_INPUT"),
        "cfo": dict(value=-1.25, status="PROXY", reason="ESTIMATE"),
        "ms36": dict(value=None, status="NOT_APPLICABLE", reason="TEMPLATE"),
        "average_parent_roe": dict(value=None, status="NON_COMPARABLE", reason="BASIS"),
    }
    card = dict(schema="company_research_cards/v1", ticker="HPG", unit="VND billion, EPS VND",
                years={"2024": dict(core=cells, inputs={"secret": 5})},
                valuation={"session": "2026-12-11", "windows": {"full": {"measures": {
                    "pe_margin": {"value": 12.5, "status": "PROXY"},
                    "pe_roe": {"value": 8, "status": "VALID"},
                }}},
                    "per_share": {"par_value_vnd": 10000, "limitations": ["ISSUED_SHARES_INCLUDE_TREASURY_SHARES"],
                                  "years": [{"fy": 2024, "issued_common_shares": {
                                      "value": 7675465850, "status": "AVAILABLE", "reason": "COMMON_SHARE_CAPITAL_AT_PAR"},
                                      "eps_implied_shares": {"value": None, "status": "UNAVAILABLE",
                                                             "reason": "QUARTER_ROLLUP_EPS_NOT_SUMMED"},
                                      "basis_gap": {"value": None, "status": "UNAVAILABLE", "reason": "ONE_BASIS_ONLY"},
                                      "non_cash_par_increase": {"value": 12.5, "status": "PROXY", "reason": None},
                                      "flags": ["SHARE_INCREASE_EXCEEDS_CASH_PROCEEDS_AT_PAR"]}],
                                  "dilution_cagr": {"value": 0.097, "status": "AVAILABLE", "reason": None,
                                                    "start": 2022, "end": 2025},
                                  "growth": {"parent_pat": {"value": 0.1079, "status": "AVAILABLE",
                                                            "reason": "AGGREGATE_CAGR_LESS_PER_SHARE_CAGR",
                                                            "start": 2022, "end": 2025,
                                                            "aggregate_cagr": {"value": 0.2213, "status": "AVAILABLE"},
                                                            "per_share_cagr": {"value": 0.1133, "status": "AVAILABLE"}}}},
                    "enterprise_value": {"fiscal_year": 2024, "ebitda": {"2024": {
                        "value": 28898.3, "status": "AVAILABLE", "reason": "OPERATING_EBIT_PLUS_CASH_FLOW_D_AND_A_ADD_BACK"}},
                        "enterprise_value": {"value": 233337.1, "status": "PROXY", "reason": "IMPLIED",
                                             "market_cap_period": "2026-Q3", "balance_period": "FY2024",
                                             "flags": ["PRICE_INDEX_PERIOD_DIFFERS_FROM_BALANCE_FY"]},
                        "ev_ebitda": {"value": 8.07, "status": "PROXY", "reason": "PROXY_EV_OVER_FY_EBITDA"}},
                    "reverse_dcf": {"value": None, "status": "NOT_CONFIGURED", "reason": "OWNER_ASSUMPTIONS_REQUIRED",
                                    "required_inputs": ["r", "N", "g_T"],
                                    "missing_inputs": ["reverse_dcf.r", "reverse_dcf.N", "reverse_dcf.g_T"]}},
                summary={"cfo_to_pat": {"value": -0.25, "status": "VALID"}}, audit_flags=["FLAG"],
                reconciliation={"counts": {"noted": 3}})
    path = cards / "HPG.json"
    dump(path, card)
    conditions = dict(schema="company_research_condition_results/v1",
                      sha256={"current": {"HPG": hashlib.sha256(path.read_bytes()).hexdigest()}},
                      tickers={"HPG": {"conditions": [
                          dict(role="WEAKEN", result="NOT_MET", id="debt", status="PROPOSED")]}})
    groups = dict(holdings=["HPG"], candidates=[], red_flag_review=[],
                  research_notes_vi={"HPG": [dict(text="<script>bad()</script>", source="Report")]})
    desk = build_research_desk({"HPG": card}, conditions, groups)
    dump(tmp_path / "conditions.json", conditions)
    dump(tmp_path / "desk.json", desk)
    return cards, tmp_path / "conditions.json", tmp_path / "desk.json"


@pytest.fixture
def dashboard(tmp_path):
    root = tmp_path / "dashboard"
    (root / "data").mkdir(parents=True)
    dump(root / "data/build_info.json", dict(publication_surface="LOCAL"))
    (root / view.MOUNT_PAGE).write_text("<body>" + view.MOUNT_ANCHOR + "</div></body>")
    return root


def test_projection(inputs):
    payload = view.build_company_research_view(*inputs)
    record = payload["tickers"]["HPG"]
    card = json.loads((inputs[0] / "HPG.json").read_bytes())
    assert record["years"]["2024"] == {"core": card["years"]["2024"]["core"]}
    assert record["valuation"] == card["valuation"]
    assert record["conditions"][0]["result"] == "NOT_MET"
    assert record["groups"] == ["holdings", "red_flag_review"]
    assert record["research_notes_vi"][0]["source"] == "Report"
    assert record["reconciliation"] == card["reconciliation"]
    assert payload["sha256"]["desk"] == hashlib.sha256(inputs[2].read_bytes()).hexdigest()


@pytest.mark.parametrize("index", [0, 1, 2])
def test_hash_mismatch(inputs, index):
    if index == 0:
        path = inputs[0] / "HPG.json"
        path.write_bytes(path.read_bytes() + b" ")
    else:
        obj = json.loads(inputs[index].read_bytes())
        (obj if index == 1 else obj["condition_sources"])["sha256"]["current"].clear()
        dump(inputs[index], obj)
    with pytest.raises(ValueError, match="SHA-256"):
        view.build_company_research_view(*inputs)


@pytest.mark.parametrize("surface", [None, "PUBLIC", "local", "git"])
def test_target_refusal(inputs, dashboard, surface):
    info = dashboard / "data/build_info.json"
    if surface == "git":
        (dashboard.parent / ".git").write_text("gitdir: elsewhere")
    elif surface is None:
        info.unlink()
    else:
        dump(info, dict(publication_surface=surface))
    with pytest.raises(ValueError, match="Git|LOCAL"):
        view.write_company_research_view(view.build_company_research_view(*inputs), dashboard)
    assert not (dashboard / view.ASSET).exists()
    assert not (dashboard / "data/company_research.json").exists()


def test_mount(dashboard):
    page = dashboard / view.MOUNT_PAGE
    assert view.mount_company_research_view(dashboard)
    assert not view.mount_company_research_view(dashboard)
    assert page.read_text().count(view.MOUNT_MARKER) == 1
    assert page.read_text().count(view.ASSET) == 1
    page.write_text("<body></body>")
    assert not view.mount_company_research_view(dashboard)
    assert page.read_text() == "<body></body>"


def test_refresh(inputs, dashboard, capsys):
    args = ["--cards", str(inputs[0]), "--conditions", str(inputs[1]), "--desk", str(inputs[2]),
            "--private-dashboard", str(dashboard)]
    main(args + ["--dry-run"])
    preview = json.loads(capsys.readouterr().out)
    assert not (dashboard / "data/company_research.json").exists()
    main(args)
    result = json.loads(capsys.readouterr().out)
    assert result == dict(preview, dry_run=False)
    assert result["mounted_pages"] == [view.MOUNT_PAGE]
    data = (dashboard / "data/company_research.json").read_bytes()
    assert result["bytes"] == len(data)
    assert (dashboard / "data/company_research.js").read_bytes() == (
        b"window.STOCK_LOOKUP_COMPANY_RESEARCH = " + data + b";\n")
    assert "secret" not in data.decode()
    row = json.loads(data)["tickers"]["HPG"]["years"]["2024"]["core"]
    assert row["parent_pat"] == [None, "UNAVAILABLE", "MISSING_INPUT"]
    assert (dashboard / view.ASSET).read_bytes() == view.COMPANY_RESEARCH_JS.encode()


def test_latest_retained_batch(inputs, dashboard, tmp_path):
    archive = tmp_path / "retained"
    for day in ("20261211", "20261214", "20261216"):
        batch = archive / day
        shutil.copytree(inputs[0], batch / "cards-run/cards")
        (batch / "conditions").mkdir()
        (batch / "desk").mkdir()
        shutil.copyfile(inputs[1], batch / "conditions/conditions.json")
        shutil.copyfile(inputs[2], batch / "desk/research_desk.json")
    (archive / "20261214/desk/research_desk.json").unlink()
    (archive / "20261216/desk/research_desk.json").write_text("{}")
    result = view.refresh_latest_company_research(archive, dashboard, dashboard_session="2026-12-15")
    assert result["tickers"] == 1
    data = dashboard / "data/company_research.js"
    modified = data.stat().st_mtime_ns
    before = data.read_bytes()
    view.refresh_latest_company_research(archive, dashboard, dashboard_session="2026-12-15")
    assert data.stat().st_mtime_ns == modified
    with pytest.raises(ValueError, match="schema"):
        view.refresh_latest_company_research(archive, dashboard, dashboard_session="2026-12-16")
    assert data.read_bytes() == before


@pytest.mark.skipif(not shutil.which("node"), reason="Node unavailable")
def test_browser(inputs, dashboard):
    view.write_company_research_view(view.build_company_research_view(*inputs), dashboard)
    for asset in (view.ASSET, "data/company_research.js"):
        subprocess.run(["node", "--check", str(dashboard / asset)], check=True)
    subprocess.run(["node", "-e", """
      const assert = require("node:assert/strict");
      const js = require("fs").readFileSync("assets/js/private-company-research.js","utf8");
      global.window = {BUILD_INFO:{publication_surface:"PUBLIC"}};
      eval(js); // No DOM or network access allowed here.
      window.BUILD_INFO.publication_surface = "LOCAL";
      let ticker = "HPG", update;
      global.MutationObserver = class {constructor(fn){update=fn} observe(){}};
      const root = {style:{}};
      global.document = {
        getElementById: id => id === "company-research" ? root :
          {querySelector: () => ({dataset:{dossierTicker:ticker}})},
        createElement: () => ({}),
        head:{appendChild(s){require("./"+s.src); s.onload()}}
      };
      eval(js);
      for (const token of ["Phiên giá 11/12/2026","2024","Ước tính-proxy","MISSING_INPUT",
                           "Làm yếu luận điểm","&lt;script&gt;","HPG&amp;view=dossier",
                           "12,5×", "8×", "-25%", "Pha loãng cổ phần, EV/EBITDA và DCF ngược",
                           "7.675.465.850", "Có dữ liệu", "9,7%", "10,8%", "22,1%", "EV/EBITDA</strong> 8,07×",
                           "giá kỳ 2026-Q3", "Chưa cấu hình", "--assumptions: r, N, g_T",
                           "Tăng vốn vượt tiền thu phát hành", "QUARTER_ROLLUP_EPS_NOT_SUMMED"])
        assert(root.innerHTML.includes(token), token);
      ticker="ZZZ"; update();
      assert(root.innerHTML.includes("Chưa có dữ liệu"));
    """], cwd=dashboard, check=True)


def _diag_file(tmp_path, tickers=("HPG",), schema="value_trap_research_diagnostics/v1"):
    path = tmp_path / "value_trap_research_diagnostics.json"
    dump(path, dict(
        schema=schema, selection_bias_and_limitations=["Survivorship bias"],
        tickers={t: dict(ticker=t, diagnostic_bucket="INVESTMENT_EXPANSION_WATCH",
                         evidence_requirement="Returns on incremental capital not yet evidenced",
                         incremental_return_evidence={}, observed_signals=["SELF_FUNDING_GAP_TRUE"],
                         counter_evidence=["INVESTMENT_CYCLE:INVESTING"],
                         unresolved_gaps=["SHORT_CARD_HISTORY:1_FY"]) for t in tickers}))
    return path


def test_diagnostics_absent_unchanged(inputs):
    payload = view.build_company_research_view(*inputs)
    assert "diagnostics" not in payload["sha256"]
    assert "value_trap_diagnostic" not in payload["tickers"]["HPG"]
    assert payload == view.build_company_research_view(*inputs, None)


def test_diagnostics_bound_by_hash(inputs, tmp_path):
    path = _diag_file(tmp_path)
    payload = view.build_company_research_view(*inputs, path)
    assert payload["sha256"]["diagnostics"] == hashlib.sha256(path.read_bytes()).hexdigest()
    diag = payload["tickers"]["HPG"]["value_trap_diagnostic"]
    assert diag["diagnostic_bucket"] == "INVESTMENT_EXPANSION_WATCH"
    assert diag["unresolved_gaps"] == ["SHORT_CARD_HISTORY:1_FY"]
    assert diag["limitations"] == ["Survivorship bias"]


@pytest.mark.parametrize("kwargs", [dict(tickers=("HPG", "ZZZ")), dict(tickers=("VNM",)),
                                    dict(schema="other/v1")])
def test_diagnostics_mismatch_rejected(inputs, tmp_path, kwargs):
    with pytest.raises(ValueError, match="Value Trap"):
        view.build_company_research_view(*inputs, _diag_file(tmp_path, **kwargs))


def test_diagnostics_cli_and_batch(inputs, dashboard, tmp_path, capsys):
    path = _diag_file(tmp_path)
    main(["--cards", str(inputs[0]), "--conditions", str(inputs[1]), "--desk", str(inputs[2]),
          "--private-dashboard", str(dashboard), "--diagnostics", str(path)])
    assert json.loads(capsys.readouterr().out)["sha256"]["diagnostics"]
    batch = tmp_path / "retained/20261214"
    shutil.copytree(inputs[0], batch / "cards-run/cards")
    (batch / "conditions").mkdir()
    (batch / "desk").mkdir()
    (batch / "research-utilization").mkdir()
    shutil.copyfile(inputs[1], batch / "conditions/conditions.json")
    shutil.copyfile(inputs[2], batch / "desk/research_desk.json")
    shutil.copyfile(path, batch / "research-utilization/value_trap_research_diagnostics.json")
    result = view.refresh_latest_company_research(tmp_path / "retained", dashboard,
                                                  dashboard_session="2026-12-15")
    assert "diagnostics" in result["sha256"]


def test_js_asset_has_value_trap_and_valuation_blocks():
    js = view.COMPANY_RESEARCH_JS
    for token in ("Chẩn đoán Value Trap (mô tả, không dự báo)", "data-valuation-facts",
                  "tách biệt với các tín hiệu chiến thuật ngắn hạn", "không có",
                  "INVESTMENT_EXPANSION_WATCH", "Đầu vào còn thiếu", "Trạng thái PROXY",
                  "data-research-gaps", "Tốc độ tăng số cổ phiếu (CAGR)", "CAGR trên mỗi cổ phiếu",
                  "Chênh lệch (pha loãng)", "Cầu nối EV", "DCF ngược"):
        assert token in js, token
    assert "PRODUCTIVE_INVESTMENT" not in js
