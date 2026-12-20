import numpy as np
import pandas as pd
from trader import backtest, data, paper, regime
from trader.costs import CryptoCosts
from trader.portfolio import Portfolio
from trader.risk import RiskLimits, RiskManager
from trader.strategy import STRATEGIES, Scenario, Strategy


def trend_bars(n=1000, drift=0.0005, shock_at=None, shock_ret=0.0):
    """Steady 15m uptrend; optionally one big candle (shock_ret) at bar shock_at."""
    rets = np.full(n, drift)
    if shock_at is not None:
        rets[shock_at] = shock_ret
    close = 100 * np.exp(np.cumsum(rets))
    open_ = np.r_[100.0, close[:-1]]
    idx = pd.date_range("2025-01-01", periods=n, freq="15min", tz="UTC")
    return pd.DataFrame({"open": open_, "high": np.maximum(open_, close) * 1.001,
                         "low": np.minimum(open_, close) * 0.999, "close": close, "volume": 1.0}, index=idx)


def test_registered():
    assert STRATEGIES["scenario"] is Scenario


def test_no_lookahead():
    bars = data.synthetic(1500, seed=3, freq="15min")
    full = Scenario()
    sig = full.signals(bars)
    for k in (100, 672, 700, 900, 1234):
        part = Scenario()
        sig_k = part.signals(bars.iloc[:k])
        assert (sig.iloc[:k] == sig_k).all(), k
        assert (full.last_labels.iloc[:k] == part.last_labels).all(), k


def test_signal_values():
    sig = Scenario().signals(data.synthetic(2000, seed=11, freq="15min"))
    assert set(sig.unique()) <= {0.0, 0.5, 1.0}


def test_warmup_is_flat():
    s = Scenario()
    sig = s.signals(trend_bars())
    assert (s.last_labels.iloc[:regime.WARMUP_BARS] == "warmup").all()
    assert (sig.iloc[:regime.WARMUP_BARS] == 0).all()


def test_steady_uptrend_labelled_and_long():
    s = Scenario()
    sig = s.signals(trend_bars())
    after = s.last_labels.iloc[regime.WARMUP_BARS:]
    assert (after == "uptrend").all()
    assert (sig.iloc[regime.WARMUP_BARS:] == 1.0).all()


def test_down_shock_forces_exit():
    k = 800
    s = Scenario()
    sig = s.signals(trend_bars(shock_at=k, shock_ret=-0.05))
    lab = s.last_labels
    assert lab.iloc[k - 1] == "uptrend" and sig.iloc[k - 1] == 1.0
    assert lab.iloc[k] == "shock" and sig.iloc[k] == 0.0       # exit at the next open
    # ret4 keeps triggering for 3 more bars, then shock lasts 8 bars after the last trigger
    assert (lab.iloc[k:k + 3 + regime.SHOCK_HOLD + 1] == "shock").all()


def test_up_shock_holds_position():
    k = 800
    s = Scenario()
    sig = s.signals(trend_bars(shock_at=k, shock_ret=0.05))
    assert s.last_labels.iloc[k] == "shock"
    assert (sig.iloc[k - 1:k + 12] == 1.0).all()


def test_up_shock_does_not_open():
    # a down shock closes the position; an up candle inside the same shock window must not reopen it
    k = 800
    bars = trend_bars(shock_at=k, shock_ret=-0.05)
    c = bars["close"].to_numpy().copy()
    c[k + 2:] *= np.exp(0.06)          # big up candle 2 bars after the crash
    bars["close"] = c
    bars["open"] = np.r_[100.0, c[:-1]]
    bars["high"] = np.maximum(bars["open"], bars["close"]) * 1.001
    bars["low"] = np.minimum(bars["open"], bars["close"]) * 0.999
    s = Scenario()
    sig = s.signals(bars)
    assert (s.last_labels.iloc[k:k + 3] == "shock").all()
    assert (sig.iloc[k:k + 3] == 0.0).all()


def test_hysteresis_needs_four_bars():
    raw = ["sideways"] * 3 + ["uptrend"] * 3 + ["sideways"] + ["uptrend"] * 4 + ["downtrend"] * 2
    out = regime.confirm(raw)
    assert out[:10] == ["sideways"] * 10
    assert out[10] == "uptrend"                     # 4th consecutive uptrend bar
    assert out[11:] == ["uptrend"] * 2              # 2 downtrend bars are not enough


def test_detector_priority():
    # a flat-then-volatile series: once ATR96/ATR672 >= 1.5, high_volatility beats any trend
    rng = np.random.default_rng(0)
    n = 1200
    vol = np.where(np.arange(n) < 900, 0.001, 0.006)
    close = 100 * np.exp(np.cumsum(rng.normal(0, vol)))
    open_ = np.r_[100.0, close[:-1]]
    idx = pd.date_range("2025-01-01", periods=n, freq="15min", tz="UTC")
    bars = pd.DataFrame({"open": open_, "high": np.maximum(open_, close), "low": np.minimum(open_, close),
                         "close": close, "volume": 1.0}, index=idx)
    lab = regime.detect(bars)["label"]
    assert (lab.iloc[1000:] != "sideways").all()
    assert "high_volatility" in set(lab.iloc[1000:])


class Const(Strategy):
    name = "const"

    def __init__(self, v):
        self.v = v

    def signals(self, bars):
        return pd.Series(self.v, index=bars.index, dtype=float)


def test_half_target_buys_half_position():
    bars = data.synthetic(50)
    lim = RiskLimits(1, 0.5, 1)
    _, full, _ = backtest.run(bars, Const(1.0), CryptoCosts(), lim, capital=1000)
    _, half, _ = backtest.run(bars, Const(0.5), CryptoCosts(), lim, capital=1000)
    v_full = full.iloc[0].qty * full.iloc[0].price
    v_half = half.iloc[0].qty * half.iloc[0].price
    assert abs(v_half / v_full - 0.5) < 1e-9
    assert 240 < v_half <= 250                       # ~half of the 50% cap on 1000
    assert len(half) == 1                            # held, never resized


def test_long_position_not_resized():
    pf = Portfolio(cash=1000, costs=CryptoCosts(), risk=RiskManager(RiskLimits(1, 0.5, 1)))
    t = pd.Timestamp("2025-01-01", tz="UTC")
    pf.step(t, 100.0, 0.5)
    qty = pf.qty
    pf.step(t, 100.0, 1.0)
    assert pf.qty == qty and len(pf.trades) == 1
    pf.step(t, 100.0, 0.0)
    assert pf.qty == 0 and pf.trades[-1]["side"] == "SELL"


def test_half_target_respects_can_open():
    pf = Portfolio(cash=1000, costs=CryptoCosts(), risk=RiskManager(RiskLimits(1, 0.5, 1)))
    pf.risk.killed = True
    pf.step(pd.Timestamp("2025-01-01", tz="UTC"), 100.0, 0.5)
    assert pf.qty == 0 and not pf.trades


def test_paper_logs_label_and_requests_long_history(tmp_path, monkeypatch, capsys):
    bars = data.synthetic(1200, seed=5, freq="15min")
    asked = {}

    def fake(symbol, interval, limit=300):
        asked["limit"] = limit
        return bars.iloc[-limit:]
    monkeypatch.setattr(paper, "latest_binance", fake)
    paper.run("TEST", "15m", Scenario(), CryptoCosts(), RiskLimits(), 100.0, state_dir=str(tmp_path), once=True)
    assert asked["limit"] == Scenario.lookback
    assert "scenario=" in capsys.readouterr().out


def test_trend_strategy_is_slow_ema_with_long_lookback():
    from trader.strategy import STRATEGIES, EmaCross
    from trader import data
    t = STRATEGIES["trend"]()
    assert (t.fast, t.slow, t.name, t.lookback) == (50, 200, "ema_cross_50_200", 999)
    bars = data.synthetic(n=1500)
    assert t.signals(bars).equals(EmaCross(50, 200).signals(bars))
