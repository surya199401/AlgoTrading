"""New kill-switch design (pause, human approval, fresh entry, 2-fire limit), trim, 25% sizing,
the trend_ls_fg Fear & Greed guard, and --approve-resume."""
import json
import os
import subprocess
import sys
from datetime import timedelta
import numpy as np
import pandas as pd
import pytest
import requests
from trader import backtest, data, paper
from trader.costs import FuturesCosts
from trader.portfolio import Portfolio
from trader.risk import RiskLimits, RiskManager
from trader.strategy import STRATEGIES, TrendLongShort, TrendLongShortFG

T0 = pd.Timestamp("2025-01-01 01:00", tz="UTC")
D = pd.Timedelta(days=1)


class NoCosts:
    def buy(self, v):
        return 0.0

    def sell(self, v):
        return 0.0


def new_limits(**kw):
    return RiskLimits.new_design(max_daily_loss_pct=1.0, **kw)      # daily stop off, to isolate the kill switch


def spot(limits):
    return Portfolio(cash=1000.0, costs=NoCosts(), risk=RiskManager(limits), slippage=0.0)


def fire_once(pf, t=T0):
    """Buy at 100, then a 40% fall: equity 750 + 2.5 x 56 = 890, an 11% drawdown -> kill switch."""
    pf.step(t, 100.0, 1)
    pf.step(t + D, 56.0, 1)
    return t + D


def test_new_design_values():
    lim = RiskLimits.new_design()
    assert (lim.max_position_pct, lim.trim_above_pct, lim.pause_days, lim.max_fires) == (0.25, 0.5, 30, 2)
    assert (lim.max_daily_loss_pct, lim.max_drawdown_pct) == (0.02, 0.10)


def test_old_defaults_unchanged():
    lim = RiskLimits()
    assert (lim.max_position_pct, lim.max_drawdown_pct, lim.pause_days, lim.max_fires, lim.trim_above_pct) == \
        (0.5, 0.10, None, 1, None)
    pf = Portfolio(cash=1000.0, costs=NoCosts(), risk=RiskManager(RiskLimits(1.0, 0.5, 0.1)), slippage=0.0)
    pf.step(T0, 100.0, 1)
    assert pf.qty == pytest.approx(5.0)                                 # 50% sizing
    pf.step(T0 + D, 75.0, 1)                                            # 875 < 900: fire
    assert pf.risk.killed and pf.risk.permanently_stopped and pf.qty == 0
    assert pf.risk.log == [f"{(T0 + D).date()}: KILL SWITCH, drawdown beyond 10%"]
    pf.risk.review_approved_fires = 5                                    # even "approved", never resumes
    t = T0 + 60 * D
    pf.step(t, 75.0, 0)
    pf.step(t + D, 75.0, 1)
    assert pf.qty == 0 and pf.risk.killed


def test_25_percent_sizing():
    pf = spot(new_limits())
    pf.step(T0, 100.0, 1)
    assert pf.qty == pytest.approx(2.5) and pf.cash == pytest.approx(750.0)


def test_kill_switch_pauses_30_days_and_logs():
    pf = spot(new_limits())
    t = fire_once(pf)
    r = pf.risk
    assert pf.qty == 0 and pf.trades[-1]["reason"] == "risk_limit"
    assert r.killed and r.fires == 1 and not r.permanently_stopped and r.paused_until == t.date() + timedelta(30)
    assert "needs human review before resume" in r.log[-1] and "equity 890.00" in r.log[-1] and "11.0%" in r.log[-1]
    r.review_approved_fires = 1                    # approved and flat -> fresh signal, but still inside the pause
    pf.step(t + 5 * D, 56.0, 0)
    pf.step(t + 6 * D, 56.0, 1)
    pf.step(t + 29 * D, 56.0, 1)
    assert pf.qty == 0 and r.killed


def test_no_resume_without_approval():
    pf = spot(new_limits())
    t = fire_once(pf) + 30 * D
    pf.step(t, 56.0, 0)
    pf.step(t + D, 56.0, 1)                         # pause over, flat then fresh entry, but no human review
    assert pf.qty == 0 and pf.risk.killed
    pf.risk.review_approved_fires = pf.risk.fires   # what --approve-resume does
    pf.step(t + 2 * D, 60.0, 1)
    assert pf.qty > 0 and not pf.risk.killed
    assert pf.risk.peak_equity == pytest.approx(890.0)       # peak reset to equity at resume
    assert "RESUME" in pf.risk.log[-1]


def test_no_resume_until_flat_then_fresh_signal():
    pf = spot(new_limits())
    t = fire_once(pf)
    pf.risk.review_approved_fires = 1
    pf.step(t + 10 * D, 56.0, 0)                    # flat during the pause does not count
    for k in range(30, 40):                         # after the pause the target stays long: no re-entry
        pf.step(t + k * D, 56.0, 1)
    assert pf.qty == 0 and pf.risk.killed
    pf.step(t + 40 * D, 56.0, 0)                    # goes flat...
    assert pf.qty == 0 and pf.risk.killed
    pf.step(t + 41 * D, 56.0, 1)                    # ...then a fresh entry
    assert pf.qty > 0 and not pf.risk.killed


def test_futures_opposite_signal_counts_as_neutral():
    pf = Portfolio(cash=1000.0, costs=FuturesCosts(fee_rate=0.0), risk=RiskManager(new_limits()),
                   slippage=0.0, market="futures")
    pf.step(T0, 100.0, 1)
    pf.step(T0 + D, 56.0, 1)
    assert pf.risk.killed and pf.risk.fire_direction == 1
    pf.risk.review_approved_fires = 1
    pf.step(T0 + 31 * D, 56.0, -1)                  # opposite sign after the pause = fresh short entry
    assert pf.qty < 0 and not pf.risk.killed


def test_second_fire_is_permanent():
    pf = spot(new_limits())
    t = fire_once(pf) + 30 * D
    pf.risk.review_approved_fires = 1
    pf.step(t, 56.0, 0)
    pf.step(t + D, 100.0, 1)                        # resumed: 890 x 25% in at 100
    assert pf.qty > 0
    pf.step(t + 2 * D, 56.0, 1)                     # 40% fall again: second fire
    r = pf.risk
    assert r.fires == 2 and r.permanently_stopped and r.paused_until is None and pf.qty == 0
    assert "PERMANENT" in r.log[-1]
    r.review_approved_fires = 2
    pf.step(t + 60 * D, 56.0, 0)
    pf.step(t + 61 * D, 56.0, 1)
    assert pf.qty == 0 and r.killed


def test_trim_at_50_percent_spot():
    pf = spot(new_limits())
    pf.step(T0, 100.0, 1)                           # 2.5 units, cash 750
    pf.step(T0 + D, 250.0, 1)                       # value 625 of equity 1375 = 45%: no trim
    assert pf.qty == pytest.approx(2.5)
    pf.step(T0 + 2 * D, 400.0, 1)                   # value 1000 of 1750 = 57%: trim to 875
    tr = pf.trades[-1]
    assert tr["reason"] == "trim" and tr["side"] == "SELL"
    assert pf.qty * 400.0 == pytest.approx(0.5 * pf.equity(400.0))
    assert tr["pnl"] == pytest.approx(tr["qty"] * 300.0)
    assert pf.equity(400.0) == pytest.approx(1750.0)


def test_trim_futures_long():
    pf = Portfolio(cash=1000.0, costs=FuturesCosts(fee_rate=0.0), risk=RiskManager(new_limits()),
                   slippage=0.0, market="futures")
    pf.step(T0, 100.0, 1)
    pf.step(T0 + 2 * D, 400.0, 1)
    assert pf.trades[-1]["reason"] == "trim" and pf.qty > 0
    assert pf.qty * 400.0 == pytest.approx(0.5 * pf.equity(400.0))
    assert pf.equity(400.0) == pytest.approx(1750.0)


def test_no_trim_with_old_limits():
    pf = Portfolio(cash=1000.0, costs=NoCosts(), risk=RiskManager(RiskLimits(1.0, 0.5, 0.1)), slippage=0.0)
    pf.step(T0, 100.0, 1)
    pf.step(T0 + D, 400.0, 1)
    assert len(pf.trades) == 1


# ---------------- Fear & Greed guard (trend_ls_fg) ----------------
def fg(values: dict) -> pd.Series:
    return pd.Series({pd.Timestamp(k, tz="UTC"): float(v) for k, v in values.items()})


def bars_4h(start, n):
    idx = pd.date_range(start, periods=n, freq="4h", tz="UTC")
    c = np.linspace(100, 90, n)
    return pd.DataFrame({"open": c, "high": c, "low": c, "close": c, "volume": 1.0}, index=idx)


def test_registered_fg():
    assert STRATEGIES["trend_ls_fg"] is TrendLongShortFG and TrendLongShortFG.lookback == 999


def test_fg_guard_threshold_and_prior_day_only():
    b = bars_4h("2025-03-02 00:00", 6)              # 00,04,...,20 on 2 March
    s = TrendLongShortFG(fear_greed=fg({"2025-03-01": 20, "2025-03-02": 50}))
    ok = s.short_ok(b)
    # bars closing on 2 March use 1 March (20 -> blocked); the 20:00 bar closes at 00:00 on 3 March -> uses 2 March
    assert ok.tolist() == [False] * 5 + [True]
    s = TrendLongShortFG(fear_greed=fg({"2025-03-01": 21, "2025-03-02": 5}))
    assert s.short_ok(b).tolist() == [True] * 5 + [False]
    # the same day's value never matters
    s2 = TrendLongShortFG(fear_greed=fg({"2025-03-01": 21, "2025-03-02": 5, "2025-03-03": 99}))
    assert s2.short_ok(b).tolist() == s.short_ok(b).tolist()


def test_fg_missing_blocks_new_shorts():
    b = bars_4h("2025-03-02 00:00", 6)
    assert not TrendLongShortFG().short_ok(b).any()                         # no series at all
    assert not TrendLongShortFG(fear_greed=fg({"2024-01-01": 60})).short_ok(b).any()   # no row for the day


def test_fg_fetch_failure_is_fail_safe(monkeypatch):
    def boom(*a, **k):
        raise requests.ConnectionError("down")
    monkeypatch.setattr(data.requests, "get", boom)
    logged = []
    s = data.fetch_fear_greed(log=logged.append)
    assert len(s) == 0 and "no new shorts" in logged[0]
    strat = TrendLongShortFG(fear_greed_loader=lambda: data.fetch_fear_greed(log=logged.append))
    assert not strat.short_ok(bars_4h("2025-03-02", 6)).any()


def test_fg_fetch_parses_api(monkeypatch):
    class R:
        def raise_for_status(self):
            pass

        def json(self):
            return {"data": [{"value": "13", "timestamp": "1766188800"},      # 2025-12-20 00:00 UTC
                             {"value": "25", "timestamp": "1766102400"}]}
    seen = {}
    monkeypatch.setattr(data.requests, "get", lambda url, params, timeout: seen.update(params=params, t=timeout) or R())
    s = data.fetch_fear_greed()
    assert seen["params"] == {"limit": 2, "format": "json"} and seen["t"] > 0
    assert s[pd.Timestamp("2025-12-20", tz="UTC")] == 13 and s[pd.Timestamp("2025-12-19", tz="UTC")] == 25


def test_load_fear_greed_csv(tmp_path):
    p = tmp_path / "fg.csv"
    p.write_text('{\n\t"name": "Fear and Greed Index",\n\t"data": [\nfng_value,fng_classification,date\n'
                 "20-12-2026,13,Extreme Fear\n19-12-2026,25,Extreme Fear\n\t\t\"error\": null\n}\n")
    s = data.load_fear_greed(str(p))
    assert s.tolist() == [25.0, 13.0] and s.index[0] == pd.Timestamp("2026-12-19", tz="UTC")


def test_guard_blocks_new_short_but_keeps_open_one():
    pf = Portfolio(cash=1000.0, costs=FuturesCosts(fee_rate=0.0), risk=RiskManager(RiskLimits(1, 0.5, 1)),
                   slippage=0.0, market="futures")
    pf.step(T0, 100.0, -1, allow_new_short=False)
    assert pf.qty == 0
    pf.step(T0 + D, 100.0, 1, allow_new_short=False)              # longs are not affected
    assert pf.qty > 0
    pf.step(T0 + 2 * D, 100.0, -1, allow_new_short=False)         # flip: long closed, short blocked
    assert pf.qty == 0
    pf.step(T0 + 3 * D, 100.0, -1, allow_new_short=True)
    assert pf.qty < 0
    pf.step(T0 + 4 * D, 99.0, -1, allow_new_short=False)          # open short is held
    assert pf.qty < 0


def fall_bars(n=800):
    close = np.r_[np.linspace(100, 150, 400), np.linspace(150, 80, n - 400)]
    idx = pd.date_range("2025-01-01", periods=n, freq="4h", tz="UTC")
    return pd.DataFrame({"open": close, "high": close, "low": close, "close": close, "volume": 1.0}, index=idx)


def test_trend_ls_fg_backtest():
    b = fall_bars()
    days = pd.date_range("2024-12-01", "2025-06-01", freq="D", tz="UTC")
    lim = RiskLimits(1, 0.5, 1)
    fearful = TrendLongShortFG(fear_greed=pd.Series(10.0, index=days))
    _, tr, _ = backtest.run(b, fearful, FuturesCosts(), lim, 1000.0, market="futures")
    assert "SHORT" not in set(tr["side"])
    calm = TrendLongShortFG(fear_greed=pd.Series(50.0, index=days))
    _, tr2, _ = backtest.run(b, calm, FuturesCosts(), lim, 1000.0, market="futures")
    _, tr3, _ = backtest.run(b, TrendLongShort(), FuturesCosts(), lim, 1000.0, market="futures")
    assert "SHORT" in set(tr2["side"]) and tr2.drop(columns="liq_price").equals(tr3.drop(columns="liq_price"))


def test_trend_ls_fg_no_lookahead():
    b = data.synthetic(1500, freq="4h")
    rng = np.random.default_rng(1)
    days = pd.date_range(b.index[0].normalize() - 2 * D, b.index[-1].normalize() + 2 * D, freq="D")
    series = pd.Series(rng.integers(0, 100, len(days)).astype(float), index=days)
    full = TrendLongShortFG(fear_greed=series)
    sig_full, ok_full = full.signals(b), full.last_short_ok
    for k in (300, 777, 1200):
        part = TrendLongShortFG(fear_greed=series)
        sig = part.signals(b.iloc[:k])
        assert sig.equals(sig_full.iloc[:k]) and part.last_short_ok.equals(ok_full.iloc[:k])


# ---------------- paper state and --approve-resume ----------------
def test_paper_state_round_trip_with_new_fields(tmp_path, monkeypatch):
    bars = data.synthetic(400, freq="15min")
    feed = {"n": 300}
    monkeypatch.setattr(paper, "latest_binance", lambda s, i, limit=300: bars.iloc[:feed["n"]].iloc[-limit:])
    run = lambda: paper.run("TEST", "15m", STRATEGIES["ema"](), NoCosts(), new_limits(), 100.0,
                            state_dir=str(tmp_path), once=True)
    run()
    path = tmp_path / "TEST_ema_cross_20_50.json"
    s = json.load(open(path))
    assert (s["fires"], s["paused_until"], s["review_approved_fires"], s["permanently_stopped"]) == (0, None, 0, False)
    s.update(qty=0.0, cash=100.0, killed=True, fires=1, paused_until="2099-01-01", review_approved_fires=1,
             fire_direction=1, flat_seen=True)
    json.dump(s, open(path, "w"))
    feed["n"] = 305
    pf = run()
    r = pf.risk
    assert (r.killed, r.fires, r.paused_until.isoformat(), r.review_approved_fires, r.fire_direction, r.flat_seen) == \
        (True, 1, "2099-01-01", 1, 1, True)
    s2 = json.load(open(path))
    assert s2["paused_until"] == "2099-01-01" and s2["fires"] == 1 and s2["killed"] and pf.qty == 0
    assert s2["review_approved_fires"] == 1 and s2["permanently_stopped"] is False


def test_old_killed_state_is_migrated(tmp_path, monkeypatch):
    bars = data.synthetic(400, freq="15min")
    monkeypatch.setattr(paper, "latest_binance", lambda s, i, limit=300: bars.iloc[:310].iloc[-limit:])
    state = dict(cash=100.0, qty=0.0, entry_price=0.0, last_bar=str(bars.index[299]), peak_equity=120.0,
                 killed=True, day=None, day_start_equity=0.0, orders_today=0)
    (tmp_path / "TEST_ema_cross_20_50.json").write_text(json.dumps(state))
    pf = paper.run("TEST", "15m", STRATEGIES["ema"](), NoCosts(), new_limits(), 100.0,
                   state_dir=str(tmp_path), once=True)
    assert pf.risk.fires == 1 and pf.risk.killed and not pf.risk.permanently_stopped
    assert pf.risk.paused_until == bars.index[299].date() + timedelta(30)


def test_approve_resume_changes_only_approval(tmp_path):
    state = dict(cash=95.0, qty=0.0, entry_price=0.0, last_bar="2026-12-20 12:00:00+00:00", peak_equity=110.0,
                 killed=True, day="2026-12-20", day_start_equity=95.0, orders_today=1, fires=1,
                 paused_until="2027-01-19", review_approved_fires=0, permanently_stopped=False,
                 fire_direction=-1, flat_seen=False, market="futures", margin=0.0, entry_fee=0.0,
                 position_funding=0.0, funding_total=0.1, short_blocked=False)
    path = tmp_path / "TEST_trend_ls_fg_50_200_futures.json"
    path.write_text(json.dumps(state))
    paper.approve_resume("TEST", TrendLongShortFG(), "futures", state_dir=str(tmp_path))
    after = json.load(open(path))
    assert after == {**state, "review_approved_fires": 1}
    assert not list(tmp_path.glob("*_trades.csv"))


def test_approve_resume_cli_places_nothing(tmp_path):
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    out = subprocess.run([sys.executable, f"{root}/run_paper.py", "--strategy", "trend", "--interval", "4h",
                          "--approve-resume"], cwd=tmp_path, capture_output=True, text=True, timeout=60)
    assert out.returncode == 0 and "nothing to approve" in out.stdout
    assert not (tmp_path / "paper_state").exists() or not list((tmp_path / "paper_state").iterdir())
