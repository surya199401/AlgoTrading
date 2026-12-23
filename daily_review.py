"""Head Trader's daily fact sheet: what each paper bot holds, what its tested rule says now, how far
price is from an entry or exit, what is blocking a trade, and whether the bots actually ran.

  git fetch origin && python daily_review.py

Read-only: it never trades and never changes saved state. Bot state is read from the paper-state and
paper-state-nse branches. BTC candles come from Binance. Yahoo is not reachable from the Claude sandbox, so
Nifty / Bank Nifty use the committed history in research/nse/data plus the closes the bot logged since then.
"""
import json
import re
import subprocess
from datetime import datetime, timedelta, timezone
import pandas as pd
from trader import data
from trader.risk import RiskLimits
from trader.strategy import STRATEGIES

LIMITS = RiskLimits.new_design()
BTC_ACCOUNTS = [("BTC buy-only", "trend", "spot"), ("BTC two-way", "trend_ls_fg", "futures"),
                ("BTC bear-mode", "bear_ls_fg", "futures")]
NSE_ACCOUNTS = [("Nifty", "^NSEI"), ("Bank Nifty", "^NSEBANK")]


def git(*args) -> str:
    return subprocess.run(["git", *args], check=True, capture_output=True, text=True).stdout


def branch_file(branch: str, name: str) -> str:
    return git("show", f"origin/{branch}:{name}")


def candles_to_cross(bars: pd.DataFrame, move: float, fast: int = 50, slow: int = 200, limit: int = 500):
    """If price jumped by `move` (e.g. +0.10) and stayed there, how many candles until EMA(fast) and
    EMA(slow) swap sides. None = not within `limit` candles."""
    c = bars["close"]
    f, s = (c.ewm(span=n, adjust=False).mean().iloc[-1] for n in (fast, slow))
    above, price = f > s, c.iloc[-1] * (1 + move)
    for n in range(1, limit + 1):
        f += 2 / (fast + 1) * (price - f)
        s += 2 / (slow + 1) * (price - s)
        if (f > s) != above:
            return n
    return None


def blockers(state: dict, price: float) -> list:
    """Risk rules that stop this account from opening a trade right now."""
    out = []
    if state.get("permanently_stopped"):
        out.append("kill switch: permanent stop")
    elif state.get("killed"):
        out.append(f"kill switch: paused until {state.get('paused_until')}, needs human approval")
    start = state.get("day_start_equity") or 0
    if start and equity(state, price) < start * (1 - LIMITS.max_daily_loss_pct):
        out.append("daily loss limit hit")
    if state.get("orders_today", 0) >= LIMITS.max_orders_per_day:
        out.append("daily order cap reached")
    if state.get("short_blocked"):
        out.append("new shorts blocked after a hard stop")
    return out


def equity(state: dict, price: float) -> float:
    if state.get("market") == "futures":
        return state["cash"] + state["margin"] + state["qty"] * (price - state["entry_price"])
    return state["cash"] + state["qty"] * price


def verdict(qty: float, target: float, blocked: list, short_ok: bool = True) -> str:
    """What the tested rule asks for, given what the account holds."""
    held, want = (qty > 0) - (qty < 0), (target > 0) - (target < 0)
    if held and any("kill switch" in b or "daily loss" in b for b in blocked):
        return "EXIT (risk limit)"
    if held and want == held:
        return "HOLD"
    if held:
        return "EXIT"
    if not want:
        return "WAIT (no entry signal)"
    side = "LONG" if want > 0 else "SHORT"
    if want < 0 and not short_ok:
        return "WAIT (short signal, blocked by Fear & Greed guard)"
    entry_blocks = [b for b in blocked if want < 0 or "shorts" not in b]
    return f"WAIT ({side} signal, blocked)" if entry_blocks else f"ENTER {side}"


def nse_bars(symbol: str, log: str) -> pd.DataFrame:
    """Committed daily history plus the closes this account logged after it ends."""
    bars = data.load_csv(f"research/nse/data/{symbol.lstrip('^')}_1d.csv")[["close"]]
    extra = {}
    for line in log.splitlines():
        m = re.search(r"bar (\S+ \S+) close=([\d.]+)", line)
        if m:
            extra.setdefault(pd.Timestamp(m.group(1)), []).append(float(m.group(2)))
    first_logged, last = bars.index[-1], bars["close"].iloc[-1]
    for t in sorted(extra):          # both accounts share one log: keep the close nearest this index's level
        if t >= first_logged:      # the last committed row can be a half-finished day, so the log wins
            last = min(extra[t], key=lambda p: abs(p / last - 1))
            bars.loc[t, "close"] = last
    return bars


def show(name, state, price, target, bars, short_ok=True):
    blocked = blockers(state, price)
    eq = equity(state, price)
    c = bars["close"]
    f, s = (c.ewm(span=n, adjust=False).mean().iloc[-1] for n in (50, 200))
    crosses = []
    for size in (0.10, 0.20):
        move = -size if f > s else size
        n = candles_to_cross(bars, move)
        crosses.append(f"{move:+.0%}: {f'{n} candles' if n else 'never at that price'}")
    print(f"\n## {name}: {verdict(state['qty'], target, blocked, short_ok)}")
    print(f"  price {price:,.2f} | EMA50 {f:,.2f} | EMA200 {s:,.2f} | gap {f / s - 1:+.2%}")
    print(f"  rule target {target:+g} | holding {state['qty']:g} from {state['entry_price']:,.2f} | "
          f"equity {eq:,.2f} | peak {state['peak_equity']:,.2f}")
    print(f"  if price moved and stayed there, the averages would cross after: {'; '.join(crosses)}")
    if state["qty"] < 0:
        print(f"  short hard stop: {state['entry_price'] * 1.08:,.2f}")
    print(f"  risk blocks: {'; '.join(blocked) or 'none'}")
    print(f"  last candle handled: {state['last_bar']} | last candle available here: {bars.index[-1]}")


def btc_health(now):
    times = sorted(datetime.fromisoformat(t) for t in
                   git("log", "origin/paper-state", "--since=36 hours ago", "--format=%cI").split())
    print("\n## Did the BTC bots run?")
    if not times:
        print("  NO saved check in the last 36 hours")
        return
    print(f"  last saved check {times[-1]:%Y-%m-%d %H:%M}Z, {(now - times[-1]).total_seconds() / 60:.0f} min ago")
    gaps = [(a, b) for a, b in zip(times, times[1:]) if b - a > timedelta(minutes=45)]
    for a, b in gaps:
        print(f"  gap {a:%d %b %H:%M}Z to {b:%d %b %H:%M}Z ({(b - a).total_seconds() / 3600:.1f} h)")
    log = branch_file("paper-state", "run_log.txt").splitlines()
    cut = f"{now - timedelta(hours=24):%Y-%m-%d %H:%M}"
    bad = [x for x in log if x[:16] >= cut and x[:2] == "20" and ("DATA PROBLEM" in x or "RISK" in x)]
    print(f"  data or risk events in 24 h: {len(bad)}")
    for x in bad[-5:]:
        print("   ", x)


def main():
    now = datetime.now(timezone.utc)
    print(f"# Fact sheet {now:%Y-%m-%d %H:%M}Z")
    fg = data.fetch_fear_greed()
    if len(fg):
        print("Fear & Greed:", ", ".join(f"{t:%d %b} {v:.0f}" for t, v in fg.items()))
    for name, key, market in BTC_ACCOUNTS:
        try:
            strat = STRATEGIES[key]()
            if hasattr(strat, "fear_greed_loader"):
                strat.fear_greed_loader = lambda: fg
            bars = data.latest_binance("BTCUSDT", "4h", limit=strat.lookback)
            target = float(strat.signals(bars).iloc[-1])
            suffix = "_futures" if market == "futures" else ""
            state = json.loads(branch_file("paper-state", f"BTCUSDT_{strat.name}{suffix}.json"))
            ok = getattr(strat, "last_short_ok", None)
            show(name, state, bars["close"].iloc[-1], target, bars, ok is None or bool(ok.iloc[-1]))
            if getattr(strat, "last_regime", None) is not None:
                print(f"  weekly bear regime: {'yes' if strat.last_regime.iloc[-1] else 'no'}")
        except Exception as e:                   # noqa: BLE001 - one broken account must not hide the others
            print(f"\n## {name}: UNKNOWN, could not check ({e!r})")
    btc_health(now)
    for name, symbol in NSE_ACCOUNTS:
        try:
            strat = STRATEGIES["trend"]()
            bars = nse_bars(symbol, branch_file("paper-state-nse", "run_log.txt"))
            state = json.loads(branch_file("paper-state-nse", f"{symbol}_{strat.name}.json"))
            show(name, state, bars["close"].iloc[-1], float(strat.signals(bars).iloc[-1]), bars)
            missing = [f"{d:%d %b}" for d in pd.bdate_range(bars.index[-15].date(), now.date(), tz="UTC") if d not in bars.index]
            print(f"  weekdays without a candle (holiday, not closed yet, or missed): {', '.join(missing) or 'none'}")
        except Exception as e:                   # noqa: BLE001
            print(f"\n## {name}: UNKNOWN, could not check ({e!r})")
    print("\nLast NSE run saved:", git("log", "origin/paper-state-nse", "-1", "--format=%cI").strip())


if __name__ == "__main__":
    main()
