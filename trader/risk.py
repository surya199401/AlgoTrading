"""Risk limits checked before every order, in backtest, paper and (future) live mode."""
from dataclasses import dataclass, field


@dataclass
class RiskLimits:
    max_daily_loss_pct: float = 0.02     # stop trading for the day after losing 2% of start-of-day equity
    max_position_pct: float = 0.50       # never put more than 50% of equity in one position
    max_drawdown_pct: float = 0.10       # kill switch: stop everything after a 10% fall from peak
    max_orders_per_day: int = 20


@dataclass
class RiskManager:
    limits: RiskLimits
    day: object = None
    day_start_equity: float = 0.0
    peak_equity: float = 0.0
    orders_today: int = 0
    killed: bool = False
    log: list = field(default_factory=list)

    def on_bar(self, day, equity: float) -> None:
        if day != self.day:
            self.day, self.day_start_equity, self.orders_today = day, equity, 0
        self.peak_equity = max(self.peak_equity, equity)
        if self.peak_equity and equity < self.peak_equity * (1 - self.limits.max_drawdown_pct):
            if not self.killed:
                self.log.append(f"{day}: KILL SWITCH, drawdown beyond {self.limits.max_drawdown_pct:.0%}")
            self.killed = True

    def daily_loss_hit(self, equity: float) -> bool:
        return equity < self.day_start_equity * (1 - self.limits.max_daily_loss_pct)

    def can_open(self, equity: float) -> bool:
        if self.killed:
            return False
        if self.daily_loss_hit(equity):
            return False
        return self.orders_today < self.limits.max_orders_per_day

    def max_position_value(self, equity: float) -> float:
        return equity * self.limits.max_position_pct

    def record_order(self) -> None:
        self.orders_today += 1
