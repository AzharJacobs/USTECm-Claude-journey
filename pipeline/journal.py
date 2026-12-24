"""Pipeline journal: journal/pipeline/ (kept apart from the chat journal).

One row per plan (both legs). Claude reuses plan ids, so a row is one "life" of an id (ID = MMDD-HHMM-letter).
Sources: pipeline/data/plans.json, results.json, Supabase plans/results, M5 candles.
journal.md, missed.md, summary.md are rebuilt from store.json; reviews.md and lessons.md get one
end-of-day block at 22:00 SAST (a Claude run that only returns text; it gets no write tools).
Read-only for everything else: it never touches the EA, the watcher, the archiver or current_rules.md.

  python pipeline/journal.py              rebuild now
  python pipeline/journal.py --review 2026-12-21
"""
import argparse, json, logging, os, subprocess, sys, urllib.request
from datetime import datetime, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "watcher"))
sys.path.insert(0, os.path.join(ROOT, "pipeline"))
import watcher as W
import archiver as A

OUT = os.path.join(ROOT, "journal", "pipeline")
STORE = os.path.join(OUT, "store.json")
REVIEW_AT = (22, 0)
LIVES_FROM = "2026-12-23"                   # older days keep their one-row-per-id history
FMT = "%Y-%m-%d %H:%M"
log = logging.getLogger("journal")

COLS = ["Date", "Time", "Index", "ID", "Direction", "Zone", "Why", "Entry", "SL", "TP1", "TP2", "Risk",
        "Status", "Result R", "What happened", "EA result"]


# ---------- sources ----------
def jload(path, default):
    try:
        return json.load(open(path, encoding="utf-8-sig"))
    except Exception:
        return default


def t(s):                                   # "2026-12-22T08:01:00" / "2026-12-22 08:01" -> datetime (SAST)
    return datetime.strptime(s.replace("T", " ")[:16], FMT) if s else None


def supabase(query):
    url, key = A.load_env()
    req = urllib.request.Request(f"{url}/rest/v1/{query}", headers={"apikey": key, "Authorization": "Bearer " + key})
    return json.load(urllib.request.urlopen(req, timeout=30))


def merge_plan(store, pid, version, levels, status, when):
    p = store["plans"].setdefault(pid, {"version": -1})
    if when and (not p.get("created") or when < p["created"]) and status != "removed":
        p["created"] = when
    if status == "removed":
        if version >= p["version"]:
            p["removed"], p["version"] = when, version
            for k, v in levels.items():
                p.setdefault(k, v)
    elif version >= p["version"]:
        p.update({k: v for k, v in levels.items() if v is not None}, version=version)
        p.pop("removed", None)


# ---------- lives: one row per use of a plan id ----------
def same_levels(a, b):
    return all(a.get(k) == b.get(k) for k in ("direction", "entry", "sl"))


def new_life(life, levels):
    """A new plan under an old id: other direction, or back after removal with other levels."""
    return (life is None or life.get("direction") != levels["direction"]
            or bool(life.get("removed")) and not same_levels(life, levels))


def keep_life(store, pid, seen):
    """Merge a life into the stored ones (matched by start time, else by levels)."""
    lives = store["lives"].setdefault(pid, [])
    old = next((x for x in lives if x["created"] == seen["created"]), None) or \
        next((x for x in lives if same_levels(x, seen)), None)
    if old is None:
        lives.append(dict(seen))
    else:
        first = min(old["created"], seen["created"])
        old.update(seen, created=first)
        if "removed" not in seen:
            old.pop("removed", None)
    lives.sort(key=lambda x: x["created"])


def archived_lives(store, versions):
    """Rebuild the lives of each id from every archived version (Supabase plans, ordered by version)."""
    built = {}
    for pid, levels, status, when in versions:
        if pid[:10] < LIVES_FROM or not when:
            continue
        lives = built.setdefault(pid, [])
        life = lives[-1] if lives else None
        if status == "removed":
            if life:
                life["removed"] = when
            continue
        if new_life(life, levels):
            lives.append(dict(levels, created=when))
        else:
            life.update(levels)
            life.pop("removed", None)
    for pid, lives in built.items():
        for life in lives:
            keep_life(store, pid, life)


def split_events(lives, events):
    """Each event of one id to its life: by ticket first, else the latest life with the same SL."""
    out, tickets = [[] for _ in lives], {}
    for e in sorted(events, key=lambda e: (e["time_sast"], e["event_id"])):
        i = tickets.get(e.get("ticket")) if e.get("ticket") else None
        if i is None:
            born = [n for n, x in enumerate(lives) if t(x["created"]) <= t(e["time_sast"])] or [0]
            i = ([n for n in born if lives[n].get("sl") == e.get("sl")] or born)[-1]
            if e.get("ticket"):
                tickets[e["ticket"]] = i
        out[i].append(e)
    return out


def collect(store, now):
    try:
        versions = []
        for r in supabase("plans?select=*&order=plan_id,version"):
            z = [r["zone_low"], r["zone_high"]] if r.get("zone_low") is not None else None
            levels = dict(symbol=r["symbol"], direction=r["direction"], zone=z, entry=r["entry"], sl=r["sl"], tp1=r["tp1"],
                          tp2=r["tp2"], expiry=(r.get("expiry_sast") or "").replace("T", " ")[:16] or None, why=r.get("reason"))
            when = (r.get("created_sast") or "").replace("T", " ")[:16] or None
            merge_plan(store, r["plan_id"], r["version"], levels, r["status"], when)
            versions.append((r["plan_id"], levels, r["status"], when))
        archived_lives(store, versions)
        for r in supabase("results?select=*&order=time_sast"):
            r["status"] = r.get("event") or r.get("status")
            for k in ("time_sast", "open_sast", "close_sast"):
                if r.get(k):
                    r[k] = r[k].replace("T", " ")[:19]
            store["events"].setdefault(r["event_id"], {k: v for k, v in r.items() if k != "id"})
    except Exception as ex:
        log.warning("Supabase not read (%s); using local files", type(ex).__name__)
    for r in jload(os.path.join(W.DATA, "results.json"), {}).get("results", []):
        store["events"][r["event_id"]] = r
    local = jload(A.PLANS, None)
    if local is None:
        return
    stamp = local.get("updated_sast") or now.strftime(FMT)
    live = set()
    for x in local.get("plans", []):
        live.add(x["id"])
        p = store["plans"].setdefault(x["id"], {"created": stamp, "version": 0})
        p.pop("removed", None)
        p.update(symbol=x["symbol"], direction=x["direction"], zone=x.get("zone"), entry=x["entry"], sl=x["sl"],
                 tp1=x["tp1"], tp2=x["tp2"], expiry=x.get("expiry_sast"), why=x.get("reason"))
        if x["id"][:10] >= LIVES_FROM:
            lives = store["lives"].get(x["id"], [])
            life = lives[-1] if lives else None
            levels = {k: p[k] for k in ("symbol", "direction", "zone", "entry", "sl", "tp1", "tp2", "expiry", "why")}
            if new_life(life, levels):
                keep_life(store, x["id"], dict(levels, created=stamp))
            else:
                life.update(levels)
                life.pop("removed", None)
    for pid, p in store["plans"].items():
        if pid not in live and not p.get("removed"):
            p["removed"] = stamp
    for pid, lives in store["lives"].items():
        for i, life in enumerate(lives):
            if not life.get("removed"):
                if i + 1 < len(lives):
                    life["removed"] = lives[i + 1]["created"]
                elif pid not in live:
                    life["removed"] = stamp


# ---------- invalidation: SL traded before the entry filled ----------
def ceil5(d):
    return d + timedelta(minutes=(-d.minute) % 5)


def invalidate(store, bars, now):
    """Drop such plans from plans.json (the EA then cancels their pending orders). Holds the Claude lock."""
    import trigger
    if not trigger.acquire_lock():                     # a Claude run is writing plans.json: next refresh
        return []
    try:
        d = jload(A.PLANS, None)
        if d is None:
            return []
        filled = {e["plan_id"] for e in store["events"].values() if e.get("status") == "filled"}
        keep, dropped = [], []
        for x in d["plans"]:
            pid, buy = x["id"], x["direction"] == "Buy"
            p = store["plans"].get(pid)
            if p is None or pid in filled:
                keep.append(x); continue
            key = [x["direction"], x["entry"], x["sl"]]
            if p.get("levels") != key:                 # new levels: judge only candles from now on
                p["since"] = d.get("updated_sast") if p.get("levels") else p.get("created")
                p["levels"] = key
                p.pop("invalid", None)
                p.pop("closed_through", None)
            if any(e["plan_id"] == pid and e.get("status") == "skipped" and "(L3)" in (e.get("notes") or "")
                   and e.get("sl") == x["sl"] and e.get("entry_price") == x["entry"] for e in store["events"].values()):
                p["closed_through"] = True                  # the EA cancelled it: a 5m closed through the zone
            if not p.get("invalid"):
                end = t(x["expiry_sast"])
                since = t(p.get("since")) or now
                hit = next((b for b in bars.get(x["symbol"], [])
                            if ceil5(since) <= b["t"] < end and (b["l"] <= x["sl"] if buy else b["h"] >= x["sl"])), None)
                if hit:
                    p["invalid"] = hit["t"].strftime(FMT)
                    p["invalid_price"] = hit["l" if buy else "h"]
            (dropped if p.get("invalid") or p.get("closed_through") else keep).append(x)
        # already taken out of plans.json today, but its SL traded while it was still in: label it too
        live = {x["id"] for x in d["plans"]}
        for pid, p in store["plans"].items():
            if pid in live or pid in filled or p.get("invalid") or pid[:10] != now.strftime("%Y-%m-%d") or p.get("sl") is None:
                continue
            buy, end = p["direction"] == "Buy", min(x for x in (t(p.get("expiry")), t(p.get("removed")), now) if x)
            since = t(p.get("created")) or now
            hit = next((b for b in bars.get(p["symbol"], [])
                        if ceil5(since) <= b["t"] < end and (b["l"] <= p["sl"] if buy else b["h"] >= p["sl"])), None)
            if hit:
                p["invalid"], p["invalid_price"] = hit["t"].strftime(FMT), hit["l" if buy else "h"]
        if not dropped:
            return []
        stamp = now.strftime(FMT)
        ids = {x["id"] for x in dropped}
        for path, data in ((A.PLANS, d), (W.WATCH, jload(W.WATCH, None))):
            if data is None:
                continue
            k = "plans" if path == A.PLANS else next(n for n, v in data.items() if isinstance(v, list))
            data[k] = [z for z in data[k] if z["id"] not in ids]
            data["updated_sast"] = stamp
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=1)
        trigger.publish_plans()                        # copy to the EA folder + archive the version
        for x in dropped:
            p = store["plans"][x["id"]]
            p["removed"] = stamp
            log.info("removed %s: %s", x["id"], f"SL traded at {p['invalid']}" if p.get("invalid") else "5m closed through zone (L3)")
        return sorted(ids)
    finally:
        try: os.remove(trigger.LOCK)
        except OSError: pass


# ---------- one plan -> one row ----------
def num(v):
    return "-" if v is None else f"{v:g}"


def bars_between(bars, start, end):
    s = start.replace(minute=start.minute - start.minute % 5)
    return [b for b in bars if s <= b["t"] < end]


def hm(d, ref):
    return d.strftime("%H:%M") if d.date() == ref.date() else d.strftime("%d %b %H:%M")


def build_row(pid, p, events, bars, now, rule=None):
    day = datetime.strptime(pid[:10], "%Y-%m-%d")
    buy = p["direction"] == "Buy"
    sign = 1 if buy else -1
    ev = sorted((e for e in events if e["plan_id"] == pid), key=lambda e: (e["time_sast"], e["event_id"]))
    legs = {}                                             # ticket -> leg number
    for e in ev:
        note = e.get("notes") or ""
        for n in (1, 2):
            if f"leg {n}" in note:
                legs[e["ticket"]] = n
    placed = {legs.get(e["ticket"]): e for e in ev if e["status"] == "placed"}
    fills = [e for e in ev if e["status"] == "filled"]
    closes = {legs.get(e["ticket"], i + 1): e for i, e in enumerate(x for x in ev if x["status"] == "closed")}
    entry, sl, tp1, tp2 = p["entry"], p["sl"], p["tp1"], p["tp2"]
    if fills:                                             # what was really traded
        entry = round(sum(e["entry_price"] for e in fills) / len(fills), 2)     # actual fill price
        by_leg = {legs.get(e["ticket"]): e for e in fills}
        sl = by_leg[1]["sl"] if 1 in by_leg else sl
        tp1 = by_leg[1]["tp"] if 1 in by_leg else tp1
        tp2 = by_leg[2]["tp"] if 2 in by_leg else tp2
    risk = abs(entry - sl)
    expiry = t(p.get("expiry")) or day.replace(hour=23)
    removed = t(p.get("removed"))
    start = t(p.get("created")) or (t(ev[0]["time_sast"]) if ev else day)
    end = min(expiry, removed) if removed else expiry
    done = bool(fills) and len(closes) >= len(fills)
    r = None
    closest = short = after = None
    why_missed = ""

    ea = []
    for e in ev:
        when, note = hm(t(e["time_sast"]), day), e.get("notes") or ""
        if e["status"] == "filled" and "leg 1" in note:
            ea.append(f"filled {when}")
        elif e["status"] == "modified" and "leg 1" in note:
            ea.append(f"{when} SL to entry" + (" (L28)" if "L28" in note else ""))
        elif e["status"] == "closed":
            ea.append(f"{when} leg {legs.get(e['ticket'], '?')} {note.split(' (')[0]} {e['result_r']:+.2f}R")
        elif e["status"] == "skipped":
            ea.append(f"{when} skipped: {note.split(' (')[0]}")
        elif e["status"] == "cancelled" and (legs.get(e["ticket"]) == 1) and not fills:
            ea.append(f"{when} cancelled: {note}")
    if not fills and placed:
        ea.insert(0, f"orders placed {hm(t(min(e['time_sast'] for e in placed.values())), day)}")
    ea = "; ".join(ea) or "no orders"

    if fills:
        opened = t(fills[0]["open_sast"] or fills[0]["time_sast"])
        closed = max((t(e["close_sast"] or e["time_sast"]) for e in closes.values()), default=None) if done else None
        held = bars_between(bars, opened, (closed or now) + timedelta(minutes=1))
        if done:
            r1 = closes.get(1, {}).get("result_r") or 0.0
            r2 = closes.get(2, {}).get("result_r") or 0.0
            r = round(0.5 * r1 + 0.5 * r2, 2)
            status = "Lost" if r < 0 else "Won"
        else:
            status = "Open"
        story = f"Filled {hm(opened, day)} at {num(entry)}."
        if held:
            best = max(held, key=lambda b: sign * b["h" if buy else "l"])
            worst = min(held, key=lambda b: sign * b["l" if buy else "h"])
            bp, wp = best["h" if buy else "l"], worst["l" if buy else "h"]
            story += (f" Best {num(bp)} at {hm(best['t'], day)} ({sign * (bp - entry) / risk:+.1f}R),"
                      f" worst {num(wp)} at {hm(worst['t'], day)}.")
        if done:
            story += f" Out by {hm(closed, day)}."
            later = bars_between(bars, closed + timedelta(minutes=5), day.replace(hour=23, minute=59))
            if later:
                x = max(later, key=lambda b: sign * b["h" if buy else "l"])
                xp = x["h" if buy else "l"]
                if sign * (xp - entry) / risk >= 1:
                    story += f" Later ran to {num(xp)} ({sign * (xp - entry) / risk:+.1f}R from entry)."
    else:
        if p.get("invalid"):
            status = "Invalidated"
        elif p.get("closed_through"):
            status = "Cancelled"
        elif now < end and not removed:
            status = "Planned"
        elif removed and removed < expiry:
            status = "Cancelled"
        else:
            status = "Not triggered"
        window = bars_between(bars, start + timedelta(minutes=(-start.minute) % 5), min(end, now))   # no pre-plan candle
        story = "No candles for this window."
        if window:
            near = min(window, key=lambda b: sign * b["l" if buy else "h"])
            closest = near["l" if buy else "h"]
            short = round(sign * (closest - entry), 1)          # > 0: never reached
            rest = [b for b in bars_between(bars, near["t"], day.replace(hour=23, minute=59)) if b["t"] > near["t"]]
            if rest:
                x = max(rest, key=lambda b: sign * b["h" if buy else "l"])
                after = x["h" if buy else "l"]
            verb = "Dipped" if buy else "Bounced"
            if short > 0:
                story = f"{verb} to {num(closest)} at {hm(near['t'], day)}, {num(short)} pts short of {num(entry)}."
                why_missed = "price never reached entry"
            else:
                first = next(b for b in window if sign * (b["l" if buy else "h"] - entry) <= 0)
                story = (f"Traded through {num(entry)} at {hm(first['t'], day)}, "
                         f"{'low' if buy else 'high'} {num(closest)} at {hm(near['t'], day)}, but nothing filled.")
                why_missed = "zone traded but no 5m rejection entry"
                if sign * (closest - sl) <= 0:
                    story += f" That was past the SL {num(sl)}."
            if after is not None and sign * (after - entry) >= risk:
                story += f" Then ran to {num(after)} ({sign * (after - entry) / risk:+.1f}R from entry)."
        skips = list(dict.fromkeys(e["notes"].split(" (")[0] for e in ev if e["status"] == "skipped"))
        cancels = sorted({e["notes"] for e in ev if e["status"] == "cancelled"})
        if p.get("invalid"):
            why_missed = f"SL {num(sl)} traded at {hm(t(p['invalid']), day)} before the entry filled"
            story = f"Invalidated: price hit {num(p['invalid_price'])} at {hm(t(p['invalid']), day)}, past the SL {num(sl)}, with no fill."
        extra = skips + cancels + (["removed from plans before expiry"] if status == "Cancelled" and not cancels else [])
        if rule:
            extra.append("hard rule: " + rule)
        if not ev:
            extra.append("no entry: rejection never closed")
        why_missed = "; ".join(x for x in [why_missed] + extra if x)

    zone = f"{num(p['zone'][0])}-{num(p['zone'][1])}" if p.get("zone") else "-"
    row = [day.strftime("%d %b").lstrip("0"), start.strftime("%H:%M"), pid[11:].split("-")[0].rstrip("m"),
           f"{start:%m%d-%H%M}-{pid.split('-')[-1]}",
           p["direction"], zone, p.get("why") or "-", num(entry), num(sl), num(tp1), num(tp2), num(round(risk, 1)),
           status, "" if r is None else f"{r:+.2f}", story, ea]
    move = None if after is None or closest is None else round(sign * (after - closest), 1)
    return dict(day=pid[:10], row=row, r=r, closest=closest, short=short, move=move, why=why_missed,
                final=status not in ("Planned", "Open") and now.date() > day.date())


# ---------- files ----------
def md(cells):
    return "| " + " | ".join(str(c).replace("|", "/").replace("\n", " ") for c in cells) + " |"


def table(head, rows):
    return "\n".join([md(head), "|" + "---|" * len(head)] + [md(r) for r in rows])


def write(name, text):
    path = os.path.join(OUT, name)
    old = open(path, encoding="utf-8").read() if os.path.exists(path) else None
    if old != text:
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)


def stats(rows):
    closed = [x for x in rows if x["r"] is not None]
    n, w, l = len(closed), sum(x["r"] > 0 for x in closed), sum(x["r"] < 0 for x in closed)
    total = sum(x["r"] for x in closed)
    return [n, w, l, f"{100 * w / n:.0f}%" if n else "-", f"{total:+.2f}", f"{total / n:+.2f}" if n else "-",
            len(rows), sum(x["row"][12] == "Not triggered" for x in rows)]


def render(rows):
    write("journal.md", "# Pipeline journal (EA demo trades, Exness)\n\nAll times SAST. One row per plan (both legs).\n"
          "R = 0.5 x leg 1 R + 0.5 x leg 2 R; loss = -1R; unfilled by expiry = Not triggered.\n"
          "Built by `pipeline/journal.py`: do not edit by hand.\n\n" + table(COLS, [x["row"] for x in rows]) + "\n")
    missed = [[x["row"][0], x["row"][1], x["row"][2], x["row"][3], x["row"][4], x["row"][7],
               "-" if x["closest"] is None else num(x["closest"]),
               "-" if x["short"] is None else ("touched" if x["short"] <= 0 else num(x["short"])),
               "-" if x["move"] is None else num(x["move"]), x["why"]]
              for x in rows if x["row"][12] in ("Not triggered", "Cancelled", "Invalidated")]
    write("missed.md", "# Missed: plans that never filled\n\n"
          "Closest = nearest price while the plan was live. Move after = points it then went the plan's way (same day).\n\n"
          + table(["Date", "Time", "Index", "ID", "Direction", "Entry", "Closest", "Short by", "Move after", "Why"], missed) + "\n")
    head = ["Trades", "Won", "Lost", "Win %", "Total R", "R/trade", "Plans", "Not triggered"]
    days, idx = sorted({x["day"] for x in rows}), ["USTEC", "US30"]
    body = f"# Pipeline summary\n\nUpdated {W.now_sast().strftime(FMT)} SAST.\n\nTrades = filled and closed plans. A 0R trade counts as a trade, not a win or loss.\n\n## By day\n\n"
    body += table(["Day"] + head, [[d] + stats([x for x in rows if x["day"] == d]) for d in days] + [["Total"] + stats(rows)])
    body += "\n\n## By index\n\n" + table(["Index"] + head, [[i] + stats([x for x in rows if x["row"][2] == i]) for i in idx])
    body += "\n\n## By day and index\n\n" + table(["Day", "Index"] + head, [
        [d, i] + stats([x for x in rows if x["day"] == d and x["row"][2] == i]) for d in days for i in idx])
    write("summary.md", body + "\n")


def update():
    os.makedirs(OUT, exist_ok=True)
    now = W.now_sast()
    store = jload(STORE, {"plans": {}, "events": {}, "rows": {}, "reviewed": {}})
    store.setdefault("lives", {})
    collect(store, now)
    bars = {s: W.load_bars(s, "M5") for s in W.SYMBOLS}
    invalidate(store, bars, now)
    drops = jload(os.path.join(ROOT, "events", "rule_drops.json"), {})
    for key, x in list(store["rows"].items()):
        if key[:10] >= LIVES_FROM and "@" not in key:       # row from before lives: rebuilt below
            del store["rows"][key]
        elif len(x["row"][3]) <= 2:                         # older rows: letter -> ID
            x["row"][3] = f"{x['day'][5:7]}{x['day'][8:10]}-{x['row'][1].replace(':', '')}-{x['row'][3]}"
    for pid, p in store["plans"].items():
        old = store["rows"].get(pid)
        b = bars.get(p.get("symbol"))
        if pid[:10] >= LIVES_FROM or (old and old.get("final")):   # frozen: the candle CSVs only keep ~2 days
            continue
        if b and p.get("entry") is not None:
            store["rows"][pid] = build_row(pid, p, store["events"].values(), b, now, drops.get(pid))
    for pid, lives in store["lives"].items():
        state = store["plans"].get(pid, {})
        events = [e for e in store["events"].values() if e["plan_id"] == pid]
        for i, (life, mine) in enumerate(zip(lives, split_events(lives, events))):
            last = i + 1 == len(lives)
            if state.get("levels") == [life.get("direction"), life.get("entry"), life.get("sl")]:
                for k in ("invalid", "invalid_price", "closed_through"):
                    if state.get(k):
                        life[k] = state[k]
            if any(e["status"] == "skipped" and "(L3)" in (e.get("notes") or "") for e in mine):
                life["closed_through"] = True
            if last and drops.get(pid):
                life["rule"] = drops[pid]
            key = f"{pid}@{life['created']}"
            old = store["rows"].get(key)
            b = bars.get(life.get("symbol"))
            if old and old.get("final"):
                continue
            if b and life.get("entry") is not None:
                store["rows"][key] = build_row(pid, life, mine, b, now, life.get("rule"))
    rows = sorted(store["rows"].values(), key=lambda x: (x["day"], x["row"][1], x["row"][2], x["row"][3]))
    render(rows)
    write("store.json", json.dumps(store, indent=1))
    return store


# ---------- end-of-day review ----------
def review(day):
    store = update()
    rows = [x for x in store["rows"].values() if x["day"] == day]
    if not rows:
        return False
    prompt = (
        "End-of-day self-review of the automated DEMO pipeline for " + day + ". Times SAST. Simple words, short.\n"
        "Use only the data below. Do not use any tool and do not write files; just reply with text.\n"
        "Reply in exactly this form:\n=== REVIEW ===\n"
        "**Wins:** ...\n**Losses:** ... (why, with levels and times)\n**Misses:** ... (why)\n**Change:** ...\n"
        "=== LESSONS ===\n0-3 bullet lines of PROPOSED new rules, 'When I see X, do Y (from: plan)'. "
        "Only ones not already in the current rules; write 'none' if nothing new.\n\n## Current rules\n"
        + open(os.path.join(ROOT, "current_rules.md"), encoding="utf-8").read()
        + "\n## Today's plans\n" + table(COLS, [x["row"] for x in rows]))
    import trigger
    r = subprocess.run([trigger.claude_exe(), "-p", "--model", "sonnet", "--permission-mode", "dontAsk",
                        "--strict-mcp-config", "--disable-slash-commands", "--no-session-persistence",
                        "--disallowedTools", "Bash", "Edit", "Write", "NotebookEdit", "Read", "Glob", "Grep",
                        "WebFetch", "WebSearch", "Task"],
                       input=prompt, cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                       timeout=600, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    out = (r.stdout or "").strip()
    if r.returncode or "=== REVIEW ===" not in out or "=== LESSONS ===" not in out:
        log.error("review %s failed (exit %s): %s", day, r.returncode, (r.stderr or out)[:300])
        return False
    rev, les = out.split("=== REVIEW ===", 1)[1].split("=== LESSONS ===", 1)
    stamp = W.now_sast().strftime(FMT)
    for name, head, text in (("reviews.md", "# Pipeline reviews\n", rev),
                             ("lessons.md", "# Proposed lessons (not active; current_rules.md is never edited here)\n", les)):
        path = os.path.join(OUT, name)
        new = not os.path.exists(path)
        with open(path, "a", encoding="utf-8") as f:
            f.write((head if new else "") + f"\n## {day} (written {stamp} SAST)\n\n{text.strip()}\n")
    store["reviewed"][day] = stamp
    write("store.json", json.dumps(store, indent=1))
    return True


def tick():
    """Called by the trigger loop: rebuild, and run the 22:00 review once per weekday."""
    store = update()
    now = W.now_sast()
    day = now.strftime("%Y-%m-%d")
    tries = store.setdefault("tries", {})
    if (now.weekday() < 5 and (now.hour, now.minute) >= REVIEW_AT
            and day not in store["reviewed"] and tries.get(day, 0) < 3):
        tries[day] = tries.get(day, 0) + 1
        write("store.json", json.dumps(store, indent=1))
        review(day)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--review", metavar="YYYY-MM-DD")
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    if a.review:
        print("review written" if review(a.review) else "review failed")
    else:
        update()
