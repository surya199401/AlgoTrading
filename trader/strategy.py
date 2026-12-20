"""Strategies turn a price history into a target: 1 = be long, 0 = be flat, -1 = be short
(the scenario strategy also uses 0.5 = half of the maximum position). Targets are in [-1, 1];
in spot mode the engine treats a negative target as 0, because spot cannot short.
They only see bars up to and including the current one, and the engine fills
at the NEXT bar's open, so there is no look-ahead."""
import pandas as pd
from . import regime


class Strategy:
    name = "base"

    def signals(self, bars: pd.DataFrame) -> pd.Series:
        raise NotImplementedError


class EmaCross(Strategy):
    """Trend following: long when the fast EMA is above the slow EMA."""
    def __init__(self, fast: int = 20, slow: int = 50):
        self.fast, self.slow, self.name = fast, slow, f"ema_cross_{fast}_{slow}"

    def signals(self, bars):
        c = bars["close"]
        fast = c.ewm(span=self.fast, adjust=False).mean()
        slow = c.ewm(span=self.slow, adjust=False).mean()
        sig = (fast > slow).astype(int)
        sig.iloc[: self.slow] = 0
        return sig


class RsiReversion(Strategy):
    """Mean reversion: buy when RSI is oversold, exit when it recovers."""
    def __init__(self, period: int = 14, buy_below: float = 30, sell_above: float = 55):
        self.period, self.buy_below, self.sell_above = period, buy_below, sell_above
        self.name = f"rsi_{period}_{buy_below:g}_{sell_above:g}"

    def signals(self, bars):
        delta = bars["close"].diff()
        gain = delta.clip(lower=0).ewm(alpha=1 / self.period, adjust=False).mean()
        loss = (-delta.clip(upper=0)).ewm(alpha=1 / self.period, adjust=False).mean()
        rsi = 100 - 100 / (1 + gain / loss.replace(0, 1e-12))
        state, out = 0, []
        for v in rsi:
            if state == 0 and v < self.buy_below:
                state = 1
            elif state == 1 and v > self.sell_above:
                state = 0
            out.append(state)
        return pd.Series(out, index=bars.index)


class BuyAndHold(Strategy):
    name = "buy_and_hold"

    def signals(self, bars):
        return pd.Series(1, index=bars.index)


class Scenario(Strategy):
    """Scenario detector + playbook (Trading Expert spec, BTCUSDT 15m, long-only).
    Detects the market scenario each bar (see trader/regime.py) and applies its rule.
    Target is a fraction of the maximum position: 0, 0.5 or 1.0, set only at entry.
      uptrend          enter 1.0 when EMA20 > EMA50; hold while EMA20 > EMA50
      sideways         RSI14 reversion: enter 1.0 below 30, exit above 55
      downtrend        flat
      high_volatility  enter 0.5 when EMA20 > EMA50 > EMA200; hold while EMA20 > EMA50
      shock            no entries; exit if the shock move was down, else hold
      warmup           flat (first 672 bars)
    After signals(bars), self.last_labels holds the per-bar scenario label."""
    name = "scenario"
    lookback = 999            # paper mode: candles to request (Binance max per call is 1000)

    def __init__(self):
        self.last_labels = None

    def labels(self, bars):
        return regime.detect(bars)["label"]

    def signals(self, bars):
        ind = regime.indicators(bars)
        det = regime.detect(bars, ind)
        fast_up = (ind["ema20"] > ind["ema50"]).to_numpy()
        stack_up = fast_up & (ind["ema50"] > ind["ema200"]).to_numpy()
        r = ind["rsi"].to_numpy()
        pos, out = 0.0, []
        for i, (lab, sdown) in enumerate(zip(det["label"], det["shock_down"])):
            if lab in (regime.WARMUP, regime.DOWN):
                pos = 0.0
            elif lab == regime.SHOCK:
                if sdown:
                    pos = 0.0           # up shock: hold what we have, add nothing
            elif lab == regime.UP:
                pos = (pos or 1.0) if fast_up[i] else 0.0
            elif lab == regime.HIGHVOL:
                if pos > 0:
                    pos = pos if fast_up[i] else 0.0
                elif stack_up[i]:
                    pos = 0.5
            else:                       # sideways: RSI state = in position or not
                if pos == 0 and r[i] < 30:
                    pos = 1.0
                elif pos > 0 and r[i] > 55:
                    pos = 0.0
            out.append(pos)
        self.last_labels = det["label"]
        return pd.Series(out, index=bars.index, dtype=float)


class Trend(EmaCross):
    """Slow trend filter for 4-hour candles: long while EMA50 is above EMA200 (the classic
    "golden cross", Murphy 1999). Trades rarely, so costs stay small."""
    lookback = 999            # paper mode: enough candles for EMA200 to settle

    def __init__(self, fast: int = 50, slow: int = 200):
        super().__init__(fast, slow)


class TrendLongShort(Strategy):
    """Two-way trend rule for 4-hour candles with a neutral zone (Trading Expert spec):
      long  (+1) while EMA50 > EMA200                       (same as `trend`, Murphy 1999)
      short (-1) while EMA50 < EMA200 AND close < EMA200    (close filter is our own addition)
      flat  (0)  otherwise, and for the first 200 candles.
    Shorts need --market futures; in spot mode the -1 is treated as flat, so this equals `trend`."""
    lookback = 999            # paper mode: enough candles for EMA200 to settle

    def __init__(self, fast: int = 50, slow: int = 200):
        self.fast, self.slow, self.name = fast, slow, f"trend_ls_{fast}_{slow}"

    def signals(self, bars):
        c = bars["close"]
        fast = c.ewm(span=self.fast, adjust=False).mean()
        slow = c.ewm(span=self.slow, adjust=False).mean()
        sig = (fast > slow).astype(int) - ((fast < slow) & (c < slow)).astype(int)
        sig.iloc[: self.slow] = 0
        return sig


class TrendLongShortFG(TrendLongShort):
    """`trend_ls` plus the G2 Fear & Greed guard (Market Strategist, Dec 2026): no NEW short when the
    PRIOR UTC day's Crypto Fear & Greed value (alternative.me) is 20 or lower. An open short is kept.
    The decision for a bar is taken at its close; "prior day" is the UTC day before the close's day,
    whose value is published at the start of that day, so there is no look-ahead.
    If the value is missing (not fetched, fetch failed, no CSV row), new shorts are blocked (fail safe).
    Signals are the same as `trend_ls`; after signals(bars), self.last_short_ok holds a per-bar
    True/False "a new short may be opened", which the engine passes to the portfolio.
    Set self.fear_greed (Series indexed by UTC day, see data.load_fear_greed) for backtests, or
    self.fear_greed_loader (called on every signals(), e.g. data.fetch_fear_greed) for paper mode."""
    fear_greed_max_block = 20

    def __init__(self, fast: int = 50, slow: int = 200, fear_greed=None, fear_greed_loader=None):
        super().__init__(fast, slow)
        self.name = f"trend_ls_fg_{fast}_{slow}"
        self.fear_greed, self.fear_greed_loader = fear_greed, fear_greed_loader
        self.last_short_ok = None

    def short_ok(self, bars):
        fg = self.fear_greed_loader() if self.fear_greed_loader is not None else self.fear_greed
        idx = bars.index
        step = pd.Series(idx, index=idx).diff().median() if len(idx) > 1 else pd.Timedelta(0)
        step = pd.Timedelta(0) if pd.isna(step) else step
        prior_day = (idx + step).normalize() - pd.Timedelta(days=1)
        if fg is None or len(fg) == 0:
            return pd.Series(False, index=idx)
        vals = fg.reindex(prior_day).to_numpy()
        return pd.Series(pd.notna(vals) & (vals > self.fear_greed_max_block), index=idx)

    def signals(self, bars):
        self.last_short_ok = self.short_ok(bars)
        return super().signals(bars)


def weekly_bear_regime(bars: pd.DataFrame, weeks: int = 50) -> pd.Series:
    """Bear regime R2 (Trading Expert, Dec 2026; ported from the Scenario Tester's lib5.py) per bar,
    decided at the bar's close using only weeks that closed before it:
      the last COMPLETED weekly close (Monday 00:00 UTC to Sunday close, built from the bars' daily closes)
      is below its `weeks`-week SMA, and that SMA is falling (below its value one week earlier).
    Not enough history for the SMA -> False (no shorts)."""
    idx = bars.index
    step = pd.Series(idx, index=idx).diff().median() if len(idx) > 1 else pd.Timedelta(0)
    step = pd.Timedelta(0) if pd.isna(step) else step
    tc = idx + step                                                           # bar close time
    d = bars["close"].resample("1D", label="left", closed="left").last().dropna()
    wk = d.groupby(d.index - pd.to_timedelta(d.index.weekday, unit="D")).last()   # index = week's Monday
    sma = wk.rolling(weeks).mean()
    bear = (wk < sma) & (sma < sma.shift(1))
    mon = tc.floor("D") - pd.to_timedelta(tc.weekday, unit="D")
    key = mon - pd.Timedelta(days=7)                                          # last completed week
    v = bear.astype(float).reindex(key).fillna(0).to_numpy() > 0
    return pd.Series(v, index=idx)


class BearLongShortFG(TrendLongShortFG):
    """Bear-market mode (Trading Expert design BM2+G2, tested by the Scenario Tester, Dec 2026):
      long  (+1) while EMA50 > EMA200 (same as `trend`)
      short (-1) only in the weekly bear regime (see weekly_bear_regime) AND the `trend_ls` short rule
                 (EMA50 < EMA200 and close < EMA200); when the regime ends the target goes flat
      flat  (0)  otherwise
    plus the G2 Fear & Greed guard of `trend_ls_fg` (no NEW short when the prior UTC day's value is <= 20
    or missing). The 8% short hard stop is in the portfolio, unchanged. Needs >= 51 completed weeks of
    4h candles for the 50-week SMA, so paper mode requests 2400 candles (~57 weeks, several Binance pages)."""
    lookback = 2400

    def __init__(self, fast: int = 50, slow: int = 200, weeks: int = 50, fear_greed=None, fear_greed_loader=None):
        super().__init__(fast, slow, fear_greed, fear_greed_loader)
        self.weeks, self.name = weeks, f"bear_ls_fg_{fast}_{slow}"
        self.last_regime = None

    def signals(self, bars):
        ls = super().signals(bars)                       # trend_ls targets; sets self.last_short_ok
        self.last_regime = weekly_bear_regime(bars, self.weeks)
        return ls.where((ls >= 0) | self.last_regime, 0)


STRATEGIES = {"ema": EmaCross, "trend": Trend, "trend_ls": TrendLongShort, "trend_ls_fg": TrendLongShortFG, "bear_ls_fg": BearLongShortFG, "rsi": RsiReversion, "hold": BuyAndHold, "scenario": Scenario}
