"""Live demo of the BDA queries.   bash demo.sh q1 | q2 1000000 | q3 | q4 Industrial | q6 0.5
Theft risk score:   risk | risk top 10 | risk MTR001443 | risk high 80 | risk check | risk query"""
import os, sys, json, time
from datetime import datetime
from pymongo import MongoClient

db = MongoClient(os.environ.get("GRIDPULSE_MONGO", "mongodb://127.0.0.1:27018"), serverSelectionTimeoutMS=20000)["gridpulse"]
cmd = sys.argv[1].lower() if len(sys.argv) > 1 else "q1"
arg = sys.argv[2] if len(sys.argv) > 2 else None
total = {"$group": {"_id": "$category", "revenue_inr": {"$sum": "$amount_inr"}}}
by_revenue = {"$sort": {"revenue_inr": -1}}

if cmd == "risk":
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "code"))
    import risk_score
    risk_score.run(db, sys.argv[2:]); sys.exit()
elif cmd == "q1":
    coll, p = db.bills, [total, by_revenue]
elif cmd == "q2":
    limit = float(arg or 500000)
    coll, p = db.bills, [{"$group": {"_id": "$meter_id", "category": {"$first": "$category"}, "year_bill": {"$sum": "$amount_inr"}}},
                         {"$match": {"year_bill": {"$gt": limit}}},
                         {"$group": {"_id": "$category", "meters": {"$sum": 1}}}, {"$sort": {"meters": -1}}]
elif cmd == "q3":
    coll, p = db.bills, [total, by_revenue, {"$limit": 1}]
elif cmd == "q4":
    cat = arg or "Commercial"
    coll, p = db.bills, [{"$match": {"category": cat}}, {"$group": {"_id": "$state", "revenue_inr": {"$sum": "$amount_inr"}}},
                         by_revenue, {"$limit": 5}]
elif cmd == "q6":
    cut = float(arg or 0.7)
    avg = lambda op, d: {"$avg": {"$cond": [{op: ["$date", d]}, "$kwh", "$$REMOVE"]}}
    a, b = datetime(2025, 4, 1), datetime(2025, 10, 1)
    coll, p = db.readings, [{"$match": {"$or": [{"date": {"$lt": a}}, {"date": {"$gte": b}}]}},
        {"$group": {"_id": "$meter_id", "state": {"$first": "$state"}, "category": {"$first": "$category"},
                    "base_avg": avg("$lt", a), "recent_avg": avg("$gte", b)}},
        {"$set": {"ratio": {"$divide": ["$recent_avg", "$base_avg"]}}},
        {"$setWindowFields": {"partitionBy": {"s": "$state", "c": "$category"},
                              "output": {"peer": {"$median": {"input": "$ratio", "method": "approximate"}}}}},
        {"$set": {"flagged": {"$lt": [{"$divide": ["$ratio", "$peer"]}, cut]}}},
        {"$lookup": {"from": "meters", "localField": "_id", "foreignField": "_id", "as": "m"}},
        {"$group": {"_id": {"flagged": "$flagged", "really_theft": {"$first": "$m.label_theft"}}, "meters": {"$sum": 1}}},
        {"$sort": {"_id": -1}}]
else:
    sys.exit(__doc__)

print(f"db.{coll.name}.aggregate(" + json.dumps(p, indent=2, default=lambda d: f"ISODate({d:%Y-%m-%d})") + ")")
t = time.time()
rows = list(coll.aggregate(p, allowDiskUse=True))
print(f"\n--- {len(rows)} rows in {time.time() - t:.2f} s ---")
for r in rows:
    print(r)
