# auto-trader

A starting point for automated trading: **backtesting and paper trading only**.
There is no live order code yet, on purpose. Nothing here sends real orders.

## What's here
| Part | File | What it does |
|---|---|---|
| Data | `trader/data.py` | Binance public candles (no API key), CSV files (e.g. Zerodha exports), synthetic test data |
| Strategies | `trader/strategy.py` | `ema` trend following, `trend` slow EMA 50/200 for 4h candles, `trend_ls` long + short version of `trend` (futures only), `rsi` mean reversion, `hold` baseline, `scenario` detector + playbook |
| Scenario detector | `trader/regime.py` | Labels each candle warmup / shock / high_volatility / uptrend / downtrend / sideways |
| Costs | `trader/costs.py` | Crypto spot fee + India's 1% TDS; crypto futures fee + funding; Zerodha NSE delivery and intraday charges (approximate) |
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
python run_backtest.py --source csv --csv data/BTCUSDT_15m.csv --resample 4h --strategy trend
python run_backtest.py --source csv --csv data/BTCUSDT_15m.csv --resample 4h --market futures --strategy trend_ls --capital 100
python run_backtest.py --source csv --csv data/BTCUSDT_15m.csv --resample 4h --market futures --funding stress --strategy trend_ls
```
`--resample 4h` combines smaller candles (e.g. saved 15m data) into 4h candles before testing
(open = first, high = max, low = min, close = last, volume = sum; candles start at 00:00 UTC).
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

### Market modes: spot (default) and futures (long + short)
| `--market` | What it pretends to trade | Can short? | Costs per side |
|---|---|---|---|
| `crypto` (default) | Spot coins | No: a short signal (-1) means "be flat" | 0.1% fee, plus 1% TDS on each sale |
| `futures` | USDT-margined perpetual futures, 1x, isolated margin | Yes | 0.05% taker fee, no TDS modelled, plus funding |
| `nse-delivery` / `nse-intraday` | Indian shares via Zerodha | No | Zerodha charges (approximate) |

All modes add 0.05% slippage per fill and use the same risk limits for longs and shorts
(2% daily loss stop, 10% drawdown kill switch, 20 orders a day, position at most 50% of equity).
Futures mode also:
- **Funding** (`--funding`): charged on candles that open at 00:00, 08:00 and 16:00 UTC, on |qty| x price x rate.
  `base` (default) = +0.01% each time, longs pay and shorts receive (a typical BTC rate).
  `stress` = 0.03% each time, paid by **both** sides (a pessimistic case). Real funding changes every 8 hours
  and can turn negative; these are assumptions, not exchange data.
- **Short hard stop**: if a short is down more than 8% of its entry price at a candle's close, it is closed at the
  next open, and no new short opens until the signal leaves "short". The gap between the stop price and the fill
  is recorded (`stop_gap_pct` in the trade list).
- Trade list sides are `BUY`/`SELL` (long) and `SHORT`/`COVER` (short), with `funding` paid by the position
  (negative = received) and `liq_price`, the rough liquidation price at 1x (about +100% for a short).
  PnL is after fees and funding. The backtest prints long-side and short-side PnL separately, plus total fees and funding.
- A flip from long to short in one candle is two orders (close, then open), and the open is checked against the
  risk limits again after the close.
- Buy-and-hold is shown both as a futures position (paying funding for the whole period) and as plain spot.

### `trend_ls` strategy (4h candles, futures)
| Condition | Target |
|---|---|
| EMA50 > EMA200 | long (+1), same rule as `trend` |
| EMA50 < EMA200 **and** close < EMA200 | short (-1) |
| anything else, or first 200 candles | flat (0) |

The EMA crossover is from Murphy (1999); the "close below EMA200" filter for shorts is our own addition and
is not validated yet. In spot mode `trend_ls` trades exactly like `trend`.

**Futures / shorts: REJECTED by the Scenario Tester (Dec 2026), research only, not for use.**
On 3 years of BTC 4h data the short side lost money in every setting (0 of 5 closed shorts won with default
limits), the worst day was -6.25%, and `trend_ls` did worse than spot `trend` under stress funding (+7.9% vs +16.0%).
Shorts only helped in clear downtrends. Leverage is locked to 1x. Adding `--market` to the cloud workflow needs a
fresh Risk Manager review.

**India tax / legal caveat:** crypto futures on offshore exchanges raise questions this code cannot answer
(how futures profits and losses are taxed, whether 1% TDS or GST applies, and whether the exchange is registered
with FIU-IND). Funding and fees here are estimates and no tax is modelled for futures. Check with a tax adviser
before trading futures for real.

## Paper trade
```bash
python run_paper.py --symbol BTCUSDT --interval 4h --strategy trend --capital 100
python run_paper.py --symbol BTCUSDT --interval 15m --strategy ema --capital 100
python run_paper.py --symbol BTCUSDT --interval 15m --strategy scenario --capital 100
python run_paper.py --symbol BTCUSDT --interval 4h --strategy trend_ls --market futures --capital 100   # pretend long + short
```
Futures paper state is kept in its own files (`paper_state/<SYMBOL>_<strategy>_futures.json`), holding the
signed position (negative = short), entry price, margin and funding.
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
| Market Strategist | `market-strategist.md` | Watches macro (rates, CPI, dollar, Fed/CPI dates) and market conditions (funding, volume, sentiment, events); gives the Trading Expert context and filters, never trade rules |
| Performance Reviewer | `performance-reviewer.md` | Weekly review of paper trades against backtest expectations; flags rules that stop working |

## Why 4-hour candles (Dec 2026 test)
On 3 years of BTCUSDT data with fees, slippage and India's 1% TDS, every rule on 15-minute candles lost money
(about 6 round trips a week, each costing about 1.3% of the trade). `trend` on 4h candles made about +22% over
3 years with the kill switch off (33 round trips, worst fall -23%), versus +6.5% for holding BTC (worst fall -52%),
and +2.9% in the last 6 months while BTC fell 27%. It lost 13.7% on ETH over the same 3 years, so it is not proven:
it needs months of paper trading before any conclusion.
