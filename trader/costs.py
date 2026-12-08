"""Trading cost models. All figures are approximations: check them against your
broker's current fee page / brokerage calculator before trusting results."""
from dataclasses import dataclass


@dataclass
class CryptoCosts:
    """Spot crypto on an exchange. fee_rate applies to both sides.
    tds_rate models India's 1% TDS on each sale. TDS can be claimed back at tax time,
    but it locks up cash on every sale, so by default we treat it as a cost (conservative)."""
    fee_rate: float = 0.001      # 0.1% taker fee (typical; check your exchange)
    tds_rate: float = 0.01       # 1% TDS on sell value (India)

    def buy(self, value: float) -> float:
        return value * self.fee_rate

    def sell(self, value: float) -> float:
        return value * (self.fee_rate + self.tds_rate)


@dataclass
class ZerodhaEquityCosts:
    """NSE equity charges at Zerodha, approximate.
    intraday=True for MIS (same-day) trades, False for delivery (CNC)."""
    intraday: bool = False

    def _common(self, value: float, brokerage: float) -> float:
        exchange = value * 0.0000297          # NSE transaction charge
        sebi = value * 10 / 1e7               # Rs 10 per crore
        gst = 0.18 * (brokerage + exchange + sebi)
        return brokerage + exchange + sebi + gst

    def buy(self, value: float) -> float:
        if self.intraday:
            brokerage = min(20.0, value * 0.0003)
            stt, stamp = 0.0, value * 0.00003
        else:
            brokerage, stt, stamp = 0.0, value * 0.001, value * 0.00015
        return self._common(value, brokerage) + stt + stamp

    def sell(self, value: float) -> float:
        if self.intraday:
            brokerage = min(20.0, value * 0.0003)
            stt, dp = value * 0.00025, 0.0
        else:
            brokerage, stt, dp = 0.0, value * 0.001, 15.34   # DP charge per scrip per sell day
        return self._common(value, brokerage) + stt + dp
