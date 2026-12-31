# Reviews

Snapshot 21 Dec 2026, 11:00 SAST (exported from the Claude Sheet). From now on this repo file is the source of truth.

## Trigger-rate review (3 Dec, covering 26 Nov - 2 Dec)
- 25 plans, 10 triggered (40%). Triggered trades: 6W 4L, +5.5R.
- Not triggered: never reached zone (8, median ~60 pts short), blew through counter-trend sells (3), skipped by 16:15-16:45 rule (2, correct), condition never met (2).
- Fixes from 3 Dec: proximity rule (~60 pts), deep zones only for NY flush, 15m trend rule, 50%+ target.

## Auto-review 3 Dec 14:30
- Trigger rate 2 of 8 (25%). Near sells missed by ~25 pts (zone on the edge). Fix: I7 full-consolidation zones; cancel stale plans 2R+ away.

## Stop-and-check 3 Dec 18:40 (2 losses in a row)
- Both rules and market: Huang hearing reversal day; trend checked only at plan time; no half-off at +2R; 16:50 check-in didn't run. Fix: Lessons 18-19.

## Weekly review, week 1 (to 11 Dec snapshot)
- 15 trades, 8W 7L, +9.4R (+0.63R/trade). Trigger rate 31% (11 of 36).
- Worked: Lesson 18, I7, continuation flips. Didn't: pre-NY continuation on reversal days, zones 25 pts short, missed NY rallies.
- Automation runs completed but wrote nothing.

## Weekly review, week 2 (7-11 Dec)
- 3 trades, 3W 0L, +3.5R. Trigger rate 10% (3 of 30), worst yet.
- 11 missed moves: 4 check-in didn't run, 5 planning errors, 2 zones too deep.
- Running: 18 trades, +12.9R, +0.72R/trade, worst losing run 2R. Both weeks profitable.
- Going-live bar: behind on count (~30 vs 45-55); quality passes.
- Rule changes from 14 Dec: I13 near-edge, Lesson 21, 18:15 continuation plan, alert levels in every message.

## Stop-and-check 14 Dec (losing day, -2R)
- Rules, not market: no 1H levels (Lesson 23), no NY-open protection (Lesson 24). Direction read right for the sells.
- Running: 22 trades, +14.3R (~+0.65R/trade). Worst losing run 2R.
- Check-in failures: 11 Dec 18:15, 14 Dec 16:50 + 18:15 (browser hangs / unanswered approval).

## 15 Dec notes
- Standalone scheduled check-ins have no browser: the 10:27 run couldn't open TradingView. Check-ins moved back into the main chat.
- Funnel plan for January: EA on an always-on PC sends trades + candles to Supabase; Claude reviews blind (before the outcome), keeps its own scorecard, weekly comparison vs the EA.

## 15 Dec scoring (added 21 Dec)
- 15 Dec day: US30 B +2.9R, USTEC D +2.9R, US30 D +1.0R, US30 F +2.6R. 10:27 and 16:50 check-ins failed (TradingView blocked).
- US30 D: late fill after 16:45 cut a ~3R move to +1.0R -> Lesson 25 (reset TPs from the actual entry).

## Weekly review 18 Dec (week 14-17 Dec)
- 10 trades, 7W / 3L (70%), +12.3R, avg +1.23R/trade. Days: 14 Dec -2R, 15 Dec +9.4R, 16 Dec +1.5R, 17 Dec +3.4R. One losing day, worst run 2R.
- Running: 30 trades, +28.6R (~+0.95R/trade). Passes avg R and drawdown. Short on count: need ~45 by 25 Dec (~3/day).
- Best: 1H-first reads (L23), buys in the 17 Dec trend, entries inside the zone (L27). Trailing the runner (17 Dec D) saved +0.4R.
- Worst: missed check-ins (16 Dec 12:30, 16:50, 18:15), NY blackout on trend days, zones too deep on runaway days (Missed 30-35, ~+8R left). Losses: SL inside structure (L26), NY spike (L24).
- Rule changes: L26 SL beyond the flip swing; L27 entry 5-10 pts inside (review after 10 trades); test I16 (latest 5m pause on runaway days); test NY trend-day exception. Promote L23/L26. Drop nothing.

## 18 Dec day (scored 21 Dec 08:30)
- US30 B +2.6R, US30 C +1.0R, USTEC F +2.8R, USTEC C -1R (+1.8R then SL; no check-in to protect -> L28), US30 F -1R (Friday sell-off).
- Runaway NY day: zones/retests couldn't catch it -> I16 v2 (EA stop entry) and day-high breakout retest ideas.

## Running total (21 Dec, 11:00)
- Claude: 35 trades, 23W / 12L (66%), +33.0R, ~+0.94R/trade. Azhar: 8 trades, 8W, +21.5R.
- Plans made: 144. Trigger rate ~24% (35 of 144) is still the weak spot.
- 21 Dec: plans A-C live on both indices; US30 A missed by 2 pts (3rd L27 near-miss).

## Source change (21 Dec)
- Journal moves from the Claude Sheet to these repo files. Market data moves to MT5 Exness candles; plans/results to local JSON on the PC.

## 21 Dec afternoon (to 16:40)
- USTEC C: +1.9R, missed TP1 by 4 pts at the prior high, closed at entry by L28 = 0R (saved -1R). -> L29 (TP1 under nearest high).
- US30 C: TP1 hit 13:45, runner trailed to 49,822 (min +2.4R). 14:45 dip missed the old runner SL by 1 pt.
- US30 D (I16 continuation): filled 14:45, TP1 hit 15:00, runner SL 49,822 (min +1.2R). First I16 wins.
- USTEC A cancelled: 14:05 dump through zone, 15m lower low (L18/L22). USTEC/US30 diverged all afternoon (L17).
- Running: 36 scored, +33.0R, plus ~+3.6R locked open.


## 21 Dec day result
- 3 trades: USTEC C 0R (L28), US30 C +2.4R, US30 D +1.2R = +3.6R. First I16 continuation wins.
- Misses: USTEC NY crash (no sell allowed, 1H up) and the re-arm retest (7 pts short).
- Running: 38 trades, 25W / 12L, +36.6R (~+0.96R/trade). Need ~7 more by 25 Dec for the 45 bar.

## 22 Dec (to 13:45)
- Morning A/B/C cancelled: overnight drop came before 08:30; sells sat on older lower highs (I16 again).
- US30 A missed by 3 pts -> L27 changed to near-edge entry.
- USTEC D (I16 continuation) filled ~11:20, +2.3R at best, SL trailed to +0.5R. Open.
- L21 check: US30 buy blocked at 10:47 while USTEC broke down -> US30 fell 49,958 -> 49,825. L21 right today (wrong on 21 Dec). Keep, keep tracking.
- Running (scored): 38 trades, +36.6R. Today so far: 1 open.

## 22 Dec day result
- 2 trades, both won: USTEC D +3.6R, US30 F +2.2R = +5.8R. Both I16 continuation sells, both indices falling together.
- L21 proved right (blocked a US30 buy that would have lost).
- NY plans E/G invalidated: post-flush bounces went 77-87% deep, through SL, then the moves came (-250/-270). New L31.
- Running: 40 trades, 27W / 12L, +42.4R (+1.06R/trade), ~+$215 at test size. Need 5 more for the 45 bar.

## 23 Dec (to 18:25)
- Morning sells invalidated by the 09:00 Europe-open breakout (no loss) -> I19.
- US30 B flip-retest buy won +3.3R (L30 near-swing TP1 hit fast).
- 15:30 data spike/dump, then NY rally +245 inside blackout. USTEC 1H flipped up.
- USTEC C (L31 60% pullback) filled at 27,605, +1.5R, SL trailed to +0.4R. L31 depth worked on its first test.
- Running: 41 scored, 28W / 12L, +45.7R (+1.11R/trade), ~+$224. 4 more for the 45 bar.

## 24 Dec (to 16:55)
- USTEC C (23 Dec) closed +3.0R. US30 A +0.8R: TP1 hit, runner stopped at entry by a 6-pt pre-NY dip at 16:25, then +175 pts. 2nd case for I8 (looser runner trail) + I20.
- USTEC A cancelled (never pulled back; broke up at 12:05).
- NY: both indices spiked up again. L31-mirror retest buys set for both (until 19:30, early close).
- Running: 43 trades, 31W / 12L, +49.5R (+1.15R/trade), ~+$241. 2 more for the 45 bar.

## FINAL forward-test review — 25 Dec (26 Nov – 24 Dec)
| Check | Result | Bar | Verdict |
|---|---|---|---|
| Trades | 43 (160 plans, 27% triggered) | 45–55 | Miss by 2 |
| Win rate / avg R | 31W 12L (72%), +1.15R/trade, +49.5R total (~+$232 at 2×0.05) | ≥ +0.3R | Pass |
| Max losing run | −2.0R (2 in a row); max drawdown −2.0R | ≤ 6R | Pass |
| Weeks | +3.3, +6.1, +6.9, +16.7, +16.5R | all profitable | Pass |

Caveats: hand-scored from OANDA charts (no spread/slippage; Exness prices differ); pipeline EA not yet proven to match the chat on demo; low trigger rate.

**Decision: GO for January, with conditions**
1. First 1–2 weeks of January: pipeline on DEMO must reach 10+ trades at ≥ +0.3R/trade.
2. Then live at test size 2×0.05 (not 0.1).
3. Stop and review at −6R or 4 losses in a row.

## 28 Dec (Mon)
6 plans, 2 triggered, both 0R (TP1 missed by 0.2-2 pts -> L33). 2 cancelled (stale + L17; L17 saved -1R), 2 invalidated (NY whipsaw -> L31 limit). Missed: Europe-open USTEC drop -200 (-> L32). Day: 0R. Rules added: L32, L33, L31 limit.

## 29 Dec (Tue)
3 plans, 1 triggered. US30 A sell 50,432: -1R (failed break; L34 would have cut it at ~-0.3R). USTEC A buy never armed (range broke down). US30 B buy (day-high retest) invalidated, no fill. Day -1R.
Post-test 28-29 Dec: 3 trades, 0/0/-1 = -1R. Holiday chop: fake breaks + NY reversals both days. Rules added: L34.

## 30 Dec day review
- USTEC A -1R (failed break; L35 added). US30 A cancelled. NY: no plans (whipsaw). Day: -1R.
- Post-test week: 0, 0, -1, -1 = -2R over 4 trades.
- Big miss: sell-off after 17:15 (USTEC -260, US30 -350) with no check-in in that window.
- Verdict: the market is different (holiday-thin, then a real sell-off), not the rules being wrong.
- Rule change: L36.

## 31 Dec day review
- 4 trades, 4 wins: USTEC +2.31, US30 +0.95 (morning continuation sells), USTEC +2.50, US30 +2.44 (NY L31 retests) = +8.2R.
- Trading with the 1H trend on pullbacks worked on a clean trend-down day.
- Caution: two TP1 hits and one fill were within 3-12 pts, read off the chart.
- 18:15: L37 continuation sell on USTEC (27,238, SL 27,275, TP1 27,170). US30 skipped (TP1 < 1.5R).

## Post-test week review (28-31 Dec)
- 8 trades: 0, 0, -1, -1, +2.31, +0.95, +2.50, +2.44 = +6.2R, avg +0.78R/trade.
- Losses: breakout-retests in holiday chop (now L35). Wins: trend pullbacks.
- Misses: no check-in in the 17:15 window (L36, L37 added).
- Rules added this week: L32-L37 and the L31/L35 limits.
