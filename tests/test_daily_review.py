import pandas as pd
import pytest
import daily_review as dr


def state(**kw):
    return {**dict(cash=100.0, qty=0.0, entry_price=0.0, day_start_equity=100.0, orders_today=0), **kw}


@pytest.mark.parametrize("qty,target,blocked,short_ok,want", [
    (0, 0, [], True, "WAIT (no entry signal)"),
    (0, 1, [], True, "ENTER LONG"),
    (0, -1, [], True, "ENTER SHORT"),
    (0, -1, [], False, "WAIT (short signal, blocked by Fear & Greed guard)"),
    (0, 1, ["kill switch: permanent stop"], True, "WAIT (LONG signal, blocked)"),
    (1, 1, [], True, "HOLD"),
    (1, 0, [], True, "EXIT"),
    (-1, 1, [], True, "EXIT"),
    (1, 1, ["daily loss limit hit"], True, "EXIT (risk limit)"),
    (0, 1, ["new shorts blocked after a hard stop"], True, "ENTER LONG"),
])
def test_verdict(qty, target, blocked, short_ok, want):
    assert dr.verdict(qty, target, blocked, short_ok) == want


def test_blockers():
    assert dr.blockers(state(), 10) == []
    assert "daily loss limit hit" in dr.blockers(state(cash=97.0), 10)
    assert "permanent" in dr.blockers(state(killed=True, permanently_stopped=True), 10)[0]
    assert "human approval" in dr.blockers(state(killed=True, paused_until="2027-01-30"), 10)[0]


def test_futures_equity_of_a_losing_short():
    s = state(market="futures", cash=75.0, margin=25.0, qty=-0.5, entry_price=50.0)
    assert dr.equity(s, 52.0) == pytest.approx(99.0)


def test_candles_to_cross_matches_the_real_averages():
    idx = pd.date_range("2025-01-01", periods=400, freq="4h", tz="UTC")
    close = pd.Series([100 + i * 0.1 for i in range(400)], index=idx)
    n = dr.candles_to_cross(close.to_frame("close"), -0.10)
    path = list(close) + [close.iloc[-1] * 0.9] * n
    c = pd.Series(path)
    diff = c.ewm(span=50, adjust=False).mean() - c.ewm(span=200, adjust=False).mean()
    assert diff.iloc[-1] <= 0 < diff.iloc[-2]


def test_nse_bars_uses_logged_closes_at_the_right_level(monkeypatch):
    base = pd.DataFrame({"close": [25700.0, 25600.0]}, index=pd.to_datetime(["2026-12-18", "2026-12-21"], utc=True))
    monkeypatch.setattr(dr.data, "load_csv", lambda path: base.copy())
    log = ("x  bar 2026-12-21 00:00:00+00:00 close=25562.55 target=1\n"
           "x  bar 2026-12-21 00:00:00+00:00 close=62906.95 target=1\n"
           "x  bar 2026-12-23 00:00:00+00:00 close=62990.50 target=1\n"
           "x  bar 2026-12-23 00:00:00+00:00 close=25526.00 target=1\n")
    assert dr.nse_bars("^NSEI", log)["close"].tolist() == [25700.0, 25562.55, 25526.0]
