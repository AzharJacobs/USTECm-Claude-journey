# Confirmed findings

> **AUDIT 25 Nov:** C2, C3 and C5 were produced with the old engine, which had the wrong summer clock and low costs. Their "no edge" conclusions should only get stronger after the fix, but their numbers are **unverified** until re-run. C1 does not depend on the day boundary.


## C1 — The US data / NY open window is a stop-hunting zone
**Test:** for every M5 bar since 2024, did price move 75 pts BOTH ways in the next hour? (`results/whipsaw_by_time_USTEC.txt`)

| SAST start | Hit both sides | Avg 1h move |
|---|---|---|
| 09:00–13:00 | 0.1–0.4% | 42–52 pts |
| 15:00–16:00 | **8–9%** | **115–123 pts** |
| 16:30 | 5.6% | 110 pts |
| 17:00–21:00 | 2–4% | 72–94 pts |

- A fixed 75-pt stop is 20x+ more likely to get whipsawed at 15:00–16:30 than in the London morning.
- Matches the live trades: London 7W/3L (+$95.70) vs 14:30–17:00 3W/5L (−$16.83).
- **Note:** NY open is 16:30 SAST in SA winter-time (Nov–Mar) and 15:30 SAST Mar–Nov (US daylight saving). The danger window moves with it.

## C2 — Lines alone are not a signal (✅ re-checked with next-candle entry, pass 4: still ≈0R or worse)
**Test:** first touch of Asia High/Low and PDH/PDL during 09:00–21:00, ~3,200 events per index.
- Fading the level: ≈ 0R average. Trading the break: ≈ 0R average. Both lose after spread.
- True on USTEC and US30, both periods.
- ✅ This agrees with Azhar: the line is the map, not the trigger. The edge must come from *how* price arrives and *what candle* forms.

## C3 — A candle just "closing back" at the level is not confirmation
- Any candle that closes back the right colour: −0.003 to −0.12R (all 4 samples).
- Engulfing candles: negative in 7 of 8 tests (one +0.04R).
- So colour/engulfing is not the signal. See P3 for the candle that *did* show something.

## ~~C4 — Drift-then-poke fade~~ ❌ WITHDRAWN 25 Nov (pass 3) — test artefact, see 03_rejected

<details><summary>old notes (kept for the record)</summary>

**Setup:** in 09:00–14:30, price had been moving AWAY from a level for 30 min, then pokes into it (first touch) → fade at the level, 1R target.
- Inside the full v0 backtest: USTEC +0.21R / +0.25R · US30 +0.17R / +0.13R (IS / OOS), win rate 59–65%.
- Robustness (`results/drift_fade_robustness.txt`): 35 of 36 settings positive (speed cut-off −1/0/+1 × stop 1.5/2.5/3.5 ATR × IS/OOS × 2 indices). Not a knife-edge.
- Tighter stop (1.5 ATR) did as well or better than 2.5 ATR.
- ⚠️ Only ~3–4 trades a month per index. Entry assumes a limit fill at the exact level — real fills may miss some.
</details>

## C5 — On sweep reversals, tiny sweeps and tight stops lose (pass 5)
> **AUDIT 25 Nov: DOWNGRADED to observation.** Still loses more than other sweeps, but partly a cost effect, and every sweep loses after the corrections. See `audit/2026-11-25_sweep_reclaim/AUDIT.md`. Original text kept below.

Sweep past a level → close back inside within 3 candles → enter next candle, 2R.
| Condition | USTEC IS / OOS | US30 IS / OOS |
|---|---|---|
| Sweep ≤ 0.3 ATR past level | −0.13 / −0.26R | −0.16 / −0.10R |
| Stop < 1 ATR from entry | −0.13 / −0.30R | −0.30 / −0.06R |
- Negative in all 4 samples. A tiny poke past a line is noise, and a tight stop just gets wicked (matches trades #7, #14).
