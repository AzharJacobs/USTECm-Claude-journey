"""USTEC/US30 watcher. Flags events only. No Claude calls, no trading.

Reads M5/M15 CSVs + heartbeat from MT5 Common\\Files\\USTEC_Pipeline, checks
watch_list.json, writes one small JSON per new event to events/pending/.
All times SAST (UTC+2).

  python watcher/watcher.py            loop: run just after each M5 close
  python watcher/watcher.py --once     one run, then exit
  python watcher/watcher.py --replay 2026-12-21   print what would have flagged (writes nothing)
"""
import argparse, csv, hashlib, json, logging, os, sys, time
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.environ.get("USTEC_DATA") or os.path.join(
    os.environ.get("APPDATA", ""), "MetaQuotes", "Terminal", "Common", "Files", "USTEC_Pipeline")
WATCH = os.path.join(ROOT, "watch_list.json")
PENDING = os.path.join(ROOT, "events", "pending")   # wake events
INFO = os.path.join(ROOT, "events", "info")         # context only
SEEN = os.path.join(ROOT, "events", "seen.json")
STATE = os.path.join(ROOT, "events", "state.json")
LOG = os.path.join(ROOT, "logs", "watcher.log")

SYMBOLS = ["USTECm", "US30m"]
FMT = "%Y-%m-%d %H:%M:%S"
SWING_N = 2          # 15m fractal: N bars each side
MIN_BREAK = {"USTECm": 3.0, "US30m": 5.0}   # pts a 15m close must clear the swing by
BIG_MULT = 2.0       # 5m candle range > 2x avg of previous 20
BIG_LOOKBACK = 20
STALE_MIN = 10
RUN_DELAY_S = 15     # run this long after each M5 close

WAKE = {"zone_entered", "structure_break_up_15m", "structure_break_down_15m", "data_stale"}

log = logging.getLogger("watcher")


def priority(kind):
    return "wake" if kind in WAKE else "info"


def market_open(t):
    """USTECm/US30m hours read from the H1/M15 CSV gaps (SAST): Mon-Fri 01:00-24:00,
    closed 00:00-01:00 daily and Fri 24:00 -> Mon 01:00. (Early closes on US holidays
    are not predictable from the data; a stale flag on those days is a true 'no data'.)"""
    return t.weekday() < 5 and t.hour >= 1


def now_sast():
    return (datetime.now(timezone.utc) + timedelta(hours=2)).replace(tzinfo=None, microsecond=0)


def p(s):
    return datetime.strptime(s[:19], FMT) if len(s) > 16 else datetime.strptime(s, "%Y-%m-%d %H:%M")


def load_bars(sym, tf):
    """Rows: dict(t=open SAST, o,h,l,c). Closed bars only (open + tf <= now handled by caller)."""
    path = os.path.join(DATA, f"{sym}_{tf}.csv")
    out = []
    with open(path, newline="") as f:
        for r in csv.DictReader(f):
            out.append(dict(t=p(r["time_sast"]), o=float(r["open"]), h=float(r["high"]),
                            l=float(r["low"]), c=float(r["close"])))
    return out


def ev(sym, kind, price, t, detail, key):
    return dict(symbol=sym, event=kind, priority=priority(kind), price=round(price, 2), time_sast=t.strftime(FMT),
                detail=detail, key=key)


def zone_events(sym, m5, zones):
    out = []
    for z in zones:
        if z["symbol"] != sym:
            continue
        created, expiry = p(z["created_sast"]), p(z["expiry_sast"])
        for b in m5:
            close_t = b["t"] + timedelta(minutes=5)
            if close_t <= created or close_t > expiry:
                continue
            if b["l"] <= z["top"] and b["h"] >= z["bottom"]:
                out.append(ev(sym, "zone_entered", b["c"], close_t,
                              f"{z['id']} {z['dir']} {z['bottom']}-{z['top']}; 5m bar {b['l']}-{b['h']}",
                              f"zone|{z['id']}"))
                break  # first touch only
    return out


def swing_events(sym, m15):
    out = []
    n = SWING_N
    last_sh = last_sl = None  # (price, swing_bar_time)
    broken = set()
    for i in range(len(m15)):
        close_t = m15[i]["t"] + timedelta(minutes=15)
        j = i - n
        if j >= n:
            w = m15[j - n:j + n + 1]
            if m15[j]["h"] == max(x["h"] for x in w) and sum(x["h"] == m15[j]["h"] for x in w) == 1:
                last_sh = (m15[j]["h"], m15[j]["t"])
                out.append(ev(sym, "swing_high_15m", last_sh[0], close_t,
                              f"swing bar {m15[j]['t'].strftime('%H:%M')}", f"sh|{sym}|{m15[j]['t']}"))
            if m15[j]["l"] == min(x["l"] for x in w) and sum(x["l"] == m15[j]["l"] for x in w) == 1:
                last_sl = (m15[j]["l"], m15[j]["t"])
                out.append(ev(sym, "swing_low_15m", last_sl[0], close_t,
                              f"swing bar {m15[j]['t'].strftime('%H:%M')}", f"sl|{sym}|{m15[j]['t']}"))
        c = m15[i]["c"]
        if last_sh and c > last_sh[0] + MIN_BREAK[sym] and last_sh[1] not in broken:
            broken.add(last_sh[1])
            out.append(ev(sym, "structure_break_up_15m", c, close_t,
                          f"15m close above swing high {last_sh[0]} ({last_sh[1].strftime('%H:%M')})",
                          f"bu|{sym}|{last_sh[1]}"))
        if last_sl and c < last_sl[0] - MIN_BREAK[sym] and last_sl[1] not in broken:
            broken.add(last_sl[1])
            out.append(ev(sym, "structure_break_down_15m", c, close_t,
                          f"15m close below swing low {last_sl[0]} ({last_sl[1].strftime('%H:%M')})",
                          f"bd|{sym}|{last_sl[1]}"))
    return out


def big_candle_events(sym, m5):
    out = []
    rng = [b["h"] - b["l"] for b in m5]
    for i in range(BIG_LOOKBACK, len(m5)):
        avg = sum(rng[i - BIG_LOOKBACK:i]) / BIG_LOOKBACK
        if avg > 0 and rng[i] > BIG_MULT * avg:
            t = m5[i]["t"]
            out.append(ev(sym, "big_5m_candle", m5[i]["c"], t + timedelta(minutes=5),
                          f"range {rng[i]:.1f} vs avg20 {avg:.1f} ({rng[i]/avg:.1f}x)", f"big|{sym}|{t}"))
    return out


def stale_event(now):
    # only when the market has been open for the whole stale window
    if not (market_open(now) and market_open(now - timedelta(minutes=STALE_MIN + 1))):
        return None
    hb = os.path.join(DATA, "heartbeat.txt")
    try:
        txt = open(hb).read().strip().replace("SAST", "").strip()
        last = p(txt)
    except Exception as e:
        return ev("ALL", "data_stale", 0, now, f"heartbeat unreadable: {e}", f"stale|missing|{now:%Y-%m-%d %H}")
    age = (now - last).total_seconds() / 60
    if age > STALE_MIN:
        return ev("ALL", "data_stale", 0, now, f"heartbeat {last.strftime(FMT)} is {age:.0f} min old",
                  f"stale|{last}")
    return None


def all_events(zones, until=None):
    evs = []
    for sym in SYMBOLS:
        m5, m15 = load_bars(sym, "M5"), load_bars(sym, "M15")
        if until:  # only bars closed by `until`
            m5 = [b for b in m5 if b["t"] + timedelta(minutes=5) <= until]
            m15 = [b for b in m15 if b["t"] + timedelta(minutes=15) <= until]
        evs += zone_events(sym, m5, zones) + swing_events(sym, m15) + big_candle_events(sym, m5)
    return sorted(evs, key=lambda e: e["time_sast"])


def jload(path, default):
    try:
        return json.load(open(path))
    except Exception:
        return default


def run_once():
    now = now_sast()
    zones = jload(WATCH, {}).get("zones", [])
    seen = set(jload(SEEN, []))
    state = jload(STATE, {})
    cand = []
    try:
        evs = all_events(zones, until=now)
        # window: events since last run (first run: last 5 min only, history stays silent)
        since = p(state["last_run"]) if "last_run" in state else now - timedelta(minutes=5)
        cand = [e for e in evs if p(e["time_sast"]) > since]
    except Exception as e:
        log.error("read failed: %s", e)
    st = stale_event(now)
    if st:
        cand.append(st)
    new = []
    for e in cand:
        # zone events never expire from dedupe; others only count if inside the window
        if e["key"] in seen:
            continue
        seen.add(e["key"])
        new.append(e)
        name = hashlib.md5(e["key"].encode()).hexdigest()[:8]
        fn = f"{p(e['time_sast']):%Y%m%d_%H%M%S}_{e['symbol']}_{e['event']}_{name}.json"
        out = {k: v for k, v in e.items() if k != "key"}
        json.dump(out, open(os.path.join(PENDING if e["priority"] == "wake" else INFO, fn), "w"), indent=1)
        log.info("%s %s %s %s @ %s (%s)", e["priority"].upper(), e["symbol"], e["event"], e["price"], e["time_sast"])
    json.dump(sorted(seen), open(SEEN, "w"))
    state["last_run"] = now.strftime(FMT)
    json.dump(state, open(STATE, "w"))
    log.info("run %s: %d candidates, %d new flagged", now.strftime(FMT), len(cand), len(new))


def replay(day, wake_only=False):
    zones = jload(WATCH, {}).get("zones", [])
    d0 = datetime.strptime(day, "%Y-%m-%d")
    evs = [e for e in all_events(zones) if d0 <= p(e["time_sast"]) < d0 + timedelta(days=1)]
    if wake_only:
        evs = [e for e in evs if e["priority"] == "wake"]
    for e in evs:
        print(f"{e['time_sast'][11:16]}  {e['symbol']:7} {e['event']:26} {e['price']:>10}  {e['detail']}")
    from collections import Counter
    print("\n", dict(Counter(e["event"] for e in evs)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--replay", metavar="YYYY-MM-DD")
    ap.add_argument("--wake-only", action="store_true")
    a = ap.parse_args()
    if a.replay:
        return replay(a.replay, a.wake_only)
    os.makedirs(PENDING, exist_ok=True)
    os.makedirs(INFO, exist_ok=True)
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
        n = now_sast()
        nxt = n.replace(second=0) + timedelta(minutes=5 - n.minute % 5, seconds=RUN_DELAY_S)
        time.sleep(max(1, (nxt - n).total_seconds()))


if __name__ == "__main__":
    main()
