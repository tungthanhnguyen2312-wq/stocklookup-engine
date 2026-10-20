from tools.check_git_artifact_budget import assess, FILE_BUDGET, GROWTH_BUDGET
from stocklookup_core.evidence.artifact_delivery_budget import delivery_budget


def test_growth_counts_unique_blobs_and_preserves_existing_evidence():
    before = {"sessions/old.json": ("old", 100)}
    after = {**before, "sessions/previous.json": ("old", 100),
             "data/new.json": ("new", 200), "data/copy.json": ("new", 200)}
    report = assess(before, after)
    assert report["new_endpoint_blob_bytes"] == 200
    assert report["net_tree_growth_bytes"] == 500
    assert report["status"] == "PASS"


def test_large_new_artifacts_warn_without_blocking_publication():
    report = assess({}, {"data/new.json": ("new", GROWTH_BUDGET + 1),
                         "docs/generated.json": ("evidence", FILE_BUDGET + 1)})
    assert report["status"] == "WARN"
    assert report["mode"] == "ADVISORY_ONLY"
    assert {w["reason"] for w in report["warnings"]} == {
        "LARGE_TRACKED_ARTIFACT", "REVIEW_GENERATED_EVIDENCE_RETENTION", "NEW_ENDPOINT_BLOB_BUDGET_EXCEEDED"}


def test_unchanged_large_evidence_is_not_reported_as_new_growth():
    tree = {"operations-review/sealed.json": ("sealed", FILE_BUDGET + 1)}
    assert assess(tree, tree)["warnings"] == []


def test_delivery_budget_is_advisory_and_does_not_read_evidence(tmp_path):
    source = tmp_path / "immutable.bin"
    source.write_bytes(b"unchanged")
    stamp = source.stat().st_mtime_ns
    report = delivery_budget({"source.bin": source, "projection.json": b"{}"}, total_limit=5)
    assert report["status"] == "WARN"
    assert report["mode"] == "ADVISORY_ONLY"
    assert report["delivery_bytes"] == 11
    assert source.stat().st_mtime_ns == stamp
    assert source.read_bytes() == b"unchanged"
    assert delivery_budget({"missing": tmp_path / "absent"}, total_limit=5)["status"] == "WARN"
