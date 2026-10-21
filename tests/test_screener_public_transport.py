import json
import pytest
from unittest.mock import patch

import publish_dashboard as publisher


def test_public_screener_compaction_preserves_all_values_identity_and_source(tmp_path):
    source = tmp_path / "source.json"
    payload = {"artifact_identity": "fixture:immutable", "cards": {"HPG": {"reason": "Nghiên cứu", "value": None}}}
    source.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    original = source.read_bytes()
    web = tmp_path / "web"
    with patch.object(publisher, "WEB_ROOT", web):
        assert publisher.copy_screener_master_projection(source) is True
        target = web / publisher.SCREENER_MASTER_ASSET
        fallback = web / publisher.SCREENER_MASTER_JS_ASSET
        stamp = target.stat().st_mtime_ns
        assert publisher.copy_screener_master_projection(source) is False
    assert target.stat().st_mtime_ns == stamp
    assert json.loads(target.read_text(encoding="utf-8")) == payload
    assert json.loads(fallback.read_text(encoding="utf-8").split("=", 1)[1].strip().rstrip(";")) == payload
    assert source.read_bytes() == original
    assert len(target.read_bytes()) < len(original)


def test_v2_is_used_only_when_target_advertises_reader_support(tmp_path):
    with patch.object(publisher, "WEB_ROOT", tmp_path):
        assert publisher.supports_slim_workspace_detail() is False
        config = tmp_path / "config/public_artifact_contracts.json"
        config.parent.mkdir()
        config.write_text(json.dumps({"schema": "dashboard_public_artifact_contracts/v1",
                                      "workspace_detail_versions": ["workspace_detail_shard/v1"]}), encoding="utf-8")
        assert publisher.supports_slim_workspace_detail() is False
        config.write_text(json.dumps({"schema": "dashboard_public_artifact_contracts/v1",
                                      "workspace_detail_versions": ["workspace_detail_shard/v1", "workspace_detail_shard/v2"]}), encoding="utf-8")
        assert publisher.supports_slim_workspace_detail() is True


@pytest.mark.parametrize("versions", [None, "workspace_detail_shard/v2", {"workspace_detail_shard/v2": True}, [None]])
def test_malformed_reader_capability_fails_closed(tmp_path, versions):
    config = tmp_path / "config/public_artifact_contracts.json"
    config.parent.mkdir()
    config.write_text(json.dumps({"schema": "dashboard_public_artifact_contracts/v1",
                                  "workspace_detail_versions": versions}), encoding="utf-8")
    with patch.object(publisher, "WEB_ROOT", tmp_path), pytest.raises(ValueError, match="PUBLIC_ARTIFACT_CONTRACTS_INVALID"):
        publisher.supports_slim_workspace_detail()
