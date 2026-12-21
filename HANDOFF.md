# HANDOFF — USTECm / US30 chart-read project

Written 21 Dec 2026 (morning) for the move to Claude Code on Azhar's home PC.
All times are SAST unless marked otherwise.

---

## 1. What this is + goal

- Azhar = owner. Claude = researcher/trader.
- Claude reads the charts like a trader, plans trades, scores them honestly, and turns every loss or miss into a written rule.
- **30-day forward test:** 26 Nov to 25 Dec 2026. All trades are paper (no real orders).
- **Go-live decision by 25 Dec. Plan: go live in January.**
- **Go-live bar:** about 45 trades or more, at least +0.3R per trade, longest losing run of 6R or less, profitable in both weeks.
- **January "funnel" plan (agreed, not built):**
  - Claude does all the thinking for both indices and writes standing plans (zone, trigger, SL/TP, expiry) to Supabase.
  - The MT5 EA only executes: it places the trades, manages them (stop to entry at +1.5R, trailing), and journals them.
  - Claude reviews every trade.
- **How Azhar works:**
  - Short answers, SAST times only.
  - Don't ask him which test to run; decide and report.
  - Be proactive about misses and losses.
  - His examples are illustration, not rules.
  - Never place trades or log in for him.

## 2. Symbols, account, time

| | Chart (reading) | Broker (EA) |
|---|---|---|
| Nasdaq | OANDA:NAS100USD (TradingView) | USTECm (Exness) |
| Dow | OANDA:US30USD (TradingView) | US30m (Exness) |

- **Test size:** 2 positions × 0.05 lots per setup. **Live size:** 2 × 0.1. Paper balance started at $150.
- At 0.05 lots, 1 point = $0.05.
- **Time:**
  - The TradingView axis is **UTC**, and so is the Exness server (UTC+0).
  - **SAST = UTC + 2.** The EA input `ServerToSAST_Hours = 2`.
  - NY open = 16:30 SAST.
- **Journal:** Claude Sheet https://claude.ai/artifact/8nLsyFZhnrfxJiCErHaE7N. This is the live source of truth; `journal/*.md` are snapshots of it.
  - Journal tab, columns A–P: Date | Time | Index | Setup | Direction | Zone | Why | Entry | SL | TP1 | TP2 | Risk | Status | Result R | What happened | EA result.
  - Other tabs: Missed, Lessons, Ideas, Reviews, Summary.
  - Azhar's own trades are tagged Setup = "User trade" and kept out of Claude's totals.

## 3. How the market is read

**Daily routine**

| Time | What happens |
|---|---|
| 08:45 | Plans |
| 10:30, 12:30, 14:30 | Check-ins |
| 16:50 | NY check-in (key) |
| 18:15 | Last check-in, totals, book the next day |

**Timeframes:** read 1H first (trend + zones), then 15m (trend + swings), then 5m (entry).

**Zones**
- 20–40 pts wide, on exact recent swing highs and lows. Use the nearest level, not far old levels.
- Flip logic: a broken high becomes support, a broken low becomes resistance.
- Redraw the zones during the day.

**Direction**
- Trade with the 1H trend. The 15m trend must agree at entry.
- No buys under a 1H sell zone, and no sells over a 1H buy zone.

**Entry**
- Price must trade into the zone, and a 5m rejection candle is needed.
- Entry sits 5–10 pts inside the zone (L27, still testing).

**Stops and targets**
- SL goes beyond the 15m swing that made the zone (L26), not a fixed distance.
- TP1 is at least 2R, at the next level. TP2 is the next zone or 1H level.

**Plans per day**
- At least one plan per index within about 60 pts of price.
- On trend days, keep a shallow zone (pre-NY) and a deep zone (only after 16:45).

**Blackouts**
- No new entries 15:45–16:45 (NY open).
- On red-news days, no new entries 15:00–16:45.
- No new entries in the 30 min before red news.

**Trade management**
- Half closes at TP1, then the stop moves to entry.
- The runner trails to the last 15m higher low (or lower high).
- At +1.5R with TP1 not yet hit: stop to entry (L28).
- At 16:25, close anything that isn't risk-free (L24).

**Scoring**
- The entry must actually trade through.
- SL and TP1 hit in the same 5m candle counts as Lost.
- R = 0.5 × TP1R + 0.5 × runner R. A loss = −1R.
- Not filled by the end of its window = Not triggered.

## 4. Lessons / active rules (latest versions)

1. **L1** Use the nearest recent swing high/low, not old far levels.
2. **L2** No entry without a rejection candle in the zone.
3. **L3** If the NY open blows through a zone with no rejection, don't chase. Wait for the bounce back in.
4. **L4** Stops just under an obvious level get swept. Wait for the sweep + rejection, or put the SL past the level.
5. **L5** USTEC and US30 move together. Two trades at once = a double bet (see I4).
6. **L7** Deep zones are only for the NY flush (after 16:45). In the morning, use the nearest level.
7. **L8** On USTEC, give the runner room: trail under the last 15m swing, not at entry.
8. **L9** Narrow zones on exact highs/lows, redrawn after big moves (flips).
9. **L10** Target the next zone (zone-to-zone), not a fixed 2R.
10. **L11** No counter-trend range-top sells into the NY afternoon on a strong up day.
11. **L12** On strong one-way days, redraw to the latest consolidation. The first flip often doesn't get retested.
12. **L13** On trend days, pullbacks stop at the last broken high or low. Check news times.
13. **L14** Trend day before NY: keep two zones (shallow pre-NY, deep for after 16:45).
14. **L15** Re-arm cancelled zones as sweep-reclaim zones. Plan continuations. Always do the 16:50 check-in.
15. **L16** Proximity rule (one plan within about 60 pts). No sells while the 15m is up, no buys while it's down.
16. **L17** If the indices diverge, follow the one breaking structure.
17. **L18** Re-check the 15m trend at entry. Skip if it has printed 2 opposite swings since the plan was made.
18. **L19** After a 1%+ morning with big NY news coming: no continuation trades after 15:00. Any trade at +2R before 16:15: take half off.
19. **L20** Tight morning range + a 14:30 data release = expect a breakout. Hold plans on both sides, and take no range trade in the 30 min before.
20. **L21** NY conditionals triggered between 16:15 and 16:45 stay armed. Enter on the first confirming 15m close after 16:45.
21. **L22** If the drop into a buy zone is more than about 2/3 of the prior leg, or made a 15m lower low, skip the buy (same in reverse for sells).
22. **L23** Read 1H first. In a 1H downtrend, a 15m rise is only a bounce: sell the 1H zone. Same in reverse.
23. **L24** No entries 15:45–16:45. At 16:25, close anything not risk-free unless its SL is past the day's extreme.
24. **L25** If an entry fills late (after 16:45), reset TP1 and TP2 from the actual entry.
25. **L26** SL goes beyond the 15m swing that made the flip. If 2R doesn't fit, skip.
26. **L27 (testing)** Enter 5–10 pts inside the zone. Review after 10 trades. It has now missed fills by 0–2 pts three times (16 Dec ×2, 21 Dec US30 A). One more miss → enter at the zone's near edge.
27. **L28** At +1.5R with TP1 not hit → SL to entry. The EA must do this automatically.

## 5. Ideas still being tested (Ideas tab)

- **I1 Sweep & reclaim:** enter when a 15m candle wicks through the zone and closes back inside. 1 trade: 1W.
- **I3 NY-open fade:** after the 16:30 spike, enter the 15m close back inside the zone. 1 trade: 1W.
- **I4 Both indices:** take the second index only if the first trade is risk-free, or both setups are clean.
- **I5** At 16:15, any trade at +1R or more: SL to entry.
- **I6** Two-zone trend day (now part of L14).
- **I7 Full-consolidation zone:** mid-zone entry. 2 trades: 2L.
- **I8 Looser runner trail:** last 15m swing + 0.5R buffer.
- **I9 Daily stop:** after 2 losses, done for the day.
- **I10 A+/B/C grade:** trend, first retest or sweep, wick, other index. Skip C setups.
- **I12 News fade:** after the first news spike, fade the 5m close back inside the range. Needs 8–10 events. A backtest is still owed.
- **I13 Near-edge entry** on strong-trend continuations.
- **I14 Exhaustion exception:** one counter-trend sweep-reclaim after a 2%+ leg.
- **I15 Big runner:** TP2 = next 1H zone.
- **I16 Runaway days:** plan at the latest 5m pause or a 1/3 retrace, not the last big flip.
  - **I16 v2 (EA only):** a stop entry above the latest 5m pause high, with the SL under the pause.
- **NY trend-day exception:** allow a NY-open entry from 16:30 if 1H and 15m are aligned and a rejection candle closes.
- **Day-high breakout retest (new 18 Dec):** if a 15m higher low forms before NY and the open breaks the day high, buy the retest of that high from 16:30. Same in reverse for sells.

## 6. Forward test results (26 Nov → 18 Dec, scored on 21 Dec)

- **Claude: 35 trades, 23W / 12L (66%), +33.0R, about +0.94R per trade.**
  - USTEC: 16 trades, 10W, +11.2R.
  - US30: 19 trades, 13W, +21.8R.
- **Week 14–18 Dec:** 15 trades, +16.7R.
- **Azhar's own trades:** 5, +21.5R.
- **Trigger rate is the weak spot:** about 83 of roughly 140 plans never filled. The cause is zones that are too deep on trend days (see the Missed tab).
- **21 Dec:** plans A–C are live for both indices. No fills by 10:50; US30 A missed by 2 pts.

## 7. EA versions (`ea/`)

| File | What it does |
|---|---|
| `NYMomentum_v2.mq5` (v2.01) | Older code-research EA (Portfolio v2). S7 = NY momentum + new session high/low. S8 = NY pullback to the 20-EMA. Exits: 2-ATR stop, trailing, flat before NY close. Edge is thin (about +0.1R per trade). Not the plan. |
| `ChartReadEA.mq5` (v1) | First mechanical version of the chart-read rules. 1H swing zones in the 1H trend, 5m rejection at the near edge, 15m trend filter, 2 positions (TP1 2R, runner to the next 1H zone), blackouts, 16:25 protect, 2-loss daily stop, CSV journal. |
| `ChartReadEA_v2.mq5` | Three setups: **H1** zones, **FLIP** (broken 15m swing retested), **NY** (day-range break, first retest after 16:45). Optional ConfirmSymbol (other index's 15m). Max 4 setups and 2 losses per day. |
| `ChartReadEA_v3.mq5` | v2 plus: FLIP setups only from 12:00 SAST (morning flips lost −$66 over 33 trades, Sep–Dec), and closes any position opened on an earlier day (v2 held a runner overnight). Magic 2614. |

- **v3 backtest (US30m, Sep–Dec):** +$152.89, PF 1.60, 21% drawdown, 86 setups. It matched several of Claude's US30 trades. USTECm matched less well.
- **Why MT5 results differ from the journal:** different zones, entry times, data feed (Exness vs OANDA), and the EA can't see what Claude sees.
- The 3 ChartReadEA files are on the old cloud copy only. They were never committed, so **they're not in this repo yet** (see section 9).

## 8. Repo layout

| Folder | Contents |
|---|---|
| `journal/` | Snapshots of the Sheet: `chart_read_journal.md`, `lessons.md`, `ideas.md`, `missed.md`, `reviews.md`. These may lag the live Sheet. |
| `knowledge-base/` | Early code research (Nov): confirmed / promising / rejected ideas, research log, market behaviour, drawdown study, portfolio v1/v2, `audit/` (sweep-reclaim audit), `scripts/` (Python backtests), `results/`, `charts/`, and a copy of the NYMomentum EA in `ea/`. |
| `research/` | Rule-based test scripts, results and charts. |
| `ea/` | MT5 EAs (see section 7) + the NYMomentum README. |
| `chart-reads/` | Annotated chart PNGs. |
| `skills/chart-read-forward-test/` | The skill with the daily routine, scoring, planning rules and auto-reviews. Load this first. |
| `README.md` | Overview (status from 30 Nov, out of date). |

Market data (`.pkl` files) is not in the repo.

## 9. Unfinished

- [ ] Finish the forward test to 25 Dec (about 10 more trades to reach the 45 bar), then write the go/no-go review.
- [ ] Commit `ea/ChartReadEA.mq5`, `_v2` and `_v3`.
- [ ] Refresh the `journal/*.md` snapshots from the Sheet, and update `README.md` status.
- [ ] Build the January funnel:
  - Supabase table for standing plans.
  - The EA reads plans, executes, does L28 stop-to-entry and trailing, and writes trades back.
  - Claude reviews the trades.
- [ ] Backtest I12 (news fade). It's still owed.
- [ ] Optional: run v3 out of sample, run US30m with ConfirmSymbol, and code I16 v2 (stop entry on runaway days).
- [ ] L27 review (entry depth) after the next near miss.
- [ ] XAUUSD side project: Azhar has 78 demo trades (77 closed). Next step is a journal → lessons review, building rules from the first half of the trades and testing them on the second half.
