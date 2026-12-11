"""L8 structure base setup watch: deterministic rule, no look-ahead, cap, explicit boundaries."""
import datetime as dt
import copy
import pytest

import stocklookup_core.tactical.structure_base_setup_watch as m
from stocklookup_core.evidence.record_artifact_loading import load_record_artifact


def _sessions(n):
    day = dt.date(2026, 1, 1)
    out = []
    while len(out) < n:
        if day.weekday() < 5:
            out.append(day.isoformat())
        day += dt.timedelta(days=1)
    return out


def _bars(last_close=9.9, last_volume=1_000_000.0, base_hi=10.0, base_lo=9.2, n=130):
    """Decline, then a 20-session tight base with a higher low, then the T0 bar."""
    sessions = _sessions(n)
    bars = []
    for k, s in enumerate(sessions[:-1]):
        if k < n - 21:  # wide, active history
            close = 14.0 - 4.0 * k / (n - 21)
            bars.append((s, close * 1.04, close * 0.96, close, 1_200_000.0))
        else:  # base: first half lows at base_lo, second half higher lows, quiet volume
            j = k - (n - 21)
            low = base_lo if j < 10 else base_lo + 0.3
            bars.append((s, base_hi if j % 5 == 0 else base_hi - 0.2, low, (base_hi + low) / 2, 600_000.0))
    bars.append((sessions[-1], max(last_close, base_hi - 0.1), last_close - 0.1, last_close, last_volume))
    return sessions[-1], bars


def test_near_pivot_and_fired_and_extended():
    session, bars = _bars(last_close=9.9)
    f = m.features(bars, session)
    assert f["pivot"] == 10.0 and f["base_low"] == 9.2 and f["higher_low"]
    assert m.classify(f) == "NEAR_PIVOT"
    session, bars = _bars(last_close=10.3, last_volume=2_000_000.0)
    assert m.classify(m.features(bars, session)) == "JUST_FIRED"
    session, bars = _bars(last_close=10.3, last_volume=700_000.0)  # fire without volume expansion
    assert m.classify(m.features(bars, session)) is None
    session, bars = _bars(last_close=10.7, last_volume=2_000_000.0)  # > 5 % past pivot: extended
    assert m.classify(m.features(bars, session)) is None
    session, bars = _bars(last_close=9.4)  # 6 % below pivot: not near
    assert m.classify(m.features(bars, session)) is None


def test_wide_base_and_short_history_and_stale_session_do_not_qualify():
    session, bars = _bars(base_lo=8.0)  # width 25 %
    assert m.classify(m.features(bars, session)) is None
    session, bars = _bars()
    assert m.features(bars[-100:], session) is None
    assert m.features(bars, "2099-01-01") is None  # the T0 bar must be the session itself


def test_features_ignore_future_bars():
    session, bars = _bars(last_close=9.9)
    future = bars + [("2099-01-01", 50.0, 1.0, 40.0, 9e9)]
    assert m.features(future, session) is None  # never evaluates with a later bar present


def test_build_caps_orders_excludes_and_carries_boundaries():
    session, bars = _bars(last_close=9.9)
    by = {f"T{k:02d}": bars for k in range(14)}
    by["XFIRE"] = _bars(last_close=10.3, last_volume=2_000_000.0)[1]
    records = {t: {"research_action_posture": "WAIT_FOR_CONFIRMATION"} for t in by}
    records["T00"] = {"research_action_posture": "INITIATE_ON_BREAKOUT"}
    out = m.build(session=session, bars_by_ticker=by, current_records=records)
    assert out["qualifying_count"] == 14 and out["listed_count"] == m.MAX_LISTED == len(out["setups"])
    assert "T00" not in [s["ticker"] for s in out["setups"]] + out["overflow_tickers"]
    first = out["setups"][0]
    assert first["trigger"]["reference_level"] == first["failure"]["reference_level"] == first["pivot"]
    assert first["invalidation"]["reference_level"] == first["base_low"] < first["pivot"]
    assert out["authority_boundary"]["does_not_change_posture_tier_strategy_or_ordering"] is True
    assert out == m.build(session=session, bars_by_ticker=dict(reversed(list(by.items()))), current_records=records)


def test_collector_sink_sees_every_record_in_the_single_decode(tmp_path):
    session, bars = _bars()
    obs = [{"session": s, "high": h, "low": lo, "close": c, "volume": v} for s, h, lo, c, v in bars]
    path = tmp_path / "snap.json"
    import json
    path.write_text(json.dumps({"records": {"AAA": {"observations": obs}, "BBB": {"observations": obs[:5]}}, "z": 1}), encoding="utf-8")
    store, sink = m.collector()
    loaded = load_record_artifact(path, record_tickers=["BBB"], record_sink=sink)
    assert list(loaded["records"]) == ["BBB"] and loaded["z"] == 1
    assert set(store) == {"AAA", "BBB"} and len(store["AAA"]) == m.RETAINED_BARS and store["AAA"][-1][0] == session


@pytest.mark.parametrize("observations", [None, 7, "bad", [None], [{"session": "x", "high": float("nan"), "low": 1, "close": 1, "volume": 0}]])
def test_corrupt_observations_are_ticker_local(observations):
    assert m.compact_bars({"observations": observations}) == []


@pytest.mark.parametrize("field,value", [("high", 0), ("low", -1), ("close", float("inf")), ("volume", -1), ("volume", True), ("volume", 10 ** 1000)])
def test_invalid_ohlcv_and_duplicate_sessions_are_not_stretched_into_history(field, value):
    obs = {"session": "2026-12-10", "high": 10, "low": 9, "close": 9.5, "volume": 100}
    assert m.compact_bars({"observations": [obs, copy.deepcopy(obs)]}) == []
    assert m.compact_bars({"observations": [{**obs, field: value}]}) == []


def test_bad_ticker_cannot_remove_good_ticker_and_original_window_is_preserved():
    session, bars = _bars()
    bad = [(s, 0, lo, c, v) for s, hi, lo, c, v in bars]
    result = m.build(session=session, bars_by_ticker={"BAD": bad, "GOOD": bars, "MALFORMED": [None] * 121},
                     current_records={t: {"research_action_posture": "WAIT_FOR_CONFIRMATION"}
                                      for t in ("BAD", "GOOD", "MALFORMED")})
    assert [r["ticker"] for r in result["setups"]] == ["GOOD"]
    # Preserve the original evaluated rule; T-10 is deliberately not added in this hardening.
    i = len(bars) - 1
    assert m.features(bars, session)["higher_low"] == (min(b[2] for b in bars[i-9:i+1]) > min(b[2] for b in bars[i-20:i-10]))
