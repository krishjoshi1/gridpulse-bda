"""
GridPulse AI - Step 6: Spark analytics on curated HDFS Parquet
  A) Re-run the MongoDB queries in Spark SQL and CROSS-CHECK the answers (correctness proof)
  B) Feature engineering (GridPulse report: rolling volatility, peak/off-peak, weekend/weekday ...)
  C) Imbalance-aware Random Forest (class weights) and comparison with the Q6 rule
"""
import json, time
from pyspark.sql import functions as F, Window as W
from pyspark.ml import Pipeline
from pyspark.ml.feature import VectorAssembler, StringIndexer, OneHotEncoder
from pyspark.ml.classification import RandomForestClassifier
from pyspark.ml.evaluation import BinaryClassificationEvaluator
from common import *

sp = spark("GridPulse-Analytics", cores=4, mem="2g")
mongo_res = json.load(open("results/05_mongo_queries.json"))
OUT = {}
rd = sp.read.parquet(CUR_READINGS).cache()
bills = sp.read.parquet(CUR_BILLS).cache()
meters = sp.read.parquet(CUR_METERS)
bills.createOrReplaceTempView("bills"); rd.createOrReplaceTempView("readings"); meters.createOrReplaceTempView("meters")
OUT["rows"] = {"readings": rd.count(), "bills": bills.count(), "meters": meters.count()}

# ------------------------------------------------------------------ A) cross-check vs MongoDB
chk = []
q1 = sp.sql("SELECT category, ROUND(SUM(amount_inr)) AS total_revenue_inr, COUNT(*) bills FROM bills GROUP BY category ORDER BY 2 DESC").collect()
m1 = {r["category"]: r["total_revenue_inr"] for r in mongo_res["Q1"]["rows"]}
chk.append(("Q1 revenue per category", all(abs(r["total_revenue_inr"] - m1[r["category"]]) <= 1 for r in q1),
            {r["category"]: r["total_revenue_inr"] for r in q1}))
q2 = sp.sql("""SELECT category, COUNT(*) n FROM (SELECT meter_id, FIRST(category) category, SUM(amount_inr) a FROM bills
               GROUP BY meter_id HAVING SUM(amount_inr) > 500000) GROUP BY category ORDER BY n DESC""").collect()
m2 = {r["category"]: r["high_value_meters"] for r in mongo_res["Q2b"]["rows"]}
chk.append(("Q2 high-value consumers (> Rs 5 lakh)", {r["category"]: r["n"] for r in q2} == m2, {r["category"]: r["n"] for r in q2}))
q3 = sp.sql("SELECT category FROM bills GROUP BY category ORDER BY SUM(amount_inr) DESC LIMIT 1").first()[0]
chk.append(("Q3 top category", q3 == mongo_res["Q3"]["rows"][0]["_id"], q3))
q4 = sp.sql("""SELECT state, ROUND(SUM(amount_inr)) rev FROM bills WHERE category='Commercial'
               GROUP BY state ORDER BY rev DESC LIMIT 5""").collect()
chk.append(("Q4 Commercial revenue by state (top-5)", [(r["state"], r["rev"]) for r in q4] ==
            [(r["state"], r["revenue_inr"]) for r in mongo_res["Q4"]["rows"]], [(r["state"], r["rev"]) for r in q4][:3]))

BASE_END, REC_START, CUT = "2025-04-01", "2025-10-01", 0.70
per_meter = (rd.filter((F.col("reading_date") < BASE_END) | (F.col("reading_date") >= REC_START))
             .groupBy("meter_id", "state", "category")
             .agg(F.avg(F.when(F.col("reading_date") < BASE_END, F.col("kwh"))).alias("base_avg"),
                  F.avg(F.when(F.col("reading_date") >= REC_START, F.col("kwh"))).alias("recent_avg"))
             .withColumn("ratio", F.col("recent_avg") / F.col("base_avg")))
peer = per_meter.groupBy("state", "category").agg(F.expr("percentile_approx(ratio, 0.5, 10000)").alias("peer_median"))
rule = (per_meter.join(peer, ["state", "category"]).withColumn("rel", F.col("ratio") / F.col("peer_median"))
        .withColumn("flag", (F.col("rel") < CUT).cast("int")).join(meters.select("meter_id", "label_theft"), "meter_id"))
cm = {(r["flag"], r["label_theft"]): r["n"] for r in rule.groupBy("flag", "label_theft").agg(F.count("*").alias("n")).collect()}
TP, FP, FN, TN = cm.get((1, 1), 0), cm.get((1, 0), 0), cm.get((0, 1), 0), cm.get((0, 0), 0)
mm = mongo_res["Q6_metrics"]
chk.append(("Q6 NTL rule confusion matrix", abs(TP - mm["TP"]) <= 3 and abs(FP - mm["FP"]) <= 5,
            {"Spark": [TP, FP, FN, TN], "MongoDB": [mm["TP"], mm["FP"], mm["FN"], mm["TN"]]}))
OUT["cross_check"] = [{"query": a, "match": bool(b), "spark_result": c} for a, b, c in chk]
for a, b, c in chk: print("CROSS-CHECK", "PASS" if b else "DIFF", a, c, flush=True)

# ------------------------------------------------------------------ B) feature engineering
t = time.time()
w7 = W.partitionBy("meter_id").orderBy("reading_date").rowsBetween(-6, 0)
x = (rd.select("meter_id", "reading_date", "kwh", "peak_kwh", "offpeak_kwh", "tamper_event")
       .withColumn("vol7", F.stddev("kwh").over(w7) / F.avg("kwh").over(w7))               # rolling 7-day volatility
       .withColumn("is_base", F.col("reading_date") < BASE_END)
       .withColumn("is_recent", F.col("reading_date") >= REC_START)
       .withColumn("is_last30", F.col("reading_date") >= "2025-12-02")
       .withColumn("weekend", F.dayofweek("reading_date").isin(1, 7)))
feat = (x.groupBy("meter_id").agg(
    F.avg(F.when(F.col("is_base"), F.col("kwh"))).alias("base_avg"),
    F.avg(F.when(F.col("is_recent"), F.col("kwh"))).alias("recent_avg"),
    F.avg(F.when(F.col("is_last30"), F.col("kwh"))).alias("last30_avg"),
    F.stddev(F.when(F.col("is_last30"), F.col("kwh"))).alias("last30_std"),
    (F.sum(F.when(F.col("is_base"), F.col("peak_kwh"))) / F.sum(F.when(F.col("is_base"), F.col("offpeak_kwh")))).alias("base_peak_ratio"),
    (F.sum(F.when(F.col("is_recent"), F.col("peak_kwh"))) / F.sum(F.when(F.col("is_recent"), F.col("offpeak_kwh")))).alias("recent_peak_ratio"),
    (F.avg(F.when(F.col("is_recent") & F.col("weekend"), F.col("kwh"))) /
     F.avg(F.when(F.col("is_recent") & ~F.col("weekend"), F.col("kwh")))).alias("weekend_weekday_ratio"),
    F.sum(F.when(F.col("is_recent"), F.col("tamper_event"))).alias("tamper_events_90d"),
    F.avg(F.when(F.col("is_recent"), F.col("vol7"))).alias("vol7_recent"),
    F.avg(F.when(F.col("is_base"), F.col("vol7"))).alias("vol7_base")))
low = (x.join(feat.select("meter_id", "base_avg"), "meter_id").filter("is_recent")
        .groupBy("meter_id").agg(F.avg((F.col("kwh") < 0.25 * F.col("base_avg")).cast("int")).alias("low_day_frac")))
feat = (feat.join(low, "meter_id").join(meters.select("meter_id", "state", "category", "sanctioned_load_kw", "label_theft"), "meter_id")
        .withColumn("ratio_90", F.col("recent_avg") / F.col("base_avg"))
        .withColumn("ratio_30", F.col("last30_avg") / F.col("base_avg"))
        .withColumn("cv_last30", F.col("last30_std") / F.col("last30_avg"))
        .withColumn("peak_ratio_change", F.col("recent_peak_ratio") / F.col("base_peak_ratio"))
        .withColumn("vol_change", F.col("vol7_recent") / F.col("vol7_base")))
pm = feat.groupBy("state", "category").agg(F.expr("percentile_approx(ratio_90, 0.5, 10000)").alias("peer_med90"),
                                           F.expr("percentile_approx(ratio_30, 0.5, 10000)").alias("peer_med30"))
feat = (feat.join(pm, ["state", "category"]).withColumn("rel_ratio_90", F.col("ratio_90") / F.col("peer_med90"))
        .withColumn("rel_ratio_30", F.col("ratio_30") / F.col("peer_med30")).fillna(0).cache())
feat.write.mode("overwrite").parquet(f"{HDFS}/gridpulse/analytics/meter_features")
OUT["feature_rows"] = feat.count(); OUT["feature_seconds"] = round(time.time() - t, 1)
print("features:", OUT["feature_rows"], OUT["feature_seconds"], "s", flush=True)

# ------------------------------------------------------------------ C) model with class weights
NUM = ["rel_ratio_90", "rel_ratio_30", "ratio_90", "cv_last30", "peak_ratio_change", "weekend_weekday_ratio",
       "tamper_events_90d", "vol7_recent", "vol_change", "low_day_frac", "sanctioned_load_kw"]
neg, pos = feat.filter("label_theft = 0").count(), feat.filter("label_theft = 1").count()
feat = feat.withColumn("label", F.col("label_theft").cast("double")).withColumn("w", F.when(F.col("label") == 1, neg / pos).otherwise(1.0))
train, test = feat.randomSplit([0.7, 0.3], seed=42)
pipe = Pipeline(stages=[StringIndexer(inputCol="category", outputCol="cat_i"), OneHotEncoder(inputCols=["cat_i"], outputCols=["cat_v"]),
                        VectorAssembler(inputCols=NUM + ["cat_v"], outputCol="features"),
                        RandomForestClassifier(labelCol="label", featuresCol="features", weightCol="w", numTrees=120, maxDepth=8, seed=42)])
t = time.time(); model = pipe.fit(train); pred = model.transform(test).cache()
auc = BinaryClassificationEvaluator(labelCol="label", metricName="areaUnderROC").evaluate(pred)
pr = BinaryClassificationEvaluator(labelCol="label", metricName="areaUnderPR").evaluate(pred)


def prf(df, col):
    c = {(r[col], r["label"]): r["n"] for r in df.groupBy(col, "label").agg(F.count("*").alias("n")).collect()}
    tp, fp, fn, tn = c.get((1.0, 1.0), 0), c.get((1.0, 0.0), 0), c.get((0.0, 1.0), 0), c.get((0.0, 0.0), 0)
    p = tp / max(tp + fp, 1); r = tp / max(tp + fn, 1)
    return {"TP": tp, "FP": fp, "FN": fn, "TN": tn, "precision": round(p, 3), "recall": round(r, 3),
            "f1": round(2 * p * r / max(p + r, 1e-9), 3), "accuracy": round((tp + tn) / (tp + fp + fn + tn), 4)}


pred = pred.withColumn("rule_flag", (F.col("rel_ratio_90") < CUT).cast("double"))
OUT["model"] = {"test_meters": pred.count(), "test_theft": pred.filter("label=1").count(), "auc_roc": round(auc, 4), "auc_pr": round(pr, 4),
                "random_forest": prf(pred, "prediction"), "q6_rule_same_test_set": prf(pred, "rule_flag"),
                "train_seconds": round(time.time() - t, 1), "class_weight_for_theft": round(neg / pos, 1)}
rf = model.stages[-1]
names = NUM + ["cat_domestic", "cat_commercial", "cat_industrial"]
imp = sorted(zip(names[:len(NUM)], rf.featureImportances.toArray()[:len(NUM)]), key=lambda z: -z[1])
OUT["model"]["feature_importance"] = [(n, round(float(v), 3)) for n, v in imp]
print(json.dumps(OUT["model"], indent=2), flush=True)
json.dump(OUT, open("results/06_spark_analytics.json", "w"), indent=2, default=str)
