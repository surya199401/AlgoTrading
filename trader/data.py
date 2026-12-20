"""Price data: Binance public candles (no API key needed), CSV files, or synthetic data for tests.
Every loader returns a DataFrame indexed by UTC time with open/high/low/close/volume columns."""
import os
import time
import numpy as np
import pandas as pd
import requests

# api.binance.com refuses some regions (e.g. US servers such as GitHub Actions runners, HTTP 451).
# data-api.binance.vision is Binance's public market-data-only mirror and serves the same candles.
BINANCE_HOSTS = [h for h in os.environ.get("BINANCE_HOSTS", "").split(",") if h] or [
    "https://api.binance.com", "https://data-api.binance.vision"]
BINANCE = BINANCE_HOSTS[0] + "/api/v3/klines"
COLS = ["open", "high", "low", "close", "volume"]


def fetch_binance(symbol: str = "BTCUSDT", interval: str = "1h", days: int = 365) -> pd.DataFrame:
    """Download past candles from Binance's public market-data endpoint."""
    end = int(time.time() * 1000)
    start = end - days * 86_400_000
    rows = []
    while start < end:
        r = _klines({"symbol": symbol, "interval": interval, "startTime": start, "limit": 1000})
        batch = r.json()
        if not batch:
            break
        rows += batch
        start = batch[-1][0] + 1
        time.sleep(0.2)
    df = pd.DataFrame([row[:6] for row in rows], columns=["time"] + COLS)
    df["time"] = pd.to_datetime(df["time"], unit="ms", utc=True)
    df[COLS] = df[COLS].astype(float)
    return df.set_index("time").drop_duplicates()


def _klines(params: dict) -> requests.Response:
    """GET candles from the first Binance host that answers."""
    err = None
    for host in BINANCE_HOSTS:
        try:
            r = requests.get(host + "/api/v3/klines", params=params, timeout=20)
            if r.status_code in (403, 451):          # region block: try the next host
                err = requests.HTTPError(f"{host} returned {r.status_code}")
                continue
            r.raise_for_status()
            return r
        except requests.RequestException as e:
            err = e
    raise err


def latest_binance(symbol: str, interval: str, limit: int = 300) -> pd.DataFrame:
    """Most recent closed candles (drops the still-forming last candle).
    Binance returns at most 1000 candles per request, so a larger `limit` is fetched in pages, walking
    back in time with endTime. limit <= 999 is a single request, exactly as before."""
    need, rows, end = limit + 1, [], None
    while len(rows) < need:
        params = {"symbol": symbol, "interval": interval, "limit": min(1000, need - len(rows))}
        if end is not None:
            params["endTime"] = end
        batch = _klines(params).json()
        if not batch:
            break
        rows = batch + rows
        end = batch[0][0] - 1                     # next page ends just before this page's first candle
        if len(batch) < params["limit"]:          # no older candles
            break
    df = pd.DataFrame([row[:6] for row in rows], columns=["time"] + COLS)
    df["time"] = pd.to_datetime(df["time"], unit="ms", utc=True)
    df[COLS] = df[COLS].astype(float)
    df = df.set_index("time")
    return df[~df.index.duplicated()].sort_index().iloc[:-1]


def load_csv(path: str) -> pd.DataFrame:
    """CSV with a date/time column plus open, high, low, close (volume optional).
    Works with Zerodha Kite historical exports or any OHLC download."""
    df = pd.read_csv(path)
    df.columns = [c.strip().lower() for c in df.columns]
    tcol = next(c for c in ("time", "date", "datetime", "timestamp") if c in df.columns)
    df[tcol] = pd.to_datetime(df[tcol], utc=True)
    if "volume" not in df.columns:
        df["volume"] = 0.0
    return df.set_index(tcol).sort_index()[COLS].astype(float)


FEAR_GREED_URL = "https://api.alternative.me/fng/"


def _fear_greed_series(pairs) -> pd.Series:
    """(UTC day, value) pairs -> Series indexed by UTC midnight Timestamps."""
    s = pd.Series({pd.Timestamp(d, tz="UTC").normalize(): float(v) for d, v in pairs}, dtype=float)
    return s.sort_index()


def load_fear_greed(path: str = "data/fear_greed.csv") -> pd.Series:
    """Crypto Fear & Greed history saved from alternative.me (rows "dd-mm-yyyy,value,class";
    other lines, e.g. the JSON-ish header and footer, are skipped)."""
    import re
    pat = re.compile(r"^\s*(\d{2})-(\d{2})-(\d{4}),(\d+),")
    pairs = []
    with open(path) as f:
        for line in f:
            m = pat.match(line)
            if m:
                dd, mm, yyyy, v = m.groups()
                pairs.append((f"{yyyy}-{mm}-{dd}", int(v)))
    return _fear_greed_series(pairs)


def fetch_fear_greed(limit: int = 2, log=print) -> pd.Series:
    """Latest Crypto Fear & Greed values from alternative.me (free, no key). On any error returns an
    empty Series, which makes the guard block new shorts (fail safe), and logs why."""
    try:
        r = requests.get(FEAR_GREED_URL, params={"limit": limit, "format": "json"}, timeout=20)
        r.raise_for_status()
        rows = r.json()["data"]
        return _fear_greed_series(
            (pd.Timestamp(int(row["timestamp"]), unit="s", tz="UTC").strftime("%Y-%m-%d"), int(row["value"]))
            for row in rows)
    except Exception as e:                       # noqa: BLE001 - any failure means "no data"
        log(f"Fear & Greed fetch failed ({e!r}): no new shorts this run")
        return pd.Series(dtype=float)


def synthetic(n: int = 2000, seed: int = 7, start_price: float = 100.0, freq: str = "1h") -> pd.DataFrame:
    """Random-walk prices for tests and demos. Not real market data."""
    rng = np.random.default_rng(seed)
    rets = rng.normal(0.0001, 0.01, n)
    close = start_price * np.exp(np.cumsum(rets))
    open_ = np.r_[start_price, close[:-1]]
    spread = np.abs(rng.normal(0, 0.004, n)) * close
    idx = pd.date_range("2025-01-01", periods=n, freq=freq, tz="UTC")
    return pd.DataFrame({"open": open_, "high": np.maximum(open_, close) + spread,
                         "low": np.minimum(open_, close) - spread, "close": close,
                         "volume": rng.uniform(1, 10, n)}, index=idx)


def resample(bars: pd.DataFrame, rule: str) -> pd.DataFrame:
    """Combine candles into longer ones, e.g. rule="4h" turns 15m candles into 4h candles
    (open first, high max, low min, close last, volume sum). Candles are labelled by their start time,
    aligned to 00:00 UTC; empty periods are dropped."""
    out = bars.resample(rule, label="left", closed="left").agg(
        {"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"})
    return out.dropna(subset=["open", "close"])
