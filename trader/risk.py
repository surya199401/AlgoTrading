"""Risk limits checked before every order, in backtest, paper and (future) live mode.

Kill switch, two designs:
  old (default RiskLimits()): a 10% fall from peak closes everything and stops trading for good.
  new (RiskLimits.new_design(), used by the cloud paper bots since Dec 2026): 25% position cap,
    trim back to 50% of equity, and a 10% fall from peak closes everything and PAUSES for 30 days.
    After the pause, trading resumes only when a human has approved this fire
    (review_approved_fires >= fires) AND the strategy has gone flat/neutral (target 0 or the
    opposite sign of the target it had at the fire) and then signals an entry. On resume the peak
    resets to current equity. The 2nd fire is permanent."""
from dataclasses import dataclass, field
from datetime import timedelta


@dataclass
class RiskLimits:
    max_daily_loss_pct: float = 0.02     # stop trading for the day after losing 2% of start-of-day equity
    max_position_pct: float = 0.50       # never put more than 50% of equity in one position
    max_drawdown_pct: float = 0.10       # kill switch: 10% fall from peak
    max_orders_per_day: int = 20
    pause_days: int = None               # None = kill switch is permanent (old design); else pause length
    max_fires: int = 1                   # the kill switch becomes permanent on this fire
    trim_above_pct: float = None         # None = never trim; else cut a position back to this share of equity

    @classmethod
    def new_design(cls, **kw):
        """Risk Manager option L2 at 25%, conservative version (decided Dec 2026)."""
        return cls(**{**dict(max_position_pct=0.25, trim_above_pct=0.50, pause_days=30, max_fires=2), **kw})


@dataclass
class RiskManager:
    limits: RiskLimits
    day: object = None
    day_start_equity: float = 0.0
    peak_equity: float = 0.0
    orders_today: int = 0
    killed: bool = False                 # True = no new positions and close what is open (paused or stopped)
    log: list = field(default_factory=list)
    fires: int = 0                       # how many times the kill switch has fired
    paused_until: object = None          # date the pause ends (new design)
    review_approved_fires: int = 0       # set by a human (run_paper.py --approve-resume)
    permanently_stopped: bool = False
    fire_direction: int = 0              # sign of the strategy target when the switch fired
    flat_seen: bool = False              # target went flat/opposite after the pause ended

    def on_bar(self, day, equity: float, want: int = None) -> None:
        """want = sign of the strategy's current target (-1/0/1); needed for the resume rule."""
        if day != self.day:
            self.day, self.day_start_equity, self.orders_today = day, equity, 0
        if self.killed:
            self._maybe_resume(day, equity, want)
        self.peak_equity = max(self.peak_equity, equity)
        if not self.killed and self.peak_equity and equity < self.peak_equity * (1 - self.limits.max_drawdown_pct):
            self._fire(day, equity, want)

    def _fire(self, day, equity, want):
        self.killed = True
        self.fires += 1
        if self.limits.pause_days is None:
            self.permanently_stopped = True
            self.log.append(f"{day}: KILL SWITCH, drawdown beyond {self.limits.max_drawdown_pct:.0%}")
            return
        dd = 1 - equity / self.peak_equity
        self.fire_direction, self.flat_seen = (want or 0), False
        if self.fires >= self.limits.max_fires:
            self.permanently_stopped, self.paused_until = True, None
            what = "PERMANENT stop"
        else:
            self.paused_until = day + timedelta(days=self.limits.pause_days)
            what = f"paused until {self.paused_until}"
        self.log.append(f"{day}: KILL SWITCH fire {self.fires}, equity {equity:.2f}, drawdown {dd:.1%} "
                        f"from peak {self.peak_equity:.2f}; {what}; needs human review before resume")

    def _maybe_resume(self, day, equity, want):
        if self.permanently_stopped or self.paused_until is None or day < self.paused_until or want is None:
            return
        if want == 0 or (self.fire_direction and want == -self.fire_direction):
            self.flat_seen = True
        if self.flat_seen and want != 0 and self.review_approved_fires >= self.fires:
            self.killed, self.paused_until, self.flat_seen = False, None, False
            self.peak_equity = equity
            self.log.append(f"{day}: RESUME after fire {self.fires} (approved, fresh entry), peak reset to {equity:.2f}")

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

    def trim_value(self, equity: float):
        """Position value to cut back to, or None when trimming is off."""
        return None if self.limits.trim_above_pct is None else equity * self.limits.trim_above_pct

    def record_order(self) -> None:
        self.orders_today += 1
