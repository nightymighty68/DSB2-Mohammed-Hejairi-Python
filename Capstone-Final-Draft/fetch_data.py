#!/usr/bin/env python3
"""
Capstone data pull — Cryptocurrency Volatility Prediction
Mohammed Hejairi

WHAT THIS DOES
    Downloads ~10 years of daily OHLCV candles for BTC, ETH, SOL, XRP and ADA
    and writes them to  crypto_ohlcv_long.csv  next to this script.

HOW TO RUN
    Open Terminal, then:

        cd ~/Desktop/Capstone-Final
        python3 fetch_data.py

    That's it. No pip install needed — this uses only the Python standard library.
    It takes about 1–2 minutes.

    If your network blocks Binance, the script automatically falls back to Bybit,
    then to OKX, then to ccxt (if you happen to have it installed).

WHEN IT FINISHES
    You'll see a summary table and the file crypto_ohlcv_long.csv in this folder.
    Upload that CSV back to the Claude conversation.
"""

import csv
import json
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

# ---------------------------------------------------------------- configuration
COINS = ["BTC", "ETH", "SOL", "XRP", "ADA"]
QUOTE = "USDT"
TIMEFRAME = "1h"          # change to "1h" for hourly (much slower, far more rows)
YEARS_BACK = 10
OUTFILE = "crypto_ohlcv_long.csv"

USER_AGENT = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) capstone-data-pull/1.0"
TIMEOUT = 30


def log(msg):
    print(msg, flush=True)


def http_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
        return json.loads(resp.read().decode())


def start_ms():
    start = datetime.now(timezone.utc) - timedelta(days=365 * YEARS_BACK)
    return int(start.timestamp() * 1000)


# ------------------------------------------------------------------- providers
# Each provider returns a list of rows: [open_time_ms, open, high, low, close, volume]

def fetch_binance(coin, timeframe, since):
    """Binance spot klines. Pages forward 1000 candles at a time."""
    symbol = f"{coin}{QUOTE}"
    out, cursor = [], since
    while True:
        url = (f"https://api.binance.com/api/v3/klines?symbol={symbol}"
               f"&interval={timeframe}&startTime={cursor}&limit=1000")
        batch = http_json(url)
        if not batch:
            break
        out += [[int(r[0]), float(r[1]), float(r[2]), float(r[3]), float(r[4]), float(r[5])]
                for r in batch]
        if len(batch) < 1000:
            break
        cursor = int(batch[-1][0]) + 1
        time.sleep(0.25)
    return out


def fetch_bybit(coin, timeframe, since):
    """Bybit v5 spot kline. Returns newest-first, so each page is reversed."""
    interval = {"1d": "D", "1h": "60"}[timeframe]
    symbol = f"{coin}{QUOTE}"
    step = {"1d": 86_400_000, "1h": 3_600_000}[timeframe]
    out, cursor = [], since
    now = int(datetime.now(timezone.utc).timestamp() * 1000)
    while cursor < now:
        url = (f"https://api.bybit.com/v5/market/kline?category=spot&symbol={symbol}"
               f"&interval={interval}&start={cursor}&limit=1000")
        payload = http_json(url)
        rows = payload.get("result", {}).get("list", [])
        if not rows:
            break
        rows = list(reversed(rows))
        out += [[int(r[0]), float(r[1]), float(r[2]), float(r[3]), float(r[4]), float(r[5])]
                for r in rows]
        cursor = int(rows[-1][0]) + step
        if len(rows) < 1000:
            break
        time.sleep(0.25)
    return out


def fetch_okx(coin, timeframe, since):
    """OKX history candles. Pages BACKWARDS from now, 100 at a time."""
    bar = {"1d": "1D", "1h": "1H"}[timeframe]
    inst = f"{coin}-{QUOTE}"
    out = []
    cursor = int(datetime.now(timezone.utc).timestamp() * 1000)
    while cursor > since:
        url = (f"https://www.okx.com/api/v5/market/history-candles?instId={inst}"
               f"&bar={bar}&after={cursor}&limit=100")
        payload = http_json(url)
        rows = payload.get("data", [])
        if not rows:
            break
        out += [[int(r[0]), float(r[1]), float(r[2]), float(r[3]), float(r[4]), float(r[5])]
                for r in rows]
        cursor = int(rows[-1][0]) - 1
        time.sleep(0.25)
    return sorted(out, key=lambda r: r[0])


def fetch_ccxt(coin, timeframe, since):
    """Generic fallback if the user happens to have ccxt installed."""
    import ccxt
    for name in ("binance", "bybit", "okx", "kucoin", "kraken", "coinbase"):
        try:
            ex = getattr(ccxt, name)()
            symbol = f"{coin}/{QUOTE}"
            if symbol not in ex.load_markets():
                symbol = f"{coin}/USD"
                if symbol not in ex.markets:
                    continue
            out, cursor = [], since
            while True:
                batch = ex.fetch_ohlcv(symbol, timeframe=timeframe, since=cursor, limit=1000)
                if not batch:
                    break
                out += [[int(r[0]), float(r[1]), float(r[2]), float(r[3]),
                         float(r[4]), float(r[5])] for r in batch]
                if len(batch) < 1000:
                    break
                cursor = int(batch[-1][0]) + 1
                time.sleep(ex.rateLimit / 1000)
            if out:
                log(f"      (via ccxt/{name})")
                return out
        except Exception:
            continue
    return []


PROVIDERS = [
    ("Binance", fetch_binance),
    ("Bybit", fetch_bybit),
    ("OKX", fetch_okx),
    ("ccxt", fetch_ccxt),
]


# ------------------------------------------------------------------------ main
def main():
    since = start_ms()
    log(f"Capstone data pull — {len(COINS)} coins, {TIMEFRAME} candles, "
        f"~{YEARS_BACK} years back\n")

    # Pick the first provider that can actually reach the network for BTC.
    provider_name, provider_fn = None, None
    for name, fn in PROVIDERS:
        log(f"Trying {name} ...")
        try:
            probe = fn("BTC", TIMEFRAME, since)
            if probe:
                provider_name, provider_fn = name, fn
                log(f"  -> {name} works ({len(probe)} BTC candles)\n")
                break
            log(f"  -> {name} returned nothing")
        except Exception as exc:
            log(f"  -> {name} unavailable ({type(exc).__name__}: {exc})")

    if provider_fn is None:
        log("\nERROR: no data provider was reachable from this machine.")
        log("Check that you are on a normal internet connection (not a corporate VPN)")
        log("and try again. If you are behind a firewall, try a phone hotspot.")
        sys.exit(1)

    rows, summary = [], []
    for coin in COINS:
        log(f"Downloading {coin} ...")
        try:
            candles = provider_fn(coin, TIMEFRAME, since)
        except Exception as exc:
            log(f"  FAILED for {coin}: {exc}")
            continue

        # De-duplicate on timestamp (paging boundaries can overlap) and sort
        seen, clean = set(), []
        for c in sorted(candles, key=lambda r: r[0]):
            if c[0] in seen:
                continue
            seen.add(c[0])
            clean.append(c)

        for ts, o, h, l, cl, v in clean:
            dt = datetime.fromtimestamp(ts / 1000, tz=timezone.utc)
            rows.append({
                "Date": dt.strftime("%Y-%m-%d %H:%M:%S"),
                "Open": o, "High": h, "Low": l, "Close": cl, "Volume": v,
                "Ticker": f"{coin}/{QUOTE}",
            })

        if clean:
            first = datetime.fromtimestamp(clean[0][0] / 1000, tz=timezone.utc).date()
            last = datetime.fromtimestamp(clean[-1][0] / 1000, tz=timezone.utc).date()
            summary.append((coin, len(clean), first, last))
            log(f"  {len(clean)} candles   {first} -> {last}")

    if not rows:
        log("\nERROR: no data downloaded.")
        sys.exit(1)

    with open(OUTFILE, "w", newline="") as f:
        writer = csv.DictWriter(
            f, fieldnames=["Date", "Open", "High", "Low", "Close", "Volume", "Ticker"])
        writer.writeheader()
        writer.writerows(rows)

    log("\n" + "=" * 58)
    log(f"Source: {provider_name}")
    log(f"{'Coin':<6}{'Rows':>8}   {'From':<12}{'To':<12}")
    for coin, n, first, last in summary:
        log(f"{coin:<6}{n:>8}   {str(first):<12}{str(last):<12}")
    log("-" * 58)
    log(f"TOTAL {len(rows):>8} rows written to {OUTFILE}")
    log("=" * 58)
    log("\nDone. Upload crypto_ohlcv_long.csv back to the Claude conversation.")


if __name__ == "__main__":
    main()
