"""One-time backfill: all closed M5/M15/H1 bars the new (portable) MT5 holds -> Supabase candles.

Uses the MetaTrader5 Python package attached to the running terminal in pipeline/config.json
(terminal64.exe is next to the MQL5 folder). Exness server time is UTC+0 (EA input InpServerUtcHours = 0).
Rows go through the same buffer.db queue as the archiver; its watermarks are set so the live
archiver continues from the newest backfilled bar.

  python pipeline/backfill.py [--dry]
"""
import argparse, os, sys
from datetime import datetime, timedelta, timezone
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import archiver as A
import MetaTrader5 as mt5

W = A.W
TF = {"M5": mt5.TIMEFRAME_M5, "M15": mt5.TIMEFRAME_M15, "H1": mt5.TIMEFRAME_H1}
SERVER_UTC_H = 0
CHUNK = 50000


def main(dry):
    exe = os.path.join(os.path.dirname(os.path.dirname(W.DATA.rstrip("\\/"))), "terminal64.exe")
    exe = os.path.normpath(os.path.join(W.DATA, "..", "..", "..", "terminal64.exe"))
    if not mt5.initialize(path=exe, portable=True):
        raise SystemExit(f"mt5.initialize failed: {mt5.last_error()} (exe={exe})")
    print("terminal:", mt5.terminal_info().path, "| data:", mt5.terminal_info().data_path)
    c = A.db()
    for sym in W.SYMBOLS:
        mt5.symbol_select(sym, True)
        for tf, code in TF.items():
            rows, pos = [], 1                          # pos 1 = newest CLOSED bar (0 is forming)
            while True:
                r = mt5.copy_rates_from_pos(sym, code, pos, CHUNK)
                if r is None or len(r) == 0:
                    break
                rows.extend(r); pos += len(r)
                if len(r) < CHUNK:
                    break
            if not rows:
                print(sym, tf, "no bars:", mt5.last_error()); continue
            newest = ""
            for b in rows:
                utc = datetime.fromtimestamp(int(b["time"]), timezone.utc).replace(tzinfo=None) - timedelta(hours=SERVER_UTC_H)
                su, ss = utc.strftime(A.W.FMT), (utc + timedelta(hours=2)).strftime(A.W.FMT)
                row = A.candle_row(sym, tf, dict(time_utc=su, time_sast=ss, open=b["open"], high=b["high"],
                                                 low=b["low"], close=b["close"], tick_volume=b["tick_volume"]))
                A.enqueue(c, "candles", f"{sym}|{tf}|{su}", row); newest = max(newest, su)
            c.execute("INSERT OR REPLACE INTO mark VALUES(?,?)", (f"candle|{sym}|{tf}", newest))
            c.commit()
            first = datetime.fromtimestamp(int(min(b["time"] for b in rows)), timezone.utc) + timedelta(hours=2 - SERVER_UTC_H)
            print(f"{sym} {tf}: {len(rows)} bars, oldest {first:%Y-%m-%d %H:%M} SAST")
    mt5.shutdown()
    if dry:
        print("dry run: queued only"); return
    url, key = A.load_env()
    sent, left = A.flush(c, url, key)
    print(f"uploaded {sent}, still buffered {left}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--dry", action="store_true")
    main(ap.parse_args().dry)
