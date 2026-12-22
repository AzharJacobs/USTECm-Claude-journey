"""History archiver: live CSVs / events / plans -> Supabase (candles, events, plans).

Every 5 min (just after the watcher): queue new closed candles, new events (event_key) and plan
changes (plan_id + version) into pipeline/data/buffer.db, then upload the queue with upserts.
If Supabase is unreachable the rows stay in the buffer and go up on a later run.
Keys come from .env (or .env.txt): SUPABASE_URL, SUPABASE_KEY. They are never printed or committed.

  python pipeline/archiver.py            loop (every 5 min, +60 s)
  python pipeline/archiver.py --once     one pass
  python pipeline/archiver.py --counts   row counts + oldest/newest candle per symbol/timeframe
"""
import argparse, glob, hashlib, json, logging, os, sqlite3, sys, time, urllib.error, urllib.request
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "watcher"))
import watcher as W                         # data_dir comes from pipeline/config.json

DB = os.path.join(ROOT, "pipeline", "data", "buffer.db")
LOG = os.path.join(ROOT, "logs", "archiver.log")
PLANS = os.path.join(ROOT, "pipeline", "data", "plans.json")
EVENT_DIRS = [os.path.join(ROOT, "events", d) for d in ("pending", "info", "done")]
CONFLICT = {"candles": "symbol,timeframe,time_utc", "events": "event_key", "plans": "plan_id,version",
            "results": "event_id"}   # one row per EA event, event_id from results.json is stable + unique
TFS = {"M5": 5, "M15": 15, "H1": 60}
BATCH = 1000
log = logging.getLogger("archiver")


def load_env():
    for name in (".env", ".env.txt"):
        p = os.path.join(ROOT, name)
        if os.path.exists(p):
            env = {}
            for l in open(p, encoding="utf-8-sig"):
                l = l.strip()
                if l and not l.startswith("#") and "=" in l:
                    k, v = l.split("=", 1)
                    env[k.strip()] = v.strip().strip("\"'")
            return env["SUPABASE_URL"].rstrip("/"), env["SUPABASE_KEY"]
    raise SystemExit("no .env / .env.txt with SUPABASE_URL and SUPABASE_KEY")


def db():
    os.makedirs(os.path.dirname(DB), exist_ok=True)
    c = sqlite3.connect(DB)
    c.executescript("""
      CREATE TABLE IF NOT EXISTS queue(tbl TEXT, k TEXT, payload TEXT, PRIMARY KEY(tbl,k));
      CREATE TABLE IF NOT EXISTS mark(name TEXT PRIMARY KEY, val TEXT);
      CREATE TABLE IF NOT EXISTS seen_events(k TEXT PRIMARY KEY);
      CREATE TABLE IF NOT EXISTS seen_results(k TEXT PRIMARY KEY);
      CREATE TABLE IF NOT EXISTS plan_state(plan_id TEXT PRIMARY KEY, hash TEXT, version INT);
      CREATE TABLE IF NOT EXISTS rejected(tbl TEXT, k TEXT, payload TEXT, error TEXT, PRIMARY KEY(tbl,k));""")
    if "row" not in [col[1] for col in c.execute("PRAGMA table_info(plan_state)")]:
        c.execute("ALTER TABLE plan_state ADD COLUMN row TEXT")   # last full row, for the "removed" version
    return c


def enqueue(c, tbl, k, row):
    c.execute("INSERT OR REPLACE INTO queue VALUES(?,?,?)", (tbl, k, json.dumps(row)))


# ---------- collectors ----------
def utc_iso(s):   # "2026-12-21 12:30:00" -> ISO with +00:00
    return s.replace(" ", "T") + "+00:00"


def candle_row(sym, tf, r):
    return dict(symbol=sym, timeframe=tf, time_utc=utc_iso(r["time_utc"]), time_sast=r["time_sast"].replace(" ", "T"),
                open=float(r["open"]), high=float(r["high"]), low=float(r["low"]), close=float(r["close"]),
                volume=int(r["tick_volume"]))


def collect_candles(c):
    import csv
    n = 0
    for sym in W.SYMBOLS:
        for tf in TFS:
            path = os.path.join(W.DATA, f"{sym}_{tf}.csv")
            if not os.path.exists(path):
                continue
            name = f"candle|{sym}|{tf}"
            row = c.execute("SELECT val FROM mark WHERE name=?", (name,)).fetchone()
            last = row[0] if row else ""
            newest = last
            for r in csv.DictReader(open(path, newline="")):
                if r["time_utc"] > last:
                    enqueue(c, "candles", f"{sym}|{tf}|{r['time_utc']}", candle_row(sym, tf, r))
                    newest = max(newest, r["time_utc"]); n += 1
            c.execute("INSERT OR REPLACE INTO mark VALUES(?,?)", (name, newest))
    return n


def collect_events(c):
    n = 0
    for d in EVENT_DIRS:
        for f in glob.glob(os.path.join(d, "*.json")):
            k = os.path.splitext(os.path.basename(f))[0]          # unique: time_symbol_event_hash
            if c.execute("SELECT 1 FROM seen_events WHERE k=?", (k,)).fetchone():
                continue
            try:
                e = json.load(open(f))
            except Exception:
                continue
            enqueue(c, "events", k, dict(event_key=k, symbol=e.get("symbol"), event=e["event"],
                                         priority=e.get("priority"), price=e.get("price"),
                                         time_sast=e["time_sast"].replace(" ", "T"),
                                         detail={"text": e.get("detail")}))
            c.execute("INSERT INTO seen_events VALUES(?)", (k,)); n += 1
    return n


# every plan row must carry exactly these keys: PostgREST rejects a batch whose objects differ (PGRST102)
PLAN_COLS = ("plan_id", "version", "symbol", "direction", "zone_low", "zone_high", "entry", "sl", "tp1", "tp2",
             "lot", "expiry_sast", "reason", "status", "created_sast")


def plan_row(**kw):
    return {col: kw.get(col) for col in PLAN_COLS}


def collect_plans(c):
    try:
        d = json.load(open(PLANS))
    except Exception:
        return 0
    stamp = (d.get("updated_sast") or W.now_sast().strftime("%Y-%m-%d %H:%M")).replace(" ", "T")
    n, live = 0, set()
    for p in d.get("plans", []):
        live.add(p["id"])
        core = {k: p.get(k) for k in ("symbol", "direction", "zone", "entry", "sl", "tp1", "tp2", "lot", "expiry_sast", "reason")}
        h = hashlib.md5(json.dumps(core, sort_keys=True).encode()).hexdigest()
        state = c.execute("SELECT hash, version FROM plan_state WHERE plan_id=?", (p["id"],)).fetchone()
        if state and state[0] == h:
            continue
        v = (state[1] + 1) if state else 1
        z = p.get("zone") or [None, None]
        row = plan_row(
            plan_id=p["id"], version=v, symbol=p["symbol"], direction=p["direction"], zone_low=z[0], zone_high=z[1],
            entry=p.get("entry"), sl=p.get("sl"), tp1=p.get("tp1"), tp2=p.get("tp2"), lot=p.get("lot"),
            expiry_sast=(p.get("expiry_sast") or "").replace(" ", "T") or None, reason=p.get("reason"),
            status="active", created_sast=stamp)
        enqueue(c, "plans", f"{p['id']}|{v}", row)
        c.execute("INSERT OR REPLACE INTO plan_state(plan_id, hash, version, row) VALUES(?,?,?,?)",
                  (p["id"], h, v, json.dumps(row))); n += 1
    for plan_id, h, v, last in c.execute("SELECT plan_id, hash, version, row FROM plan_state").fetchall():
        if plan_id not in live and h != "removed":     # plan left plans.json: record a final version
            base = json.loads(last) if last else dict(plan_id=plan_id, symbol="?", direction="?")
            row = plan_row(**{**base, "version": v + 1, "status": "removed", "created_sast": stamp})
            enqueue(c, "plans", f"{plan_id}|{v+1}", row)
            c.execute("INSERT OR REPLACE INTO plan_state(plan_id, hash, version, row) VALUES(?,?,?,?)",
                      (plan_id, "removed", v + 1, json.dumps(row))); n += 1
    return n


RES_COLS = ("event_id", "plan_id", "ticket", "symbol", "direction", "entry_price", "exit_price", "sl", "tp", "lot",
            "open_sast", "close_sast", "profit", "result_r", "status")


def collect_results(c):
    """PlanExecutor appends one record per placed/filled/modified/closed/cancelled/skipped event."""
    path = os.path.join(W.DATA, "results.json")
    try:
        recs = json.load(open(path, encoding="utf-8-sig")).get("results", [])
    except Exception:
        return 0
    n = 0
    for r in recs:
        k = r.get("event_id")
        if not k or c.execute("SELECT 1 FROM seen_results WHERE k=?", (k,)).fetchone():
            continue
        row = {col: r.get(col) for col in RES_COLS}
        for col in ("open_sast", "close_sast"):
            if row[col]:
                row[col] = row[col].replace(" ", "T")
        row["event"] = r.get("status")                       # placed|filled|modified|closed|cancelled|skipped
        row["time_sast"] = (r.get("time_sast") or "").replace(" ", "T") or None
        row["notes"] = r.get("notes")
        enqueue(c, "results", k, row)
        c.execute("INSERT INTO seen_results VALUES(?)", (k,)); n += 1
    return n


# ---------- upload ----------
def send_each(c, url, key, tbl, rows):
    """Upload a rejected batch row by row. Nothing is thrown away: bad rows move to the `rejected` table."""
    sent = 0
    for k, p in rows:
        try:
            post(url, key, tbl, [json.loads(p)])
            sent += 1
        except urllib.error.HTTPError as e:
            if e.code not in (400, 404, 409, 422):
                raise
            body = e.read()[:300].decode("utf-8", "replace")
            c.execute("INSERT OR REPLACE INTO rejected VALUES(?,?,?,?)", (tbl, k, p, body))
            log.error("%s %s rejected, kept in buffer.db table 'rejected': %s", tbl, k, body)
        c.execute("DELETE FROM queue WHERE tbl=? AND k=?", (tbl, k))
        c.commit()
    return sent

def post(url, key, tbl, rows):
    q = f"?on_conflict={CONFLICT[tbl]}" if CONFLICT[tbl] else ""
    req = urllib.request.Request(f"{url}/rest/v1/{tbl}{q}", method="POST",
                                 data=json.dumps(rows).encode(),
                                 headers={"apikey": key, "Authorization": "Bearer " + key,
                                          "Content-Type": "application/json",
                                          "Prefer": ("resolution=merge-duplicates," if CONFLICT[tbl] else "") + "return=minimal"})
    urllib.request.urlopen(req, timeout=60).read()


def flush(c, url, key):
    """Upload the queue. Returns (sent, left). Network errors keep rows buffered."""
    sent = 0
    for tbl in CONFLICT:
        while True:
            rows = c.execute("SELECT k, payload FROM queue WHERE tbl=? LIMIT ?", (tbl, BATCH)).fetchall()
            if not rows:
                break
            try:
                post(url, key, tbl, [json.loads(p) for _, p in rows])
            except urllib.error.HTTPError as e:
                body = e.read()[:300].decode("utf-8", "replace")
                log.error("%s upload rejected HTTP %s: %s", tbl, e.code, body)
                if e.code in (400, 404, 409, 422):      # retry one by one; keep only the bad rows, in `rejected`
                    try:
                        sent += send_each(c, url, key, tbl, rows)
                    except Exception as e2:
                        log.warning("Supabase unreachable (%s); rows stay buffered", type(e2).__name__)
                        c.commit(); break
                    c.commit(); continue
                c.commit(); return sent, c.execute("SELECT COUNT(*) FROM queue").fetchone()[0]
            except Exception as e:
                log.warning("Supabase unreachable (%s); %s rows stay buffered", type(e).__name__, "queued")
                c.commit(); return sent, c.execute("SELECT COUNT(*) FROM queue").fetchone()[0]
            c.executemany("DELETE FROM queue WHERE tbl=? AND k=?", [(tbl, k) for k, _ in rows])
            c.commit(); sent += len(rows)
    return sent, c.execute("SELECT COUNT(*) FROM queue").fetchone()[0]


def run_once():
    url, key = load_env()
    c = db()
    q = (collect_candles(c), collect_events(c), collect_plans(c), collect_results(c))
    c.commit()
    sent, left = flush(c, url, key)
    log.info("run: queued candles=%d events=%d plans=%d results=%d | uploaded=%d buffered=%d", *q, sent, left)


def counts():
    url, key = load_env()
    h = {"apikey": key, "Authorization": "Bearer " + key, "Prefer": "count=exact", "Range": "0-0"}

    def get(q):
        r = urllib.request.urlopen(urllib.request.Request(f"{url}/rest/v1/{q}", headers=h), timeout=60)
        return r.headers.get("Content-Range", "").split("/")[-1], json.loads(r.read() or "[]")
    sast = lambda s: s.replace("T", " ")[:16]
    print(f"{'symbol':8}{'tf':5}{'rows':>8}  {'oldest (SAST)':17}  newest (SAST)")
    for sym in W.SYMBOLS:
        for tf in TFS:
            n, _ = get(f"candles?select=id&symbol=eq.{sym}&timeframe=eq.{tf}")
            _, o = get(f"candles?select=time_sast&symbol=eq.{sym}&timeframe=eq.{tf}&order=time_utc.asc&limit=1")
            _, nw = get(f"candles?select=time_sast&symbol=eq.{sym}&timeframe=eq.{tf}&order=time_utc.desc&limit=1")
            print(f"{sym:8}{tf:5}{n:>8}  {sast(o[0]['time_sast']) if o else '-':17}  {sast(nw[0]['time_sast']) if nw else '-'}")
    for t in ("events", "plans", "results"):
        print(f"{t}: {get(t + '?select=id')[0]} rows")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--counts", action="store_true")
    a = ap.parse_args()
    if a.counts:
        return counts()
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    logging.basicConfig(filename=LOG, level=logging.INFO, format="%(asctime)s SAST %(message)s")
    logging.Formatter.converter = lambda *_: (datetime.now(timezone.utc) + timedelta(hours=2)).timetuple()
    while True:
        try:
            run_once()
        except Exception:
            log.exception("run failed")
        if a.once:
            return
        n = W.now_sast()                      # watcher +15 s, trigger +45 s, archiver +60 s
        nxt = n.replace(second=0) + timedelta(minutes=5 - n.minute % 5, seconds=60)
        time.sleep(max(1, (nxt - n).total_seconds()))


if __name__ == "__main__":
    main()
