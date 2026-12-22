"""
GridPulse AI - rebuild the demo database without HDFS/Spark (for the laptop demo only).
Applies the same cleaning rules as 02_spark_etl.py to readings_raw.csv, checks the row counts against
results/02_etl_report.json, then loads meters, bills and readings into MongoDB in parallel.
Usage: python code/10_reload_demo_db.py [dataset folder]     (default ~/Downloads/GridPulse_dataset)
"""
import json, os, sys, time
from concurrent.futures import ProcessPoolExecutor
import pandas as pd
from pymongo import MongoClient

URI = os.environ.get("GRIDPULSE_MONGO", "mongodb://127.0.0.1:27018")
SRC = os.path.expanduser(sys.argv[1] if len(sys.argv) > 1 else "~/Downloads/GridPulse_dataset")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def insert(job):
    coll, df = job
    col = MongoClient(URI)["gridpulse"][coll]
    for i in range(0, len(df), 20000):
        col.insert_many(df.iloc[i:i + 20000].to_dict("records"), ordered=False)


def clean():
    meters = pd.read_csv(f"{SRC}/meters.csv")
    r = pd.read_csv(f"{SRC}/readings_raw.csv", parse_dates=["reading_date"])
    rep = {"raw_rows": len(r)}
    r = r.sort_values(["meter_id", "reading_date", "reading_id"]).drop_duplicates(["meter_id", "reading_date"])
    rep["after_dedup"] = len(r)
    g = r.groupby("meter_id")["kwh"]
    glitch = (r.kwh < 0) | (r.kwh > 15 * g.transform("median"))
    rep["glitches_nulled"] = int(glitch.sum())
    r["kwh"] = r.kwh.mask(glitch)
    miss = r.kwh.isna()
    rep["imputed_rows"] = int(miss.sum())
    g = r.groupby("meter_id")["kwh"]
    prev, nxt = g.ffill(), g.bfill()
    r["kwh"] = r.kwh.fillna((prev + nxt) / 2).fillna(prev).fillna(nxt)
    share = (r.peak_kwh / (r.peak_kwh + r.offpeak_kwh)).fillna(0.38)
    r["peak_kwh"] = r.peak_kwh.mask(miss, r.kwh * share).fillna(r.kwh * 0.38)
    r["offpeak_kwh"] = r.kwh - r.peak_kwh
    r[["kwh", "peak_kwh", "offpeak_kwh"]] = r[["kwh", "peak_kwh", "offpeak_kwh"]].round(3)
    r["tamper_event"], r["was_imputed"] = r.tamper_event == 1, miss
    r = r.merge(meters[["meter_id", "state", "discom", "category"]], on="meter_id")
    r["month"] = r.reading_date.dt.strftime("%Y-%m")
    r = r.rename(columns={"reading_id": "_id", "reading_date": "date"})
    want = json.load(open(f"{ROOT}/results/02_etl_report.json"))
    for k, v in rep.items():
        print(f"  {k:16} {v:>10,}   Spark report {want[k]:>10,}   {'OK' if v == want[k] else 'DIFFERENT'}")
    meters["label_theft"] = meters.label_theft == 1
    meters = meters.astype(object).where(meters.notna(), None).rename(columns={"meter_id": "_id"})
    return meters, r


if __name__ == "__main__":
    t = time.time()
    print("Cleaning ..."); meters, readings = clean()
    bills = pd.read_csv(f"{SRC}/monthly_bills.csv").rename(columns={"bill_id": "_id"})
    db = MongoClient(URI)["gridpulse"]
    for c in ("meters", "bills", "readings"):
        db[c].drop()
    print(f"Loading ... ({time.time() - t:.0f} s so far)", flush=True)
    n = 250_000
    jobs = [("meters", meters)] + [(c, d.iloc[i:i + n]) for c, d in (("bills", bills), ("readings", readings)) for i in range(0, len(d), n)]
    with ProcessPoolExecutor(4) as ex:
        list(ex.map(insert, jobs))
    db.readings.create_index([("meter_id", 1), ("date", 1)])
    for c in ("meters", "bills", "readings"):
        print(f"  {c:9} {db[c].count_documents({}):>10,} documents")
    print(f"Done in {time.time() - t:.0f} s")
