"""Write ONE fake Buy plan into the MT5 data folder's plans.json to test PlanExecutor on demo.

  python pipeline/make_test_plan.py [USTECm|US30m] [offset_pts]    default: USTECm 6
Entry = last M5 close - offset (a limit just under the market), SL = entry-30, TP1 = +60 (2R), TP2 = +120,
expiry = now + 20 min. Stop the "USTEC Trigger" task first, or it overwrites this file within the hour.
Remove the plan again with:  python pipeline/make_test_plan.py --clear
"""
import csv, json, os, sys
from datetime import timedelta
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "watcher"))
import watcher as W

path = os.path.join(W.DATA, "plans.json")
if "--clear" in sys.argv:
    json.dump({"updated_sast": W.now_sast().strftime("%Y-%m-%d %H:%M"), "plans": []}, open(path, "w"))
    print("plans cleared:", path); raise SystemExit
sym = next((a for a in sys.argv[1:] if a in W.SYMBOLS), "USTECm")
nums = [a for a in sys.argv[1:] if a.replace(".", "", 1).isdigit()]
off = float(nums[0]) if nums else 6.0
last = float(list(csv.DictReader(open(os.path.join(W.DATA, f"{sym}_M5.csv"))))[-1]["close"])
entry = round(last - off, 1)
now = W.now_sast()
plan = dict(id=f"TEST-{now:%H%M}", symbol=sym, direction="Buy", zone=[entry - 10, entry + 10], entry=entry,
            sl=entry - 30, tp1=entry + 60, tp2=entry + 120, lot=0.05,
            expiry_sast=(now + timedelta(minutes=20)).strftime("%Y-%m-%d %H:%M"), reason="fake plan for EA test", rules=[])
json.dump({"updated_sast": now.strftime("%Y-%m-%d %H:%M"), "plans": [plan]}, open(path, "w"), indent=1)
print("wrote", path); print(json.dumps(plan))
