# db/ — the chat's Claude Sheet as one database

`journal.db` (SQLite) holds every tab of the chat's Claude Sheet, same columns:

| Table | Sheet tab | Key columns |
|---|---|---|
| `journal` | Journal | date, time_sast, symbol, setup, direction, zone, why, entry, sl, tp1, tp2, status, result_r, what_happened |
| `summary` | Summary | item, value |
| `lessons` | Lessons | id (L1–L31, same numbering as `current_rules.md`), date, lesson, from_trade |
| `ideas` | Ideas | id (I1–I20), what_noticed, idea, test_rules, trades_tested, won, lost, total_r, status |
| `missed` | Missed | date, symbol, move, real_pullback, my_plan, why_missed, fix |
| `reviews` | Reviews | row, title + 3 text columns |

Views for decisions:

| View | Use |
|---|---|
| `v_lessons` | every lesson, in order — read before planning |
| `v_ideas_live` | ideas still Testing / Promising |
| `v_missed_recent` | last 15 missed moves — pattern check |
| `v_claude_trades` | scored Claude trades (no user trades) |
| `v_open_plans` | Planned / Open rows |
| `v_stats` | trades, won, lost, total R, avg R |

Example: `python -c "import sqlite3;c=sqlite3.connect('db/journal.db');print(c.execute('select * from v_stats').fetchall())"`

## Updating

- `claude_sheet_export.xlsx` = latest export of the Sheet. Rebuild with `python db/build_db.py`.
- The chat refreshes the export + db at the end of each day until the forward test ends (25 Dec).
- After that, the db is the source of truth: pipeline and chat both write to it.
