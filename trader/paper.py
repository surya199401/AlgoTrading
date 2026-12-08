"""Paper trading: runs a strategy on live candles with pretend money. No real orders are ever sent.
State is saved to a JSON file so it survives restarts; every fill goes to a CSV log."""
import csv
import json
import os
import time
from datetime import datetime, timezone
from .data import latest_binance
from .portfolio import Portfolio
from .risk import RiskManager

INTERVAL_SECONDS = {"1m": 60, "5m": 300, "15m": 900, "1h": 3600, "4h": 14400, "1d": 86400}


def _log(msg: str) -> None:
    print(f"{datetime.now(timezone.utc):%Y-%m-%d %H:%M:%S}Z  {msg}", flush=True)


def run(symbol, interval, strategy, costs, limits, capital, state_dir="paper_state", once=False):
    os.makedirs(state_dir, exist_ok=True)
    state_path = os.path.join(state_dir, f"{symbol}_{strategy.name}.json")
    trades_path = os.path.join(state_dir, f"{symbol}_{strategy.name}_trades.csv")
    pf = Portfolio(cash=capital, costs=costs, risk=RiskManager(limits))
    last_bar = None
    if os.path.exists(state_path):
        s = json.load(open(state_path))
        pf.cash, pf.qty, pf.entry_price, last_bar = s["cash"], s["qty"], s["entry_price"], s["last_bar"]
        pf.risk.peak_equity, pf.risk.killed = s.get("peak_equity", 0.0), s.get("killed", False)
        _log(f"resumed: cash={pf.cash:.2f} qty={pf.qty:.6f}")

    while True:
        bars = latest_binance(symbol, interval)
        t = bars.index[-1]
        if str(t) != last_bar:
            target = int(strategy.signals(bars).iloc[-1])
            price = bars["close"].iloc[-1]          # proxy for the next open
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
            json.dump(dict(cash=pf.cash, qty=pf.qty, entry_price=pf.entry_price, last_bar=last_bar,
                           peak_equity=pf.risk.peak_equity, killed=pf.risk.killed), open(state_path, "w"))
            _log(f"bar {t} close={price:.2f} target={target} equity={pf.equity(price):.2f}"
                 + ("  [KILL SWITCH ON]" if pf.risk.killed else ""))
        if once:
            return pf
        wait = INTERVAL_SECONDS.get(interval, 60)
        time.sleep(wait - time.time() % wait + 5)   # wake 5s after the next candle closes
