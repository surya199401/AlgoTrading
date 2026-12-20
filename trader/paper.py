"""Paper trading: runs a strategy on live candles with pretend money. No real orders are ever sent.
State is saved to a JSON file so it survives restarts; every fill goes to a CSV log."""
import csv
import json
import os
import time
from datetime import date, datetime, timezone
import pandas as pd
from .data import latest_binance
from .portfolio import Portfolio
from .risk import RiskManager

INTERVAL_SECONDS = {"1m": 60, "5m": 300, "15m": 900, "1h": 3600, "4h": 14400, "1d": 86400}


def _log(msg: str) -> None:
    print(f"{datetime.now(timezone.utc):%Y-%m-%d %H:%M:%S}Z  {msg}", flush=True)


def run(symbol, interval, strategy, costs, limits, capital, state_dir="paper_state", once=False, market="spot"):
    """market="spot" (default, long-only) or "futures" (pretend USDT perpetual, long and short;
    pass FuturesCosts). Futures state goes to its own files (suffix _futures) and stores the
    signed qty (negative = short), entry price, margin and funding."""
    os.makedirs(state_dir, exist_ok=True)
    stem = f"{symbol}_{strategy.name}" + ("_futures" if market == "futures" else "")
    state_path = os.path.join(state_dir, f"{stem}.json")
    trades_path = os.path.join(state_dir, f"{stem}_trades.csv")
    pf = Portfolio(cash=capital, costs=costs, risk=RiskManager(limits), market=market)
    last_bar = None
    if os.path.exists(state_path):
        s = json.load(open(state_path))
        if s.get("market", "spot") != market:
            raise ValueError(f"{state_path} holds a {s.get('market', 'spot')} position, not {market}")
        pf.cash, pf.qty, pf.entry_price, last_bar = s["cash"], s["qty"], s["entry_price"], s["last_bar"]
        if market == "futures":
            pf.margin, pf.entry_fee = s["margin"], s.get("entry_fee", 0.0)
            pf.position_funding, pf.funding_total = s.get("position_funding", 0.0), s.get("funding_total", 0.0)
            pf.short_blocked = s.get("short_blocked", False)
        pf.risk.peak_equity, pf.risk.killed = s.get("peak_equity", 0.0), s.get("killed", False)
        if s.get("day"):   # keep the daily loss cap and order count across restarts
            pf.risk.day = date.fromisoformat(s["day"])
            pf.risk.day_start_equity = s.get("day_start_equity", 0.0)
            pf.risk.orders_today = s.get("orders_today", 0)
        _log(f"resumed: cash={pf.cash:.2f} qty={pf.qty:.6f}")

    while True:
        lookback = getattr(strategy, "lookback", None)    # strategies needing a long warm-up ask for more candles
        bars = latest_binance(symbol, interval) if lookback is None else latest_binance(symbol, interval, limit=lookback)
        sig = strategy.signals(bars)
        labels = getattr(strategy, "last_labels", None)
        # Process every closed candle since the last one seen, so a late or missed run
        # (e.g. a delayed scheduled job) catches up instead of skipping candles.
        if last_bar is None:
            new_bars = bars.index[-1:]
        else:
            new_bars = bars.index[bars.index > pd.Timestamp(last_bar)]
        for t in new_bars:
            target = float(sig.loc[t])
            price = bars.at[t, "close"]             # proxy for the next open
            n_before = len(pf.trades)
            pf.step(t, price, target)
            for tr in pf.trades[n_before:]:
                _log(f"PAPER {tr['side']} {tr['qty']:.6f} {symbol} @ {tr['price']:.2f} fee={tr['fee']:.4f} pnl={tr['pnl']:.4f} ({tr['reason']})")
                new = not os.path.exists(trades_path)
                with open(trades_path, "a", newline="") as f:
                    w = csv.DictWriter(f, fieldnames=list(tr))
                    if new:
                        w.writeheader()
                    w.writerow({**tr, "time": str(tr["time"])})
            last_bar = str(t)
            label = f" scenario={labels.loc[t]}" if labels is not None else ""
            _log(f"bar {t} close={price:.2f} target={target:g}{label} equity={pf.equity(price):.2f}"
                 + ("  [KILL SWITCH ON]" if pf.risk.killed else ""))
        if len(new_bars):
            r = pf.risk
            state = dict(cash=pf.cash, qty=pf.qty, entry_price=pf.entry_price, last_bar=last_bar,
                         peak_equity=r.peak_equity, killed=r.killed,
                         day=r.day.isoformat() if r.day else None, day_start_equity=r.day_start_equity,
                         orders_today=r.orders_today)
            if market == "futures":
                state.update(market=market, margin=pf.margin, entry_fee=pf.entry_fee,
                             position_funding=pf.position_funding, funding_total=pf.funding_total,
                             short_blocked=pf.short_blocked)
            json.dump(state, open(state_path, "w"), indent=1)
        else:
            _log(f"no new closed candle since {last_bar}")
        if once:
            return pf
        wait = INTERVAL_SECONDS.get(interval, 60)
        time.sleep(wait - time.time() % wait + 5)   # wake 5s after the next candle closes
