"""Intraday (MIS) research backtest: costs, fills, hard flat, VWAP cap, gap fade, data cleaning, no look-ahead."""
import os
import sys
from datetime import date

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "research"))
import intraday_backtest as ib  # noqa: E402


def make_session(minutes=5, price=100.0, day=date(2026, 11, 2), prev_close=100.0, overrides=None, volume=1000.0):
    """A flat full session (09:15 .. 15:25 for 5m) at `price`; overrides = {"HH:MM": (o, h, l, c)}."""
    times = pd.date_range(f"{day} 09:15", f"{day} 15:29", freq=f"{minutes}min")
    if minutes == 60:
        times = pd.date_range(f"{day} 09:15", f"{day} 15:15", freq="60min")
    rows = []
    for t in times:
        o, h, l, c = (overrides or {}).get(t.strftime("%H:%M"), (price, price, price, price))
        rows.append({"t": t.time(), "open": o, "high": h, "low": l, "close": c, "volume": volume})
    return ib.Session(day, pd.DataFrame(rows), prev_close)


# ---------------------------------------------------------------- costs
def test_round_trip_cost_is_about_015_percent_at_5000():
    rt = ib.round_trip_cost(5000.0)
    assert 0.0013 < rt / 5000 < 0.0016          # ~0.146%: fees ~0.106% + slippage 0.04%
    c = ib.COSTS
    assert c.intraday and c.buy(5000) == pytest.approx(1.5 + 0.1485 + 0.005 + 0.18 * (1.5 + 0.1485 + 0.005) + 0.15)


def test_flat_day_loses_exactly_the_costs():
    s = make_session()
    trades, cap = ib.simulate_day(s, [ib.Intent(+1, 0, s.at("15:15"))], 10_000.0)
    t = trades[0]
    assert t["qty"] == 49                                     # floor(5000 / 100.02)
    assert cap - 10_000 == pytest.approx(t["net"]) and t["net"] < 0
    assert -t["net"] == pytest.approx(t["fees"] + t["slippage"], rel=1e-6)


# ---------------------------------------------------------------- ORB stop fills
def test_orb_long_signal_and_stop_at_range_low():
    ov = {"09:15": (100, 100.3, 99.8, 100.1), "09:20": (100.1, 100.4, 99.9, 100.2), "09:25": (100.2, 100.5, 100, 100.3),
          "09:30": (100.3, 100.3, 100.3, 100.3), "10:00": (100.2, 100.2, 99.5, 99.6)}
    s = make_session(price=100.3, overrides=ov)
    [it] = ib.rule_orb(s, 5)
    assert it.side == 1 and it.entry_i == s.at("09:30") and it.stop == 99.8
    trades, _ = ib.simulate_day(s, [it], 10_000.0)
    assert trades[0]["reason"] == "stop" and str(trades[0]["exit_time"]) == "10:00:00"
    assert trades[0]["exit"] == pytest.approx(99.8 * (1 - ib.SLIPPAGE))      # filled at the stop price


def test_stop_gapped_through_fills_at_open():
    ov = {"09:15": (100, 100.3, 99.8, 100.1), "09:20": (100.1, 100.4, 99.9, 100.2), "09:25": (100.2, 100.5, 100, 100.3),
          "09:30": (100.3, 100.3, 100.3, 100.3), "10:00": (99.0, 99.2, 98.9, 99.1)}
    s = make_session(price=100.3, overrides=ov)
    trades, _ = ib.simulate_day(s, ib.rule_orb(s, 5), 10_000.0)
    assert trades[0]["exit"] == pytest.approx(99.0 * (1 - ib.SLIPPAGE))      # worse than the 99.8 stop


def test_orb_no_signal_when_range_move_is_tiny():
    ov = {"09:15": (100, 100.3, 99.8, 100.0), "09:25": (100.0, 100.1, 99.9, 100.04)}
    assert ib.rule_orb(make_session(overrides=ov), 5) == []


def test_orb_60m_variant_enters_at_1015():
    s = make_session(60, overrides={"09:15": (100, 101, 99.5, 100.5)})
    [it] = ib.rule_orb(s, 60)
    assert it.side == 1 and s.bars["t"].iloc[it.entry_i].strftime("%H:%M") == "10:15" and it.stop == 99.5


# ---------------------------------------------------------------- hard flat at 15:15
def test_hard_flat_at_1515_open_on_5m_and_1415_close_on_60m():
    s5 = make_session(overrides={"15:15": (105, 106, 104, 105.5)})
    trades, _ = ib.simulate_day(s5, ib.rule_b1(s5, 5), 10_000.0)
    assert str(trades[0]["exit_time"]) == "15:15:00" and trades[0]["exit"] == pytest.approx(105 * (1 - ib.SLIPPAGE))
    s60 = make_session(60, overrides={"14:15": (100, 103, 99, 102), "15:15": (110, 110, 110, 110)})
    trades, _ = ib.simulate_day(s60, ib.rule_b1(s60, 60), 10_000.0)
    assert str(trades[0]["exit_time"]) == "14:15:00" and trades[0]["exit"] == pytest.approx(102 * (1 - ib.SLIPPAGE))


def test_entries_at_or_after_1515_are_refused():
    s = make_session()
    assert not ib._opens_before_flat(s.at("15:15"), ib.flat_point(s, 5))
    assert ib._opens_before_flat(s.at("15:10"), ib.flat_point(s, 5))


def test_daily_loss_stop_closes_the_day():
    s = make_session(overrides={"10:00": (100, 100, 90, 91)})           # a 10% hole
    trades, cap = ib.simulate_day(s, [ib.Intent(+1, 0, s.at("15:15"))], 10_000.0)
    assert trades[0]["reason"] == "day_loss_stop"
    assert cap == pytest.approx(10_000 * (1 - ib.DAY_LOSS_STOP), abs=10)


# ---------------------------------------------------------------- VWAP 3-entry cap
def test_vwap_flips_are_capped_at_three_entries():
    # price zig-zags around 100 every bar, so VWAP (~100) is crossed constantly
    ov = {}
    for k, t in enumerate(pd.date_range("2026-11-02 09:15", periods=75, freq="5min")):
        p = 101.0 if k % 2 == 0 else 99.0
        ov[t.strftime("%H:%M")] = (p, p, p, p)
    s = make_session(overrides=ov)
    intents = ib.rule_vwap(s, 5)
    assert len(intents) == 3
    assert intents[0].entry_i == s.at("09:30")                      # first decision at the bar ending 09:30
    trades, _ = ib.simulate_day(s, intents, 10_000.0)
    assert len(trades) == 3 and all(t["exit_time"] < pd.Timestamp("15:15").time() for t in trades)


def test_vwap_holds_trend_until_1515():
    ov = {t.strftime("%H:%M"): (100 + 0.01 * k,) * 4
          for k, t in enumerate(pd.date_range("2026-11-02 09:15", periods=75, freq="5min"))}
    s = make_session(overrides=ov)
    [it] = ib.rule_vwap(s, 5)
    assert it.side == 1 and it.exit_i == s.at("15:15") and it.exit_at == "open"


# ---------------------------------------------------------------- gap fade
def test_gap_fade_short_hits_target_at_previous_close():
    ov = {"09:15": (101, 101.2, 100.8, 101), "09:20": (101, 101, 100.9, 100.95), "10:00": (100.5, 100.6, 99.8, 100.1)}
    s = make_session(price=100.5, overrides=ov, prev_close=100.0)
    [it] = ib.rule_gap_fade(s, 5)
    assert it.side == -1 and it.target == 100.0 and it.stop == pytest.approx(101 + 1.0)   # entry + gap
    trades, _ = ib.simulate_day(s, [it], 10_000.0)
    assert trades[0]["reason"] == "target" and trades[0]["exit"] == pytest.approx(100.0 * (1 + ib.SLIPPAGE))


def test_gap_fade_stop_wins_when_stop_and_target_share_a_bar():
    ov = {"09:15": (101, 101.2, 100.8, 101), "09:20": (101, 101, 100.9, 100.95), "10:00": (101, 102.5, 99.5, 101)}
    s = make_session(price=101, overrides=ov, prev_close=100.0)
    trades, _ = ib.simulate_day(s, ib.rule_gap_fade(s, 5), 10_000.0)
    assert trades[0]["reason"] == "stop" and trades[0]["exit"] == pytest.approx(102 * (1 + ib.SLIPPAGE))


def test_gap_fade_needs_more_than_half_a_percent_and_an_open_gap():
    assert ib.rule_gap_fade(make_session(overrides={"09:15": (100.4,) * 4}, prev_close=100.0), 5) == []
    closed = {"09:15": (101, 101, 99.5, 99.8), "09:20": (99.8,) * 4}      # gap already filled by entry
    assert ib.rule_gap_fade(make_session(price=99.8, overrides=closed, prev_close=100.0), 5) == []


# ---------------------------------------------------------------- momentum
def test_r2_uses_close_of_bar_ending_1015_and_enters_1415():
    s = make_session(overrides={"10:10": (100, 100.5, 100, 100.4)}, prev_close=100.0)
    [it] = ib.rule_r2(s, 5)
    assert it.side == 1 and it.entry_i == s.at("14:15")
    s15 = make_session(15, overrides={"10:00": (100, 100, 99, 99.5)}, prev_close=100.0)
    [it] = ib.rule_r2(s15, 15)
    assert it.side == -1 and it.entry_i == s15.at("14:15")
    [it] = ib.rule_r2b(make_session(overrides={"09:40": (100, 101, 100, 100.9)}, prev_close=100.0), 5)
    assert it.side == 1


# ---------------------------------------------------------------- no look-ahead
@pytest.mark.parametrize("rule,minutes", [("R1", 5), ("R1", 15), ("R1h", 60), ("R2", 5), ("R2", 60),
                                          ("R2b", 15), ("R4", 5), ("R4", 60), ("B1", 5)])
def test_rules_ignore_bars_after_the_signal(rule, minutes):
    rng = np.random.default_rng(1)
    base = make_session(minutes)
    n = len(base.bars)
    close = 100 * np.exp(np.cumsum(rng.normal(0, 0.003, n)))
    bars = base.bars.copy()
    bars["open"] = np.r_[101.0, close[:-1]]
    bars["close"] = close
    bars["high"] = np.maximum(bars["open"], close) * 1.001
    bars["low"] = np.minimum(bars["open"], close) * 0.999
    s = ib.Session(base.day, bars, 100.0)
    intents = ib.rule_fn(rule)(s, minutes)
    assert intents, "test data should produce a trade"
    entry = intents[0].entry_i
    # scramble everything after the entry bar's open: the decision must not change
    future = bars.copy()
    future.loc[entry:, ["high", "low", "close"]] *= 1.05
    future.loc[entry + 1:, "open"] *= 0.9
    again = ib.rule_fn(rule)(ib.Session(base.day, future, 100.0), minutes)
    assert [(i.side, i.entry_i, i.stop, i.target) for i in again] == \
           [(i.side, i.entry_i, i.stop, i.target) for i in intents]


def test_vwap_decision_at_bar_k_uses_only_bars_up_to_k():
    rng = np.random.default_rng(2)
    s = make_session()
    bars = s.bars.copy()
    close = 100 + np.cumsum(rng.normal(0, 0.2, len(bars)))
    bars["open"], bars["close"] = close, close
    bars["high"], bars["low"] = close + 0.1, close - 0.1
    bars["volume"] = rng.integers(100, 1000, len(bars)).astype(float)
    full = ib.vwap_positions(bars, 3, len(bars) - 3)
    for k in (5, 20, 40):
        cut = ib.vwap_positions(bars.iloc[:k + 1], 3, len(bars) - 3)
        assert full[:k + 1] == cut                       # positions up to bar k need only bars 0..k
    assert ib.session_vwap(bars).iloc[10] == pytest.approx(ib.session_vwap(bars.iloc[:11]).iloc[-1])


# ---------------------------------------------------------------- data cleaning
def _raw(day, start="09:15", end="15:25", freq="5min", extra=()):
    t = list(pd.date_range(f"{day} {start}", f"{day} {end}", freq=freq)) + [pd.Timestamp(x) for x in extra]
    return pd.DataFrame({"time_ist": t, "open": 100.0, "high": 100.0, "low": 100.0, "close": 100.0, "volume": 1.0})


def test_cleaning_drops_partial_weekend_short_late_start_and_off_grid():
    raw = pd.concat([_raw("2026-10-23", start="09:50"),                         # late start: prev close only
                     _raw("2026-11-02", extra=["2026-11-02 09:52:02"]),        # off-grid stray bar
                     _raw("2026-11-03"),
                     _raw("2026-11-08", start="18:00", end="19:00"),           # Sunday Muhurat
                     _raw("2026-11-09", end="11:00"),                          # < 50% of bars
                     _raw("2026-11-10"),
                     _raw("2026-12-21", end="14:30")])                         # partial today (>50% bars)
    log = []
    sessions = ib.clean_sessions(raw.sort_values("time_ist").reset_index(drop=True), 5, log)
    assert [s.day for s in sessions] == [date(2026, 11, 2), date(2026, 11, 3), date(2026, 11, 10)]
    assert all(len(s.bars) == 75 for s in sessions)
    assert sessions[0].prev_close == 100.0                       # from the late-start 23 Oct session
    text = "\n".join(log)
    assert "off-grid" in text and "weekend" in text and "partial" in text and "09:50" in text


def test_expiry_and_rbi_filter_days():
    days = [d.date() for d in pd.bdate_range("2025-08-25", "2026-12-18")]
    days.remove(date(2025, 9, 9))                                 # pretend a Tuesday holiday
    exp = ib.expiry_days(days)
    assert date(2025, 8, 28) in exp                               # Thursday before Sep 2025
    assert date(2025, 9, 2) in exp and date(2025, 9, 8) in exp     # Tuesdays after; Monday when Tue is shut
    assert date(2026, 11, 9) in exp and date(2026, 11, 10) not in exp   # explicit window list
    assert date(2026, 12, 4) in ib.skip_days(days)
