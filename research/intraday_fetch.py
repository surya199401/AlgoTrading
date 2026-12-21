"""Download free intraday candles for Nifty / Bank Nifty from Yahoo Finance and save them as CSV.
Yahoo keeps 5m and 15m candles for the last ~60 days and 60m candles for ~730 days.
Runs on GitHub's runners (Yahoo is blocked in some sandboxes). Times are saved in IST."""
import argparse
import os
import time

import pandas as pd
import requests

HOSTS = ["https://query1.finance.yahoo.com", "https://query2.finance.yahoo.com"]
SYMBOLS = ["^NSEI", "^NSEBANK", "NIFTYBEES.NS", "BANKBEES.NS"]
# interval -> how many days back Yahoo allows (a little under its limit)
INTERVALS = {"5m": 59, "15m": 59, "60m": 725}


def chart(symbol, interval, days):
    now = int(time.time())
    err = None
    for host in HOSTS:
        for attempt in range(3):
            try:
                r = requests.get(f"{host}/v8/finance/chart/{symbol}", timeout=30,
                                 params={"interval": interval, "period1": now - days * 86400,
                                         "period2": now, "includePrePost": "false"},
                                 headers={"User-Agent": "Mozilla/5.0 (paper-trading research bot)"})
                if r.status_code == 429:
                    time.sleep(5 * (attempt + 1))
                    continue
                r.raise_for_status()
                return r.json()["chart"]["result"][0]
            except Exception as e:      # noqa: BLE001 - try the next host
                err = e
                break
    raise RuntimeError(f"{symbol} {interval}: {err}")


def frame(res):
    q = res["indicators"]["quote"][0]
    idx = pd.to_datetime(res["timestamp"], unit="s", utc=True).tz_convert("Asia/Kolkata").tz_localize(None)
    df = pd.DataFrame({c: q.get(c) for c in ["open", "high", "low", "close", "volume"]}, index=idx)
    df.index.name = "time_ist"
    df["volume"] = df["volume"].fillna(0)
    df = df.dropna(subset=["open", "high", "low", "close"])
    df = df[(df[["open", "high", "low", "close"]] > 0).all(axis=1)]
    return df[~df.index.duplicated(keep="last")].sort_index()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="research/intraday/data")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    for sym in SYMBOLS:
        for iv, days in INTERVALS.items():
            try:
                df = frame(chart(sym, iv, days))
            except Exception as e:      # noqa: BLE001
                print(f"FAILED {sym} {iv}: {e}")
                continue
            name = sym.replace("^", "").replace(".NS", "")
            df.to_csv(f"{a.out}/{name}_{iv}.csv")
            print(f"{sym} {iv}: {len(df)} candles {df.index[0]} -> {df.index[-1]}")
            time.sleep(1)


if __name__ == "__main__":
    main()
