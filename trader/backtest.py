"""Bar-by-bar backtest: signal on bar i's close, fill at bar i+1's open, with fees and slippage."""
import numpy as np
import pandas as pd
from .portfolio import Portfolio
from .risk import RiskManager


def run(bars: pd.DataFrame, strategy, costs, limits, capital: float = 10_000.0,
        slippage: float = 0.0005, fractional: bool = True):
    sig = strategy.signals(bars)
    pf = Portfolio(cash=capital, costs=costs, risk=RiskManager(limits), slippage=slippage, fractional=fractional)
    curve = []
    for i, (t, bar) in enumerate(bars.iterrows()):
        if i > 0:
            pf.step(t, bar["open"], float(sig.iloc[i - 1]))
        curve.append(pf.equity(bar["close"]))
    equity = pd.Series(curve, index=bars.index, name="equity")
    return equity, pd.DataFrame(pf.trades), pf.risk.log


def metrics(equity: pd.Series, trades: pd.DataFrame) -> dict:
    rets = equity.pct_change().dropna()
    span_days = max((equity.index[-1] - equity.index[0]).total_seconds() / 86400, 1)
    bars_per_year = len(rets) / span_days * 365
    sells = trades[trades["side"] == "SELL"] if len(trades) else trades
    dd = equity / equity.cummax() - 1
    return {
        "total_return_pct": round(float((equity.iloc[-1] / equity.iloc[0] - 1) * 100), 2),
        "max_drawdown_pct": round(float(dd.min()) * 100, 2),
        "sharpe": round(float(rets.mean() / rets.std() * np.sqrt(bars_per_year)), 2) if rets.std() > 0 else 0.0,
        "round_trips": int(len(sells)),
        "win_rate_pct": round(float((sells["pnl"] > 0).mean()) * 100, 1) if len(sells) else 0.0,
        "fees_paid": round(float(trades["fee"].sum()), 2) if len(trades) else 0.0,
    }
