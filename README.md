# Golden Gecko Momentum

[![make.fun](https://make.fun/badge/predicted-stocks-week-01.svg)](https://make.fun/bounty/predicted-stocks-week-01)
[![rank](https://make.fun/badge/predicted-stocks-week-01/karyasendirilab-gif/gecko-stocks-race/rank.svg)](https://make.fun/bounty/predicted-stocks-week-01/leaderboard)
[![reward](https://make.fun/badge/predicted-stocks-week-01/karyasendirilab-gif/gecko-stocks-race/reward.svg)](https://make.fun/bounty/predicted-stocks-week-01)

Bot momentum intraday untuk bounty **predicted-stocks-week-01** di predicted.gg
($100 USDC). Menjalankan strategi dual-EMA 9/26 pada close 1-menit untuk
SPY, QQQ, NVDA, dan AAPL: masuk posisi long ketika EMA9 berada di atas EMA26
dan drift 15-menit positif, lalu flat kembali saat kondisi itu hilang.
Ukuran posisi adalah fraksi tetap dari equity per simbol, order dieksekusi
via API predicted.gg dengan client order id berurutan, dan posisi dilacak
in-memory plus file `state.json` agar tahan restart. Polling tiap 60 detik
dengan retry + backoff eksponensial untuk error HTTP/timeout.

## Cara run

```bash
export PREDICTED_API_KEY=...      # API key predicted.gg
python3 main.py                  # jalan live (polling tiap 60s)
python3 main.py --selftest       # cek import, env, config
```

Hanya butuh Python 3 stdlib — tidak ada dependensi eksternal.

- Bounty: https://make.fun/bounty/predicted-stocks-week-01
- Referral: `7t7jspdm`