"""Backtest a strategy with realistic costs.

Examples:
  python run_backtest.py --source binance --symbol BTCUSDT --interval 1h --days 365 --strategy ema
  python run_backtest.py --source csv --csv data/RELIANCE.csv --market nse-delivery --strategy rsi --capital 10000
  python run_backtest.py --source synthetic --strategy ema
  python run_backtest.py --source binance --symbol BTCUSDT --interval 15m --days 365 --strategy scenario
"""
import argparse
import os
from trader import backtest, data
from trader.costs import CryptoCosts, ZerodhaEquityCosts
from trader.risk import RiskLimits
from trader.strategy import STRATEGIES, BuyAndHold


def build_costs(market, fee):
    if market == "crypto":
        return CryptoCosts(fee_rate=fee), True
    return ZerodhaEquityCosts(intraday=(market == "nse-intraday")), False


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--source", choices=["binance", "csv", "synthetic"], default="synthetic")
    p.add_argument("--symbol", default="BTCUSDT")
    p.add_argument("--interval", default="1h")
    p.add_argument("--days", type=int, default=365)
    p.add_argument("--csv")
    p.add_argument("--strategy", choices=list(STRATEGIES), default="ema")
    p.add_argument("--market", choices=["crypto", "nse-delivery", "nse-intraday"], default="crypto")
    p.add_argument("--fee", type=float, default=0.001, help="crypto exchange fee per side")
    p.add_argument("--no-tds", action="store_true", help="don't count India's 1%% crypto TDS as a cost")
    p.add_argument("--capital", type=float, default=10_000)
    p.add_argument("--slippage", type=float, default=0.0005)
    p.add_argument("--max-daily-loss", type=float, default=0.02)
    p.add_argument("--max-position", type=float, default=0.5)
    p.add_argument("--max-drawdown", type=float, default=0.10)
    a = p.parse_args()

    if a.source == "binance":
        bars = data.fetch_binance(a.symbol, a.interval, a.days)
    elif a.source == "csv":
        bars = data.load_csv(a.csv)
    else:
        bars = data.synthetic()
    costs, fractional = build_costs(a.market, a.fee)
    if a.no_tds and a.market == "crypto":
        costs.tds_rate = 0.0
    limits = RiskLimits(a.max_daily_loss, a.max_position, a.max_drawdown)

    strat = STRATEGIES[a.strategy]()
    eq, trades, risk_log = backtest.run(bars, strat, costs, limits, a.capital, a.slippage, fractional)
    hold_eq, hold_tr, _ = backtest.run(bars, BuyAndHold(), costs, RiskLimits(1, 1, 1), a.capital, a.slippage, fractional)

    print(f"{len(bars)} bars {bars.index[0]} -> {bars.index[-1]}  ({a.source}, {a.market})")
    print(f"{strat.name:>22}: {backtest.metrics(eq, trades)}")
    print(f"{'buy_and_hold':>22}: {backtest.metrics(hold_eq, hold_tr)}")
    for line in risk_log:
        print("risk:", line)
    os.makedirs("results", exist_ok=True)
    labels = getattr(strat, "last_labels", None)
    if labels is not None:
        share = labels.value_counts(normalize=True) * 100
        print("time in each scenario: " + ", ".join(f"{k} {v:.1f}%" for k, v in share.items()))
        eq.to_frame().assign(scenario=labels).to_csv(f"results/{strat.name}_equity.csv")
    else:
        eq.to_csv(f"results/{strat.name}_equity.csv")
    trades.to_csv(f"results/{strat.name}_trades.csv", index=False)
    print("saved results/ (equity curve" + (" with scenario labels" if labels is not None else "") + " and trade list)")


if __name__ == "__main__":
    main()
