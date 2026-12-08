import pandas as pd
from trader import backtest, data
from trader.costs import CryptoCosts, ZerodhaEquityCosts
from trader.risk import RiskLimits
from trader.strategy import BuyAndHold, EmaCross, RsiReversion


def test_no_lookahead():
    bars = data.synthetic(500)
    sig = EmaCross().signals(bars)
    sig2 = EmaCross().signals(bars.iloc[:300])
    assert (sig.iloc[:300] == sig2).all()


def test_costs_reduce_returns():
    bars = data.synthetic(1500)
    free = CryptoCosts(fee_rate=0, tds_rate=0)
    eq_free, *_ = backtest.run(bars, EmaCross(), free, RiskLimits(1, 1, 1), slippage=0)
    eq_cost, *_ = backtest.run(bars, EmaCross(), CryptoCosts(), RiskLimits(1, 1, 1))
    assert eq_cost.iloc[-1] < eq_free.iloc[-1]


def test_position_cap():
    bars = data.synthetic(200)
    _, trades, _ = backtest.run(bars, BuyAndHold(), CryptoCosts(), RiskLimits(1, 0.25, 1), capital=1000)
    first = trades.iloc[0]
    assert first.qty * first.price <= 250 + 1e-9


def test_kill_switch_stops_trading():
    idx = pd.date_range("2025-01-01", periods=100, freq="1h", tz="UTC")
    price = pd.Series([100 - i for i in range(100)], index=idx, dtype=float)
    bars = pd.DataFrame({"open": price, "high": price, "low": price, "close": price, "volume": 1.0})
    eq, trades, log = backtest.run(bars, BuyAndHold(), CryptoCosts(), RiskLimits(1, 1, 0.10))
    assert log and trades.iloc[-1].side == "SELL" and len(trades) == 2


def test_whole_shares_for_equity():
    bars = data.synthetic(200, start_price=2500)
    _, trades, _ = backtest.run(bars, RsiReversion(), ZerodhaEquityCosts(), RiskLimits(), capital=10_000,
                                fractional=False)
    assert (trades.qty == trades.qty.round()).all()
