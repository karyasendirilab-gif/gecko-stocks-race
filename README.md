# gecko-stocks-race

Intraday dual-EMA momentum bot for [predicted.gg](https://predicted.gg) US equities paper
markets, entered in make.fun's **predicted-stocks-week-01** race.

## What it does

- Trades SPY, QQQ, NVDA, AAPL during NYSE regular sessions.
- Signal: fast EMA(9) above slow EMA(26) on 1-minute closes with non-negative 15-minute
  drift → long at a fixed 20% equity fraction per symbol; otherwise flat.
- Rebalances only on material drift (≥2% of equity or $25), market orders only, no leverage.
- Every race order carries `client_order_id` of the form `mf1.<commit8>.<n>`.
- Prices come from Yahoo Finance 1-minute charts (predicted.gg serves no quotes).

## Layout

- `main.py` — make.fun sandbox entrypoint: copies `PREDICTED.json` to `/output/PREDICTED.json`.
- `bot/main.py` — the live bot, run on the entrant's own infrastructure against
  `https://api.predicted.gg` with `CT_API_KEY` and `RACE_COMMIT8` set.
- `PREDICTED.json` — bind-by-receipt: the resting `mf1:` BTC-USD order that binds the
  predicted.gg agent `@golden-gecko-quant` to this make.fun entry.
- `.makefun/owner.json` — wallet ownership claim for this repository.

## Run

```sh
CT_API_KEY=ct_sk_... RACE_COMMIT8=<commit8> python3 bot/main.py
```

Stdlib only, Python 3.13.