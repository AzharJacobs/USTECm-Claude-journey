# Pipeline reviews

## 2026-12-21 (written 2026-12-22 09:14 SAST)

**Wins:**
- US30 D (Buy, entry 49772): filled 16:45. Leg 1 hit TP1 at 16:48 for +2.06R. The runner was stopped at entry at 16:58. Net +1.03R. The plan followed the rules.
- USTEC S1 (Sell, entry 27903): filled 22:12. It reached +2.0R at 22:50, then the stop at entry took the runner at 22:55. The log says "Won" with +0.00R. That is wrong. The data shows both legs closed at +0.00R, so it was break-even. The 22:50 move never reached TP1 at 27828 (best 27830.6, 2.6 pts short).

**Losses:**
- US30 E (Buy, entry 49746, SL 49722): filled 17:03. Price reached 49807.5 at 17:00 (+2.6R), but that was before the fill. After the fill it fell to 49716.5 at 17:05 and hit the SL at 17:09 for -1R. The SL was 24 pts, only 1 pt under the 12:45 swing low 49733. Price later ran to 49988.5 (+10.1R). The stop was too tight and sat just beyond an obvious level (L4/L26).
- USTEC S2 (Sell, entry 27858, SL 27890): filled 22:02. It reached only +0.6R (27838.8) and then reversed to 27911.8 at 22:10. It was stopped at 22:11 for -1R. The SL was 32 pts, just above the 27873–27875 swing highs. The sell was against a recovering market, and S1 was already open on the same index (L5).

**Misses:**
- USTEC C: traded through 28012 at 14:05, but the low was 27944.5, past the SL at 27996. No order was placed. The plan was cancelled and price then ran +3.9R. The zone was too shallow for the pullback.
- US30 G: traded through 49883 at 15:45, then dropped to 49840.4 at 16:00, past the SL at 49848. Cancelled. Price then ran +3.0R. This was a miss because of the 15:45 blackout. The entry was never taken.
- US30 F and H, and USTEC A and B: all were "Not triggered". At 16:45 the EA skipped each one because the entry was already through the market. Price had dropped well below the zones during the 16:30 crash (low 49702.5 on US30, 27715.1 on USTEC). The plans were drawn before the crash and never redrawn. F and H would have run +2.3R and +1.1R. A and B never recovered, so skipping them was correct.

**Change:**
- Plans that sit above price after a big drop must be redrawn at 16:45, not just left armed. Otherwise the EA skips them as "already through the market".
- Entries need an SL that is past the swing by a buffer, not 1 pt beyond it (L26 again, E).
- Do not run a second sell on an index that already has an open sell (S1 and S2).
- Fix the result log. S1 should be "Break-even" and not "Won".

## 2026-12-22 (written 2026-12-22 22:01 SAST)

**Wins:** 4 wins, +7.13R.
- US30-C buy: filled 12:09 at 49877, TP1 at 12:39, runner out 14:47 (+1.30R).
- USTEC-F sell: filled 11:05 at 27658, TP1 at 12:11, runner TP at 14:52 (+2.21R).
- US30-J sell: filled 17:15 at 49928, runner TP at 18:19 (+1.39R).
- USTEC-L sell: filled 18:05 at 27497, TP1 at 18:15, runner TP at 19:21 (+2.23R).

**Losses:** 9 trades, about −8.0R. Net for the day is about −0.9R.
- US30-D buy: filled 11:49 at 49925 and stopped 12:09 (−1R). The buy came while USTEC was breaking down (L17).
- US30-H sell: filled 15:37 and hit +1.5R at 15:50, but TP1 was not hit. L24 closed it at 16:25 for −0.01R. This one is fine.
- USTEC-K sell: filled 16:57 at 27500 and stopped 17:23 (−1R). The SL was 85 pts wide, and the 17:20 spike to 27590 hit it. It was filled 12 minutes after the blackout ended, with no 5m rejection.
- USTEC-N and US30-N sells: filled 20:03 and 20:11, stopped 20:26 and 20:28 (−2R). Both indices did the same thing at the same time, so this was a double bet (L5).
- USTEC-M and US30-M sells: filled 20:29 and 20:38, stopped 20:42 and 20:44 (−2R). US30-M was filled while the 15m was bouncing up (20:15 close 49787.5), so it broke "no sell while 15m is up". USTEC-M was filled 9 minutes before US30-M, and both lost.
- USTEC-O and US30-O sells: both filled 19:37 and both stopped 19:45–19:46 (−2R). Another double bet (L5). Both were filled right after the 19:30 low, and the bounce came straight back.
- Seven of the nine losses were sells into 15m bounces after a long fall (the 27317 low). Each stopped out within 10–25 min of the fill.

**Misses:**
- USTEC-A/C/D/E/G/I/J and US30-A/B/E/L did not fill. Price stopped short of the near edge by 8–160 pts, or the plan was cancelled with "another setup is open".
- The USTEC-A, C and D plans were blocked all day by the "one setup per symbol" lock.
- The big miss was the morning short from 27790–27893. Price ran to 27317 (+15R), but price never came back to the zones.
- US30-E and US30-K were invalidated because price hit the SL before the entry. This is correct behaviour.

**Change:**
- Limit the number of sell fills in one 15m leg of a fall. Take the first one only, and skip the retests until a new 15m lower high forms.
- Keep a hard cap of one fill per index at a time, and one per 30 min across both indices (L5).
- Add a check that stops a fill when the 15m is up.

## 2026-12-23 (written 2026-12-23 22:01 SAST)

**Wins:** One win. US30 D buy (zone 49985-50015) filled at 14:50 at 50024.6. TP1 50090 hit at 15:31 for +1.10R on half. The runner was stopped at entry at 15:32. Result: +0.55R. The setup was good: 1H up, 15m up, USTEC agreed, and the plan was the nearest to price.

**Losses:** None. No stop-outs.

**Misses:** Six of seven plans did not fill, and all of them went the right way.
- USTEC A sell (08:05): price bounced to 27448.2, 9.8 pts short of 27458. Then it fell to 27392.5 (+1.5R). Same pattern as 21–22 Dec: the entry sits too deep.
- US30 A buy (08:05): the plan was stale. Price hit 49873.5 at 17:15 and passed the SL with no fill. The 17:20 skip was correct.
- US30 A buy (10:05): price reached 49874.4 and the 5m closed through the zone. Then it ran to 50116.5 (+4.1R).
- US30 B buy (10:35): the low was 49863.4. It skipped twice for "R too low", then ran +5.5R.
- US30 C buy (11:20): price traded through 49980 at 11:25, and the low came at 15:40. It skipped for "R too low", then ran +3.0R.
- USTEC sell (10:05): it was invalidated at 16:40 when price hit 27715.9, past the SL. USTEC rose for hours against a "1H+15m down" plan, so the trend read was wrong.

The main cause is the new L29 1.5R floor. TP1 sits under the nearest swing high (about 50050), so R from the near edge is often below 1.5. That filter blocked B, C and D's first try, while the trend was strongly up. US30 ran +3R to +5.5R without us.

**Change:** 
1. Add a trend-day exception to the R floor. On a strong 1H and 15m up day, with TP1 under 1.5R, let TP2 set the R, or let the plan wait for a deeper entry. Do not skip it outright.
2. Re-check plan direction at each 1H close. The USTEC sell stayed armed while USTEC rose about 120 pts, and it should have been dropped earlier.
3. Make the plan expire when price moves more than 1.5× the zone away. The 08:05 plans stayed alive for 9 hours.

## 2026-12-24 (written 2026-12-30 09:37 SAST)

**Wins:** USTEC A (08:05) won +1.81R. It filled at 27897 at 09:10 on the 15m swing-low pullback. Leg 1 hit TP1 at 10:57 (+1.16R) and leg 2 hit TP2 at 13:45 (+2.45R). The 1H and 15m were both up, and US30 agreed.

**Losses:** US30 B (12:05) lost −1R. It filled at 50294.7 at 12:20. Price went up to 50314.3 (+0.6R) and then fell. Both legs stopped at 50262 at 13:59. The plan itself said the US30 15m was down after the 10:30 break. The fill was valid only if the 15m turned up, and the EA had no way to check that. The L16/L18 check was written in the "why" but nothing enforced it.

**Misses:**
- US30 A (08:35) was not filled. The zone was 50230-50256 and price only dipped to 50285.4, 29.4 pts short. Then it ran to 50326.3 (+2.0R). The deep zone was too far. The entry sat 66 pts under price on a trend day.
- US30 C (13:35) was not filled. The zone was 50232-50250 and price dipped to 50258.4, 8.4 pts short. Then it ran to 50326.3 (+2.1R). This is the same level as A. It was set again after B stopped out. Price held higher at the 15m low.

**Change:** The Buy-15m-down check (L16/L18) must be enforced at the fill, not only noted in the plan. If the 15m is down when the plan is written, make the plan Sell-only or wait. Do not hand the EA a buy and hope the 15m turns. Both US30 misses were deep zones that never filled while price kept rising, so on a trend-up day with the 1H and 15m up, keep the zone close to price.
