"""Intraday (MIS) backtest of simple Nifty / Bank Nifty day-trading rules. RESEARCH ONLY.

Plain-English summary
---------------------
We trade the ETF (NIFTYBEES for Nifty, BANKBEES for Bank Nifty) on Zerodha MIS: every position is
opened and closed on the same day. Signals and profit/loss are both computed on the ETF's own
candles. The same rules are also run on the index (^NSEI / ^NSEBANK) as a "check column": you cannot
buy the index itself, so index rows use fractional units and only show whether the signal idea works
on the cleaner index prices.

Money rules (Trading Expert spec):
  * Rs 10,000 starting capital per instrument; each trade uses 50% of current capital (whole ETF units).
  * No leverage. Long and short both allowed (MIS shorts are allowed intraday).
  * Orders fill at the OPEN of the bar after the signal bar closes (no look-ahead).
  * Everything is closed at 15:15 (open of the 15:15 bar on 5m/15m data; close of the 14:15 bar on
    60m data, which is the same moment).
  * A stop fills at the stop price, or at the bar's open if the bar opened beyond it (gap). If the stop
    and the target are both inside one bar we assume the stop was hit first (conservative).
  * Costs per side: Zerodha intraday charges (trader/costs.py) plus 0.02% slippage.
  * Daily loss stop: if the day's realised + open loss reaches 2% of start-of-day capital, close and
    stop trading for the day.

Rules: B0 (no trade), B1 (long all day), R1/R1h (opening range breakout), R2/R2b (intraday momentum),
R3 (VWAP trend, ETF 5m/15m only), R4 (gap fade). Filter "F" skips F&O expiry days and RBI days.

Usage:  python research/intraday_backtest.py [--data research/intraday/data] [--out research/intraday]
"""
import argparse
import math
import os
import sys
from dataclasses import dataclass
from datetime import date, time, timedelta
from typing import Optional

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import numpy as np
import pandas as pd
from trader.costs import ZerodhaEquityCosts

# ---------------------------------------------------------------- settings (Trading Expert spec)
START_CAPITAL = 10_000.0
POSITION_FRACTION = 0.50        # each trade uses 50% of current capital
SLIPPAGE = 0.0002               # 0.02% of price, per side, always against us
DAY_LOSS_STOP = 0.02            # 2% of start-of-day capital
COSTS = ZerodhaEquityCosts(intraday=True)
ORB_MIN_MOVE = 0.0005           # opening range must move >= 0.05% open->close to give a signal
GAP_MIN = 0.005                 # gap fade needs a gap of more than 0.5%
VWAP_MAX_ENTRIES = 3

PAIRS = {"NIFTYBEES": "NSEI", "BANKBEES": "NSEBANK"}      # ETF -> index it tracks
INTERVALS = {"5m": 5, "15m": 15, "60m": 60}
FLAT_TIME = time(15, 15)

# F&O expiry days in the 60-day window (from the Market Strategist).
EXPIRY_WINDOW_START = date(2026, 10, 23)
EXPIRY_IN_WINDOW = {date(2026, 10, 27), date(2026, 11, 3), date(2026, 11, 9), date(2026, 11, 17),
                    date(2026, 11, 23), date(2026, 12, 1), date(2026, 12, 8), date(2026, 12, 15)}
WEEKLY_EXPIRY_SWITCH = date(2025, 9, 1)     # before: Thursdays, from: Tuesdays (approximation)
# RBI policy decision days. 2026 dates other than December could not be confirmed, so they are not flagged.
RBI_DAYS = {date(2025, 2, 7), date(2025, 4, 9), date(2025, 6, 6), date(2025, 8, 6), date(2025, 10, 1),
            date(2025, 12, 5), date(2026, 12, 4), date(2026, 12, 5)}

# 60m regime periods: (label, first day, last day)
PERIODS = [("2025 H1", date(2024, 12, 1), date(2025, 6, 30)),
           ("2025 H2", date(2025, 7, 1), date(2025, 12, 31)),
           ("2026 H1", date(2026, 1, 1), date(2026, 6, 30)),
           ("2026 H2", date(2026, 7, 1), date(2026, 12, 31)),
           ("Oct 2026 (selloff)", date(2026, 10, 1), date(2026, 10, 31)),
           ("Nov 2026 (rally)", date(2026, 11, 1), date(2026, 11, 30))]


# ---------------------------------------------------------------- data cleaning
@dataclass
class Session:
    """One trading day of bars. bars has columns t (bar start time), open, high, low, close, volume,
    with a 0..n-1 index. prev_close is the previous kept session's last close (NaN if unknown)."""
    day: date
    bars: pd.DataFrame
    prev_close: float

    def at(self, hhmm: str) -> Optional[int]:
        """Row number of the bar that STARTS at hh:mm, or None if that bar is missing."""
        hit = np.flatnonzero(self.bars["t"].to_numpy() == pd.Timestamp(hhmm).time())
        return int(hit[0]) if len(hit) else None


def load_csv(path: str) -> pd.DataFrame:
    df = pd.read_csv(path, parse_dates=["time_ist"])
    return df.sort_values("time_ist").drop_duplicates("time_ist").reset_index(drop=True)


def clean_sessions(df: pd.DataFrame, minutes: int, log: Optional[list] = None) -> list:
    """Split raw bars into clean trading sessions.

    Drops (and notes in `log`):
      * bars not on the interval grid (e.g. a stray 09:52:02 'live' bar)
      * sessions on Saturday/Sunday (special sessions such as Muhurat trading)
      * sessions with fewer than 50% of the usual number of bars (special/short sessions, data holes)
      * sessions whose last bar starts before 15:00 (partial day, e.g. today's unfinished session)
      * sessions that do not start with the 09:15 bar (the data begins mid-morning). Their last close is
        still used as the next day's 'previous close'.
    """
    log = log if log is not None else []
    t = df["time_ist"]
    mins = (t.dt.hour * 60 + t.dt.minute) - (9 * 60 + 15)
    on_grid = (t.dt.second == 0) & (mins >= 0) & (mins % minutes == 0)
    for ts in t[~on_grid]:
        log.append(f"dropped off-grid bar {ts}")
    df = df[on_grid].copy()
    df["day"] = df["time_ist"].dt.date
    groups = {d: g for d, g in df.groupby("day")}
    usual = float(np.median([len(g) for g in groups.values()])) if groups else 0.0

    sessions, prev_close = [], float("nan")
    for d in sorted(groups):
        g = groups[d]
        if d.weekday() >= 5:
            log.append(f"dropped {d}: weekend session ({len(g)} bars)")
            continue
        if len(g) < 0.5 * usual:
            log.append(f"dropped {d}: only {len(g)} bars (usual {usual:.0f})")
            continue
        if g["time_ist"].iloc[-1].time() < time(15, 0):
            log.append(f"dropped {d}: partial session, last bar starts {g['time_ist'].iloc[-1].time()}")
            continue
        last_close = float(g["close"].iloc[-1])
        if g["time_ist"].iloc[0].time() != time(9, 15):
            log.append(f"dropped {d}: data starts at {g['time_ist'].iloc[0].time()} not 09:15 "
                       "(kept only as previous close)")
            prev_close = last_close
            continue
        bars = pd.DataFrame({"t": g["time_ist"].dt.time.to_numpy(),
                             "open": g["open"].to_numpy(float), "high": g["high"].to_numpy(float),
                             "low": g["low"].to_numpy(float), "close": g["close"].to_numpy(float),
                             "volume": g["volume"].to_numpy(float)})
        sessions.append(Session(d, bars, prev_close))
        prev_close = last_close
    return sessions


# ---------------------------------------------------------------- calendar filter (F)
def expiry_days(trading_days) -> set:
    """F&O expiry days. Inside the 60-day window: the Market Strategist's exact list. Before it
    (APPROXIMATION): every Tuesday from 2025-09-01, every Thursday before that; if that day was not a
    trading day, the trading day just before it."""
    trading = set(trading_days)
    out = set(EXPIRY_IN_WINDOW)
    if not trading:
        return out
    d = min(trading)
    while d < EXPIRY_WINDOW_START:
        weekday = 1 if d >= WEEKLY_EXPIRY_SWITCH else 3      # Tue / Thu
        if d.weekday() == weekday:
            e = d
            while e not in trading and e > d - timedelta(days=4):
                e -= timedelta(days=1)
            if e in trading:
                out.add(e)
        d += timedelta(days=1)
    return out


def skip_days(trading_days) -> set:
    return expiry_days(trading_days) | RBI_DAYS


# ---------------------------------------------------------------- trade simulation
@dataclass
class Intent:
    """A planned trade: enter at the OPEN of bar entry_i, be flat by bar exit_i ('open' or 'close').
    Optional protective stop and profit target (raw prices, slippage is added on top)."""
    side: int                       # +1 long, -1 short
    entry_i: int
    exit_i: int
    exit_at: str = "open"
    stop: Optional[float] = None
    target: Optional[float] = None


def flat_point(s: Session, minutes: int):
    """Where the 15:15 hard-flat happens: (bar row, 'open'|'close'), or None if the bar is missing.
    5m/15m: open of the 15:15 bar. 60m: close of the 14:15 bar (spec)."""
    if minutes == 60:
        i = s.at("14:15")
        return (i, "close") if i is not None else None
    i = s.at("15:15")
    if i is not None:
        return (i, "open")
    before = np.flatnonzero(s.bars["t"].to_numpy() < FLAT_TIME)     # 15:15 bar missing: last close before
    return (int(before[-1]), "close") if len(before) else None


def round_trip_cost(notional: float, side: int = 1, costs=COSTS, slip: float = SLIPPAGE) -> float:
    """Rupee cost of opening and closing `notional` (fees both sides + slippage both sides)."""
    fees = costs.buy(notional) + costs.sell(notional)
    return fees + 2 * slip * notional


def simulate_day(s: Session, intents: list, capital: float, fractional: bool = False,
                 costs=COSTS, slip: float = SLIPPAGE, day_stop: float = DAY_LOSS_STOP):
    """Run one day's planned trades bar by bar. Returns (list of trade dicts, capital after the day).

    Trades run one after another (each intent starts at or after the previous one ends). The daily
    loss stop is checked against every bar's worst price; once hit, the rest of the day is skipped."""
    o, h, l, c = (s.bars[k].to_numpy() for k in ("open", "high", "low", "close"))
    sod, realised, trades = capital, 0.0, []
    for it in intents:
        side = it.side
        raw_in = o[it.entry_i]
        fill_in = raw_in * (1 + side * slip)                  # buy a bit higher / sell a bit lower
        want = POSITION_FRACTION * capital
        qty = want / fill_in if fractional else math.floor(want / fill_in)
        if qty <= 0:
            continue
        cost_in = costs.buy(qty * fill_in) if side > 0 else costs.sell(qty * fill_in)
        # Price at which (realised today + this position's open P&L) = -2% of start-of-day capital.
        loss_level = fill_in - side * (day_stop * sod + realised - cost_in) / qty
        prot, prot_reason = loss_level, "day_loss_stop"
        if it.stop is not None and side * (it.stop - loss_level) > 0:       # trade stop is closer
            prot, prot_reason = it.stop, "stop"

        raw_out, reason, out_i = None, None, None
        for j in range(it.entry_i, len(o)):
            if j == it.exit_i and it.exit_at == "open":
                raw_out, reason = o[j], "15:15" if s.bars["t"].iloc[j] >= FLAT_TIME else "exit"
            elif side * (o[j] - prot) <= 0:                  # opened at/through the stop: fill at open
                raw_out, reason = o[j], prot_reason
            elif it.target is not None and side * (o[j] - it.target) >= 0:
                raw_out, reason = it.target, "target"         # conservative: no credit for a better open
            else:
                worst, best = (l[j], h[j]) if side > 0 else (h[j], l[j])
                if side * (worst - prot) <= 0:                # stop first if both are in this bar
                    raw_out, reason = prot, prot_reason
                elif it.target is not None and side * (best - it.target) >= 0:
                    raw_out, reason = it.target, "target"
                elif j == it.exit_i:                          # exit_at == "close"
                    raw_out, reason = c[j], "15:15"
            if raw_out is not None:
                out_i = j
                break
        if raw_out is None:                                   # safety net: never carry overnight
            raw_out, reason, out_i = c[-1], "last_bar", len(o) - 1

        fill_out = raw_out * (1 - side * slip)
        cost_out = costs.sell(qty * fill_out) if side > 0 else costs.buy(qty * fill_out)
        gross = side * qty * (fill_out - fill_in)
        net = gross - cost_in - cost_out
        realised += net
        capital += net
        trades.append({"day": s.day, "side": side, "entry_time": s.bars["t"].iloc[it.entry_i],
                       "exit_time": s.bars["t"].iloc[out_i], "qty": qty,
                       "entry": fill_in, "exit": fill_out, "notional": qty * fill_in,
                       "fees": cost_in + cost_out, "slippage": slip * qty * (raw_in + raw_out),
                       "net": net, "net_pct": net / (qty * fill_in), "reason": reason})
        if reason == "day_loss_stop" or realised <= -day_stop * sod:
            break
    return trades, capital


# ---------------------------------------------------------------- the rules
# Each rule looks at one session and returns a list of Intents. A rule may only use bars up to and
# including its signal bar; the entry is always the NEXT bar's open. If a bar it needs is missing it
# returns [] (fail safe: no trade).

def rule_b1(s: Session, minutes: int) -> list:
    """B1: buy at the 09:15 open, sell at 15:15."""
    fp = flat_point(s, minutes)
    return [Intent(+1, 0, *fp)] if fp and s.at("09:15") == 0 else []


def _opens_before_flat(entry_i: int, fp) -> bool:
    """True if a position opened at bar entry_i's open would be open before the 15:15 flat point."""
    flat_i, flat_at = fp
    return entry_i < flat_i or (entry_i == flat_i and flat_at == "close")


def rule_orb(s: Session, minutes: int) -> list:
    """R1 (5m/15m): opening range = 09:15-09:30 (three 5m bars or one 15m bar), enter at the 09:30 open.
    R1h (60m): the range is the 09:15-10:15 bar, enter at the 10:15 open.
    Range close above range open by >=0.05% -> long, below by >=0.05% -> short.
    Stop at the opposite end of the range. Exit 15:15. One trade per day."""
    last_range_bar = {5: "09:25", 15: "09:15", 60: "09:15"}[minutes]
    entry_bar = {5: "09:30", 15: "09:30", 60: "10:15"}[minutes]
    first, last, entry, fp = s.at("09:15"), s.at(last_range_bar), s.at(entry_bar), flat_point(s, minutes)
    if None in (first, last, entry, fp) or not _opens_before_flat(entry, fp):
        return []
    rng = s.bars.iloc[first:last + 1]
    if len(rng) != max(1, 15 // minutes) or entry != last + 1:     # a range bar is missing
        return []
    move = rng["close"].iloc[-1] / rng["open"].iloc[0] - 1
    if move >= ORB_MIN_MOVE:
        return [Intent(+1, entry, *fp, stop=float(rng["low"].min()))]
    if move <= -ORB_MIN_MOVE:
        return [Intent(-1, entry, *fp, stop=float(rng["high"].max()))]
    return []


def _momentum(s: Session, minutes: int, signal_bar: str, entry_bar: str) -> list:
    sig, entry, fp = s.at(signal_bar), s.at(entry_bar), flat_point(s, minutes)
    if (None in (sig, entry, fp) or not np.isfinite(s.prev_close) or entry <= sig
            or not _opens_before_flat(entry, fp)):
        return []
    ret = s.bars["close"].iloc[sig] / s.prev_close - 1
    if ret == 0:
        return []
    return [Intent(1 if ret > 0 else -1, entry, *fp)]


def rule_r2(s: Session, minutes: int) -> list:
    """R2: sign of (previous close -> close of the bar ending 10:15); enter 14:15 open, exit 15:15."""
    signal_bar = {5: "10:10", 15: "10:00", 60: "09:15"}[minutes]
    return _momentum(s, minutes, signal_bar, "14:15")


def rule_r2b(s: Session, minutes: int) -> list:
    """R2b (5m/15m): sign of (previous close -> close of the bar ending 09:45); enter 14:45, exit 15:15."""
    signal_bar = {5: "09:40", 15: "09:30"}[minutes]
    return _momentum(s, minutes, signal_bar, "14:45")


def session_vwap(bars: pd.DataFrame) -> pd.Series:
    """Running VWAP from 09:15 using typical price (high+low+close)/3. NaN until some volume trades.
    Value at row k uses rows 0..k only."""
    tp = (bars["high"] + bars["low"] + bars["close"]) / 3
    vol = bars["volume"].fillna(0.0)
    cum_vol = vol.cumsum()
    return ((tp * vol).cumsum() / cum_vol).where(cum_vol > 0)


def vwap_positions(bars: pd.DataFrame, first_signal: int, last_signal: int,
                   max_entries: int = VWAP_MAX_ENTRIES) -> list:
    """Desired position held during each bar, decided at the previous bar's close.

    From bar `first_signal` to `last_signal`: close above VWAP -> want long, below -> want short (equal or
    no VWAP yet -> keep what we have). Changing position happens at the next bar's open. Every new
    position (including a flip) is an entry; at most `max_entries` per day. When the last allowed position
    would be flipped, it is closed instead and we stay flat for the rest of the day.
    Returns pos[k] for every bar k (position held from bar k's open)."""
    vwap = session_vwap(bars)
    pos = [0] * len(bars)
    cur, entries, done = 0, 0, False
    for k in range(len(bars)):
        pos[k] = cur
        if k < first_signal or k > last_signal or done:
            continue
        close, v = bars["close"].iloc[k], vwap.iloc[k]
        want = cur if (not np.isfinite(v) or close == v) else (1 if close > v else -1)
        if want != cur:
            if entries < max_entries:
                cur, entries = want, entries + 1
            else:                                 # out of entries: close the last position, stay flat
                cur, done = 0, True
    return pos


def rule_vwap(s: Session, minutes: int) -> list:
    """R3 (ETF, 5m/15m): follow price vs session VWAP from the bar ending 09:30, max 3 entries, exit 15:15."""
    first = s.at({5: "09:25", 15: "09:15"}[minutes])
    fp = flat_point(s, minutes)
    if first is None or fp is None or s.bars["volume"].sum() <= 0:
        return []
    flat_i, flat_at = fp
    # a signal at bar k is acted on at bar k+1's open, which must be before the 15:15 flat
    last_signal = flat_i - 2 if flat_at == "open" else flat_i - 1
    pos = vwap_positions(s.bars, first, last_signal) + [0]
    intents, k = [], first + 1
    while k <= flat_i:
        if pos[k] != 0 and pos[k] != pos[k - 1]:            # a position starts at bar k's open
            end = k + 1
            while end <= flat_i and pos[end] == pos[k]:
                end += 1
            if end > flat_i:                                  # held until the hard flat
                intents.append(Intent(pos[k], k, flat_i, flat_at))
            else:
                intents.append(Intent(pos[k], k, end, "open"))
            k = end
        else:
            k += 1
    return intents


def rule_gap_fade(s: Session, minutes: int) -> list:
    """R4: 09:15 open more than 0.5% away from previous close -> trade against the gap at the next bar's
    open. Target = previous close; stop = entry -/+ gap size; else exit 15:15. Skipped if the gap has
    already closed by the entry (nothing left to fade)."""
    first, fp = s.at("09:15"), flat_point(s, minutes)
    if first is None or fp is None or not np.isfinite(s.prev_close) or first + 1 >= len(s.bars):
        return []
    entry_i = first + 1
    gap = s.bars["open"].iloc[first] - s.prev_close
    if abs(gap) <= GAP_MIN * s.prev_close or not _opens_before_flat(entry_i, fp):
        return []
    side = -1 if gap > 0 else 1
    entry_px = s.bars["open"].iloc[entry_i]          # known at the moment of the fill
    if side * (s.prev_close - entry_px) <= 0:        # already at/through the target
        return []
    return [Intent(side, entry_i, *fp, stop=float(entry_px - side * abs(gap)), target=float(s.prev_close))]


def rule_none(s, minutes):
    return []


RULES = {"B0": rule_none, "B1": rule_b1, "R1": rule_orb, "R2": rule_r2, "R2b": rule_r2b,
         "R3": rule_vwap, "R4": rule_gap_fade}


def rules_for(minutes: int, is_etf: bool) -> list:
    if minutes == 60:
        return ["B0", "B1", "R1h", "R2", "R4"]
    out = ["B0", "B1", "R1", "R2", "R2b"] + (["R3"] if is_etf else []) + ["R4"]
    return out


def rule_fn(name):
    return RULES["R1" if name == "R1h" else name]


# ---------------------------------------------------------------- backtest + statistics
def backtest(sessions: list, rule: str, minutes: int, fractional: bool, skip: set = frozenset()):
    """Run a rule over all sessions. Returns (trades DataFrame, daily DataFrame)."""
    capital, all_trades, days = START_CAPITAL, [], []
    fn = rule_fn(rule)
    for s in sessions:
        sod = capital
        intents = [] if s.day in skip else fn(s, minutes)
        trades, capital = simulate_day(s, intents, capital, fractional)
        all_trades += trades
        days.append({"day": s.day, "sod": sod, "eod": capital, "pnl": capital - sod})
    return pd.DataFrame(all_trades), pd.DataFrame(days)


def stats(trades: pd.DataFrame, daily: pd.DataFrame, annualise: bool) -> dict:
    n = len(trades)
    pnl = float(daily["pnl"].sum()) if len(daily) else 0.0
    equity = np.concatenate([[START_CAPITAL], START_CAPITAL + np.cumsum(daily["pnl"].to_numpy())])
    peak = np.maximum.accumulate(equity)
    day_pct = (daily["pnl"] / daily["sod"]) if len(daily) else pd.Series(dtype=float)
    traded = day_pct[daily["pnl"] != 0] if len(daily) else day_pct
    wins = trades["net"][trades["net"] > 0].sum() if n else 0.0
    losses = -trades["net"][trades["net"] < 0].sum() if n else 0.0
    best2 = daily["pnl"].nlargest(2).clip(lower=0).sum() if len(daily) else 0.0
    out = {"trades": n,
           "win_%": round(100 * (trades["net"] > 0).mean(), 1) if n else np.nan,
           "net_Rs": round(pnl, 1),
           "net_%": round(100 * pnl / START_CAPITAL, 2),
           "avg_%_trade": round(100 * trades["net_pct"].mean(), 3) if n else np.nan,
           "profit_factor": round(wins / losses, 2) if losses > 0 else (np.inf if wins > 0 else np.nan),
           "max_dd_%": round(100 * float(((equity - peak) / peak).min()), 2),
           "worst_day_%": round(100 * traded.min(), 2) if len(traded) else 0.0,
           "best_day_%": round(100 * traded.max(), 2) if len(traded) else 0.0,
           "costs_Rs": round(float(trades["fees"].sum() + trades["slippage"].sum()), 1) if n else 0.0,
           "net_ex_best2_Rs": round(pnl - best2, 1),
           "sessions": len(daily)}
    if annualise and len(daily):
        growth = equity[-1] / START_CAPITAL
        out["annual_%"] = round(100 * (growth ** (252 / len(daily)) - 1), 2) if growth > 0 else -100.0
    return out


def period_split(daily: pd.DataFrame, trades: pd.DataFrame, index_sessions: list) -> list:
    """60m results by regime period, with the index's own move (first 09:15 open -> last close)."""
    rows = []
    idx_by_day = {s.day: s for s in index_sessions}
    for label, a, b in PERIODS:
        d = daily[(daily["day"] >= a) & (daily["day"] <= b)]
        if not len(d):
            continue
        t = trades[(trades["day"] >= a) & (trades["day"] <= b)] if len(trades) else trades
        idays = [x for x in sorted(idx_by_day) if a <= x <= b]
        move = (idx_by_day[idays[-1]].bars["close"].iloc[-1] / idx_by_day[idays[0]].bars["open"].iloc[0] - 1
                if idays else np.nan)
        rows.append({"period": label, "from": d["day"].iloc[0], "to": d["day"].iloc[-1], "trades": len(t),
                     "net_Rs": round(float(d["pnl"].sum()), 1),
                     "net_%": round(100 * float(d["pnl"].sum()) / float(d["sod"].iloc[0]), 2),
                     "index_move_%": round(100 * move, 2)})
    return rows


# ---------------------------------------------------------------- main
def run(data_dir: str, out_dir: str):
    data_log, results, regimes, index_sessions = [], [], [], {}
    for interval, minutes in INTERVALS.items():
        for etf, idx in PAIRS.items():
            for sym, is_etf in ((etf, True), (idx, False)):
                path = os.path.join(data_dir, f"{sym}_{interval}.csv")
                if not os.path.exists(path):
                    data_log.append(f"{sym} {interval}: file missing, skipped")
                    continue
                log = []
                sessions = clean_sessions(load_csv(path), minutes, log)
                data_log += [f"{sym} {interval}: {m}" for m in log]
                if not is_etf:
                    index_sessions[(idx, interval)] = sessions
                skip = skip_days([s.day for s in sessions])
                for rule in rules_for(minutes, is_etf):
                    for filt in ("-", "F"):
                        trades, daily = backtest(sessions, rule, minutes, fractional=not is_etf,
                                                 skip=skip if filt == "F" else frozenset())
                        row = {"instrument": sym, "kind": "ETF" if is_etf else "index check",
                               "interval": interval, "rule": rule, "filter": filt,
                               "from": sessions[0].day if sessions else None,
                               "to": sessions[-1].day if sessions else None}
                        row.update(stats(trades, daily, annualise=(minutes == 60)))
                        results.append(row)
                        if minutes == 60 and rule != "B0":
                            # index sessions are loaded after the ETF; fill the move column later
                            regimes.append((sym, idx, rule, filt, daily, trades))
    regime_rows = []
    for sym, idx, rule, filt, daily, trades in regimes:
        for r in period_split(daily, trades, index_sessions.get((idx, "60m"), [])):
            regime_rows.append({"instrument": sym, "rule": rule, "filter": filt, **r})
    res = pd.DataFrame(results)
    reg = pd.DataFrame(regime_rows)
    os.makedirs(out_dir, exist_ok=True)
    res.to_csv(os.path.join(out_dir, "results.csv"), index=False)
    write_report(res, reg, data_log, os.path.join(out_dir, "report.md"))
    return res, reg, data_log


def _md(df: pd.DataFrame) -> str:
    cols = list(df.columns)
    lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for _, r in df.iterrows():
        lines.append("| " + " | ".join("" if (isinstance(v, float) and np.isnan(v)) else str(v)
                                       for v in r) + " |")
    return "\n".join(lines)


def write_report(res, reg, data_log, path):
    rt = round_trip_cost(5000.0)
    main_cols = ["instrument", "kind", "interval", "rule", "filter", "trades", "win_%", "net_Rs", "net_%",
                 "avg_%_trade", "profit_factor", "max_dd_%", "worst_day_%", "best_day_%", "costs_Rs",
                 "net_ex_best2_Rs"]
    parts = [
        "# Intraday (MIS) backtest: Nifty / Bank Nifty ETFs\n",
        "RESEARCH ONLY. Paper results on Yahoo candles; not advice and not a live strategy.\n",
        "## Setup\n",
        f"- Capital Rs {START_CAPITAL:,.0f} per instrument, 50% of current capital per trade, whole ETF units; "
        "index rows ('index check') use fractional units and the same % costs, only to check the signal idea.",
        "- Fill at the next bar's open; stops at the stop price or the gap open; stop assumed first if stop "
        "and target are in the same bar; gap through a target is filled at the target (no extra credit).",
        "- Hard flat 15:15 (5m/15m: open of the 15:15 bar; 60m: close of the 14:15 bar).",
        f"- Costs: Zerodha intraday charges + 0.02% slippage per side. Round trip at Rs 5,000: Rs {rt:.2f} "
        f"({100 * rt / 5000:.3f}%).",
        "- Daily loss stop 2% of start-of-day capital (a backstop; with 50% sizing it needs a ~4% adverse move).",
        "- Filter F skips F&O expiry days and RBI decision days. In the 60-day window expiry dates are the "
        "Market Strategist's list. **For the 2-year 60m data, expiries before 23 Oct 2026 are an "
        "APPROXIMATION: every Tuesday from 1 Sep 2025, every Thursday before (previous trading day if a "
        "holiday).** RBI days: 2025-02-07, 04-09, 06-06, 08-06, 10-01, 12-05 (approx) and 2026-12-04/05; "
        "other 2026 RBI dates were not confirmed and are not skipped.",
        "- R3 (VWAP) runs on the ETF only (the index has no volume) and only on 5m/15m.",
        "- R4 is skipped when the gap has already closed by the entry bar's open (nothing to fade).\n",
    ]
    for interval in INTERVALS:
        sub = res[res["interval"] == interval]
        if not len(sub):
            continue
        cols = main_cols + (["annual_%"] if interval == "60m" else [])
        parts.append(f"## {interval} data ({sub['from'].min()} to {sub['to'].max()}, "
                     f"{int(sub['sessions'].max())} sessions)\n")
        parts.append(_md(sub[cols]) + "\n")
    if len(reg):
        parts.append("## 60m results by regime period\n")
        parts.append("net_% is relative to capital at the start of the period. index_move_% is the index's own "
                     "move (first open to last close) in that period. Month labels 'selloff'/'rally' are the "
                     "Market Strategist's; check them against index_move_%.\n")
        parts.append(_md(reg) + "\n")
    parts.append("## Data notes\n")
    parts += [f"- {m}" for m in data_log]
    parts.append("\nOther data quirks: Yahoo reports volume 0 for the index, and often for the ETFs' 09:15 "
                 "bar (so the ETF VWAP usually starts from the 09:20 bar on those days).\n")
    with open(path, "w") as f:
        f.write("\n".join(parts))


def main(argv=None):
    here = os.path.dirname(os.path.abspath(__file__))
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--data", default=os.path.join(here, "intraday", "data"))
    p.add_argument("--out", default=os.path.join(here, "intraday"))
    a = p.parse_args(argv)
    res, reg, log = run(a.data, a.out)
    pd.set_option("display.width", 250, "display.max_columns", 30, "display.max_rows", 500)
    cols = ["instrument", "interval", "rule", "filter", "trades", "win_%", "net_%", "avg_%_trade",
            "profit_factor", "max_dd_%", "net_ex_best2_Rs", "annual_%"]
    print(res[[c for c in cols if c in res.columns]].to_string(index=False))
    print(f"\nRound trip cost at Rs 5,000: Rs {round_trip_cost(5000):.2f}. "
          f"Report: {os.path.join(a.out, 'report.md')}")


if __name__ == "__main__":
    main()
