# NYMomentum_v2 EA (v2.01): how to test

**v2.01 fix:** the EA now closes its trades 10 min before the symbol's trading session ends, so nothing gets held over the weekend or a holiday. Optional `InpFridayCutoffNY` (e.g. 1200) blocks Friday entries after that NY time.

## Install
1. Copy `NYMomentum_v2.mq5` into `MQL5/Experts/` (MT5: File → Open Data Folder).
2. Open it in MetaEditor and press **Compile** (F7). Send me any errors.

## Strategy Tester settings
| Setting | Value |
|---|---|
| Expert | NYMomentum_v2 |
| Symbol | **USTECm** (run 1), then **US30m** (run 2) |
| Timeframe | **M5** |
| Dates | **2025-01-01 → 2026-11-20** |
| Modelling | **Every tick based on real ticks** |
| Deposit / leverage | your normal ones |
| Inputs | leave the defaults (0.05 lots, ServerUTCOffset = 0) |

After each run, send me the **Backtest tab screenshot** (or the HTML report) and the file `MQL5/Files/NYMomentum_v2_log.csv`. In the tester, that file is under `Tester/.../MQL5/Files`.

## What it should roughly match (my backtest, 2 Jan 2025 → 20 Nov 2026)
| | Trades | Win % | Profit factor |
|---|---|---|---|
| USTECm | ~500 | ~47% | ~1.2 |
| US30m | ~510 | ~41% | ~1.2 |

It's a match if trade count is within ±15%, win % within ±5 points, and profit factor above 1.

Expected differences:
- The single-symbol tester can't see the other index, so the "no doubling" rule is off there → slightly more S7 trades.
- My backtest applied the trend filter after simulating. The EA applies it before entry, so it can take a few trades my backtest skipped.
- Real ticks and real spreads differ from my M5 candles + 1.12/1.3 spread + 0.5 pt slippage.

## Rules inside the EA (all New York time; SAST = NY + 7 in US winter, NY + 6 in US summer)
- **S7 momentum (09:45–15:00 NY):** 30-min move ≥ 3 ATR and the candle makes a new session high/low → go with it.
- **S8 pullback (10:30–15:00 NY):** price ≥ 3 ATR from the 09:30 open, and a candle dips into the 20-EMA and closes back on the trend side → go with the trend.
- **Trend filter:** only trades in the direction of the 20-day trend (yesterday's close vs its 20-day average).
- **Stop:** 2 × ATR(50, M5).
- **Trailing:** once +1R, the stop trails 1.5R behind the best price.
- **Stall exit:** once +2R, close if there's no new best for 30 min.
- **Time exit:** after 120 min, or at 15:55 NY.
- **Lots:** fixed 0.05 by default. Set `InpRiskPct` (e.g. 1.0) to size by % risk instead.
- **Max 1 trade per strategy per symbol at a time.**
