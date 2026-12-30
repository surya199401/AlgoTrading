# auto-trader

A starting point for automated trading: **backtesting and paper trading only**.
There is no live order code yet, on purpose. Nothing here sends real orders.

## What's here
| Part | File | What it does |
|---|---|---|
| Data | `trader/data.py` | Binance public candles (no API key; more than 1000 recent candles are fetched in pages), CSV files (e.g. Zerodha exports), synthetic test data |
| Strategies | `trader/strategy.py` | `ema` trend following, `trend` slow EMA 50/200 for 4h candles, `trend_ls` long + short version of `trend` (futures only), `trend_ls_fg` / `bear_ls_fg` paper-account variants (below), `rsi` mean reversion, `hold` baseline, `scenario` detector + playbook |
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
python run_paper.py --symbol BTCUSDT --interval 4h --strategy trend_ls_fg --market futures --capital 100  # second cloud account
python run_paper.py --symbol BTCUSDT --interval 4h --strategy bear_ls_fg --market futures --capital 100   # third cloud account
python run_paper.py --symbol BTCUSDT --interval 4h --strategy trend --approve-resume   # human review done after a kill-switch fire
```
Paper mode uses the new risk design (below) by default; `--risk old` gives the old one (50% cap, permanent kill switch).
Futures paper state is kept in its own files (`paper_state/<SYMBOL>_<strategy>_futures.json`), holding the
signed position (negative = short), entry price, margin and funding.
Leave it running (Ctrl+C to stop). State is saved in `paper_state/`, so restarting resumes.
If the computer was off, the next run catches up on the candles it missed.

### Paper trade in the cloud (no computer needed)
`.github/workflows/paper-trade.yml` runs the paper trader on GitHub Actions, handling each new candle
for three paper accounts, $100 starting capital each (change these under `env:` in the file):
1. **main**: BTCUSDT 4h `trend` (EMA 50/200, buy-only, spot), state `BTCUSDT_ema_cross_50_200.json`.
2. **second**: BTCUSDT 4h `trend_ls_fg` (pretend futures 1x, long and short), state
   `BTCUSDT_trend_ls_fg_50_200_futures.json`. See "Second paper account" below.
3. **third**: BTCUSDT 4h `bear_ls_fg` (bear-market mode, pretend futures 1x), state
   `BTCUSDT_bear_ls_fg_50_200_futures.json`. See "Third paper account" below.
- Each run saves `paper_state/` (balance, trades CSV, `run_log.txt`) to the **`paper-state` branch**.
  Look there to review results.
- Start a run by hand: **Actions > Paper trading > Run workflow**. Pause it: **Disable workflow**.
- Each job stays up for about 5.5 hours and trades every candle as it closes. GitHub skips or delays
  many scheduled runs, so the schedule only has to fire now and then to start the next job.
- Free for public repos. Any candles missed between jobs are caught up.
- It has no exchange keys, so it can never place real orders.
- **Approve a resume after a kill-switch fire:** **Actions > Paper trading > Run workflow**, tick
  `approve_resume`, run. It marks the latest fire of all three accounts as reviewed (only the
  `review_approved_fires` field changes), pushes the state, then trades as normal.
  One tick approves **all three** accounts, so review the kill-switch log of each before ticking it.
- If any account fails 4 checks in a row, the job exits and all accounts wait for the next scheduled run.

### Risk design for the paper bots (Dec 2026 decision)
Decided by the Market Strategist at Surya's request (Risk Manager option L2 at 25%, conservative version).
Backtest of this exact design, BTC 4h spot `trend`, Aug 2017 to Dec 2026: +14.0%, worst fall -19.5%; the first fire
was 2017-12-10, it resumed 2018-02-21 and stopped for good on 2018-08-04. (Allowing a third fire gave +51%, -22%;
changing `max_fires` needs a new Risk Manager review.)
- Each position is at most **25%** of equity; if a position grows above **50%** of equity it is cut back
  to 50% at the next step (trade reason `trim`).
- 2% daily loss stop: unchanged.
- **Kill switch** at a 10% fall from peak: closes everything and **pauses for 30 days** (not permanent).
  Each fire is logged with date, equity and drawdown, marked "needs human review before resume", and
  saved in the state (`fires`, `paused_until`, `review_approved_fires`, `permanently_stopped`).
- After the 30 days, trading restarts only when **both**: a human has approved the fire (see above), and the
  strategy has gone flat/neutral (or to the opposite side) after the pause and then signals a fresh entry.
  On restart the peak resets to current equity.
- The **2nd fire is permanent**.
- Backtests keep the old design by default, so old results reproduce exactly; `--risk new` backtests the new
  one (there is no human in a backtest, so every fire counts as approved; the pause and fresh-entry rules apply).

BTCUSDT 4h, Aug 2017 - Dec 2026, $100, `--risk new`: `trend` spot +13.96%, max drawdown -19.45%, 2 fires
(Dec 2017, Aug 2018; permanent stop after that). `trend_ls_fg` futures (base funding) +24.25%, max drawdown
-12.58%, 2 fires (Dec 2017, Feb 2018; permanent after that). In both runs the bot stopped for good in 2018,
so these numbers say little about the last 8 years.

### Second paper account: `trend_ls_fg` (2-week trial to 4 Jan 2027, rules frozen)
- Rule: `trend_ls` (long while EMA50 > EMA200; short while EMA50 < EMA200 and close < EMA200) plus a
  Fear & Greed guard: **no new short when the previous UTC day's Crypto Fear & Greed index is 20 or
  lower**. An open short is kept. If the index can't be fetched (alternative.me, free, no key), no new
  shorts (fail safe), and the run log says so. Backtests read `data/fear_greed.csv` (`--fear-greed`).
- Pretend USDT perpetual futures at 1x. **Funding is an assumption** (`base`: +0.01% per 8h, longs pay,
  shorts receive); real funding rates are not fetched in paper mode.
- Same new risk design as above.
- Success bar, fixed in advance: after 2 weeks (4 Jan 2027) it must **beat the buy-only bot on return / max drawdown**
  and **stay within -23.5% max drawdown**. No tuning of its rules during the trial. Two weeks of 4h trading is only a handful of trades, so treat the result as a first read, not proof.

### Third paper account: `bear_ls_fg` (bear-market mode, 2-week trial to 4 Jan 2027, rules frozen)
Added Dec 2026 after the Scenario Tester's bear-mode test: it passed 5 of 6 checks and **failed the 2023 H1
sideways check**; its out-of-sample edge comes **mostly from the 2026 bear market**, so treat it as unproven.
- Longs: same as `trend` (EMA50 > EMA200 on 4h candles).
- Shorts only in the **weekly bear regime**: the last *completed* weekly close (weeks Monday 00:00 to Sunday
  close UTC, built from the 4h candles; the still-open week is never used) is below its 50-week average, and
  that average is falling (below its value a week earlier). Inside the regime the short rule is `trend_ls`'s
  (EMA50 < EMA200 and close < EMA200). When the regime ends, or the 4h rule exits, the bot goes flat.
- Same Fear & Greed guard as the second account (no new short when the previous UTC day's value is 20 or
  lower, or missing), same 8% short hard stop, same new risk design, same funding assumption.
- The 50-week average needs over a year of candles, so paper mode fetches the last 2400 4h candles
  (about 57 weeks) from Binance in pages of up to 1000. Too little history means no shorts.
- Backtest: `python run_backtest.py --source csv --csv data/BTCUSDT_4h.csv --market futures --strategy bear_ls_fg --risk new --capital 100`
- Evaluation: same 2-week frozen trial and success bar as the second account (beat the buy-only bot on
  return / max drawdown, stay within -23.5% max drawdown); no rule changes during the trial.
## Nifty and Bank Nifty paper accounts (Dec 2026)

Workflow `paper-trade-nse.yml` checks every 30 minutes from 15:45 to 23:15 IST, Mon-Sat (GitHub drops many scheduled runs; repeat checks change nothing)
and paper-trades two pretend Rs 10,000 accounts on daily candles from Yahoo Finance:
`^NSEI` (stand-in for the NIFTYBEES ETF) and `^NSEBANK` (stand-in for BANKBEES). Rules: EMA 50/200 trend,
long-only (a cash ETF can't be shorted overnight), Zerodha delivery charges, new risk design.
State is saved to the `paper-state-nse` branch. Yahoo is not reachable from the Claude cloud sandbox, so
backtests run in GitHub Actions: `nse-research.yml` ("Run workflow") runs `research/nse_scenarios.py`.
Yahoo's ETF history has gaps, zero prices and an unadjusted 2019 split, so the index price is used.
Results of the Dec 2026 scenario test: `research/nse/report.md`.

### Intraday (MIS) research backtest (Dec 2026, research only)
`python research/intraday_fetch.py` downloads 5m/15m (~60 days) and 60m (~2 years) Yahoo candles to
`research/intraday/data/` (run it in GitHub Actions; Yahoo is blocked in the sandbox).
`python research/intraday_backtest.py [--data DIR] [--out DIR] [--intervals 1m,5m,15m,60m]` then backtests the
Trading Expert's intraday rules (B0, B1, R1/R1h opening range, R2/R2b momentum, R3 VWAP, R4 gap fade, each with
and without the expiry/RBI-day filter "F") on NIFTYBEES / BANKBEES, with the index as a check column.
On 1-minute data it also runs M1 (5-minute opening range, 10x risk target), M2 (VWAP trend, 2 entries,
signals 09:30-14:30) and M3 (= R4 with stops checked every minute), plus 0.05% slippage-stress and
long-only rows and an ETF buy & hold line. `--intervals` (default all) picks which intervals to run; rows
and report sections of intervals not run are kept (e.g. `--intervals 1m` only replaces the
"1-minute data" section). Writes `research/intraday/report.md` and `research/intraday/results.csv`.
Not wired into paper trading.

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
| Head Trader | `head-trader.md` | Leads the six roles below. Daily: is there a good trade, with entry and exit, or is the call to wait? Uses `daily_review.py`; cannot override the Risk Manager |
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
