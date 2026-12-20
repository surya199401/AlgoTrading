"""Paper-trade a strategy on live Binance candles with pretend money.

  python run_paper.py --symbol BTCUSDT --interval 15m --strategy ema --capital 100
  python run_paper.py --symbol BTCUSDT --interval 4h --strategy trend_ls --market futures --capital 100
Stop with Ctrl+C. State and trade log are kept in paper_state/.
"""
import argparse
from trader import paper
from trader.costs import CryptoCosts, FuturesCosts
from trader.risk import RiskLimits
from trader.strategy import STRATEGIES

p = argparse.ArgumentParser()
p.add_argument("--symbol", default="BTCUSDT")
p.add_argument("--interval", default="15m")
p.add_argument("--strategy", choices=list(STRATEGIES), default="ema")
p.add_argument("--capital", type=float, default=100.0)
p.add_argument("--max-daily-loss", type=float, default=0.02)
p.add_argument("--market", choices=["crypto", "futures"], default="crypto",
               help="crypto = spot, long-only (default); futures = pretend USDT perpetual at 1x, long and short. futures was REJECTED by the Scenario Tester (Dec 2026): research only, not for use")
p.add_argument("--funding", choices=["base", "stress"], default="base", help="futures funding assumption")
p.add_argument("--once", action="store_true", help="process the latest candle and exit")
a = p.parse_args()
costs = FuturesCosts(funding=a.funding) if a.market == "futures" else CryptoCosts()
paper.run(a.symbol, a.interval, STRATEGIES[a.strategy](), costs,
          RiskLimits(max_daily_loss_pct=a.max_daily_loss), a.capital, once=a.once,
          market="futures" if a.market == "futures" else "spot")
