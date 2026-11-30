# Research log

## Pass 1 — 25 Nov 2026
- Parsed 4 MT5 reports → 30 positions, 18 setups. Checked: data clock = report clock = UTC.
- Charted + journaled setups 1–14 (15–18 have no data).
- Tested: time-of-day whipsaw, ~3,200 level touches per index (fade/break/retest), approach speed, entry candle types, H4 trend filter.
- Result: 3 confirmed, 4 promising, 6 rejected. Strategy v0 drafted.
- Biggest lesson: levels + basic candles = no edge. Edge hints come from approach speed, wick rejection, and avoiding the NY open window.

## Pass 2 — 25 Nov 2026
- Backtested Strategy v0 exactly as drafted, 2022–Nov 2026, USTEC + US30.
- v0 overall weak (US30 negative OOS). Pin bar fade failed → rejected.
- Drift-then-poke fade held in all samples + 35/36 robustness settings → promoted to Confirmed (C4).
- Next: v1 = drift fade only, with stricter fills; then look for more levels to raise trade count.

## Pass 3 — 25 Nov 2026
- v1: drift fade only, with fair fills. Also caught a sign bug in my own v1 code (fixed before reporting).
- Edge disappeared. Cause: candle-order look-ahead in the old test, not the fill rule (zero-buffer fill still ≈0R).
- C4 withdrawn → rejected. New rule 5 added to README.
- Lesson: a result that looks clean on M5 entries at the touch candle needs M1 or next-candle entry before trusting it.

## Pass 4 — 25 Nov 2026
- Re-ran the level-touch study with entry on the NEXT candle open (removes candle-order bias, no M1 needed).
- C1, C2, C3 still hold. Pin bar / close-back tests were already fair (entered on candle close).
- P1 (fast approach → break) mostly disappeared. Drift fade survives only on US30 (P5).
- Result: still no tradeable edge from level touches alone.

## Pass 5 — 25 Nov 2026
- Sweep & reclaim test (next-candle entry, stop past sweep), ~2,100 events per index.
- Overall negative → rejected. Shallow sweeps + tight stops lose everywhere → C5.
- Deep sweeps (> 2 ATR) positive in 3 of 4 samples → P6.

## Audit — 25 Nov 2026 (requested by Azhar)
- Full review of the sweep-and-reclaim code. Found: entry candle could hit the target (breaks rule 5), wrong summer session clock (Monday PDH/PDL came from a 1-hour stub on 172 days), overlapping trades, costs too low (recorded spread 4–7 pts in 2022–24 vs 1.2–1.5 assumed), Asia window docs mismatch.
- Built sweep_v2 and proved it reproduces the original exactly, then applied each correction one at a time. Every correction made it worse; 0 of 120 stress settings positive.
- Deep sweeps (P6) rejected: not significant, flips by year, cherry-picked. C5 downgraded to observation.
- Originals untouched (checksums saved). New README rules 6–9.

## Round 2 — 25 Nov 2026: broad market research
- New corrected engine (NY session day, recorded / today spread + slippage, next-open entry, no target on the entry candle, one trade at a time).
- Explored without a strategy first: time-of-day, momentum vs reversion at 5/15/60 min, session links, compression, USTEC vs US30. Main find: the NY session trends; London and Asia don't; fades have no raw edge; costs decide everything.
- Pre-registered 6 opposing strategies (momentum, fades, breakouts, ORB, drive, Asia mean reversion). All lost at historic spreads.
- S7 (NY momentum + new session extreme) and S8 (NY trend pullback) were built on 2022–24 and frozen, then checked on 2025–26. Portfolio of S7 USTEC + S7 US30 + S8 US30: ~3 trades/day, +0.07R/trade at today's costs in both periods, PF 1.12, DD ~55R. Exploratory candidate, not validated.
- Charted 12 recent trades: winners = stair-step trend days; losers = spike exhaustion and late pullbacks.

## Round 4 — 25 Nov 2026: drawdown reduction
- Tested 6 pre-written ideas (daily loss limit, max trades/day, max open, over-stretch filter, breakeven, equity-curve filter).
- None reliably helped in both periods. Breakeven and the over-stretch filter looked great on 2022–24 but failed on 2025–26 → overfit.
- Monte Carlo: ~35R yearly DD is normal for this edge. The real levers are sizing, a better edge, and uncorrelated strategies.

## Round 5 — 25 Nov 2026: loser study
- Losses = choppy NY days and entries at the end of moves; trades against the 20-day trend ≈ 0R; both indices lose together.
- Trend filter + no doubling + S8 on both indices = portfolio v2: avg R 0.12–0.13 (t 2.4–2.9), DD −38/−45R, ~2 trades/day. 2026 flat so far.

## Correction — 25 Nov 2026 (evening)
- **Bug:** in `exits2.py` the "combo" exit (trailing + stall) was only switched on in a one-off run. London (L1, HA/HB), zones (Z), reversal (R1), the chop-day test and the "how often big trades happen" counts actually used plain hold-to-time exits.
- **Fixed and re-ran everything** (`results/rerun_fixed_exit.txt`): all conclusions unchanged (no edge in any of them).
- **Corrected portfolio v2 numbers with the real exit:** 56% losers (not 59%), ~47 trades/month, +4.2R/month. Trades ≥ 1.7R ≈ 5.5/month, ≥ 3R ≈ 1.6/month, ≥ 4.5R ≈ 0.6/month.
- **EA built:** `ea/NYMomentum_v2.mq5` plus a README with tester settings and reference numbers.

## MT5 tester run 1 — USTECm, 2025-01-01 → 2026-11-20 (25 Nov)
- **EA:** 520 trades, win 45%, PF 1.12, +$106 on $150 at 0.05 lots, max equity DD 40%.
- **Python reference:** 499 trades, win 47%, PF(R) 1.23.
- **In R:** EA +0.081R excl. bug trades vs Python ≈ +0.10R. S7 +0.15R (Py +0.21), S8 −0.02R (Py +0.03). → **Matches.**
- **Bug:** 23 Friday/holiday trades were held over the weekend (−0.51R avg). The tester stopped trading Fridays ~18:00–19:00 UTC. Fixed in v2.01: close 10 min before the session end, no entries within 40 min of it.
