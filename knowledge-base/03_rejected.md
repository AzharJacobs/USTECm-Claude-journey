# Rejected (tested, no edge)

| Idea | Result | Samples |
|---|---|---|
| Fade every first touch of Asia H/L, PDH/PDL (fixed 75 stop, 2R) | −0.003 to −0.05R | USTEC + US30, IS + OOS |
| Break every first touch | ≈ 0R | both |
| Break-and-retest of every level (no speed filter) | −0.005 to −0.08R | both |
| "Close back" candle confirmation | −0.003 to −0.12R | both |
| Engulfing candle at level | mostly negative | both |
| Only trade fades with the H4 trend (close vs EMA20) | no improvement | USTEC |

Don't re-test these as-is. Only revisit with a NEW condition added.

## Added 25 Nov (v0 backtest)
| Idea | Result | Samples |
|---|---|---|
| Pin bar fade at level, 2R, London window | USTEC +0.06 / −0.02R · US30 −0.02 / −0.11R | Failed OOS + US30 |
| Strategy v0 as one system | USTEC +0.10 / +0.04R · US30 +0.06 / −0.07R | Weak — dragged down by pin bar trades |

## Added 25 Nov (pass 3) — drift-then-poke fade (was C4)
| Test | USTEC IS / OOS | US30 IS / OOS |
|---|---|---|
| Old test (target allowed on the touch candle) | +0.21 / +0.25R | +0.17 / +0.13R |
| Fair test (fill needs 1 pt through level, target not counted on fill candle), stop 2.5 ATR | −0.07 / +0.13R | −0.11 / −0.07R |
| Same, stop 1.5 ATR | −0.25 / −0.16R | −0.32 / −0.24R |

**Why it was fake:** on M5 we can't see the order inside a candle. The setup picks candles where price fell first, then poked up into the level. The old test counted the earlier low as "target hit" after an entry that hadn't happened yet. Even with zero fill buffer the edge drops to ≈0, so the candle-order bug — not the fill — was the cause.

## Added 25 Nov (pass 5) — sweep & reclaim, all sweeps
| Version | USTEC IS / OOS | US30 IS / OOS |
|---|---|---|
| Reclaim within 1 candle, 2R | −0.10 / −0.17R | −0.13 / −0.05R |
| Reclaim within 3 candles, 2R | −0.06 / −0.14R | −0.12 / −0.00R |
No session, level or H4 filter rescues it on both indices.

## Added 25 Nov — AUDIT of sweep & reclaim (see `audit/2026-11-25_sweep_reclaim/AUDIT.md`)
| Idea | Corrected result |
|---|---|
| Sweep & reclaim, any stop/target/cost setting | 0 of 120 cells positive; with recorded spread −0.21 to −0.72R |
| Deep sweeps > 2 ATR (was P6) | Not significant, flips by year, came from cherry-picking |

## Added 25 Nov (round 6) — London trend pullback (copy of Azhar's best live trades)
With the 20-day trend filter, trailing + stall exit, T = 1.5/2/3 → avg R −0.08 to +0.05, t < 0.6, all settings. No edge in rules. His 10 London trades (7 wins) are too few to separate skill from luck.

## Added 25 Nov (round 7) — Azhar's real London pattern = fading the London move
- **Trade-by-trade:** his London winners sold rallies in a down-trend (16, 17 Nov) and bought sharp London drops (13, 20 Nov). His losers sold into a rally that kept breaking up (23 Nov).
- **As rules over 4 years:** HA (fade a counter-trend London move, trade with the 20-day trend) gave −0.18 to −0.03R in 2022–24 and −0.03 to +0.18R in 2025–26 → flips. HB (fade any London move ≥ X ATR) gave ≈ 0, with only US30 X = 1.5 slightly positive (+0.08 / +0.10R, t 0.8).
- **Verdict:** not a rule-based edge. His wins came from reading the candles (or luck). Only 6 trades with data.

## Added 25 Nov (round 8) — Azhar's own zones (H1 swing highs/lows of the last 3 days), first touch, let it run
- All variants (all / with trend / counter-trend; stop 1.5 or 3 ATR): avg R −0.20 to +0.09, never positive in both periods on the same setting.
- **Shape:** 13–24% win rate. Most touches get stopped quickly. A few trades run 5–38R on trend days.
- **Verdict:** the zones alone are not the edge. Whatever makes his zone entries work is in his judgement of the candles at the zone, which rules don't capture yet.

## Added 25 Nov (round 9) — reversal trade at a major multi-day low/high (prompted by the 25 Nov rally)
- **Rule:** today breaks the N-day low/high, then a ≥ X ATR snap-back in NY → trade the reversal.
- **Result:** 2022–24 was −0.19 to +0.01R (mostly negative); 2025–26 was −0.06 to +0.13R. Never t > 1.
- **Verdict:** 25 Nov was a winning example of a pattern that loses on average. The right response is to take profit at the major low (done), not to flip and buy.

## Added 25 Nov (round 10) — trying to cut the losers
- **S9:** the 25 Nov trade as a rule (H1 broken level retest, with trend, target before the 5-day low, "room" ≥ 2R/3R) → −0.03 to −0.13R everywhere. The room filter doesn't help.
- **Chop-day filters known before the NY open** (London range size, London trendiness, yesterday's range): no bucket is consistently better in both periods.
- **Conclusion:** with candle data alone, no rule found yet separates the winning trades from the ~59% losers.

## Added 25 Nov (round 11) — wick-to-body zones (prompted by the 25 Nov buy at the 20 Nov low zone)
- **Rule:** zone = H1 swing candle from its wick extreme to its body edge, last 5 sessions. First entry into the zone today, then a close back out (or an engulfing candle) → trade the reaction.
- **Result:** 12 variants (any/engulf × all/with/against trend × 2 indices): avg R −0.07 to +0.07, t ≤ 1.4. None positive in both periods except US30 engulf + with trend (+0.07 / +0.02R, t 1.2 / 0.3), which is too weak.
- **Against-trend versions** (like the 25 Nov buy): −0.07 to +0.01R.
- **Verdict:** a great example on the chart, but over ~2,000 cases these zones are a coin flip after costs.
