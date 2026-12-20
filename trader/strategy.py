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


STRATEGIES = {"ema": EmaCross, "trend": Trend, "trend_ls": TrendLongShort, "rsi": RsiReversion, "hold": BuyAndHold, "scenario": Scenario}
