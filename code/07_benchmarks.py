"""
GridPulse AI - Step 7: Hadoop/Spark performance experiments (all data read FROM HDFS)
  1. CSV vs Parquet  : storage size + query time          (same 5.49M raw rows)
  2. Partition count : 1 / 2 / 4 / 8 / 16 tasks            (same query, same result)
  3. Partition pruning: month-partitioned layout vs a full scan
"""
import json, statistics, subprocess, time
from pyspark.sql import functions as F
from pyspark.sql.types import *
from common import *

sp = spark("GridPulse-Bench", cores=4, mem="2g")
OUT = {}
schema = StructType([StructField("reading_id", LongType()), StructField("meter_id", StringType()), StructField("reading_date", StringType()),
                     StructField("kwh", DoubleType()), StructField("peak_kwh", DoubleType()), StructField("offpeak_kwh", DoubleType()),
                     StructField("max_demand_kw", DoubleType()), StructField("avg_voltage", DoubleType()),
                     StructField("power_factor", DoubleType()), StructField("tamper_event", IntegerType())])


def bench(fn, runs=5):
    ts = []
    for _ in range(runs):
        t = time.time(); fn(); ts.append(time.time() - t)
    return round(statistics.median(ts[1:]), 3), [round(x, 2) for x in ts]          # first run = warm-up


def hdfs_size(path):
    import os, re
    out = subprocess.run(["hdfs", "dfs", "-du", "-s", path], capture_output=True, text=True,
                         env={**os.environ, "HADOOP_CONF_DIR": "code/hadoop-conf"}).stdout
    m = re.search(r"^(\d+)\s+\d+\s+/", out, re.M)
    return round(int(m.group(1)) / 1048576, 1)


q = lambda d: d.groupBy("meter_id").agg(F.sum("kwh").alias("t"), F.avg("max_demand_kw").alias("a")).collect()
csv_df = sp.read.csv(RAW_CSV, header=True, schema=schema)
pq_df = sp.read.parquet(RAW_PQ)
OUT["csv_vs_parquet"] = {"rows": pq_df.count(), "csv_mb": hdfs_size("/gridpulse/raw/readings_raw.csv"),
                         "parquet_mb": hdfs_size("/gridpulse/raw/readings_raw.parquet")}
OUT["csv_vs_parquet"]["csv_median_s"], OUT["csv_vs_parquet"]["csv_runs"] = bench(lambda: q(csv_df))
OUT["csv_vs_parquet"]["parquet_median_s"], OUT["csv_vs_parquet"]["parquet_runs"] = bench(lambda: q(pq_df))
c = OUT["csv_vs_parquet"]
c["size_reduction_pct"] = round(100 * (1 - c["parquet_mb"] / c["csv_mb"]), 1)
c["speedup_x"] = round(c["csv_median_s"] / c["parquet_median_s"], 2)
c["same_result"] = abs(sum(r["t"] for r in q(csv_df)) - sum(r["t"] for r in q(pq_df))) < 1e-3 * 1e6
print(json.dumps(c, indent=2), flush=True)

# task layout: control how many input partitions (= parallel tasks) Spark creates via maxPartitionBytes
OUT["partitions"] = {}
for mb in (512, 64, 32, 16, 4, 1):
    sp.conf.set("spark.sql.files.maxPartitionBytes", str(mb * 1048576))
    d = sp.read.parquet(CUR_READINGS)
    n = d.rdd.getNumPartitions()
    OUT["partitions"][f"{mb}MB"] = {"tasks": n, "median_s": bench(lambda: q(d))[0]}
    print("maxPartitionBytes", mb, "MB ->", OUT["partitions"][f"{mb}MB"], flush=True)
sp.conf.set("spark.sql.files.maxPartitionBytes", str(128 * 1048576))

cur = sp.read.parquet(CUR_READINGS)
t_full = bench(lambda: pq_df.filter(F.col("reading_date").startswith("2025-07")).agg(F.sum("kwh")).collect())[0]
t_prune = bench(lambda: cur.filter(F.col("month") == "2025-07").agg(F.sum("kwh")).collect())[0]
plan = cur.filter(F.col("month") == "2025-07")._jdf.queryExecution().executedPlan().toString()
OUT["pruning"] = {"full_scan_s": t_full, "partition_pruned_s": t_prune, "speedup_x": round(t_full / t_prune, 2),
                  "partition_filter_in_plan": "PartitionFilters: [isnotnull(month" in plan,
                  "curated_parquet_mb": hdfs_size("/gridpulse/curated/readings")}
print(OUT["pruning"], flush=True)
json.dump(OUT, open("results/07_benchmarks.json", "w"), indent=2)
