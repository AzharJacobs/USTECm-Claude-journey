# USTECm-Claude-journey

Claude's research on USTECm (Nasdaq) and US30, built from Azhar's live trades and the raw candles.

## What's where

| Folder | What it holds |
|---|---|
| `journal/` | 30-day chart-read forward test (started 26 Nov 2026): every plan, entry, SL, TP, result, plus `lessons.md` and `ideas.md` (new setups being tested) |
| `knowledge-base/` | The research knowledge base: confirmed / promising / rejected ideas, research log, drawdown study, portfolio v1/v2, audit of the sweep & reclaim study |
| `research/` | Python test scripts, results (txt/csv) and charts from the rule-based tests |
| `ea/` | `NYMomentum_v2.mq5` MT5 EA and its README |
| `chart-reads/` | Annotated chart images from the chart reads |

## Where things stand (30 Nov 2026)

- **Rule-based (code) strategies:** edges on M5 are thin. Portfolio v2 makes about +0.1R per trade after costs, so returns at 0.05 lots are too small to be worth trading.
- **Chart-read forward test:** Claude has made 10 trades so far, 6 won and 4 lost, for +5.5R. Azhar has made 2 trades, both won, for +5.2R. It runs daily until 25 Dec, then gets compared with the code/EA version.
- The live journal is the Claude Sheet: https://claude.ai/artifact/8nLsyFZhnrfxJiCErHaE7N. The files in `journal/` are snapshots of it.

Times are SAST unless a file says otherwise. Market data (`.pkl` files) is not included.
