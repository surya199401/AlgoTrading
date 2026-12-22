"""Backtest a strategy with realistic costs.

Examples:
  python run_backtest.py --source binance --symbol BTCUSDT --interval 1h --days 365 --strategy ema
  python run_backtest.py --source csv --csv data/RELIANCE.csv --market nse-delivery --strategy rsi --capital 10000
  python run_backtest.py --source synthetic --strategy ema
  python run_backtest.py --source yahoo --symbol NIFTYBEES.NS --market nse-delivery --strategy trend --risk new --capital 10000
  python run_backtest.py --source binance --symbol BTCUSDT --interval 15m --days 365 --strategy scenario
  python run_backtest.py --source csv --csv data/BTCUSDT_15m.csv --resample 4h --market futures --strategy trend_ls --capital 100
  python run_backtest.py --source csv --csv data/BTCUSDT_15m.csv --resample 4h --market futures --funding stress --strategy trend_ls
  python run_backtest.py --source csv --csv data/BTCUSDT_4h.csv --strategy trend --risk new --capital 100
  python run_backtest.py --source csv --csv data/BTCUSDT_4h.csv --market futures --strategy trend_ls_fg --risk new --capital 100
"""
import argparse
import os
from trader import backtest, data
from trader.costs import CryptoCosts, FuturesCosts, ZerodhaEquityCosts
from trader.risk import RiskLimits
from trader.strategy import STRATEGIES, BuyAndHold


def build_costs(market, fee, funding="base"):
    if market == "crypto":
        return CryptoCosts(fee_rate=fee), True
    if market == "futures":
        return FuturesCosts(fee_rate=0.0005 if fee is None else fee, funding=funding), True
    return ZerodhaEquityCosts(intraday=(market == "nse-intraday")), False


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--source", choices=["binance", "yahoo", "csv", "synthetic"], default="synthetic")
    p.add_argument("--symbol", default="BTCUSDT")
    p.add_argument("--interval", default="1h")
    p.add_argument("--days", type=int, default=365)
    p.add_argument("--csv")
    p.add_argument("--strategy", choices=list(STRATEGIES), default="ema")
    p.add_argument("--resample", help="combine CSV/Binance candles into longer ones first, e.g. 4h")
    p.add_argument("--market", choices=["crypto", "futures", "nse-delivery", "nse-intraday"], default="crypto",
                   help="crypto = spot, long-only (default); futures = USDT perpetual at 1x, long and short. futures was REJECTED by the Scenario Tester (Dec 2026): research only, not for use")
    p.add_argument("--funding", choices=["base", "stress"], default="base",
                   help="futures funding: base = +0.01%% per 8h, longs pay / shorts receive; "
                        "stress = 0.03%% per 8h paid by both sides")
    p.add_argument("--fee", type=float, default=None,
                   help="exchange fee per side (default 0.1%% crypto spot, 0.05%% futures)")
    p.add_argument("--no-tds", action="store_true", help="don't count India's 1%% crypto TDS as a cost")
    p.add_argument("--capital", type=float, default=10_000)
    p.add_argument("--slippage", type=float, default=0.0005)
    p.add_argument("--max-daily-loss", type=float, default=0.02)
    p.add_argument("--max-position", type=float, default=0.5)
    p.add_argument("--max-drawdown", type=float, default=0.10)
    p.add_argument("--risk", choices=["old", "new"], default="old",
                   help="old = permanent kill switch, --max-position cap (default, reproduces earlier results); "
                        "new = Dec 2026 design: 25%% cap, trim at 50%%, 30-day pause, permanent on 2nd fire "
                        "(a backtest has no human, so a resume is treated as approved)")
    p.add_argument("--fear-greed", default="data/fear_greed.csv",
                   help="Fear & Greed history CSV for trend_ls_fg (missing file = no new shorts ever)")
    a = p.parse_args()

    if a.source == "binance":
        bars = data.fetch_binance(a.symbol, a.interval, a.days)
    elif a.source == "yahoo":                      # daily candles, full history
        bars = data.fetch_yahoo(a.symbol)
    elif a.source == "csv":
        bars = data.load_csv(a.csv)
    else:
        bars = data.synthetic()
    if a.resample:
        bars = data.resample(bars, a.resample)
    fee = 0.001 if a.fee is None and a.market == "crypto" else a.fee
    costs, fractional = build_costs(a.market, fee, a.funding)
    mode = "futures" if a.market == "futures" else "spot"
    if a.no_tds and a.market == "crypto":
        costs.tds_rate = 0.0
    if a.risk == "new":
        limits = RiskLimits.new_design(max_daily_loss_pct=a.max_daily_loss, max_drawdown_pct=a.max_drawdown)
    else:
        limits = RiskLimits(a.max_daily_loss, a.max_position, a.max_drawdown)

    strat = STRATEGIES[a.strategy]()
    if hasattr(strat, "fear_greed"):
        if os.path.exists(a.fear_greed):
            strat.fear_greed = data.load_fear_greed(a.fear_greed)
        else:
            print(f"no {a.fear_greed}: Fear & Greed missing, so no new shorts (fail safe)")
    eq, trades, risk_log = backtest.run(bars, strat, costs, limits, a.capital, a.slippage, fractional, mode,
                                        auto_approve=(a.risk == "new"))
    hold_eq, hold_tr, _ = backtest.run(bars, BuyAndHold(), costs, RiskLimits(1, 1, 1), a.capital, a.slippage,
                                       fractional, mode)

    market = a.market + (f", funding {a.funding}" if mode == "futures" else "")
    print(f"{len(bars)} bars {bars.index[0]} -> {bars.index[-1]}  ({a.source}, {market})")
    print(f"{strat.name:>22}: {backtest.metrics(eq, trades)}")
    print(f"{'buy_and_hold':>22}: {backtest.metrics(hold_eq, hold_tr)}")
    if mode == "futures":
        # Holding a perpetual for years pays funding on every 8h, so also show plain spot holding (with TDS).
        spot_eq, spot_tr, _ = backtest.run(bars, BuyAndHold(), CryptoCosts(), RiskLimits(1, 1, 1), a.capital,
                                           a.slippage, True)
        print(f"{'buy_and_hold (spot)':>22}: {backtest.metrics(spot_eq, spot_tr)}")
        b = backtest.side_breakdown(trades)
        print(f"  long side : {b['long']['round_trips']} round trips, PnL {b['long']['pnl']:+.2f} ({b['long']['wins']} wins)")
        print(f"  short side: {b['short']['round_trips']} round trips, PnL {b['short']['pnl']:+.2f} ({b['short']['wins']} wins)")
        print(f"  fees {b['fees_total']:.2f}, funding {b['funding_total']:+.2f} (+ = paid), "
              f"hard stops {b['hard_stops']} (worst gap beyond stop {b['worst_stop_gap_pct']:.2f}%)")
        if trades.attrs.get("open_qty"):
            print(f"  still open: qty {trades.attrs['open_qty']:+.6f}, unrealised PnL {trades.attrs['open_pnl']:+.2f}")
    if a.risk == "new":
        print(f"risk design: new; kill switch fires {trades.attrs['kill_switch_fires']}, "
              f"trims {int((trades['reason'] == 'trim').sum()) if len(trades) else 0}")
    for line in risk_log:
        print("risk:", line)
    os.makedirs("results", exist_ok=True)
    out = strat.name if mode == "spot" else f"{strat.name}_futures_{a.funding}"
    out += "_risknew" if a.risk == "new" else ""
    labels = getattr(strat, "last_labels", None)
    if labels is not None:
        share = labels.value_counts(normalize=True) * 100
        print("time in each scenario: " + ", ".join(f"{k} {v:.1f}%" for k, v in share.items()))
        eq.to_frame().assign(scenario=labels).to_csv(f"results/{out}_equity.csv")
    else:
        eq.to_csv(f"results/{out}_equity.csv")
    trades.to_csv(f"results/{out}_trades.csv", index=False)
    print("saved results/ (equity curve" + (" with scenario labels" if labels is not None else "") + " and trade list)")


if __name__ == "__main__":
    main()
