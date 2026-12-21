"""Paper-trade a strategy on live Binance candles with pretend money.

  python run_paper.py --symbol BTCUSDT --interval 4h --strategy trend --capital 100
  python run_paper.py --symbol BTCUSDT --interval 4h --strategy trend_ls_fg --market futures --capital 100
  python run_paper.py --symbol BTCUSDT --interval 4h --strategy bear_ls_fg --market futures --capital 100
  python run_paper.py --source yahoo --symbol ^NSEI --interval 1d --strategy trend --market nse-delivery --capital 10000 --once
  python run_paper.py --strategy trend --interval 4h --approve-resume      # human review done after a kill-switch fire
Stop with Ctrl+C. State and trade log are kept in paper_state/.
Risk: the new design by default (25% position cap, trim at 50%, kill switch pauses 30 days, permanent on
the 2nd fire); --risk old = 50% cap, permanent kill switch on the 1st fire.
"""
import argparse
from trader import data, paper
from trader.costs import CryptoCosts, FuturesCosts, ZerodhaEquityCosts
from trader.risk import RiskLimits
from trader.strategy import STRATEGIES

p = argparse.ArgumentParser()
p.add_argument("--source", choices=["binance", "yahoo"], default="binance",
               help="binance = crypto candles; yahoo = NSE daily candles (use with --market nse-delivery --interval 1d)")
p.add_argument("--symbol", default="BTCUSDT")
p.add_argument("--interval", default="15m")
p.add_argument("--strategy", choices=list(STRATEGIES), default="ema")
p.add_argument("--capital", type=float, default=100.0)
p.add_argument("--max-daily-loss", type=float, default=0.02)
p.add_argument("--market", choices=["crypto", "futures", "nse-delivery"], default="crypto",
               help="crypto = spot, long-only (default); nse-delivery = Indian ETF/stock held overnight (CNC), "
                    "long-only, Zerodha delivery charges, whole units for .NS symbols (an index such as ^NSEI is "
                    "paper-traded as a stand-in for its ETF); futures = pretend USDT perpetual at 1x, long and short. "
                    "futures was REJECTED by the Scenario Tester (Dec 2026) for real use; paper only")
p.add_argument("--funding", choices=["base", "stress"], default="base",
               help="futures funding ASSUMPTION (real funding rates are not fetched)")
p.add_argument("--risk", choices=["new", "old"], default="new", help="kill-switch / sizing design (see above)")
p.add_argument("--approve-resume", action="store_true",
               help="mark the latest kill-switch fire of this account as reviewed by a human and exit (no trading)")
p.add_argument("--once", action="store_true", help="process the latest candle and exit")
a = p.parse_args()
market = "futures" if a.market == "futures" else "spot"
strat = STRATEGIES[a.strategy]()
if a.approve_resume:
    paper.approve_resume(a.symbol, strat, market)
    raise SystemExit(0)
if hasattr(strat, "fear_greed_loader"):          # trend_ls_fg, bear_ls_fg: fetch Fear & Greed on every check
    strat.fear_greed_loader = lambda: data.fetch_fear_greed(log=paper._log)
if a.market == "nse-delivery" and (a.source != "yahoo" or a.interval != "1d"):
    p.error("--market nse-delivery needs --source yahoo --interval 1d")
costs = (FuturesCosts(funding=a.funding) if market == "futures" else
         ZerodhaEquityCosts() if a.market == "nse-delivery" else CryptoCosts())
limits = (RiskLimits.new_design(max_daily_loss_pct=a.max_daily_loss) if a.risk == "new"
          else RiskLimits(max_daily_loss_pct=a.max_daily_loss))
paper.run(a.symbol, a.interval, strat, costs, limits, a.capital, once=a.once, market=market,
          source=a.source, fractional=(a.market != "nse-delivery" or a.symbol.startswith("^")))
# An index (^NSEI, ^NSEBANK) stands in for the ETF that tracks it (NIFTYBEES, BANKBEES), so fractions of
# the index are fine: they are whole ETF units at roughly 1/88 (Nifty) or 1/97 (Bank Nifty) of the price.
