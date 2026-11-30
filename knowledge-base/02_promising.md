# Promising — not confirmed yet

"Speed" = how far price moved toward the level in the 30 min before the touch, in M5 ATRs.

## P1 — Very fast approach → the level breaks ⚠️ MOSTLY GONE on fair re-check (pass 4)
- Next-candle entry, speed ≥ 6, break 2R: USTEC +0.03 / −0.02R · US30 +0.22 / +0.02R. Only US30 2022–24 still looks good. Keep only as a "don't fade fast moves" caution.

<details><summary>original notes (biased test)</summary>

- v0 backtest: break-and-retest version only ~0.5 trades/month and mixed (USTEC −0.29 / −0.06R, US30 +0.87 / −0.67R). Too few trades to judge. Keep as a "don't fade" filter, not an entry.
- Speed ≥ 6 ATR, trade the break, stop 2.5 ATR, target 2R:
  USTEC IS +0.12R / OOS +0.14R · US30 IS +0.37R / OOS +0.07R
- Small samples (47–88 per cell). Speed 4–6 mixed on US30.
- Live trades agree: #13 sold into a fast breakout → stopped. #2/#3 bought into a fast drop → stopped.

</details>

## P2 — Withdrawn (see 03_rejected, drift fade)

<details><summary>original notes</summary>

- Speed < 0 (price was moving away, then a single poke into the level), fade with 1R target:
  USTEC +0.13 / +0.22R · US30 +0.16 / +0.09R — positive in all 4 samples, win rate 56–63%.
- Only a 1R target works; at 2R it fades out. → Scalp idea, not a runner.
</details>

## P3 — Pin bar at the level ⚠️ FAILED in v0 backtest (25 Nov) — see 03_rejected
- Fade on a pin bar, stop past the wick, 2R target:
  USTEC IS +0.07R / OOS +0.17R (n=369 / 286). US30 ≈ 0.
- USTEC pin bar after a fast approach: +0.37 / +0.45R (n=67 / 50) — but US30 doesn't agree.
- Of all candle types, only the long wick showed anything. Fits "what candle forms at the level is what matters".

## P4 — From the live trades (18 setups — observations only)
- **Best trades** = slow, overlapping pullback into a level, in the direction of the day's move (#4, #5, #6, #8).
- **Stops at fixed 70–80 pts** often sat just past the level and got wicked (#7, #14, #11/#12).
- **Winners cut early:** in London, price ran 2.2–4.5R after #1, #4, #5, #10; exits were ~1.1–1.6R. In the NY window, gains reversed (#8, #9 would have been stopped).
- **Stacking:** the 2 biggest losses (#11 −$23.76, #13 −$23.22) were 3–4 positions on one idea.

## P5 — US30-only hint: drift-then-poke fade, next-candle entry (pass 4)
- US30: 1R +0.07 / +0.16R · 2R +0.15 / +0.29R (n=259 / 140)
- USTEC: 1R −0.04 / +0.10R · 2R −0.07 / +0.06R → does not hold
- One index only = not confirmed. Re-test later with stricter rules before trusting.

## P6 — Deep sweeps (> 2 ATR past the level) that reclaim (pass 5)
> **AUDIT 25 Nov: REJECTED.** After correction, the 95% ranges include zero, US30 is negative in 2022–24, results flip by year, and this was 1 of 3 lucky slices out of 20 (about 6 expected by chance). Original text kept below.

- 2R: USTEC +0.06 / +0.16R · US30 −0.05 / +0.35R (n=49–133). 3 of 4 positive, small samples.
- Idea: a real stop-run goes deep and snaps back; a shallow poke means nothing (see C5).
