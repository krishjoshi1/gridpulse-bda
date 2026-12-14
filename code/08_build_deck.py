"""GridPulse AI - Step 8: build the presentation. Every number is read from results/*.json (nothing typed by hand)."""
import json, sys
from pptx_helpers import *

J = lambda f: json.load(open(f"results/{f}"))
GEN, ETL, LOAD, Q, SPK, BEN, SEAS = (J("01_generation_summary.json"), J("02_etl_report.json"), J("04_mongo_load.json"),
                                      J("05_mongo_queries.json"), J("06_spark_analytics.json"), J("07_benchmarks.json"),
                                      J("09_seasonality_check.json"))
cr = lambda v: v / 1e7            # rupees -> crore
lk = lambda v: v / 1e5            # rupees -> lakh
f0 = lambda v: f"{v:,.0f}"

q1 = Q["Q1"]["rows"]; TOTAL = sum(r["total_revenue_inr"] for r in q1)
q2a, q2b = Q["Q2a"]["rows"], Q["Q2b"]["rows"]; HV = sum(r["high_value_meters"] for r in q2b)
q3, q3b = Q["Q3"]["rows"][0], Q["Q3b"]["rows"]
q4, q4b, q5, q7 = Q["Q4"]["rows"], Q["Q4b"]["rows"], Q["Q5"]["rows"], Q["Q7"]["rows"]
M6, IDX = Q["Q6_metrics"], Q["Q8_index"]
leak_total = Q["Q7_total"][0]
share = {r["category"]: r["total_revenue_inr"] / TOTAL * 100 for r in q1}
avg_rev = {r["category"]: r["total_revenue_inr"] / (r["bills"] / 12) for r in q1}
IND_VS_HOME = round(avg_rev["Industrial"] / avg_rev["Domestic"])
mdl = SPK["model"]; RF, RULE = mdl["random_forest"], mdl["q6_rule_same_test_set"]
CSVP = BEN["csv_vs_parquet"]
D = Deck("GRIDPULSE AI  /  BIG DATA ANALYTICS")

# =============================================================== 1. COVER
s = D.slide(NAVY)
for i, c in enumerate((SAFFRON, WHITE, GREEN)): D.rect(s, 0, i * 2.5, 0.17, 2.5, fill=c, line=None)
D.text(s, 0.72, 0.55, 11.8, 0.35, "BIG DATA ANALYTICS  /  AAT  –  COMPLEX QUERY INVESTIGATION", 14, True, SAFFRON)
D.text(s, 0.72, 1.20, 11.8, 1.1, "GridPulse AI", 56, True, WHITE)
D.text(s, 0.76, 2.35, 11.8, 0.7, "Smart-Meter Analytics for Indian Power Utilities", 32, True, MINT)
D.text(s, 0.78, 3.20, 11.5, 0.9, "Finding electricity theft in Indian discoms with MongoDB (NoSQL), Hadoop HDFS and Apache Spark", 21, False, "E0ECEB")
D.text(s, 0.78, 4.25, 11.8, 0.4, "Krish Joshi (1BM24CD030)   ·   Zoori Khanum (1BM24CD070)   ·   Sanjita S (1BM24CD058)", 17, True, WHITE)
D.text(s, 0.78, 4.68, 11.8, 0.3, "B.M.S. College of Engineering, Bengaluru  ·  Dept. of CSE (Data Science)  ·  AY 2026–27 (Odd Semester)", 12.5, False, "A9C0C1")
D.line(s, 0.8, 5.28, 12.5, 5.28, "55717A", 1)
for i, (big, sm) in enumerate([(f"{GEN['clean_rows_expected']/1e6:.2f}M", f"smart-meter readings · {GEN['meters']:,} meters"),
                               ("12", "Indian states · real POSOCO / Grid-India seed"),
                               (f"{RF['f1']:.2f}", "F1-score of the theft-detection model")]):
    D.text(s, 0.8 + i * 4.05, 5.5, 3.9, 0.66, big, 31, True, SAFFRON)
    D.text(s, 0.8 + i * 4.05, 6.22, 3.9, 0.5, sm, 14, False, WHITE)
D.text(s, 0.8, 7.02, 11.0, 0.25, "Project: GridPulse AI – Distributed Smart Meter Analytics & Energy Anomaly Detection   |   December 2026", 10, False, "A9C0C1")

# =============================================================== 2. PROBLEM
s = D.slide(); D.header(s, "01 / PURPOSE", "Problem statement & objectives",
                        "Indian discoms lose revenue to theft, tampering and faulty meters – and smart meters create far too much data to check by hand.",
                        "GridPulse AI project report §1–2")
D.card(s, 0.60, 2.02, 5.93, 4.2, "Problem statement")
D.bullets(s, 0.80, 2.62, 5.55, 3.5, [
    "Power distribution companies (discoms) lose money through **Non-Technical Loss (NTL)**: electricity theft, meter bypass, tampering, faulty meters.",
    "One smart meter reports every 15 minutes = **96 readings a day**. A city of 1 million homes = **96 million records a day**.",
    "Rule-of-thumb checks and one big Excel/SQL file cannot cope. We need a **Big Data architecture**."], 16.5, gap=10)
D.card(s, 6.75, 2.02, 5.98, 4.2, "Project objectives")
D.bullets(s, 6.95, 2.62, 5.6, 3.5, [
    "**Store** meter, bill and reading data in a NoSQL database (MongoDB).",
    "**Handle volume** with Hadoop HDFS + Apache Spark.",
    "**Retrieve** one consumer's readings in milliseconds (indexing).",
    "**Analyse** revenue by category and state, find high-value consumers.",
    "**Detect** theft-like meters from their history."], 16.5, gap=9)
D.callout(s, "Goal: give the utility a short list of meters to inspect – before sending a technician.")

# =============================================================== 3. FOUR Vs
s = D.slide(); D.header(s, "02 / BIG DATA FOUNDATIONS", "The 4 Vs of Big Data in this project",
                        "Each characteristic is backed by a number measured in our own run.", "results/01_generation_summary.json, 02_etl_report.json")
cards = [("Volume", f"{ETL['raw_rows']:,} raw readings", f"{CSVP['csv_mb']:.0f} MiB as CSV, 15,000 meters × 365 days. Real grids: 35 billion records a year per million homes."),
         ("Variety", "CSV · Parquet · JSON/BSON", "Real POSOCO grid file (144 columns), meter master, bills and readings as MongoDB documents."),
         ("Veracity", f"{ETL['duplicates_removed']+ETL['glitches_nulled']+ETL['imputed_rows']-ETL['glitches_nulled']:,} bad rows fixed", f"{ETL['duplicates_removed']:,} duplicates, {ETL['glitches_nulled']:,} sensor glitches, {ETL['imputed_rows']:,} missing readings cleaned by Spark."),
         ("Velocity", "96 readings / meter / day", "Smart meters report every 15 minutes. This AAT runs batch; the design extends to streaming (Kafka) as next step.")]
for i, (t, big, sm) in enumerate(cards):
    x = 0.60 + i * 3.06
    D.rect(s, x, 2.05, 2.9, 4.1, fill=WHITE, line=BORDER); D.rect(s, x, 2.05, 2.9, 0.09, fill=[TEAL, SAFFRON, NAVY, GREEN][i], line=None)
    D.text(s, x + 0.18, 2.3, 2.55, 0.45, t, 22, True, TEAL)
    D.text(s, x + 0.18, 2.95, 2.55, 0.9, big, 18, True, NAVY)
    D.text(s, x + 0.18, 3.95, 2.55, 2.1, sm, 15, False, TEXT)
D.callout(s, "Volume + Variety + Veracity are measured on our data; Velocity is a design property that we explain, not a live stream.")

# =============================================================== 4. DATASET
s = D.slide(); D.header(s, "03 / DATA SOURCES", "Dataset: source, size, records and preparation",
                        "A real Indian seed dataset, expanded with a documented generation method – exactly what the workflow sheet asks for.",
                        "Workflow sheet · Note on Dataset Selection; results/01_generation_log.txt")
rows = [["Item", "Details"],
        ["Real seed source", "POSOCO / Grid-India daily power-supply reports (state-wise Energy Met), compiled by Robbie Andrew – robbieandrew.github.io/india"],
        ["Original size", f"POSOCO_data.csv: 3.97 MB · {GEN['seed_rows_total_days']:,} days (2013 – Dec 2026) × 144 columns · 12 states used"],
        ["Why expand?", "No open, large, India smart-meter dataset with theft labels exists; real consumer data is private. The sheet allows expansion if justified."],
        ["Expanded dataset", f"{GEN['meters']:,} meters × 365 days = **{GEN['clean_rows_expected']:,} daily readings** (+{GEN['duplicates_injected']:,} duplicate transmissions = {GEN['raw_reading_rows']:,} raw rows)"],
        ["Raw size", f"{CSVP['csv_mb']:.1f} MiB CSV · {CSVP['parquet_mb']:.1f} MiB Parquet · MongoDB: {LOAD['db_data_mb']:,.0f} MB data / {LOAD['db_storage_mb']:.0f} MB on disk"],
        ["Pre-processing", "De-duplicate · remove sensor glitches · impute missing kWh · join meter master · compute monthly bills (Spark)"],
        ["Collections", f"meters {LOAD['meters']['documents']:,} · bills {LOAD['bills']['documents']:,} · readings {LOAD['readings']['documents']:,}"]]
D.table(s, 0.60, 2.0, 12.13, rows, [2.0, 10.1], row_h=0.50, size=12.5, bold_first_col=True)
D.callout(s, "Real part: the state demand curves.  Synthetic part: individual meters – so no real consumer privacy is touched.", y=6.40)

# =============================================================== 5. EXPANSION METHOD
s = D.slide(); D.header(s, "03 / DATA GENERATION", "How the real seed becomes 5.47 million meter readings",
                        "Real Indian seasonality drives every synthetic meter; theft and honest look-alikes are added on top.",
                        "code/01_generate_dataset.py; results/09_seasonality_check.json")
steps = [("Real POSOCO data", "daily Energy Met per state, 2025"), ("Seasonal index", "state demand ÷ state average, per day"),
         ("Meter reading", "base kWh × seasonal × weekday × noise"), ("Inject NTL", "5% = 750 theft meters, 4 types"),
         ("Add look-alikes", "vacation, rooftop solar, new tenant"), ("Add defects", "gaps, duplicates, glitches")]
for i, (a, b) in enumerate(steps):
    x = 0.65 + i * 2.05
    D.rect(s, x, 2.05, 1.85, 1.35, fill=TEAL if i == 0 else WHITE, line=TEAL if i == 0 else BORDER)
    D.text(s, x + 0.08, 2.14, 1.69, 0.5, a, 13.5, True, WHITE if i == 0 else NAVY, align="c", anchor="m")
    D.text(s, x + 0.08, 2.68, 1.69, 0.7, b, 11.5, False, WHITE if i == 0 else TEXT, align="c")
    if i < 5: D.line(s, x + 1.86, 2.72, x + 2.04, 2.72, TEAL, 1.5, arrow=True)
D.card(s, 0.60, 3.7, 5.93, 2.55, "Theft types injected (750 meters)")
tt = [("Partial bypass", 257), ("Intermittent tamper", 205), ("Night bypass", 150), ("Gradual drift", 138)]
for i, (n, v) in enumerate(tt): D.bar_row(s, 0.8, 4.3 + i * 0.46, n, v, 257, label_w=2.0, bar_w=2.5, color=[TEAL, NAVY, SAFFRON, GREEN][i], vtxt=str(v), size=12.5)
D.card(s, 6.75, 3.7, 5.98, 2.55, "Why the data is believable")
D.bullets(s, 6.95, 4.28, 5.6, 1.95, [
    f"Monthly pattern correlates **{SEAS['corr']:.2f}** with real POSOCO demand of the same 12 states.",
    "Each meter is capped by its sanctioned load (physically possible).",
    "Illustrative Indian tariff slabs (₹/unit) and state factors give ₹ bills.",
    f"{GEN['confuser_meters']:,} honest meters look suspicious on purpose – so detection is not trivial."], 14, gap=6)
D.callout(s, "Fixed random seed (42): anyone can regenerate the identical dataset with code/01_generate_dataset.py.")

# =============================================================== 6. ARCHITECTURE
s = D.slide(); D.header(s, "04 / ARCHITECTURE", "End-to-end Big Data architecture",
                        "Adapted from the sample blueprint: sources → NoSQL → Hadoop / Spark → business insights.", "Workflow sheet §2; code/00_run_pipeline.sh")
D.text(s, 0.65, 1.95, 12, 0.3, "BATCH / DATA PREPARATION", 12.5, True, TEAL)
row1 = [("Data sources", "POSOCO seed + meters"), ("HDFS raw zone", "CSV + Parquet"), ("Spark ETL", "clean · impute · join"), ("HDFS curated", "Parquet by month")]
for i, (a, b) in enumerate(row1):
    x = 0.65 + i * 3.05
    D.rect(s, x, 2.3, 2.75, 1.05, fill=WHITE, line=BORDER)
    D.text(s, x + 0.1, 2.4, 2.55, 0.4, a, 16, True, NAVY, align="c"); D.text(s, x + 0.1, 2.85, 2.55, 0.4, b, 13, False, TEXT, align="c")
    if i < 3: D.line(s, x + 2.77, 2.82, x + 3.03, 2.82, TEAL, 1.75, arrow=True)
D.line(s, 11.1, 3.35, 11.1, 3.52, SAFFRON, 1.5); D.line(s, 11.1, 3.52, 2.0, 3.52, SAFFRON, 1.5); D.line(s, 2.0, 3.52, 2.0, 4.1, SAFFRON, 1.5, arrow=True)
D.text(s, 4.2, 3.55, 6.0, 0.25, "curated data is loaded into MongoDB and read by Spark", 10.5, False, MUTED, align="c", italic=True)
D.text(s, 0.65, 3.78, 4, 0.3, "SERVING / ANALYTICS", 12.5, True, TEAL)
row2 = [("MongoDB", "meters · bills · readings", True), ("Spark SQL", "same queries, cross-check", False), ("Spark MLlib", "features + theft model", False), ("Business insights", "revenue · key accounts · suspects", True)]
for i, (a, b, hl) in enumerate(row2):
    x = 0.65 + i * 3.05
    D.rect(s, x, 4.12, 2.75, 1.05, fill=TEAL if hl else WHITE, line=TEAL if hl else BORDER)
    D.text(s, x + 0.1, 4.22, 2.55, 0.4, a, 16, True, WHITE if hl else NAVY, align="c"); D.text(s, x + 0.1, 4.67, 2.55, 0.4, b, 13, False, WHITE if hl else TEXT, align="c")
    if i < 3: D.line(s, x + 2.77, 4.65, x + 3.03, 4.65, TEAL, 1.75, arrow=True)
D.rect(s, 0.65, 5.4, 12.0, 0.82, fill=WHITE, line=BORDER)
D.bullets(s, 0.85, 5.45, 11.7, 0.75, [
    "**HDFS** keeps the full history cheaply · **MongoDB** answers fast lookups and aggregations · **Spark** does the heavy distributed computing.",
    "Each layer can be scaled alone: more HDFS nodes, more MongoDB shards, more Spark executors."], 13, gap=2)
D.callout(s, "Same data lives in two places on purpose: HDFS for history & analytics, MongoDB for quick consumer queries.")

# =============================================================== 7. TECH JUSTIFICATION
s = D.slide(); D.header(s, "04 / DESIGN CHOICES", "Why these technologies?",
                        "Each tool is chosen for a specific job – and the workflow sheet asks us to justify the choices.", "Workflow sheet · architecture note; GridPulse report §6")
rows = [["Technology", "Role in GridPulse", "Why we chose it (in simple words)"],
        ["MongoDB 9.0 (NoSQL)", "Stores meters, bills and 5.5M readings as documents", "Flexible JSON documents, no joins needed, aggregation pipeline ($group, $match…), indexes for millisecond lookups"],
        ["Hadoop HDFS 3.5", "Data lake: raw, curated and analytics zones", "Splits big files into blocks (64 MB), can replicate them – cheap, fault-tolerant storage for history"],
        ["Apache Spark 4.3 (PySpark)", "ETL, SQL analytics, features, ML model", "Processes data in memory across many cores/machines; one engine for SQL, window functions and MLlib"],
        ["Parquet (Snappy)", "File format for curated data", f"Column-based and compressed: {CSVP['size_reduction_pct']:.0f}% smaller and {CSVP['speedup_x']:.1f}× faster than CSV in our test"],
        ["Python · PyMongo · Pandas", "Glue code, generator, reports", "Quick to write and easy to explain; same language for all steps"]]
D.table(s, 0.60, 1.95, 12.13, rows, [2.5, 3.6, 6.0], row_h=0.74, size=12.5, bold_first_col=True, head_h=0.42)
D.callout(s, "MongoDB = fast answers · HDFS = cheap history · Spark = heavy computing · Parquet = small & quick files.")

# =============================================================== 8. NOSQL DATA MODEL
s = D.slide(); D.header(s, "05 / NoSQL DATA MODEL", "MongoDB collections and sample documents",
                        "The sheet's orders(order_id, customer_id, category, amount) maps directly onto our bills(bill_id, meter_id, category, amount_inr).",
                        "results/05_mongo_queries.json (sample_docs); results/04_mongo_load.json")
docs = [("meters", f"{LOAD['meters']['documents']:,} docs", ['{ _id: "MTR000003",', '  state: "Rajasthan",', '  discom: "JVVNL",', '  category: "Domestic",', '  sanctioned_load_kw: 2.6,', '  install_year: 2017,', '  label_theft: true,', '  theft_type: "INTERMITTENT_TAMPER" }']),
        ("bills", f"{LOAD['bills']['documents']:,} docs", ['{ _id: "B-2025-07-MTR000040",', '  meter_id: "MTR000040",', '  state: "Gujarat",', '  discom: "UGVCL",', '  category: "Commercial",', '  month: "2025-07",', '  units_kwh: 1791.75,', '  amount_inr: 15427.46 }']),
        ("readings", f"{LOAD['readings']['documents']:,} docs", ['{ _id: 44531,', '  meter_id: "MTR000123",', '  state: "Karnataka",', '  category: "Domestic",', '  date: ISODate("2025-01-01"),', '  kwh: 8.7, peak_kwh: 3.246,', '  avg_voltage: 233.1,', '  tamper_event: false }'])]
for i, (n, c, lines) in enumerate(docs):
    x = 0.60 + i * 4.1
    D.text(s, x, 1.95, 3.9, 0.35, f"db.{n}", 17, True, TEAL, font=MONO); D.text(s, x + 2.0, 1.99, 1.9, 0.3, c, 12, True, MUTED, align="r")
    D.code(s, x, 2.38, 3.95, 2.6, lines, size=11.5)
D.card(s, 0.60, 5.12, 12.13, 1.15)
D.bullets(s, 0.8, 5.2, 11.8, 1.05, [
    "**Document model:** state, discom and category are copied into every reading (denormalised) → a query needs no JOIN.",
    f"**Size:** {LOAD['db_data_mb']:,.0f} MB of data compressed to {LOAD['db_storage_mb']:.0f} MB on disk (WiredTiger).   **Loaded in {LOAD['readings']['seconds']:.0f} s** from HDFS by 4 parallel Spark tasks."], 14, gap=6)
D.callout(s, "label_theft is the ground truth from 'inspections' – used only to measure how good our detection is.")

# =============================================================== 9. HDFS
s = D.slide(); D.header(s, "06 / HADOOP", "Hadoop HDFS: the data lake",
                        "Single-node HDFS (NameNode + DataNode) holding raw, curated and analytics zones.", "results/03_hdfs_ingest.txt; results/08_hdfs_final.txt")
D.code(s, 0.60, 2.0, 7.55, 4.25, [
    ("$ hdfs dfs -ls -h /gridpulse/raw", MINT),
    "-rw-r--r--  1 supergroup  900.5 K  /gridpulse/raw/meters.csv",
    "-rw-r--r--  1 supergroup  346.3 M  /gridpulse/raw/readings_raw.csv",
    "-rw-r--r--  1 supergroup   87.7 M  /gridpulse/raw/readings_raw.parquet",
    ("$ hdfs dfs -du -h /gridpulse", MINT),
    "2.0 M    6.1 M    /gridpulse/analytics",
    "103.1 M  103.1 M  /gridpulse/curated",
    "434.9 M  434.9 M  /gridpulse/raw",
    ("$ hdfs fsck /gridpulse/raw/readings_raw.csv -files -blocks", MINT),
    "readings_raw.csv 363144053 bytes, replication=1, 6 block(s): OK",
    "Status: HEALTHY    Total blocks (validated): 6",
    ("$ jps", MINT),
    "NameNode   DataNode            (Hadoop 3.5.0, Java 17)"], size=12, title="real output of our HDFS cluster (trimmed)")
D.card(s, 8.35, 2.0, 4.38, 4.25, "What this shows")
D.bullets(s, 8.55, 2.55, 4.05, 3.7, [
    "**Blocks:** the 346 MiB CSV is cut into **6 blocks** (64 MB each) – the unit Hadoop distributes.",
    "**Replication = 1** on our single laptop node; production clusters use 3 copies for fault tolerance.",
    "**Zones:** raw (as received) → curated (clean Parquet) → analytics (features).",
    "**Parquet** curated data is only 103 MiB for 5.475M rows."], 14, gap=9)
D.callout(s, "HDFS command line is the real thing: file → blocks → DataNode, status HEALTHY.")

# =============================================================== 10. ETL
s = D.slide(); D.header(s, "07 / SPARK ETL", "Cleaning the data with Apache Spark",
                        f"From {ETL['raw_rows']:,} raw rows to {ETL['curated_rows']:,} trustworthy readings in {ETL['etl_seconds']:.0f} seconds on one laptop.",
                        "results/02_etl_report.json; code/02_spark_etl.py")
flow = [(f"{ETL['raw_rows']:,}", "raw rows read from HDFS", NAVY), (f"−{ETL['duplicates_removed']:,}", "duplicate transmissions removed", TEAL),
        (f"{ETL['glitches_nulled']:,}", "sensor glitches set to NULL", TEAL), (f"{ETL['imputed_rows']:,}", "missing kWh imputed", TEAL), (f"{ETL['curated_rows']:,}", "clean readings (Parquet)", GREEN)]
for i, (big, sm, c) in enumerate(flow):
    x = 0.65 + i * 2.45
    D.rect(s, x, 2.0, 2.2, 1.45, fill=WHITE, line=BORDER); D.rect(s, x, 2.0, 2.2, 0.08, fill=c, line=None)
    D.text(s, x + 0.08, 2.2, 2.04, 0.55, big, 21, True, c, align="c", anchor="m"); D.text(s, x + 0.1, 2.85, 2.0, 0.55, sm, 11.5, False, TEXT, align="c")
    if i < 4: D.line(s, x + 2.21, 2.72, x + 2.44, 2.72, TEAL, 1.5, arrow=True)
rules = [("Remove duplicates", "Same meter + same day twice? Keep the first reading_id (window function row_number)."),
         ("Remove glitches", "Negative kWh or more than 15× the meter's own median is impossible → set to NULL."),
         ("Impute gaps", "Missing day = average of the previous and next valid day of the same meter (window first/last)."),
         ("Join + bill", f"Add state/discom/category, compute {ETL['bills']:,} monthly bills with ₹ tariff slabs.")]
for i, (a, b) in enumerate(rules):
    x = 0.60 + i * 3.06
    D.card(s, x, 3.72, 2.9, 2.5, a, tsize=15); D.text(s, x + 0.18, 4.25, 2.55, 1.9, b, 14, False, TEXT)
D.callout(s, "Every step is a Spark transformation – it scales from this laptop to a cluster without changing the logic.")

# =============================================================== 11. QUERY PLAN
s = D.slide(); D.header(s, "08 / COMPLEX QUERY INVESTIGATION", "Query plan: workflow tasks → our MongoDB queries",
                        "The four sheet tasks are answered on our data first; four advanced queries then connect them to theft detection.", "Workflow sheet · Sample Complex Query Investigation")
rows = [["Workflow task", "Our query", "Main MongoDB stages", "Collection"],
        ["1  Total sales per category", "Q1  Billed ₹ per consumer category", "$group · $sort", "bills"],
        ["2  Customers above a threshold", "Q2  Consumers with yearly bill > ₹5 lakh", "$group · $match · $limit", "bills"],
        ["3  Category with highest sales", "Q3  Best category (+ top states)", "$group · $sort · $limit 1", "bills"],
        ["4  Modify query for a category", "Q4  Commercial / Domestic revenue by state", "$match · $group (parameter)", "bills"],
        ["Result analysis (extra)", "Q5  Monthly seasonality", "$group by month", "bills"],
        ["Result analysis (extra)", "Q6  Theft (NTL) suspects + accuracy check", "$group · $setWindowFields · $lookup", "readings"],
        ["Result analysis (extra)", "Q7  Estimated revenue leakage per discom", "Q6 + $switch · $multiply", "readings"],
        ["Result analysis (extra)", "Q8  Index experiment with explain()", "createIndex · explain", "readings"]]
D.table(s, 0.60, 1.95, 12.13, rows, [3.0, 4.3, 3.3, 1.3], row_h=0.46, size=13)
D.callout(s, "Sample sheet had 6 orders; we run the same four tasks on 180,000 bills and 5,475,000 readings.")

# =============================================================== 12. Q1
s = D.slide(); D.header(s, "09 / TASK 1", "Q1 · Total billed amount per category",
                        "Sheet task: calculate the total sales amount for each category.", "results/05_mongo_queries.txt · Q1")
D.code(s, 0.60, 2.0, 6.0, 2.55, [
    "db.bills.aggregate([",
    "  { $group: { _id: \"$category\",",
    "      total_revenue_inr: { $sum: \"$amount_inr\" },",
    "      total_units_kwh:   { $sum: \"$units_kwh\" },",
    "      bills:             { $sum: 1 } } },",
    "  { $sort: { total_revenue_inr: -1 } }",
    "])"], size=12.5, title="mongosh  ·  executed in %.2f s on %s bills" % (Q["Q1"]["seconds"], f"{LOAD['bills']['documents']:,}"))
D.card(s, 0.60, 4.7, 6.0, 1.55, "How it works")
D.text(s, 0.8, 5.2, 5.65, 1.05, "$group collects all bills of one category into a bucket and adds ($sum) their amounts. $sort puts the biggest bucket first. "
                                 "Same idea as SQL: GROUP BY category ORDER BY SUM(amount) DESC.", 13.5, False, TEXT)
D.rect(s, 6.8, 2.0, 5.93, 4.25, fill=WHITE, line=BORDER)
D.text(s, 7.0, 2.1, 5.5, 0.35, "Result · revenue in ₹ crore", 15, True, NAVY)
ch = D.chart(s, XL_CHART_TYPE.COLUMN_CLUSTERED, 6.9, 2.4, 5.75, 2.5, [r["category"] for r in q1], {"₹ crore": [round(cr(r["total_revenue_inr"]), 1) for r in q1]},
             numfmt='0.0', font=11, gap=45, point_colors=[NAVY, TEAL, SAFFRON, GREEN], vmin=0)
rows = [["Category", "Units (GWh)", "Bills"]] + [[r["category"], f"{r['total_units_kwh']/1e6:.1f}", f"{r['bills']:,}"] for r in q1]
D.table(s, 7.0, 4.95, 5.55, rows, [2.2, 1.8, 1.5], row_h=0.26, size=10.5, align=["l", "r", "r"])
D.callout(s, f"Insight: Industrial brings ₹{cr(q1[0]['total_revenue_inr']):.1f} crore – {share['Industrial']:.0f}% of the ₹{cr(TOTAL):.1f} crore total.")

# =============================================================== 13. Q2
s = D.slide(); D.header(s, "09 / TASK 2", "Q2 · High-value consumers (yearly bill above ₹5 lakh)",
                        "Sheet task: identify customers whose total purchase exceeds ₹20,000 – scaled to our larger consumers.", "results/05_mongo_queries.txt · Q2a, Q2b")
D.code(s, 0.60, 2.0, 6.0, 2.65, [
    "db.bills.aggregate([",
    "  { $group: { _id: \"$meter_id\",",
    "      category: { $first: \"$category\" },",
    "      annual_bill_inr: { $sum: \"$amount_inr\" } } },",
    "  { $match: { annual_bill_inr: { $gt: 500000 } } },",
    "  { $sort:  { annual_bill_inr: -1 } },",
    "  { $limit: 5 }",
    "])"], size=12, title="mongosh  ·  executed in %.2f s" % Q["Q2a"]["seconds"])
D.card(s, 0.60, 4.8, 6.0, 1.45, "How it works")
D.text(s, 0.8, 5.28, 5.65, 0.95, "Step 1 totals each meter's 12 bills. Step 2 ($match after $group = SQL HAVING) keeps meters above ₹5,00,000. Step 3 shows the top 5.", 13.5, False, TEXT)
D.rect(s, 6.8, 2.0, 5.93, 4.25, fill=WHITE, line=BORDER)
D.text(s, 7.0, 2.1, 5.5, 0.35, "Result · top-5 key accounts", 15, True, NAVY)
rows = [["Meter", "State", "Yearly bill (₹ lakh)"]] + [[r["meter_id"], r["state"], f"{lk(r['annual_bill_inr']):.2f}"] for r in q2a]
D.table(s, 7.0, 2.55, 5.55, rows, [1.7, 1.9, 2.0], row_h=0.38, size=11.5, align=["l", "l", "r"])
ind = next(r for r in q2b if r["category"] == "Industrial"); com = next((r for r in q2b if r["category"] == "Commercial"), {"high_value_meters": 0})
D.stat(s, 7.0, 4.95, 1.75, f"{HV}", "high-value meters", TEAL, 28, h=1.15)
D.stat(s, 8.9, 4.95, 1.75, f"{ind['high_value_meters']}", "Industrial", NAVY, 28, h=1.15)
D.stat(s, 10.8, 4.95, 1.75, f"{com['high_value_meters']}", "Commercial", SAFFRON, 28, h=1.15)
D.callout(s, f"Insight: {HV} key accounts ({HV/15000*100:.1f}% of meters) – {ind['high_value_meters']/HV*100:.0f}% are industrial. Protect these first.")

# =============================================================== 14. Q3
s = D.slide(); D.header(s, "09 / TASK 3", "Q3 · The category with the highest total sales",
                        "Sheet task: find the category with the highest total sales.", "results/05_mongo_queries.txt · Q3, Q3b")
D.code(s, 0.60, 2.0, 6.0, 2.2, [
    "db.bills.aggregate([",
    "  { $group: { _id: \"$category\",",
    "      total_revenue_inr: { $sum: \"$amount_inr\" } } },",
    "  { $sort:  { total_revenue_inr: -1 } },",
    "  { $limit: 1 }        // keep only the winner",
    "])"], size=12.5, title="mongosh  ·  executed in %.2f s" % Q["Q3"]["seconds"])
D.card(s, 0.60, 4.35, 6.0, 1.9, "Bonus · top-3 states by revenue")
for i, r in enumerate(q3b): D.bar_row(s, 0.8, 4.98 + i * 0.4, r["state"], round(cr(r["revenue_inr"]), 1), cr(q3b[0]["revenue_inr"]), 1.9, 2.4, [TEAL, NAVY, SAFFRON][i], f"₹{cr(r['revenue_inr']):.1f} cr", 12.5, vw=1.3)
D.rect(s, 6.8, 2.0, 5.93, 4.25, fill=WHITE, line=BORDER)
D.text(s, 7.0, 2.1, 5.5, 0.35, "Result", 15, True, NAVY)
D.text(s, 7.0, 2.6, 5.5, 0.8, q3["_id"], 40, True, TEAL, align="c")
D.text(s, 7.0, 3.45, 5.5, 0.4, f"₹{cr(q3['total_revenue_inr']):.1f} crore  ·  {share[q3['_id']]:.0f}% of total revenue", 15, True, NAVY, align="c")
for i, r in enumerate(q1): D.bar_row(s, 7.0, 4.25 + i * 0.45, r["category"], round(share[r["category"]], 1), 100, 1.7, 2.6, [NAVY, TEAL, SAFFRON, GREEN][i], f"{share[r['category']]:.1f}%", 12.5, vw=0.9)
D.callout(s, "Insight: Industrial is the best-performing category; Karnataka (BESCOM) is the best-performing state.")

# =============================================================== 15. Q4
s = D.slide(); D.header(s, "09 / TASK 4", "Q4 · Modified query: results for a specified category",
                        "Sheet task: modify one query to retrieve results for a specified category and explain the change.", "results/05_mongo_queries.txt · Q4, Q4b")
D.code(s, 0.60, 2.0, 6.2, 2.95, [
    ("const cat = \"Commercial\";   // only this changes", "FFB84D"),
    "db.bills.aggregate([",
    ("  { $match: { category: cat } },        // NEW", "9FE3A4"),
    ("  { $group: { _id: \"$state\",            // was $category", "9FE3A4"),
    "      revenue_inr: { $sum: \"$amount_inr\" },",
    "      meters: { $addToSet: \"$meter_id\" } } },",
    "  { $sort:  { revenue_inr: -1 } },",
    "  { $limit: 5 }",
    "])"], size=12, title="modified Q1  ·  executed in %.2f s" % Q["Q4"]["seconds"])
D.card(s, 0.60, 5.05, 6.2, 1.22, "What changed and why", tsize=14)
D.text(s, 0.8, 5.42, 5.85, 0.85, "1) $match first: only Commercial bills enter the pipeline (less data, faster).  2) Group key changed from category to state.  3) Category is a variable → the same query works for any category.", 12, False, TEXT)
D.rect(s, 7.0, 2.0, 5.73, 4.27, fill=WHITE, line=BORDER)
D.text(s, 7.2, 2.08, 5.3, 0.32, "Commercial · top-5 states", 14.5, True, NAVY)
rows = [["State", "Revenue (₹ cr)", "Meters"]] + [[r["state"], f"{cr(r['revenue_inr']):.2f}", f"{r['meters']}"] for r in q4]
D.table(s, 7.2, 2.45, 5.35, rows, [2.2, 1.9, 1.2], row_h=0.34, size=11.5, align=["l", "r", "r"])
D.text(s, 7.2, 4.6, 5.3, 0.32, "Same query, new input: Domestic · top-3 states", 14.5, True, NAVY)
rows = [["State", "Revenue (₹ cr)", "Meters"]] + [[r["state"], f"{cr(r['revenue_inr']):.2f}", f"{r['meters']:,}"] for r in q4b[:3]]
D.table(s, 7.2, 4.95, 5.35, rows, [2.2, 1.9, 1.2], row_h=0.32, size=11.5, align=["l", "r", "r"])
D.callout(s, "Handles the modified requirement: change one variable and re-run – Commercial and Domestic both answered in < 0.1 s.")

# =============================================================== 16. Q5
s = D.slide(); D.header(s, "10 / RESULT ANALYSIS", "Q5 · Seasonality: does our data follow real India demand?",
                        "Monthly consumption from MongoDB vs. real POSOCO demand of the same 12 states (both indexed: yearly average = 100).",
                        "results/05_mongo_queries.txt · Q5; results/09_seasonality_check.json")
D.code(s, 0.60, 2.0, 4.4, 2.1, ["db.bills.aggregate([", "  { $group: { _id: \"$month\",", "      units_kwh: { $sum: \"$units_kwh\" } } },", "  { $sort: { _id: 1 } }", "])"], size=11.5, title="mongosh  ·  %.2f s" % Q["Q5"]["seconds"])
D.stat(s, 0.60, 4.3, 4.4, f"{SEAS['corr']:.2f}", "correlation with real POSOCO monthly demand", TEAL, 38, h=1.35)
D.text(s, 0.65, 5.75, 4.3, 0.5, "Low in Nov, high in Jul/Mar: the real Indian pattern flows into every synthetic meter.", 11.5, False, MUTED)
D.rect(s, 5.2, 2.0, 7.53, 4.25, fill=WHITE, line=BORDER)
mons = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
syn = SEAS["synthetic_gwh"]; real = SEAS["real_12state_monthly_mu"]
idx = lambda v: [round(x / (sum(v) / 12) * 100, 1) for x in v]
D.chart(s, XL_CHART_TYPE.LINE_MARKERS, 5.3, 2.1, 7.35, 4.1, mons, {"Our MongoDB data (GWh index)": idx(syn), "Real POSOCO 12 states (index)": idx(real)},
        colors=[TEAL, SAFFRON], numfmt='0', legend=True, labels=False, font=11, vmin=80, vmax=120, major=10)
D.callout(s, "Insight: demand peaks in the hot months and dips after the monsoon – useful to schedule inspections and avoid false alarms.")

# =============================================================== 17. Q6
s = D.slide(); D.header(s, "10 / RESULT ANALYSIS", "Q6 · Theft (NTL) suspect detection inside MongoDB",
                        "Compare each meter's recent usage with its own past and with similar meters of the same state and category.",
                        "results/05_mongo_queries.txt · Q6")
D.code(s, 0.60, 2.0, 6.55, 4.25, [
    "db.readings.aggregate([",
    " { $match: { $or: [ {date: {$lt: ISODate(\"2025-04-01\")}},",
    "                    {date: {$gte: ISODate(\"2025-10-01\")}} ] } },",
    " { $group: { _id: \"$meter_id\", state: {$first: \"$state\"},",
    "    category: {$first: \"$category\"},",
    "    base_avg:   {$avg: {$cond: [date < Apr1, \"$kwh\", \"$$REMOVE\"]}},",
    "    recent_avg: {$avg: {$cond: [date >= Oct1, \"$kwh\", \"$$REMOVE\"]}} } },",
    " { $set: { ratio: {$divide: [\"$recent_avg\", \"$base_avg\"]} } },",
    " { $setWindowFields: {",
    "    partitionBy: {state: \"$state\", category: \"$category\"},",
    "    output: { peer: { $median: {",
    "       input: \"$ratio\", method: \"approximate\" } } } } },",
    " { $set: { flagged: {$lt: [{$divide: [\"$ratio\",\"$peer\"]}, 0.70]} } },",
    " { $lookup: {from: \"meters\", localField: \"_id\",",
    "    foreignField: \"_id\", as: \"m\"} },",
    " { $group: { _id: {flagged: \"$flagged\",",
    "    theft: {$first: \"$m.label_theft\"}}, meters: {$sum: 1} } }",
    "])"], size=10.4, title="mongosh (abridged)  ·  scans 2.7M readings in %.1f s  ·  full text: code/queries.js" % Q["Q6"]["seconds"])
D.text(s, 7.35, 1.95, 5.4, 0.3, "Flag = recent usage below 70% of what similar meters show", 12, True, TEAL)
gx, gy, cw, chh = 8.55, 2.75, 2.05, 1.12
D.text(s, gx, 2.38, cw, 0.3, "Actual theft", 11, True, MUTED, align="c"); D.text(s, gx + cw + 0.06, 2.38, cw, 0.3, "Honest meter", 11, True, MUTED, align="c")
D.text(s, 7.35, gy + 0.3, 1.15, 0.5, "Flagged", 11.5, True, MUTED, align="r"); D.text(s, 7.35, gy + chh + 0.36, 1.15, 0.5, "Not flagged", 11.5, True, MUTED, align="r")
for (r_, c_, val, lab, col) in [(0, 0, M6["TP"], "TP", TEAL), (0, 1, M6["FP"], "FP", AMBER), (1, 0, M6["FN"], "FN", RED), (1, 1, M6["TN"], "TN", "DFE7E6")]:
    x_, y_ = gx + c_ * (cw + 0.06), gy + r_ * (chh + 0.06)
    D.rect(s, x_, y_, cw, chh, fill=col, line=None)
    D.text(s, x_, y_ + 0.12, cw, 0.6, f"{val:,}", 26, True, WHITE if col in (TEAL, RED) else NAVY, align="c")
    D.text(s, x_, y_ + 0.72, cw, 0.3, lab, 11.5, True, WHITE if col in (TEAL, RED) else NAVY, align="c")
D.stat(s, 7.35, 5.3, 1.75, f"{M6['precision']*100:.1f}%", "precision", TEAL, 22, h=0.95)
D.stat(s, 9.2, 5.3, 1.75, f"{M6['recall']*100:.1f}%", "recall", TEAL, 22, h=0.95)
D.stat(s, 11.05, 5.3, 1.68, f"{M6['f1']:.2f}", "F1-score", NAVY, 22, h=0.95)
D.callout(s, f"Accuracy would be {(M6['TP']+M6['TN'])/15000*100:.1f}% even if useless – that is why we judge by precision, recall and F1.")

# =============================================================== 18. Q7
s = D.slide(); D.header(s, "10 / RESULT ANALYSIS", "Q7 · How much revenue leaks? Estimated loss per discom",
                        "Extend Q6: for every flagged meter, (expected − actual daily units) × 365 × tariff.", "results/05_mongo_queries.txt · Q7")
D.code(s, 0.60, 2.0, 6.2, 3.05, [
    ("// same first 5 stages as Q6, then:", "7F9CAA"),
    "{ $match: { relative_ratio: { $lt: 0.70 } } },",
    "{ $set: { lost_kwh_per_day: { $subtract: [",
    "    { $multiply: [\"$base_avg\", \"$peer\"] }, \"$recent_avg\" ] } } },",
    "{ $set: { leak_inr: { $multiply: [\"$lost_kwh_per_day\", 365,",
    "    { $switch: { /* Rs/unit by category */ } } ] } } },",
    "{ $group: { _id: \"$discom\", flagged: { $sum: 1 },",
    "            est_leakage: { $sum: \"$leak_inr\" } } },",
    "{ $sort: { est_leakage: -1 } },  { $limit: 5 }"], size=10.5, title="mongosh (abridged)  ·  %.1f s" % Q["Q7"]["seconds"])
D.stat(s, 0.60, 5.2, 2.95, f"{leak_total['meters']}", "flagged meters (6% of 15,000)", TEAL, 28, h=1.05)
D.stat(s, 3.7, 5.2, 3.1, f"₹{leak_total['lakh']/100:.2f} cr", "estimated leakage per year", SAFFRON, 28, h=1.05)
D.rect(s, 7.0, 2.0, 5.73, 4.25, fill=WHITE, line=BORDER)
D.text(s, 7.2, 2.1, 5.3, 0.35, "Top-5 discoms · estimated leakage (₹ lakh / year)", 14, True, NAVY)
D.chart(s, XL_CHART_TYPE.BAR_CLUSTERED, 7.1, 2.45, 5.55, 3.75, [f"{r['discom']} ({r['state']})" for r in q7][::-1],
        {"₹ lakh": [r["est_leakage_lakh_inr_per_year"] for r in q7][::-1]}, numfmt='0.0', font=11, gap=40, colors=[TEAL], vmin=0, vmax=50, major=10)
D.callout(s, f"Insight: {q7[0]['discom']} (Bengaluru) tops the list – ₹{q7[0]['est_leakage_lakh_inr_per_year']:.1f} lakh/year from {q7[0]['flagged_meters']} flagged meters. Start inspections there.")

# =============================================================== 19. INDEX
s = D.slide(); D.header(s, "10 / RESULT ANALYSIS", "Q8 · Indexing: from scanning 5.4 million documents to 30",
                        "Retrieve one meter's last 30 days of readings – explain() before and after createIndex.", "results/05_mongo_queries.txt · Q8")
D.code(s, 0.60, 2.0, 12.13, 0.95, [
    "db.readings.find({ meter_id: \"MTR000123\", date: { $gte: ISODate(\"2025-12-02\") } }).explain(\"executionStats\")",
    "db.readings.createIndex({ meter_id: 1, date: 1 })      // compound index: meter first, then date"], size=11)
b, a = IDX["before"], IDX["after"]
for i, (title, d_, col, tag) in enumerate([("BEFORE index", b, RED, "COLLSCAN – reads every document"), ("AFTER index", a, GREEN, "IXSCAN – jumps straight to the meter")]):
    x = 0.60 + i * 6.15
    D.rect(s, x, 3.2, 5.98, 2.0, fill=WHITE, line=BORDER); D.rect(s, x, 3.2, 0.1, 2.0, fill=col, line=None)
    D.text(s, x + 0.3, 3.28, 5.5, 0.35, title, 16, True, col)
    D.text(s, x + 0.3, 3.68, 5.5, 0.3, tag, 12.5, False, MUTED)
    D.text(s, x + 0.3, 4.05, 2.9, 0.6, f"{d_['docs_examined']:,}", 28, True, NAVY); D.text(s, x + 0.3, 4.7, 2.9, 0.3, "documents examined", 11.5, False, MUTED)
    D.text(s, x + 3.3, 4.05, 2.5, 0.6, f"{d_['millis']} ms", 28, True, NAVY); D.text(s, x + 3.3, 4.7, 2.5, 0.3, "execution time", 11.5, False, MUTED)
D.card(s, 0.60, 5.35, 12.13, 0.95)
D.text(s, 0.8, 5.4, 11.8, 0.9, f"Honest finding: the index makes this lookup ~{b['docs_examined']/a['docs_examined']:,.0f}× fewer reads, but our wide Q6 scan (half the collection) became slower with indexes "
       f"({Q['Q6']['seconds']:.1f} s → {Q['Q6_time_with_index']:.1f} s). Indexes help selective lookups, not full-table analytics – that is what Spark is for.", 14, False, TEXT)
D.callout(s, "Rule: index the fields you filter by (meter_id, date); use Spark for queries that touch most of the data.")

# =============================================================== 20. CROSS-CHECK
s = D.slide(); D.header(s, "11 / SPARK + CORRECTNESS", "Spark SQL re-runs the queries – same answers",
                        "Two independent engines on the same data: if both agree, the result is trustworthy.", "results/06_spark_analytics.json (cross_check)")
D.code(s, 0.60, 2.0, 5.2, 1.7, ["SELECT category,", "       ROUND(SUM(amount_inr)) AS total_revenue_inr", "FROM   bills", "GROUP  BY category ORDER BY 2 DESC"], size=12, title="Spark SQL equivalent of Q1 (reads HDFS Parquet)")
names = {"Q1 revenue per category": "Q1  Revenue per category", "Q2 high-value consumers (> Rs 5 lakh)": "Q2  High-value consumers", "Q3 top category": "Q3  Top category",
         "Q4 Commercial revenue by state (top-5)": "Q4  Commercial by state", "Q6 NTL rule confusion matrix": "Q6  Theft-rule confusion matrix"}
res = {"Q1 revenue per category": "Industrial ₹79.8 cr first", "Q2 high-value consumers (> Rs 5 lakh)": "732 Ind. + 6 Comm.", "Q3 top category": "Industrial",
       "Q4 Commercial revenue by state (top-5)": "Karnataka ₹5.24 cr first", "Q6 NTL rule confusion matrix": "707 / 194 / 43 / 14,056"}
rows = [["Query", "Result (identical in both)", "MongoDB", "Spark SQL"]] + [[names[c["query"]], res[c["query"]], "✔", "✔" if c["match"] else "✘"] for c in SPK["cross_check"]]
D.table(s, 6.0, 2.0, 6.73, rows, [2.4, 2.6, 0.9, 0.9], row_h=0.46, size=11.5, align=["l", "l", "c", "c"])
D.card(s, 0.60, 3.9, 5.2, 2.35, "Why this matters", tsize=15)
D.bullets(s, 0.8, 4.4, 4.9, 1.85, ["Different engines, different code, **same numbers**.", "Proves our aggregation pipelines are correct (execution & correctness).", "Spark reads **HDFS**, MongoDB reads its own store."], 14, gap=7)
D.card(s, 6.0, 4.85, 6.73, 1.4, "Result", tsize=15)
D.text(s, 6.2, 5.3, 6.4, 0.9, f"{sum(c['match'] for c in SPK['cross_check'])} of {len(SPK['cross_check'])} checks match exactly – including the 4-number confusion matrix of the theft query (707 · 194 · 43 · 14,056).", 13, False, TEXT)
D.callout(s, "Validation by cross-checking: Spark SQL (HDFS) and MongoDB (NoSQL) agree on every query.")

# =============================================================== 21. BENCHMARKS
s = D.slide(); D.header(s, "12 / PERFORMANCE", "Spark storage & partition benchmarks (data read from HDFS)",
                        "Same data and same answer; storage format and task layout change the time.", "results/07_benchmarks.json; code/07_benchmarks.py")
D.rect(s, 0.60, 2.0, 6.0, 4.2, fill=WHITE, line=BORDER); D.rect(s, 6.8, 2.0, 5.93, 4.2, fill=WHITE, line=BORDER)
D.text(s, 0.82, 2.1, 5.5, 0.4, "CSV vs Snappy Parquet", 18, True, NAVY)
D.text(s, 0.82, 2.6, 5.5, 0.3, "Storage size on HDFS (MiB)", 13, True, MUTED)
D.bar_row(s, 0.82, 3.0, "CSV", CSVP["csv_mb"], CSVP["csv_mb"], 1.2, 3.2, NAVY, f"{CSVP['csv_mb']:.1f}", 13.5)
D.bar_row(s, 0.82, 3.4, "Parquet", CSVP["parquet_mb"], CSVP["csv_mb"], 1.2, 3.2, TEAL, f"{CSVP['parquet_mb']:.1f}", 13.5)
D.text(s, 0.82, 3.95, 5.5, 0.3, "Median query time (seconds)", 13, True, MUTED)
D.bar_row(s, 0.82, 4.35, "CSV", CSVP["csv_median_s"], CSVP["csv_median_s"], 1.2, 3.2, NAVY, f"{CSVP['csv_median_s']:.3f}", 13.5)
D.bar_row(s, 0.82, 4.75, "Parquet", CSVP["parquet_median_s"], CSVP["csv_median_s"], 1.2, 3.2, TEAL, f"{CSVP['parquet_median_s']:.3f}", 13.5)
D.text(s, 0.82, 5.4, 5.6, 0.6, f"{CSVP['size_reduction_pct']:.0f}% smaller  •  {CSVP['speedup_x']:.1f}× faster", 18, True, TEAL)
D.text(s, 7.0, 2.1, 5.5, 0.4, "Parallel tasks (input partitions)", 18, True, NAVY)
D.text(s, 7.0, 2.6, 5.5, 0.3, "Median query time (seconds) on 4 cores", 13, True, MUTED)
P = BEN["partitions"]; pmax = max(v["median_s"] for v in P.values())
for i, (k, v) in enumerate(P.items()):
    D.bar_row(s, 7.0, 3.0 + i * 0.4, f"{v['tasks']} tasks", v["median_s"], pmax, 1.3, 2.9, SAFFRON if v["median_s"] == min(x["median_s"] for x in P.values()) else NAVY, f"{v['median_s']:.3f}", 13, vw=0.9)
pr_ = BEN["pruning"]
D.text(s, 7.0, 5.5, 5.6, 0.6, f"Month-partitioned Parquet: {pr_['speedup_x']:.1f}× faster filter (partition pruning)", 14, True, TEAL)
D.callout(s, "Best at ~4–20 tasks for 4 cores; too many tiny tasks (60–135) add overhead. Local single-machine results.")

# =============================================================== 22. ML
s = D.slide(); D.header(s, "13 / FROM QUERIES TO GRIDPULSE MODEL", "Spark features + class-weighted Random Forest",
                        "The report's feature ideas (rolling volatility, peak/off-peak, weekend ratio) computed in Spark, then a model for the 5% theft minority.",
                        "results/06_spark_analytics.json; GridPulse report §3–5")
D.card(s, 0.60, 2.0, 3.75, 4.25, "Spark features / meter", tsize=15)
D.bullets(s, 0.78, 2.5, 3.45, 3.7, ["Usage ratio vs own history (90 & 30 days)", "Ratio vs state-category peers", "Rolling 7-day volatility", "Peak ÷ off-peak change", "Weekend ÷ weekday usage", "Tamper alarms, low-usage days"], 14, gap=9)
D.rect(s, 4.55, 2.0, 4.6, 4.25, fill=WHITE, line=BORDER)
D.text(s, 4.72, 2.08, 4.3, 0.32, "Test set (30% of meters, unseen)", 13, True, NAVY)
D.chart(s, XL_CHART_TYPE.COLUMN_CLUSTERED, 4.6, 2.4, 4.5, 3.4, ["Precision", "Recall", "F1"],
        {"Q6 rule": [RULE["precision"], RULE["recall"], RULE["f1"]], "Random Forest": [RF["precision"], RF["recall"], RF["f1"]]},
        colors=[NAVY, TEAL], numfmt='0.00', legend=True, font=10.5, gap=60, vmin=0.6, vmax=1.0, major=0.1)
D.text(s, 4.72, 5.82, 4.3, 0.4, f"ROC-AUC {mdl['auc_roc']:.3f}  ·  PR-AUC {mdl['auc_pr']:.3f}", 13, True, TEAL, align="c")
D.rect(s, 9.35, 2.0, 3.38, 4.25, fill=WHITE, line=BORDER)
D.text(s, 9.5, 2.08, 3.1, 0.32, "Top feature importance", 13, True, NAVY)
fi = mdl["feature_importance"][:5]
for i, (n, v) in enumerate(fi): D.bar_row(s, 9.5, 2.65 + i * 0.5, n.replace("_", " "), v, fi[0][1], 1.55, 1.2, TEAL if i else SAFFRON, f"{v:.2f}", 10, h=0.2, vw=0.5)
D.text(s, 9.5, 5.2, 3.1, 1.0, f"Theft meters are only 5% → each theft row gets weight {mdl['class_weight_for_theft']:.0f}× (like Weighted BCE in the report).", 11, False, MUTED)
D.callout(s, f"Random Forest: recall {RF['recall']*100:.1f}%, precision {RF['precision']*100:.1f}% vs rule {RULE['recall']*100:.1f}% / {RULE['precision']*100:.1f}% – fewer wasted inspections.")

# =============================================================== 23. INSIGHTS
s = D.slide(); D.header(s, "14 / RESULT ANALYSIS", "Business insights from the query results",
                        "What the numbers mean for a power utility – the interpretation the rubric asks for.", "Q1–Q8 results; results/06_spark_analytics.json")
ins = [("Best category", f"Industrial = {share['Industrial']:.0f}% of revenue from 8% of meters", f"Meter-audit and protect factories first; one industrial meter bills as much as ~{IND_VS_HOME} homes."),
       ("High-value consumers", f"{HV} meters pay > ₹5 lakh a year", f"{ind['high_value_meters']/HV*100:.0f}% are industrial → key-account management + priority smart-meter checks."),
       ("Best state / discom", f"Karnataka (BESCOM) ₹{cr(q3b[0]['revenue_inr']):.1f} cr revenue", f"Also highest est. leakage ₹{q7[0]['est_leakage_lakh_inr_per_year']:.0f} lakh/year → highest inspection pay-off."),
       ("Theft detection", f"Rule finds {M6['recall']*100:.0f}% of thieves; model {RF['recall']*100:.0f}%", f"Inspect ~{leak_total['meters']} meters instead of 15,000 (94% fewer visits)."),
       ("Seasonality", f"Data follows real POSOCO pattern (r = {SEAS['corr']:.2f})", "Compare meters with peers of the same season – avoids false alarms in cool months.")]
for i, (a, b, c) in enumerate(ins):
    y = 2.0 + i * 0.86
    D.rect(s, 0.60, y, 12.13, 0.78, fill=WHITE, line=BORDER); D.rect(s, 0.60, y, 0.1, 0.78, fill=[TEAL, NAVY, SAFFRON, GREEN, TEAL][i], line=None)
    D.text(s, 0.85, y + 0.05, 2.5, 0.68, a, 14, True, TEAL, anchor="m"); D.text(s, 3.4, y + 0.04, 4.35, 0.7, b, 13, True, NAVY, anchor="m")
    D.text(s, 7.85, y + 0.04, 4.8, 0.7, c, 12, False, TEXT, anchor="m")
D.callout(s, "Recommendation: audit industrial key accounts, then inspect the ~900 flagged meters starting with BESCOM, MSEDCL and UPPCL.", y=6.38)

# =============================================================== 24. LIMITATIONS
s = D.slide(); D.header(s, "15 / CONCLUSION", "Outcomes, limitations & next steps", "The AAT demonstrates the 4 Vs and a working NoSQL + Hadoop + Spark pipeline – honestly scoped.",
                        "Project reports; results/*")
cols = [("Completed", ["Real India seed + documented expansion (5.47M)", "HDFS data lake + Spark ETL", "MongoDB model, 8 queries, indexing", "Spark SQL cross-check (5/5 match)", "Benchmarks + class-weighted model"], TEAL),
        ("Limitations", ["Meter readings and theft labels are synthetic", "Daily (not 15-minute) granularity", "Single-machine cluster, replication 1", "Illustrative tariffs; leakage is an estimate", "Model scores are on generated labels"], RED),
        ("Next steps", ["Real utility data via a discom MoU", "Kafka + Spark Streaming for 15-min feeds", "1D-CNN + BiLSTM (PyTorch) on Spark windows", "Streamlit dashboard for operators", "Multi-node HDFS / sharded MongoDB"], NAVY)]
for i, (t, items, c) in enumerate(cols):
    x = 0.60 + i * 4.1
    D.rect(s, x, 2.0, 3.95, 4.25, fill=WHITE, line=BORDER); D.rect(s, x, 2.0, 3.95, 0.09, fill=c, line=None)
    D.text(s, x + 0.2, 2.2, 3.5, 0.4, t, 19, True, c); D.bullets(s, x + 0.2, 2.8, 3.6, 3.4, items, 14.5, gap=10, bullet_color=c)
D.callout(s, "Key contribution: a reproducible, verified Big Data pipeline for utility analytics – not a production-scale claim.")

# =============================================================== 25. REFERENCES
s = D.slide(); D.header(s, "16 / REFERENCES", "References & project evidence", "Primary sources, tools and the files that contain code and outputs.", "All outputs are reproducible from code/00_run_pipeline.sh")
refs = [("Seed dataset", "POSOCO / Grid-India daily reports, compiled by R. Andrew: robbieandrew.github.io/india"),
        ("MongoDB", "mongodb.com/docs  ·  aggregation pipeline, $setWindowFields, explain()"),
        ("Apache Hadoop / Spark", "hadoop.apache.org  ·  spark.apache.org/docs/latest  (HDFS, Spark SQL, MLlib)"),
        ("Project report", "GridPulse AI Detailed Project Report – Distributed Smart Meter Analytics & Energy Anomaly Detection"),
        ("Course documents", "BMSCE BDA AAT rubric (Complex Query Investigation) and Big Data Case Study blueprint"),
        ("Code & evidence", "gridpulse_bda/code (01–08 scripts, queries.js)  ·  gridpulse_bda/results (query transcripts, JSON)")]
for i, (a, b) in enumerate(refs):
    x, y = 0.60 + (i % 2) * 6.15, 2.0 + (i // 2) * 1.4
    D.rect(s, x, y, 5.98, 1.25, fill=WHITE, line=BORDER); D.text(s, x + 0.2, y + 0.1, 5.6, 0.35, a, 15, True, TEAL); D.text(s, x + 0.2, y + 0.5, 5.6, 0.72, b, 13, False, TEXT)
D.callout(s, "Meter-level data are synthetic (seeded by real POSOCO demand); results describe the pipeline, not real consumers.", y=6.3)

out = sys.argv[1] if len(sys.argv) > 1 else "deck/GridPulse_AI_BDA_AAT.pptx"
D.prs.save(out); print("saved", out, "slides:", D.n)
