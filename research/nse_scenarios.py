"""Scenario Tester for NSE daily candles (Nifty / Bank Nifty and their ETFs), run in GitHub Actions
because Yahoo Finance is reachable there. Pretend money only.

  python research/nse_scenarios.py --out research/nse

For every symbol and strategy it backtests the full history once (Zerodha delivery charges, whole units,
0.05% slippage, signal at close -> fill at next open) and then reads each market period off that one
equity curve, so slow indicators are warmed up in every period."""
import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import pandas as pd
from trader import backtest, data
from trader.costs import ZerodhaEquityCosts
from trader.risk import RiskLimits
from trader.strategy import BuyAndHold, EmaCross, Trend

SYMBOLS = ["^NSEI", "^NSEBANK"]   # Yahoo ETF history is too messy (see trader/data.py)
PERIODS = {   # (start, end, kind) picked from Nifty history
    "2008 crash (downtrend, high vol)": ("2008-01-01", "2009-03-31"),
    "2009-10 recovery (uptrend)": ("2009-04-01", "2010-10-31"),
    "2015-16 sideways": ("2015-03-01", "2016-12-31"),
    "2017 uptrend": ("2017-01-01", "2018-01-31"),
    "2020 Covid shock": ("2020-02-01", "2020-04-30"),
    "2020-21 uptrend": ("2020-05-01", "2021-10-31"),
    "2022 sideways / high vol": ("2021-11-01", "2023-03-31"),
    "2024-25 correction": ("2024-09-27", "2025-03-31"),
    "Last 12 months": (None, None),
}


def stats(eq: pd.Series, trades: pd.DataFrame, start, end) -> dict:
    start = eq.index[-1] - pd.Timedelta(days=365) if start is None else pd.Timestamp(start, tz="UTC")
    end = eq.index[-1] if end is None else pd.Timestamp(end, tz="UTC")
    e = eq[(eq.index >= start) & (eq.index <= end)]
    if len(e) < 5:
        return {}
    t = trades[(trades["time"] >= e.index[0]) & (trades["time"] <= e.index[-1])] if len(trades) else trades
    sells = t[t["side"] == "SELL"] if len(t) else t
    return {"ret": (e.iloc[-1] / e.iloc[0] - 1) * 100, "dd": (e / e.cummax() - 1).min() * 100,
            "worst_day": e.pct_change().min() * 100, "trips": len(sells),
            "fees": float(t["fee"].sum()) if len(t) else 0.0}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="research/nse")
    ap.add_argument("--capital", type=float, default=10_000)
    a = ap.parse_args()
    os.makedirs(os.path.join(a.out, "data"), exist_ok=True)
    lines, rows = ["# NSE daily scenario test", "",
                   f"Capital Rs {a.capital:,.0f}, Zerodha delivery charges (STT 0.1% each side, stamp, "
                   "exchange, GST, Rs 15.34 DP charge per sell), 0.05% slippage. Index price stands in for its ETF (NIFTYBEES / BANKBEES).", ""], []
    variants = [("trend 50/200, new risk (25% cap)", Trend, RiskLimits.new_design()),
                ("trend 50/200, no limits (100%)", Trend, RiskLimits(1, 1, 1)),
                ("ema 20/50, new risk", lambda: EmaCross(20, 50), RiskLimits.new_design()),
                ("buy and hold (100%)", BuyAndHold, RiskLimits(1, 1, 1))]
    for sym in SYMBOLS:
        try:
            bars = data.fetch_yahoo(sym)
        except Exception as e:  # noqa: BLE001
            lines += [f"## {sym}", f"download failed: {e!r}", ""]
            continue
        bars.to_csv(os.path.join(a.out, "data", sym.replace("^", "") + "_1d.csv"))
        lines += [f"## {sym}: {len(bars)} days, {bars.index[0]:%Y-%m-%d} to {bars.index[-1]:%Y-%m-%d}", "",
                  "last candles: " + ", ".join(f"{t:%a %d %b} {c:.2f}" for t, c in bars["close"].iloc[-4:].items()), ""]
        for name, make, limits in variants:
            eq, tr, log = backtest.run(bars, make(), ZerodhaEquityCosts(), limits, a.capital, 0.0005, True,
                                       auto_approve=True)
            m = backtest.metrics(eq, tr)
            yrs = (eq.index[-1] - eq.index[0]).days / 365.25
            cagr = ((eq.iloc[-1] / eq.iloc[0]) ** (1 / yrs) - 1) * 100
            calmar = cagr / abs(m["max_drawdown_pct"]) if m["max_drawdown_pct"] else 0
            fires = tr.attrs.get("kill_switch_fires", 0)
            lines.append(f"**{name}**: total {m['total_return_pct']:+.1f}%, CAGR {cagr:+.1f}%/yr, max DD "
                         f"{m['max_drawdown_pct']:.1f}%, Calmar {calmar:.2f}, Sharpe {m['sharpe']}, "
                         f"{m['round_trips']} round trips ({m['round_trips'] / yrs:.1f}/yr), wins {m['win_rate_pct']}%, "
                         f"fees Rs {m['fees_paid']:.0f}, kill-switch fires {fires}")
            for period, (s, e) in PERIODS.items():
                st = stats(eq, tr, s, e)
                if st:
                    rows.append(dict(symbol=sym, variant=name, period=period, **{k: round(v, 2) for k, v in st.items()}))
            if name.startswith("trend 50/200, new"):
                sig = Trend().signals(bars)
                lines.append(f"  current signal on {bars.index[-1]:%Y-%m-%d}: {'LONG' if sig.iloc[-1] > 0 else 'FLAT'}"
                             f" (close {bars['close'].iloc[-1]:.2f})")
                for l in log:
                    lines.append(f"  risk: {l}")
        lines.append("")
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(a.out, "scenarios.csv"), index=False)
    if len(df):
        lines += ["## Return % by period (worst day %, max DD %)", ""]
        for sym, g in df.groupby("symbol", sort=False):
            lines += [f"### {sym}", "", "| period | " + " | ".join(g["variant"].unique()) + " |",
                      "|---|" + "---|" * g["variant"].nunique()]
            for period, gp in g.groupby("period", sort=False):
                cells = [f"{r.ret:+.1f} ({r.worst_day:.1f}, {r.dd:.1f}) {r.trips}t" for r in gp.itertuples()]
                lines.append(f"| {period} | " + " | ".join(cells) + " |")
            lines.append("")
    open(os.path.join(a.out, "report.md"), "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
