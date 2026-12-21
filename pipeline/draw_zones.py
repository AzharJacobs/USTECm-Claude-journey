"""TEST: redraw buy zones from Exness candles as of a plan time (no OANDA offset).

Logic (same as the chart-read rules): nearest recent swing low below price (15m or 1H
fractal, N=2, last 36h, confirmed by the plan time). Zone sits on the swing: top = swing + 5,
bottom = top - width, width = clamp(0.5 x avg 15m range of last 20 bars, 20, 40).
Zone top must be at least 3 pts under price. Setup B = next swing >= 25 pts below A's swing.

  python pipeline/draw_zones.py 2026-12-21        writes pipeline/data/watch_list.json
"""
import json, os, sys
from datetime import datetime, timedelta
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "watcher"))
import watcher as w

OUT = os.path.join(w.ROOT, "pipeline", "data", "watch_list.json")
N = 2


def swing_lows(bars, tf_min, asof, since):
    bars = [b for b in bars if b["t"] + timedelta(minutes=tf_min) <= asof]
    out = []
    for j in range(N, len(bars) - N):
        win = bars[j - N:j + N + 1]
        if bars[j]["l"] == min(x["l"] for x in win) and bars[j]["t"] >= since:
            out.append((bars[j]["t"], bars[j]["l"]))
    return out


def draw(sym, asof, setups):
    m5, m15, h1 = (w.load_bars(sym, tf) for tf in ("M5", "M15", "H1"))
    px = [b for b in m5 if b["t"] + timedelta(minutes=5) <= asof][-1]["c"]
    rng = [b["h"] - b["l"] for b in m15 if b["t"] + timedelta(minutes=15) <= asof][-20:]
    width = round(min(40, max(20, 0.5 * sum(rng) / len(rng))))
    since = asof - timedelta(hours=36)
    sw = swing_lows(m15, 15, asof, since) + swing_lows(h1, 60, asof, since)
    sw = sorted({l: t for t, l in sw}.items(), reverse=True)          # (low, time), highest first
    sw = [(l, t) for l, t in sw if l + 5 <= px - 3]
    picks = []
    for l, t in sw:
        if not picks or l <= picks[-1][0] - 25:
            picks.append((l, t))
    zones = []
    for setup, (l, t) in zip(setups, picks):
        top = round(l + 5)
        zones.append(dict(sym=sym, setup=setup, bottom=top - width, top=top, swing=l,
                          swing_time=t.strftime("%H:%M"), px=px))
    return zones


def main(day):
    d = datetime.strptime(day, "%Y-%m-%d")
    plans = [(d.replace(hour=8, minute=30), ["A", "B"]), (d.replace(hour=10, minute=50), ["C"])]
    names = {"USTECm": "USTEC", "US30m": "US30"}
    out = []
    for asof, setups in plans:
        for sym in w.SYMBOLS:
            for z in draw(sym, asof, setups):
                out.append(dict(id=f"{day}-{names[sym]}-{z['setup']}", symbol=sym, setup=z["setup"], dir="Buy",
                                bottom=z["bottom"], top=z["top"],
                                created_sast=asof.strftime("%Y-%m-%d %H:%M"),
                                expiry_sast=f"{day} 15:45",
                                note=f"Exness test redraw: 15m/1H swing low {z['swing']} ({z['swing_time']}), price {z['px']}"))
    json.dump(dict(_note="TEST zones redrawn from Exness candles (no OANDA offset). Times SAST.",
                   updated_sast=w.now_sast().strftime("%Y-%m-%d %H:%M"), zones=out),
              open(OUT, "w"), indent=1)
    for z in out:
        print(z["id"], z["bottom"], "-", z["top"], "|", z["note"])


if __name__ == "__main__":
    main(sys.argv[1])
