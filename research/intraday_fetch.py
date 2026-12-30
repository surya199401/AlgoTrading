"""Download free intraday candles for Nifty / Bank Nifty from Yahoo Finance and save them as CSV.
Yahoo keeps 1m candles for the last ~30 days (at most 7 days per request), 5m and 15m candles for the
last ~60 days and 60m candles for ~730 days. 1m files are MERGED with what is already saved, so running
this regularly builds up a longer free 1-minute archive over time.
Runs on GitHub's runners (Yahoo is blocked in some sandboxes). Times are saved in IST."""
import argparse
import os
import time

import pandas as pd
import requests

HOSTS = ["https://query1.finance.yahoo.com", "https://query2.finance.yahoo.com"]
SYMBOLS = ["^NSEI", "^NSEBANK", "NIFTYBEES.NS", "BANKBEES.NS"]
# interval -> how many days back Yahoo allows (a little under its limit)
INTERVALS = {"1m": 29, "5m": 59, "15m": 59, "60m": 725}
CHUNK_DAYS = {"1m": 7}          # Yahoo refuses 1m requests longer than 7 days


def chart(symbol, interval, days, now=None):
    now = now or int(time.time())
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
            name = sym.replace("^", "").replace(".NS", "")
            path = f"{a.out}/{name}_{iv}.csv"
            try:
                step = CHUNK_DAYS.get(iv, days)
                end, parts = int(time.time()), []
                for start_back in range(0, days, step):          # newest chunk first
                    parts.append(frame(chart(sym, iv, min(step, days - start_back), end - start_back * 86400)))
                    time.sleep(0.5)
                df = pd.concat(parts)
            except Exception as e:      # noqa: BLE001
                print(f"FAILED {sym} {iv}: {e}")
                continue
            if iv in CHUNK_DAYS and os.path.exists(path):          # keep older 1m history we saved before
                old = pd.read_csv(path, index_col=0, parse_dates=True)
                df = pd.concat([old, df])
            df = df[~df.index.duplicated(keep="last")].sort_index()
            if df.empty:
                print(f"SKIPPED {sym} {iv}: Yahoo returned no candles, kept the saved file")
                continue
            if os.path.exists(path) and len(df) < 0.5 * sum(1 for _ in open(path)):
                print(f"SKIPPED {sym} {iv}: only {len(df)} candles, far fewer than saved; kept the saved file")
                continue
            df.to_csv(path)
            print(f"{sym} {iv}: {len(df)} candles {df.index[0]} -> {df.index[-1]}")
            time.sleep(1)


if __name__ == "__main__":
    main()
