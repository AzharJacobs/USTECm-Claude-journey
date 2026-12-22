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
