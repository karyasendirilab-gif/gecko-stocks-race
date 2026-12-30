# Changelog

## v2.0.0 — rewrite from scratch

- Tulis ulang seluruh source: `bot/main.py` (dual-EMA 9/26 pada close 1-menit
  dari Yahoo Finance), entrypoint `main.py` dengan `--selftest`, manifest
  `PREDICTED.json`, README dengan badge make.fun.
- Order via POST `https://api.predicted.gg/v1/orders`, client_order_id
  `mf1.41bf35a0.<n>` urut, retry + backoff, state posisi in-memory + `state.json`.

## v1.0.0 — initial

- Setup awal repo untuk bounty predicted-stocks-week-01.