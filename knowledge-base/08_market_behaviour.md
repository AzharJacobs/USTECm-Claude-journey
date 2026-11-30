# How USTEC and US30 behave (round 2, 25 Nov 2026)

Engine: corrected (README rules 5–8). Data: 2022 → Nov 2026. Files: `research_round2_2026-11-25/`.
Labels: 🟢 seen on both indices in both periods · 🟡 one index or one period · 🔴 not there.

| # | Behaviour | Evidence | Label |
|---|---|---|---|
| B1 | **The NY session trends.** Big 30-min moves in NY tend to keep going for the next hour | After a ≥ 4 ATR 30-min move in the NY open hour / mid-session, the next 60 min continue +0.06 to +0.79 ATR (all 4 samples). Momentum trades are positive *before costs* in all 4 | 🟢 |
| B2 | **London and Asia don't trend.** Big moves there half-revert, but too weakly to trade | London/Asia momentum AND fades both lose at today's cost on both indices (tested on 2022–24) | 🔴 (no tradeable edge) |
| B3 | **Fading moves has zero raw edge**, at any session | S2/S6 fades ≈ 0R before costs, −0.10 to −0.47R after | 🟢 (as a "don't") |
| B4 | **A move that makes a new session high/low is the strongest kind of momentum** | Before costs: USTEC +0.071 vs +0.035R, US30 +0.128 vs +0.002R (2022–24) | 🟢 |
| B5 | **Quiet hours are followed by bigger hours** (volatility clusters) | Tightest-range hour → next hour 1.3× bigger; widest → 0.7–0.8×. Same on both, both periods | 🟢 (but breakouts of quiet ranges lose after costs) |
| B6 | **Time-of-day direction effects are tiny and unstable** | No 30-min slot is reliably up or down in both periods | 🔴 |
| B7 | **The first 30 min of NY predicts the rest of the session, weakly** | USTEC corr +0.08 / +0.11, US30 −0.06 / +0.12 | 🟡 |
| B8 | **Costs decide everything.** The recorded spread was 4–7 pts in 2022–24 and is 1.1–1.3 since 2026 Q3 | The same strategies go from ≈ 0R (old spreads) to +0.05–0.10R (today's spreads) | 🟢 |
| B9 | **Profits come from a few big trend days** | The portfolio turns negative if the best 20 of ~1,200 days are removed | 🟢 (expect long flat spells) |

## What the charts showed (`research_round2_2026-11-25/charts/`)
- **Winners:** steady stair-step trends after the NY open (USTEC 21 Sep, both indices 5 Nov, US30 30 Oct). Price keeps hugging the 20-EMA, and a 2-hour hold captured 3–11R.
- **Losers:** entries right after one huge spike candle far from the EMA (USTEC 28 Oct, US30 7 Sep). Those were exhaustion, not trend. The other losers were pullback entries after the trend had already turned (US30 21 Sep, 29 Oct).
- **Next idea to test (not yet tested):** skip momentum entries when price is stretched far from the 20-EMA.

## What this means against Azhar's habits
- **Your habit:** closing winners early in chop. **The data:** the money is in holding trend-day winners. Early exits cut exactly the trades that pay.
- **Your habit:** many entries are fades at levels. **The data:** fades have no raw edge on these indices. Trading *with* NY momentum does.
