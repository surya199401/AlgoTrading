# NSE daily scenario test

Capital Rs 10,000, Zerodha delivery charges (STT 0.1% each side, stamp, exchange, GST, Rs 15.34 DP charge per sell), 0.05% slippage. Index price stands in for its ETF (NIFTYBEES / BANKBEES).

## ^NSEI: 4725 days, 2007-09-17 to 2026-12-21

last candles: Wed 16 Dec 25666.70, Thu 17 Dec 25660.25, Fri 18 Dec 25728.55, Mon 21 Dec 25633.70

**trend 50/200, new risk (25% cap)**: total +15.8%, CAGR +0.8%/yr, max DD -11.7%, Calmar 0.07, Sharpe 0.25, 14 round trips (0.7/yr), wins 28.6%, fees Rs 302, kill-switch fires 1
  current signal on 2026-12-21: LONG (close 25633.70)
  risk: 2013-09-30: KILL SWITCH fire 1, equity 10102.79, drawdown 10.0% from peak 11229.51; paused until 2013-10-30; needs human review before resume
  risk: 2016-06-02: RESUME after fire 1 (approved, fresh entry), peak reset to 10083.62
**trend 50/200, no limits (100%)**: total +120.8%, CAGR +4.2%/yr, max DD -31.8%, Calmar 0.13, Sharpe 0.39, 14 round trips (0.7/yr), wins 35.7%, fees Rs 706, kill-switch fires 0
**ema 20/50, new risk**: total +45.3%, CAGR +2.0%/yr, max DD -9.2%, Calmar 0.21, Sharpe 0.56, 34 round trips (1.8/yr), wins 50.0%, fees Rs 754, kill-switch fires 0
**buy and hold (100%)**: total +469.4%, CAGR +9.5%/yr, max DD -59.9%, Calmar 0.16, Sharpe 0.55, 0 round trips (0.0/yr), wins 0.0%, fees Rs 12, kill-switch fires 0

## ^NSEBANK: 4740 days, 2007-09-17 to 2026-12-21

last candles: Wed 16 Dec 63250.95, Thu 17 Dec 63579.75, Fri 18 Dec 63909.60, Mon 21 Dec 63364.50

**trend 50/200, new risk (25% cap)**: total +18.3%, CAGR +0.9%/yr, max DD -13.9%, Calmar 0.06, Sharpe 0.23, 10 round trips (0.5/yr), wins 50.0%, fees Rs 219, kill-switch fires 2
  current signal on 2026-12-21: LONG (close 63364.50)
  risk: 2011-08-08: KILL SWITCH fire 1, equity 10990.59, drawdown 10.0% from peak 12215.04; paused until 2011-09-07; needs human review before resume
  risk: 2012-03-01: RESUME after fire 1 (approved, fresh entry), peak reset to 10971.38
  risk: 2020-03-13: KILL SWITCH fire 2, equity 11851.78, drawdown 10.5% from peak 13244.81; PERMANENT stop; needs human review before resume
**trend 50/200, no limits (100%)**: total +155.3%, CAGR +5.0%/yr, max DD -40.8%, Calmar 0.12, Sharpe 0.37, 14 round trips (0.7/yr), wins 50.0%, fees Rs 810, kill-switch fires 0
**ema 20/50, new risk**: total +49.6%, CAGR +2.1%/yr, max DD -13.7%, Calmar 0.15, Sharpe 0.45, 40 round trips (2.1/yr), wins 42.5%, fees Rs 906, kill-switch fires 1
**buy and hold (100%)**: total +814.0%, CAGR +12.2%/yr, max DD -68.8%, Calmar 0.18, Sharpe 0.56, 0 round trips (0.0/yr), wins 0.0%, fees Rs 12, kill-switch fires 0

## Return % by period (worst day %, max DD %)

### ^NSEI

| period | trend 50/200, new risk (25% cap) | trend 50/200, no limits (100%) | ema 20/50, new risk | buy and hold (100%) |
|---|---|---|---|---|
| 2008 crash (downtrend, high vol) | +0.0 (0.0, 0.0) 0t | +0.0 (0.0, 0.0) 0t | -6.5 (-2.2, -7.4) 2t | -50.8 (-12.2, -59.9) 0t |
| 2009-10 recovery (uptrend) | +10.4 (-1.5, -3.9) 0t | +41.7 (-5.8, -14.6) 0t | +18.1 (-1.9, -4.9) 2t | +96.6 (-5.8, -14.6) 0t |
| 2015-16 sideways | -0.8 (-0.7, -3.1) 1t | -16.8 (-5.9, -17.3) 2t | -4.4 (-1.4, -7.2) 5t | -8.6 (-5.9, -22.5) 0t |
| 2017 uptrend | +7.7 (-0.4, -1.2) 0t | +30.8 (-1.6, -4.1) 0t | +7.8 (-0.5, -1.2) 0t | +34.8 (-1.6, -4.1) 0t |
| 2020 Covid shock | -4.8 (-1.9, -5.8) 1t | -18.3 (-8.3, -21.6) 1t | -0.1 (-0.5, -1.1) 1t | -15.8 (-13.0, -37.6) 0t |
| 2020-21 uptrend | +14.1 (-1.2, -2.1) 0t | +56.5 (-3.8, -7.2) 0t | +14.8 (-1.2, -3.1) 1t | +90.2 (-3.8, -7.2) 0t |
| 2022 sideways / high vol | -4.6 (-1.6, -5.4) 2t | -13.4 (-4.8, -16.1) 2t | -2.5 (-0.8, -4.1) 5t | -3.2 (-4.8, -16.5) 0t |
| 2024-25 correction | -4.0 (-0.7, -4.2) 1t | -12.0 (-2.1, -12.8) 1t | -2.2 (-0.6, -2.2) 1t | -10.2 (-2.1, -15.7) 0t |
| Last 12 months | -3.1 (-0.5, -3.3) 1t | -11.4 (-2.1, -12.1) 1t | -1.3 (-0.5, -2.1) 2t | -2.1 (-3.3, -15.6) 0t |

### ^NSEBANK

| period | trend 50/200, new risk (25% cap) | trend 50/200, no limits (100%) | ema 20/50, new risk | buy and hold (100%) |
|---|---|---|---|---|
| 2008 crash (downtrend, high vol) | +0.0 (0.0, 0.0) 0t | +0.0 (0.0, 0.0) 0t | -11.8 (-2.0, -13.7) 4t | -58.3 (-12.6, -68.8) 0t |
| 2009-10 recovery (uptrend) | +18.8 (-2.2, -4.2) 0t | +75.0 (-8.2, -13.8) 0t | +26.8 (-2.9, -6.2) 2t | +192.8 (-8.2, -13.8) 0t |
| 2015-16 sideways | -5.7 (-2.3, -7.5) 1t | -15.0 (-6.9, -21.1) 1t | -2.0 (-1.7, -6.5) 4t | -9.2 (-6.9, -32.2) 0t |
| 2017 uptrend | +13.4 (-0.6, -1.7) 0t | +52.4 (-1.8, -5.2) 0t | +11.0 (-0.6, -1.6) 0t | +52.4 (-1.8, -5.2) 0t |
| 2020 Covid shock | -6.4 (-2.2, -7.5) 1t | -20.1 (-9.5, -23.9) 1t | +0.0 (0.0, 0.0) 0t | -28.3 (-16.7, -46.3) 0t |
| 2020-21 uptrend | +0.0 (0.0, 0.0) 0t | +39.3 (-5.1, -17.5) 0t | +12.1 (-1.6, -4.8) 2t | +98.1 (-6.7, -17.5) 0t |
| 2022 sideways / high vol | +0.0 (0.0, 0.0) 0t | -8.8 (-5.8, -17.7) 1t | -3.2 (-1.4, -5.6) 4t | +2.1 (-5.8, -18.3) 0t |
| 2024-25 correction | +0.0 (0.0, 0.0) 0t | -8.4 (-2.1, -10.8) 1t | -3.9 (-0.5, -4.1) 4t | -4.2 (-2.1, -11.1) 0t |
| Last 12 months | +0.0 (0.0, 0.0) 0t | -17.4 (-3.8, -23.2) 2t | -1.1 (-0.8, -3.2) 2t | +6.8 (-3.8, -18.3) 0t |

