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
import argparse, glob, json, logging, os, shutil, subprocess, sys, time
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


def prep_context(now, reason, events):
    os.makedirs(RUNNING, exist_ok=True)
    clean = [{k: v for k, v in e.items() if k != "_file"} for e in events]
    json.dump({"now_sast": now.strftime(FMT), "reason": reason, "events": clean},
              open(os.path.join(RUNNING, "bundle.json"), "w"), indent=1)
    lines = []
    for sym in W.SYMBOLS:
        for tf, n in TAIL.items():
            lines.append(f"# {sym} {tf} (last {n} closed bars; time_sast = bar OPEN)  o,h,l,c")
            for b in W.load_bars(sym, tf)[-n:]:
                lines.append(f"{b['t']:%m-%d %H:%M},{b['o']},{b['h']},{b['l']},{b['c']}")
    open(os.path.join(RUNNING, "candles.txt"), "w").write("\n".join(lines))


def claude_exe():
    return shutil.which("claude") or os.path.join(os.environ.get("APPDATA", ""), "npm", "claude.cmd")


def run_claude(now, reason, events):
    prep_context(now, reason, events)
    prompt = open(PROMPT, encoding="utf-8").read() + (
        f"\n\n## This run\nNow: {now.strftime(FMT)} SAST. Reason: {reason}. "
        f"Wake events bundled: {len(events)} (see events/running/bundle.json).\n")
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


def publish_plans():
    """Validate plans.json and copy it to the EA folder."""
    d = json.load(open(PLANS))
    assert isinstance(d.get("plans"), list), "plans.json needs a 'plans' list"
    for pl in d["plans"]:
        for k in ("id", "symbol", "direction", "zone", "entry", "sl", "tp1", "tp2", "lot", "expiry_sast", "reason"):
            assert k in pl, f"plan {pl.get('id')} missing {k}"
    shutil.copyfile(PLANS, os.path.join(DATA_DIR, "plans.json"))
    try:                                            # queue this version now, before a later run can overwrite it
        import archiver
        c = archiver.db()
        archiver.collect_plans(c)
        c.commit()
        c.close()
    except Exception:
        log.exception("plan snapshot failed (the archiver will retry)")
    return len(d["plans"])


def check(force=False):
    now = W.now_sast()
    st = jload(STATE, {})
    events = pending_events()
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
        rc, out, err, denials = run_claude(now, reason, events)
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
