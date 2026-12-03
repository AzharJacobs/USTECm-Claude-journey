# 30-day chart-read journal (OANDA NAS100USD / US30USD)

Live version: Claude Sheet https://claude.ai/artifact/8nLsyFZhnrfxJiCErHaE7N
This file is a snapshot (3 Dec 2026, 09:45 SAST). All times SAST.

Scoring rule: entry must trade through; SL or TP1 first (same 5m candle = Lost);
at TP1 half closed + stop to entry; Result R = 0.5 x TP1 R + 0.5 x (TP2 R or 0).

## Trades

| Date | Time | Index | Setup | Dir | Zone | Entry | SL | TP1 | TP2 | Status | R | What happened |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 26 Nov | 05:52 | USTEC | Plan A | Sell | 26,250-26,380 | 26,300 | 26,420 | 26,000 | 25,920 | Won | +1.1 | Filled ~07:15 after rejection at 26,388. Low 26,085 (TP1 missed by 85). Thin Thanksgiving chop, closed at session end ~26,170. |
| 26 Nov | 05:52 | USTEC | Plan B | Buy | 26,250-26,380 | 26,320 | 26,180 | 26,750 | 27,000 | Not triggered | | No H1 close above 26,400. |
| 27 Nov | 09:06 | USTEC | Plan A | Buy | 26,400-26,500 | 26,450 | 26,330 | 26,700 | 26,950 | Not triggered | | Zone ~150 too low. 16:30 crash went straight through with no rejection. |
| 27 Nov | 09:06 | USTEC | Plan B | Sell | 26,850-27,030 | 26,920 | 27,070 | 26,620 | 26,450 | Not triggered | | Double top at 26,840, 10 pts under the zone. |
| 27 Nov | 09:06 | US30 | Plan A | Buy | 50,400-50,480 | 50,470 | 50,330 | 50,750 | 50,950 | Won | +2.2 | 16:30 crash to ~50,400, rejection wicks, filled ~17:05. TP1 ~18:30; rest closed at session end ~50,815. |
| 27 Nov | 07:30 | USTEC | **User trade** | Sell | ~26,800-26,820 | 26,809 | 26,906 | 26,606 | | Won | +2.1 | Azhar sold the stall at the overnight high. |
| 27 Nov | 09:50 | USTEC | **User trade** | Buy | ~26,600-26,620 | 26,617 | 26,554 | 26,811 | | Won | +3.1 | Azhar bought the 26,600 low; ran back to 26,811. |
| 27 Nov | 12:10 | USTEC | Plan C | Buy | 26,600-26,620 | 26,615 | 26,550 | 26,800 | 26,830 | Lost | -1.0 | No real stall; wick to ~26,536 hit SL, then bounced. |
| 27 Nov | 12:10 | USTEC | Plan D | Sell | 26,580-26,600 | 26,590 | 26,660 | 26,460 | 26,400 | Not triggered | | Break at 16:15 but no retest; crashed to 26,180. |
| 27 Nov | 12:10 | US30 | Plan B | Buy | 50,750-50,770 | 50,765 | 50,700 | 50,890 | 50,950 | Won | +1.0 | Wicked into zone ~13:50, TP1 ~14:50; rest stopped at entry in the 16:30 crash. |
| 30 Nov | 09:40 | USTEC | Plan A | Buy | 26,960-27,000 | 26,990 | 26,920 | 27,130 | 27,200 | Lost | -1.0 | Filled ~10:05; ~12:00 wick to 26,904 took SL, then reversed to 27,030 (stop sweep). |
| 30 Nov | 09:40 | USTEC | Plan B | Buy | 26,840-26,880 | 26,870 | 26,800 | 27,010 | 27,100 | Won | +1.0 | Filled ~14:05 on a sweep to ~26,851. NY open spike: TP1 ~16:35. Runner stopped at entry ~17:30 (dip to 26,849), then price ran to 27,108. |
| 30 Nov | 09:40 | US30 | Plan A | Buy | 50,900-50,940 | 50,935 | 50,870 | 51,065 | 51,150 | Lost | -1.0 | Filled ~10:35; same ~12:00 dip, wick to 50,863 took SL by 7 pts, then reversed to 50,983. |
| 30 Nov | 09:40 | US30 | Plan B | Buy | 50,780-50,820 | 50,815 | 50,745 | 50,955 | 51,000 | Won | +2.3 | Filled ~14:05 on the same sweep (~50,796). NY open spike to ~51,085 at ~16:35 hit TP1 and TP2. |
| 1 Dec | 08:50 | USTEC | Plan A (I1) | Buy | 26,940-26,980 | 26,970 | 26,910 | 27,090 | 27,180 | Not triggered | | Low ~27,003; zone never reached, ran to 27,447 at NY. |
| 1 Dec | 08:50 | USTEC | Plan B (I2) | Sell | 27,240-27,280 | 27,240 | 27,300 | 27,120 | 27,040 | Not triggered | | Blew straight through with no stall; cancelled. |
| 1 Dec | 08:50 | US30 | Plan A (I1) | Buy | 50,770-50,800 | 50,790 | 50,706 | 50,905 | 51,000 | Won | +1.9 | NY dump ~17:00 swept to ~50,716, 15m closed back ~50,790 (I1/I3). Spike to 51,090 hit TP1 and TP2 ~17:35. |
| 1 Dec | 08:50 | US30 | Plan B (I2) | Sell | 51,000-51,040 | 51,010 | 51,065 | 50,900 | 50,820 | Lost | -1.0 | Went +0.85R, then the NY up-day resumed ~20:30 and took SL. |
| 1 Dec | 18:40 | USTEC | Plan C (flip) | Buy | 27,265-27,280 | 27,280 | 27,245 | 27,360 | 27,440 | Not triggered | | Low after 18:40 ~27,345; ran to 27,575. |
| 1 Dec | 09:30 | USTEC | User trade | Buy | ~26,988-27,022 | 27,022 | 26,978 | 27,265 | | Won | +5.5 | Azhar (approx, from screenshot). |
| 1 Dec | 13:15 | USTEC | User trade | Sell | ~27,360 | 27,360 | 27,405 | 27,144 | | Won | +4.8 | Azhar (approx). |
| 1 Dec | 16:45 | USTEC | User trade | Buy | ~27,114-27,144 | 27,144 | 27,094 | 27,446 | | Won | +6.0 | Azhar (approx). |
| 2 Dec | 08:55 | USTEC | Plan A (I1) | Buy | 27,140-27,160 | 27,155 | 27,105 | 27,260 | 27,330 | Not triggered | | Day low 27,215. |
| 2 Dec | 08:55 | USTEC | Plan B (I2) | Sell | 27,320-27,340 | 27,325 | 27,355 | 27,250 | 27,160 | Not triggered | | Replaced at 10:30. |
| 2 Dec | 08:55 | US30 | Plan A (I1) | Buy | 50,820-50,840 | 50,835 | 50,795 | 50,920 | 50,980 | Not triggered | | Day low ~51,015. |
| 2 Dec | 08:55 | US30 | Plan B (I2) | Sell | 50,970-50,990 | 50,975 | 51,010 | 50,900 | 50,840 | Not triggered | | Cancelled 10:20 (closed through). |
| 2 Dec | 10:30 | USTEC | Plan C | Sell | 27,295-27,310 | | | | | Not triggered | | Cancelled ~14:00, breakout. |
| 2 Dec | 10:30 | US30 | Plan C | Buy | 51,000-51,015 | | | | | Not triggered | | Trend never pulled back. |
| 2 Dec | 15:00 | US30 | Plan D (flip, preferred) | Buy | 51,120-51,140 | 51,138 | 51,105 | 51,215 | 51,260 | Not triggered | | Entry traded ~16:15-16:20 inside the no-entry window = skipped; closed through SL (I3 saved -1R). Bounced to 51,440 without us. |
| 2 Dec | 15:00 | USTEC | Plan D (flip, backup) | Buy | 27,300-27,315 | 27,312 | 27,280 | 27,395 | 27,450 | Not triggered | | Entry traded ~16:20 inside the no-entry window = skipped; closed through SL (I3 saved -1R). Spiked to 27,520 without us. |
| 3 Dec | 08:55 | USTEC | Plan A (shallow, I6) | Buy | 27,420-27,440 | 27,438 | 27,390 | 27,560 | 27,620 | Planned | | Pre-NY only. SL under 27,400 (Lesson #4). |
| 3 Dec | 08:55 | USTEC | Plan B (deep, I6/I3) | Buy | 27,330-27,350 | 27,348 | 27,310 | 27,440 | 27,560 | Planned | | After 16:45 only. |
| 3 Dec | 08:55 | US30 | Plan A (lower high, I2) | Sell | 51,100-51,120 | 51,105 | 51,140 | 51,010 | 50,950 | Planned | | Only if USTEC not breaking 27,565 (Lesson #10). |
| 3 Dec | 08:55 | US30 | Plan B (deep, I6/I3) | Buy | 50,870-50,890 | 50,888 | 50,850 | 50,990 | 51,100 | Planned | | After 16:45 only. |
| 3 Dec | 09:05 | US30 | Plan C (near, flip) | Sell | 51,030-51,045 | 51,032 | 51,065 | 50,960 | 50,900 | Planned | | Proximity rule. |

## Score so far

| | Trades | Won | Lost | Total R | Avg R |
|---|---|---|---|---|---|
| Claude | 10 | 6 | 4 | +5.5 | +0.55 |
| Azhar | 5 | 5 | 0 | +21.5 (approx) | +4.3 |
