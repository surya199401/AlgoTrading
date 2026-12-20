import json
from trader import data, paper
from trader.costs import CryptoCosts
from trader.risk import RiskLimits
from trader.strategy import EmaCross


def test_once_runs_catch_up_and_keep_state(tmp_path, monkeypatch):
    bars = data.synthetic(400, freq="15min")
    feed = {"n": 300}
    monkeypatch.setattr(paper, "latest_binance", lambda s, i: bars.iloc[:feed["n"]])
    run = lambda: paper.run("TEST", "15m", EmaCross(), CryptoCosts(), RiskLimits(), 100.0,
                            state_dir=str(tmp_path), once=True)
    run()
    state = json.load(open(tmp_path / "TEST_ema_cross_20_50.json"))
    assert state["last_bar"] == str(bars.index[299]) and state["day"]

    feed["n"] = 310                      # a late run: 10 new candles arrived
    run()
    state = json.load(open(tmp_path / "TEST_ema_cross_20_50.json"))
    assert state["last_bar"] == str(bars.index[309])

    run()                                # nothing new: state unchanged
    assert json.load(open(tmp_path / "TEST_ema_cross_20_50.json")) == state


def test_data_problem_detects_gaps_short_and_stale():
    import pandas as pd
    import trader.paper as paper
    from trader import data
    bars = data.synthetic(n=50, freq="4h")
    assert paper._data_problem(bars, "4h", None) == ""
    assert "gap" in paper._data_problem(bars.drop(bars.index[20]), "4h", None)
    paper.CHECK_STALE = True
    try:
        assert "stale" in paper._data_problem(bars, "4h", None)
    finally:
        paper.CHECK_STALE = False
