# Intraday (MIS) backtest: Nifty / Bank Nifty ETFs

RESEARCH ONLY. Paper results on Yahoo candles; not advice and not a live strategy.

## Verdict, 1-minute run (six roles, 30 Dec 2026)

- 20 sessions (2–30 Dec 2026). **No 1-minute rule passes**; all lose after costs on both ETFs except gap fade (2–3 trades, not seen on the index, fragile to entry minute).
- Scenario Tester: 1-minute candles do not improve the gross edge over 5-minute candles for the same days; rules are negative on range days, the 18–22 Dec drop and the holiday week alike.
- Risk Manager: no 1m rule may go to paper trading. A per-minute bot cannot run on GitHub Actions (cron is at most every 5 min and often late; a job is capped at 6 h, shorter than the session); it would need an always-on VPS, a reliable data feed (Kite Connect, paid) and stale-data / missed-minute / 15:15-flat safety rules.

## 1-minute data (Dec 2026)

2026-12-02 to 2026-12-30, 20 sessions of Yahoo 1-minute candles. **About 20 sessions is far too few to show an edge; read these as a sanity check only.**

- Same engine and money rules as below (Rs 10,000, 50% per trade, next-bar-open fills, stop first if stop and target share a bar, flat at the 15:15 open, 2% daily loss stop, Zerodha intraday costs).
- Rules: B1, R1 (09:15-09:29 range, enter 09:30), R2 (close of the 10:14 bar, enter 14:15), R2b (close of the 09:44 bar, enter 14:45), R3 VWAP (from the 09:29 bar's close, max 3 entries, ETF only), R4/M3 (gap fade, enter at the 09:16 open, stop/target checked every minute), M1 (09:15-09:19 range, >=0.05% open-to-close move, enter 09:20, stop at the other end of the range, target 10x risk; no trade if 09:20 opens beyond the stop), M2 (VWAP trend on closes of the 09:29..14:29 bars i.e. 09:30-14:30, max 2 entries, ETF only).
- slip_% 0.02 is the base case; 0.05 is a stress test. long_only = yes: the rule's short trades are ignored (flat instead), entries are otherwise unchanged (the entry cap still counts the skipped shorts).
- Filter F (this window): skip Dec 01, 04, 08, 10, 15, 22, 24, 29 2026 (expiries 1/8/15/22/29, RBI 4, post-Fed 10, thin pre-holiday 24).
- avg_gross_%_trade is the raw price move per trade before fees and slippage; avg_%_trade is after all costs. best_day_share_% = best day's P&L / total net P&L (blank when net <= 0). fills_after_gap = entries/exits that landed on the next existing bar because a minute was missing.
- Run with `--intervals 1m`: only this section and the 1m rows of results.csv are replaced; the 5m/15m/60m sections below are left as they were (re-running them on refreshed data changes their numbers).

### ETF (tradable)

| instrument | rule | slip_% | long_only | filter | trades | win_% | net_% | avg_gross_%_trade | avg_%_trade | profit_factor | max_dd_% | worst_day_% | best_day_% | best_day_share_% | fills_after_gap |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NIFTYBEES | B1 | 0.02 | no | - | 20 | 30.0 | -3.02 | -0.177 | -0.322 | 0.24 | -3.02 | -0.59 | 0.46 |  | 0 |
| NIFTYBEES | B1 | 0.02 | no | F | 13 | 30.8 | -1.89 | -0.157 | -0.303 | 0.28 | -1.89 | -0.62 | 0.46 |  | 0 |
| NIFTYBEES | B1 | 0.05 | no | - | 20 | 20.0 | -3.59 | -0.177 | -0.382 | 0.19 | -3.59 | -0.62 | 0.43 |  | 0 |
| NIFTYBEES | B1 | 0.05 | no | F | 13 | 23.1 | -2.26 | -0.157 | -0.363 | 0.23 | -2.26 | -0.65 | 0.43 |  | 0 |
| NIFTYBEES | R1 | 0.02 | no | - | 18 | 33.3 | -1.5 | -0.021 | -0.167 | 0.34 | -1.62 | -0.33 | 0.37 |  | 0 |
| NIFTYBEES | R1 | 0.02 | no | F | 12 | 41.7 | -0.67 | 0.032 | -0.114 | 0.54 | -1.15 | -0.3 | 0.39 |  | 0 |
| NIFTYBEES | R1 | 0.05 | no | - | 18 | 22.2 | -2.0 | -0.021 | -0.227 | 0.24 | -2.07 | -0.36 | 0.34 |  | 0 |
| NIFTYBEES | R1 | 0.05 | no | F | 12 | 33.3 | -1.02 | 0.032 | -0.174 | 0.39 | -1.33 | -0.33 | 0.36 |  | 0 |
| NIFTYBEES | R1 | 0.02 | yes | - | 7 | 14.3 | -0.95 | -0.13 | -0.276 | 0.28 | -0.95 | -0.33 | 0.37 |  | 0 |
| NIFTYBEES | R1 | 0.02 | yes | F | 4 | 25.0 | -0.34 | -0.034 | -0.18 | 0.54 | -0.47 | -0.26 | 0.39 |  | 0 |
| NIFTYBEES | R2 | 0.02 | no | - | 19 | 21.1 | -1.15 | 0.021 | -0.125 | 0.15 | -1.15 | -0.22 | 0.11 |  | 0 |
| NIFTYBEES | R2 | 0.02 | no | F | 12 | 25.0 | -0.56 | 0.052 | -0.094 | 0.25 | -0.6 | -0.14 | 0.11 |  | 0 |
| NIFTYBEES | R2 | 0.05 | no | - | 19 | 15.8 | -1.69 | 0.021 | -0.185 | 0.06 | -1.69 | -0.25 | 0.09 |  | 0 |
| NIFTYBEES | R2 | 0.05 | no | F | 12 | 25.0 | -0.91 | 0.052 | -0.154 | 0.1 | -0.91 | -0.17 | 0.09 |  | 0 |
| NIFTYBEES | R2 | 0.02 | yes | - | 6 | 50.0 | -0.13 | 0.1 | -0.046 | 0.59 | -0.21 | -0.15 | 0.11 |  | 0 |
| NIFTYBEES | R2 | 0.02 | yes | F | 4 | 75.0 | 0.06 | 0.174 | 0.028 | 1.41 | -0.14 | -0.14 | 0.12 | 209.4 | 0 |
| NIFTYBEES | R2b | 0.02 | no | - | 19 | 5.3 | -1.25 | 0.009 | -0.137 | 0.09 | -1.25 | -0.16 | 0.12 |  | 0 |
| NIFTYBEES | R2b | 0.02 | no | F | 12 | 8.3 | -0.77 | 0.014 | -0.132 | 0.13 | -0.85 | -0.16 | 0.12 |  | 0 |
| NIFTYBEES | R2b | 0.05 | no | - | 19 | 5.3 | -1.79 | 0.009 | -0.197 | 0.05 | -1.79 | -0.19 | 0.09 |  | 0 |
| NIFTYBEES | R2b | 0.05 | no | F | 12 | 8.3 | -1.12 | 0.014 | -0.192 | 0.07 | -1.14 | -0.19 | 0.09 |  | 0 |
| NIFTYBEES | R2b | 0.02 | yes | - | 7 | 14.3 | -0.4 | 0.027 | -0.119 | 0.22 | -0.48 | -0.16 | 0.12 |  | 0 |
| NIFTYBEES | R2b | 0.02 | yes | F | 4 | 25.0 | -0.16 | 0.068 | -0.078 | 0.43 | -0.23 | -0.16 | 0.12 |  | 0 |
| NIFTYBEES | R3 | 0.02 | no | - | 59 | 8.5 | -4.05 | -0.0 | -0.146 | 0.1 | -4.05 | -0.33 | 0.09 |  | 0 |
| NIFTYBEES | R3 | 0.02 | no | F | 39 | 2.6 | -3.02 | -0.019 | -0.165 | 0.02 | -3.02 | -0.33 | -0.17 |  | 0 |
| NIFTYBEES | R3 | 0.05 | no | - | 59 | 5.1 | -5.71 | -0.0 | -0.206 | 0.06 | -5.71 | -0.42 | 0.04 |  | 0 |
| NIFTYBEES | R3 | 0.05 | no | F | 39 | 2.6 | -4.13 | -0.019 | -0.225 | 0.01 | -4.13 | -0.42 | -0.26 |  | 0 |
| NIFTYBEES | R3 | 0.02 | yes | - | 30 | 6.7 | -2.37 | -0.021 | -0.167 | 0.05 | -2.37 | -0.22 | 0.02 |  | 0 |
| NIFTYBEES | R3 | 0.02 | yes | F | 19 | 0.0 | -1.62 | -0.032 | -0.178 | 0.0 | -1.62 | -0.22 | -0.02 |  | 0 |
| NIFTYBEES | R4/M3 | 0.02 | no | - | 3 | 100.0 | 0.53 | 0.515 | 0.37 | inf | 0.0 | 0.14 | 0.2 | 36.8 | 0 |
| NIFTYBEES | R4/M3 | 0.02 | no | F | 2 | 100.0 | 0.39 | 0.55 | 0.404 | inf | 0.0 | 0.19 | 0.2 | 50.2 | 0 |
| NIFTYBEES | R4/M3 | 0.05 | no | - | 3 | 100.0 | 0.45 | 0.515 | 0.31 | inf | 0.0 | 0.11 | 0.17 | 37.6 | 0 |
| NIFTYBEES | R4/M3 | 0.05 | no | F | 2 | 100.0 | 0.33 | 0.55 | 0.345 | inf | 0.0 | 0.16 | 0.17 | 50.5 | 0 |
| NIFTYBEES | R4/M3 | 0.02 | yes | - | 0 |  | 0.0 |  |  |  | 0.0 | 0.0 | 0.0 |  | 0 |
| NIFTYBEES | R4/M3 | 0.02 | yes | F | 0 |  | 0.0 |  |  |  | 0.0 | 0.0 | 0.0 |  | 0 |
| NIFTYBEES | M1 | 0.02 | no | - | 16 | 37.5 | -1.46 | -0.038 | -0.184 | 0.27 | -1.7 | -0.3 | 0.19 |  | 0 |
| NIFTYBEES | M1 | 0.02 | no | F | 11 | 45.5 | -0.78 | 0.005 | -0.141 | 0.41 | -1.1 | -0.3 | 0.19 |  | 0 |
| NIFTYBEES | M1 | 0.05 | no | - | 16 | 31.2 | -1.91 | -0.038 | -0.244 | 0.17 | -2.09 | -0.33 | 0.16 |  | 0 |
| NIFTYBEES | M1 | 0.05 | no | F | 11 | 45.5 | -1.11 | 0.005 | -0.201 | 0.25 | -1.29 | -0.33 | 0.16 |  | 0 |
| NIFTYBEES | M1 | 0.02 | yes | - | 4 | 0.0 | -0.74 | -0.238 | -0.384 | 0.0 | -0.74 | -0.21 | -0.15 |  | 0 |
| NIFTYBEES | M1 | 0.02 | yes | F | 3 | 0.0 | -0.54 | -0.222 | -0.368 | 0.0 | -0.54 | -0.21 | -0.15 |  | 0 |
| NIFTYBEES | M2 | 0.02 | no | - | 40 | 10.0 | -2.6 | 0.008 | -0.138 | 0.13 | -2.6 | -0.22 | 0.09 |  | 0 |
| NIFTYBEES | M2 | 0.02 | no | F | 26 | 0.0 | -2.07 | -0.023 | -0.169 | 0.0 | -2.07 | -0.22 | -0.09 |  | 0 |
| NIFTYBEES | M2 | 0.05 | no | - | 40 | 5.0 | -3.73 | 0.008 | -0.198 | 0.08 | -3.73 | -0.28 | 0.04 |  | 0 |
| NIFTYBEES | M2 | 0.05 | no | F | 26 | 0.0 | -2.8 | -0.023 | -0.229 | 0.0 | -2.8 | -0.28 | -0.15 |  | 0 |
| NIFTYBEES | M2 | 0.02 | yes | - | 20 | 10.0 | -1.55 | -0.016 | -0.162 | 0.08 | -1.55 | -0.16 | 0.13 |  | 0 |
| NIFTYBEES | M2 | 0.02 | yes | F | 13 | 0.0 | -1.12 | -0.034 | -0.18 | 0.0 | -1.12 | -0.13 | -0.02 |  | 0 |
| BANKBEES | B1 | 0.02 | no | - | 20 | 35.0 | -2.22 | -0.091 | -0.236 | 0.51 | -2.22 | -0.68 | 0.87 |  | 0 |
| BANKBEES | B1 | 0.02 | no | F | 13 | 38.5 | -1.99 | -0.182 | -0.328 | 0.42 | -2.0 | -0.69 | 0.54 |  | 0 |
| BANKBEES | B1 | 0.05 | no | - | 20 | 30.0 | -2.77 | -0.091 | -0.296 | 0.44 | -2.77 | -0.71 | 0.84 |  | 0 |
| BANKBEES | B1 | 0.05 | no | F | 13 | 38.5 | -2.35 | -0.182 | -0.388 | 0.36 | -2.35 | -0.72 | 0.51 |  | 0 |
| BANKBEES | R1 | 0.02 | no | - | 20 | 25.0 | -2.62 | -0.139 | -0.285 | 0.28 | -3.0 | -0.33 | 0.38 |  | 0 |
| BANKBEES | R1 | 0.02 | no | F | 13 | 38.5 | -1.02 | -0.026 | -0.172 | 0.5 | -1.4 | -0.33 | 0.38 |  | 0 |
| BANKBEES | R1 | 0.05 | no | - | 20 | 20.0 | -3.17 | -0.139 | -0.344 | 0.22 | -3.49 | -0.36 | 0.36 |  | 0 |
| BANKBEES | R1 | 0.05 | no | F | 13 | 30.8 | -1.38 | -0.026 | -0.231 | 0.4 | -1.7 | -0.36 | 0.36 |  | 0 |
| BANKBEES | R1 | 0.02 | yes | - | 10 | 0.0 | -2.51 | -0.398 | -0.543 | 0.0 | -2.51 | -0.33 | -0.13 |  | 0 |
| BANKBEES | R1 | 0.02 | yes | F | 5 | 0.0 | -1.23 | -0.391 | -0.537 | 0.0 | -1.23 | -0.33 | -0.2 |  | 0 |
| BANKBEES | R2 | 0.02 | no | - | 19 | 15.8 | -2.0 | -0.083 | -0.229 | 0.04 | -2.02 | -0.32 | 0.04 |  | 0 |
| BANKBEES | R2 | 0.02 | no | F | 12 | 16.7 | -1.28 | -0.085 | -0.231 | 0.03 | -1.28 | -0.24 | 0.04 |  | 0 |
| BANKBEES | R2 | 0.05 | no | - | 19 | 5.3 | -2.52 | -0.083 | -0.289 | 0.01 | -2.52 | -0.35 | 0.02 |  | 0 |
| BANKBEES | R2 | 0.05 | no | F | 12 | 8.3 | -1.61 | -0.085 | -0.291 | 0.01 | -1.61 | -0.27 | 0.02 |  | 0 |
| BANKBEES | R2 | 0.02 | yes | - | 9 | 22.2 | -0.71 | -0.026 | -0.172 | 0.04 | -0.74 | -0.17 | 0.03 |  | 0 |
| BANKBEES | R2 | 0.02 | yes | F | 3 | 33.3 | -0.31 | -0.076 | -0.222 | 0.01 | -0.31 | -0.17 | 0.0 |  | 0 |
| BANKBEES | R2b | 0.02 | no | - | 19 | 5.3 | -1.75 | -0.053 | -0.199 | 0.03 | -1.75 | -0.21 | 0.06 |  | 1 |
| BANKBEES | R2b | 0.02 | no | F | 12 | 8.3 | -1.03 | -0.04 | -0.186 | 0.05 | -1.03 | -0.21 | 0.06 |  | 1 |
| BANKBEES | R2b | 0.05 | no | - | 19 | 5.3 | -2.27 | -0.053 | -0.259 | 0.01 | -2.27 | -0.24 | 0.03 |  | 1 |
| BANKBEES | R2b | 0.05 | no | F | 12 | 8.3 | -1.36 | -0.04 | -0.246 | 0.02 | -1.36 | -0.24 | 0.03 |  | 1 |
| BANKBEES | R2b | 0.02 | yes | - | 7 | 0.0 | -0.74 | -0.084 | -0.23 | 0.0 | -0.74 | -0.2 | -0.04 |  | 0 |
| BANKBEES | R2b | 0.02 | yes | F | 2 | 0.0 | -0.3 | -0.183 | -0.329 | 0.0 | -0.3 | -0.2 | -0.1 |  | 0 |
| BANKBEES | R3 | 0.02 | no | - | 58 | 10.3 | -3.36 | 0.02 | -0.126 | 0.34 | -3.36 | -0.34 | 0.36 |  | 0 |
| BANKBEES | R3 | 0.02 | no | F | 37 | 8.1 | -2.73 | -0.014 | -0.16 | 0.14 | -2.73 | -0.34 | 0.36 |  | 0 |
| BANKBEES | R3 | 0.05 | no | - | 58 | 8.6 | -4.97 | 0.02 | -0.186 | 0.24 | -4.97 | -0.43 | 0.33 |  | 0 |
| BANKBEES | R3 | 0.05 | no | F | 37 | 5.4 | -3.76 | -0.014 | -0.22 | 0.1 | -3.76 | -0.42 | 0.33 |  | 0 |
| BANKBEES | R3 | 0.02 | yes | - | 29 | 6.9 | -1.85 | 0.008 | -0.138 | 0.3 | -2.18 | -0.22 | 0.54 |  | 0 |
| BANKBEES | R3 | 0.02 | yes | F | 18 | 5.6 | -1.56 | -0.042 | -0.188 | 0.01 | -1.56 | -0.22 | -0.05 |  | 0 |
| BANKBEES | R4/M3 | 0.02 | no | - | 2 | 100.0 | 0.53 | 0.722 | 0.576 | inf | 0.0 | 0.22 | 0.31 | 58.9 | 0 |
| BANKBEES | R4/M3 | 0.02 | no | F | 2 | 100.0 | 0.53 | 0.722 | 0.576 | inf | 0.0 | 0.22 | 0.31 | 58.9 | 0 |
| BANKBEES | R4/M3 | 0.05 | no | - | 2 | 100.0 | 0.47 | 0.722 | 0.516 | inf | 0.0 | 0.19 | 0.28 | 59.9 | 0 |
| BANKBEES | R4/M3 | 0.05 | no | F | 2 | 100.0 | 0.47 | 0.722 | 0.516 | inf | 0.0 | 0.19 | 0.28 | 59.9 | 0 |
| BANKBEES | R4/M3 | 0.02 | yes | - | 1 | 100.0 | 0.31 | 0.823 | 0.676 | inf | 0.0 | 0.31 | 0.31 | 100.0 | 0 |
| BANKBEES | R4/M3 | 0.02 | yes | F | 1 | 100.0 | 0.31 | 0.823 | 0.676 | inf | 0.0 | 0.31 | 0.31 | 100.0 | 0 |
| BANKBEES | M1 | 0.02 | no | - | 20 | 25.0 | -1.89 | -0.06 | -0.206 | 0.42 | -2.47 | -0.33 | 0.51 |  | 0 |
| BANKBEES | M1 | 0.02 | no | F | 13 | 38.5 | -0.57 | 0.048 | -0.098 | 0.7 | -1.16 | -0.33 | 0.51 |  | 0 |
| BANKBEES | M1 | 0.05 | no | - | 20 | 25.0 | -2.44 | -0.06 | -0.265 | 0.33 | -2.97 | -0.36 | 0.48 |  | 0 |
| BANKBEES | M1 | 0.05 | no | F | 13 | 38.5 | -0.93 | 0.048 | -0.158 | 0.57 | -1.46 | -0.36 | 0.48 |  | 0 |
| BANKBEES | M1 | 0.02 | yes | - | 9 | 0.0 | -2.01 | -0.338 | -0.483 | 0.0 | -2.01 | -0.33 | -0.04 |  | 0 |
| BANKBEES | M1 | 0.02 | yes | F | 5 | 0.0 | -1.18 | -0.368 | -0.513 | 0.0 | -1.18 | -0.33 | -0.17 |  | 0 |
| BANKBEES | M2 | 0.02 | no | - | 39 | 7.7 | -3.19 | -0.031 | -0.177 | 0.16 | -3.19 | -0.48 | 0.36 |  | 0 |
| BANKBEES | M2 | 0.02 | no | F | 25 | 8.0 | -1.96 | -0.024 | -0.17 | 0.16 | -1.96 | -0.25 | 0.36 |  | 0 |
| BANKBEES | M2 | 0.05 | no | - | 39 | 5.1 | -4.27 | -0.031 | -0.237 | 0.11 | -4.27 | -0.54 | 0.34 |  | 0 |
| BANKBEES | M2 | 0.05 | no | F | 25 | 4.0 | -2.65 | -0.024 | -0.23 | 0.11 | -2.65 | -0.31 | 0.33 |  | 0 |
| BANKBEES | M2 | 0.02 | yes | - | 19 | 5.3 | -1.91 | -0.072 | -0.218 | 0.01 | -1.91 | -0.25 | 0.01 |  | 0 |
| BANKBEES | M2 | 0.02 | yes | F | 12 | 8.3 | -1.07 | -0.047 | -0.193 | 0.01 | -1.07 | -0.14 | 0.01 |  | 0 |

### Index check (signal idea only)

| instrument | rule | slip_% | long_only | filter | trades | win_% | net_% | avg_gross_%_trade | avg_%_trade | profit_factor | max_dd_% | worst_day_% | best_day_% | best_day_share_% | fills_after_gap |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NSEI | B1 | 0.02 | no | - | 20 | 35.0 | -3.69 | -0.229 | -0.374 | 0.2 | -3.69 | -0.59 | 0.55 |  | 0 |
| NSEI | B1 | 0.02 | no | F | 13 | 38.5 | -1.82 | -0.136 | -0.282 | 0.31 | -1.82 | -0.59 | 0.55 |  | 0 |
| NSEI | R1 | 0.02 | no | - | 20 | 35.0 | -1.6 | -0.015 | -0.161 | 0.4 | -1.86 | -0.37 | 0.4 |  | 0 |
| NSEI | R1 | 0.02 | no | F | 13 | 38.5 | -1.14 | -0.03 | -0.176 | 0.41 | -1.45 | -0.36 | 0.4 |  | 0 |
| NSEI | R2 | 0.02 | no | - | 19 | 5.3 | -1.36 | 0.002 | -0.144 | 0.06 | -1.36 | -0.19 | 0.08 |  | 0 |
| NSEI | R2 | 0.02 | no | F | 12 | 8.3 | -0.76 | 0.019 | -0.127 | 0.1 | -0.76 | -0.17 | 0.08 |  | 0 |
| NSEI | R2b | 0.02 | no | - | 19 | 5.3 | -1.45 | -0.007 | -0.153 | 0.05 | -1.45 | -0.16 | 0.08 |  | 0 |
| NSEI | R2b | 0.02 | no | F | 12 | 8.3 | -0.77 | 0.018 | -0.128 | 0.1 | -0.79 | -0.16 | 0.08 |  | 0 |
| NSEI | R4/M3 | 0.02 | no | - | 3 | 66.7 | -0.02 | 0.13 | -0.016 | 0.93 | -0.36 | -0.36 | 0.22 |  | 0 |
| NSEI | R4/M3 | 0.02 | no | F | 2 | 50.0 | -0.14 | 0.004 | -0.142 | 0.6 | -0.36 | -0.36 | 0.22 |  | 0 |
| NSEI | M1 | 0.02 | no | - | 17 | 35.3 | -1.42 | -0.022 | -0.168 | 0.42 | -1.54 | -0.34 | 0.46 |  | 0 |
| NSEI | M1 | 0.02 | no | F | 11 | 36.4 | -0.93 | -0.023 | -0.169 | 0.44 | -1.19 | -0.34 | 0.46 |  | 0 |
| NSEBANK | B1 | 0.02 | no | - | 20 | 30.0 | -2.89 | -0.145 | -0.291 | 0.42 | -2.89 | -0.75 | 0.68 |  | 0 |
| NSEBANK | B1 | 0.02 | no | F | 13 | 38.5 | -2.04 | -0.169 | -0.314 | 0.41 | -2.04 | -0.75 | 0.68 |  | 0 |
| NSEBANK | R1 | 0.02 | no | - | 20 | 25.0 | -2.29 | -0.085 | -0.231 | 0.41 | -2.61 | -0.38 | 0.57 |  | 0 |
| NSEBANK | R1 | 0.02 | no | F | 13 | 38.5 | -0.58 | 0.058 | -0.088 | 0.73 | -1.29 | -0.38 | 0.57 |  | 0 |
| NSEBANK | R2 | 0.02 | no | - | 19 | 10.5 | -1.93 | -0.059 | -0.205 | 0.05 | -1.93 | -0.34 | 0.06 |  | 0 |
| NSEBANK | R2 | 0.02 | no | F | 12 | 8.3 | -1.33 | -0.077 | -0.223 | 0.04 | -1.33 | -0.22 | 0.06 |  | 0 |
| NSEBANK | R2b | 0.02 | no | - | 19 | 10.5 | -1.61 | -0.024 | -0.17 | 0.05 | -1.61 | -0.18 | 0.07 |  | 0 |
| NSEBANK | R2b | 0.02 | no | F | 12 | 16.7 | -0.85 | 0.004 | -0.143 | 0.09 | -0.86 | -0.18 | 0.07 |  | 0 |
| NSEBANK | R4/M3 | 0.02 | no | - | 2 | 50.0 | -0.18 | -0.029 | -0.175 | 0.55 | -0.39 | -0.39 | 0.21 |  | 0 |
| NSEBANK | R4/M3 | 0.02 | no | F | 2 | 50.0 | -0.18 | -0.029 | -0.175 | 0.55 | -0.39 | -0.39 | 0.21 |  | 0 |
| NSEBANK | M1 | 0.02 | no | - | 19 | 26.3 | -2.33 | -0.101 | -0.247 | 0.35 | -2.85 | -0.41 | 0.52 |  | 0 |
| NSEBANK | M1 | 0.02 | no | F | 12 | 41.7 | -0.51 | 0.062 | -0.084 | 0.71 | -1.08 | -0.4 | 0.52 |  | 0 |

### Buy & hold over the same window (first 09:15 open to last close, costs ignored)

| instrument | kind | from | to | buy_hold_% |
|---|---|---|---|---|
| NIFTYBEES | ETF | 2026-12-02 | 2026-12-30 | -2.88 |
| NSEI | index check | 2026-12-02 | 2026-12-30 | -2.52 |
| BANKBEES | ETF | 2026-12-02 | 2026-12-30 | -1.98 |
| NSEBANK | index check | 2026-12-02 | 2026-12-30 | -1.92 |

### 1m data notes

- NIFTYBEES 1m: dropped bar at/after 15:30: 2026-12-30 15:30:00
- NIFTYBEES 1m: 20 sessions, 0 missing minutes (09:15-15:29, not forward-filled); 0 fills used the next existing bar (all rules, 0.02% slippage, no filter)
- NSEI 1m: dropped bar at/after 15:30: 2026-12-30 15:30:00
- NSEI 1m: 20 sessions, 0 missing minutes (09:15-15:29, not forward-filled); 0 fills used the next existing bar (all rules, 0.02% slippage, no filter)
- BANKBEES 1m: dropped bar at/after 15:30: 2026-12-30 15:30:00
- BANKBEES 1m: 20 sessions, 23 missing minutes (09:15-15:29, not forward-filled); 1 fills used the next existing bar (all rules, 0.02% slippage, no filter)
- NSEBANK 1m: dropped bar at/after 15:30: 2026-12-30 15:30:00
- NSEBANK 1m: 20 sessions, 0 missing minutes (09:15-15:29, not forward-filled); 0 fills used the next existing bar (all rules, 0.02% slippage, no filter)

## Verdict (six roles, 21 Dec 2026)

- **No intraday rule makes money after costs** on NIFTYBEES or BANKBEES, on 5m/15m (38 sessions) or 60m (483 sessions, Dec 2024 to Dec 2026).
- The 5m/15m window is only 38 sessions and is **not evidence of an edge**; B1's small gain there comes from the Nov 2026 rally and vanishes without its 2 best days.
- Before costs the rules are roughly flat (about -0.03% to +0.01% per trade); costs of ~0.146% per round trip turn that into -2% to -33% over two years.
- Scenario Tester: R1h only shows a gross edge on high-volatility / shock days labelled after the fact; with filters known in advance the edge disappears. Break-even round-trip cost is 0.001% to 0.09%, below even zero-brokerage costs (~0.035%).
- Same 2-year window: ETF buy & hold +10.4% (Nifty) / +25.1% (Bank Nifty); daily EMA 50/200 bot (25% cap, fresh start) about -2.4% / -3.1%; best intraday rule (R4 gap fade) -2.3% / -6.0%; others -21% to -33%.
- Over these two years Nifty's gain came from overnight gaps (+9.1%); its drift during market hours was negative (-13.6%). An intraday-only bot misses the overnight part by design.
- Risk Manager: research-only merge approved with conditions; **every intraday rule is blocked from paper trading**; 5x MIS leverage is not acceptable under the 2% rule (a 0.8% move would hit it).

## Setup

- Capital Rs 10,000 per instrument, 50% of current capital per trade, whole ETF units; index rows ('index check') use fractional units and the same % costs, only to check the signal idea.
- Fill at the next bar's open; stops at the stop price or the gap open; stop assumed first if stop and target are in the same bar; gap through a target is filled at the target (no extra credit).
- Hard flat 15:15 (5m/15m: open of the 15:15 bar; 60m: close of the 14:15 bar).
- Costs: Zerodha intraday charges + 0.02% slippage per side. Round trip at Rs 5,000: Rs 7.30 (0.146%).
- Daily loss stop 2% of start-of-day capital (a backstop; with 50% sizing it needs a ~4% adverse move).
- Filter F skips F&O expiry days and RBI decision days. In the 60-day window expiry dates are the Market Strategist's list. **For the 2-year 60m data, expiries before 23 Oct 2026 are an APPROXIMATION: every Tuesday from 1 Sep 2025, every Thursday before (previous trading day if a holiday).** RBI days: 2025-02-07, 04-09, 06-06, 08-06, 10-01, 12-05 (approx) and 2026-12-04/05; other 2026 RBI dates were not confirmed and are not skipped.
- R3 (VWAP) runs on the ETF only (the index has no volume) and only on 5m/15m.
- R4 is skipped when the gap has already closed by the entry bar's open (nothing to fade).

## 5m data (2026-10-26 to 2026-12-18, 38 sessions)

| instrument | kind | interval | rule | filter | trades | win_% | net_Rs | net_% | avg_%_trade | profit_factor | max_dd_% | worst_day_% | best_day_% | costs_Rs | net_ex_best2_Rs |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NIFTYBEES | ETF | 5m | B0 | - | 0 |  | 0.0 | 0.0 |  |  | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| NIFTYBEES | ETF | 5m | B0 | F | 0 |  | 0.0 | 0.0 |  |  | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| NIFTYBEES | ETF | 5m | B1 | - | 38 | 60.5 | 153.2 | 1.53 | 0.085 | 1.31 | -2.33 | -1.14 | 0.97 | 276.1 | -12.6 |
| NIFTYBEES | ETF | 5m | B1 | F | 29 | 62.1 | 227.5 | 2.28 | 0.16 | 1.66 | -1.52 | -0.51 | 0.98 | 210.5 | 61.8 |
| NIFTYBEES | ETF | 5m | R1 | - | 36 | 36.1 | -123.1 | -1.23 | -0.069 | 0.71 | -1.47 | -0.33 | 0.75 | 251.9 | -242.6 |
| NIFTYBEES | ETF | 5m | R1 | F | 27 | 33.3 | -90.5 | -0.91 | -0.066 | 0.73 | -1.38 | -0.33 | 0.75 | 189.9 | -202.9 |
| NIFTYBEES | ETF | 5m | R2 | - | 38 | 31.6 | -155.6 | -1.56 | -0.086 | 0.35 | -1.79 | -0.29 | 0.18 | 266.4 | -186.8 |
| NIFTYBEES | ETF | 5m | R2 | F | 29 | 34.5 | -93.9 | -0.94 | -0.067 | 0.44 | -1.16 | -0.29 | 0.18 | 204.3 | -125.1 |
| NIFTYBEES | ETF | 5m | R2b | - | 38 | 18.4 | -228.6 | -2.29 | -0.125 | 0.11 | -2.29 | -0.26 | 0.12 | 265.7 | -247.5 |
| NIFTYBEES | ETF | 5m | R2b | F | 29 | 20.7 | -166.7 | -1.67 | -0.119 | 0.14 | -1.67 | -0.26 | 0.12 | 202.7 | -185.6 |
| NIFTYBEES | ETF | 5m | R3 | - | 106 | 17.0 | -645.4 | -6.45 | -0.13 | 0.29 | -6.46 | -0.49 | 0.46 | 723.7 | -727.7 |
| NIFTYBEES | ETF | 5m | R3 | F | 83 | 15.7 | -528.0 | -5.28 | -0.134 | 0.27 | -5.3 | -0.49 | 0.37 | 576.2 | -588.4 |
| NIFTYBEES | ETF | 5m | R4 | - | 8 | 50.0 | -41.2 | -0.41 | -0.111 | 0.66 | -0.99 | -0.44 | 0.4 | 55.6 | -99.8 |
| NIFTYBEES | ETF | 5m | R4 | F | 5 | 40.0 | -30.8 | -0.31 | -0.131 | 0.65 | -0.67 | -0.44 | 0.4 | 35.2 | -88.7 |
| NSEI | index check | 5m | B0 | - | 0 |  | 0.0 | 0.0 |  |  | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| NSEI | index check | 5m | B0 | F | 0 |  | 0.0 | 0.0 |  |  | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| NSEI | index check | 5m | B1 | - | 38 | 55.3 | 7.9 | 0.08 | 0.006 | 1.01 | -2.89 | -1.16 | 0.78 | 281.1 | -148.4 |
| NSEI | index check | 5m | B1 | F | 29 | 55.2 | 140.6 | 1.41 | 0.098 | 1.38 | -1.59 | -0.55 | 0.78 | 215.5 | -15.3 |
| NSEI | index check | 5m | R1 | - | 34 | 35.3 | -120.9 | -1.21 | -0.071 | 0.72 | -1.86 | -0.38 | 0.62 | 246.5 | -233.5 |
| NSEI | index check | 5m | R1 | F | 27 | 33.3 | -128.2 | -1.28 | -0.095 | 0.65 | -1.59 | -0.38 | 0.62 | 195.7 | -228.1 |
| NSEI | index check | 5m | R2 | - | 38 | 26.3 | -152.2 | -1.52 | -0.081 | 0.35 | -1.64 | -0.29 | 0.19 | 275.9 | -186.4 |
| NSEI | index check | 5m | R2 | F | 29 | 24.1 | -132.2 | -1.32 | -0.092 | 0.3 | -1.32 | -0.29 | 0.19 | 210.6 | -163.3 |
| NSEI | index check | 5m | R2b | - | 38 | 21.1 | -252.8 | -2.53 | -0.135 | 0.1 | -2.53 | -0.25 | 0.09 | 273.9 | -269.7 |
| NSEI | index check | 5m | R2b | F | 29 | 17.2 | -196.2 | -1.96 | -0.137 | 0.11 | -1.96 | -0.25 | 0.09 | 209.5 | -213.2 |
| NSEI | index check | 5m | R4 | - | 10 | 40.0 | -125.1 | -1.25 | -0.251 | 0.36 | -1.25 | -0.46 | 0.42 | 72.6 | -182.2 |
| NSEI | index check | 5m | R4 | F | 8 | 37.5 | -105.5 | -1.05 | -0.264 | 0.34 | -1.05 | -0.46 | 0.42 | 58.2 | -156.5 |
| BANKBEES | ETF | 5m | B0 | - | 0 |  | 0.0 | 0.0 |  |  | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| BANKBEES | ETF | 5m | B0 | F | 0 |  | 0.0 | 0.0 |  |  | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| BANKBEES | ETF | 5m | B1 | - | 38 | 52.6 | 293.2 | 2.93 | 0.153 | 1.46 | -3.01 | -1.72 | 1.29 | 262.5 | 40.3 |
| BANKBEES | ETF | 5m | B1 | F | 29 | 51.7 | 333.8 | 3.34 | 0.244 | 1.84 | -2.06 | -0.66 | 1.16 | 199.6 | 97.7 |
| BANKBEES | ETF | 5m | R1 | - | 37 | 35.1 | -127.7 | -1.28 | -0.075 | 0.78 | -2.48 | -0.36 | 1.08 | 248.2 | -302.7 |
| BANKBEES | ETF | 5m | R1 | F | 28 | 39.3 | -51.6 | -0.52 | -0.041 | 0.87 | -1.54 | -0.36 | 1.08 | 188.3 | -226.6 |
| BANKBEES | ETF | 5m | R2 | - | 38 | 34.2 | -179.5 | -1.79 | -0.104 | 0.3 | -1.79 | -0.31 | 0.19 | 255.3 | -211.9 |
| BANKBEES | ETF | 5m | R2 | F | 29 | 27.6 | -166.3 | -1.66 | -0.127 | 0.23 | -1.77 | -0.31 | 0.19 | 194.3 | -196.9 |
| BANKBEES | ETF | 5m | R2b | - | 38 | 13.2 | -265.4 | -2.65 | -0.152 | 0.11 | -2.65 | -0.33 | 0.19 | 255.4 | -290.3 |
| BANKBEES | ETF | 5m | R2b | F | 29 | 10.3 | -227.8 | -2.28 | -0.171 | 0.06 | -2.28 | -0.33 | 0.07 | 194.4 | -240.5 |
| BANKBEES | ETF | 5m | R3 | - | 103 | 16.5 | -395.5 | -3.96 | -0.084 | 0.61 | -4.1 | -0.51 | 1.04 | 690.7 | -564.4 |
| BANKBEES | ETF | 5m | R3 | F | 78 | 15.4 | -292.3 | -2.92 | -0.082 | 0.6 | -3.04 | -0.42 | 1.04 | 521.4 | -461.2 |
| BANKBEES | ETF | 5m | R4 | - | 11 | 18.2 | -283.8 | -2.84 | -0.564 | 0.05 | -2.84 | -0.78 | 0.09 | 74.1 | -298.9 |
| BANKBEES | ETF | 5m | R4 | F | 9 | 11.1 | -249.9 | -2.5 | -0.606 | 0.04 | -2.5 | -0.77 | 0.09 | 60.3 | -259.0 |
| NSEBANK | index check | 5m | B0 | - | 0 |  | 0.0 | 0.0 |  |  | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| NSEBANK | index check | 5m | B0 | F | 0 |  | 0.0 | 0.0 |  |  | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| NSEBANK | index check | 5m | B1 | - | 38 | 44.7 | 173.6 | 1.74 | 0.094 | 1.25 | -3.5 | -1.91 | 1.51 | 283.1 | -85.3 |
| NSEBANK | index check | 5m | B1 | F | 29 | 48.3 | 300.7 | 3.01 | 0.207 | 1.71 | -2.02 | -0.75 | 1.51 | 217.5 | 42.1 |
| NSEBANK | index check | 5m | R1 | - | 38 | 28.9 | -167.6 | -1.68 | -0.088 | 0.73 | -2.12 | -0.53 | 1.33 | 274.5 | -375.6 |
| NSEBANK | index check | 5m | R1 | F | 29 | 31.0 | -110.5 | -1.1 | -0.075 | 0.76 | -1.58 | -0.53 | 1.33 | 210.1 | -297.9 |
| NSEBANK | index check | 5m | R2 | - | 38 | 31.6 | -178.2 | -1.78 | -0.095 | 0.34 | -1.81 | -0.27 | 0.23 | 276.0 | -217.4 |
| NSEBANK | index check | 5m | R2 | F | 29 | 27.6 | -168.8 | -1.69 | -0.117 | 0.25 | -1.78 | -0.27 | 0.23 | 210.8 | -200.9 |
| NSEBANK | index check | 5m | R2b | - | 38 | 23.7 | -232.9 | -2.33 | -0.124 | 0.16 | -2.33 | -0.3 | 0.18 | 274.2 | -257.9 |
| NSEBANK | index check | 5m | R2b | F | 29 | 20.7 | -201.2 | -2.01 | -0.14 | 0.11 | -2.01 | -0.3 | 0.08 | 209.5 | -215.9 |
| NSEBANK | index check | 5m | R4 | - | 8 | 25.0 | -234.4 | -2.34 | -0.591 | 0.05 | -2.34 | -0.83 | 0.1 | 57.8 | -246.3 |
| NSEBANK | index check | 5m | R4 | F | 7 | 28.6 | -213.9 | -2.14 | -0.616 | 0.05 | -2.14 | -0.83 | 0.1 | 50.6 | -225.7 |

## 15m data (2026-10-26 to 2026-12-18, 38 sessions)

| instrument | kind | interval | rule | filter | trades | win_% | net_Rs | net_% | avg_%_trade | profit_factor | max_dd_% | worst_day_% | best_day_% | costs_Rs | net_ex_best2_Rs |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NIFTYBEES | ETF | 15m | B0 | - | 0 |  | 0.0 | 0.0 |  |  | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| NIFTYBEES | ETF | 15m | B0 | F | 0 |  | 0.0 | 0.0 |  |  | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| NIFTYBEES | ETF | 15m | B1 | - | 38 | 60.5 | 153.2 | 1.53 | 0.085 | 1.31 | -2.33 | -1.14 | 0.97 | 276.1 | -12.6 |
| NIFTYBEES | ETF | 15m | B1 | F | 29 | 62.1 | 227.5 | 2.28 | 0.16 | 1.66 | -1.52 | -0.51 | 0.98 | 210.5 | 61.8 |
| NIFTYBEES | ETF | 15m | R1 | - | 36 | 36.1 | -123.0 | -1.23 | -0.069 | 0.71 | -1.47 | -0.33 | 0.75 | 251.9 | -242.4 |
| NIFTYBEES | ETF | 15m | R1 | F | 27 | 33.3 | -90.4 | -0.9 | -0.066 | 0.73 | -1.38 | -0.33 | 0.75 | 189.9 | -202.7 |
| NIFTYBEES | ETF | 15m | R2 | - | 38 | 31.6 | -155.6 | -1.56 | -0.086 | 0.35 | -1.79 | -0.29 | 0.18 | 266.4 | -186.8 |
| NIFTYBEES | ETF | 15m | R2 | F | 29 | 34.5 | -93.9 | -0.94 | -0.067 | 0.44 | -1.16 | -0.29 | 0.18 | 204.3 | -125.1 |
| NIFTYBEES | ETF | 15m | R2b | - | 38 | 18.4 | -228.6 | -2.29 | -0.125 | 0.11 | -2.29 | -0.26 | 0.12 | 265.7 | -247.5 |
| NIFTYBEES | ETF | 15m | R2b | F | 29 | 20.7 | -166.7 | -1.67 | -0.119 | 0.14 | -1.67 | -0.26 | 0.12 | 202.7 | -185.6 |
| NIFTYBEES | ETF | 15m | R3 | - | 96 | 20.8 | -437.0 | -4.37 | -0.094 | 0.51 | -4.52 | -0.59 | 0.76 | 667.3 | -572.6 |
| NIFTYBEES | ETF | 15m | R3 | F | 74 | 18.9 | -319.1 | -3.19 | -0.091 | 0.55 | -3.34 | -0.59 | 0.76 | 517.6 | -458.5 |
| NIFTYBEES | ETF | 15m | R4 | - | 7 | 42.9 | -40.0 | -0.4 | -0.123 | 0.61 | -0.89 | -0.46 | 0.33 | 48.8 | -87.7 |
| NIFTYBEES | ETF | 15m | R4 | F | 5 | 40.0 | -30.2 | -0.3 | -0.133 | 0.61 | -0.66 | -0.45 | 0.33 | 34.8 | -78.0 |
| NSEI | index check | 15m | B0 | - | 0 |  | 0.0 | 0.0 |  |  | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| NSEI | index check | 15m | B0 | F | 0 |  | 0.0 | 0.0 |  |  | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| NSEI | index check | 15m | B1 | - | 38 | 55.3 | 7.9 | 0.08 | 0.006 | 1.01 | -2.89 | -1.16 | 0.78 | 281.1 | -148.4 |
| NSEI | index check | 15m | B1 | F | 29 | 55.2 | 140.6 | 1.41 | 0.098 | 1.38 | -1.59 | -0.55 | 0.78 | 215.5 | -15.3 |
| NSEI | index check | 15m | R1 | - | 34 | 35.3 | -120.9 | -1.21 | -0.071 | 0.72 | -1.86 | -0.38 | 0.62 | 246.5 | -233.5 |
| NSEI | index check | 15m | R1 | F | 27 | 33.3 | -128.2 | -1.28 | -0.095 | 0.65 | -1.59 | -0.38 | 0.62 | 195.7 | -228.1 |
| NSEI | index check | 15m | R2 | - | 38 | 26.3 | -152.2 | -1.52 | -0.081 | 0.35 | -1.64 | -0.29 | 0.19 | 275.9 | -186.4 |
| NSEI | index check | 15m | R2 | F | 29 | 24.1 | -132.2 | -1.32 | -0.092 | 0.3 | -1.32 | -0.29 | 0.19 | 210.6 | -163.3 |
| NSEI | index check | 15m | R2b | - | 38 | 21.1 | -252.8 | -2.53 | -0.135 | 0.1 | -2.53 | -0.25 | 0.09 | 273.9 | -269.7 |
| NSEI | index check | 15m | R2b | F | 29 | 17.2 | -196.2 | -1.96 | -0.137 | 0.11 | -1.96 | -0.25 | 0.09 | 209.5 | -213.2 |
| NSEI | index check | 15m | R4 | - | 10 | 40.0 | -131.6 | -1.32 | -0.264 | 0.28 | -1.32 | -0.47 | 0.35 | 72.6 | -174.7 |
| NSEI | index check | 15m | R4 | F | 8 | 37.5 | -106.1 | -1.06 | -0.266 | 0.31 | -1.06 | -0.47 | 0.35 | 58.2 | -149.4 |
| BANKBEES | ETF | 15m | B0 | - | 0 |  | 0.0 | 0.0 |  |  | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| BANKBEES | ETF | 15m | B0 | F | 0 |  | 0.0 | 0.0 |  |  | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| BANKBEES | ETF | 15m | B1 | - | 38 | 52.6 | 293.2 | 2.93 | 0.153 | 1.46 | -3.01 | -1.72 | 1.29 | 262.5 | 40.3 |
| BANKBEES | ETF | 15m | B1 | F | 29 | 51.7 | 333.8 | 3.34 | 0.244 | 1.84 | -2.06 | -0.66 | 1.16 | 199.6 | 97.7 |
| BANKBEES | ETF | 15m | R1 | - | 37 | 35.1 | -126.0 | -1.26 | -0.074 | 0.78 | -2.48 | -0.36 | 1.08 | 248.2 | -301.0 |
| BANKBEES | ETF | 15m | R1 | F | 28 | 39.3 | -49.9 | -0.5 | -0.04 | 0.87 | -1.54 | -0.36 | 1.08 | 188.3 | -225.0 |
| BANKBEES | ETF | 15m | R2 | - | 38 | 34.2 | -179.5 | -1.79 | -0.104 | 0.3 | -1.79 | -0.31 | 0.19 | 255.3 | -211.9 |
| BANKBEES | ETF | 15m | R2 | F | 29 | 27.6 | -166.3 | -1.66 | -0.127 | 0.23 | -1.77 | -0.31 | 0.19 | 194.3 | -196.9 |
| BANKBEES | ETF | 15m | R2b | - | 38 | 13.2 | -265.4 | -2.65 | -0.152 | 0.11 | -2.65 | -0.33 | 0.19 | 255.4 | -290.3 |
| BANKBEES | ETF | 15m | R2b | F | 29 | 10.3 | -227.8 | -2.28 | -0.171 | 0.06 | -2.28 | -0.33 | 0.07 | 194.4 | -240.5 |
| BANKBEES | ETF | 15m | R3 | - | 95 | 21.1 | -209.2 | -2.09 | -0.047 | 0.77 | -3.04 | -0.53 | 1.23 | 637.5 | -394.3 |
| BANKBEES | ETF | 15m | R3 | F | 74 | 18.9 | -262.4 | -2.62 | -0.078 | 0.65 | -3.46 | -0.53 | 1.24 | 494.6 | -441.8 |
| BANKBEES | ETF | 15m | R4 | - | 11 | 27.3 | -171.9 | -1.72 | -0.344 | 0.2 | -1.9 | -0.77 | 0.18 | 74.1 | -204.2 |
| BANKBEES | ETF | 15m | R4 | F | 9 | 22.2 | -171.9 | -1.72 | -0.419 | 0.16 | -1.9 | -0.77 | 0.18 | 60.3 | -204.2 |
| NSEBANK | index check | 15m | B0 | - | 0 |  | 0.0 | 0.0 |  |  | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| NSEBANK | index check | 15m | B0 | F | 0 |  | 0.0 | 0.0 |  |  | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| NSEBANK | index check | 15m | B1 | - | 38 | 44.7 | 173.6 | 1.74 | 0.094 | 1.25 | -3.5 | -1.91 | 1.51 | 283.1 | -85.3 |
| NSEBANK | index check | 15m | B1 | F | 29 | 48.3 | 300.7 | 3.01 | 0.207 | 1.71 | -2.02 | -0.75 | 1.51 | 217.5 | 42.1 |
| NSEBANK | index check | 15m | R1 | - | 38 | 28.9 | -167.6 | -1.68 | -0.088 | 0.73 | -2.12 | -0.53 | 1.33 | 274.5 | -375.6 |
| NSEBANK | index check | 15m | R1 | F | 29 | 31.0 | -110.5 | -1.1 | -0.075 | 0.76 | -1.58 | -0.53 | 1.33 | 210.1 | -297.9 |
| NSEBANK | index check | 15m | R2 | - | 38 | 31.6 | -178.2 | -1.78 | -0.095 | 0.34 | -1.81 | -0.27 | 0.23 | 276.0 | -217.4 |
| NSEBANK | index check | 15m | R2 | F | 29 | 27.6 | -168.8 | -1.69 | -0.117 | 0.25 | -1.78 | -0.27 | 0.23 | 210.8 | -200.9 |
| NSEBANK | index check | 15m | R2b | - | 38 | 23.7 | -232.9 | -2.33 | -0.124 | 0.16 | -2.33 | -0.3 | 0.18 | 274.2 | -257.9 |
| NSEBANK | index check | 15m | R2b | F | 29 | 20.7 | -201.2 | -2.01 | -0.14 | 0.11 | -2.01 | -0.3 | 0.08 | 209.5 | -215.9 |
| NSEBANK | index check | 15m | R4 | - | 8 | 37.5 | -203.6 | -2.04 | -0.512 | 0.13 | -2.04 | -0.9 | 0.13 | 57.8 | -226.8 |
| NSEBANK | index check | 15m | R4 | F | 7 | 42.9 | -190.4 | -1.9 | -0.547 | 0.14 | -1.9 | -0.9 | 0.13 | 50.6 | -213.6 |

## 60m data (2024-12-26 to 2026-12-18, 483 sessions)

| instrument | kind | interval | rule | filter | trades | win_% | net_Rs | net_% | avg_%_trade | profit_factor | max_dd_% | worst_day_% | best_day_% | costs_Rs | net_ex_best2_Rs | annual_% |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NIFTYBEES | ETF | 60m | B0 | - | 0 |  | 0.0 | 0.0 |  |  | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| NIFTYBEES | ETF | 60m | B0 | F | 0 |  | 0.0 | 0.0 |  |  | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| NIFTYBEES | ETF | 60m | B1 | - | 482 | 38.4 | -3332.2 | -33.32 | -0.174 | 0.47 | -34.31 | -1.13 | 0.99 | 2733.8 | -3487.4 | -19.09 |
| NIFTYBEES | ETF | 60m | B1 | F | 372 | 39.2 | -2623.7 | -26.24 | -0.168 | 0.48 | -27.84 | -1.04 | 0.98 | 2209.1 | -2776.4 | -14.71 |
| NIFTYBEES | ETF | 60m | R1h | - | 422 | 33.2 | -2518.8 | -25.19 | -0.141 | 0.41 | -25.34 | -0.77 | 0.68 | 2513.2 | -2627.2 | -14.08 |
| NIFTYBEES | ETF | 60m | R1h | F | 327 | 33.3 | -2042.7 | -20.43 | -0.144 | 0.41 | -20.65 | -0.76 | 0.68 | 2012.5 | -2150.3 | -11.26 |
| NIFTYBEES | ETF | 60m | R2 | - | 480 | 19.8 | -2641.7 | -26.42 | -0.132 | 0.19 | -26.45 | -0.64 | 0.33 | 2915.0 | -2695.8 | -14.82 |
| NIFTYBEES | ETF | 60m | R2 | F | 371 | 20.8 | -2063.7 | -20.64 | -0.129 | 0.2 | -20.67 | -0.65 | 0.34 | 2340.6 | -2119.7 | -11.38 |
| NIFTYBEES | ETF | 60m | R4 | - | 81 | 45.7 | -226.9 | -2.27 | -0.057 | 0.77 | -3.53 | -0.7 | 1.03 | 568.3 | -381.3 | -1.19 |
| NIFTYBEES | ETF | 60m | R4 | F | 67 | 47.8 | -65.0 | -0.65 | -0.019 | 0.91 | -1.59 | -0.55 | 1.01 | 475.7 | -219.4 | -0.34 |
| NSEI | index check | 60m | B0 | - | 0 |  | 0.0 | 0.0 |  |  | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| NSEI | index check | 60m | B0 | F | 0 |  | 0.0 | 0.0 |  |  | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| NSEI | index check | 60m | B1 | - | 483 | 40.0 | -3510.9 | -35.11 | -0.178 | 0.49 | -35.43 | -1.15 | 0.96 | 2889.8 | -3686.6 | -20.2 |
| NSEI | index check | 60m | B1 | F | 373 | 41.6 | -2704.3 | -27.04 | -0.168 | 0.49 | -28.06 | -1.03 | 0.96 | 2315.2 | -2868.6 | -15.17 |
| NSEI | index check | 60m | R1h | - | 427 | 36.3 | -2398.5 | -23.98 | -0.128 | 0.48 | -24.82 | -0.62 | 0.84 | 2699.0 | -2548.5 | -13.33 |
| NSEI | index check | 60m | R1h | F | 327 | 36.7 | -1925.2 | -19.25 | -0.13 | 0.47 | -19.66 | -0.62 | 0.84 | 2135.5 | -2055.2 | -10.56 |
| NSEI | index check | 60m | R2 | - | 482 | 21.0 | -2852.0 | -28.52 | -0.139 | 0.2 | -28.52 | -0.68 | 0.31 | 2977.3 | -2906.9 | -16.07 |
| NSEI | index check | 60m | R2 | F | 373 | 21.7 | -2241.3 | -22.41 | -0.136 | 0.21 | -22.41 | -0.68 | 0.31 | 2403.4 | -2297.8 | -12.4 |
| NSEI | index check | 60m | R4 | - | 88 | 36.4 | -660.2 | -6.6 | -0.154 | 0.51 | -6.6 | -0.65 | 0.98 | 617.4 | -805.6 | -3.5 |
| NSEI | index check | 60m | R4 | F | 72 | 38.9 | -445.0 | -4.45 | -0.126 | 0.58 | -4.45 | -0.61 | 0.98 | 511.0 | -593.4 | -2.35 |
| BANKBEES | ETF | 60m | B0 | - | 0 |  | 0.0 | 0.0 |  |  | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| BANKBEES | ETF | 60m | B0 | F | 0 |  | 0.0 | 0.0 |  |  | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| BANKBEES | ETF | 60m | B1 | - | 483 | 38.1 | -2918.5 | -29.18 | -0.15 | 0.57 | -31.08 | -1.8 | 1.17 | 2722.5 | -3086.0 | -16.48 |
| BANKBEES | ETF | 60m | B1 | F | 373 | 39.1 | -2283.2 | -22.83 | -0.151 | 0.58 | -25.37 | -1.18 | 1.17 | 2149.6 | -2456.1 | -12.65 |
| BANKBEES | ETF | 60m | R1h | - | 435 | 37.0 | -2115.1 | -21.15 | -0.119 | 0.54 | -21.87 | -0.68 | 1.02 | 2568.8 | -2267.5 | -11.66 |
| BANKBEES | ETF | 60m | R1h | F | 341 | 37.2 | -1828.6 | -18.29 | -0.125 | 0.5 | -18.75 | -0.68 | 0.98 | 2092.3 | -1981.0 | -10.0 |
| BANKBEES | ETF | 60m | R2 | - | 482 | 23.2 | -2636.5 | -26.37 | -0.138 | 0.23 | -26.38 | -0.73 | 0.75 | 2770.4 | -2731.2 | -14.76 |
| BANKBEES | ETF | 60m | R2 | F | 373 | 22.8 | -2144.8 | -21.45 | -0.138 | 0.24 | -21.45 | -0.69 | 0.71 | 2266.1 | -2239.5 | -11.83 |
| BANKBEES | ETF | 60m | R4 | - | 88 | 37.5 | -601.4 | -6.01 | -0.145 | 0.56 | -6.27 | -0.74 | 1.29 | 587.1 | -778.8 | -3.18 |
| BANKBEES | ETF | 60m | R4 | F | 70 | 37.1 | -514.0 | -5.14 | -0.159 | 0.53 | -5.39 | -0.73 | 1.27 | 469.2 | -681.4 | -2.72 |
| NSEBANK | index check | 60m | B0 | - | 0 |  | 0.0 | 0.0 |  |  | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| NSEBANK | index check | 60m | B0 | F | 0 |  | 0.0 | 0.0 |  |  | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| NSEBANK | index check | 60m | B1 | - | 483 | 39.8 | -2507.7 | -25.08 | -0.118 | 0.66 | -26.61 | -1.91 | 1.51 | 3071.1 | -2716.3 | -13.98 |
| NSEBANK | index check | 60m | B1 | F | 373 | 39.9 | -1876.6 | -18.77 | -0.11 | 0.67 | -21.16 | -1.21 | 1.51 | 2426.8 | -2080.8 | -10.28 |
| NSEBANK | index check | 60m | R1h | - | 430 | 35.6 | -2519.7 | -25.2 | -0.134 | 0.5 | -26.23 | -0.73 | 1.06 | 2680.6 | -2679.5 | -14.06 |
| NSEBANK | index check | 60m | R1h | F | 335 | 35.8 | -2051.8 | -20.52 | -0.136 | 0.49 | -21.8 | -0.73 | 1.06 | 2162.1 | -2216.7 | -11.29 |
| NSEBANK | index check | 60m | R2 | - | 482 | 27.0 | -2586.4 | -25.86 | -0.124 | 0.3 | -25.9 | -0.57 | 0.7 | 3011.2 | -2696.7 | -14.46 |
| NSEBANK | index check | 60m | R2 | F | 373 | 27.9 | -1940.9 | -19.41 | -0.115 | 0.33 | -19.44 | -0.57 | 0.7 | 2444.1 | -2058.7 | -10.65 |
| NSEBANK | index check | 60m | R4 | - | 102 | 39.2 | -856.5 | -8.56 | -0.174 | 0.48 | -8.66 | -0.84 | 1.27 | 706.2 | -1043.2 | -4.56 |
| NSEBANK | index check | 60m | R4 | F | 85 | 41.2 | -686.8 | -6.87 | -0.166 | 0.47 | -6.96 | -0.75 | 1.27 | 593.5 | -854.2 | -3.64 |

## 60m results by regime period

net_% is relative to capital at the start of the period. index_move_% is the index's own move (first open to last close) in that period. Month labels 'selloff'/'rally' are the Market Strategist's; check them against index_move_%.

| instrument | rule | filter | period | from | to | trades | net_Rs | net_% | index_move_% |
|---|---|---|---|---|---|---|---|---|---|
| NIFTYBEES | B1 | - | 2025 H1 | 2024-12-26 | 2025-06-30 | 126 | -942.1 | -9.42 | 7.28 |
| NIFTYBEES | B1 | - | 2025 H2 | 2025-07-01 | 2025-12-31 | 124 | -993.0 | -10.96 | 2.28 |
| NIFTYBEES | B1 | - | 2026 H1 | 2026-01-01 | 2026-06-30 | 117 | -862.7 | -10.7 | -8.62 |
| NIFTYBEES | B1 | - | 2026 H2 | 2026-07-01 | 2026-12-18 | 115 | -534.4 | -7.42 | 7.95 |
| NIFTYBEES | B1 | - | Oct 2026 (selloff) | 2026-10-01 | 2026-10-30 | 20 | -86.7 | -1.29 | 2.26 |
| NIFTYBEES | B1 | - | Nov 2026 (rally) | 2026-11-02 | 2026-11-30 | 19 | 117.8 | 1.78 | 11.84 |
| NIFTYBEES | B1 | F | 2025 H1 | 2024-12-26 | 2025-06-30 | 97 | -911.8 | -9.12 | 7.28 |
| NIFTYBEES | B1 | F | 2025 H2 | 2025-07-01 | 2025-12-31 | 94 | -645.9 | -7.11 | 2.28 |
| NIFTYBEES | B1 | F | 2026 H1 | 2026-01-01 | 2026-06-30 | 91 | -684.4 | -8.11 | -8.62 |
| NIFTYBEES | B1 | F | 2026 H2 | 2026-07-01 | 2026-12-18 | 90 | -381.6 | -4.92 | 7.95 |
| NIFTYBEES | B1 | F | Oct 2026 (selloff) | 2026-10-01 | 2026-10-30 | 16 | -119.0 | -1.61 | 2.26 |
| NIFTYBEES | B1 | F | Nov 2026 (rally) | 2026-11-02 | 2026-11-30 | 15 | 179.2 | 2.46 | 11.84 |
| NIFTYBEES | R1h | - | 2025 H1 | 2024-12-26 | 2025-06-30 | 113 | -1097.2 | -10.97 | 7.28 |
| NIFTYBEES | R1h | - | 2025 H2 | 2025-07-01 | 2025-12-31 | 103 | -560.9 | -6.3 | 2.28 |
| NIFTYBEES | R1h | - | 2026 H1 | 2026-01-01 | 2026-06-30 | 104 | -592.1 | -7.1 | -8.62 |
| NIFTYBEES | R1h | - | 2026 H2 | 2026-07-01 | 2026-12-18 | 102 | -268.7 | -3.47 | 7.95 |
| NIFTYBEES | R1h | - | Oct 2026 (selloff) | 2026-10-01 | 2026-10-30 | 20 | 62.1 | 0.83 | 2.26 |
| NIFTYBEES | R1h | - | Nov 2026 (rally) | 2026-11-02 | 2026-11-30 | 19 | 34.4 | 0.46 | 11.84 |
| NIFTYBEES | R1h | F | 2025 H1 | 2024-12-26 | 2025-06-30 | 90 | -907.4 | -9.07 | 7.28 |
| NIFTYBEES | R1h | F | 2025 H2 | 2025-07-01 | 2025-12-31 | 75 | -401.0 | -4.41 | 2.28 |
| NIFTYBEES | R1h | F | 2026 H1 | 2026-01-01 | 2026-06-30 | 81 | -505.9 | -5.82 | -8.62 |
| NIFTYBEES | R1h | F | 2026 H2 | 2026-07-01 | 2026-12-18 | 81 | -228.4 | -2.79 | 7.95 |
| NIFTYBEES | R1h | F | Oct 2026 (selloff) | 2026-10-01 | 2026-10-30 | 16 | 49.2 | 0.62 | 2.26 |
| NIFTYBEES | R1h | F | Nov 2026 (rally) | 2026-11-02 | 2026-11-30 | 15 | 31.5 | 0.39 | 11.84 |
| NIFTYBEES | R2 | - | 2025 H1 | 2024-12-26 | 2025-06-30 | 125 | -810.0 | -8.1 | 7.28 |
| NIFTYBEES | R2 | - | 2025 H2 | 2025-07-01 | 2025-12-31 | 123 | -711.1 | -7.74 | 2.28 |
| NIFTYBEES | R2 | - | 2026 H1 | 2026-01-01 | 2026-06-30 | 117 | -561.6 | -6.62 | -8.62 |
| NIFTYBEES | R2 | - | 2026 H2 | 2026-07-01 | 2026-12-18 | 115 | -559.0 | -7.06 | 7.95 |
| NIFTYBEES | R2 | - | Oct 2026 (selloff) | 2026-10-01 | 2026-10-30 | 20 | -91.7 | -1.21 | 2.26 |
| NIFTYBEES | R2 | - | Nov 2026 (rally) | 2026-11-02 | 2026-11-30 | 19 | -31.1 | -0.42 | 11.84 |
| NIFTYBEES | R2 | F | 2025 H1 | 2024-12-26 | 2025-06-30 | 97 | -632.1 | -6.32 | 7.28 |
| NIFTYBEES | R2 | F | 2025 H2 | 2025-07-01 | 2025-12-31 | 93 | -540.1 | -5.77 | 2.28 |
| NIFTYBEES | R2 | F | 2026 H1 | 2026-01-01 | 2026-06-30 | 91 | -435.6 | -4.93 | -8.62 |
| NIFTYBEES | R2 | F | 2026 H2 | 2026-07-01 | 2026-12-18 | 90 | -455.8 | -5.43 | 7.95 |
| NIFTYBEES | R2 | F | Oct 2026 (selloff) | 2026-10-01 | 2026-10-30 | 16 | -112.6 | -1.39 | 2.26 |
| NIFTYBEES | R2 | F | Nov 2026 (rally) | 2026-11-02 | 2026-11-30 | 15 | -9.5 | -0.12 | 11.84 |
| NIFTYBEES | R4 | - | 2025 H1 | 2024-12-26 | 2025-06-30 | 20 | -54.2 | -0.54 | 7.28 |
| NIFTYBEES | R4 | - | 2025 H2 | 2025-07-01 | 2025-12-31 | 5 | 72.1 | 0.72 | 2.28 |
| NIFTYBEES | R4 | - | 2026 H1 | 2026-01-01 | 2026-06-30 | 40 | -204.6 | -2.04 | -8.62 |
| NIFTYBEES | R4 | - | 2026 H2 | 2026-07-01 | 2026-12-18 | 16 | -40.3 | -0.41 | 7.95 |
| NIFTYBEES | R4 | - | Oct 2026 (selloff) | 2026-10-01 | 2026-10-30 | 2 | 11.7 | 0.12 | 2.26 |
| NIFTYBEES | R4 | - | Nov 2026 (rally) | 2026-11-02 | 2026-11-30 | 5 | -53.0 | -0.54 | 11.84 |
| NIFTYBEES | R4 | F | 2025 H1 | 2024-12-26 | 2025-06-30 | 18 | -40.3 | -0.4 | 7.28 |
| NIFTYBEES | R4 | F | 2025 H2 | 2025-07-01 | 2025-12-31 | 4 | 48.4 | 0.49 | 2.28 |
| NIFTYBEES | R4 | F | 2026 H1 | 2026-01-01 | 2026-06-30 | 31 | -59.3 | -0.59 | -8.62 |
| NIFTYBEES | R4 | F | 2026 H2 | 2026-07-01 | 2026-12-18 | 14 | -13.9 | -0.14 | 7.95 |
| NIFTYBEES | R4 | F | Oct 2026 (selloff) | 2026-10-01 | 2026-10-30 | 2 | 12.3 | 0.12 | 2.26 |
| NIFTYBEES | R4 | F | Nov 2026 (rally) | 2026-11-02 | 2026-11-30 | 4 | -33.4 | -0.34 | 11.84 |
| NSEI | B1 | - | 2025 H1 | 2024-12-26 | 2025-06-30 | 126 | -694.1 | -6.94 | 7.28 |
| NSEI | B1 | - | 2025 H2 | 2025-07-01 | 2025-12-31 | 125 | -1047.9 | -11.26 | 2.28 |
| NSEI | B1 | - | 2026 H1 | 2026-01-01 | 2026-06-30 | 117 | -1009.4 | -12.22 | -8.62 |
| NSEI | B1 | - | 2026 H2 | 2026-07-01 | 2026-12-18 | 115 | -759.5 | -10.48 | 7.95 |
| NSEI | B1 | - | Oct 2026 (selloff) | 2026-10-01 | 2026-10-30 | 20 | -117.3 | -1.76 | 2.26 |
| NSEI | B1 | - | Nov 2026 (rally) | 2026-11-02 | 2026-11-30 | 19 | 51.1 | 0.78 | 11.84 |
| NSEI | B1 | F | 2025 H1 | 2024-12-26 | 2025-06-30 | 97 | -734.9 | -7.35 | 7.28 |
| NSEI | B1 | F | 2025 H2 | 2025-07-01 | 2025-12-31 | 95 | -711.5 | -7.68 | 2.28 |
| NSEI | B1 | F | 2026 H1 | 2026-01-01 | 2026-06-30 | 91 | -751.0 | -8.78 | -8.62 |
| NSEI | B1 | F | 2026 H2 | 2026-07-01 | 2026-12-18 | 90 | -506.9 | -6.5 | 7.95 |
| NSEI | B1 | F | Oct 2026 (selloff) | 2026-10-01 | 2026-10-30 | 16 | -146.3 | -1.98 | 2.26 |
| NSEI | B1 | F | Nov 2026 (rally) | 2026-11-02 | 2026-11-30 | 15 | 130.1 | 1.79 | 11.84 |
| NSEI | R1h | - | 2025 H1 | 2024-12-26 | 2025-06-30 | 117 | -902.0 | -9.02 | 7.28 |
| NSEI | R1h | - | 2025 H2 | 2025-07-01 | 2025-12-31 | 108 | -442.4 | -4.86 | 2.28 |
| NSEI | R1h | - | 2026 H1 | 2026-01-01 | 2026-06-30 | 107 | -745.5 | -8.61 | -8.62 |
| NSEI | R1h | - | 2026 H2 | 2026-07-01 | 2026-12-18 | 95 | -308.6 | -3.9 | 7.95 |
| NSEI | R1h | - | Oct 2026 (selloff) | 2026-10-01 | 2026-10-30 | 20 | 33.6 | 0.44 | 2.26 |
| NSEI | R1h | - | Nov 2026 (rally) | 2026-11-02 | 2026-11-30 | 14 | 43.6 | 0.57 | 11.84 |
| NSEI | R1h | F | 2025 H1 | 2024-12-26 | 2025-06-30 | 91 | -717.6 | -7.18 | 7.28 |
| NSEI | R1h | F | 2025 H2 | 2025-07-01 | 2025-12-31 | 81 | -289.4 | -3.12 | 2.28 |
| NSEI | R1h | F | 2026 H1 | 2026-01-01 | 2026-06-30 | 81 | -629.4 | -7.0 | -8.62 |
| NSEI | R1h | F | 2026 H2 | 2026-07-01 | 2026-12-18 | 74 | -288.8 | -3.45 | 7.95 |
| NSEI | R1h | F | Oct 2026 (selloff) | 2026-10-01 | 2026-10-30 | 16 | 12.5 | 0.15 | 2.26 |
| NSEI | R1h | F | Nov 2026 (rally) | 2026-11-02 | 2026-11-30 | 10 | 23.0 | 0.28 | 11.84 |
| NSEI | R2 | - | 2025 H1 | 2024-12-26 | 2025-06-30 | 125 | -904.9 | -9.05 | 7.28 |
| NSEI | R2 | - | 2025 H2 | 2025-07-01 | 2025-12-31 | 125 | -780.5 | -8.58 | 2.28 |
| NSEI | R2 | - | 2026 H1 | 2026-01-01 | 2026-06-30 | 117 | -597.6 | -7.19 | -8.62 |
| NSEI | R2 | - | 2026 H2 | 2026-07-01 | 2026-12-18 | 115 | -569.0 | -7.37 | 7.95 |
| NSEI | R2 | - | Oct 2026 (selloff) | 2026-10-01 | 2026-10-30 | 20 | -98.5 | -1.34 | 2.26 |
| NSEI | R2 | - | Nov 2026 (rally) | 2026-11-02 | 2026-11-30 | 19 | -66.6 | -0.92 | 11.84 |
| NSEI | R2 | F | 2025 H1 | 2024-12-26 | 2025-06-30 | 97 | -684.7 | -6.85 | 7.28 |
| NSEI | R2 | F | 2025 H2 | 2025-07-01 | 2025-12-31 | 95 | -605.7 | -6.5 | 2.28 |
| NSEI | R2 | F | 2026 H1 | 2026-01-01 | 2026-06-30 | 91 | -444.3 | -5.1 | -8.62 |
| NSEI | R2 | F | 2026 H2 | 2026-07-01 | 2026-12-18 | 90 | -506.6 | -6.13 | 7.95 |
| NSEI | R2 | F | Oct 2026 (selloff) | 2026-10-01 | 2026-10-30 | 16 | -120.3 | -1.51 | 2.26 |
| NSEI | R2 | F | Nov 2026 (rally) | 2026-11-02 | 2026-11-30 | 15 | -50.7 | -0.65 | 11.84 |
| NSEI | R4 | - | 2025 H1 | 2024-12-26 | 2025-06-30 | 24 | -348.4 | -3.48 | 7.28 |
| NSEI | R4 | - | 2025 H2 | 2025-07-01 | 2025-12-31 | 4 | 94.6 | 0.98 | 2.28 |
| NSEI | R4 | - | 2026 H1 | 2026-01-01 | 2026-06-30 | 39 | -257.3 | -2.64 | -8.62 |
| NSEI | R4 | - | 2026 H2 | 2026-07-01 | 2026-12-18 | 21 | -149.1 | -1.57 | 7.95 |
| NSEI | R4 | - | Oct 2026 (selloff) | 2026-10-01 | 2026-10-30 | 2 | -1.3 | -0.01 | 2.26 |
| NSEI | R4 | - | Nov 2026 (rally) | 2026-11-02 | 2026-11-30 | 6 | -88.3 | -0.93 | 11.84 |
| NSEI | R4 | F | 2025 H1 | 2024-12-26 | 2025-06-30 | 21 | -294.8 | -2.95 | 7.28 |
| NSEI | R4 | F | 2025 H2 | 2025-07-01 | 2025-12-31 | 3 | 68.3 | 0.7 | 2.28 |
| NSEI | R4 | F | 2026 H1 | 2026-01-01 | 2026-06-30 | 29 | -99.5 | -1.02 | -8.62 |
| NSEI | R4 | F | 2026 H2 | 2026-07-01 | 2026-12-18 | 19 | -119.0 | -1.23 | 7.95 |
| NSEI | R4 | F | Oct 2026 (selloff) | 2026-10-01 | 2026-10-30 | 2 | -1.3 | -0.01 | 2.26 |
| NSEI | R4 | F | Nov 2026 (rally) | 2026-11-02 | 2026-11-30 | 5 | -63.2 | -0.65 | 11.84 |
| BANKBEES | B1 | - | 2025 H1 | 2024-12-26 | 2025-06-30 | 126 | -843.4 | -8.43 | 11.43 |
| BANKBEES | B1 | - | 2025 H2 | 2025-07-01 | 2025-12-31 | 125 | -976.7 | -10.67 | 3.91 |
| BANKBEES | B1 | - | 2026 H1 | 2026-01-01 | 2026-06-30 | 117 | -667.9 | -8.17 | -3.32 |
| BANKBEES | B1 | - | 2026 H2 | 2026-07-01 | 2026-12-18 | 115 | -430.4 | -5.73 | 11.14 |
| BANKBEES | B1 | - | Oct 2026 (selloff) | 2026-10-01 | 2026-10-30 | 20 | -131.9 | -1.87 | 0.2 |
| BANKBEES | B1 | - | Nov 2026 (rally) | 2026-11-02 | 2026-11-30 | 19 | 207.3 | 2.99 | 16.81 |
| BANKBEES | B1 | F | 2025 H1 | 2024-12-26 | 2025-06-30 | 97 | -741.2 | -7.41 | 11.43 |
| BANKBEES | B1 | F | 2025 H2 | 2025-07-01 | 2025-12-31 | 95 | -768.6 | -8.3 | 3.91 |
| BANKBEES | B1 | F | 2026 H1 | 2026-01-01 | 2026-06-30 | 91 | -572.4 | -6.74 | -3.32 |
| BANKBEES | B1 | F | 2026 H2 | 2026-07-01 | 2026-12-18 | 90 | -201.0 | -2.54 | 11.14 |
| BANKBEES | B1 | F | Oct 2026 (selloff) | 2026-10-01 | 2026-10-30 | 16 | -139.1 | -1.82 | 0.2 |
| BANKBEES | B1 | F | Nov 2026 (rally) | 2026-11-02 | 2026-11-30 | 15 | 316.2 | 4.21 | 16.81 |
| BANKBEES | R1h | - | 2025 H1 | 2024-12-26 | 2025-06-30 | 119 | -810.0 | -8.1 | 11.43 |
| BANKBEES | R1h | - | 2025 H2 | 2025-07-01 | 2025-12-31 | 108 | -608.8 | -6.62 | 3.91 |
| BANKBEES | R1h | - | 2026 H1 | 2026-01-01 | 2026-06-30 | 103 | -335.4 | -3.91 | -3.32 |
| BANKBEES | R1h | - | 2026 H2 | 2026-07-01 | 2026-12-18 | 105 | -360.9 | -4.38 | 11.14 |
| BANKBEES | R1h | - | Oct 2026 (selloff) | 2026-10-01 | 2026-10-30 | 16 | -43.2 | -0.55 | 0.2 |
| BANKBEES | R1h | - | Nov 2026 (rally) | 2026-11-02 | 2026-11-30 | 19 | 94.6 | 1.21 | 16.81 |
| BANKBEES | R1h | F | 2025 H1 | 2024-12-26 | 2025-06-30 | 92 | -707.9 | -7.08 | 11.43 |
| BANKBEES | R1h | F | 2025 H2 | 2025-07-01 | 2025-12-31 | 84 | -399.7 | -4.3 | 3.91 |
| BANKBEES | R1h | F | 2026 H1 | 2026-01-01 | 2026-06-30 | 82 | -437.9 | -4.92 | -3.32 |
| BANKBEES | R1h | F | 2026 H2 | 2026-07-01 | 2026-12-18 | 83 | -283.0 | -3.35 | 11.14 |
| BANKBEES | R1h | F | Oct 2026 (selloff) | 2026-10-01 | 2026-10-30 | 12 | -15.1 | -0.19 | 0.2 |
| BANKBEES | R1h | F | Nov 2026 (rally) | 2026-11-02 | 2026-11-30 | 15 | 81.3 | 1.0 | 16.81 |
| BANKBEES | R2 | - | 2025 H1 | 2024-12-26 | 2025-06-30 | 125 | -925.3 | -9.25 | 11.43 |
| BANKBEES | R2 | - | 2025 H2 | 2025-07-01 | 2025-12-31 | 125 | -720.6 | -7.94 | 3.91 |
| BANKBEES | R2 | - | 2026 H1 | 2026-01-01 | 2026-06-30 | 117 | -459.4 | -5.5 | -3.32 |
| BANKBEES | R2 | - | 2026 H2 | 2026-07-01 | 2026-12-18 | 115 | -531.2 | -6.73 | 11.14 |
| BANKBEES | R2 | - | Oct 2026 (selloff) | 2026-10-01 | 2026-10-30 | 20 | -85.4 | -1.13 | 0.2 |
| BANKBEES | R2 | - | Nov 2026 (rally) | 2026-11-02 | 2026-11-30 | 19 | -47.2 | -0.63 | 16.81 |
| BANKBEES | R2 | F | 2025 H1 | 2024-12-26 | 2025-06-30 | 97 | -678.7 | -6.79 | 11.43 |
| BANKBEES | R2 | F | 2025 H2 | 2025-07-01 | 2025-12-31 | 95 | -570.1 | -6.12 | 3.91 |
| BANKBEES | R2 | F | 2026 H1 | 2026-01-01 | 2026-06-30 | 91 | -402.4 | -4.6 | -3.32 |
| BANKBEES | R2 | F | 2026 H2 | 2026-07-01 | 2026-12-18 | 90 | -493.5 | -5.91 | 11.14 |
| BANKBEES | R2 | F | Oct 2026 (selloff) | 2026-10-01 | 2026-10-30 | 16 | -90.1 | -1.12 | 0.2 |
| BANKBEES | R2 | F | Nov 2026 (rally) | 2026-11-02 | 2026-11-30 | 15 | -53.2 | -0.67 | 16.81 |
| BANKBEES | R4 | - | 2025 H1 | 2024-12-26 | 2025-06-30 | 19 | -208.0 | -2.08 | 11.43 |
| BANKBEES | R4 | - | 2025 H2 | 2025-07-01 | 2025-12-31 | 5 | 112.4 | 1.15 | 3.91 |
| BANKBEES | R4 | - | 2026 H1 | 2026-01-01 | 2026-06-30 | 44 | -353.2 | -3.57 | -3.32 |
| BANKBEES | R4 | - | 2026 H2 | 2026-07-01 | 2026-12-18 | 20 | -152.5 | -1.6 | 11.14 |
| BANKBEES | R4 | - | Oct 2026 (selloff) | 2026-10-01 | 2026-10-30 | 2 | 9.1 | 0.1 | 0.2 |
| BANKBEES | R4 | - | Nov 2026 (rally) | 2026-11-02 | 2026-11-30 | 8 | -166.1 | -1.74 | 16.81 |
| BANKBEES | R4 | F | 2025 H1 | 2024-12-26 | 2025-06-30 | 16 | -205.7 | -2.06 | 11.43 |
| BANKBEES | R4 | F | 2025 H2 | 2025-07-01 | 2025-12-31 | 3 | 65.5 | 0.67 | 3.91 |
| BANKBEES | R4 | F | 2026 H1 | 2026-01-01 | 2026-06-30 | 34 | -220.8 | -2.24 | -3.32 |
| BANKBEES | R4 | F | 2026 H2 | 2026-07-01 | 2026-12-18 | 17 | -153.0 | -1.59 | 11.14 |
| BANKBEES | R4 | F | Oct 2026 (selloff) | 2026-10-01 | 2026-10-30 | 1 | 18.1 | 0.19 | 0.2 |
| BANKBEES | R4 | F | Nov 2026 (rally) | 2026-11-02 | 2026-11-30 | 6 | -177.9 | -1.85 | 16.81 |
| NSEBANK | B1 | - | 2025 H1 | 2024-12-26 | 2025-06-30 | 126 | -422.2 | -4.22 | 11.43 |
| NSEBANK | B1 | - | 2025 H2 | 2025-07-01 | 2025-12-31 | 125 | -754.3 | -7.88 | 3.91 |
| NSEBANK | B1 | - | 2026 H1 | 2026-01-01 | 2026-06-30 | 117 | -721.8 | -8.18 | -3.32 |
| NSEBANK | B1 | - | 2026 H2 | 2026-07-01 | 2026-12-18 | 115 | -609.4 | -7.52 | 11.14 |
| NSEBANK | B1 | - | Oct 2026 (selloff) | 2026-10-01 | 2026-10-30 | 20 | -181.8 | -2.4 | 0.2 |
| NSEBANK | B1 | - | Nov 2026 (rally) | 2026-11-02 | 2026-11-30 | 19 | 194.2 | 2.63 | 16.81 |
| NSEBANK | B1 | F | 2025 H1 | 2024-12-26 | 2025-06-30 | 97 | -440.5 | -4.4 | 11.43 |
| NSEBANK | B1 | F | 2025 H2 | 2025-07-01 | 2025-12-31 | 95 | -609.5 | -6.38 | 3.91 |
| NSEBANK | B1 | F | 2026 H1 | 2026-01-01 | 2026-06-30 | 91 | -534.0 | -5.97 | -3.32 |
| NSEBANK | B1 | F | 2026 H2 | 2026-07-01 | 2026-12-18 | 90 | -292.7 | -3.48 | 11.14 |
| NSEBANK | B1 | F | Oct 2026 (selloff) | 2026-10-01 | 2026-10-30 | 16 | -178.8 | -2.2 | 0.2 |
| NSEBANK | B1 | F | Nov 2026 (rally) | 2026-11-02 | 2026-11-30 | 15 | 302.8 | 3.82 | 16.81 |
| NSEBANK | R1h | - | 2025 H1 | 2024-12-26 | 2025-06-30 | 107 | -838.9 | -8.39 | 11.43 |
| NSEBANK | R1h | - | 2025 H2 | 2025-07-01 | 2025-12-31 | 111 | -783.8 | -8.56 | 3.91 |
| NSEBANK | R1h | - | 2026 H1 | 2026-01-01 | 2026-06-30 | 110 | -571.5 | -6.82 | -3.32 |
| NSEBANK | R1h | - | 2026 H2 | 2026-07-01 | 2026-12-18 | 102 | -325.6 | -4.17 | 11.14 |
| NSEBANK | R1h | - | Oct 2026 (selloff) | 2026-10-01 | 2026-10-30 | 19 | -32.5 | -0.43 | 0.2 |
| NSEBANK | R1h | - | Nov 2026 (rally) | 2026-11-02 | 2026-11-30 | 18 | 58.9 | 0.79 | 16.81 |
| NSEBANK | R1h | F | 2025 H1 | 2024-12-26 | 2025-06-30 | 85 | -676.0 | -6.76 | 11.43 |
| NSEBANK | R1h | F | 2025 H2 | 2025-07-01 | 2025-12-31 | 84 | -543.5 | -5.83 | 3.91 |
| NSEBANK | R1h | F | 2026 H1 | 2026-01-01 | 2026-06-30 | 86 | -596.7 | -6.8 | -3.32 |
| NSEBANK | R1h | F | 2026 H2 | 2026-07-01 | 2026-12-18 | 80 | -235.7 | -2.88 | 11.14 |
| NSEBANK | R1h | F | Oct 2026 (selloff) | 2026-10-01 | 2026-10-30 | 15 | 2.0 | 0.03 | 0.2 |
| NSEBANK | R1h | F | Nov 2026 (rally) | 2026-11-02 | 2026-11-30 | 14 | 51.4 | 0.65 | 16.81 |
| NSEBANK | R2 | - | 2025 H1 | 2024-12-26 | 2025-06-30 | 125 | -940.2 | -9.4 | 11.43 |
| NSEBANK | R2 | - | 2025 H2 | 2025-07-01 | 2025-12-31 | 125 | -795.0 | -8.78 | 3.91 |
| NSEBANK | R2 | - | 2026 H1 | 2026-01-01 | 2026-06-30 | 117 | -219.5 | -2.66 | -3.32 |
| NSEBANK | R2 | - | 2026 H2 | 2026-07-01 | 2026-12-18 | 115 | -631.6 | -7.85 | 11.14 |
| NSEBANK | R2 | - | Oct 2026 (selloff) | 2026-10-01 | 2026-10-30 | 20 | -100.7 | -1.32 | 0.2 |
| NSEBANK | R2 | - | Nov 2026 (rally) | 2026-11-02 | 2026-11-30 | 19 | -38.3 | -0.51 | 16.81 |
| NSEBANK | R2 | F | 2025 H1 | 2024-12-26 | 2025-06-30 | 97 | -645.5 | -6.45 | 11.43 |
| NSEBANK | R2 | F | 2025 H2 | 2025-07-01 | 2025-12-31 | 95 | -592.3 | -6.33 | 3.91 |
| NSEBANK | R2 | F | 2026 H1 | 2026-01-01 | 2026-06-30 | 91 | -137.0 | -1.56 | -3.32 |
| NSEBANK | R2 | F | 2026 H2 | 2026-07-01 | 2026-12-18 | 90 | -566.1 | -6.56 | 11.14 |
| NSEBANK | R2 | F | Oct 2026 (selloff) | 2026-10-01 | 2026-10-30 | 16 | -106.2 | -1.28 | 0.2 |
| NSEBANK | R2 | F | Nov 2026 (rally) | 2026-11-02 | 2026-11-30 | 15 | -35.3 | -0.43 | 16.81 |
| NSEBANK | R4 | - | 2025 H1 | 2024-12-26 | 2025-06-30 | 26 | -370.5 | -3.7 | 11.43 |
| NSEBANK | R4 | - | 2025 H2 | 2025-07-01 | 2025-12-31 | 13 | -12.1 | -0.13 | 3.91 |
| NSEBANK | R4 | - | 2026 H1 | 2026-01-01 | 2026-06-30 | 42 | -423.7 | -4.41 | -3.32 |
| NSEBANK | R4 | - | 2026 H2 | 2026-07-01 | 2026-12-18 | 21 | -50.2 | -0.55 | 11.14 |
| NSEBANK | R4 | - | Oct 2026 (selloff) | 2026-10-01 | 2026-10-30 | 1 | 29.8 | 0.32 | 0.2 |
| NSEBANK | R4 | - | Nov 2026 (rally) | 2026-11-02 | 2026-11-30 | 5 | -94.7 | -1.03 | 16.81 |
| NSEBANK | R4 | F | 2025 H1 | 2024-12-26 | 2025-06-30 | 25 | -356.2 | -3.56 | 11.43 |
| NSEBANK | R4 | F | 2025 H2 | 2025-07-01 | 2025-12-31 | 11 | -27.4 | -0.28 | 3.91 |
| NSEBANK | R4 | F | 2026 H1 | 2026-01-01 | 2026-06-30 | 30 | -274.1 | -2.85 | -3.32 |
| NSEBANK | R4 | F | 2026 H2 | 2026-07-01 | 2026-12-18 | 19 | -29.0 | -0.31 | 11.14 |
| NSEBANK | R4 | F | Oct 2026 (selloff) | 2026-10-01 | 2026-10-30 | 1 | 30.4 | 0.32 | 0.2 |
| NSEBANK | R4 | F | Nov 2026 (rally) | 2026-11-02 | 2026-11-30 | 4 | -93.4 | -0.99 | 16.81 |

## Data notes

- NIFTYBEES 5m: dropped off-grid bar 2026-12-21 09:52:02
- NIFTYBEES 5m: dropped 2026-10-23: data starts at 09:50:00 not 09:15 (kept only as previous close)
- NIFTYBEES 5m: dropped 2026-12-21: only 8 bars (usual 75)
- NSEI 5m: dropped off-grid bar 2026-12-21 09:52:00
- NSEI 5m: dropped 2026-10-23: data starts at 09:50:00 not 09:15 (kept only as previous close)
- NSEI 5m: dropped 2026-12-21: only 8 bars (usual 75)
- BANKBEES 5m: dropped off-grid bar 2026-12-21 09:52:08
- BANKBEES 5m: dropped 2026-10-23: data starts at 09:50:00 not 09:15 (kept only as previous close)
- BANKBEES 5m: dropped 2026-12-21: only 8 bars (usual 75)
- NSEBANK 5m: dropped off-grid bar 2026-12-21 09:52:02
- NSEBANK 5m: dropped 2026-10-23: data starts at 09:50:00 not 09:15 (kept only as previous close)
- NSEBANK 5m: dropped 2026-12-21: only 8 bars (usual 75)
- NIFTYBEES 15m: dropped off-grid bar 2026-12-21 09:52:02
- NIFTYBEES 15m: dropped 2026-10-23: data starts at 09:45:00 not 09:15 (kept only as previous close)
- NIFTYBEES 15m: dropped 2026-12-21: only 3 bars (usual 25)
- NSEI 15m: dropped off-grid bar 2026-12-21 09:52:01
- NSEI 15m: dropped 2026-10-23: data starts at 09:45:00 not 09:15 (kept only as previous close)
- NSEI 15m: dropped 2026-12-21: only 3 bars (usual 25)
- BANKBEES 15m: dropped off-grid bar 2026-12-21 09:52:08
- BANKBEES 15m: dropped 2026-10-23: data starts at 09:45:00 not 09:15 (kept only as previous close)
- BANKBEES 15m: dropped 2026-12-21: only 3 bars (usual 25)
- NSEBANK 15m: dropped off-grid bar 2026-12-21 09:52:04
- NSEBANK 15m: dropped 2026-10-23: data starts at 09:45:00 not 09:15 (kept only as previous close)
- NSEBANK 15m: dropped 2026-12-21: only 3 bars (usual 25)
- NIFTYBEES 60m: dropped off-grid bar 2026-12-21 09:52:02
- NIFTYBEES 60m: dropped 2025-09-16: partial session, last bar starts 14:15:00
- NIFTYBEES 60m: dropped 2025-10-21: only 2 bars (usual 7)
- NIFTYBEES 60m: dropped 2026-04-20: only 3 bars (usual 7)
- NIFTYBEES 60m: dropped 2026-12-21: only 1 bars (usual 7)
- NSEI 60m: dropped off-grid bar 2026-12-21 09:52:02
- NSEI 60m: dropped 2025-02-01: weekend session (7 bars)
- NSEI 60m: dropped 2025-10-21: only 2 bars (usual 7)
- NSEI 60m: dropped 2026-04-20: only 2 bars (usual 7)
- NSEI 60m: dropped 2026-12-21: only 1 bars (usual 7)
- BANKBEES 60m: dropped off-grid bar 2026-12-21 09:52:08
- BANKBEES 60m: dropped 2025-10-21: only 2 bars (usual 7)
- BANKBEES 60m: dropped 2026-04-20: only 3 bars (usual 7)
- BANKBEES 60m: dropped 2026-12-21: only 1 bars (usual 7)
- NSEBANK 60m: dropped off-grid bar 2026-12-21 09:52:04
- NSEBANK 60m: dropped 2025-02-01: weekend session (7 bars)
- NSEBANK 60m: dropped 2025-10-21: only 2 bars (usual 7)
- NSEBANK 60m: dropped 2026-04-20: only 2 bars (usual 7)
- NSEBANK 60m: dropped 2026-12-21: only 1 bars (usual 7)

Other data quirks: Yahoo reports volume 0 for the index, and often for the ETFs' 09:15 bar (so the ETF VWAP usually starts from the 09:20 bar on those days).
