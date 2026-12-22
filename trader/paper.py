"""Paper trading: runs a strategy on live candles with pretend money. No real orders are ever sent.
State is saved to a JSON file so it survives restarts; every fill goes to a CSV log."""
import csv
import json
import os
import time
from datetime import date, datetime, timedelta, timezone
import pandas as pd
from .data import latest_binance, latest_yahoo
from .portfolio import Portfolio
from .risk import RiskManager

CHECK_STALE = True   # tests on old synthetic candles switch this off
INTERVAL_SECONDS = {"1m": 60, "5m": 300, "15m": 900, "1h": 3600, "4h": 14400, "1d": 86400}


def _data_problem(bars, interval: str, lookback, source: str = "binance") -> str:
    """Why the candles can't be trusted, or "" if they look fine: too few, gaps, or stale.
    source="yahoo" (NSE daily candles): weekends and market holidays are normal gaps, so only gaps
    longer than 7 days count, and the latest candle may be up to 5 days old (long holiday weekends)."""
    step = pd.Timedelta(seconds=INTERVAL_SECONDS.get(interval, 60))
    if len(bars) < 2:
        return f"only {len(bars)} candles"
    diffs = bars.index.to_series().diff().dropna()
    gaps = int((diffs > pd.Timedelta(days=7)).sum()) if source == "yahoo" else int((diffs != step).sum())
    if gaps:
        return f"{gaps} gap(s) between candles"
    age = pd.Timestamp.now(tz="UTC") - (bars.index[-1] + step)
    max_age = pd.Timedelta(days=5) if source == "yahoo" else 2 * step
    if CHECK_STALE and age > max_age:
        return f"latest closed candle is stale ({age})"
    return ""


def _save_json(obj, path: str) -> None:
    """Write state atomically: a crash mid-write can't leave a half-written file."""
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(obj, f, indent=1)
    os.replace(tmp, path)


def _log(msg: str) -> None:
    print(f"{datetime.now(timezone.utc):%Y-%m-%d %H:%M:%S}Z  {msg}", flush=True)


def state_paths(symbol, strategy, market="spot", state_dir="paper_state"):
    """State JSON and trade-log CSV for one paper account (futures files get the suffix _futures)."""
    stem = f"{symbol}_{strategy.name}" + ("_futures" if market == "futures" else "")
    return os.path.join(state_dir, f"{stem}.json"), os.path.join(state_dir, f"{stem}_trades.csv")


def _fires_in(s: dict) -> int:
    # State saved before the kill-switch redesign has no "fires": a killed account counts as one fire.
    return s.get("fires", 1 if s.get("killed") else 0)


def approve_resume(symbol, strategy, market="spot", state_dir="paper_state") -> str:
    """Human review done: allow the account to resume after its latest kill-switch fire (the pause and
    the fresh-entry rule still apply). Only review_approved_fires changes; nothing is traded."""
    state_path, _ = state_paths(symbol, strategy, market, state_dir)
    if not os.path.exists(state_path):
        msg = f"{state_path}: no paper state yet, nothing to approve"
    else:
        s = json.load(open(state_path))
        s["review_approved_fires"] = _fires_in(s)
        _save_json(s, state_path)
        msg = (f"{state_path}: resume approved for fire {s['review_approved_fires']}"
               + (" (kill switch never fired)" if not s["review_approved_fires"] else
                  "; trading restarts after the pause, once the strategy goes flat and signals a fresh entry"
                  " (no restart if the stop is permanent)"))
    _log(msg)
    return msg


def run(symbol, interval, strategy, costs, limits, capital, state_dir="paper_state", once=False, market="spot",
        source="binance", fractional=True):
    """source="binance" (crypto) or "yahoo" (NSE daily candles, e.g. NIFTYBEES.NS; pass fractional=False
    and ZerodhaEquityCosts so only whole units are bought, with Zerodha delivery charges).
    market="spot" (default, long-only) or "futures" (pretend USDT perpetual, long and short;
    pass FuturesCosts). Futures state goes to its own files (suffix _futures) and stores the
    signed qty (negative = short), entry price, margin and funding."""
    os.makedirs(state_dir, exist_ok=True)
    state_path, trades_path = state_paths(symbol, strategy, market, state_dir)
    pf = Portfolio(cash=capital, costs=costs, risk=RiskManager(limits), market=market, fractional=fractional)
    last_bar = None
    if os.path.exists(state_path):
        s = json.load(open(state_path))
        if s.get("market", "spot") != market:
            raise ValueError(f"{state_path} holds a {s.get('market', 'spot')} position, not {market}")
        pf.cash, pf.qty, pf.entry_price, last_bar = s["cash"], s["qty"], s["entry_price"], s["last_bar"]
        pf.entry_fee = s.get("entry_fee", 0.0)     # futures only; spot PnL after a restart ignores the buy fee, as before
        if market == "futures":
            pf.margin = s["margin"]
            pf.position_funding, pf.funding_total = s.get("position_funding", 0.0), s.get("funding_total", 0.0)
            pf.short_blocked = s.get("short_blocked", False)
        r = pf.risk
        r.peak_equity, r.killed = s.get("peak_equity", 0.0), s.get("killed", False)
        r.fires, r.review_approved_fires = _fires_in(s), s.get("review_approved_fires", 0)
        r.fire_direction, r.flat_seen = s.get("fire_direction", 0), s.get("flat_seen", False)
        if "permanently_stopped" in s:
            r.permanently_stopped = s["permanently_stopped"]
            r.paused_until = date.fromisoformat(s["paused_until"]) if s.get("paused_until") else None
        elif r.killed:      # killed before the redesign: the fire date is unknown, so the pause counts from the last bar
            r.permanently_stopped = limits.pause_days is None or r.fires >= limits.max_fires
            if not r.permanently_stopped:
                r.paused_until = pd.Timestamp(last_bar).date() + timedelta(days=limits.pause_days)
        if s.get("day"):   # keep the daily loss cap and order count across restarts
            pf.risk.day = date.fromisoformat(s["day"])
            pf.risk.day_start_equity = s.get("day_start_equity", 0.0)
            pf.risk.orders_today = s.get("orders_today", 0)
        _log(f"resumed: cash={pf.cash:.2f} qty={pf.qty:.6f}")

    while True:
        lookback = getattr(strategy, "lookback", None)    # strategies needing a long warm-up ask for more candles
        fetch = latest_yahoo if source == "yahoo" else latest_binance
        bars = fetch(symbol, interval) if lookback is None else fetch(symbol, interval, limit=lookback)
        if lookback and len(bars) < lookback:   # fewer candles than asked: slow indicators may not be ready
            _log(f"warning: got {len(bars)} of {lookback} candles")
        problem = _data_problem(bars, interval, lookback, source)
        if problem:   # bad data: trade nothing and keep the saved state; the next check tries again
            _log(f"DATA PROBLEM, skipping this check: {problem}")
            if once:
                return pf
            time.sleep(INTERVAL_SECONDS.get(interval, 60))
            continue
        sig = strategy.signals(bars)
        labels = getattr(strategy, "last_labels", None)
        short_ok = getattr(strategy, "last_short_ok", None)    # Fear & Greed guard (trend_ls_fg)
        # Process every closed candle since the last one seen, so a late or missed run
        # (e.g. a delayed scheduled job) catches up instead of skipping candles.
        if last_bar is None:
            new_bars = bars.index[-1:]
        else:
            new_bars = bars.index[bars.index > pd.Timestamp(last_bar)]
        for t in new_bars:
            target = float(sig.loc[t])
            price = bars.at[t, "close"]             # proxy for the next open
            n_before, n_risk = len(pf.trades), len(pf.risk.log)
            pf.step(t, price, target, allow_new_short=True if short_ok is None else bool(short_ok.loc[t]))
            for line in pf.risk.log[n_risk:]:
                _log(f"RISK {line}")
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
            if short_ok is not None and target < 0 and not short_ok.loc[t] and pf.qty >= 0:
                label += " [new short blocked: Fear & Greed <= 20 or unavailable]"
            _log(f"bar {t} close={price:.2f} target={target:g}{label} equity={pf.equity(price):.2f}"
                 + (("  [KILL SWITCH: PERMANENT STOP]" if pf.risk.permanently_stopped else
                     f"  [KILL SWITCH: PAUSED, fire {pf.risk.fires}, until {pf.risk.paused_until}, "
                     f"approved fires {pf.risk.review_approved_fires}]") if pf.risk.killed else ""))
        if len(new_bars):
            r = pf.risk
            state = dict(cash=pf.cash, qty=pf.qty, entry_price=pf.entry_price, last_bar=last_bar,
                         peak_equity=r.peak_equity, killed=r.killed,
                         day=r.day.isoformat() if r.day else None, day_start_equity=r.day_start_equity,
                         orders_today=r.orders_today,
                         fires=r.fires, paused_until=r.paused_until.isoformat() if r.paused_until else None,
                         review_approved_fires=r.review_approved_fires, permanently_stopped=r.permanently_stopped,
                         fire_direction=r.fire_direction, flat_seen=r.flat_seen)
            if market == "futures":
                state.update(market=market, margin=pf.margin, entry_fee=pf.entry_fee,
                             position_funding=pf.position_funding, funding_total=pf.funding_total,
                             short_blocked=pf.short_blocked)
            _save_json(state, state_path)
        else:
            _log(f"no new closed candle since {last_bar}")
        if once:
            return pf
        wait = INTERVAL_SECONDS.get(interval, 60)
        time.sleep(wait - time.time() % wait + 5)   # wake 5s after the next candle closes
