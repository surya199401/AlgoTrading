"""NSE (Nifty / Bank Nifty ETF) paper trading on Yahoo daily candles. No network: Yahoo is faked."""
import json
import pandas as pd
from trader import data, paper
from trader.costs import ZerodhaEquityCosts
from trader.risk import RiskLimits
from trader.strategy import EmaCross


def _chart(days, closes):
    """A Yahoo chart result: one candle per IST trading day, stamped 09:15 IST (03:45 UTC)."""
    ts = [int((pd.Timestamp(d, tz="UTC") + pd.Timedelta(hours=3, minutes=45)).timestamp()) for d in days]
    return {"timestamp": ts, "indicators": {"quote": [{
        "open": closes, "high": [c and c + 1 for c in closes], "low": [c and c - 1 for c in closes],
        "close": closes, "volume": [None] * len(closes)}]}}


def test_yahoo_frame_labels_by_ist_date_and_drops_empty_rows():
    df = data.yahoo_frame(_chart(["2026-12-17", "2026-12-18", "2026-12-21"], [100.0, None, 102.0]))
    assert list(df.index.strftime("%Y-%m-%d")) == ["2026-12-17", "2026-12-21"]
    assert str(df.index.tz) == "UTC" and df["volume"].tolist() == [0.0, 0.0]


def test_todays_candle_is_dropped_until_the_session_closes():
    df = data.yahoo_frame(_chart(["2026-12-18", "2026-12-21"], [100.0, 101.0]))
    during = pd.Timestamp("2026-12-21 13:00", tz="Asia/Kolkata").tz_convert("UTC")
    after = pd.Timestamp("2026-12-21 15:45", tz="Asia/Kolkata").tz_convert("UTC")
    assert len(data.drop_unfinished_nse_day(df, during)) == 1
    assert len(data.drop_unfinished_nse_day(df, after)) == 2


def test_weekends_and_holidays_are_not_data_problems():
    days = pd.bdate_range("2026-01-01", periods=60, tz="UTC")
    bars = data.synthetic(60).set_axis(days)
    assert paper._data_problem(bars, "1d", None, "yahoo") == ""
    assert "gap" in paper._data_problem(bars, "1d", None)                 # binance rules would flag weekends
    hole = bars[(bars.index < days[10]) | (bars.index > days[20])]       # two weeks missing
    assert "gap" in paper._data_problem(hole, "1d", None, "yahoo")


def test_nse_paper_buys_whole_units_with_zerodha_charges(tmp_path, monkeypatch):
    days = pd.bdate_range("2025-01-01", periods=300, tz="UTC")
    bars = data.synthetic(300, start_price=280.0).set_axis(days)
    monkeypatch.setattr(paper, "latest_yahoo", lambda s, i: bars)
    strat = EmaCross(5, 20)
    sig = strat.signals(bars)
    for n in range(30, 300):             # replay day by day until the first buy
        monkeypatch.setattr(paper, "latest_yahoo", lambda s, i, n=n: bars.iloc[:n])
        paper.run("NIFTYBEES.NS", "1d", strat, ZerodhaEquityCosts(), RiskLimits.new_design(), 10_000.0,
                  state_dir=str(tmp_path), once=True, source="yahoo", fractional=False)
        state = json.load(open(tmp_path / "NIFTYBEES.NS_ema_cross_5_20.json"))
        if state["qty"]:
            break
    assert sig.max() == 1 and state["qty"] == int(state["qty"]) > 0
    assert state["qty"] * state["entry_price"] <= 10_000 * 0.25        # 25% position cap
    trades = (tmp_path / "NIFTYBEES.NS_ema_cross_5_20_trades.csv").read_text()
    assert "BUY" in trades


def test_monthly_candles_from_yahoo_are_rejected(monkeypatch):
    import pytest
    months = pd.date_range("2020-01-01", periods=30, freq="MS").strftime("%Y-%m-%d")
    monkeypatch.setattr(data, "_yahoo_chart", lambda s, i, y: _chart(months, [100.0] * 30))
    with pytest.raises(ValueError, match="non-daily"):
        data.fetch_yahoo("^NSEI")
