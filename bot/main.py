"""Golden Gecko Momentum — live trading bot untuk bounty predicted-stocks-week-01.

Strategi: dual-EMA 9/26 pada close 1-menit. Data OHLC diambil dari Yahoo
Finance chart API (query1.finance.yahoo.com). Sinyal:

  - LONG  : EMA9 > EMA26 DAN drift 15-menit positif (close terakhir >
            close 15 candle sebelumnya)
  - FLAT  : kondisi di atas tidak terpenuhi

Sizing: fraksi tetap dari equity per simbol (POSITION_FRACTION * equity /
harga), order dikirim ke POST https://api.predicted.gg/v1/orders dengan
header x-api-key dari environment PREDICTED_API_KEY.

Stdlib-only: tidak ada dependensi eksternal.
"""

from __future__ import annotations

import json
import logging
import os
import time
import urllib.error
import urllib.request
from pathlib import Path

# --------------------------------------------------------------------------
# Konfigurasi
# --------------------------------------------------------------------------

SYMBOLS = ["SPY", "QQQ", "NVDA", "AAPL"]

EMA_FAST = 9
EMA_SLOW = 26
DRIFT_WINDOW = 15          # jendela drift dalam menit (1 candle = 1 menit)
POLL_INTERVAL_S = 60       # jeda antar siklus polling
HTTP_TIMEOUT_S = 10        # timeout urllib (detik)
RETRY_ATTEMPTS = 4         # maksimum percobaan per request
RETRY_BASE_DELAY_S = 2.0   # backoff eksponensial: delay * 2 per retry

POSITION_FRACTION = 0.25   # fraksi equity per simbol
DEFAULT_EQUITY_USDC = 100.0  # bounty $100 USDC; override via env PREDICTED_EQUITY

ORDER_ENDPOINT = "https://api.predicted.gg/v1/orders"
YAHOO_CHART_URL = (
    "https://query1.finance.yahoo.com/v8/finance/chart/{sym}"
    "?interval=1m&range=1d"
)
USER_AGENT = "golden-gecko-momentum/2.0 (+predicted.gg bounty)"

ORDER_ID_PREFIX = "mf1.41bf35a0"
STATE_FILE = Path(__file__).resolve().parent.parent / "state.json"

# --------------------------------------------------------------------------
# Logging (stderr, ber-timestamp)
# --------------------------------------------------------------------------

log = logging.getLogger("gecko")
if not log.handlers:
    _handler = logging.StreamHandler()
    _handler.setFormatter(
        logging.Formatter("%(asctime)s %(levelname)s %(message)s", "%Y-%m-%dT%H:%M:%S%z")
    )
    log.addHandler(_handler)
log.setLevel(logging.INFO)

# --------------------------------------------------------------------------
# State: posisi in-memory + persistensi file json
# --------------------------------------------------------------------------


class BotState:
    """Posisi terbuka per simbol + counter client_order_id, di-persist ke disk."""

    def __init__(self, path: Path = STATE_FILE) -> None:
        self.path = path
        self.positions: dict[str, dict] = {}   # sym -> {side, qty, entry_price, ts}
        self.order_seq: int = 0
        self._load()

    def _load(self) -> None:
        try:
            with open(self.path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            self.positions = data.get("positions", {})
            self.order_seq = int(data.get("order_seq", 0))
            log.info("state dimuat dari %s (%d posisi, seq=%d)",
                     self.path, len(self.positions), self.order_seq)
        except FileNotFoundError:
            log.info("state.json belum ada, mulai dari awal")
        except (json.JSONDecodeError, OSError) as exc:
            log.warning("state.json tidak valid (%s), mulai dari awal", exc)

    def save(self) -> None:
        payload = {"positions": self.positions, "order_seq": self.order_seq}
        try:
            with open(self.path, "w", encoding="utf-8") as fh:
                json.dump(payload, fh, indent=2)
        except OSError as exc:
            log.error("gagal menyimpan state: %s", exc)

    def next_order_id(self) -> str:
        self.order_seq += 1
        return f"{ORDER_ID_PREFIX}.{self.order_seq}"


# --------------------------------------------------------------------------
# Data: close 1-menit dari Yahoo Finance
# --------------------------------------------------------------------------


def fetch_closes(symbol: str) -> list[float]:
    """Ambil daftar close 1-menit (terbaru) untuk `symbol` dari Yahoo chart API."""
    url = YAHOO_CHART_URL.format(sym=symbol)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=HTTP_TIMEOUT_S) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    chart = payload["chart"]["result"][0]
    closes = chart["indicators"]["quote"][0]["close"]
    return [float(c) for c in closes if c is not None]


# --------------------------------------------------------------------------
# Indikator
# --------------------------------------------------------------------------


def ema(values: list[float], period: int) -> float | None:
    """EMA dengan seed = SMA(period) pertama."""
    if len(values) < period:
        return None
    k = 2.0 / (period + 1.0)
    e = sum(values[:period]) / period
    for v in values[period:]:
        e = v * k + e * (1.0 - k)
    return e


def drift_positive(closes: list[float], window: int = DRIFT_WINDOW) -> bool:
    """Drift 15-menit positif: close terakhir lebih tinggi dari close `window` candle lalu."""
    if len(closes) <= window:
        return False
    return closes[-1] > closes[-1 - window]


def signal(closes: list[float]) -> str:
    """'long' jika EMA9 > EMA26 dan drift 15-menit positif, selain itu 'flat'."""
    fast = ema(closes, EMA_FAST)
    slow = ema(closes, EMA_SLOW)
    if fast is None or slow is None:
        return "flat"
    if fast > slow and drift_positive(closes):
        return "long"
    return "flat"


# --------------------------------------------------------------------------
# HTTP dengan retry + backoff
# --------------------------------------------------------------------------


def http_json(req: urllib.request.Request) -> dict:
    """Jalankan request dengan retry + backoff eksponensial untuk HTTPError/timeout."""
    delay = RETRY_BASE_DELAY_S
    for attempt in range(1, RETRY_ATTEMPTS + 1):
        try:
            with urllib.request.urlopen(req, timeout=HTTP_TIMEOUT_S) as resp:
                body = resp.read().decode("utf-8")
                return json.loads(body) if body else {}
        except urllib.error.HTTPError as exc:
            retryable = exc.code >= 500 or exc.code == 429
            log.warning("HTTP %s pada %s (percobaan %d/%d)",
                        exc.code, req.full_url, attempt, RETRY_ATTEMPTS)
            if not retryable:
                raise
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            log.warning("error jaringan %s pada %s (percobaan %d/%d)",
                        exc, req.full_url, attempt, RETRY_ATTEMPTS)
        if attempt < RETRY_ATTEMPTS:
            time.sleep(delay)
            delay *= 2.0
    raise RuntimeError(f"memberikan setelah {RETRY_ATTEMPTS} percobaan: {req.full_url}")


# --------------------------------------------------------------------------
# Order
# --------------------------------------------------------------------------


def place_order(api_key: str, state: BotState, symbol: str, side: str,
                qty: int, ref_price: float) -> dict | None:
    """Kirim order market ke predicted.gg; return respons API atau None."""
    if qty <= 0:
        log.info("%s: qty 0 (equity terlalu kecil untuk harga %.2f), skip", symbol, ref_price)
        return None
    order_id = state.next_order_id()
    payload = json.dumps({
        "client_order_id": order_id,
        "symbol": symbol,
        "side": side,
        "type": "market",
        "quantity": qty,
        "reference_price": round(ref_price, 4),
    }).encode("utf-8")
    req = urllib.request.Request(
        ORDER_ENDPOINT,
        data=payload,
        method="POST",
        headers={
            "x-api-key": api_key,
            "Content-Type": "application/json",
            "User-Agent": USER_AGENT,
        },
    )
    try:
        result = http_json(req)
    except RuntimeError as exc:
        log.error("order %s gagal permanen: %s", order_id, exc)
        return None
    log.info("order %s OK: %s %s x%d @ ~%.2f", order_id, side.upper(), symbol, qty, ref_price)
    return result


def size_position(equity_usdc: float, price: float) -> int:
    """Jumlah unit: fraksi tetap equity dibagi harga (dibulatkan ke bawah)."""
    if price <= 0:
        return 0
    return int((POSITION_FRACTION * equity_usdc) / price)


# --------------------------------------------------------------------------
# Siklus utama
# --------------------------------------------------------------------------


def equity_usdc() -> float:
    try:
        return float(os.environ.get("PREDICTED_EQUITY", DEFAULT_EQUITY_USDC))
    except ValueError:
        return DEFAULT_EQUITY_USDC


def run_cycle(api_key: str, state: BotState) -> None:
    """Satu siklus: evaluasi semua simbol dan sinkronkan posisi."""
    for symbol in SYMBOLS:
        try:
            closes = fetch_closes(symbol)
        except Exception as exc:  # noqa: BLE001 — loop harus tetap hidup
            log.error("%s: gagal ambil data: %s", symbol, exc)
            continue
        if not closes:
            log.warning("%s: tidak ada data close", symbol)
            continue

        price = closes[-1]
        sig = signal(closes)
        current = state.positions.get(symbol, {}).get("side", "flat")

        if sig == "long" and current != "long":
            qty = size_position(equity_usdc(), price)
            if place_order(api_key, state, symbol, "buy", qty, price) is not None:
                state.positions[symbol] = {
                    "side": "long", "qty": qty, "entry_price": price,
                    "ts": int(time.time()),
                }
                state.save()
        elif sig == "flat" and current == "long":
            qty = state.positions[symbol].get("qty", 0)
            if place_order(api_key, state, symbol, "sell", qty, price) is not None:
                state.positions[symbol] = {
                    "side": "flat", "qty": 0, "exit_price": price,
                    "ts": int(time.time()),
                }
                state.save()


def run_live() -> int:
    api_key = os.environ.get("PREDICTED_API_KEY", "")
    if not api_key:
        log.error("PREDICTED_API_KEY tidak diset — keluar")
        return 1
    log.info("mulai live: symbols=%s ema=%d/%d poll=%ds equity=%.2f USDC",
             ",".join(SYMBOLS), EMA_FAST, EMA_SLOW, POLL_INTERVAL_S, equity_usdc())
    state = BotState()
    while True:
        try:
            run_cycle(api_key, state)
        except KeyboardInterrupt:
            log.info("interrupt, state disimpan")
            state.save()
            return 0
        except Exception as exc:  # noqa: BLE001 — jangan mati karena satu siklus
            log.error("siklus error: %s", exc)
        time.sleep(POLL_INTERVAL_S)


# --------------------------------------------------------------------------
# Selftest (dipanggil dari main.py)
# --------------------------------------------------------------------------


def selftest() -> int:
    problems: list[str] = []

    # import & config
    for name, val in [("SYMBOLS", SYMBOLS), ("EMA_FAST", EMA_FAST),
                      ("EMA_SLOW", EMA_SLOW), ("ORDER_ENDPOINT", ORDER_ENDPOINT)]:
        if not val:
            problems.append(f"config {name} kosong")
    if EMA_FAST >= EMA_SLOW:
        problems.append("EMA_FAST harus < EMA_SLOW")

    # env
    if os.environ.get("PREDICTED_API_KEY"):
        log.info("env PREDICTED_API_KEY: ada")
    else:
        log.warning("env PREDICTED_API_KEY: KOSONG (live butuh key; selftest tetap OK)")

    # sanity indikator
    sample = [float(i) for i in range(1, 60)]
    if ema(sample, EMA_FAST) is None or ema(sample, EMA_SLOW) is None:
        problems.append("ema() gagal pada data contoh")
    if signal(sample) != "long":
        problems.append("signal() harus 'long' pada seri naik")

    if problems:
        for p in problems:
            log.error("selftest: %s", p)
        return 1
    log.info("config OK, indikator OK")
    return 0