"""Build db/journal.db (SQLite) from the Claude Sheet export (db/claude_sheet_export.xlsx).

One table per Sheet tab, same columns as the Sheet:
  journal, summary, lessons, ideas, missed, reviews
Plus views the pipeline can query during decisions:
  v_claude_trades, v_open_plans, v_lessons, v_ideas_live, v_missed_recent, v_stats

Run:  python db/build_db.py  [path/to/export.xlsx]
"""
import re
import sqlite3
import sys
import datetime as dt
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parent
XLSX = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "claude_sheet_export.xlsx"
DB = ROOT / "journal.db"


def cell(v):
    if isinstance(v, dt.datetime):
        return v.strftime("%Y-%m-%d") if (v.hour, v.minute, v.second) == (0, 0, 0) else v.strftime("%Y-%m-%d %H:%M")
    if isinstance(v, dt.date):
        return v.strftime("%Y-%m-%d")
    if isinstance(v, dt.time):
        return v.strftime("%H:%M")
    return v


def rows(ws, min_row=2):
    for r in ws.iter_rows(min_row=min_row, values_only=True):
        r = [cell(v) for v in r]
        if any(v not in (None, "") for v in r):
            yield r


def main():
    wb = openpyxl.load_workbook(XLSX, data_only=True)
    if DB.exists():
        DB.unlink()
    con = sqlite3.connect(DB)
    c = con.cursor()

    c.executescript("""
    CREATE TABLE journal (row INTEGER PRIMARY KEY, date TEXT, time_sast TEXT, symbol TEXT, setup TEXT,
        direction TEXT, zone TEXT, why TEXT, entry REAL, sl REAL, tp1 REAL, tp2 REAL, risk_pts TEXT,
        status TEXT, result_r REAL, what_happened TEXT, ea_result_r REAL);
    CREATE TABLE summary (item TEXT, value TEXT);
    CREATE TABLE lessons (id TEXT PRIMARY KEY, date TEXT, lesson TEXT, from_trade TEXT, row INTEGER);
    CREATE TABLE ideas (id TEXT PRIMARY KEY, noticed TEXT, what_noticed TEXT, idea TEXT, test_rules TEXT,
        trades_tested REAL, won REAL, lost REAL, total_r REAL, status TEXT);
    CREATE TABLE missed (row INTEGER PRIMARY KEY, date TEXT, time_sast TEXT, symbol TEXT, move TEXT,
        real_pullback TEXT, my_plan TEXT, why_missed TEXT, fix TEXT);
    CREATE TABLE reviews (row INTEGER PRIMARY KEY, title TEXT, c2 TEXT, c3 TEXT, c4 TEXT);
    """)

    def num(v):
        if v in (None, ""):
            return None
        try:
            return float(str(v).replace(",", "").replace(" ", "").replace("+", ""))
        except ValueError:
            return None

    ws = wb["Journal"]
    for i, r in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
        r = [cell(v) for v in r][:16]
        if not any(v not in (None, "") for v in r):
            continue
        r += [None] * (16 - len(r))
        c.execute("INSERT INTO journal VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                  [i, r[0], r[1], r[2], r[3], r[4], r[5], r[6], num(r[7]), num(r[8]), num(r[9]), num(r[10]),
                   r[11], r[12], num(r[13]), r[14], num(r[15])])

    for r in rows(wb["Summary"], 1):
        c.execute("INSERT INTO summary VALUES (?,?)", [r[0], None if r[1] is None else str(r[1])])

    # Lesson IDs follow journal/lessons.md (the numbering current_rules.md uses; there is no L6).
    def norm(s):
        return re.sub(r"[^a-z0-9]", "", str(s).lower())
    repo_ids = {}
    md = ROOT.parent / "journal" / "lessons.md"
    if md.exists():
        for line in md.read_text(encoding="utf-8").splitlines():
            if re.match(r"^\| L\d+ \|", line):
                p = [x.strip() for x in line.strip().strip("|").split("|")]
                repo_ids.setdefault(p[0], norm(p[2]))

    n = 0
    for i, r in enumerate(wb["Lessons"].iter_rows(min_row=2, values_only=True), start=2):
        r = [cell(v) for v in r]
        if not r or r[1] in (None, ""):
            continue
        t = norm(r[1])
        hit = [k for k, v in repo_ids.items() if v[:40] and (v[:40] in t or t[:40] in v)]
        m = re.match(r"\s*(?:Lesson\s*|L)(\d+)", str(r[1]))
        if hit:
            n = int(hit[0][1:])
        elif m:
            n = int(m.group(1))
        else:
            n += 1
        lid = f"L{n}"
        if c.execute("SELECT 1 FROM lessons WHERE id=?", [lid]).fetchone():
            lid = f"L{n}-r{i}"
        c.execute("INSERT INTO lessons VALUES (?,?,?,?,?)", [lid, r[0], r[1], r[2], i])

    for r in rows(wb["Ideas"]):
        r += [None] * (10 - len(r))
        c.execute("INSERT OR REPLACE INTO ideas VALUES (?,?,?,?,?,?,?,?,?,?)",
                  [r[0], r[1], r[2], r[3], r[4], num(r[5]), num(r[6]), num(r[7]), num(r[8]), r[9]])

    for i, r in enumerate(wb["Missed"].iter_rows(min_row=2, values_only=True), start=2):
        r = [cell(v) for v in r][:8]
        if not any(v not in (None, "") for v in r):
            continue
        r += [None] * (8 - len(r))
        c.execute("INSERT INTO missed VALUES (?,?,?,?,?,?,?,?,?)", [i, *r])

    for i, r in enumerate(wb["Reviews"].iter_rows(min_row=1, values_only=True), start=1):
        r = [cell(v) for v in r][:4]
        if not any(v not in (None, "") for v in r):
            continue
        r += [None] * (4 - len(r))
        c.execute("INSERT INTO reviews VALUES (?,?,?,?,?)", [i, *[None if v is None else str(v) for v in r]])

    c.executescript("""
    CREATE VIEW v_claude_trades AS
      SELECT * FROM journal WHERE setup <> 'User trade' AND status IN ('Won','Lost','Breakeven') ORDER BY row;
    CREATE VIEW v_open_plans AS
      SELECT * FROM journal WHERE status IN ('Planned','Open') ORDER BY row;
    CREATE VIEW v_lessons AS SELECT id, date, lesson, from_trade FROM lessons ORDER BY row;
    CREATE VIEW v_ideas_live AS SELECT * FROM ideas WHERE status IS NULL OR status IN ('Testing','Promising');
    CREATE VIEW v_missed_recent AS SELECT * FROM missed ORDER BY row DESC LIMIT 15;
    CREATE VIEW v_stats AS
      SELECT COUNT(*) AS trades,
             SUM(status='Won') AS won, SUM(status='Lost') AS lost,
             ROUND(SUM(result_r),1) AS total_r, ROUND(AVG(result_r),2) AS avg_r
      FROM v_claude_trades;
    """)
    con.commit()
    for t in ["journal", "summary", "lessons", "ideas", "missed", "reviews"]:
        print(t, c.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0])
    print("stats", c.execute("SELECT * FROM v_stats").fetchone())
    con.close()


if __name__ == "__main__":
    main()
