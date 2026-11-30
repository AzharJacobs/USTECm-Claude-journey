# Audit — Sweep & Reclaim (pass 5), 25 Nov 2026

**Verdict: the sweep-and-reclaim idea is REJECTED.** That includes the deep-sweep version (P6). Every correction made the result worse. After all the corrections, 0 of 120 stop/target/cost settings made money.

## Originals kept unchanged
- `results/sweep_reclaim.txt`, `scripts/sweep.py`, `scripts/sweep_slice.py`: checksums are in `ORIGINALS_md5.txt` and match the files as first published.
- The new engine `scripts/sweep_v2.py` reproduces the original numbers **exactly** when it runs on the original settings (`corrected_results/audit_reproduction_check.txt`). Every difference below therefore comes from a correction, not from new code.

## 1. Code review: documented rules vs what the code actually did
| # | Issue | Type | Size |
|---|---|---|---|
| I1 | **The entry candle could count toward the target.** This breaks README rule 5. Entry was at that candle's open, so it isn't a pure look-ahead, but the inside of an M5 candle is unknown. | Rule broken | 6–7% of all trades, which is 18% (USTEC) / 21% (US30) of all winners |
| I2 | **Wrong day boundary in US summer.** The code assumed the session opens at 23:00 UTC all year. In summer it opens at 22:00 UTC (01:00 vs 00:00 SAST). A 1-hour "stub day" was created on summer Sundays, so **Monday's PDH/PDL came from that 1-hour stub on 172 days.** | Bug | Level value wrong on 11–13% of day-levels (summer 17–19%, winter ~3%) |
| I3 | **Overlapping trades.** Several levels could fire on the same move, and there was no limit of one trade at a time. | Inflated sample | 6–7% of trades opened while another was still open; 79 (USTEC) / 84 (US30) events used the exact same sweep candle as another level |
| I4 | **Costs too low.** I assumed 1.2 (USTEC) / 1.5 (US30). The spread recorded in the data at entry averaged **4.6 / 7.0 in 2022–24** and **1.8 / 2.1 in 2025–26**. There was no slippage. | Optimistic | Large: many stops are only ~10–20 pts |
| I5 | Documentation said Asia = 02:00–09:00 SAST. The code used 01:00–09:00 (winter) and did not handle summer correctly. | Doc mismatch | Fixed in v2: Asia = session open → 09:00 SAST |
| I6 | PDH/PDL "sweeps" from the far side (price already beyond the level at 09:00) were mixed in without being documented. | Undocumented | 212 / 181 events |
| I7 | A next open already past the stop was skipped. **OK:** that is known at the moment of entry, so it is not look-ahead. | Checked, fine | — |
| I8 | The stop was checked before the target on every candle, and the H4 trend used only completed candles. **OK.** | Checked, fine | — |

## 2. Clock and level checks
- The data is in **true UTC**. The daily break sits at 22:00 UTC in winter and 21:00 UTC in summer, and the US cash-open volume spike comes at 14:30 UTC in January and 13:30 UTC in July.
- The MT5 report uses the same clock: all 24 entry prices fall inside their M5 candle.
- SAST = UTC+2 all year. The correct session day is "18:00 New York to 18:00 New York", which is what v2 uses.

## 3. Corrections applied one at a time (reclaim within 3 candles, 2R; avg R per trade)
| Step | USTEC 22–24 | USTEC 25–26 | US30 22–24 | US30 25–26 |
|---|---|---|---|---|
| A Original | −0.062 | −0.144 | −0.121 | −0.002 |
| B + entry candle can't hit target | −0.100 | −0.164 | −0.172 | −0.038 |
| C + correct clock | −0.122 | −0.163 | −0.197 | −0.112 |
| D + one trade at a time | −0.134 | −0.152 | −0.201 | −0.119 |
| E + recorded spread + 0.5 pt slip each way | **−0.669** | **−0.265** | **−0.722** | **−0.212** |
The 1-candle reclaim version moved the same way (`corrected_results/audit_steps.txt`).

## 4. Stress test (corrected base)
5 stop placements (sweep + 0.1 / 0.25 / 0.5 ATR, min stop 1 / 2 ATR) × targets of 1R / 2R / 3R × 2 cost models × 4 samples = 120 cells. **None of the 120 is positive.** The best cell was −0.035R. Wider stops lose less, but they never win.

## 5. Deep sweeps (> 2 ATR), re-evaluated
| | USTEC 22–24 | USTEC 25–26 | US30 22–24 | US30 25–26 |
|---|---|---|---|---|
| Original | +0.06 [−0.20, +0.32] | +0.16 [−0.25, +0.56] | −0.05 | +0.35 |
| Corrected (account cost) | −0.01 [−0.30, +0.30] | +0.12 [−0.28, +0.53] | −0.15 [−0.39, +0.11] | +0.26 [−0.07, +0.61] |
- Square brackets are 95% confidence ranges. After correction, every USTEC range includes zero.
- US30 points in opposite directions in the two periods. At > 2.5 ATR it is clearly **negative** in 2022–24 [−0.68, −0.10] and only just positive in 2025–26 [+0.01, +0.83]. Opposite signs mean there is no stable edge.
- The original US30 2025–26 range [+0.03, +0.68] was the only one clearly above zero. After correction it is [−0.07, +0.61].
- Year by year the results flip: USTEC −0.17, +0.15, −0.07, +0.29, −0.12. That is noise, not a pattern.
- **Multiple testing:** I checked 20 slices. With no edge at all, about 6 would look positive in 3 of 4 samples by luck. I found 3 and promoted 1. That was cherry-picking.
- Only 50–130 trades per sample, about 2 per month.

## 6. C5 ("shallow sweeps and tight stops lose") re-checked
It is still true that they lose *more* than other sweeps, in every sample. Part of the reason is mechanical: the same cost hurts a small stop more. **Downgraded to an observation**; it is not an edge.

## 7. Status after the audit
| Item | Before | After |
|---|---|---|
| Sweep & reclaim (all) | Rejected | **Rejected (stronger)** |
| P6 Deep sweeps | Promising | **Rejected: not significant, results flip by year, came from cherry-picking** |
| C5 | Confirmed | **Observation only** |

## 8. Lessons, now rules in README
6. Use the 18:00 New York session day. Never fixed UTC hours.
7. Use the recorded spread plus slippage as the default cost.
8. One trade at a time per index.
9. Nothing is "validated" without: a rule written down **before** the test, the corrected engine, both indices, both periods, a 95% range above zero, and ≥ 100 trades per sample.

## 9. Knock-on effect (not fixed in this audit, flagged)
All earlier tests (`levels.py`, `levels_next.py`, `candle.py`, the backtests) used the same wrong summer clock and the same low costs. Their "no edge" conclusions can only get worse with the fix, but **every number in them should be treated as unverified** until it is re-run with the corrected engine.
