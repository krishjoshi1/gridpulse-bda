"""
GridPulse AI - Step 2: Spark ETL on HDFS
raw CSV (HDFS)  ->  de-duplicate -> remove sensor glitches -> impute missing -> join meter master
                ->  curated readings (Parquet, partitioned by month) + monthly bills (Parquet)
"""
import json, time
from pyspark.sql import functions as F, Window as W
from common import *

sp = spark("GridPulse-ETL")
t0 = time.time()
report = {}

raw = sp.read.csv(RAW_CSV, header=True, inferSchema=True)
report["raw_rows"] = raw.count()

# 1. Remove duplicate transmissions (same meter + same day) - keep the first reading_id
w = W.partitionBy("meter_id", "reading_date").orderBy("reading_id")
dedup = raw.withColumn("rn", F.row_number().over(w)).filter("rn = 1").drop("rn")
report["after_dedup"] = dedup.count()
report["duplicates_removed"] = report["raw_rows"] - report["after_dedup"]

# 2. Sensor glitches: negative kWh, or > 15x the meter's own median  ->  set to NULL
med = dedup.groupBy("meter_id").agg(F.expr("percentile_approx(kwh, 0.5)").alias("med"))
df = dedup.join(med, "meter_id")
glitch = (F.col("kwh") < 0) | (F.col("kwh") > 15 * F.col("med"))
report["glitches_nulled"] = df.filter(glitch).count()
df = df.withColumn("kwh", F.when(glitch, None).otherwise(F.col("kwh")))
report["null_kwh_before_imputation"] = df.filter(F.col("kwh").isNull()).count()

# 3. Impute missing kWh = average of previous and next valid reading of the same meter
df = df.withColumn("reading_date", F.to_date("reading_date"))
wp = W.partitionBy("meter_id").orderBy("reading_date")
prev_v = F.last("kwh", ignorenulls=True).over(wp.rowsBetween(W.unboundedPreceding, -1))
next_v = F.first("kwh", ignorenulls=True).over(wp.rowsBetween(1, W.unboundedFollowing))
df = (df.withColumn("was_imputed", F.col("kwh").isNull().cast("int"))
        .withColumn("kwh", F.coalesce("kwh", (prev_v + next_v) / 2, prev_v, next_v)))
# keep peak / off-peak consistent with the imputed total (use the meter's own share)
share = F.coalesce(F.col("peak_kwh") / (F.col("peak_kwh") + F.col("offpeak_kwh")), F.lit(0.38))
df = (df.withColumn("peak_kwh", F.when(F.col("was_imputed") == 1, F.col("kwh") * share).otherwise(F.col("peak_kwh")))
        .withColumn("peak_kwh", F.coalesce("peak_kwh", F.col("kwh") * 0.38))
        .withColumn("offpeak_kwh", F.col("kwh") - F.col("peak_kwh")))
report["imputed_rows"] = df.filter("was_imputed = 1").count()

# 4. Join meter master (denormalise state/discom/category into each reading = NoSQL-friendly)
meters = sp.read.csv(METERS_CSV, header=True, inferSchema=True)
meters.write.mode("overwrite").parquet(CUR_METERS)
dim = meters.select("meter_id", "state", "discom", "category")
cur = (df.join(F.broadcast(dim), "meter_id")
         .withColumn("month", F.date_format("reading_date", "yyyy-MM"))
         .select("reading_id", "meter_id", "state", "discom", "category", "reading_date", "month",
                 F.round("kwh", 3).alias("kwh"), F.round("peak_kwh", 3).alias("peak_kwh"),
                 F.round("offpeak_kwh", 3).alias("offpeak_kwh"), "max_demand_kw", "avg_voltage",
                 "power_factor", "tamper_event", "was_imputed"))
cur.write.mode("overwrite").partitionBy("month").parquet(CUR_READINGS)
report["curated_rows"] = sp.read.parquet(CUR_READINGS).count()

# 5. Monthly bills with ILLUSTRATIVE Indian tariff slabs (Rs/unit) x state multiplier
c = sp.read.parquet(CUR_READINGS)
mult = {"Karnataka": 1.05, "Maharashtra": 1.20, "Tamil Nadu": 0.95, "Telangana": 1.00, "Delhi": 1.10,
        "Uttar Pradesh": 1.00, "Gujarat": 0.90, "West Bengal": 1.05, "Rajasthan": 1.10,
        "Punjab": 1.00, "Kerala": 0.95, "Bihar": 0.90}
mult_col = F.create_map([x for k, v in mult.items() for x in (F.lit(k), F.lit(v))])[F.col("state")]
m = (c.groupBy("meter_id", "state", "discom", "category", "month")
       .agg(F.round(F.sum("kwh"), 2).alias("units_kwh"), F.count("*").alias("days_billed")))
u = F.col("units_kwh")
energy = (F.when(F.col("category") == "Domestic",
                 80 + 4.5 * F.least(u, F.lit(100.0)) + 6.5 * F.greatest(F.least(u, F.lit(200.0)) - 100, F.lit(0.0))
                 + 8.0 * F.greatest(u - 200, F.lit(0.0)))
           .when(F.col("category") == "Commercial", 120 + 9.5 * u)
           .when(F.col("category") == "Industrial", 300 + 7.5 * u)
           .otherwise(2.0 * u))
bills = (m.withColumn("amount_inr", F.round(energy * mult_col, 2))
          .withColumn("bill_id", F.concat_ws("-", F.lit("B"), F.col("month"), F.col("meter_id")))
          .select("bill_id", "meter_id", "state", "discom", "category", "month", "units_kwh",
                  "days_billed", "amount_inr"))
bills.write.mode("overwrite").parquet(CUR_BILLS)
report["bills"] = sp.read.parquet(CUR_BILLS).count()
report["etl_seconds"] = round(time.time() - t0, 1)

print(json.dumps(report, indent=2))
json.dump(report, open("results/02_etl_report.json", "w"), indent=2)
