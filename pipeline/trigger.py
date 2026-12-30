"""Claude trigger: turns watcher wake events into plans. Plans only, no trading.

Every 5 min (just after the watcher): if events/pending/ has wake events and the last Claude
run was 15+ min ago -> bundle them and run `claude -p --model sonnet` with pipeline/prompts/wake.md.
Also: one run per hour (08:00-18:15, Mon-Fri, even with no events) and one at 08:45 (daily plan).
No Claude runs from 18:15 (no new plans). Every check rewrites plans.json in the data folder, changed
or not, so the EA's 2-hour freshness check never blocks valid plans.
After a good run: validate + copy plans.json to the data folder (pipeline/config.json), move events to events/done/.

  python pipeline/trigger.py          loop
  python pipeline/trigger.py --once   one check, then exit
  python pipeline/trigger.py --force  run Claude now (reason "manual") even if nothing is due
"""
import argparse, glob, json, logging, os, shutil, sqlite3, subprocess, sys, time
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "watcher"))
import watcher as W                       # reuse paths, bars, market_open

PENDING, INFO = W.PENDING, W.INFO
DONE = os.path.join(ROOT, "events", "done")
RUNNING = os.path.join(ROOT, "events", "running")
STATE = os.path.join(ROOT, "events", "trigger_state.json")
LOCK = os.path.join(ROOT, "events", "claude.lock")
LOG = os.path.join(ROOT, "logs", "trigger.log")
PLANS = os.path.join(ROOT, "pipeline", "data", "plans.json")
PROMPT = os.path.join(ROOT, "pipeline", "prompts", "wake.md")
JOURNAL = os.path.join(ROOT, "journal", "pipeline_journal.md")
NEWS = os.path.join(ROOT, "pipeline", "data", "news_today.json")   # extra no-entry window, one date
DROPS = os.path.join(ROOT, "events", "rule_drops.json")   # plan id -> why the hard rules removed it
MEMORY_DB = os.path.join(ROOT, "db", "journal.db")   # read before every run (CLAUDE.md "Every run")
MEMORY = (
    ("All lessons (v_lessons)", "SELECT * FROM v_lessons"),
    ("Ideas Testing/Promising (v_ideas_live)", "SELECT * FROM v_ideas_live"),
    ("Last 15 missed moves (v_missed_recent)", "SELECT * FROM v_missed_recent"),
    ("Last 3 reviews", "SELECT * FROM reviews ORDER BY row DESC LIMIT 3"),
    ("Past Lost trades (v_claude_trades)", "SELECT * FROM v_claude_trades WHERE status='Lost'"),
)
DATA_DIR = W.DATA
FMT = W.FMT

MIN_GAP_MIN = 15          # min minutes between wake runs
HOURLY_MIN = 60
RUN_WINDOW = ((8, 0), (18, 15))  # wake + hourly runs only inside this SAST window (events wait outside it)
CUTOFF = RUN_WINDOW[1]           # no new plans from here (the EA takes no entries after it either)
DAILY = (8, 45)
LOCK_STALE_MIN = 30
RUN_TIMEOUT_S = 900
TAIL = {"M5": 72, "M15": 96, "H1": 72}   # 6h M5, 24h M15, 3 days H1

log = logging.getLogger("trigger")


def jload(path, default):
    try:
        return json.load(open(path))
    except Exception:
        return default


def pending_events():
    out = []
    for f in sorted(glob.glob(os.path.join(PENDING, "*.json"))):
        try:
            e = json.load(open(f)); e["_file"] = f; out.append(e)
        except Exception as ex:
            log.error("bad event file %s: %s", f, ex)
    return out


def due(now, st, n_events):
    """Return a reason string or None."""
    last = datetime.strptime(st["last_run"], FMT) if st.get("last_run") else None
    since = (now - last) if last else timedelta(days=99)
    if (now.hour, now.minute) >= CUTOFF:
        return None
    weekday = now.weekday() < 5
    if weekday and (now.hour, now.minute) >= DAILY and st.get("last_daily") != now.strftime("%Y-%m-%d"):
        return "daily"
    lo, hi = RUN_WINDOW
    in_window = weekday and lo <= (now.hour, now.minute) < hi      # wake and hourly runs: 08:00-18:15 SAST
    if in_window and n_events and since >= timedelta(minutes=MIN_GAP_MIN):
        return "wake"
    if in_window and since >= timedelta(minutes=HOURLY_MIN):
        return "hourly"
    return None


def acquire_lock():
    try:
        if os.path.exists(LOCK) and time.time() - os.path.getmtime(LOCK) > LOCK_STALE_MIN * 60:
            log.warning("removing stale lock")
            os.remove(LOCK)
        fd = os.open(LOCK, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        os.write(fd, f"{os.getpid()} {W.now_sast().strftime(FMT)}".encode()); os.close(fd)
        return True
    except FileExistsError:
        return False


def write_memory():
    """Query the journal database into events/running/memory.md. Any failure stops the run: no plans without it."""
    con = sqlite3.connect(f"file:{MEMORY_DB.replace(os.sep, '/')}?mode=ro", uri=True)
    try:
        out = []
        for title, query in MEMORY:
            cur = con.execute(query)
            cols = [d[0] for d in cur.description]
            rows = cur.fetchall()
            out.append(f"## {title}: {len(rows)} rows")
            out += ["- " + " | ".join(f"{c}: {v}" for c, v in zip(cols, r) if v not in (None, "") and c != "row")
                    .replace("\n", " ") for r in rows]
    finally:
        con.close()
    for name in ("lessons.md", "missed.md", "reviews.md"):          # the chat writes these first; the db can lag
        try:
            tail = open(os.path.join(ROOT, "journal", name), encoding="utf-8").read()[-3000:]
        except OSError:
            continue
        out.append(f"\n## Latest journal/{name} (may be newer than the database)\n{tail}")
    with open(os.path.join(RUNNING, "memory.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")


def rearm_due(now, st):
    """Plans the EA cancelled today on a 5m close through the zone (L3) that no planner run has checked yet."""
    try:
        results = json.load(open(os.path.join(DATA_DIR, "results.json"), encoding="utf-8-sig"))["results"]
    except Exception as ex:
        log.warning("results.json not read for re-arm check: %s", ex)
        return []
    seen, out = set(st.get("rearm_checked", [])), {}
    for e in results:
        if (e.get("status") == "skipped" and "(L3)" in (e.get("notes") or "") and e["plan_id"] not in seen
                and e["time_sast"].startswith(now.strftime("%Y-%m-%d"))):
            out[e["plan_id"]] = {"old_id": e["plan_id"], "symbol": e["symbol"], "direction": e["direction"],
                                 "old_entry": e["entry_price"], "old_sl": e["sl"], "cancelled_sast": e["time_sast"][11:16]}
    return list(out.values())


def prep_context(now, reason, events, rearm=()):
    os.makedirs(RUNNING, exist_ok=True)
    write_memory()
    clean = [{k: v for k, v in e.items() if k != "_file"} for e in events]
    state = {s: {tf: f"{way} ({det})" for tf, (way, det) in v.items()} for s, v in trends().items()}
    json.dump({"now_sast": now.strftime(FMT), "reason": reason, "trend": state, "news_blackout": news_today(now), "rearm_due": list(rearm), "events": clean},
              open(os.path.join(RUNNING, "bundle.json"), "w"), indent=1)
    lines = []
    for sym in W.SYMBOLS:
        for tf, n in TAIL.items():
            lines.append(f"# {sym} {tf} (last {n} closed bars; time_sast = bar OPEN)  o,h,l,c")
            for b in W.load_bars(sym, tf)[-n:]:
                lines.append(f"{b['t']:%m-%d %H:%M},{b['o']},{b['h']},{b['l']},{b['c']}")
    open(os.path.join(RUNNING, "candles.txt"), "w").write("\n".join(lines))


def git_pull():
    """Fast-forward to GitHub before a run (fresh db and rules). Never merges, stashes or overwrites local
    changes; on any failure the run uses the local copy."""
    try:
        r = subprocess.run(["git", "-c", "pull.rebase=false", "-c", "merge.autostash=false", "pull", "--ff-only"],
                           cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60,
                           stdin=subprocess.DEVNULL, env={**os.environ, "GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never"},
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if r.returncode:
            log.warning("git pull failed, using the local copy: %s", " / ".join((r.stderr or r.stdout).split("\n"))[:300])
        elif "Already up to date" not in r.stdout:
            log.info("git pull: %s", " / ".join(r.stdout.split("\n"))[:200])
    except Exception as ex:
        log.warning("git pull failed, using the local copy: %s", ex)


def claude_exe():
    return shutil.which("claude") or os.path.join(os.environ.get("APPDATA", ""), "npm", "claude.cmd")


def run_claude(now, reason, events, rearm=()):
    prep_context(now, reason, events, rearm)
    prompt = open(PROMPT, encoding="utf-8").read() + (
        f"\n\n## This run\nNow: {now.strftime(FMT)} SAST. Reason: {reason}. "
        f"Wake events bundled: {len(events)} (see events/running/bundle.json).\n")
    if rearm:
        prompt += ("RE-ARM CHECK due (L3 cancel): " + "; ".join(
            f"{r['old_id']} {r['symbol']} {r['direction']} entry {r['old_entry']} SL {r['old_sl']}, cancelled {r['cancelled_sast']}"
            for r in rearm) + ".\n")
    n = news_today(now)
    if n:
        prompt += (f"NEWS BLACKOUT today {n['blackout_start']}-{n['blackout_end']} SAST ({n.get('note', 'news')}): "
                   "the EA takes no entries then. Do not count on a fill inside it.\n")
    cmd = [claude_exe(), "-p", "--model", "sonnet", "--permission-mode", "dontAsk",
           "--settings", os.path.join(ROOT, "pipeline", "trigger_settings.json"),
           "--strict-mcp-config", "--disable-slash-commands", "--no-session-persistence",
           "--output-format", "json"]
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    r = subprocess.run(cmd, input=prompt, cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                       timeout=RUN_TIMEOUT_S, creationflags=flags)
    out, denials = (r.stdout or "").strip(), []
    try:   # --output-format json: {"result": "...", "permission_denials": [...]}
        j = json.loads(out)
        out, denials = (j.get("result") or "").strip(), j.get("permission_denials") or []
    except Exception:
        pass
    return r.returncode, out, (r.stderr or "").strip(), denials


def news_today(now):
    """Today's news blackout, or None."""
    n = jload(NEWS, {})
    return n if n.get("date") == f"{now:%Y-%m-%d}" else None


def last_break(sym, tf, minutes, csv):
    """("up"|"down", detail) of the latest structure break on closed candles; (None, ...) if there is none."""
    brk = [e for e in W.swing_events(sym, W.load_bars(sym, csv), tf, minutes) if e["event"].startswith("structure_break_")]
    if not brk:
        return None, f"no {tf} break in the data"
    e = brk[-1]
    return ("up" if "_up_" in e["event"] else "down"), f"{e['detail']}, broke {e['time_sast'][5:16]}"


def trends():
    return {s: {"1h": last_break(s, "1h", 60, "H1"), "15m": last_break(s, "15m", 15, "M15")} for s in W.SYMBOLS}


MIN_R = 1.5  # L29, checked when the plan is made (the EA only has a 1.0R floor)


def rule_breaks(plan, tr):
    """The hard rules every plan must pass. Returns the reasons it fails (empty = ok)."""
    want = "up" if plan["direction"] == "Buy" else "down"
    why = []
    way, det = tr[plan["symbol"]]["1h"]
    if way != want:
        why.append(f"against the 1H trend: {plan['symbol']} 1H is {way or 'unknown'} ({det})")
    risk = abs(plan["entry"] - plan["sl"])
    rr = abs(plan["tp1"] - plan["entry"]) / risk if risk else 0
    if rr < MIN_R - 1e-9:
        why.append(f"L29: TP1 is only {rr:.2f}R from entry")
    for other in W.SYMBOLS:
        way, det = tr[other]["15m"]
        if other != plan["symbol"] and way and way != want:
            why.append(f"L17/L21: {other} is breaking {way} on 15m ({det})")
    return why


def enforce_rules():
    """Remove plans that fail the hard rules from plans.json and watch_list.json; journal why."""
    d = json.load(open(PLANS, encoding="utf-8-sig"))
    tr, drops = trends(), jload(DROPS, {})
    keep, new = [], []
    for pl in d["plans"]:
        why = "; ".join(rule_breaks(pl, tr))
        if not why:
            keep.append(pl); drops.pop(pl["id"], None)
            continue
        if pl["id"] not in drops:
            new.append((pl["id"], why))
        drops[pl["id"]] = why
    gone = {pl["id"] for pl in d["plans"]} - {pl["id"] for pl in keep}
    if gone:
        stamp = W.now_sast()
        d["plans"], d["updated_sast"] = keep, f"{stamp:%Y-%m-%d %H:%M}"
        json.dump(d, open(PLANS, "w", encoding="utf-8"), indent=1)
        watch = jload(W.WATCH, None)
        if watch:
            watch["zones"] = [z for z in watch.get("zones", []) if z["id"] not in gone]
            watch["updated_sast"] = d["updated_sast"]
            json.dump(watch, open(W.WATCH, "w", encoding="utf-8"), indent=1)
        for pid, why in new:
            log.info("hard rule removed %s: %s", pid, why)
        if new:
            with open(JOURNAL, "a", encoding="utf-8") as f:
                f.write(f"\n## {stamp:%Y-%m-%d %H:%M} SAST — hard rules\n"
                        + "".join(f"Removed {pid}: {why}.\n" for pid, why in new))
    json.dump(drops, open(DROPS, "w"), indent=1)


def publish_plans():
    """Validate plans.json, apply the hard rules and copy it to the EA folder."""
    d = json.load(open(PLANS))
    assert isinstance(d.get("plans"), list), "plans.json needs a 'plans' list"
    for pl in d["plans"]:
        for k in ("id", "symbol", "direction", "zone", "entry", "sl", "tp1", "tp2", "lot", "expiry_sast", "reason"):
            assert k in pl, f"plan {pl.get('id')} missing {k}"
    enforce_rules()
    d = json.load(open(PLANS, encoding="utf-8-sig"))
    shutil.copyfile(PLANS, os.path.join(DATA_DIR, "plans.json"))
    if os.path.exists(NEWS):
        shutil.copyfile(NEWS, os.path.join(DATA_DIR, "news_today.json"))
    try:                                            # queue this version now, before a later run can overwrite it
        import archiver
        c = archiver.db()
        archiver.collect_plans(c)
        c.commit()
        c.close()
    except Exception:
        log.exception("plan snapshot failed (the archiver will retry)")
    return len(d["plans"])


STALE_MIN = 10          # heartbeat older than this on a weekday = MT5 feed is down


def feed_down(now, st, force=False):
    """No planning on dead candles. Warns on screen once per outage (weekdays, run window)."""
    lo, hi = RUN_WINDOW
    if not force and not (now.weekday() < 5 and lo <= (now.hour, now.minute) < hi):
        return False
    try:
        last = datetime.strptime(open(os.path.join(DATA_DIR, "heartbeat.txt")).read().strip()[:19], "%Y-%m-%d %H:%M:%S")
    except Exception:
        last = None
    if last and now.replace(tzinfo=None) - last <= timedelta(minutes=STALE_MIN):
        if st.pop("feed_alerted", None):
            log.info("candle feed is back")
            json.dump(st, open(STATE, "w"))
        return False
    msg = f"USTEC pipeline: no candles since {last or 'unknown'}. Start MT5 (F:\\MT5 USTEC-US30) with /portable."
    log.warning("check %s: feed down, no planner run. %s", now.strftime("%H:%M"), msg)
    if not st.get("feed_alerted"):
        try:
            subprocess.Popen(["msg", "*", msg], creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except Exception as ex:
            log.warning("screen alert failed: %s", ex)
        st["feed_alerted"] = True
        json.dump(st, open(STATE, "w"))
    return True


def check(force=False):
    now = W.now_sast()
    st = jload(STATE, {})
    events = pending_events()
    if feed_down(now, st, force):
        return
    reason = "manual" if force else due(now, st, len(events))
    if force and (now.hour, now.minute) >= CUTOFF:
        log.info("forced run refused: no new plans after %02d:%02d", *CUTOFF)
        return
    if not reason:
        log.info("check %s: nothing due (%d pending)", now.strftime("%H:%M"), len(events))
        return
    if not acquire_lock():
        log.info("skip: another Claude run holds the lock (%d pending)", len(events))
        return
    t0 = time.time()
    try:
        # events arriving mid-run stay in pending for the next run
        git_pull()
        rearm = rearm_due(now, st)
        rc, out, err, denials = run_claude(now, reason, events, rearm)
        secs = time.time() - t0
        ok = rc == 0
        note = ""
        if ok:
            try:
                note = f"plans.json ok, {publish_plans()} plans, copied to data folder"
            except Exception as ex:
                ok, note = False, f"plans.json problem: {ex}"
        if ok:
            os.makedirs(DONE, exist_ok=True)
            for e in events:
                shutil.move(e["_file"], os.path.join(DONE, os.path.basename(e["_file"])))
            st["last_run"] = now.strftime(FMT)
            st["rearm_checked"] = (st.get("rearm_checked", []) + [r["old_id"] for r in rearm])[-100:]
            if reason == "daily":
                st["last_daily"] = now.strftime("%Y-%m-%d")
        else:
            st["last_run"] = now.strftime(FMT)     # still back off 15 min; events stay pending for retry
        json.dump(st, open(STATE, "w"))
        log.info("RUN reason=%s events=%d duration=%.0fs exit=%s result=%s | %s", reason, len(events), secs, rc,
                 "OK" if ok else "FAILED", note or (err[:300] if err else ""))
        for d in denials:
            log.warning("PERMISSION DENIED tool=%s input=%s", d.get("tool_name"),
                        json.dumps(d.get("tool_input"), ensure_ascii=False)[:300])
        if out:
            log.info("claude said: %s", " / ".join(out.splitlines())[:600])
    except subprocess.TimeoutExpired:
        log.error("RUN reason=%s TIMEOUT after %ds; events stay pending", reason, RUN_TIMEOUT_S)
        st["last_run"] = now.strftime(FMT); json.dump(st, open(STATE, "w"))
    except Exception:
        log.exception("RUN reason=%s crashed before/while running Claude; events stay pending, backing off", reason)
        st["last_run"] = now.strftime(FMT); json.dump(st, open(STATE, "w"))
    finally:
        try: os.remove(LOCK)
        except OSError: pass


def refresh_plans():
    """Rewrite the EA's plans.json (changed or not) so it never looks stale. Skipped mid-run."""
    if os.path.exists(LOCK):
        return
    try:
        publish_plans()
    except Exception:
        log.exception("plans.json rewrite failed")


def update_journal():
    """journal/pipeline/ follows every run, fill and close. Never allowed to break the trigger."""
    try:
        import journal
        journal.tick()
    except Exception:
        log.exception("journal update failed")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    logging.basicConfig(filename=LOG, level=logging.INFO, format="%(asctime)s SAST %(message)s")
    logging.Formatter.converter = lambda *_: (datetime.now(timezone.utc) + timedelta(hours=2)).timetuple()
    while True:
        try:
            check(a.force)
        except Exception:
            log.exception("check failed")
        update_journal()
        refresh_plans()
        if a.once or a.force:
            return
        n = W.now_sast()   # next check: 5-min mark + 45 s (watcher runs at +15 s)
        nxt = n.replace(second=0) + timedelta(minutes=5 - n.minute % 5, seconds=45)
        time.sleep(max(1, (nxt - n).total_seconds()))


if __name__ == "__main__":
    main()
