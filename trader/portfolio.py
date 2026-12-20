"""One portfolio model shared by backtest and paper trading, so both follow identical rules.

market="spot" (default): long-only; a negative target is treated as 0 (flat).
market="futures": USDT-margined perpetual, isolated margin, signed qty (negative = short).
  open:  cash -= margin + fee, margin = |qty| x fill / leverage
  close: cash += margin + qty x (fill - entry) - fee
  equity = cash + margin + qty x (price - entry)
  funding is debited/credited on funding bars (see FuturesCosts).
Nothing here sends real orders."""
import math
from dataclasses import dataclass, field


@dataclass
class Portfolio:
    cash: float
    costs: object
    risk: object
    slippage: float = 0.0005          # 0.05% worse price on every fill
    fractional: bool = True           # crypto allows fractions; Indian equities need whole shares
    qty: float = 0.0
    entry_price: float = 0.0
    trades: list = field(default_factory=list)
    market: str = "spot"              # "spot" or "futures"
    leverage: float = 1.0             # futures only; the approved spec uses 1x
    short_stop_pct: float = 0.08      # futures only: hard stop when a short is down > 8% of entry
    margin: float = 0.0               # futures only: margin locked in the open position
    entry_fee: float = 0.0            # fee paid when the open position was entered (not yet trimmed away)
    position_funding: float = 0.0     # futures only: funding paid (+) / received (-) by the open position
    funding_total: float = 0.0        # futures only: funding over the whole run
    short_blocked: bool = False       # futures only: after a hard stop, no new short until the signal leaves short

    def __post_init__(self):
        # Above 1x, liquidation can happen inside the risk limits and is only logged here.
        # Needs a fresh Risk Manager review before it is allowed.
        if self.leverage != 1.0:
            raise ValueError("only 1x leverage is allowed (risk review required for more)")

    def equity(self, price: float) -> float:
        if self.market == "futures":
            return self.cash + self.margin + self.qty * (price - self.entry_price)
        return self.cash + self.qty * price

    def _buy(self, time, price: float, reason: str, fraction: float = 1.0) -> None:
        fill = price * (1 + self.slippage)
        budget = min(self.risk.max_position_value(self.equity(price)) * fraction, self.cash)
        per_unit = fill + self.costs.buy(fill)
        qty = budget / per_unit if self.fractional else int(budget // per_unit)
        if qty <= 0:
            return
        value = qty * fill
        fee = self.costs.buy(value)
        self.cash -= value + fee
        self.qty, self.entry_price, self.entry_fee = qty, fill, fee
        self.risk.record_order()
        self.trades.append(dict(time=time, side="BUY", qty=qty, price=fill, fee=fee, pnl=0.0, reason=reason))

    def _sell(self, time, price: float, reason: str) -> None:
        fill = price * (1 - self.slippage)
        value = self.qty * fill
        fee = self.costs.sell(value)
        buy_fee = self.entry_fee
        pnl = value - fee - self.qty * self.entry_price - buy_fee
        self.cash += value - fee
        self.trades.append(dict(time=time, side="SELL", qty=self.qty, price=fill, fee=fee, pnl=pnl, reason=reason))
        self.risk.record_order()
        self.qty, self.entry_fee = 0.0, 0.0

    def _trim_spot(self, time, price: float, keep_value: float) -> None:
        """Sell part of a long so that what is left is worth keep_value (reason "trim")."""
        sell_qty = self.qty - keep_value / price
        fill = price * (1 - self.slippage)
        value = sell_qty * fill
        fee = self.costs.sell(value)
        part_fee = self.entry_fee * sell_qty / self.qty
        pnl = value - fee - sell_qty * self.entry_price - part_fee
        self.cash += value - fee
        self.qty -= sell_qty
        self.entry_fee -= part_fee
        self.risk.record_order()
        self.trades.append(dict(time=time, side="SELL", qty=sell_qty, price=fill, fee=fee, pnl=pnl, reason="trim"))

    def step(self, time, open_price: float, target: float, last_close: float = None,
             allow_new_short: bool = True) -> None:
        """Called at a bar's open with the target decided from the previous closed bar.
        target is a fraction of the maximum position (1 = full, 0.5 = half, 0 = flat,
        -1 = full short in futures mode). Size is set only when opening; an open position is never
        increased, only trimmed when the risk limits ask for it (trim_above_pct).
        last_close is the previous bar's close (futures hard stop); paper mode passes none and the
        price it fills at is itself the last close.
        allow_new_short=False blocks opening a new short (futures; e.g. the Fear & Greed guard);
        an open short is kept."""
        if self.market == "futures":
            return self._step_futures(time, open_price, float(target), last_close, allow_new_short)
        target = max(float(target), 0.0)          # spot cannot short: a negative target means flat
        eq = self.equity(open_price)
        self.risk.on_bar(time.date(), eq, 1 if target > 0 else 0)
        if self.qty > 0 and (self.risk.killed or self.risk.daily_loss_hit(eq)):
            self._sell(time, open_price, "risk_limit")
        elif self.qty > 0 and target == 0:
            self._sell(time, open_price, "signal")
        elif self.qty == 0 and target > 0 and self.risk.can_open(eq):
            self._buy(time, open_price, "signal", min(float(target), 1.0))
        elif self.qty > 0:
            keep = self.risk.trim_value(eq)
            if keep is not None and self.qty * open_price > keep:
                self._trim_spot(time, open_price, keep)

    # ---------------- futures mode ----------------
    def _trade(self, time, side, qty, fill, fee, pnl, reason, funding=0.0, liq_price=math.nan,
               stop_gap_pct=math.nan):
        self.trades.append(dict(time=time, side=side, qty=qty, price=fill, fee=fee, pnl=pnl, reason=reason,
                                funding=funding, liq_price=liq_price, stop_gap_pct=stop_gap_pct))

    def _open(self, time, price: float, direction: int, reason: str, fraction: float) -> None:
        fill = price * (1 + self.slippage * direction)       # buy higher, sell short lower
        fee_unit = self.costs.buy(fill)
        notional_cap = self.risk.max_position_value(self.equity(price)) * fraction   # notional <= 50% equity
        qty = min(notional_cap / (fill + fee_unit), self.cash / (fill / self.leverage + fee_unit))
        if not self.fractional:
            qty = math.floor(qty)
        if qty <= 0:
            return
        margin = qty * fill / self.leverage
        fee = self.costs.buy(qty * fill)
        self.cash -= margin + fee
        self.qty, self.entry_price, self.margin = direction * qty, fill, margin
        self.entry_fee, self.position_funding = fee, 0.0
        liq = fill * (1 - direction / self.leverage)          # isolated margin, ignoring maintenance margin
        self.risk.record_order()
        self._trade(time, "BUY" if direction > 0 else "SHORT", qty, fill, fee, 0.0, reason, liq_price=liq)

    def _close(self, time, price: float, reason: str, stop_price: float = None) -> None:
        direction = 1 if self.qty > 0 else -1
        fill = price * (1 - self.slippage * direction)       # sell lower, cover higher
        fee = self.costs.sell(abs(self.qty) * fill)
        gross = self.qty * (fill - self.entry_price)
        self.cash += self.margin + gross - fee
        pnl = gross - fee - self.entry_fee - self.position_funding
        gap = (fill / stop_price - 1) if stop_price else math.nan   # how far the fill was beyond the stop
        self.risk.record_order()
        self._trade(time, "SELL" if direction > 0 else "COVER", abs(self.qty), fill, fee, pnl, reason,
                    funding=self.position_funding, stop_gap_pct=gap)
        self.qty, self.margin, self.entry_fee, self.position_funding = 0.0, 0.0, 0.0, 0.0

    def _trim_futures(self, time, price: float, keep_value: float) -> None:
        """Close part of a position so that its notional is keep_value (reason "trim")."""
        direction = 1 if self.qty > 0 else -1
        part_qty = abs(self.qty) - keep_value / price
        frac = part_qty / abs(self.qty)
        fill = price * (1 - self.slippage * direction)
        fee = self.costs.sell(part_qty * fill)
        gross = direction * part_qty * (fill - self.entry_price)
        part_margin, part_fee, part_funding = self.margin * frac, self.entry_fee * frac, self.position_funding * frac
        self.cash += part_margin + gross - fee
        pnl = gross - fee - part_fee - part_funding
        self.qty -= direction * part_qty
        self.margin -= part_margin
        self.entry_fee -= part_fee
        self.position_funding -= part_funding
        self.risk.record_order()
        self._trade(time, "SELL" if direction > 0 else "COVER", part_qty, fill, fee, pnl, "trim",
                    funding=part_funding)

    def _step_futures(self, time, open_price: float, target: float, last_close, allow_new_short=True) -> None:
        if self.qty != 0 and self.costs.is_funding_time(time):
            paid = self.costs.funding_cost(self.qty, open_price)
            self.cash -= paid
            self.position_funding += paid
            self.funding_total += paid
        eq = self.equity(open_price)
        want = (target > 0) - (target < 0)
        self.risk.on_bar(time.date(), eq, want)
        if want >= 0:
            self.short_blocked = False
        if self.qty != 0 and (self.risk.killed or self.risk.daily_loss_hit(eq)):
            self._close(time, open_price, "risk_limit")
            return
        mark = open_price if last_close is None else last_close
        stop = self.entry_price * (1 + self.short_stop_pct)
        if self.qty < 0 and mark > stop:
            self._close(time, open_price, "hard_stop", stop_price=stop)
            self.short_blocked = True
        elif self.qty != 0 and want != (1 if self.qty > 0 else -1):
            self._close(time, open_price, "signal")
        if self.qty == 0 and want != 0 and not (want < 0 and (self.short_blocked or not allow_new_short)) \
                and self.risk.can_open(self.equity(open_price)):
            self._open(time, open_price, want, "signal", min(abs(target), 1.0))
        elif self.qty != 0:
            keep = self.risk.trim_value(self.equity(open_price))
            if keep is not None and abs(self.qty) * open_price > keep:
                self._trim_futures(time, open_price, keep)
