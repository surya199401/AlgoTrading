"""Strategies turn a price history into a target: 1 = be long, 0 = be flat.
They only see bars up to and including the current one, and the engine fills
at the NEXT bar's open, so there is no look-ahead."""
import pandas as pd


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


STRATEGIES = {"ema": EmaCross, "rsi": RsiReversion, "hold": BuyAndHold}
