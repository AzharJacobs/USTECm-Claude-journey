# Portfolio v2 — NY momentum WITH the 20-day trend (25 Nov 2026)
Status: **strong candidate, not validated.** The trend filter came from studying losers across all years, so 2025–26 is not a blind test. Next: demo forward test.

## Why v1's drawdown was high (loser study)
- Losses came from choppy NY sessions: −0.65R avg vs +1.02R on clean trend days.
- 62% of losers were stopped within 30 min.
- Charts showed entries at the end of a move, on a spike candle or just before a reversal.
- Trades against the 20-day trend earned ≈ 0.
- USTEC and US30 lost on the same days, so losses doubled up.

## Fixes (tested on 2022–24, checked once on 2025–26)
- **F1:** only trade in the direction of the 20-day trend (yesterday's close vs its 20-day average). This is the biggest single fix.
- **F4:** don't open an S7 trade if the other index already has one open in the same direction.
- **More trades back:** S8 pullback on both indices, trend threshold 3 ATR.
- Rejected: the spike-candle filter and the skip-first-30-min filter (helped 2022–24, hurt 2025–26).

## Legs
S7 momentum (USTEC, US30) + S8 trend pullback (USTEC, US30). All NY session, stop 2 ATR, 2-hour time exit, and only with the 20-day trend.

## Results (today's spread + slippage)
| | v1 2022–24 | v1 2025–26 | **v2 2022–24** | **v2 2025–26** |
|---|---|---|---|---|
| Trades/day | 3.0 | 2.8 | **2.1** | **1.9** |
| Win rate | 36% | 37% | **40%** | **43%** |
| Avg R/trade | +0.076 | +0.072 | **+0.123 (t 2.9)** | **+0.127 (t 2.4)** |
| Max drawdown | −54R | −58R | **−45R** | **−38R** |
| Return ÷ DD | 3.3 | 1.7 | **4.4** | **3.1** |
| Typical 1-year DD | ~35R | ~35R | **~23R** | **~22R** |

By year: 2022 +95R · 2023 +57R · 2024 +45R · 2025 +119R · 2026 +2R (flat so far ⚠️).

## Fail-safe exits (25 Nov) — `results/exits_results.txt`
| Exit rule | Win% (22–24 / 25–26) | Avg R | Max DD |
|---|---|---|---|
| None (current) | 40 / 42 | +0.12 / +0.12 | −49 / −39 |
| Close half at +1R, stop to entry | 52 / 52 | +0.06 / +0.06 | −36 / −39 |
| Stop to entry at +1R | 33 / 35 | +0.12 / +0.10 | −44 / −41 |
| **Trail stop 1.5R behind the best price, once +1R** | **43 / 44** | **+0.09 / +0.09** | **−40 / −22** |
| Exit after 30 min if not +0.5R | 38 / 40 | +0.10 / +0.10 | −47 / −42 |
→ Trailing stop = best balance: a bit less profit, much smaller drawdown (25–26 DD halved). Adopted as the v2 fail-safe.

## Azhar's own exit tested (25 Nov) — `results/exits2_results.txt`
His habit: 2 positions, exit at ~+$30 if the market looks choppy or slow. With 2 × 0.1 lots and a ~75 pt stop, $30 ≈ 2R. With 2 × 0.05 lots, $30 ≈ 4R.
| Exit rule | Avg R (22–24 / 25–26) | Max DD |
|---|---|---|
| Hold (current) | +0.12 / +0.12 | −49 / −39 |
| His way: once +2R, exit if 30 min with no new high | +0.11 / +0.13 | −45 / −33 |
| His way at +4R | +0.12 / +0.12 | −46 / −38 |
| Fixed TP 2R | +0.05 / +0.10 | −42 / −40 |
| Trailing stop | +0.09 / +0.09 | −40 / −22 |
| **Trailing stop + his +2R stall exit** | **+0.09 / +0.10** | **−39 / −25** |
→ His stall exit is a good habit, much better than a fixed TP. Combined with the trailing stop it gives the smoothest result. Adopted for the EA.
