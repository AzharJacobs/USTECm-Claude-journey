"""USTEC/US30 watcher. Flags events only (wake = needs Claude, info = context). No Claude calls, no trading.

Reads M5/M15 CSVs + heartbeat from the data folder in pipeline/config.json, checks
pipeline/data/watch_list.json, writes one small JSON per new event to events/pending/.
All times SAST (UTC+2).

  python watcher/watcher.py            loop: run just after each M5 close
  python watcher/watcher.py --once     one run, then exit
  python watcher/watcher.py --replay 2026-12-21   print what would have flagged (writes nothing)
"""
import argparse, csv, hashlib, json, logging, os, sys, time
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG = os.path.join(ROOT, "pipeline", "config.json")
DATA = json.load(open(CONFIG, encoding="utf-8"))["data_dir"]   # the ONE data-folder setting (portable MT5, no Common)
WATCH = os.path.join(ROOT, "pipeline", "data", "watch_list.json")
PENDING = os.path.join(ROOT, "events", "pending")   # wake events
INFO = os.path.join(ROOT, "events", "info")         # context only
SEEN = os.path.join(ROOT, "events", "seen.json")
STATE = os.path.join(ROOT, "events", "state.json")
LOG = os.path.join(ROOT, "logs", "watcher.log")

SYMBOLS = ["USTECm", "US30m"]
FMT = "%Y-%m-%d %H:%M:%S"
SWING_N = 2          # 15m fractal: N bars each side
MIN_BREAK = {"USTECm": 3.0, "US30m": 5.0}   # pts a 15m close must clear the swing by
SWING_AGE_H = {"15m": 24, "1h": 72}    # how long an unbroken swing still counts
BIG_MULT = 2.0       # 5m candle range > 2x avg of previous 20
BIG_LOOKBACK = 20
STALE_MIN = 10
RUN_DELAY_S = 15     # run this long after each M5 close

APPROACH_WAKE, APPROACH_INFO = 10, 25    # pts from zone edge
REJ_GAP_MIN = 30
NO_PLAN_PTS = 60
PLAN_START = (8, 30)                     # daily plan time; "no plan" check starts here
CLOCK = [((15, 45), "clock_1545_blackout_start"), ((16, 25), "clock_1625_protect"),
         ((16, 45), "clock_1645_blackout_end")]
WAKE = {"zone_entered", "approach_10", "rejection_in_zone", "zone_close_through", "zone_sweep_reclaim",
        "structure_break_up_15m", "structure_break_down_15m", "structure_break_up_1h",
        "structure_break_down_1h", "no_plan_within_60", "data_stale",
        "clock_1545_blackout_start", "clock_1625_protect", "clock_1645_blackout_end"}
# info: approach_25, swing_*_15m, swing_*_1h, big_5m_candle, index_divergence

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
        buy = z["dir"] == "Buy"
        top, bot, zid = z["top"], z["bottom"], z["id"]
        created, expiry = p(z["created_sast"]), p(z["expiry_sast"])
        entered = a25 = a10 = False
        prev_through = False
        last_rej = None   # rejection cap: one per zone per REJ_GAP_MIN
        for b in m5:
            ct = b["t"] + timedelta(minutes=5)
            if ct <= created or ct > expiry:
                continue
            hi, lo, c = b["h"], b["l"], b["c"]
            gap = (lo - top) if buy else (bot - hi)          # >0 = still outside the zone
            in_zone = lo <= top and hi >= bot
            tag = f"{z['dir']} {bot}-{top}"
            if not entered and gap > 0:
                if gap <= APPROACH_INFO and not a25:
                    a25 = True
                    out.append(ev(sym, "approach_25", c, ct, f"{zid} {tag}; {gap:.1f} pts away", f"approach_25|{zid}"))
                if gap <= APPROACH_WAKE and not a10:
                    a10 = True
                    out.append(ev(sym, "approach_10", c, ct, f"{zid} {tag}; {gap:.1f} pts away", f"approach_10|{zid}"))
            if in_zone and not entered:
                entered = True
                depth = min(top - lo, top - bot) if buy else min(hi - bot, top - bot)
                out.append(ev(sym, "zone_entered", c, ct, f"{zid} {tag}; depth {depth:.1f} pts; 5m bar {lo}-{hi}",
                              f"zone_entered|{zid}"))
            # close-through / sweep-reclaim / rejection (plan direction)
            through = (c < bot) if buy else (c > top)
            swept = (lo < bot and c >= bot) if buy else (hi > top and c <= top)
            rej = (bot <= lo <= top and c > top) if buy else (bot <= hi <= top and c < bot)
            if through and not prev_through:
                out.append(ev(sym, "zone_close_through", c, ct, f"{zid} {tag}; 5m closed through the far edge",
                              f"zone_close_through|{zid}|{b['t']}"))
            elif swept:
                out.append(ev(sym, "zone_sweep_reclaim", c, ct, f"{zid} {tag}; wick to {lo if buy else hi}, closed back in",
                              f"zone_sweep_reclaim|{zid}|{b['t']}"))
            elif rej and (last_rej is None or ct - last_rej >= timedelta(minutes=REJ_GAP_MIN)):
                last_rej = ct
                out.append(ev(sym, "rejection_in_zone", c, ct, f"{zid} {tag}; wick {lo if buy else hi}, closed {c} back out",
                              f"rejection_in_zone|{zid}|{b['t']}"))
            prev_through = through
    return out


def no_plan_events(sym, m5, zones, since=None):
    """Wake if no live plan for this symbol is within 60 pts of price. Max once per hour."""
    out, fired = [], set()
    for b in m5:
        ct = b["t"] + timedelta(minutes=5)
        # only new candles: plans dropped mid-hour must still raise this hour's wake
        if (since and ct <= since) or not market_open(b["t"]) or (ct.hour, ct.minute) < PLAN_START:
            continue
        c = b["c"]
        dists = []
        for z in zones:
            if z["symbol"] == sym and p(z["created_sast"]) <= ct < p(z["expiry_sast"]):
                dists.append(c - z["top"] if c > z["top"] else (z["bottom"] - c if c < z["bottom"] else 0))
        if (not dists or min(dists) > NO_PLAN_PTS) and (ct.date(), ct.hour) not in fired:
            fired.add((ct.date(), ct.hour))
            out.append(ev(sym, "no_plan_within_60", c, ct,
                          "no live plan within 60 pts" + (f" (nearest {min(dists):.0f})" if dists else " (none live)"),
                          f"noplan|{sym}|{ct:%Y%m%d%H}"))
    return out


def clock_events(m5):
    out = []
    d = m5[0]["t"].date()
    last = m5[-1]["t"] + timedelta(minutes=5)
    while d <= last.date():
        if d.weekday() < 5:
            for (h, m), name in CLOCK:
                t = datetime(d.year, d.month, d.day, h, m)
                if t <= last:
                    out.append(ev("ALL", name, 0, t, "time-based", f"{name}|{d}"))
        d += timedelta(days=1)
    return out


def swing_events(sym, bars, tf, tf_min):
    """Fractal swings (N bars each side) and closes beyond ANY unbroken recent swing by MIN_BREAK pts."""
    out = []
    n = SWING_N
    highs, lows = [], []  # unbroken swings: (price, swing_bar_time)
    for i in range(len(bars)):
        close_t = bars[i]["t"] + timedelta(minutes=tf_min)
        j = i - n
        if j >= n:
            w = bars[j - n:j + n + 1]
            if bars[j]["h"] == max(x["h"] for x in w) and sum(x["h"] == bars[j]["h"] for x in w) == 1:
                highs.append((bars[j]["h"], bars[j]["t"]))
                out.append(ev(sym, f"swing_high_{tf}", bars[j]["h"], close_t,
                              f"swing bar {bars[j]['t'].strftime('%H:%M')}", f"sh{tf}|{sym}|{bars[j]['t']}"))
            if bars[j]["l"] == min(x["l"] for x in w) and sum(x["l"] == bars[j]["l"] for x in w) == 1:
                lows.append((bars[j]["l"], bars[j]["t"]))
                out.append(ev(sym, f"swing_low_{tf}", bars[j]["l"], close_t,
                              f"swing bar {bars[j]['t'].strftime('%H:%M')}", f"sl{tf}|{sym}|{bars[j]['t']}"))
        c = bars[i]["c"]
        old = bars[i]["t"] - timedelta(hours=SWING_AGE_H[tf])
        highs = [x for x in highs if x[1] >= old]
        lows = [x for x in lows if x[1] >= old]
        up = [x for x in highs if c > x[0] + MIN_BREAK[sym]]
        if up:                                   # one event per candle: the furthest level cleared
            price, when = max(up)
            highs = [x for x in highs if x not in up]
            out.append(ev(sym, f"structure_break_up_{tf}", c, close_t,
                          f"{tf} close above swing high {price} ({when.strftime('%H:%M')})", f"bu{tf}|{sym}|{when}"))
        down = [x for x in lows if c < x[0] - MIN_BREAK[sym]]
        if down:
            price, when = min(down)
            lows = [x for x in lows if x not in down]
            out.append(ev(sym, f"structure_break_down_{tf}", c, close_t,
                          f"{tf} close below swing low {price} ({when.strftime('%H:%M')})", f"bd{tf}|{sym}|{when}"))
    return out


def divergence_events(evs):
    """Info: a 15m break on one index while the other's latest 15m break (<2h) went the opposite way."""
    brk = sorted((e for e in evs if e["event"].startswith("structure_break_") and e["event"].endswith("_15m")),
                 key=lambda e: e["time_sast"])
    out = []
    for e in brk:
        up = "_up_" in e["event"]
        other = [o for o in brk if o["symbol"] != e["symbol"] and o["time_sast"] <= e["time_sast"]
                 and p(e["time_sast"]) - p(o["time_sast"]) <= timedelta(hours=2)]
        if other and ("_up_" in other[-1]["event"]) != up:
            o = other[-1]
            out.append(ev(e["symbol"], "index_divergence", e["price"], p(e["time_sast"]),
                          f"{e['symbol']} broke {'up' if up else 'down'}; {o['symbol']} broke {'up' if not up else 'down'} at {o['time_sast'][11:16]}",
                          f"div|{e['symbol']}|{e['time_sast']}"))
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


def all_events(zones, until=None, since=None):
    evs = []
    for sym in SYMBOLS:
        m5, m15, h1 = (load_bars(sym, tf) for tf in ("M5", "M15", "H1"))
        if until:  # only bars closed by `until`
            m5 = [b for b in m5 if b["t"] + timedelta(minutes=5) <= until]
            m15 = [b for b in m15 if b["t"] + timedelta(minutes=15) <= until]
            h1 = [b for b in h1 if b["t"] + timedelta(minutes=60) <= until]
        evs += (zone_events(sym, m5, zones) + no_plan_events(sym, m5, zones, since) + big_candle_events(sym, m5)
                + swing_events(sym, m15, "15m", 15) + swing_events(sym, h1, "1h", 60))
        if sym == SYMBOLS[0]:
            evs += clock_events(m5)
    evs += divergence_events(evs)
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
        # window: events since last run (first run: last 5 min only, history stays silent)
        since = p(state["last_run"]) if "last_run" in state else now - timedelta(minutes=5)
        evs = all_events(zones, until=now, since=since)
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
        log.info("%s %s %s @ %s (%s)", e["priority"].upper(), e["symbol"], e["event"], e["price"], e["time_sast"])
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
