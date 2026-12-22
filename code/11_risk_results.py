"""Saves the risk-score results used by the slides: results/10_risk_score.json"""
import json, os
from pymongo import MongoClient
import risk_score as R
db = MongoClient(os.environ.get("GRIDPULSE_MONGO", "mongodb://127.0.0.1:27018"))["gridpulse"]
secs = round(R.build(db), 1)
rows = list(db.risk_scores.aggregate([{"$lookup": {"from": "meters", "localField": "_id", "foreignField": "_id", "as": "m"}}, {"$unwind": "$m"},
    {"$project": {"score": 1, "level": 1, "drop_pct": 1, "theft": "$m.label_theft", "type": {"$ifNull": ["$m.theft_type", {"$ifNull": ["$m.legit_confuser", "NORMAL"]}]}}}]))
held = [r for r in rows if int(r["_id"][-1]) % 2 == 0]      # points were chosen on odd-numbered meters only
def summary(rs):
    return {k: {"meters": sum(r["level"] == k for r in rs), "thieves": sum(r["level"] == k and r["theft"] for r in rs)} for k in ("High", "Medium", "Low")}
types = {}
for r in rows: types.setdefault(r["type"], {"High": 0, "Medium": 0, "Low": 0})[r["level"]] += 1
out = {"seconds": secs, "all": summary(rows), "held_out": summary(held), "by_type": types, "high_80": R.levels(db, 80), "high_80_check": R.check(db, 80),
       "top": R.top(db, 10), "examples": {m: {**db.risk_scores.find_one({"_id": m}), "months": R.months(db, m)} for m in ("MTR001443", "MTR010365", "MTR008020")}}
json.dump(out, open("results/10_risk_score.json", "w"), indent=2)
print(json.dumps({k: out[k] for k in ("seconds", "all", "held_out", "by_type", "high_80", "high_80_check")}))
