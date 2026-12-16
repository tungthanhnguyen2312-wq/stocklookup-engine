"""L9: Screener prices the produced session, and a lagging snapshot is visibly flagged."""
from __future__ import annotations

import csv
import io
import json
from pathlib import Path

import pytest

import stocklookup_core.decision.canonical_current_product_projections as projections
import stocklookup_core.decision.canonical_dashboard_runtime_release as runtime_release
from stocklookup_core.decision.screener_master_projection import (
    PRICE_FRESHNESS_CURRENT,
    PRICE_FRESHNESS_NO_PRICED_ROWS,
    PRICE_FRESHNESS_SNAPSHOT_SESSION_LAG,
    build_projection,
)

SESSION = "2026-12-10"
PREVIOUS = "2026-12-09"


def _row(ticker, date, close=15.4):
    return {"ticker": ticker, "date": date if close is not None else "", "close": "" if close is None else close,
            "chg_today_pct": "", "listing_exchange": "HOSE", "exchange": "HSX",
            "canonical_observation_status": "EXACT_SESSION_RETAINED" if close is not None else "UNAVAILABLE_NO_EXACT_SESSION_OBSERVATION",
            "canonical_price_basis": "B" if close is not None else ""}


def test_price_freshness_current_when_snapshot_prices_session():
    out = build_projection(snapshot_rows=[_row("PAN", SESSION), _row("HPG", SESSION, None)], requested_at="t", as_of_session=SESSION)
    block = out["price_freshness"]
    assert block["status"] == PRICE_FRESHNESS_CURRENT
    assert (block["priced_count"], block["priced_current_session_count"], block["priced_not_current_session_count"]) == (1, 1, 0)
    assert block["snapshot_price_session"] == SESSION and block["reason"] is None


def test_price_freshness_flags_one_session_lag_without_rewriting_prices():
    out = build_projection(snapshot_rows=[_row("PAN", PREVIOUS), _row("HPG", PREVIOUS, 27.0)], requested_at="t", as_of_session=SESSION)
    block = out["price_freshness"]
    assert block["status"] == PRICE_FRESHNESS_SNAPSHOT_SESSION_LAG
    assert block["priced_not_current_session_count"] == 2
    assert block["reason"] == f"SCREEN_SNAPSHOT_PRICES_{PREVIOUS}_NOT_{SESSION}"
    assert out["cards"]["PAN"]["price"]["value"] == 15.4
    assert out["cards"]["PAN"]["price"]["freshness"] == "STALE_BUT_RESEARCH_USABLE"


def test_price_freshness_no_priced_rows():
    out = build_projection(snapshot_rows=[{**_row("PAN", SESSION, None), "date": SESSION}], requested_at="t", as_of_session=SESSION)
    assert out["price_freshness"]["status"] == PRICE_FRESHNESS_NO_PRICED_ROWS


def _snapshot_document(session=SESSION):
    records = {}
    for ticker, close in (("AAA", 10.0), ("PAN", 16.45), ("ZZZ", None)):
        observations = [{"session": PREVIOUS, "close": 1.0, "price_basis": "B", "retrieved_at": "r0"}]
        if close is not None:
            observations.append({"session": session, "close": close, "price_basis": "B", "retrieved_at": "r1",
                                 "nested": {"k": [1, {"x": "\"quoted\"\\n"}]}})
        records[ticker] = {"observations": observations, "ticker": ticker}
    return {"artifact_type": "P3F9", "candidate_count": 3, "records": records,
            "resolved_completed_session": session, "retained_snapshot_session": session,
            "snapshot_identity": "p3f9_exact_session_snapshot:abc"}


@pytest.mark.parametrize("newline", ["\n", "\r\n"])
def test_bounded_reader_matches_full_load(tmp_path, newline):
    path = tmp_path / "p3f9b_mva_exact_session_snapshot.json"
    text = json.dumps(_snapshot_document(), indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    path.write_bytes(text.replace("\n", newline).encode("utf-8"))
    reduced = runtime_release._exact_session_observations_bounded(path, SESSION)
    full = json.loads(text)
    expected = {ticker: {"observations": [o for o in record["observations"] if o["session"] == SESSION]}
                for ticker, record in full["records"].items()}
    assert reduced["records"] == expected
    assert reduced["header"]["snapshot_identity"] == "p3f9_exact_session_snapshot:abc"


def test_bounded_reader_supports_compact_layout_and_excludes_other_session(tmp_path):
    compact = tmp_path / "compact.json"
    compact.write_text(json.dumps(_snapshot_document()), encoding="utf-8")
    assert runtime_release._exact_session_observations_bounded(compact, SESSION)["records"]["PAN"]["observations"][0]["close"] == 16.45
    other = tmp_path / "other.json"
    other.write_text(json.dumps(_snapshot_document(PREVIOUS), indent=2, sort_keys=True), encoding="utf-8")
    assert runtime_release._exact_session_observations_bounded(other, SESSION)["records"] is None


def _inputs():
    descriptive = {"artifact_identity": "desc:1", "session": SESSION,
                   "records": {t: {"sector_classification": {"entity_class": "corporate"}} for t in ("AAA", "PAN", "ZZZ")}}
    tactical = {"artifact_identity": "tact:1", "session": SESSION, "records": {"PAN": {"ticker_structure_state": "UP", "signals": {"return_1d": 0.068}}}}
    official = {"artifact_identity": "official:1", "records": {t: {"exchange_or_market": "HOSE", "official_source": "HOSE", "instrument_class_status": "STOCK",
                                "current_universe_status": "LISTED"} for t in ("AAA", "PAN", "ZZZ")}}
    return descriptive, tactical, official


def test_exact_session_csv_rows_match_release_csv_bytes(tmp_path):
    descriptive, tactical, official = _inputs()
    exact = {"records": {"PAN": {"observations": [{"session": SESSION, "close": 16.45, "price_basis": "B", "retrieved_at": "r1"}]}}}
    rows, live = runtime_release.exact_session_snapshot_rows(
        SESSION, descriptive=descriptive, tactical=tactical, official_universe=official, exact_snapshot=exact)
    assert [row["ticker"] for row in live] == ["PAN"]
    runtime_release._write_csv(tmp_path / "screen_snapshot.csv", runtime_release.SNAPSHOT_FIELDS, rows)
    with (tmp_path / "screen_snapshot.csv").open(encoding="utf-8-sig", newline="") as handle:
        released = list(csv.DictReader(handle))
    assert runtime_release.exact_session_snapshot_csv_rows(rows) == released


def _write_runtime_csv(path: Path, session: str) -> None:
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=runtime_release.SNAPSHOT_FIELDS, lineterminator="\n", extrasaction="ignore")
    writer.writeheader()
    writer.writerow({"ticker": "PAN", "date": session, "close": 15.4})
    path.write_text(buffer.getvalue(), encoding="utf-8")


def _registry_stub(monkeypatch):
    import stocklookup_core.evidence.session_registry as registry
    monkeypatch.setattr(registry, "load_registry", lambda root: {
        "sessions": {SESSION: {"descriptive": {"path": "d.json", "artifact_identity": "desc:1"},
                              "tactical": {"artifact_identity": "tact:1"},
                              "official_universe": {"artifact_identity": "official:1"}}}})


def test_resolver_prefers_runtime_snapshot_when_it_prices_session(tmp_path):
    path = tmp_path / "screen_snapshot.csv"
    _write_runtime_csv(path, SESSION)
    rows, identity, resolution = projections.resolve_current_screen_snapshot_rows(
        root=tmp_path, session=SESSION, snapshot_path=path, registry_inputs={})
    assert rows[0]["date"] == SESSION and identity == projections._snapshot_rows_identity(SESSION, rows)
    assert resolution["status"] == projections.SCREEN_SNAPSHOT_RUNTIME_CURRENT


def test_resolver_rebuilds_exact_session_rows_when_runtime_lags(tmp_path, monkeypatch):
    path = tmp_path / "screen_snapshot.csv"
    _write_runtime_csv(path, PREVIOUS)
    _registry_stub(monkeypatch)
    monkeypatch.setattr(runtime_release, "resolve_exact_session_observations", lambda root, session, descriptive_path: {
        "records": {"PAN": {"observations": [{"session": SESSION, "close": 16.45, "price_basis": "B", "retrieved_at": "r1"}]}},
        "snapshot_identity": "p3f9_exact_session_snapshot:abc"})
    descriptive, tactical, official = _inputs()
    rows, identity, resolution = projections.resolve_current_screen_snapshot_rows(
        root=tmp_path, session=SESSION, snapshot_path=path,
        registry_inputs={"descriptive": descriptive, "tactical": tactical, "official_universe": official})
    pan = next(row for row in rows if row["ticker"] == "PAN")
    assert (pan["date"], pan["close"]) == (SESSION, "16.45")
    assert identity == projections._snapshot_rows_identity(SESSION, rows)
    assert resolution == {"status": projections.SCREEN_SNAPSHOT_EXACT_SESSION_RETAINED, "snapshot_session": SESSION,
                          "previous_runtime_snapshot_session": PREVIOUS}
    out = build_projection(snapshot_rows=rows, requested_at="t", as_of_session=SESSION)
    assert out["price_freshness"]["status"] == PRICE_FRESHNESS_CURRENT


def test_resolver_falls_back_to_stale_runtime_rows_visibly(tmp_path, monkeypatch, capsys):
    path = tmp_path / "screen_snapshot.csv"
    _write_runtime_csv(path, PREVIOUS)
    _registry_stub(monkeypatch)

    def missing(root, session, descriptive_path):
        raise runtime_release.CanonicalRuntimeReleaseError("EXACT_SESSION_SNAPSHOT_AMBIGUOUS_OR_MISSING")

    monkeypatch.setattr(runtime_release, "resolve_exact_session_observations", missing)
    descriptive, tactical, official = _inputs()
    rows, identity, resolution = projections.resolve_current_screen_snapshot_rows(
        root=tmp_path, session=SESSION, snapshot_path=path,
        registry_inputs={"descriptive": descriptive, "tactical": tactical, "official_universe": official})
    assert rows[0]["date"] == PREVIOUS and identity == projections._snapshot_rows_identity(SESSION, rows)
    assert resolution["status"] == projections.SCREEN_SNAPSHOT_RUNTIME_STALE_FALLBACK
    assert "WARNING screener price snapshot lags" in capsys.readouterr().out
    out = build_projection(snapshot_rows=rows, requested_at="t", as_of_session=SESSION)
    assert out["price_freshness"]["status"] == PRICE_FRESHNESS_SNAPSHOT_SESSION_LAG


def test_resolver_refuses_descriptive_binding_mismatch(tmp_path, monkeypatch):
    path = tmp_path / "screen_snapshot.csv"
    _write_runtime_csv(path, PREVIOUS)
    _registry_stub(monkeypatch)
    descriptive, tactical, official = _inputs()
    descriptive = {**descriptive, "artifact_identity": "desc:other"}
    _rows, _identity, resolution = projections.resolve_current_screen_snapshot_rows(
        root=tmp_path, session=SESSION, snapshot_path=path,
        registry_inputs={"descriptive": descriptive, "tactical": tactical, "official_universe": official})
    assert resolution["status"] == projections.SCREEN_SNAPSHOT_RUNTIME_STALE_FALLBACK
    assert "DESCRIPTIVE_BINDING_MISMATCH" in resolution["reason"]


def test_replay_never_falls_back_to_future_runtime_prices(tmp_path):
    path = tmp_path / "screen_snapshot.csv"
    _write_runtime_csv(path, "2026-12-11")
    with pytest.raises(ValueError, match="NO_TEMPORALLY_ELIGIBLE"):
        projections.resolve_current_screen_snapshot_rows(
            root=tmp_path, session=SESSION, snapshot_path=path, registry_inputs={})


def test_unpriced_current_row_cannot_hide_stale_price(tmp_path):
    path = tmp_path / "screen_snapshot.csv"
    _write_runtime_csv(path, PREVIOUS)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(f"EMPTY,{SESSION},\n")
    rows, _, resolution = projections.resolve_current_screen_snapshot_rows(
        root=tmp_path, session=SESSION, snapshot_path=path, registry_inputs={})
    assert resolution["status"] == projections.SCREEN_SNAPSHOT_RUNTIME_STALE_FALLBACK
    assert build_projection(snapshot_rows=rows, requested_at="t", as_of_session=SESSION)["price_freshness"]["snapshot_price_session"] == PREVIOUS


def test_mixed_price_dates_are_explicit_and_future_price_is_unavailable():
    out = build_projection(snapshot_rows=[_row("AAA", PREVIOUS), _row("BBB", SESSION),
                                          _row("CCC", "2026-12-11")],
                           requested_at="t", as_of_session=SESSION)
    assert out["price_freshness"]["status"] == "SNAPSHOT_MIXED_PRICE_SESSIONS"
    assert out["price_freshness"]["reason"] == "SCREEN_SNAPSHOT_MIXED_PRICE_SESSIONS"
    assert out["cards"]["CCC"]["price"]["value"] is None
    assert out["cards"]["CCC"]["price"]["reason"] == "FUTURE_PRICE_SESSION_REFUSED"


@pytest.mark.parametrize("name", ["descriptive", "tactical", "official_universe"])
def test_resolver_requires_nonempty_identity_for_every_exact_source(tmp_path, monkeypatch, name):
    _registry_stub(monkeypatch)
    path = tmp_path / "screen_snapshot.csv"
    _write_runtime_csv(path, PREVIOUS)
    inputs = dict(zip(("descriptive", "tactical", "official_universe"), _inputs()))
    inputs[name].pop("artifact_identity")
    _, _, resolution = projections.resolve_current_screen_snapshot_rows(
        root=tmp_path, session=SESSION, snapshot_path=path, registry_inputs=inputs)
    assert f"{name.upper()}_BINDING_MISMATCH" in resolution["reason"]


def test_exact_and_runtime_branches_have_same_content_identity(tmp_path, monkeypatch):
    path = tmp_path / "screen_snapshot.csv"
    _write_runtime_csv(path, PREVIOUS)
    _registry_stub(monkeypatch)
    monkeypatch.setattr(runtime_release, "resolve_exact_session_observations", lambda *args: {
        "records": {"PAN": {"observations": [{"session": SESSION, "close": 16.45}]}},
        "snapshot_identity": "snapshot:1"})
    inputs = dict(zip(("descriptive", "tactical", "official_universe"), _inputs()))
    rows, first, _ = projections.resolve_current_screen_snapshot_rows(
        root=tmp_path, session=SESSION, snapshot_path=path, registry_inputs=inputs)
    runtime_release._write_csv(path, runtime_release.SNAPSHOT_FIELDS, rows)
    same, second, _ = projections.resolve_current_screen_snapshot_rows(
        root=tmp_path, session=SESSION, snapshot_path=path, registry_inputs=inputs)
    assert same == rows
    assert first == second


def _write_rows(path, rows):
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=runtime_release.SNAPSHOT_FIELDS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


@pytest.mark.parametrize("extra", [_row("OLD", PREVIOUS), _row("UNDATED", "", None)])
def test_future_runtime_file_is_refused_wholesale_even_with_past_or_undated_rows(tmp_path, extra):
    path = tmp_path / "screen_snapshot.csv"
    _write_rows(path, [_row("FUTURE", "2026-12-11"), extra])
    with pytest.raises(ValueError, match="NO_TEMPORALLY_ELIGIBLE"):
        projections.resolve_current_screen_snapshot_rows(root=tmp_path, session=SESSION, snapshot_path=path, registry_inputs={})


@pytest.mark.parametrize("field", ["latest_price_date", "reference_market_date"])
def test_unpriced_future_reference_date_also_refuses_whole_runtime_file(tmp_path, field):
    path = tmp_path / "screen_snapshot.csv"
    _write_rows(path, [_row("CURRENT", SESSION), {**_row("NEWCO", "", None), field: "2026-12-11"}])
    with pytest.raises(ValueError, match="NO_TEMPORALLY_ELIGIBLE"):
        projections.resolve_current_screen_snapshot_rows(root=tmp_path, session=SESSION, snapshot_path=path, registry_inputs={})


@pytest.mark.parametrize("bad_date", ["20261210", "2026-W50-4", "12/11/2026", "2026-12-11T15:00:00", "2026-02-30"])
def test_strict_date_handling_is_shared_by_resolver_and_price_view(tmp_path, bad_date):
    from stocklookup_core.decision import screener_master_projection as screen
    row = _row("BAD", bad_date)
    assert projections._snapshot_row_date(row) == "" and screen.price_session(bad_date) is None
    card = build_projection(snapshot_rows=[row], requested_at="t", as_of_session=SESSION)["cards"]["BAD"]
    assert card["price"]["value"] is None and card["price"]["reason"] == "INVALID_PRICE_SESSION"
    path = tmp_path / "screen_snapshot.csv"
    _write_rows(path, [_row("VALID", SESSION), {**_row("BAD", "", None), "date": bad_date}])
    with pytest.raises(ValueError, match="NO_TEMPORALLY_ELIGIBLE"):
        projections.resolve_current_screen_snapshot_rows(root=tmp_path, session=SESSION, snapshot_path=path, registry_inputs={})


def test_undated_price_is_explicitly_unavailable_without_dropping_ticker():
    out = build_projection(snapshot_rows=[_row("CURRENT", SESSION), _row("UNDATED", "")], requested_at="t", as_of_session=SESSION)
    assert out["cards"]["UNDATED"]["price"]["reason"] == "PRICE_SESSION_ABSENT"
    assert out["cards"]["UNDATED"]["price"]["value"] is None
    assert out["coverage"]["ticker_denominator"] == 2 and out["price_freshness"]["priced_count"] == 1
    assert out["price_freshness"]["reason"] is None


def test_stale_multidate_snapshot_keeps_denominator_and_reports_latest_priced_date(tmp_path):
    path = tmp_path / "screen_snapshot.csv"
    _write_rows(path, [_row("OLD", "2026-12-08"), _row("RECENT", PREVIOUS), _row("UNDATED", "")])
    rows, _, resolution = projections.resolve_current_screen_snapshot_rows(root=tmp_path, session=SESSION, snapshot_path=path, registry_inputs={})
    assert len(rows) == 3 and resolution["snapshot_session"] == PREVIOUS
    assert build_projection(snapshot_rows=rows, requested_at="t", as_of_session=SESSION)["cards"]["UNDATED"]["price"]["value"] is None


def test_undated_unpriced_only_runtime_file_cannot_authorize_fallback(tmp_path):
    path = tmp_path / "screen_snapshot.csv"
    _write_rows(path, [_row("UNDATED", "", None)])
    with pytest.raises(ValueError, match="NO_TEMPORALLY_ELIGIBLE"):
        projections.resolve_current_screen_snapshot_rows(root=tmp_path, session=SESSION, snapshot_path=path, registry_inputs={})


@pytest.mark.parametrize("ticker", ["PAN", " pan ", ""])
def test_identity_and_projection_refuse_duplicate_or_absent_tickers_consistently(ticker):
    rows = [_row("PAN", SESSION), _row(ticker, SESSION)]
    for build in (lambda: projections._snapshot_rows_identity(SESSION, rows),
                  lambda: build_projection(snapshot_rows=rows, requested_at="t", as_of_session=SESSION)):
        with pytest.raises(ValueError, match="SCREEN_SNAPSHOT_(DUPLICATE_TICKERS|TICKER_ABSENT)"):
            build()


def test_actual_csv_roundtrip_normalizes_none_before_identity():
    source = [{"ticker": "PAN", "date": SESSION, "close": 10, "chg_today_pct": None}]
    csv_rows = runtime_release.exact_session_snapshot_csv_rows(source)
    assert csv_rows[0]["chg_today_pct"] == ""  # actual resolver already normalizes this field
    assert projections._snapshot_rows_identity(SESSION, source) == projections._snapshot_rows_identity(
        SESSION, [{**source[0], "chg_today_pct": ""}])


@pytest.mark.parametrize("invalid", ["   ", True, {"id": 1}])
@pytest.mark.parametrize("name", ["descriptive", "tactical", "official_universe"])
def test_exact_source_identity_must_be_nonblank_string_even_when_equal(tmp_path, monkeypatch, name, invalid):
    import stocklookup_core.evidence.session_registry as registry
    _registry_stub(monkeypatch)
    document = registry.load_registry(tmp_path)
    document["sessions"][SESSION][name]["artifact_identity"] = invalid
    monkeypatch.setattr(registry, "load_registry", lambda root: document)
    inputs = dict(zip(("descriptive", "tactical", "official_universe"), _inputs()))
    inputs[name]["artifact_identity"] = invalid
    path = tmp_path / "screen_snapshot.csv"
    _write_runtime_csv(path, PREVIOUS)
    _, _, resolution = projections.resolve_current_screen_snapshot_rows(root=tmp_path, session=SESSION, snapshot_path=path, registry_inputs=inputs)
    assert f"{name.upper()}_BINDING_MISMATCH" in resolution["reason"]


@pytest.mark.parametrize("invalid", ["   ", True, {"id": 1}])
def test_exact_snapshot_identity_must_be_nonblank_string(tmp_path, monkeypatch, invalid):
    _registry_stub(monkeypatch)
    monkeypatch.setattr(runtime_release, "resolve_exact_session_observations", lambda *args: {"snapshot_identity": invalid})
    inputs = dict(zip(("descriptive", "tactical", "official_universe"), _inputs()))
    path = tmp_path / "screen_snapshot.csv"
    _write_runtime_csv(path, PREVIOUS)
    _, _, resolution = projections.resolve_current_screen_snapshot_rows(root=tmp_path, session=SESSION, snapshot_path=path, registry_inputs=inputs)
    assert "EXACT_SESSION_SNAPSHOT_IDENTITY_MISSING" in resolution["reason"]


def test_csv_parser_error_can_rebuild_from_exact_inputs(tmp_path, monkeypatch):
    path = tmp_path / "screen_snapshot.csv"
    path.write_text("present", encoding="utf-8")
    _registry_stub(monkeypatch)
    def corrupt(*args):
        raise csv.Error("field larger than field limit")
    monkeypatch.setattr(projections.screener_master_projection, "load_screen_snapshot_rows", corrupt)
    monkeypatch.setattr(runtime_release, "resolve_exact_session_observations", lambda *args: {
        "records": {"PAN": {"observations": [{"session": SESSION, "close": 16.45}]}}, "snapshot_identity": "snapshot:1"})
    inputs = dict(zip(("descriptive", "tactical", "official_universe"), _inputs()))
    rows, _, resolution = projections.resolve_current_screen_snapshot_rows(root=tmp_path, session=SESSION, snapshot_path=path, registry_inputs=inputs)
    assert resolution["status"] == projections.SCREEN_SNAPSHOT_EXACT_SESSION_RETAINED
    assert any(row["ticker"] == "PAN" and row["close"] == "16.45" for row in rows)


@pytest.mark.parametrize("invalid", ["   ", True, {"path": "x"}])
def test_exact_source_path_must_be_nonblank_string(tmp_path, monkeypatch, invalid):
    import stocklookup_core.evidence.session_registry as registry
    _registry_stub(monkeypatch)
    document = registry.load_registry(tmp_path)
    document["sessions"][SESSION]["descriptive"]["path"] = invalid
    monkeypatch.setattr(registry, "load_registry", lambda root: document)
    inputs = dict(zip(("descriptive", "tactical", "official_universe"), _inputs()))
    path = tmp_path / "screen_snapshot.csv"
    _write_runtime_csv(path, PREVIOUS)
    _, _, resolution = projections.resolve_current_screen_snapshot_rows(root=tmp_path, session=SESSION, snapshot_path=path, registry_inputs=inputs)
    assert "EXACT_SESSION_SNAPSHOT_INPUTS_UNAVAILABLE" in resolution["reason"]


def test_freshness_assertion_cannot_claim_session_lag_for_undated_price():
    from stocklookup_core.decision import screener_master_projection as screen
    block = screen.price_freshness_assertion({"BAD": {"price": {
        "status": screen.PRICE_AVAILABLE, "as_of": None, "freshness": screen.UNAVAILABLE}}},
        session=SESSION, snapshot_rows=[])
    assert block["status"] == "SNAPSHOT_PRICE_SESSION_UNAVAILABLE"
    assert block["reason"] == "SCREEN_SNAPSHOT_PRICE_SESSION_UNAVAILABLE"
