"""Regression checks for the private opener and its source receipt."""
import hashlib
import json
from pathlib import Path
import socket

from _capacity_receipt_chain import peel_one, peel_standard_successors, receipt_bytes
from tools import check_owner_daily_host_preflight as preflight
from tools import open_private_dashboard as opener


def test_private_opener_queues_browser_burst(tmp_path):
    server, url = opener.start_loopback_server(tmp_path)
    sockets = []
    try:
        host, port = server.server_address
        assert url == f"http://127.0.0.1:{port}/dashboard.html"
        for _ in range(24):
            sockets.append(socket.create_connection((host, port), timeout=1))
    finally:
        for sock in sockets:
            sock.close()
        server.server_close()


def test_private_research_capacity_receipt():
    root = Path(__file__).resolve().parents[1]
    receipt = json.loads((root / "config/owner_daily_capacity_qualification.json").read_bytes())
    name = "private_dashboard_research_corrective"
    assert preflight.capacity_qualification(root)["source_matches"] is True
    receipt = peel_standard_successors(receipt, keep=(name,))
    correction = receipt[name]
    assert correction["predecessor_corrective"] == "root_consolidation_v7_v8_corrective"
    prior = peel_one(receipt, name)
    assert receipt_bytes(prior) == (
        root / correction["source_archive"] / "owner_daily_capacity_qualification.json.txt"
    ).read_bytes().replace(b"\r\n", b"\n")
    for path, digest in correction["prior_source_sha256_lf"].items():
        archive = root / correction["source_archive"] / (path.replace("/", "__") + ".txt")
        assert hashlib.sha256(archive.read_bytes().replace(b"\r\n", b"\n")).hexdigest() == digest
    assert correction["new_capacity_measurement"] is correction["whole_daily_requalification"] is False
