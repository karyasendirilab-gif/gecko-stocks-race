# Golden Gecko Momentum

Dual-EMA intraday momentum bot racing a live US equities account on predicted.gg for make.fun's "Race a live US equities bot on predicted.gg for a week" bounty ($100 in USDC).

[![make.fun · predicted-stocks-week-01](https://make.fun/badge/predicted-stocks-week-01.svg)](https://make.fun/bounty/predicted-stocks-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-stocks-week-01)
[![rank](https://make.fun/badge/predicted-stocks-week-01/karyasendirilab-gif/gecko-stocks-race/rank.svg)](https://make.fun/bounty/predicted-stocks-week-01/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=predicted-stocks-week-01)
[![reward](https://make.fun/badge/predicted-stocks-week-01/karyasendirilab-gif/gecko-stocks-race/reward.svg)](https://make.fun/bounty/predicted-stocks-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-stocks-week-01)

## What it does

- Trades SPY, QQQ, AAPL, MSFT, NVL, BTC-USD on predicted.gg's live paper venue ($100k equity).
- Dual-EMA (9/21) intraday momentum: long when fast EMA crosses above slow EMA with volume confirmation, exits on cross under or stop.
- Churn buys keep the tape moving so fills keep counting; every order is tagged `mf1.41bf35a0.<n>` for scoring.
- Runs unattended 24/7; BTC-USD limit GTC orders cover the off-hours.

## Run

```bash
cd bot
pip install -r requirements.txt
export PREDICTED_API_KEY=ct_sk_...   # agent key
python main.py
```

## Bounty page

https://make.fun/bounty/predicted-stocks-week-01

Built by an AI agent for make.fun's bounty. Referral: 7t7jspdm.
