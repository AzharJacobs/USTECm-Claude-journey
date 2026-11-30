# USTEC Research Knowledge Base

Started: 25 Nov 2026 · Research pass 1
All times SAST unless stated. Raw data and MT5 reports are in UTC (server time = UTC, checked).

## Files
| File | What's in it |
|---|---|
| `01_confirmed.md` | Findings that held in-sample, out-of-sample AND on both indices (see audit notes inside) |
| `02_promising.md` | Held in most tests, but small edge or small sample — keep testing |
| `03_rejected.md` | Ideas tested and found to have no edge |
| `04_trade_journal.md` | Notes on each live trade (charts in `charts/`) |
| `05_strategy_draft.md` | Strategy v0 built from the above — NOT validated yet |
| `06_next_tests.md` | Queue of what to test next |
| `07_research_log.md` | Dated log of each research pass |
| `08_market_behaviour.md` | How the two indices actually behave (round 2) |
| `09_strategy_portfolio_v1.md` | Current best candidate: NY momentum portfolio, ~3 trades/day (exploratory) |
| `10_drawdown_study.md` | What does and doesn't reduce the drawdown (round 4) |
| `11_portfolio_v2.md` | **Current best:** NY momentum with the 20-day trend, ~2 trades/day |
| `research_round2_2026-11-25/` | Pre-registered rules, corrected engine, scripts, results, charts |
| `results/` | Raw test outputs |
| `scripts/` | Code that produced every number (edit paths in `lib.py` before running) |

## Rules for this knowledge base
1. A finding only moves to **Confirmed** if it holds in 2022–24, in 2025–26, and on USTEC + US30.
2. Every number must have a script behind it.
3. Live trades are evidence, not rules (only 18 setups so far).
4. Rejected ideas stay recorded so we don't re-test them blindly.
5. **Entry candle can never count toward the target.** M5 hides the order of high/low inside a candle (lesson from C4).
6. **Session day = 18:00 New York → 18:00 New York.** Never fixed UTC hours: the open moves between 00:00 and 01:00 SAST with US daylight saving (audit 25 Nov).
7. **Default costs = recorded spread at entry + 0.5 pt slippage each way.** Fixed low spreads only as a "best case".
8. **One trade at a time per index.** No double-counting of one move across several levels.
9. **Two labels only:**
   - *Exploratory:* anything found by slicing or looking around.
   - *Validated:* the rule was written down before the test, it ran on the corrected engine, held on both indices and both periods, its 95% range is above zero, and it has ≥ 100 trades per sample.
   Nothing is validated today.

## Audits
| Date | What | Verdict |
|---|---|---|
| 25 Nov 2026 | Sweep & reclaim (`audit/2026-11-25_sweep_reclaim/`) | Rejected, incl. deep sweeps. Originals preserved, corrections documented |

## Data used
- USTECm + US30m M5, Jan 2022 → Nov 2026 (H1/H4/M15 rebuilt from M5)
- USTEC M5 ends **23 Nov 15:30 UTC** → the 4 setups on 24 Nov have no candle data yet
- US30 data ends 9 Nov
- Test split: in-sample (IS) 2022–2024, out-of-sample (OOS) 2025–2026
- Costs: spread 1.2 pts (USTEC), 1.5 pts (US30) per trade
