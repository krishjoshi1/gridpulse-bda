"""
GridPulse AI - Theft Risk Score (0-100) for every meter, calculated inside MongoDB.

  bash demo.sh risk                  score all 15,000 meters and show High / Medium / Low
  bash demo.sh risk top 10           inspection list: the riskiest meters
  bash demo.sh risk MTR001443        one meter: its score and the reasons
  bash demo.sh risk high 80          MODIFY: change the High limit
  bash demo.sh risk check            compare with the theft labels (labels are never used in the score)
  bash demo.sh risk query            print the scoring part of the MongoDB query
"""
import json, os, time
from datetime import datetime

# ------------- THE RULES: change a number here and run "risk" again -------------
DROP_POINTS   = [(40, 60), (30, 45), (20, 30), (10, 10)]   # usage fell by at least x % vs similar meters -> points
TAMPER_POINTS = [(3, 25), (2, 15), (1, 10)]                # at least x tamper events in the year        -> points
NIGHT_POINTS  = [(15, 15)]                                 # night share of usage fell by x points       -> points
HIGH, MEDIUM  = 60, 30                                     # score limits
# --------------------------------------------------------------------------------
BEFORE, AFTER = datetime(2025, 4, 1), datetime(2025, 10, 1)      # compare Jan-Mar with Oct-Dec


def points(field, rules):
    return {"$switch": {"branches": [{"case": {"$gte": [field, limit]}, "then": p} for limit, p in rules], "default": 0}}


def level(high=None):
    return {"$switch": {"branches": [{"case": {"$gte": ["$score", high or HIGH]}, "then": "High"},
                                     {"case": {"$gte": ["$score", MEDIUM]}, "then": "Medium"}], "default": "Low"}}


def avg(op, day, field):
    return {"$avg": {"$cond": [{op: ["$date", day]}, field, "$$REMOVE"]}}


SCORING = [
    {"$set": {"drop_points": points("$drop_pct", DROP_POINTS),
              "tamper_points": points("$tamper_events", TAMPER_POINTS),
              "night_points": points("$night_shift", NIGHT_POINTS)}},
    {"$set": {"score": {"$add": ["$drop_points", "$tamper_points", "$night_points"]}}},
    {"$set": {"level": level()}},
]

PIPELINE = [
    # 1. one row per meter: usage before and after, night usage before and after, tamper count
    {"$group": {"_id": "$meter_id", "state": {"$first": "$state"}, "discom": {"$first": "$discom"},
                "category": {"$first": "$category"},
                "before_kwh": avg("$lt", BEFORE, "$kwh"), "after_kwh": avg("$gte", AFTER, "$kwh"),
                "before_night": avg("$lt", BEFORE, "$offpeak_kwh"), "after_night": avg("$gte", AFTER, "$offpeak_kwh"),
                "tamper_events": {"$sum": {"$cond": ["$tamper_event", 1, 0]}}}},
    # 2. compare with similar meters (same state and category), so a normal winter fall is not called theft
    {"$set": {"ratio": {"$divide": ["$after_kwh", "$before_kwh"]}}},
    {"$setWindowFields": {"partitionBy": {"state": "$state", "category": "$category"},
                          "output": {"peer_ratio": {"$median": {"input": "$ratio", "method": "approximate"}}}}},
    {"$set": {"drop_pct": {"$multiply": [100, {"$subtract": [1, {"$divide": ["$ratio", "$peer_ratio"]}]}]},
              "night_shift": {"$multiply": [100, {"$subtract": [{"$divide": ["$before_night", "$before_kwh"]},
                                                                {"$divide": ["$after_night", "$after_kwh"]}]}]}}},
    # 3. points -> score -> level
    *SCORING,
    # 4. save the result as a new collection
    {"$project": {"state": 1, "discom": 1, "category": 1, "before_kwh": {"$round": ["$before_kwh", 2]},
                  "after_kwh": {"$round": ["$after_kwh", 2]}, "drop_pct": {"$round": ["$drop_pct", 1]},
                  "night_shift": {"$round": ["$night_shift", 1]}, "tamper_events": 1, "drop_points": 1,
                  "tamper_points": 1, "night_points": 1, "score": 1, "level": 1}},
    {"$out": "risk_scores"},
]


def levels(db, high=None):
    rows = db.risk_scores.aggregate([{"$set": {"level": level(high)}}, {"$group": {"_id": "$level", "n": {"$sum": 1}}}])
    got = {r["_id"]: r["n"] for r in rows}
    return {k: got.get(k, 0) for k in ("High", "Medium", "Low")}


def show_levels(c):
    total = sum(c.values())
    for k, todo in (("High", "inspect first"), ("Medium", "watch / phone the consumer"), ("Low", "no action")):
        print(f"  {k:7}{c[k]:>7,} meters  {'#' * max(1, round(40 * c[k] / total)):<40} {todo}")


def build(db):
    t = time.time()
    db.readings.aggregate(PIPELINE, allowDiskUse=True)
    db.risk_scores.create_index([("score", -1)])
    return time.time() - t


def check(db, high=None):
    rows = db.risk_scores.aggregate([
        {"$set": {"level": level(high)}},
        {"$lookup": {"from": "meters", "localField": "_id", "foreignField": "_id", "as": "m"}},
        {"$group": {"_id": "$level", "meters": {"$sum": 1}, "thieves": {"$sum": {"$cond": [{"$first": "$m.label_theft"}, 1, 0]}}}}])
    got = {r["_id"]: r for r in rows}
    return {k: {f: got.get(k, {}).get(f, 0) for f in ("meters", "thieves")} for k in ("High", "Medium", "Low")}


def top(db, n):
    return list(db.risk_scores.find().sort([("score", -1), ("drop_pct", -1)]).limit(n))


def months(db, meter):
    return list(db.bills.find({"meter_id": meter}, {"_id": 0, "month": 1, "units_kwh": 1}).sort("month", 1))


def run(db, args):
    cmd = args[0].lower() if args else ""
    if cmd == "query":
        print(json.dumps(SCORING, indent=2)); return
    if not cmd or "risk_scores" not in db.list_collection_names():
        print(f"Scoring every meter from {db.readings.estimated_document_count():,} readings ...")
        print(f"Done in {build(db):.1f} s, saved in the collection risk_scores\n")
    if not cmd:
        show_levels(levels(db))
    elif cmd == "top":
        print(f"{'':3} {'Meter':10} {'State':15} {'Category':12} {'Score':>5} {'Level':7} {'Drop':>6} {'Tamper':>6} {'Night':>6}")
        for i, r in enumerate(top(db, int(args[1]) if len(args) > 1 else 10), 1):
            print(f"{i:>2}. {r['_id']:10} {r['state']:15} {r['category']:12} {r['score']:>5} {r['level']:7} "
                  f"{r['drop_pct']:>5.0f}% {r['tamper_events']:>6} {r['night_shift']:>6.0f}")
    elif cmd == "high":
        limit = int(args[1])
        if limit <= MEDIUM: print(f"The High limit must be above {MEDIUM}"); return
        print(f"High limit = {HIGH} (now)"); show_levels(levels(db))
        print(f"\nHigh limit = {limit} (changed)"); show_levels(levels(db, limit))
    elif cmd == "check":
        c = check(db); thieves = sum(v["thieves"] for v in c.values())
        for k, v in c.items():
            print(f"  {k:7}{v['meters']:>7,} meters {v['thieves']:>5} real thieves {v['meters'] - v['thieves']:>7,} honest")
        h = c["High"]
        print(f"\n  Precision of the High list: {h['thieves'] / max(h['meters'], 1):.1%}   Thieves caught in High: {h['thieves'] / thieves:.1%}")
    else:
        r = db.risk_scores.find_one({"_id": args[0].upper()})
        if not r: print(f"Meter {args[0]} not found. Use MTR000001 to MTR015000."); return
        print(f"{r['_id']}   {r['category']}, {r['state']} ({r['discom']})\n")
        rows = months(db, r["_id"]); big = max(m["units_kwh"] for m in rows)
        for m in rows:
            print(f"  {m['month']}  {m['units_kwh']:>10,.0f} units  {'#' * round(34 * m['units_kwh'] / big)}")
        print(f"\n  Usage drop vs similar meters   {r['drop_pct']:>6.1f} %   {r['drop_points']:>3} points"
              f"\n  Tamper events in the year      {r['tamper_events']:>6}     {r['tamper_points']:>3} points"
              f"\n  Fall in night share of usage   {r['night_shift']:>6.1f}     {r['night_points']:>3} points"
              f"\n  RISK SCORE                               {r['score']:>3} / 100   {r['level'].upper()} RISK")
