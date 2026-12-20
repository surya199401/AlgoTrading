"""Scenario detector: labels each closed bar as warmup, shock, high_volatility, uptrend,
downtrend or sideways, using OHLC up to and including that bar only (no look-ahead).

Spec: Trading Expert "scenario detector + playbook" (BTCUSDT 15m, long-only spot).
Indicator sources: Wilder, New Concepts in Technical Trading Systems (1978) for TR/ATR/ADX/RSI;
Murphy, Technical Analysis of the Financial Markets (1999) for EMAs. Shock and high-volatility
thresholds are the Expert's own round-number rules. Bar counts assume 15m candles
(96 bars = 1 day, 672 bars = 7 days)."""
import numpy as np
import pandas as pd

WARMUP, SHOCK, HIGHVOL = "warmup", "shock", "high_volatility"
UP, DOWN, SIDEWAYS = "uptrend", "downtrend", "sideways"
LABELS = [WARMUP, SHOCK, HIGHVOL, UP, DOWN, SIDEWAYS]

WARMUP_BARS = 672
CONFIRM_BARS = 4          # a new non-shock label must be the raw winner this many bars in a row
SHOCK_HOLD = 8            # shock lasts this many bars after the last triggering bar
SHOCK_TR_MULT = 3.0       # TR_t >= 3 x ATR96_{t-1}
SHOCK_RET4 = 0.03         # |1-hour return| >= 3%
HV_ON, HV_OFF = 1.5, 1.3  # ATR96 / ATR672 on at >= 1.5, off below 1.3
ADX_ON, ADX_OFF = 25.0, 20.0


def wilder(s: pd.Series, n: int) -> pd.Series:
    return s.ewm(alpha=1 / n, adjust=False).mean()


def true_range(bars: pd.DataFrame) -> pd.Series:
    pc = bars["close"].shift(1)
    tr = pd.concat([bars["high"] - bars["low"], (bars["high"] - pc).abs(), (bars["low"] - pc).abs()], axis=1)
    return tr.max(axis=1)        # first bar: high - low (NaNs skipped)


def adx(bars: pd.DataFrame, n: int = 14) -> pd.Series:
    up = bars["high"].diff()
    dn = -bars["low"].diff()
    pdm = pd.Series(np.where((up > dn) & (up > 0), up, 0.0), index=bars.index)
    mdm = pd.Series(np.where((dn > up) & (dn > 0), dn, 0.0), index=bars.index)
    atr = wilder(true_range(bars), n).replace(0, 1e-12)
    pdi, mdi = 100 * wilder(pdm, n) / atr, 100 * wilder(mdm, n) / atr
    dx = 100 * (pdi - mdi).abs() / (pdi + mdi).replace(0, 1e-12)
    return wilder(dx, n)


def rsi(close: pd.Series, n: int = 14) -> pd.Series:
    """Same formula as strategy.RsiReversion."""
    delta = close.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + gain / loss.replace(0, 1e-12))


def ema(s: pd.Series, n: int) -> pd.Series:
    return s.ewm(span=n, adjust=False).mean()


def _latch(on: np.ndarray, stay: np.ndarray) -> np.ndarray:
    """Flag that switches on when `on` is true and stays on while `stay` is true."""
    out, state = np.zeros(len(on), bool), False
    for i in range(len(on)):
        state = bool(on[i]) or (state and bool(stay[i]))
        out[i] = state
    return out


def confirm(raw: list, n: int = CONFIRM_BARS) -> list:
    """Hysteresis: the active label only changes after a new label has been the raw
    winner for n consecutive bars. The first bar's raw label is taken as-is."""
    out, active, cand, count = [], None, None, 0
    for r in raw:
        if active is None or r == active:
            active, cand, count = r, None, 0
        elif r == cand:
            count += 1
        else:
            cand, count = r, 1
        if cand is not None and count >= n:
            active, cand, count = cand, None, 0
        out.append(active)
    return out


def indicators(bars: pd.DataFrame) -> pd.DataFrame:
    c = bars["close"]
    tr = true_range(bars)
    return pd.DataFrame({
        "tr": tr, "atr96": wilder(tr, 96), "atr672": wilder(tr, 672), "adx": adx(bars, 14),
        "ema20": ema(c, 20), "ema50": ema(c, 50), "ema200": ema(c, 200), "rsi": rsi(c, 14),
        "ret4": c / c.shift(4) - 1,
    }, index=bars.index)


def detect(bars: pd.DataFrame, ind: pd.DataFrame = None) -> pd.DataFrame:
    """Per-bar columns: label (active scenario) and shock_down (True if the latest shock
    trigger still in force was a down move)."""
    ind = indicators(bars) if ind is None else ind
    c, o = bars["close"], bars["open"]

    trig = ((ind["tr"] >= SHOCK_TR_MULT * ind["atr96"].shift(1)) | (ind["ret4"].abs() >= SHOCK_RET4)).to_numpy()
    trig_down = ((ind["ret4"] < 0) | (c < o)).to_numpy()

    ratio = (ind["atr96"] / ind["atr672"].replace(0, 1e-12)).to_numpy()
    hv = _latch(ratio >= HV_ON, ratio >= HV_OFF)
    up_dir = ((ind["ema50"] > ind["ema200"]) & (c > ind["ema200"])).to_numpy()
    dn_dir = ((ind["ema50"] < ind["ema200"]) & (c < ind["ema200"])).to_numpy()
    a = ind["adx"].to_numpy()
    up = _latch(up_dir & (a >= ADX_ON), up_dir & (a >= ADX_OFF))
    dn = _latch(dn_dir & (a >= ADX_ON), dn_dir & (a >= ADX_OFF))
    raw = np.where(hv, HIGHVOL, np.where(up, UP, np.where(dn, DOWN, SIDEWAYS))).tolist()
    base = confirm(raw)            # shock is an overlay on top of the confirmed label

    labels, shock_down, last_trig, last_down = [], [], -10**9, False
    for i in range(len(bars)):
        if trig[i]:
            last_trig, last_down = i, bool(trig_down[i])
        in_shock = i - last_trig <= SHOCK_HOLD
        if i < WARMUP_BARS:
            labels.append(WARMUP)
        else:
            labels.append(SHOCK if in_shock else base[i])
        shock_down.append(in_shock and last_down)
    return pd.DataFrame({"label": labels, "shock_down": shock_down}, index=bars.index)
