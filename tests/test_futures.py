import json
import numpy as np
import pandas as pd
import pytest
from trader import backtest, data, paper
from trader.costs import CryptoCosts, FuturesCosts
from trader.portfolio import Portfolio
from trader.risk import RiskLimits, RiskManager
from trader.strategy import STRATEGIES, Trend, TrendLongShort

T = pd.Timestamp("2025-01-01 01:00", tz="UTC")          # not a funding time
H = pd.Timedelta("1h")


def fut(cash=1000.0, limits=None, funding="base", fee=0.0, slippage=0.0):
    return Portfolio(cash=cash, costs=FuturesCosts(fee_rate=fee, funding=funding),
                     risk=RiskManager(limits or RiskLimits(1, 0.5, 1)), slippage=slippage, market="futures")


def test_registered():
    assert STRATEGIES["trend_ls"] is TrendLongShort and TrendLongShort.lookback == 999


def test_short_profits_when_price_falls():
    pf = fut()
    pf.step(T, 100.0, -1)
    assert pf.qty == pytest.approx(-5.0) and pf.margin == pytest.approx(500.0) and pf.cash == pytest.approx(500.0)
    assert pf.trades[-1]["side"] == "SHORT" and pf.trades[-1]["liq_price"] == pytest.approx(200.0)
    assert pf.equity(90.0) == pytest.approx(1050.0)
    pf.step(T + H, 90.0, 0)
    tr = pf.trades[-1]
    assert tr["side"] == "COVER" and tr["pnl"] == pytest.approx(50.0)
    assert pf.qty == 0 and pf.margin == 0 and pf.cash == pytest.approx(1050.0)


def test_short_loses_when_price_rises_with_fees_and_slippage():
    pf = fut(fee=0.0005, slippage=0.0005)
    pf.step(T, 100.0, -1)
    assert pf.trades[-1]["price"] == pytest.approx(99.95)          # short sells lower
    pf.step(T + H, 105.0, 0)
    tr = pf.trades[-1]
    assert tr["price"] == pytest.approx(105.0 * 1.0005)             # cover buys higher
    assert tr["pnl"] < 0 and pf.cash == pytest.approx(1000.0 + tr["pnl"])


def test_funding_sign_by_side():
    base, stress = FuturesCosts(funding="base"), FuturesCosts(funding="stress")
    assert base.funding_cost(2, 100) == pytest.approx(0.02)         # long pays 0.01%
    assert base.funding_cost(-2, 100) == pytest.approx(-0.02)       # short receives
    assert stress.funding_cost(2, 100) == pytest.approx(0.06)       # both pay 0.03%
    assert stress.funding_cost(-2, 100) == pytest.approx(0.06)
    assert [base.is_funding_time(pd.Timestamp(f"2025-01-01 {h}", tz="UTC"))
            for h in ("00:00", "04:00", "08:00", "12:00", "16:00", "20:00", "08:15")] == \
        [True, False, True, False, True, False, False]


@pytest.mark.parametrize("funding,side,expected", [("base", -1, +0.05), ("base", 1, -0.05),
                                                    ("stress", -1, -0.15), ("stress", 1, -0.15)])
def test_funding_applied_on_funding_bars(funding, side, expected):
    pf = fut(funding=funding)
    pf.step(pd.Timestamp("2025-01-01 04:00", tz="UTC"), 100.0, side)    # 5 units of notional 500
    cash = pf.cash
    pf.step(pd.Timestamp("2025-01-01 08:00", tz="UTC"), 100.0, side)    # funding bar, price unchanged
    assert pf.cash - cash == pytest.approx(expected)
    assert pf.funding_total == pytest.approx(-expected)
    pf.step(pd.Timestamp("2025-01-01 12:00", tz="UTC"), 100.0, 0)
    assert pf.trades[-1]["funding"] == pytest.approx(-expected)
    assert pf.trades[-1]["pnl"] == pytest.approx(expected)


def test_flip_long_to_short_is_two_orders():
    pf = fut()
    pf.step(T, 100.0, 1)
    pf.step(T + H, 100.0, -1)
    assert [t["side"] for t in pf.trades] == ["BUY", "SELL", "SHORT"]
    assert pf.risk.orders_today == 3 and pf.qty < 0


def test_flip_rechecks_can_open():
    pf = fut(limits=RiskLimits(1, 0.5, 1, max_orders_per_day=2))
    pf.step(T, 100.0, 1)
    pf.step(T + H, 100.0, -1)                 # close is order 2; no room left for the short
    assert [t["side"] for t in pf.trades] == ["BUY", "SELL"] and pf.qty == 0


def test_hard_stop_at_8_percent_and_no_immediate_reshort():
    pf = fut()
    pf.step(T, 100.0, -1)
    pf.step(T + H, 107.0, -1, last_close=107.9)            # down 7.9%: hold
    assert pf.qty < 0
    pf.step(T + 2 * H, 110.0, -1, last_close=108.1)        # closed beyond 108: exit at this open
    tr = pf.trades[-1]
    assert tr["side"] == "COVER" and tr["reason"] == "hard_stop" and pf.qty == 0
    assert tr["stop_gap_pct"] == pytest.approx(110.0 / 108.0 - 1)
    pf.step(T + 3 * H, 100.0, -1, last_close=100.0)        # signal still short: stay out
    assert pf.qty == 0
    pf.step(T + 4 * H, 100.0, 0, last_close=100.0)         # signal leaves short ...
    pf.step(T + 5 * H, 100.0, -1, last_close=100.0)        # ... so a new short is allowed
    assert pf.qty < 0


def test_spot_treats_negative_target_as_flat():
    pf = Portfolio(cash=1000, costs=CryptoCosts(), risk=RiskManager(RiskLimits(1, 0.5, 1)))
    pf.step(T, 100.0, -1)
    assert pf.qty == 0 and not pf.trades
    pf.step(T + H, 100.0, 1)
    pf.step(T + 2 * H, 100.0, -1)
    assert [t["side"] for t in pf.trades] == ["BUY", "SELL"] and pf.qty == 0


def test_trend_ls_in_spot_trades_exactly_like_trend():
    bars = data.synthetic(3000, seed=11, freq="4h")
    _, a, _ = backtest.run(bars, TrendLongShort(), CryptoCosts(), RiskLimits())
    _, b, _ = backtest.run(bars, Trend(), CryptoCosts(), RiskLimits())
    assert len(a) and a.equals(b)


def test_kill_switch_blocks_new_short():
    pf = fut()
    pf.risk.killed = True
    pf.step(T, 100.0, -1)
    assert pf.qty == 0 and not pf.trades


def test_daily_stop_closes_and_blocks_new_short():
    pf = fut(limits=RiskLimits(0.02, 0.5, 1))
    pf.step(T, 100.0, -1)
    pf.step(T + H, 105.0, -1)                  # short loses 25 = 2.5% of equity: close it
    assert pf.trades[-1]["reason"] == "risk_limit" and pf.qty == 0
    pf.step(T + 2 * H, 105.0, -1)              # still below the day's limit: no new short
    assert pf.qty == 0 and len(pf.trades) == 2


def test_trend_ls_no_lookahead():
    bars = data.synthetic(1500, seed=5, freq="4h")
    sig = TrendLongShort().signals(bars)
    assert set(sig.unique()) == {-1, 0, 1}
    for k in (199, 200, 450, 900, 1234):
        assert (TrendLongShort().signals(bars.iloc[:k]) == sig.iloc[:k]).all()


def test_trend_ls_rule():
    s = TrendLongShort(3, 6)
    up = np.linspace(100, 200, 40)
    bars = pd.DataFrame({"close": np.r_[up, up[::-1]]},
                        index=pd.date_range("2025-01-01", periods=80, freq="4h", tz="UTC"))
    sig = s.signals(bars)
    assert (sig.iloc[:6] == 0).all() and sig.iloc[39] == 1 and sig.iloc[-1] == -1


def test_futures_backtest_counts_both_sides():
    bars = data.synthetic(3000, seed=2, freq="4h")
    eq, trades, _ = backtest.run(bars, TrendLongShort(), FuturesCosts(), RiskLimits(1, 0.5, 1), market="futures")
    assert {"SHORT", "COVER", "BUY", "SELL"} <= set(trades["side"])
    b = backtest.side_breakdown(trades)
    assert b["long"]["round_trips"] and b["short"]["round_trips"]
    open_pnl = trades.attrs["open_pnl"]
    closed = trades.loc[trades["side"].isin(["SELL", "COVER"]), "pnl"].sum()
    assert eq.iloc[-1] - 10_000 == pytest.approx(closed + open_pnl, abs=1e-6)     # PnL accounts for every dollar


def test_resample_4h():
    bars = data.synthetic(64, freq="15min")
    out = data.resample(bars, "4h")
    assert len(out) == 4
    first = bars.iloc[:16]
    assert out.iloc[0].tolist() == [first.open.iloc[0], first.high.max(), first.low.min(),
                                    first.close.iloc[-1], pytest.approx(first.volume.sum())]


def short_bars(n):
    """4h candles: a long rise then a steady fall, so trend_ls ends up short."""
    close = np.r_[np.linspace(100, 150, 400), np.linspace(150, 80, n - 400)]
    idx = pd.date_range("2025-01-01", periods=n, freq="4h", tz="UTC")
    return pd.DataFrame({"open": close, "high": close, "low": close, "close": close, "volume": 1.0}, index=idx)


def test_paper_state_round_trip_for_short(tmp_path, monkeypatch):
    bars = short_bars(800)
    feed = {"n": 700}
    monkeypatch.setattr(paper, "latest_binance", lambda s, i, limit=300: bars.iloc[:feed["n"]].iloc[-limit:])
    run = lambda: paper.run("TEST", "4h", TrendLongShort(), FuturesCosts(), RiskLimits(), 100.0,
                            state_dir=str(tmp_path), once=True, market="futures")
    pf = run()
    path = tmp_path / "TEST_trend_ls_50_200_futures.json"
    s1 = json.load(open(path))
    assert s1["market"] == "futures" and s1["qty"] < 0 and s1["margin"] > 0 and s1["entry_price"] > 0
    assert s1["qty"] == pf.qty and s1["margin"] == pf.margin

    run()                                       # no new candle: nothing changes
    assert json.load(open(path)) == s1

    feed["n"] = 712                             # two days later: still short, same position, funding received
    pf2 = run()
    s2 = json.load(open(path))
    assert (s2["qty"], s2["entry_price"], s2["margin"]) == (s1["qty"], s1["entry_price"], s1["margin"])
    assert s2["position_funding"] < 0 and s2["cash"] > s1["cash"]
    assert pf2.equity(80.0) == pytest.approx(s2["cash"] + s2["margin"] + s2["qty"] * (80.0 - s2["entry_price"]))

    (tmp_path / "TEST_trend_ls_50_200.json").write_text(path.read_text())
    with pytest.raises(ValueError):             # a futures state file is never read as spot
        paper.run("TEST", "4h", TrendLongShort(), CryptoCosts(), RiskLimits(), 100.0,
                  state_dir=str(tmp_path), once=True, market="spot")


def test_spot_paper_state_has_no_futures_fields(tmp_path, monkeypatch):
    bars = data.synthetic(400, freq="15min")
    monkeypatch.setattr(paper, "latest_binance", lambda s, i, limit=300: bars.iloc[-limit:])
    paper.run("TEST", "15m", STRATEGIES["ema"](), CryptoCosts(), RiskLimits(), 100.0,
              state_dir=str(tmp_path), once=True)
    s = json.load(open(tmp_path / "TEST_ema_cross_20_50.json"))
    assert set(s) == {"cash", "qty", "entry_price", "last_bar", "peak_equity", "killed", "day",
                      "day_start_equity", "orders_today",
                      # kill-switch fields added with the Dec 2026 risk redesign (not futures fields)
                      "fires", "paused_until", "review_approved_fires", "permanently_stopped",
                      "fire_direction", "flat_seen"}


def test_leverage_above_1x_is_refused():
    import pytest
    from trader.portfolio import Portfolio
    from trader.costs import FuturesCosts
    from trader.risk import RiskManager, RiskLimits
    with pytest.raises(ValueError):
        Portfolio(cash=100, costs=FuturesCosts(), risk=RiskManager(RiskLimits()), market="futures", leverage=2.0)
