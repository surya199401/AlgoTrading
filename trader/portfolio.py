"""One portfolio model shared by backtest and paper trading, so both follow identical rules."""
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

    def equity(self, price: float) -> float:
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
        self.qty, self.entry_price = qty, fill
        self.risk.record_order()
        self.trades.append(dict(time=time, side="BUY", qty=qty, price=fill, fee=fee, pnl=0.0, reason=reason))

    def _sell(self, time, price: float, reason: str) -> None:
        fill = price * (1 - self.slippage)
        value = self.qty * fill
        fee = self.costs.sell(value)
        buy_fee = self.trades[-1]["fee"] if self.trades else 0.0
        pnl = value - fee - self.qty * self.entry_price - buy_fee
        self.cash += value - fee
        self.trades.append(dict(time=time, side="SELL", qty=self.qty, price=fill, fee=fee, pnl=pnl, reason=reason))
        self.risk.record_order()
        self.qty = 0.0

    def step(self, time, open_price: float, target: float) -> None:
        """Called at a bar's open with the target decided from the previous closed bar.
        target is a fraction of the maximum position (1 = full, 0.5 = half, 0 = flat).
        Size is set only when opening; an open position is never resized."""
        eq = self.equity(open_price)
        self.risk.on_bar(time.date(), eq)
        if self.qty > 0 and (self.risk.killed or self.risk.daily_loss_hit(eq)):
            self._sell(time, open_price, "risk_limit")
        elif self.qty > 0 and target == 0:
            self._sell(time, open_price, "signal")
        elif self.qty == 0 and target > 0 and self.risk.can_open(eq):
            self._buy(time, open_price, "signal", min(float(target), 1.0))
