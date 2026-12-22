from pathlib import Path
import re

import pytest

from stocklookup_core.research import hose_official_disclosures as hose
from tools.acquire_hose_disclosures import acquire, publish


def item(id_, title, epoch=1797964265):
    return dict(id=id_, title=title, postedDate=epoch)


def test_time_and_categories():
    assert hose.posted_time(1797964265).isoformat() == "2026-12-22T18:31:05+07:00"
    for title, expected in [
        ("HPG: CBTT ĐKCC trả cổ tức", "cổ tức & quyền"),
        ("VNM: Thông báo về ngày đăng ký cuối cùng chi trả tạm ứng cổ tức và tổ chức ĐHĐCĐ bất thường", "cổ tức & quyền"),
        ("PNJ: Thông báo ngày ĐKCC thực hiện quyền tham dự ĐHĐCĐ BT 2027 lần 1", "ĐHĐCĐ"),
        ("SSI: Thay đổi số lượng CP", "phát hành/chào bán/thay đổi số lượng CP"),
        ("SSI: Quyết định triển khai đăng ký chào bán chứng quyền có bảo đảm", "chứng quyền có bảo đảm"),
        ("VRC: Thông báo ngày ĐKCC lấy ý kiến cổ đông bằng văn bản", "ĐHĐCĐ"),
        ("NVL: Quyết định về việc thay đổi đăng ký niêm yết", "phát hành/chào bán/thay đổi số lượng CP"),
        ("DGC: Quyết định đưa cổ phiếu ra khỏi diện hạn chế giao dịch", "pháp lý/thuế/xử phạt/kiểm soát"),
        ("SSI: Người nội bộ đăng ký giao dịch quyền mua", "giao dịch người nội bộ & cổ đông lớn"),
        ("MSB: Thông báo giao dịch quyền mua CP của người có liên quan đến người nội bộ", "giao dịch người nội bộ & cổ đông lớn"),
        ("HPG: CBTT BCTC", "kết quả kinh doanh/BCTC/giải trình"),
        ("HPG: ĐHCĐ BT", "ĐHĐCĐ"),
        ("HPG: Bổ nhiệm", "nhân sự"),
        ("HPG: NQ HĐQT về khoản vay", "vay/thế chấp/bảo lãnh/giao dịch bên liên quan"),
        ("POW: Nghị quyết HĐQT về việc chấp thuận giao dịch với người có liên quan", "vay/thế chấp/bảo lãnh/giao dịch bên liên quan"),
        ("SSI: Thông báo chấm dứt hoạt động PGD Lê Văn Lương", "chi nhánh/PGD & đăng ký kinh doanh"),
        ("HPG: Xử phạt thuế", "pháp lý/thuế/xử phạt/kiểm soát"),
        ("HPG: NQ HĐQT số 15", "khác"),
    ]:
        assert hose.classify(title) == expected


def test_truncated_paging():
    def fetch(_url):
        return {"success": True, "data": {"list": [], "paging": {"totalCount": 2, "totalPages": 1}}}
    with pytest.raises(ValueError, match="truncated"):
        acquire("2026-11-23", "2026-12-22", fetch)


def test_projection_and_corruption(tmp_path):
    epoch = 1797900000
    rows = [item(1, "HPG: ĐKCC <script>", epoch), item(2, "FPT: BCTC", epoch+1),
            item(3, "SSI: Người nội bộ giao dịch quyền mua", epoch+2)]
    as_of = hose.posted_time(epoch+2)
    digest = publish(tmp_path, rows, as_of, "2026-11-23", "2026-12-22")
    session = (as_of.date() + hose.timedelta(days=1)).isoformat()
    result = hose.project(tmp_path, session, {"HPG", "SSI"}, {"FPT"})
    assert result["stale"] and result["age_days"] == 1
    assert [r["ticker"] for r in result["focus"]] == ["SSI", "HPG", "FPT"]
    assert [r["ticker"] for r in result["market_rights"]] == ["HPG"]
    target = tmp_path / hose.DIRECTORY / (digest + ".json")
    target.write_bytes(b"corrupt")
    assert hose.load_snapshot(tmp_path)["status"] == "UNAVAILABLE"
    with pytest.raises(ValueError):
        publish(tmp_path, [], as_of, "2026-11-23", "2026-12-22")
    assert (target.parent / "ACTIVE").read_text().strip() == digest


def test_newer_snapshot_serves_an_earlier_session_without_later_items(tmp_path):
    late, early = 1797964265, 1797964265 - 86400  # 22/12 and 21/12, wall-clock ICT
    publish(tmp_path, [item(1, "HPG: BCTC", late), item(2, "HPG: Bổ nhiệm", early)],
            hose.posted_time(late), "2026-11-23", "2026-12-22")
    result = hose.project(tmp_path, "2026-12-21", {"HPG"}, set())
    assert result["status"] == "READY" and not result["stale"] and result["age_days"] == 0
    assert [r["title"] for r in result["focus"]] == ["HPG: Bổ nhiệm"]


def test_local_mount_and_leak_boundary(tmp_path):
    output = tmp_path / "local"
    output.mkdir()
    page = output / "dashboard.html"
    page.write_text('<body><section id="private-owner-holdings-section"></section></body>', encoding="utf-8")
    assert hose.mount_hose_disclosures(output, tmp_path, "2026-12-22", set(), set())
    html = page.read_text(encoding="utf-8")
    assert html.index('id="hose-disclosures"') > html.index('</section>')
    assert 'publication_surface !== "LOCAL"' in hose.JS
    assert 'esc(String(r.title)' in hose.JS and '&lt;' in hose.JS
    assert 'rel="noopener noreferrer"' in hose.JS
    root = Path(__file__).resolve().parents[1]
    allowed = {"stocklookup_core/decision/private_owner_surface.py", "stocklookup_core/research/hose_official_disclosures.py", "tools/acquire_hose_disclosures.py"}
    for directory in (root / "stocklookup_core", root / "tools"):
        for path in directory.rglob("*.py"):
            if path.relative_to(root).as_posix() not in allowed:
                assert not re.search(r"\bhose_official_disclosures\b", path.read_text(encoding="utf-8")), path


def test_materialization_keeps_disclosure_private(tmp_path):
    import test_private_owner_surface as fixture

    runtime, web, output, op_dir = fixture._make_runtime_fixture(tmp_path)
    retained = tmp_path / "retained"
    as_of = hose.datetime.fromisoformat(fixture.SESSION + "T18:00:00+07:00")
    epoch = int(as_of.replace(tzinfo=hose.timezone.utc).timestamp())
    marker = "HOSE_PRIVATE_TEST_MARKER"
    publish(retained, [item(1, "HPG: ĐKCC " + marker, epoch)], as_of, fixture.SESSION, fixture.SESSION)
    fixture._materialize(session=fixture.SESSION, runtime_root=runtime, web_dir=web,
                         output_dir=output, operation_dir=op_dir, retained_evidence_root=retained,
                         explicit_held_tickers=["HPG"], ensure_runtime=False, run_dashboard_tools=False)
    assert marker in (output / "data/private_hose_disclosures.js").read_text(encoding="utf-8")
    for directory in (runtime, web, output):
        for path in directory.rglob("*"):
            if path.is_file() and path != output / "data/private_hose_disclosures.js":
                assert marker.encode() not in path.read_bytes(), path
