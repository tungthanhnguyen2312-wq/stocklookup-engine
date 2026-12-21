"""Byte-identity, receipt integrity, and atomic failure tests for canonical_post_close_pipeline._write_json."""
from __future__ import annotations

import collections
import enum
import hashlib
import json
import tracemalloc
from pathlib import Path
from types import MappingProxyType

import pytest

import canonical_post_close_pipeline as pipeline


class _SampleIntEnum(enum.IntEnum):
    ALPHA = 1
    BETA = 2


class _CustomStr(str):
    def __repr__(self) -> str:
        return "SHOULD_NOT_BE_USED"


class _CustomFloat(float):
    def __repr__(self) -> str:
        return "SHOULD_NOT_BE_USED"


_Pair = collections.namedtuple("_Pair", ["first", "second"])


EDGE_FIXTURES = [
    pytest.param({}, id="empty-dict"),
    pytest.param({"a": {}, "b": [], "c": ()}, id="nested-empty-containers"),
    pytest.param(
        {"z": 1, "a": 2, "m": 3, "B": 4, "b": 5, "0": 6, "_": 7},
        id="keys-needing-sort",
    ),
    pytest.param(
        {
            "vietnamese": "Thị trường chứng khoán Việt Nam — Thanh khoản ổn định & tăng trưởng bền vững",
            "emoji_and_cjk": "VN-Index 📈 越南語 café naïve résumé",
            "escaped_chars": 'quote" backslash\\ slash/ tab\t newline\n cr\r bs\b ff\f',
            "all_control_chars": "".join(chr(c) for c in range(0x20)),
            'key"with\\controls\n\t\x00': "value",
        },
        id="unicode-and-escaped-strings",
    ),
    pytest.param(
        {
            "neg_zero": -0.0,
            "pos_zero": 0.0,
            "tiny": 1e-7,
            "very_tiny": 1e-16,
            "huge": 1e22,
            "max_float": 1.7976931348623157e+308,
            "min_subnormal": 5e-324,
            "pi": 3.141592653589793,
            "neg_float": -123456.7890123,
        },
        id="nan-free-floats",
    ),
    pytest.param(
        {
            "zero": 0,
            "neg_one": -1,
            "int64_max": (1 << 63) - 1,
            "int64_min": -(1 << 63),
            "large_pos": 10**40 + 123456789,
            "large_neg": -(10**40 + 987654321),
            "bools": [True, False, None],
            "int_enum": [_SampleIntEnum.ALPHA, _SampleIntEnum.BETA],
        },
        id="large-ints-bools-null",
    ),
    pytest.param(
        {
            "subclasses": {
                _CustomStr("s_key"): _CustomStr("s_val"),
                "f_val": _CustomFloat(1.25),
                "pair": _Pair(10, "twenty"),
            },
            "deep": {"l1": {"l2": {"l3": {"l4": {"l5": {"l6": [1, {"k": "end"}, []]}}}}}},
        },
        id="subclasses-and-deep-nesting",
    ),
    pytest.param({2: "two", 0: "zero", 1: "one"}, id="int-keys"),
    pytest.param({True: "t", False: "f"}, id="bool-keys"),
    pytest.param({1.5: "one-half", -0.0: "neg-zero", 1e-7: "tiny", 1e22: "huge"}, id="float-keys"),
    pytest.param({None: "null-key"}, id="none-key"),
    pytest.param(
        {
            "contract_version": "integrated_investment_decision_product/v1",
            "session": "2026-12-21",
            "artifact_sha256": "a" * 64,
            "artifact_identity": "integrated_investment_decision_product/v1:" + "a" * 64,
            "records": {
                f"VN{i:03d}": {
                    "z_note": f'Mã VN{i:03d}: "ổn định" \\ dòng {i}\n\t\x1f',
                    "a_metrics": {"neg_zero": -0.0, "tiny": 1e-7, "huge": 1e22, "big_int": 10**30 + i},
                    "empty_d": {},
                    "empty_l": [],
                    "flags": [True, False, None],
                }
                for i in range(90)
            },
        },
        id="iid-shaped-large-records-dict",
    ),
    pytest.param(
        {
            "outer": {
                "financial_analysis_product": {
                    "records": {
                        f"T{i:03d}": {"vals": [i, None, True, False, -0.0, {}], "text": f"Báo cáo {i}"}
                        for i in range(75)
                    }
                }
            }
        },
        id="wrapped-nested-records-dict",
    ),
    pytest.param(
        {
            "items": [
                {"idx": i, "label": f"Mục {i}", "nested": {"empty": {}, "arr": []}}
                for i in range(90)
            ],
            "wide_child": {
                "bucket": {f"k{j:03d}": j for j in range(300)},
            },
        },
        id="large-list-and-wide-child-threshold",
    ),
]


@pytest.mark.parametrize("capture_iid_receipt", [False, True])
@pytest.mark.parametrize("fixture", EDGE_FIXTURES)
def test_write_json_is_byte_identical_across_edge_fixtures(tmp_path: Path, fixture, capture_iid_receipt: bool):
    target = tmp_path / "out.json"
    expected = (json.dumps(fixture, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")

    receipt = pipeline._write_json(target, fixture, capture_iid_receipt=capture_iid_receipt)
    written = target.read_bytes()

    assert written == expected
    assert not target.with_name(target.name + ".tmp").exists()
    if capture_iid_receipt:
        assert receipt is not None
        assert receipt.path == target.resolve()
        assert receipt.size == len(expected) == target.stat().st_size
        assert receipt.serialized_sha256 == hashlib.sha256(expected).hexdigest()
        if isinstance(fixture, dict):
            assert receipt.session == fixture.get("session")
            assert receipt.contract_version == fixture.get("contract_version")
            assert receipt.artifact_identity == fixture.get("artifact_identity")
            assert receipt.artifact_sha256 == fixture.get("artifact_sha256")
    else:
        assert receipt is None


def test_write_json_top_level_empty_list_non_receipt_mode(tmp_path: Path):
    target = tmp_path / "empty_list.json"
    expected = (json.dumps([], ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")
    assert pipeline._write_json(target, [], capture_iid_receipt=False) is None
    assert target.read_bytes() == expected


@pytest.mark.parametrize("capture_iid_receipt", [False, True])
def test_write_json_multi_flush_utf8_boundaries_stay_byte_identical(tmp_path: Path, monkeypatch, capture_iid_receipt: bool):
    """Force frequent flushes (~64 chars) across multi-byte Vietnamese strings to prove zero boundary corruption."""
    monkeypatch.setattr(pipeline, "_JSON_WRITE_BUFFER_CHARS", 64)
    # Also verify _ReceiptWriter default picks up small flush_chars cleanly when instantiated directly
    orig_init = pipeline._ReceiptWriter.__init__
    monkeypatch.setattr(
        pipeline._ReceiptWriter,
        "__init__",
        lambda self, handle, *, hash_bytes=True, flush_chars=64: orig_init(
            self, handle, hash_bytes=hash_bytes, flush_chars=flush_chars
        ),
    )
    payload = {
        "session": "2026-12-21",
        "records": {
            f"VN{i:03d}": {
                "title": f"Cổ phiếu Việt Nam số {i} — Thanh khoản & dòng tiền ₫",
                "values": [-0.0, 1e-7, 1e22, 10**25 + i, True, False, None, {}, []],
            }
            for i in range(80)
        },
    }
    target = tmp_path / "multiflush.json"
    expected = (json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")

    receipt = pipeline._write_json(target, payload, capture_iid_receipt=capture_iid_receipt)
    written = target.read_bytes()
    assert written == expected
    if capture_iid_receipt:
        assert receipt is not None
        assert receipt.size == len(expected)
        assert receipt.serialized_sha256 == hashlib.sha256(expected).hexdigest()


@pytest.mark.parametrize("capture_iid_receipt", [False, True])
def test_write_json_fallback_when_c_encoder_unavailable(tmp_path: Path, monkeypatch, capture_iid_receipt: bool):
    monkeypatch.setattr(pipeline, "_c_make_encoder", None)
    payload = {"z": [1, -0.0, "Việt Nam"], "a": {}, "b": []}
    target = tmp_path / "fallback.json"
    expected = (json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")

    receipt = pipeline._write_json(target, payload, capture_iid_receipt=capture_iid_receipt)
    assert target.read_bytes() == expected
    if capture_iid_receipt:
        assert receipt is not None
        assert receipt.size == len(expected)
        assert receipt.serialized_sha256 == hashlib.sha256(expected).hexdigest()


@pytest.mark.parametrize("capture_iid_receipt", [False, True])
@pytest.mark.parametrize(
    "bad_value, expected_exc",
    [
        pytest.param({"valid": 1, "bad": {1, 2, 3}}, TypeError, id="set-value"),
        pytest.param({"records": {f"K{i:02d}": {"bad": {i}} for i in range(70)}}, TypeError, id="set-in-large-records"),
        pytest.param(MappingProxyType({"a": 1}), TypeError, id="mappingproxy-top-level"),
        pytest.param({(1, 2): "bad-key"}, TypeError, id="tuple-dict-key"),
    ],
)
def test_failing_value_preserves_prior_file_and_leaves_no_temp(
    tmp_path: Path, capture_iid_receipt: bool, bad_value, expected_exc
):
    target = tmp_path / "artifact.json"
    prior_bytes = b'{"prior": "intact"}\n'
    target.write_bytes(prior_bytes)

    with pytest.raises(expected_exc):
        pipeline._write_json(target, bad_value, capture_iid_receipt=capture_iid_receipt)

    assert target.read_bytes() == prior_bytes
    assert not target.with_name(target.name + ".tmp").exists()
    assert list(tmp_path.iterdir()) == [target]


@pytest.mark.parametrize("capture_iid_receipt", [False, True])
def test_circular_reference_preserves_prior_file_and_leaves_no_temp(tmp_path: Path, capture_iid_receipt: bool):
    target = tmp_path / "circular.json"
    prior_bytes = b'{"prior": "safe"}\n'
    target.write_bytes(prior_bytes)

    circ: dict = {"records": {f"T{i:02d}": {"ok": i} for i in range(70)}}
    circ["records"]["T35"]["loop"] = circ

    with pytest.raises(ValueError, match="Circular reference"):
        pipeline._write_json(target, circ, capture_iid_receipt=capture_iid_receipt)

    assert target.read_bytes() == prior_bytes
    assert not target.with_name(target.name + ".tmp").exists()


def test_short_write_raises_canonical_short_write_error(tmp_path: Path):
    class _ShortHandle:
        def write(self, data: bytes) -> int:
            return max(0, len(data) - 1)

    writer = pipeline._ReceiptWriter(_ShortHandle(), hash_bytes=True)
    writer.write('{"a": 1}')
    with pytest.raises(OSError, match="INTEGRATED_DECISION_CANONICAL_SHORT_WRITE"):
        writer.flush()


def test_size_mismatch_raises_canonical_write_size_mismatch(tmp_path: Path, monkeypatch):
    target = tmp_path / "mismatch.json"
    orig_flush = pipeline._ReceiptWriter.flush

    def skewed_flush(self):
        orig_flush(self)
        self.size += 1

    monkeypatch.setattr(pipeline._ReceiptWriter, "flush", skewed_flush)
    with pytest.raises(pipeline.CanonicalPostCloseError, match="INTEGRATED_DECISION_CANONICAL_WRITE_SIZE_MISMATCH"):
        pipeline._write_json(target, {"session": "2026-12-21"}, capture_iid_receipt=True)


def test_streamed_write_keeps_peak_allocation_bounded(tmp_path: Path):
    """Ensure writing a multi-MB IID-shaped payload keeps peak Python allocation O(buffer), not O(file)."""
    payload = {
        "session": "2026-12-21",
        "records": {
            f"VN{i:04d}": {"name": "Cổ phiếu Việt Nam " + ("x" * 1600), "vals": list(range(60))}
            for i in range(7000)
        },
    }
    target = tmp_path / "bounded.json"
    tracemalloc.start()
    receipt = pipeline._write_json(target, payload, capture_iid_receipt=True)
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    assert receipt is not None
    assert receipt.size > 15_000_000
    # Peak Python allocation during streaming stays bounded (~8-10 MiB buffer), well below serialized size.
    assert peak < receipt.size
    assert target.read_bytes() == (json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")
