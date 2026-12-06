"""Golden financial benchmark v1 (Phase 2): protected fixture identity, schema and comparator."""
import copy
from decimal import Decimal

import pytest

import _golden_benchmark as gb

# Protected baseline: built by the HL from the independently reconciled and adjudicated v0
# (program evidence golden_benchmark_evidence/v1, CRLF build sha256 cb343cbe...6da19).
# LF-normalized digest. Never edit to make an engine pass.
BENCHMARK_SHA256 = "c67d5aaecb10a34b774f7cbab360e9c0f13a2feb6904db1b7000ba52e6dcd941"
GOLDEN_ISSUERS = ["HPG", "SSI", "PAN", "POW", "EVF", "NVL", "HAH", "VCB"]


@pytest.fixture(scope="module")
def bench():
    assert gb.file_sha256(gb.BENCHMARK_PATH) == BENCHMARK_SHA256
    return gb.load()


def _by_id(bench, rid):
    return next(r for r in bench["records"] if r["record_id"] == rid)


def test_fixture_is_well_formed_and_covers_the_golden_set(bench):
    assert gb.validate(bench) == []
    assert bench["issuers"] == GOLDEN_ISSUERS
    assert {r["issuer"] for r in bench["records"]} == set(GOLDEN_ISSUERS)
    assert len(bench["source_files"]) == 19 and len(bench["records"]) == 311
    assert bench["summary"]["by_value_state"] == {"PRINTED": 233, "NOT_PRINTED": 71, "PRINTED_DASH": 5, "NOT_APPLICABLE": 2}


def test_tolerances_are_the_fixed_unit_tolerances(bench):
    assert gb.UNIT_TOLERANCE == {
        "VND": {"kind": "RELATIVE", "max_relative_error": Decimal("0.001")},
        "SHARES": {"kind": "EXACT"},
        "VND_PER_SHARE": {"kind": "ABSOLUTE", "max_absolute_error": Decimal("0.5")},
        "PERCENT_OF_PAR": {"kind": "EXACT"},
    }
    loosened = copy.deepcopy(bench)
    rec = next(r for r in loosened["records"] if r.get("unit") == "VND" and r["value_state"] == "PRINTED")
    rec["tolerance"]["max_relative_error"] = 0.01
    assert gb.validate(loosened) == [f"{rec['record_id']}:TOLERANCE_NOT_THE_FIXED_UNIT_TOLERANCE"]


@pytest.mark.parametrize("mutate, code", [
    (lambda r: r["source"].__setitem__("file_sha256", "0" * 64), "SOURCE_FILE_HASH_UNBOUND"),
    (lambda r: r.__setitem__("value_base_unit", str(int(r["value_base_unit"]) + 1)), "BASE_UNIT_NOT_NORMALIZED_TIMES_SCALE"),
    (lambda r: r.__setitem__("derived_form_category_basis", "PRINTED"), "DERIVED_CATEGORY_NOT_SEPARATED"),
    (lambda r: r.__setitem__("record_id", "HPG|FY2025|npat_parent"), "DUPLICATE_RECORD_ID"),
])
def test_validator_rejects_identity_and_value_drift(bench, mutate, code):
    broken = copy.deepcopy(bench)
    mutate(_by_id(broken, "HPG|FY2025|npat"))
    assert any(p.endswith(code) for p in gb.validate(broken))


def test_absent_states_never_carry_a_value(bench):
    broken = copy.deepcopy(bench)
    rec = next(r for r in broken["records"] if r["value_state"] == "NOT_PRINTED")
    rec["value_normalized"] = "0"
    assert f"{rec['record_id']}:ABSENT_STATE_CARRIES_A_VALUE" in gb.validate(broken)


def test_reference_observations_pass_every_record(bench):
    obs = gb.reference_observations(bench, benchmark_sha256=BENCHMARK_SHA256)
    result = gb.compare(bench, obs, benchmark_sha256=BENCHMARK_SHA256)
    assert result["all_pass"] and result["counts"] == {"PASS": 311}


def _compare_one(bench, rid, row):
    obs = gb.reference_observations(bench, benchmark_sha256=BENCHMARK_SHA256)
    if row is None:
        obs["observations"].pop(rid, None)
    else:
        obs["observations"][rid] = row
    return gb.compare(bench, obs, benchmark_sha256=BENCHMARK_SHA256)["verdicts"][rid]


def test_numeric_tolerance_boundaries(bench):
    vnd = _by_id(bench, "HPG|FY2025|npat")
    sha = vnd["source"]["file_sha256"]
    expected = Decimal(vnd["value_base_unit"])
    edge = expected + expected * Decimal("0.001")
    assert _compare_one(bench, vnd["record_id"], {"value": str(edge), "source_file_sha256": sha}) == "PASS"
    assert _compare_one(bench, vnd["record_id"], {"value": str(edge + 1), "source_file_sha256": sha}) == "FAIL_VALUE"
    shares = next(r for r in bench["records"] if r.get("unit") == "SHARES" and r["value_state"] == "PRINTED")
    off_by_one = {"value": str(int(shares["value_base_unit"]) + 1), "source_file_sha256": shares["source"]["file_sha256"]}
    assert _compare_one(bench, shares["record_id"], off_by_one) == "FAIL_VALUE"
    eps = next(r for r in bench["records"] if r.get("unit") == "VND_PER_SHARE" and r["value_state"] == "PRINTED")
    row = {"value": str(Decimal(eps["value_base_unit"]) + Decimal("0.5")), "source_file_sha256": eps["source"]["file_sha256"]}
    assert _compare_one(bench, eps["record_id"], row) == "PASS"
    row["value"] = str(Decimal(eps["value_base_unit"]) + Decimal("0.51"))
    assert _compare_one(bench, eps["record_id"], row) == "FAIL_VALUE"


def test_floats_are_refused(bench):
    vnd = _by_id(bench, "HPG|FY2025|npat")
    with pytest.raises(TypeError, match="FLOAT"):
        _compare_one(bench, vnd["record_id"], {"value": float(vnd["value_base_unit"]), "source_file_sha256": vnd["source"]["file_sha256"]})


def test_missing_wrong_document_and_fabricated_values_fail(bench):
    vnd = _by_id(bench, "HPG|FY2025|npat")
    assert _compare_one(bench, vnd["record_id"], None) == "FAIL_MISSING"
    other = next(f["sha256"] for f in bench["source_files"] if f["sha256"] != vnd["source"]["file_sha256"])
    assert _compare_one(bench, vnd["record_id"], {"value": vnd["value_base_unit"], "source_file_sha256": other}) == "FAIL_SOURCE_DOCUMENT"
    absent = next(r for r in bench["records"] if r["value_state"] == "NOT_PRINTED" and r["value_kind"] == "NUMERIC")
    assert _compare_one(bench, absent["record_id"], {"value": "0", "source_file_sha256": absent["source"]["file_sha256"]}) == "FAIL_FABRICATED"
    assert _compare_one(bench, absent["record_id"], {"value": None}) == "PASS"


def test_printed_dash_zero_needs_dash_provenance(bench):
    dash = next(r for r in bench["records"] if r.get("expected_engine_behaviour") == "NULL_OR_ZERO_WITH_DASH_PROVENANCE")
    sha = dash["source"]["file_sha256"]
    assert _compare_one(bench, dash["record_id"], {"value": "0", "source_file_sha256": sha, "provenance": "PRINTED_DASH"}) == "PASS"
    assert _compare_one(bench, dash["record_id"], {"value": "0", "source_file_sha256": sha}) == "FAIL_FABRICATED"
    strict = next(r for r in bench["records"] if r["value_state"] == "PRINTED_DASH"
                  and r["expected_engine_behaviour"] == "MUST_BE_NULL_OR_UNAVAILABLE_NEVER_A_NUMBER")
    row = {"value": "0", "source_file_sha256": strict["source"]["file_sha256"], "provenance": "PRINTED_DASH"}
    assert _compare_one(bench, strict["record_id"], row) == "FAIL_FABRICATED"


def test_identifier_and_text_comparison(bench):
    form = next(r for r in bench["records"] if r["field"] == "form_identifier")
    sha = form["source"]["file_sha256"]
    assert _compare_one(bench, form["record_id"], {"value": "  " + form["value_normalized"].replace(" ", "  "), "source_file_sha256": sha}) == "PASS"
    assert _compare_one(bench, form["record_id"], {"value": form["derived_form_category"], "source_file_sha256": sha}) == "FAIL_VALUE"
    circ = next(r for r in bench["records"] if r["field"] == "accounting_circular" and r["value_state"] == "PRINTED")
    sha = circ["source"]["file_sha256"]
    assert _compare_one(bench, circ["record_id"], {"value": list(reversed(circ["value_normalized"])), "source_file_sha256": sha}) == "PASS"
    extra = circ["value_normalized"] + circ.get("authorities_cited_elsewhere_in_filing", ["TT 200/2014/TT-BTC"])
    assert _compare_one(bench, circ["record_id"], {"value": extra, "source_file_sha256": sha}) == "FAIL_VALUE"


def test_observation_binding_is_enforced(bench):
    obs = gb.reference_observations(bench, benchmark_sha256="0" * 64)
    with pytest.raises(ValueError, match="BINDING"):
        gb.compare(bench, obs, benchmark_sha256=BENCHMARK_SHA256)
    obs = gb.reference_observations(bench, benchmark_sha256=BENCHMARK_SHA256)
    obs["observations"]["XXX|FY2025|npat"] = {"value": "1"}
    with pytest.raises(ValueError, match="UNKNOWN"):
        gb.compare(bench, obs, benchmark_sha256=BENCHMARK_SHA256)
