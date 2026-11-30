# Drawdown study (round 4, 25 Nov 2026)

Base: portfolio v1 at today's costs. Each idea was written down first (PREREG round 4). Scored on total R ÷ max drawdown.

| Idea | 2022–24 ret/DD | 2025–26 ret/DD | Verdict |
|---|---|---|---|
| **Base** | 3.28 (DD −54R) | 1.70 (DD −58R) | — |
| D1 Daily loss limit 2R / 3R / 4R | 1.77 / 2.56 / 3.99 | 0.26 / 1.63 / 1.51 | ❌ Cuts the trend-day winners that come after early losses |
| D2 Max trades/day 3 / 4 / 5 | 1.46 / 2.68 / 3.59 | 0.93 / 0.93 / 1.80 | ➖ "Max 5" is a tiny gain, within noise |
| D3 Max open at once 1 / 2 | 1.59 / 3.08 | **2.53 (DD −29R)** / 1.20 | ➖ "Max 1" halved the 2025–26 DD but made 2022–24 worse. Mixed |
| D4 Over-stretch filter k = 3 / 4 / 5 | 1.19 / 3.32 / 3.02 | 0.93 / −0.28 / 0.30 | ❌ Helped 2022–24, broke 2025–26 → overfit |
| D5 Breakeven at +1R | 5.54 (DD −42R) | 0.66 (DD −67R) | ❌ Same: great in 2022–24, bad in 2025–26 |
| D6 Equity-curve filter | 3.29 | 0.20 | ❌ |

**Conclusion:** no rule-based filter reliably reduces the drawdown. Several looked great on 2022–24 and failed on 2025–26. That is exactly the overfitting trap.

## The drawdown is built into this kind of edge (Monte Carlo, 2,000 shuffles)
- Win rate ~36% with +0.07R per trade means long losing runs are normal.
- Typical worst drawdown in **any 1 year: ~35R**. Bad case (worst 5%): **~65–70R**.
- The actual −54R / −58R was normal, not bad luck.

## Levers that DO work
1. **Risk per trade (sizing).** The drawdown in R doesn't change, but the drawdown in $ does.
   - At the 0.05 minimum lot, risk ≈ $1.90 (USTEC, ~38 pt stop) to $3–3.80 (US30, 59–76 pt stops). US30 contract value is assumed the same as USTEC; check it in MT5.
   - Average ≈ $2.90/trade, so a typical yearly DD ≈ $100 and the bad case ≈ $200.
   - ⚠️ That is more than a $150 account. Keeping the bad case under ~25% of the account needs roughly $800.
2. **A better edge.** Raise avg R per trade with stronger signals.
3. **Uncorrelated strategies** (e.g., a London strategy). They lower the DD of the combined portfolio. None survives costs yet.

(Not financial advice. This is arithmetic on the backtest.)
