"""Bar-by-bar backtest: signal on bar i's close, fill at bar i+1's open, with fees and slippage."""
import numpy as np
import pandas as pd
from .portfolio import Portfolio
from .risk import RiskManager


def run(bars: pd.DataFrame, strategy, costs, limits, capital: float = 10_000.0,
        slippage: float = 0.0005, fractional: bool = True, market: str = "spot", auto_approve: bool = False):
    """market="spot" (long-only, default) or "futures" (signed positions, funding; needs FuturesCosts).
    auto_approve=True stands in for the human review of a kill-switch fire (new risk design), so a
    backtest can show what resuming does; the pause and fresh-entry rules still apply.
    In futures mode the returned trades DataFrame carries attrs: funding_total (all funding paid,
    including on a still-open position), open_qty and open_pnl (unrealised, at the last close)."""
    sig = strategy.signals(bars)
    short_ok = getattr(strategy, "last_short_ok", None)     # e.g. the Fear & Greed guard (trend_ls_fg)
    pf = Portfolio(cash=capital, costs=costs, risk=RiskManager(limits), slippage=slippage, fractional=fractional,
                   market=market)
    curve = []
    prev_close = None
    for i, (t, bar) in enumerate(bars.iterrows()):
        if i > 0:
            if auto_approve:
                pf.risk.review_approved_fires = pf.risk.fires
            ok = True if short_ok is None else bool(short_ok.iloc[i - 1])
            pf.step(t, bar["open"], float(sig.iloc[i - 1]), prev_close, ok)
        curve.append(pf.equity(bar["close"]))
        prev_close = bar["close"]
    equity = pd.Series(curve, index=bars.index, name="equity")
    trades = pd.DataFrame(pf.trades)
    if market == "futures":
        last = bars["close"].iloc[-1]
        trades.attrs.update(funding_total=pf.funding_total, open_qty=pf.qty,
                            open_pnl=pf.qty * (last - pf.entry_price) - pf.entry_fee - pf.position_funding
                            if pf.qty else 0.0)
    trades.attrs["kill_switch_fires"] = pf.risk.fires
    return equity, trades, pf.risk.log


def side_breakdown(trades: pd.DataFrame) -> dict:
    """Closed-trade PnL by side (futures runs). Long = SELL closes, short = COVER closes; PnL is net of
    both fees and the position's funding."""
    out = {}
    for name, side in (("long", "SELL"), ("short", "COVER")):
        t = trades[trades["side"] == side] if len(trades) else trades
        out[name] = {"round_trips": int(len(t)), "pnl": round(float(t["pnl"].sum()), 2) if len(t) else 0.0,
                     "wins": int((t["pnl"] > 0).sum()) if len(t) else 0}
    out["fees_total"] = round(float(trades["fee"].sum()), 4) if len(trades) else 0.0
    out["funding_total"] = round(float(trades.attrs.get("funding_total", 0.0)), 4)
    stops = trades[trades["reason"] == "hard_stop"] if len(trades) else trades
    out["hard_stops"] = int(len(stops))
    out["worst_stop_gap_pct"] = round(float(stops["stop_gap_pct"].max()) * 100, 3) if len(stops) else 0.0
    return out


def metrics(equity: pd.Series, trades: pd.DataFrame) -> dict:
    rets = equity.pct_change().dropna()
    span_days = max((equity.index[-1] - equity.index[0]).total_seconds() / 86400, 1)
    bars_per_year = len(rets) / span_days * 365
    sells = trades[trades["side"].isin(["SELL", "COVER"])] if len(trades) else trades
    dd = equity / equity.cummax() - 1
    return {
        "total_return_pct": round(float((equity.iloc[-1] / equity.iloc[0] - 1) * 100), 2),
        "max_drawdown_pct": round(float(dd.min()) * 100, 2),
        "sharpe": round(float(rets.mean() / rets.std() * np.sqrt(bars_per_year)), 2) if rets.std() > 0 else 0.0,
        "round_trips": int(len(sells)),
        "win_rate_pct": round(float((sells["pnl"] > 0).mean()) * 100, 1) if len(sells) else 0.0,
        "fees_paid": round(float(trades["fee"].sum()), 2) if len(trades) else 0.0,
    }
