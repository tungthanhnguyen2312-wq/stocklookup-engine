"""Parity with the retained velocity, Volume V2 and publication byte contracts."""
import random
import sqlite3

import pytest

from stocklookup_core.decision.volume_and_flow_retained_v2 import _TradingDates
from stocklookup_core.research import multi_session_signal_velocity as velocity
from stocklookup_core.research import observer_stream as stream
from stocklookup_core.research import flow_price_divergence_shadow as divergence
from stocklookup_core.tactical import volume_and_flow_context_v2 as volume
from test_multi_session_signal_velocity import _decision, _fixture


@pytest.mark.parametrize("name", velocity.AXES)
def test_online_history_matches_every_prefix_including_reappearing_epochs(name):
    rng = random.Random(17)
    history, prior = velocity._History(), []
    for i in range(240):
        row = {"session": str(i), "state": rng.choice(["UNAVAILABLE", *velocity.RANK[name]])}
        if name == "fundamental_trajectory":
            row["policy_epoch"] = rng.choice(["A", "B", "C"])
        prior.append(row)
        assert history.observe(name, row) == velocity._trajectory(name, prior)
    assert sum(len(e.recent) for e in history.epochs.values()) <= 15


def test_streamed_bytes_replay_and_tamper_outside_consumed_session(tmp_path, monkeypatch):
    days = ["2026-01-02", "2026-01-05", "2026-01-06"]
    _fixture(tmp_path, [(day, _decision(day)) for day in days])
    reference = velocity.build_from_retained_root(tmp_path)
    def discover(consume):
        return velocity.discover_retained_snapshots(tmp_path, project_axes=True, on_qualified=consume)
    output = tmp_path / "velocity.json"
    velocity.write_immutable(output, reference)
    original = output.read_bytes()
    result = stream.write_velocity(output, days[-1], discover)
    assert result["artifact_identity"] == reference["artifact_identity"]
    assert output.read_bytes() == original
    monkeypatch.setattr(stream, "_SMALL_INPUT", 0)
    projection = stream.read_velocity(output, days[-1])
    assert projection["records"] == reference["records"][-1:]
    assert divergence.accept_velocity_for_flow(projection, reference_session=days[-1]) == (
        divergence.accept_velocity_for_flow(reference, reference_session=days[-1]))
    with pytest.raises(ValueError):
        stream.check_velocity_identity(projection, days[0])
    projection["records"][0]["ticker"] = "changed"
    with pytest.raises(ValueError):
        stream.check_velocity_identity(projection, days[-1])
    bad = tmp_path / "bad.json"
    bad.write_bytes(original.replace(b'"FPT"', b'"XXX"', 1))
    with pytest.raises(ValueError):
        stream.read_velocity(bad, days[-1])
    with pytest.raises(ValueError, match="IMMUTABLE"):
        stream.write_velocity(bad, days[-1], discover)
    absent = tmp_path / "absent.json"
    with pytest.raises(ValueError, match="NOT_QUALIFIED"):
        stream.write_velocity(absent, "2026-12-31", discover)
    assert not absent.exists()


def test_volume_sealing_and_file_match_native_bytes_without_whole_encoding(tmp_path, monkeypatch):
    value = {"records": {"FPT": {"ticker": "FPT", "labels": ["giá", None, 2.5]}},
             "aggregates": {}, "snapshot_identity": "ignored"}
    expected = volume.market.content_identity(value, kind=volume.CONTRACT_VERSION)
    monkeypatch.setattr(volume.market, "canonical", lambda _: pytest.fail("whole artifact"))
    volume.seal(value)
    volume.verify(value, volume.CONTRACT_VERSION)
    assert expected.items() <= value.items()
    old, new = tmp_path / "old", tmp_path / "new"
    divergence.write_immutable(old, value)
    stream.write_volume(new, value)
    assert old.read_bytes() == new.read_bytes()
    value["records"]["FPT"]["ticker"] = "XXX"
    with pytest.raises(ValueError):
        volume.verify(value, volume.CONTRACT_VERSION)
    with pytest.raises(ValueError, match="IMMUTABLE"):
        stream.write_volume(new, value)
    assert old.read_bytes() == new.read_bytes()


def test_dates_are_exact_and_only_last_ticker_is_resident():
    with sqlite3.connect(":memory:") as db:
        db.execute("CREATE TABLE ohlcv(ticker TEXT, date TEXT)")
        db.executemany("INSERT INTO ohlcv VALUES(?,?)",
                       [(ticker, str(i)) for ticker in ("A", "B") for i in range(1200)] + [("B", "1")])
        dates = _TradingDates(db)
        for ticker in ("B", "C", "A", "B"):
            expected = {day for name, day in db.execute("SELECT DISTINCT ticker, date FROM ohlcv")
                        if name == ticker}
            assert dates.get(ticker, set()) == expected
            assert dates.days == expected


def test_per_ticker_flow_matches_full_input_including_missing_and_outside_cohort():
    from test_contextual_technical_features import ASOF
    from test_volume_and_flow_context import foreign

    series, dates = foreign(20)
    inputs = dict(session=ASOF, tickers=["VNM", "AAA", "ZZZ"], relationship_views={},
                  exhaustive_dates={"VNM": dates}, sectors={"VNM": "A", "AAA": "A"})
    eager = volume.build_artifact(flow_series={"VNM": series}, **inputs)
    seen = []

    def load(ticker):
        seen.append(ticker)
        return series if ticker == "VNM" else None

    streamed = volume.build_artifact(flow_loader=load, flow_series={}, **inputs)
    assert seen == ["AAA", "VNM", "ZZZ"]
    assert streamed == eager
    assert volume.t0_projection(streamed) == volume.t0_projection(eager)
    with pytest.raises(ValueError, match="OUTSIDE_DECLARED_UNIVERSE"):
        volume.build_artifact(flow_series={"BAD": series}, **inputs)
