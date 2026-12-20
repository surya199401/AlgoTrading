# auto-trader

A starting point for automated trading: **backtesting and paper trading only**.
There is no live order code yet, on purpose. Nothing here sends real orders.

## What's here
| Part | File | What it does |
|---|---|---|
| Data | `trader/data.py` | Binance public candles (no API key), CSV files (e.g. Zerodha exports), synthetic test data |
| Strategies | `trader/strategy.py` | `ema` trend following, `rsi` mean reversion, `hold` baseline |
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
```
Results go to `results/`. A strategy is only interesting if it beats buy-and-hold **after costs**,
on more than one coin or stock, and over more than one time period.

## Paper trade
```bash
python run_paper.py --symbol BTCUSDT --interval 15m --strategy ema --capital 100
```
Leave it running (Ctrl+C to stop). State is saved in `paper_state/`, so restarting resumes.
If the computer was off, the next run catches up on the candles it missed.

### Paper trade in the cloud (no computer needed)
`.github/workflows/paper-trade.yml` runs the paper trader on GitHub Actions, handling every 15m candle
(BTCUSDT, 15m candles, `ema`, $100 starting capital; change these under `env:` in the file).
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
