# auto-trader

A starting point for automated trading: **backtesting and paper trading only**.
There is no live order code yet, on purpose. Nothing here sends real orders.

## What's here
| Part | File | What it does |
|---|---|---|
| Data | `trader/data.py` | Binance public candles (no API key), CSV files (e.g. Zerodha exports), synthetic test data |
| Strategies | `trader/strategy.py` | `ema` trend following, `trend` slow EMA 50/200 for 4h candles, `rsi` mean reversion, `hold` baseline, `scenario` detector + playbook |
| Scenario detector | `trader/regime.py` | Labels each candle warmup / shock / high_volatility / uptrend / downtrend / sideways |
| Costs | `trader/costs.py` | Crypto fee + India's 1% TDS; Zerodha NSE delivery and intraday charges (approximate) |
| Risk | `trader/risk.py` | Max daily loss (default 2%), max position size, drawdown kill switch, daily order cap |
| Backtest | `trader/backtest.py` | Signal on a candle's close, fill at the next open, with slippage, compared against buy-and-hold |
| Paper trading | `trader/paper.py` | Same rules on live candles with pretend money; logs every trade |

## Setup
```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Backtest
```bash
python run_backtest.py --source binance --symbol BTCUSDT --interval 1h --days 365 --strategy ema
python run_backtest.py --source binance --symbol ETHUSDT --interval 4h --days 730 --strategy rsi
python run_backtest.py --source csv --csv data/RELIANCE.csv --market nse-delivery --strategy ema
python run_backtest.py --source binance --symbol BTCUSDT --interval 15m --days 365 --strategy scenario
python run_backtest.py --source synthetic --strategy scenario      # offline smoke test
```
Results go to `results/`. A strategy is only interesting if it beats buy-and-hold **after costs**,
on more than one coin or stock, and over more than one time period.

### `scenario` strategy (built for BTCUSDT 15m)
Each closed candle is labelled by `trader/regime.py` (needs 672 candles = 7 days of warm-up), then a
rule for that scenario sets the target as a fraction of the maximum position (`--max-position`):
| Scenario | Detected when | Rule | Size |
|---|---|---|---|
| shock | true range >= 3x 1-day ATR, or 1-hour move >= 3%; lasts 8 candles | no new entries; exit if the move was down | 0 |
| high_volatility | 1-day ATR / 7-day ATR >= 1.5 (until < 1.3) | enter if EMA20 > EMA50 > EMA200; hold while EMA20 > EMA50 | 0.5 |
| uptrend | ADX14 >= 25, EMA50 > EMA200, close > EMA200 (until ADX < 20) | long while EMA20 > EMA50 | 1.0 |
| downtrend | ADX14 >= 25, EMA50 < EMA200, close < EMA200 (until ADX < 20) | flat | 0 |
| sideways | none of the above | RSI14: buy below 30, exit above 55 | 1.0 |
| warmup | first 672 candles | flat | 0 |

Priority is top to bottom. Apart from shock, a new label must win 4 candles in a row before it applies.
Size is fixed at entry and never topped up. The backtest prints the share of time in each scenario and
adds a `scenario` column to `results/scenario_equity.csv`; paper mode logs the label on every candle.
The rules are textbook indicators (Wilder 1978, Murphy 1999) plus round-number thresholds; they are not
copied from any trader and are not yet validated out-of-sample.

## Paper trade
```bash
python run_paper.py --symbol BTCUSDT --interval 4h --strategy trend --capital 100
python run_paper.py --symbol BTCUSDT --interval 15m --strategy ema --capital 100
python run_paper.py --symbol BTCUSDT --interval 15m --strategy scenario --capital 100
```
Leave it running (Ctrl+C to stop). State is saved in `paper_state/`, so restarting resumes.
If the computer was off, the next run catches up on the candles it missed.

### Paper trade in the cloud (no computer needed)
`.github/workflows/paper-trade.yml` runs the paper trader on GitHub Actions, handling each new candle
(BTCUSDT, 4h candles, `trend` (EMA 50/200), $100 starting capital; change these under `env:` in the file).
- Each run saves `paper_state/` (balance, trades CSV, `run_log.txt`) to the **`paper-state` branch**.
  Look there to review results.
- Start a run by hand: **Actions > Paper trading > Run workflow**. Pause it: **Disable workflow**.
- Each job stays up for about 5.5 hours and trades every candle as it closes. GitHub skips or delays
  many scheduled runs, so the schedule only has to fire now and then to start the next job.
- Free for public repos. Any candles missed between jobs are caught up.
- It has no exchange keys, so it can never place real orders.

## Tests
```bash
pip install pytest && python -m pytest -q tests
```

## Before going live (not built yet)
- Run paper trading for at least 4 weeks and compare it with the backtest.
- Zerodha: order APIs need a Kite Connect app, a whitelisted static IP, daily 2FA login, max 10 orders/second (SEBI rules from 1 April 2026).
- Crypto in India: 30% tax on gains, losses can't be offset, 1% TDS on each sale.
- Live trading will only be added with the owner's explicit go-ahead.

## Agent roles (Claude Code)
Strategy work goes through these roles, defined in `.claude/agents/`:
| Role | File | Job |
|---|---|---|
| Trading Expert | `trading-expert.md` | Proposes or reviews a rule, explains why, and cites its source |
| Developer | `developer.md` | Builds the approved rule with tests, no look-ahead, no real orders |
| Scenario Tester | `scenario-tester.md` | Backtests across uptrend, downtrend, sideways, volatile and shock periods against the current bot |
| Risk Manager | `risk-manager.md` | Independent check that can block a change; enforces the 2% daily loss, position size and kill-switch rules |
| Performance Reviewer | `performance-reviewer.md` | Weekly review of paper trades against backtest expectations; flags rules that stop working |

## Why 4-hour candles (Dec 2026 test)
On 3 years of BTCUSDT data with fees, slippage and India's 1% TDS, every rule on 15-minute candles lost money
(about 6 round trips a week, each costing about 1.3% of the trade). `trend` on 4h candles made about +22% over
3 years with the kill switch off (33 round trips, worst fall -23%), versus +6.5% for holding BTC (worst fall -52%),
and +2.9% in the last 6 months while BTC fell 27%. It lost 13.7% on ETH over the same 3 years, so it is not proven:
it needs months of paper trading before any conclusion.
