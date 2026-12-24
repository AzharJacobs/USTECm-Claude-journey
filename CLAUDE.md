# CLAUDE.md — USTECm / US30 demo pipeline

## Goal
Automated **demo** trading for USTECm and US30m (Exness MT5) on Azhar's home PC.
A watcher flags market events, Claude makes the plans and keeps the journal and rules, the EA places the trades.
The chat forward test runs until 25 Dec 2026 (go/no-go by then). Build the pipeline in parallel; go live in January only if the bar is met.

## Working with Azhar
- Short answers. Simple words. No info dumps.
- SAST times only (SAST = UTC+2; Exness server = UTC+0).
- Decide, don't ask. Report what you did and why.
- Be proactive about misses and losses: every one ends in a rule change.
- His examples are illustrations, not rules.
- Never place real-money trades or log in for him. Demo only.

## Sources of truth
- **Rules:** `current_rules.md` (active rules only). History in `journal/lessons.md`.
- **Journal:** `journal/*.md` in this repo. The Claude Sheet is retired after the forward test.
- **State:** local JSON files on the PC (no Supabase).
- **Market data:** MT5 candle files from Exness (no TradingView).

## Every run (any run that makes or changes plans)
Before writing `plans.json`, query and read:
1. `current_rules.md`
2. `v_lessons` (all lessons)
3. `v_ideas_live` (Testing / Promising ideas)
4. `v_missed_recent` (last 15 missed moves)
5. The last 3 rows of `reviews`
6. `skills/chart-read-forward-test/SKILL.md` (planning rules + pattern check)

2–5 are views/tables in `db/journal.db` (see `db/README.md`). Then pattern-check every plan against the lessons, the
missed rows and past Lost trades (`v_claude_trades where status='Lost'`), and write the match in the plan's "why",
e.g. `Pattern check: L31 -> zone at 60% of the NY leg`. Where the skill differs from `current_rules.md`, the rules win.
The trigger does the queries itself and hands Claude the result in `events/running/memory.md`.

## Folder layout
| Path | What |
|---|---|
| `CLAUDE.md` | This file |
| `current_rules.md` | Active rules (1 page) |
| `HANDOFF.md` | Full background from the chat phase |
| `journal/` | Trades, lessons, ideas, missed, reviews |
| `db/` | `journal.db`: the chat's Claude Sheet as SQLite |
| `skills/chart-read-forward-test/` | Daily routine, scoring, auto-reviews |
| `ea/` | MT5 EAs (ChartReadEA v1–v3, NYMomentum v2) |
| `pipeline/` | Watcher + runner scripts (to build) |
| `pipeline/data/` | `watch_list.json`, `plans.json`, `results.json` (to build) |
| `knowledge-base/`, `research/` | Earlier code research and backtests |

## Pipeline plan
```
MT5 candles (Exness, M5/M15/H1)
  → watcher      flags events (zone touch, swing break, news window) → watch_list.json
  → Claude Code  reads candles + current_rules.md, writes plans       → plans.json
  → EA (MT5)     reads plans, places/manages demo trades (L28, trail)  → results.json
  → Claude Code  scores results, updates journal/ and rules
  → nightly git push
```
- `plans.json` = standing plans: id, symbol, dir, zone, entry, SL, TP1, TP2, expiry, rule tags.
- EA only executes; all thinking stays with Claude.
- Every result gets a review (win, loss, or not triggered).

## Scoring (unchanged)
Entry must trade through. SL and TP1 in the same 5m candle = Lost. Half off at TP1, SL to entry.
R = 0.5 × TP1 R + 0.5 × runner R. Loss = −1R. Unfilled by end of window = Not triggered.
