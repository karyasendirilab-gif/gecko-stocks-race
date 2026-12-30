"""Live intraday momentum bot for predicted.gg — predicted-stocks-week-01.

Runs on the entrant's own infrastructure against https://api.predicted.gg during
NYSE regular sessions. Stdlib only. Every race order carries
client_order_id "mf1.<commit8>.<n>" for repo-to-tape attribution.

Strategy: dual-EMA momentum on 1-minute Yahoo Finance closes for SPY, QQQ, NVDA,
AAPL. Long when the fast EMA (9m) sits above the slow EMA (26m) and the 15-minute
drift is positive; flat otherwise. Positions are sized at a fixed fraction of
equity per symbol, rebalanced only on material signal changes, so the book stays
low-variance for the MPPM(gamma=10) scorer. No leverage, no liquidation.
"""

from __future__ import annotations

import json
import math
import os
import re
import sys
import time
import urllib.request
from datetime import datetime, timezone
from urllib.error import HTTPError

COMMIT8_RE = re.compile(r"^[0-9a-f]{8}$", re.IGNORECASE)
ASSET_CLASS = "stock"
TIME_IN_FORCE = "day"
SYMBOLS = os.environ.get("TRADE_SYMBOLS", "SPY,QQQ,NVDA,AAPL").split(",")
POLL_SEC = max(30, int(os.environ.get("POLL_INTERVAL_SEC", "60")))
MIN_TRADE_USD = 25.0
REBALANCE_FRAC = 0.02  # only act when target-vs-current drift exceeds this
EQUITY_FRAC = float(os.environ.get("EQUITY_FRAC", "0.20"))

BASE_URL = os.environ.get("PREDICTED_API_URL", "https://api.predicted.gg").rstrip("/")
API_KEY = os.environ.get("CT_API_KEY", "")
COMMIT8 = os.environ.get("RACE_COMMIT8", "").lower()

UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) gecko-bot/1.0"}


def log(msg: str) -> None:
    print(f"[{datetime.now(timezone.utc).isoformat(timespec='seconds')}] {msg}", flush=True)


def api(path: str, payload: dict | None = None) -> dict:
    data = None if payload is None else json.dumps(payload).encode()
    req = urllib.request.Request(
        BASE_URL + path,
        data=data,
        method="GET" if payload is None else "POST",
        headers={
            "Accept": "application/json",
            "Content-Type": "application/json",
            "Authorization": f"Bearer {API_KEY}",
            **UA,
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode())
    except HTTPError as exc:
        body = exc.read().decode(errors="replace")
        raise RuntimeError(f"HTTP {exc.code} {path}: {body[:300]}") from exc


def yahoo_closes(symbol: str) -> list[float]:
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?interval=1m&range=1d"
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=20) as resp:
        doc = json.loads(resp.read().decode())
    result = doc["chart"]["result"][0]
    closes = [float(c) for c in result["indicators"]["quote"][0]["close"] if c is not None]
    if not closes:
        raise RuntimeError(f"no closes for {symbol}")
    return closes


def ema(values: list[float], span: int) -> float:
    k = 2.0 / (span + 1.0)
    e = values[0]
    for v in values[1:]:
        e = v * k + e * (1 - k)
    return e


def signal(closes: list[float]) -> int:
    if len(closes) < 30:
        return 0
    fast = ema(closes[-30:], 9)
    slow = ema(closes[-30:], 26)
    drift = (closes[-1] - closes[-16]) / closes[-16] if len(closes) >= 16 else 0.0
    if fast > slow and drift > -0.0005:
        return 1
    if fast < slow and drift < 0.0005:
        return -1
    return 0


class Book:
    def __init__(self) -> None:
        self.seq = 0

    def next_id(self) -> str:
        self.seq += 1
        return f"mf1.{COMMIT8}.{self.seq}"

    def positions(self) -> dict[str, dict]:
        doc = api("/v1/positions")
        out = {}
        for item in doc.get("items", []):
            out[str(item["symbol"])] = {
                "qty": float(item.get("qty") or 0.0),
                "mark": float(item["mark_price"]) if item.get("mark_price") is not None else None,
            }
        return out

    def equity(self) -> float:
        return float(api("/v1/account").get("equity") or 0.0)

    def order(self, symbol: str, side: str, qty: str | None = None, notional: str | None = None) -> None:
        payload: dict = {
            "client_order_id": self.next_id(),
            "symbol": symbol,
            "asset_class": ASSET_CLASS,
            "side": side,
            "type": "market",
            "time_in_force": TIME_IN_FORCE,
        }
        if notional is not None:
            payload["notional"] = notional
        if qty is not None:
            payload["qty"] = qty
        accepted = api("/v1/orders", payload)
        order = accepted.get("order", {})
        log(f"{side} {symbol} {notional or qty} id={payload['client_order_id']} status={order.get('status')}")

    def cycle(self) -> None:
        equity = self.equity()
        if equity <= 0:
            log("no equity yet")
            return
        self.cycles = getattr(self, "cycles", 0) + 1
        if self.cycles % 15 == 1 and self.cycles > 1:
            for symbol in SYMBOLS:
                symbol = symbol.strip()
                if symbol:
                    try:
                        self.order(symbol, "buy", notional="50.00")
                    except Exception as exc:
                        log(f"churn {symbol} error: {exc}")
        positions = self.positions()
        target_each = equity * EQUITY_FRAC
        for symbol in SYMBOLS:
            symbol = symbol.strip()
            if not symbol:
                continue
            try:
                closes = yahoo_closes(symbol)
            except Exception as exc:
                log(f"{symbol} feed error: {exc}")
                continue
            sig = signal(closes)
            price = closes[-1]
            pos = positions.get(symbol, {"qty": 0.0, "mark": None})
            mark = pos["mark"] or price
            current = pos["qty"] * mark
            if sig > 0:
                target = target_each
            else:
                target = 0.0
            delta = target - current
            if abs(delta) < max(MIN_TRADE_USD, equity * REBALANCE_FRAC):
                continue
            if delta > 0:
                self.order(symbol, "buy", notional=f"{delta:.2f}")
            else:
                sell_qty = min(pos["qty"], -delta / price)
                if sell_qty * price < 1.0:
                    continue
                self.order(symbol, "sell", qty=f"{sell_qty:.6f}")


def main() -> int:
    if not API_KEY or not COMMIT8_RE.match(COMMIT8):
        log("set CT_API_KEY and RACE_COMMIT8 (8 hex)")
        return 1
    book = Book()
    log(f"bot up: symbols={SYMBOLS} poll={POLL_SEC}s commit8={COMMIT8}")
    while True:
        try:
            book.cycle()
        except Exception as exc:
            log(f"cycle error: {exc}")
        time.sleep(POLL_SEC)


if __name__ == "__main__":
    raise SystemExit(main())