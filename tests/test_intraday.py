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


# ---------------------------------------------------------------- 1-minute rules
def _drop(s, *hhmm):
    """Remove bars (a Yahoo 'missing minute'); nothing is forward-filled."""
    keep = ~s.bars["t"].isin([pd.Timestamp(x).time() for x in hhmm])
    return ib.Session(s.day, s.bars[keep].reset_index(drop=True), s.prev_close)


def _orb5_overrides(up=True):
    if up:
        return {"09:15": (100, 100.1, 99.9, 100.05), "09:17": (100.05, 100.2, 99.8, 100.1),
                "09:19": (100.1, 100.15, 100.0, 100.1), "09:20": (100.1, 100.1, 100.1, 100.1)}
    return {"09:15": (100, 100.1, 99.9, 99.95), "09:18": (99.95, 100.3, 99.9, 99.92),
            "09:19": (99.92, 99.95, 99.9, 99.9), "09:20": (99.9, 99.9, 99.9, 99.9)}


def test_m1_range_is_0915_to_0919_and_enters_0920_with_10x_target():
    s = make_session(1, price=100.1, overrides=_orb5_overrides(up=True))
    [it] = ib.rule_m1(s, 1)
    assert it.side == 1 and s.bars["t"].iloc[it.entry_i].strftime("%H:%M") == "09:20"
    assert it.stop == 99.8                                            # low over 09:15..09:19
    assert it.target == pytest.approx(100.1 + 10 * (100.1 - 99.8))   # entry + 10 x risk = 103.1
    assert ib.rule_m1(s, 5) == []                                     # 1m only
    s_dn = make_session(1, price=99.9, overrides=_orb5_overrides(up=False))
    [it] = ib.rule_m1(s_dn, 1)
    assert it.side == -1 and it.stop == 100.3 and it.target == pytest.approx(99.9 - 10 * 0.4)


def test_m1_needs_005pct_move_and_skips_when_entry_opens_beyond_stop():
    flat = {"09:15": (100, 100.1, 99.9, 100.04)}                     # +0.04% < 0.05%
    assert ib.rule_m1(make_session(1, overrides=flat), 1) == []
    ov = _orb5_overrides(up=True)
    ov["09:20"] = (99.7, 99.7, 99.7, 99.7)                            # opens below the 99.8 stop
    assert ib.rule_m1(make_session(1, price=99.7, overrides=ov), 1) == []


def test_m1_stop_checked_every_minute_and_target_fill():
    ov = _orb5_overrides(up=True)
    ov["11:03"] = (100.0, 100.0, 99.7, 99.75)                         # one 1m bar trades through 99.8
    s = make_session(1, price=100.1, overrides=ov)
    trades, _ = ib.simulate_day(s, ib.rule_m1(s, 1), 10_000.0)
    assert trades[0]["reason"] == "stop" and str(trades[0]["exit_time"]) == "11:03:00"
    assert trades[0]["exit"] == pytest.approx(99.8 * (1 - ib.SLIPPAGE))
    ov = _orb5_overrides(up=True)
    ov["13:00"] = (103.0, 103.5, 103.0, 103.4)                        # reaches the 103.1 target
    s = make_session(1, price=100.1, overrides=ov)
    trades, _ = ib.simulate_day(s, ib.rule_m1(s, 1), 10_000.0)
    assert trades[0]["reason"] == "target" and trades[0]["exit"] == pytest.approx(103.1 * (1 - ib.SLIPPAGE))


def test_r1_on_1m_uses_15_minute_range_and_0930_entry():
    ov = {"09:15": (100, 100.2, 99.9, 100.1), "09:22": (100.1, 100.4, 99.6, 100.2),
          "09:29": (100.2, 100.3, 100.1, 100.3), "09:30": (100.3,) * 4}
    s = make_session(1, price=100.3, overrides=ov)
    [it] = ib.rule_orb(s, 1)
    assert it.side == 1 and it.stop == 99.6 and s.bars["t"].iloc[it.entry_i].strftime("%H:%M") == "09:30"


def test_1m_signal_bars_map_to_bar_start_times():
    s = make_session(1, overrides={"10:14": (100, 100.5, 100, 100.4)}, prev_close=100.0)
    [it] = ib.rule_r2(s, 1)                       # "bar ending 10:15" = the bar starting 10:14
    assert it.side == 1 and s.bars["t"].iloc[it.entry_i].strftime("%H:%M") == "14:15"
    s = make_session(1, overrides={"10:15": (100, 100.5, 100, 100.4)}, prev_close=100.0)
    assert ib.rule_r2(s, 1) == []                 # the 10:15 bar closes too late for the signal
    s = make_session(1, overrides={"09:44": (100, 99.5, 99.5, 99.5)}, prev_close=100.0)
    [it] = ib.rule_r2b(s, 1)
    assert it.side == -1 and s.bars["t"].iloc[it.entry_i].strftime("%H:%M") == "14:45"


def _zigzag_1m(n=375):
    ov = {}
    for k, t in enumerate(pd.date_range("2026-11-02 09:15", periods=n, freq="1min")):
        p = 101.0 if k % 2 == 0 else 99.0
        ov[t.strftime("%H:%M")] = (p, p, p, p)
    return ov


def test_m2_caps_at_two_entries_then_stays_flat():
    s = make_session(1, overrides=_zigzag_1m())
    intents = ib.rule_m2(s, 1)
    assert len(intents) == 2
    assert s.bars["t"].iloc[intents[0].entry_i].strftime("%H:%M") == "09:30"   # first signal: 09:29 bar close
    trades, _ = ib.simulate_day(s, intents, 10_000.0)
    assert len(trades) == 2 and trades[1]["exit_time"] < pd.Timestamp("09:40").time()
    assert ib.rule_m2(s, 5) == []


def test_m2_ignores_signals_after_1430():
    def ramp_from(hhmm):
        ov = {}
        start = pd.Timestamp(f"2026-11-02 {hhmm}")
        for t in pd.date_range(start, "2026-11-02 15:29", freq="1min"):
            ov[t.strftime("%H:%M")] = (101.0,) * 4
        return ov
    # flat at 100 (close == VWAP, no signal) until the jump bar, then 101 above VWAP
    s = make_session(1, overrides=ramp_from("14:29"))
    [it] = ib.rule_m2(s, 1)                      # 14:29 bar closes at 14:30 -> allowed, enter 14:30
    assert it.side == 1 and s.bars["t"].iloc[it.entry_i].strftime("%H:%M") == "14:30"
    assert ib.rule_m2(make_session(1, overrides=ramp_from("14:30")), 1) == []    # closes 14:31 -> too late
    assert ib.rule_vwap(make_session(1, overrides=ramp_from("14:30")), 1) != []  # R3 has no 14:30 cutoff


def test_missing_minute_fill_uses_next_existing_bar_and_is_counted():
    ov = {"09:15": (100, 100.2, 99.9, 100.1), "09:22": (100.1, 100.4, 99.6, 100.2),
          "09:29": (100.2, 100.3, 100.1, 100.3), "09:31": (100.4,) * 4, "15:16": (100.7,) * 4}
    s = _drop(make_session(1, price=100.5, overrides=ov), "09:30", "15:15")
    [it] = ib.rule_orb(s, 1)
    assert s.bars["t"].iloc[it.entry_i].strftime("%H:%M") == "09:31"            # 09:30 missing -> 09:31 open
    assert s.bars["t"].iloc[it.exit_i].strftime("%H:%M") == "15:16" and it.exit_at == "open"
    trades, _ = ib.simulate_day(s, [it], 10_000.0)
    t = trades[0]
    assert t["entry"] == pytest.approx(100.4 * (1 + ib.SLIPPAGE))               # real next-bar price, no fill-in
    assert t["exit"] == pytest.approx(100.7 * (1 - ib.SLIPPAGE)) and t["fills_after_gap"] == 2
    full = make_session(1, price=100.5, overrides=ov)
    trades, _ = ib.simulate_day(full, ib.rule_orb(full, 1), 10_000.0)
    assert trades[0]["fills_after_gap"] == 0
    assert ib.missing_minutes([s, full]) == 2


def test_cleaning_1m_keeps_0915_to_1529_and_drops_1530_bar():
    raw = _raw("2026-12-02", end="15:30", freq="1min")
    log = []
    [s] = ib.clean_sessions(raw, 1, log)
    assert len(s.bars) == 375 and str(s.bars["t"].iloc[-1]) == "15:29:00" and "15:30" in "\n".join(log)


def _one_m_sessions(n_days=4):
    rng = np.random.default_rng(5)
    out, prev = [], 100.0
    for d in pd.bdate_range("2026-12-02", periods=n_days):
        base = make_session(1, day=d.date(), prev_close=prev)
        bars = base.bars.copy()
        close = prev * 1.006 * np.exp(np.cumsum(rng.normal(0, 0.0008, len(bars))))
        bars["open"] = np.r_[prev * 1.006, close[:-1]]
        bars["close"] = close
        bars["high"] = np.maximum(bars["open"], close) * 1.0003
        bars["low"] = np.minimum(bars["open"], close) * 0.9997
        out.append(ib.Session(d.date(), bars, prev))
        prev = float(close[-1])
    return out


def test_slippage_stress_and_long_only_rows():
    sessions = _one_m_sessions()
    rows = pd.DataFrame(ib.rows_1m(sessions, "NIFTYBEES", True))
    assert set(rows["slip_%"]) == {0.02, 0.05}
    assert {"M1", "M2", "R3", "R4/M3"} <= set(rows["rule"])
    assert not ((rows["rule"] == "B1") & (rows["long_only"] == "yes")).any()
    key = ["rule", "filter", "long_only"]
    base = rows[rows["slip_%"] == 0.02].set_index(key)
    stress = rows[rows["slip_%"] == 0.05].set_index(key).reindex(base.index).dropna(subset=["trades"])
    traded = stress[stress["trades"] > 0].index
    assert len(traded)
    assert (stress.loc[traded, "net_Rs"] < base.loc[traded, "net_Rs"]).all()     # more slippage, less profit
    idx_rows = pd.DataFrame(ib.rows_1m(sessions, "NSEI", False))
    assert set(idx_rows["slip_%"]) == {0.02} and "M2" not in set(idx_rows["rule"])
    # direct check: 0.05% vs 0.02% per side on one trade at the same prices
    s = make_session(1)
    [a], _ = ib.simulate_day(s, [ib.Intent(+1, 0, s.at("15:15"))], 10_000.0, slip=0.0002)
    [b], _ = ib.simulate_day(s, [ib.Intent(+1, 0, s.at("15:15"))], 10_000.0, slip=0.0005)
    assert b["slippage"] == pytest.approx(a["slippage"] * 2.5 * b["qty"] / a["qty"], rel=1e-9)


def test_long_only_drops_shorts():
    s = make_session(1, price=99.9, overrides=_orb5_overrides(up=False))
    t, _ = ib.backtest([s], "M1", 1, fractional=False)
    t_lo, _ = ib.backtest([s], "M1", 1, fractional=False, long_only=True)
    assert len(t) == 1 and t["side"].iloc[0] == -1 and len(t_lo) == 0


def test_1m_filter_days_and_buy_and_hold():
    assert {date(2026, 12, d) for d in (1, 4, 8, 10, 15, 22, 24, 29)} == ib.SKIP_1M
    sessions = _one_m_sessions(2)
    bh = ib.buy_and_hold_pct(sessions)
    assert bh == pytest.approx(round(100 * (sessions[-1].bars["close"].iloc[-1] / sessions[0].bars["open"].iloc[0] - 1), 2))


@pytest.mark.parametrize("rule", ["R1", "R2", "R2b", "R4", "M1", "B1"])
def test_1m_rules_ignore_bars_after_the_entry(rule):
    rng = np.random.default_rng(3)
    base = make_session(1)
    n = len(base.bars)
    close = 100 * np.exp(np.cumsum(rng.normal(0, 0.0012, n)))
    bars = base.bars.copy()
    bars["open"] = np.r_[101.0, close[:-1]]
    bars["close"] = close
    bars["high"] = np.maximum(bars["open"], close) * 1.0005
    bars["low"] = np.minimum(bars["open"], close) * 0.9995
    if rule == "M1":                                  # make sure the 5-minute range gives a signal
        bars.loc[4, "close"] = bars.loc[0, "open"] * 1.003
        bars.loc[4, "high"] = max(bars.loc[4, "high"], bars.loc[4, "close"])
        bars.loc[5, "open"] = bars.loc[4, "close"]
    s = ib.Session(base.day, bars, 100.0)
    intents = ib.rule_fn(rule)(s, 1)
    assert intents, "test data should produce a trade"
    entry = intents[0].entry_i
    future = bars.copy()
    future.loc[entry:, ["high", "low", "close"]] *= 1.05
    future.loc[entry + 1:, "open"] *= 0.9
    again = ib.rule_fn(rule)(ib.Session(base.day, future, 100.0), 1)
    assert [(i.side, i.entry_i, i.stop, i.target) for i in again] == \
           [(i.side, i.entry_i, i.stop, i.target) for i in intents]


def test_m2_decision_uses_only_bars_up_to_signal():
    rng = np.random.default_rng(4)
    s = make_session(1)
    bars = s.bars.copy()
    close = 100 + np.cumsum(rng.normal(0, 0.05, len(bars)))
    bars["open"], bars["close"] = np.r_[100.0, close[:-1]], close
    bars["high"], bars["low"] = np.maximum(bars["open"], close) + 0.01, np.minimum(bars["open"], close) - 0.01
    bars["volume"] = rng.integers(100, 1000, len(bars)).astype(float)
    full = ib.rule_m2(ib.Session(s.day, bars, 100.0), 1)
    assert full
    k = full[0].entry_i                               # change everything from the first entry's bar on
    future = bars.copy()
    future.loc[k:, ["open", "high", "low", "close"]] *= 1.03
    again = ib.rule_m2(ib.Session(s.day, future, 100.0), 1)
    assert (again[0].side, again[0].entry_i) == (full[0].side, full[0].entry_i)
