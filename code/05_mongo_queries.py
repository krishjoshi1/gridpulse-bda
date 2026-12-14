"""
GridPulse AI - Step 5: Complex Query Investigation on MongoDB (NoSQL)
Maps 1:1 to the workflow sheet:  orders(order_id, customer_id, category, amount)
                                 ==  bills(bill_id, meter_id, category, amount_inr)
Every query is written once as a pipeline, printed in mongosh syntax, executed, timed and saved.
"""
import json, time, sys
from datetime import datetime
from common import *

db = mongo()
LOG, OUT = [], {}


# ---------- pretty-print a pipeline as mongosh code ----------
def js(o, ind=0):
    pad = "  " * ind
    if isinstance(o, dict):
        if not o: return "{}"
        inner = ",\n".join(f'{pad}  {k if k.replace("_","").replace("$","").isalnum() and not k[0].isdigit() else json.dumps(k)}: {js(v, ind + 1)}'
                           for k, v in o.items())
        return "{\n" + inner + "\n" + pad + "}"
    if isinstance(o, list):
        if all(not isinstance(x, (dict, list)) for x in o):
            return "[" + ", ".join(js(x) for x in o) + "]"
        return "[\n" + ",\n".join(pad + "  " + js(x, ind + 1) for x in o) + "\n" + pad + "]"
    if isinstance(o, datetime): return f'ISODate("{o:%Y-%m-%d}")'
    return json.dumps(o)


def compact(o):                       # one-line version for slides
    s = js(o, 0).replace("\n", " ")
    while "  " in s: s = s.replace("  ", " ")
    return s.replace("{ ", "{").replace(" }", "}").replace("[ ", "[").replace(" ]", "]")


def say(*a):
    t = " ".join(str(x) for x in a); print(t); LOG.append(t)


def run(qid, title, coll, pipeline, show=12):
    say("\n" + "=" * 78); say(f"{qid}  {title}"); say("=" * 78)
    code = f"db.{coll}.aggregate({js(pipeline)})"
    say(code)
    t = time.time(); res = list(db[coll].aggregate(pipeline, allowDiskUse=True)); dt = time.time() - t
    say(f"\n-- {len(res)} result row(s) in {dt:.2f} s")
    for r in res[:show]: say("  ", json.dumps(r, default=str))
    OUT[qid] = {"title": title, "collection": coll, "mongosh": code, "seconds": round(dt, 2), "rows": res[:show] if len(res) > 50 else res}
    return res, dt


# ======================================================================
# TASK 1 (workflow Task 1)  Total sales amount for each category
# ======================================================================
q1 = [{"$group": {"_id": "$category", "total_revenue_inr": {"$sum": "$amount_inr"},
                  "total_units_kwh": {"$sum": "$units_kwh"}, "bills": {"$sum": 1}}},
      {"$project": {"_id": 0, "category": "$_id", "total_revenue_inr": {"$round": ["$total_revenue_inr", 0]},
                    "total_units_kwh": {"$round": ["$total_units_kwh", 0]}, "bills": 1}},
      {"$sort": {"total_revenue_inr": -1}}]
r1, _ = run("Q1", "Total billed amount (Rs) per consumer category", "bills", q1)

# ======================================================================
# TASK 2  High-value customers: total yearly bill above a threshold
#         (sheet: > Rs 20,000.  Our data is bigger, so the threshold is Rs 5,00,000 = 5 lakh)
# ======================================================================
THRESH = 500_000
q2 = [{"$group": {"_id": "$meter_id", "category": {"$first": "$category"}, "state": {"$first": "$state"},
                  "annual_bill_inr": {"$sum": "$amount_inr"}}},
      {"$match": {"annual_bill_inr": {"$gt": THRESH}}},
      {"$sort": {"annual_bill_inr": -1}},
      {"$limit": 5},
      {"$project": {"_id": 0, "meter_id": "$_id", "category": 1, "state": 1, "annual_bill_inr": {"$round": ["$annual_bill_inr", 0]}}}]
r2, _ = run("Q2a", "Top-5 high-value consumers (yearly bill > Rs 5 lakh)", "bills", q2)
q2b = [{"$group": {"_id": "$meter_id", "category": {"$first": "$category"}, "annual_bill_inr": {"$sum": "$amount_inr"}}},
       {"$match": {"annual_bill_inr": {"$gt": THRESH}}},
       {"$group": {"_id": "$category", "high_value_meters": {"$sum": 1}, "their_revenue_inr": {"$sum": "$annual_bill_inr"}}},
       {"$project": {"_id": 0, "category": "$_id", "high_value_meters": 1, "their_revenue_inr": {"$round": ["$their_revenue_inr", 0]}}},
       {"$sort": {"high_value_meters": -1}}]
r2b, _ = run("Q2b", "How many high-value consumers, by category", "bills", q2b)

# ======================================================================
# TASK 3  Category with the highest total sales  (Task 1 + $limit 1)
# ======================================================================
q3 = q1[:1] + [{"$sort": {"total_revenue_inr": -1}}, {"$limit": 1}]
r3, _ = run("Q3", "Category with the highest total sales", "bills", q3)
q3b = [{"$group": {"_id": "$state", "revenue_inr": {"$sum": "$amount_inr"}}},
       {"$sort": {"revenue_inr": -1}}, {"$limit": 3},
       {"$project": {"_id": 0, "state": "$_id", "revenue_inr": {"$round": ["$revenue_inr", 0]}}}]
r3b, _ = run("Q3b", "Bonus: top-3 states by revenue", "bills", q3b)

# ======================================================================
# TASK 4  MODIFIED query: same as Q1 but for ONE specified category, broken down by state
#         change = added a $match stage at the front + changed the $group key (category -> state)
# ======================================================================
def revenue_for_category(category, top=5):
    return [{"$match": {"category": category}},                                   # <-- NEW: filter first
            {"$group": {"_id": "$state", "revenue_inr": {"$sum": "$amount_inr"}, "units_kwh": {"$sum": "$units_kwh"},
                        "meters": {"$addToSet": "$meter_id"}}},                  # <-- CHANGED: group by state
            {"$project": {"_id": 0, "state": "$_id", "revenue_inr": {"$round": ["$revenue_inr", 0]},
                          "units_kwh": {"$round": ["$units_kwh", 0]}, "meters": {"$size": "$meters"}}},
            {"$sort": {"revenue_inr": -1}}, {"$limit": top}]
r4, _ = run("Q4", 'MODIFIED query: revenue of category = "Commercial" by state', "bills", revenue_for_category("Commercial"))
r4b, _ = run("Q4b", 'Same function, new input: category = "Domestic"', "bills", revenue_for_category("Domestic"))

# ======================================================================
# Q5  Seasonality: monthly consumption (driven by REAL POSOCO demand curve)
# ======================================================================
q5 = [{"$group": {"_id": "$month", "units_kwh": {"$sum": "$units_kwh"}, "revenue_inr": {"$sum": "$amount_inr"}}},
      {"$project": {"_id": 0, "month": "$_id", "units_gwh": {"$round": [{"$divide": ["$units_kwh", 1e6]}, 2]},
                    "revenue_cr": {"$round": [{"$divide": ["$revenue_inr", 1e7]}, 2]}}},
      {"$sort": {"month": 1}}]
r5, _ = run("Q5", "Monthly consumption (GWh) and revenue (Rs crore)", "bills", q5, show=12)

# ======================================================================
# Q8 first (needs NO index):  fetch one meter's last 30 days   -> explain() before / after index
# ======================================================================
def explain_find():
    flt = {"meter_id": "MTR000123", "date": {"$gte": datetime(2025, 12, 2)}}
    e = db.command("explain", {"find": "readings", "filter": flt}, verbosity="executionStats")
    st = e["executionStats"]
    stage = e["queryPlanner"]["winningPlan"]
    while "inputStage" in stage: stage = stage["inputStage"]
    return {"stage": stage["stage"], "docs_examined": st["totalDocsExamined"], "docs_returned": st["nReturned"],
            "millis": st["executionTimeMillis"]}

say("\n" + "=" * 78); say("Q6/Q7  index experiment: find one meter's last 30 days of readings"); say("=" * 78)
say('db.readings.find({meter_id: "MTR000123", date: {$gte: ISODate("2025-12-02")}})')
db.readings.drop_indexes()
before = explain_find(); say("BEFORE index :", before)

# ======================================================================
# Q6  GridPulse core query: electricity-theft (NTL) suspects
#     ratio = avg kWh (Oct-Dec)  /  avg kWh (Jan-Mar)  per meter
#     peer-normalise: divide by the median ratio of the same state + category (removes seasonality)
#     flag meters whose relative ratio is < 0.70
# ======================================================================
BASE_END, REC_START = datetime(2025, 4, 1), datetime(2025, 10, 1)
CUT = 0.70
ntl_prefix = [
    {"$match": {"$or": [{"date": {"$lt": BASE_END}}, {"date": {"$gte": REC_START}}]}},
    {"$group": {"_id": "$meter_id", "state": {"$first": "$state"}, "discom": {"$first": "$discom"}, "category": {"$first": "$category"},
                "base_avg": {"$avg": {"$cond": [{"$lt": ["$date", BASE_END]}, "$kwh", "$$REMOVE"]}},
                "recent_avg": {"$avg": {"$cond": [{"$gte": ["$date", REC_START]}, "$kwh", "$$REMOVE"]}}}},
    {"$set": {"ratio": {"$divide": ["$recent_avg", "$base_avg"]}}},
    {"$setWindowFields": {"partitionBy": {"state": "$state", "category": "$category"},
                          "output": {"peer_median_ratio": {"$median": {"input": "$ratio", "method": "approximate"}}}}},
    {"$set": {"relative_ratio": {"$divide": ["$ratio", "$peer_median_ratio"]}}},
]
q6 = ntl_prefix + [
    {"$set": {"flagged": {"$lt": ["$relative_ratio", CUT]}}},
    {"$lookup": {"from": "meters", "localField": "_id", "foreignField": "_id", "as": "m"}},
    {"$set": {"actual_theft": {"$first": "$m.label_theft"}}},
    {"$group": {"_id": {"flagged": "$flagged", "actual_theft": "$actual_theft"}, "meters": {"$sum": 1}}},
    {"$project": {"_id": 0, "flagged": "$_id.flagged", "actual_theft": "$_id.actual_theft", "meters": 1}},
    {"$sort": {"flagged": -1, "actual_theft": -1}}]
r6, dt6 = run("Q6", "NTL (theft) suspect detection + confusion matrix vs inspection labels", "readings", q6)
cm = {(r["flagged"], r["actual_theft"]): r["meters"] for r in r6}
TP, FP, FN, TN = cm.get((True, True), 0), cm.get((True, False), 0), cm.get((False, True), 0), cm.get((False, False), 0)
prec, rec = TP / (TP + FP), TP / (TP + FN); f1 = 2 * prec * rec / (prec + rec)
say(f"\nConfusion matrix: TP={TP} FP={FP} FN={FN} TN={TN}")
say(f"Precision={prec:.3f}  Recall={rec:.3f}  F1={f1:.3f}   (accuracy would be {(TP+TN)/(TP+FP+FN+TN):.3f} - misleading!)")
OUT["Q6_metrics"] = dict(TP=TP, FP=FP, FN=FN, TN=TN, precision=round(prec, 3), recall=round(rec, 3), f1=round(f1, 3), cutoff=CUT)

# ---- Q7: estimated revenue leakage per discom from the flagged meters
RATE = {"$switch": {"branches": [{"case": {"$eq": ["$category", "Domestic"]}, "then": 6.5},
                                 {"case": {"$eq": ["$category", "Commercial"]}, "then": 9.5},
                                 {"case": {"$eq": ["$category", "Industrial"]}, "then": 7.5}], "default": 2.0}}
q7 = ntl_prefix + [
    {"$match": {"relative_ratio": {"$lt": CUT}}},
    {"$set": {"lost_kwh_per_day": {"$subtract": [{"$multiply": ["$base_avg", "$peer_median_ratio"]}, "$recent_avg"]}}},
    {"$set": {"leak_inr_per_year": {"$multiply": ["$lost_kwh_per_day", 365, RATE]}}},
    {"$group": {"_id": {"state": "$state", "discom": "$discom"}, "flagged_meters": {"$sum": 1},
                "est_leakage_inr": {"$sum": "$leak_inr_per_year"}}},
    {"$project": {"_id": 0, "state": "$_id.state", "discom": "$_id.discom", "flagged_meters": 1,
                  "est_leakage_lakh_inr_per_year": {"$round": [{"$divide": ["$est_leakage_inr", 100000]}, 1]}}},
    {"$sort": {"est_leakage_lakh_inr_per_year": -1}}, {"$limit": 5}]
r7, dt7 = run("Q7", "Estimated yearly revenue leakage (Rs lakh) of flagged meters, top-5 discoms", "readings", q7)
tot7 = list(db.readings.aggregate(q7[:-2] + [{"$group": {"_id": None, "meters": {"$sum": "$flagged_meters"}, "lakh": {"$sum": "$est_leakage_lakh_inr_per_year"}}}]))
say("   all discoms:", tot7)

# ---- Q8 : create indexes, repeat
t = time.time()
db.readings.create_index([("meter_id", 1), ("date", 1)], name="meter_date")
db.readings.create_index([("date", 1)], name="date")
db.bills.create_index([("category", 1)], name="category")
db.bills.create_index([("meter_id", 1)], name="meter")
say("\nindexes created in %.1f s" % (time.time() - t))
say('db.readings.createIndex({meter_id: 1, date: 1})   db.readings.createIndex({date: 1})')
after = explain_find(); say("AFTER  index :", after)
OUT["Q8_index"] = {"before": before, "after": after}
t = time.time(); list(db.readings.aggregate(q6, allowDiskUse=True)); dt6b = time.time() - t
say(f"Q6 re-run with indexes: {dt6b:.2f} s  (was {dt6:.2f} s)")
OUT["Q6_time_with_index"] = round(dt6b, 2)
OUT["Q7_total"] = tot7

# ---- stats about the db for slides
OUT["db_counts"] = {c: db[c].count_documents({}) for c in ("meters", "bills", "readings")}
OUT["sample_docs"] = {"meters": db.meters.find_one({"label_theft": True}), "bills": db.bills.find_one(),
                      "readings": db.readings.find_one({"meter_id": "MTR000123"})}
json.dump(OUT, open("results/05_mongo_queries.json", "w"), indent=2, default=str)
open("results/05_mongo_queries.txt", "w").write("\n".join(LOG))

# ---- export every query as a ready-to-run mongosh script
js_out = ['// GridPulse AI - queries for mongosh:  mongosh gridpulse queries.js', 'use("gridpulse");']
for k, v in OUT.items():
    if isinstance(v, dict) and "mongosh" in v:
        js_out.append(f'\n// {k}: {v["title"]}\n{v["mongosh"]}.forEach(printjson);')
open("code/queries.js", "w").write("\n".join(js_out))
