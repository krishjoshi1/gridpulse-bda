"""
GridPulse AI - Step 4: Load curated HDFS data into MongoDB (NoSQL serving layer)
Spark reads Parquet from HDFS and every partition bulk-inserts into MongoDB in parallel.
Collections:  meters (15,000)   bills (180,000)   readings (5,475,000)
"""
import os, sys, time, json
from datetime import datetime
from pyspark.sql import functions as F
from common import *

os.environ["PYSPARK_PYTHON"] = sys.executable
sp = spark("GridPulse-LoadMongo", cores=4, mem="2g")
db = mongo()
for c in ("meters", "bills", "readings"):
    db[c].drop()


def make_loader(coll):
    def load(rows):
        from pymongo import MongoClient
        col = MongoClient(MONGO_URI)[MONGO_DB][coll]
        batch = []
        for r in rows:
            d = r.asDict()
            d["_id"] = d.pop(ID[coll])
            for k, v in list(d.items()):
                if hasattr(v, "year") and not isinstance(v, datetime):      # date -> datetime
                    d[k] = datetime(v.year, v.month, v.day)
            batch.append(d)
            if len(batch) >= 20000:
                col.insert_many(batch, ordered=False); batch = []
        if batch:
            col.insert_many(batch, ordered=False)
    return load


ID = {"meters": "meter_id", "bills": "bill_id", "readings": "reading_id"}
stats = {}
for coll, path in [("meters", CUR_METERS), ("bills", CUR_BILLS), ("readings", CUR_READINGS)]:
    t = time.time()
    df = sp.read.parquet(path)
    if coll == "readings":
        df = df.withColumn("tamper_event", F.col("tamper_event") == 1).withColumn("was_imputed", F.col("was_imputed") == 1)
        df = df.withColumnRenamed("reading_date", "date").repartition(8)
    if coll == "meters":
        df = df.withColumn("label_theft", F.col("label_theft") == 1)
    df.foreachPartition(make_loader(coll))
    stats[coll] = {"documents": db[coll].count_documents({}), "seconds": round(time.time() - t, 1)}
    print(coll, stats[coll], flush=True)

s = db.command("dbstats", scale=1024 * 1024)
stats["db_storage_mb"] = round(s["storageSize"], 1)
stats["db_data_mb"] = round(s["dataSize"], 1)
print(json.dumps(stats, indent=2))
json.dump(stats, open("results/04_mongo_load.json", "w"), indent=2)
