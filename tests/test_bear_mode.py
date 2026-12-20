"""bear_ls_fg (bear-market mode, BM2+G2): weekly bear regime, shorts only inside it, the Fear & Greed
guard, paginated Binance fetch for the long look-back, and its own paper state file."""
import json
import numpy as np
import pandas as pd
from trader import backtest, data, paper
from trader.costs import FuturesCosts
from trader.risk import RiskLimits
from trader.strategy import STRATEGIES, BearLongShortFG, TrendLongShort, TrendLongShortFG, weekly_bear_regime

RAW = lambda: RiskLimits(max_daily_loss_pct=1.0, max_drawdown_pct=1.0)


def cycle_bars(weeks=150, seed=3):
    """4h candles from a Monday: rise 60 weeks, fall 50 weeks, rise again, with noise."""
    n = weeks * 42
    rng = np.random.default_rng(seed)
    drift = np.r_[np.full(60 * 42, 0.0015), np.full(50 * 42, -0.0020), np.full(max(n, 110 * 42), 0.0015)][:n]
    close = 100 * np.exp(np.cumsum(drift + rng.normal(0, 0.008, n)))
    open_ = np.r_[100.0, close[:-1]]
    idx = pd.date_range("2023-01-02", periods=n, freq="4h", tz="UTC")
    return pd.DataFrame({"open": open_, "high": np.maximum(open_, close) * 1.002,
                         "low": np.minimum(open_, close) * 0.998, "close": close, "volume": 1.0}, index=idx)


def fg_const(bars, value):
    days = pd.date_range(bars.index[0].normalize() - pd.Timedelta(days=2), bars.index[-1].normalize()
                         + pd.Timedelta(days=2), freq="D")
    return pd.Series(float(value), index=days)


def test_registered_and_lookback_covers_51_weeks():
    assert STRATEGIES["bear_ls_fg"] is BearLongShortFG
    assert BearLongShortFG.lookback >= 51 * 42
    assert BearLongShortFG().name == "bear_ls_fg_50_200"


def test_regime_detects_the_bear_leg_and_needs_50_weeks():
    b = cycle_bars()
    reg = weekly_bear_regime(b)
    assert not reg.iloc[: 51 * 42].any()                  # not enough completed weeks yet
    assert reg.iloc[: 115 * 42].any() and reg.iloc[60 * 42: 115 * 42].mean() > 0.3


def test_regime_uses_only_completed_weeks():
    b = cycle_bars()
    full = weekly_bear_regime(b)
    for k in np.random.default_rng(0).integers(2200, len(b), 40):
        assert weekly_bear_regime(b.iloc[:k]).equals(full.iloc[:k])
    # The value is constant within a week and changes only at the bar that closes at Monday 00:00 UTC
    tc = b.index + pd.Timedelta(hours=4)
    week = (tc.floor("D") - pd.to_timedelta(tc.weekday, unit="D"))
    assert (full.groupby(week).nunique() == 1).all()
    # Changing prices in the still-open week does not change any of its bars' regime
    k = 100 * 42 + 20                                     # a Thursday, mid-week
    t = b.iloc[:k].copy()
    start = week[k - 1]
    t.loc[t.index + pd.Timedelta(hours=4) > start, "close"] *= 0.3
    assert weekly_bear_regime(t).equals(full.iloc[:k])


def test_shorts_only_inside_regime_longs_unchanged():
    b = cycle_bars()
    s = BearLongShortFG(fear_greed=fg_const(b, 50))
    sig, ls = s.signals(b), TrendLongShort().signals(b)
    reg = s.last_regime
    assert (sig[~reg] >= 0).all() and (sig[reg] == ls[reg]).all()
    assert (sig[ls >= 0] == ls[ls >= 0]).all()                       # longs and flats = trend_ls / trend
    assert ((ls < 0) & ~reg).any() and (sig < 0).any()               # the filter really removes some shorts
    assert set(sig.unique()) <= {-1, 0, 1}


def test_regime_end_goes_flat_in_backtest():
    b = cycle_bars()
    s = BearLongShortFG(fear_greed=fg_const(b, 50))
    sig = s.signals(b)
    ends = s.last_regime.astype(int).diff() == -1
    for t in sig.index[ends]:
        assert sig.loc[t] >= 0


def test_fear_greed_guard_blocks_new_shorts():
    b = cycle_bars()
    run = lambda fg: backtest.run(b, BearLongShortFG(fear_greed=fg), FuturesCosts(), RAW(), 100.0, 0.0005,
                                  True, "futures")[1]
    assert (run(fg_const(b, 50))["side"] == "SHORT").any()
    assert not (run(fg_const(b, 20))["side"] == "SHORT").any()      # <= 20 blocks
    assert not (run(None)["side"] == "SHORT").any()                  # missing blocks (fail safe)
    s = BearLongShortFG(fear_greed=fg_const(b, 20)); s.signals(b)
    t = TrendLongShortFG(fear_greed=fg_const(b, 20)); t.signals(b)
    assert s.last_short_ok.equals(t.last_short_ok)                   # same G2 mechanism as trend_ls_fg


def test_no_lookahead_signals_and_guard():
    b = cycle_bars()
    rng = np.random.default_rng(2)
    days = pd.date_range(b.index[0].normalize() - pd.Timedelta(days=2), periods=len(b) // 6 + 5, freq="D")
    fg = pd.Series(rng.integers(0, 100, len(days)).astype(float), index=days)
    full = BearLongShortFG(fear_greed=fg)
    sig_full, ok_full = full.signals(b), full.last_short_ok
    for k in (2300, 3333, 4700, 5555):
        part = BearLongShortFG(fear_greed=fg)
        assert part.signals(b.iloc[:k]).equals(sig_full.iloc[:k]) and part.last_short_ok.equals(ok_full.iloc[:k])


# ---------------- paginated fetch ----------------
def fake_klines(bars, calls):
    """Stands in for data._klines: serves `bars` plus one still-forming candle, honouring limit/endTime."""
    ms = bars.index.as_unit("ms").asi8.tolist()
    ms.append(ms[-1] + 4 * 3600 * 1000)
    rows = [[t, 1.0, 1.0, 1.0, float(i), 1.0] for i, t in enumerate(ms)]

    def get(params):
        calls.append(dict(params))
        sel = [r for r in rows if "endTime" not in params or r[0] <= params["endTime"]][-params["limit"]:]
        return type("R", (), {"json": lambda self: sel})()
    return get


def test_paginated_fetch(monkeypatch):
    b = cycle_bars(70)
    calls = []
    monkeypatch.setattr(data, "_klines", fake_klines(b, calls))
    out = data.latest_binance("BTCUSDT", "4h", limit=2400)
    assert len(out) == 2400 and out.index.equals(b.index[-2400:]) and out.index.is_unique
    assert [c["limit"] for c in calls] == [1000, 1000, 401] and "endTime" not in calls[0]
    calls.clear()
    out = data.latest_binance("BTCUSDT", "4h", limit=999)            # old strategies: one call, as before
    assert calls == [{"symbol": "BTCUSDT", "interval": "4h", "limit": 1000}] and out.index.equals(b.index[-999:])
    calls.clear()
    out = data.latest_binance("BTCUSDT", "4h", limit=5000)           # short history: stops when it runs out
    assert out.index.equals(b.index) and len(calls) == 3


def test_paper_signal_matches_backtest_on_recent_bars(monkeypatch):
    b = cycle_bars()
    fg = fg_const(b, 50)
    full = BearLongShortFG(fear_greed=fg).signals(b)
    for end in (4000, 4600, len(b)):
        monkeypatch.setattr(data, "_klines", fake_klines(b.iloc[:end], []))
        live = data.latest_binance("BTCUSDT", "4h", limit=BearLongShortFG.lookback)
        live = live.assign(close=b["close"].reindex(live.index))      # fake rows carry dummy prices
        sig = BearLongShortFG(fear_greed=fg).signals(live)
        assert (sig.iloc[-200:] == full.loc[sig.index[-200:]]).all()


# ---------------- separate paper state ----------------
def test_state_file_separate_from_second_account(tmp_path, monkeypatch):
    b = cycle_bars(60)
    monkeypatch.setattr(paper, "latest_binance", lambda s, i, limit=300: b.iloc[-limit:])
    paths = set()
    for strat in (TrendLongShortFG(fear_greed=fg_const(b, 50)), BearLongShortFG(fear_greed=fg_const(b, 50))):
        paper.run("BTCUSDT", "4h", strat, FuturesCosts(), RiskLimits.new_design(), 100.0,
                  state_dir=str(tmp_path), once=True, market="futures")
        paths.add(paper.state_paths("BTCUSDT", strat, "futures", str(tmp_path))[0])
    assert {p.split("/")[-1] for p in paths} == {"BTCUSDT_trend_ls_fg_50_200_futures.json",
                                                "BTCUSDT_bear_ls_fg_50_200_futures.json"}
    for p in paths:
        assert json.load(open(p))["market"] == "futures"
