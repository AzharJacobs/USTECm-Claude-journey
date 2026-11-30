# Strategy portfolio v1: NY momentum (status: EXPLORATORY CANDIDATE, not validated)

All rules were written before testing (`research_round2_2026-11-25/PREREG_2026-11-25.md`). Exits were picked on 2022–24 only, then frozen.
Costs: today's spread (USTEC 1.12, US30 1.3) + 0.5 pt slippage each way. Times in SAST: NY 09:30 = 16:30 SAST (Nov–Mar) / 15:30 SAST (Mar–Nov).

## The 3 legs
| Leg | When | Entry | Stop / exit |
|---|---|---|---|
| **S7 NYMB** (USTEC + US30) | NY 09:45–15:00 | The last 30 min moved ≥ 3 ATR AND this candle makes a new session high/low → go with it | Stop 2 ATR, no target, exit after 2 h or 15:55 NY |
| **S8 NYPB** (US30) | NY 10:30–15:00 | Cash session is up/down ≥ 4 ATR from the 09:30 open, and a candle dips into the 20-EMA and closes back on the trend side → go with the trend | Stop 2 ATR, no target, exit after 2 h or 15:55 NY |
S8 on USTEC was left out: it made money in 2022–24 but lost in 2025–26.

## Results (avg R per trade, today's costs)
| | 2022–24 | 2025–26 |
|---|---|---|
| S7 USTEC | +0.097 (t 1.4) | +0.020 (t 0.2) |
| S7 US30 | +0.065 (t 1.0) | +0.086 (t 1.0) |
| S8 US30 | +0.062 (t 1.0) | +0.120 (t 1.9) |
| **Portfolio** | **+0.076 (t 2.0)** | **+0.072 (t 1.5)** |

| Portfolio | 2022–24 | 2025–26 |
|---|---|---|
| Trades / day | 3.0 | 2.8 |
| Days with ≥ 1 trade | 94% | 92% |
| Win rate | 36% | 37% |
| Profit factor | 1.12 | 1.12 |
| Max drawdown | −54R | −58R |
| Positive months | 56% | 57% |
| Worst day | −10.4R | −8.0R |
| Longest run of losing days | 13 | 9 |
Legs are only loosely linked (daily correlation 0.10–0.33), so they complement each other.

## Honest weak points
1. **Thin edge.** Each leg alone is t ≈ 1. Only the portfolio reaches t 2.0, and only in 2022–24. → Does **not** meet the "Validated" rule (rule 9).
2. **Depends on today's low spread.** At the historic recorded spread it is ≈ 0. It still holds up to ~1.5 pt slippage each way, and fails at 2.5 pt.
3. **2026 so far ≈ flat (−4.6R)**, with Oct at −18R and Nov at +25R.
4. **Big drawdowns** (~55R). At $8 per R that is about −$440. Profit leans on a few trend days.
5. 2025–26 was seen during exploration (B1). It is a check, not a blind test.

## Before any real money
- Forward-test on demo for 1–2 months with these frozen rules, logging every trade with its spread and slippage.
- Next research (one at a time): (1) the over-stretch filter from the charts, (2) a non-NY strategy to add frequency at other hours.
