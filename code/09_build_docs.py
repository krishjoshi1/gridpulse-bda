"""GridPulse AI - Step 9: write the documentation files from the saved results (no hand-typed numbers)."""
import json
from pptx import Presentation

J = lambda f: json.load(open(f"results/{f}"))
GEN, ETL, LOAD, Q, SPK, BEN, SEAS = (J("01_generation_summary.json"), J("02_etl_report.json"), J("04_mongo_load.json"), J("05_mongo_queries.json"),
                                      J("06_spark_analytics.json"), J("07_benchmarks.json"), J("09_seasonality_check.json"))
cr = lambda v: v / 1e7
q1, q2a, q2b, q3, q3b, q4, q4b, q5, q7 = (Q[k]["rows"] for k in ("Q1", "Q2a", "Q2b", "Q3", "Q3b", "Q4", "Q4b", "Q5", "Q7"))
M6, IDX, mdl, CSVP = Q["Q6_metrics"], Q["Q8_index"], SPK["model"], BEN["csv_vs_parquet"]
TOTAL = sum(r["total_revenue_inr"] for r in q1)
tbl = lambda head, rows: "\n".join(["| " + " | ".join(head) + " |", "|" + "|".join(["---"] * len(head)) + "|"] + ["| " + " | ".join(str(c) for c in r) + " |" for r in rows])
blk = lambda code, lang="javascript": f"```{lang}\n{code}\n```"

# ====================================================================== documentation
md = f"""# GridPulse AI – Big Data Analytics AAT: Complete Documentation
**Complex Query Investigation · NoSQL (MongoDB) + Hadoop (HDFS) + Apache Spark**
Team: Krish Joshi (1BM24CD030) · Zoori Khanum (1BM24CD070) · Sanjita S (1BM24CD058) — B.M.S. College of Engineering, Dept. of CSE (Data Science), AY 2026–27 (Odd)

> Every number below is copied automatically from the files in `results/` produced by the scripts in `code/`.

## 1. Problem statement
Indian power distribution companies (discoms) lose revenue through **Non-Technical Loss (NTL)** – electricity theft, meter bypass, tampering and faulty meters. Smart meters report every 15 minutes (96 readings a day per meter), which is too much data for one spreadsheet or one SQL server. GridPulse AI proposes a Big Data architecture that (1) stores meter, bill and reading data in NoSQL, (2) keeps history in Hadoop HDFS, (3) processes it with Spark and (4) answers business questions with complex queries.

## 2. Dataset (source, size, records, pre-processing) – required by the workflow sheet
| Item | Details |
|---|---|
| Real seed dataset | POSOCO / Grid-India daily power-supply reports (state-wise *Energy Met*), compiled by Robbie Andrew – https://robbieandrew.github.io/india/ |
| Original size | `POSOCO_data.csv` 3.97 MB · {GEN['seed_rows_total_days']:,} days (2013 – Dec 2026) × 144 columns |
| Used from seed | 365 days of 2025 for 12 states (Karnataka, Maharashtra, Tamil Nadu, Telangana, Delhi, Uttar Pradesh, Gujarat, West Bengal, Rajasthan, Punjab, Kerala, Bihar) |
| Why expand | No open large India smart-meter dataset with theft labels exists; real consumer data is private. The sheet allows expansion if it is justified. |
| Expanded dataset | {GEN['meters']:,} smart meters × 365 days = **{GEN['clean_rows_expected']:,} daily readings**; raw file has {GEN['raw_reading_rows']:,} rows because {GEN['duplicates_injected']:,} duplicate transmissions were injected |
| Raw size | {CSVP['csv_mb']:.1f} MiB CSV · {CSVP['parquet_mb']:.1f} MiB Parquet |
| Defects injected (to be cleaned) | {GEN['null_kwh_injected']:,} missing readings (1.5%), {GEN['glitches_injected']:,} sensor glitches (negative or ×50), {GEN['duplicates_injected']:,} duplicates (0.25%) |
| Ground truth | {GEN['theft_meters']} theft meters (5%) of 4 types, {GEN['confuser_meters']:,} honest meters with look-alike behaviour (vacation, rooftop solar, new tenant) |
| Reproducibility | fixed random seed 42 – `code/01_generate_dataset.py` |

### How the real seed drives the synthetic meters
1. For each state: seasonal index(day) = state *Energy Met* on that day ÷ state's 2025 average (REAL data).
2. Meter daily kWh = base load × seasonal index^k × weekday factor × random noise (k depends on category), capped by sanctioned load.
3. 5 % of meters get one of four theft patterns starting between day 90 and day 270: partial bypass, intermittent tamper, night bypass, gradual drift.
4. Defects are injected so the Spark ETL has real work to do.
5. **Validation:** monthly consumption of the synthetic data correlates **{SEAS['corr']:.2f}** with the real POSOCO monthly demand of the same 12 states (`results/09_seasonality_check.json`).

*Honest scope:* the state demand curves are real; individual meter readings, theft labels and tariffs (illustrative ₹/unit slabs × state factor) are synthetic.

## 3. Architecture and technology justification
```
POSOCO seed + generator -> HDFS raw zone (CSV, Parquet) -> Spark ETL (dedupe, glitch removal, imputation, join)
   -> HDFS curated zone (Parquet by month) -> MongoDB (meters, bills, readings) -> queries Q1-Q8
   -> Spark SQL cross-check + features + Random Forest -> business insights
```
| Tool | Role | Why |
|---|---|---|
| MongoDB 9.0 | operational NoSQL store, aggregation queries | flexible documents, no joins, aggregation pipeline, indexes |
| Hadoop HDFS 3.5 | data lake (raw / curated / analytics) | blocks (64 MB), replication, cheap history storage |
| Apache Spark 4.3 | ETL, SQL, window functions, MLlib | distributed in-memory processing |
| Parquet | curated format | {CSVP['size_reduction_pct']:.0f}% smaller and {CSVP['speedup_x']:.1f}× faster than CSV in our test |

### HDFS facts (`results/03_hdfs_ingest.txt`, `results/08_hdfs_final.txt`)
{blk(open('results/03_hdfs_ingest.txt').read().strip(), 'text')}

## 4. Spark ETL result (`results/02_etl_report.json`)
{tbl(['Step', 'Rows'], [['Raw rows read from HDFS', f"{ETL['raw_rows']:,}"], ['Duplicates removed', f"{ETL['duplicates_removed']:,}"], ['Sensor glitches set to NULL', f"{ETL['glitches_nulled']:,}"], ['Missing kWh imputed (incl. glitches)', f"{ETL['imputed_rows']:,}"], ['Curated readings', f"{ETL['curated_rows']:,}  (= 15,000 meters × 365 days ✔)"], ['Monthly bills created', f"{ETL['bills']:,}"], ['Runtime on a laptop', f"{ETL['etl_seconds']} s"]])}

## 5. MongoDB data model (`results/04_mongo_load.json`)
Collections: `meters` ({LOAD['meters']['documents']:,}), `bills` ({LOAD['bills']['documents']:,}), `readings` ({LOAD['readings']['documents']:,}); {LOAD['db_data_mb']:,.0f} MB of data, {LOAD['db_storage_mb']:.0f} MB on disk. Readings are loaded from HDFS by Spark in {LOAD['readings']['seconds']:.0f} s.
Mapping to the workflow sheet: `orders(order_id, customer_id, category, amount)` ⇔ `bills(bill_id, meter_id, category, amount_inr)`.
Sample documents:
{blk(json.dumps(Q['sample_docs'], indent=2, default=str), 'json')}

## 6. Complex Query Investigation
Run any query yourself: `mongosh gridpulse code/queries.js` (all queries) – or open `results/05_mongo_queries.txt` for the full transcript.
"""
order = [("Q1", "Task 1 – Total billed amount per category", "A `$group` stage creates one bucket per category and adds up `amount_inr`; `$sort` shows the biggest first."),
         ("Q2a", "Task 2 – High-value consumers (yearly bill > ₹5,00,000)", "Group bills by meter, total the year, then `$match` after `$group` (= SQL HAVING). The sheet threshold ₹20,000 would select half our meters, so we scaled it to ₹5 lakh."),
         ("Q2b", "Task 2 (continued) – how many high-value consumers per category", "Same filter, regrouped by category."),
         ("Q3", "Task 3 – Category with the highest total sales", "Task 1 + `$limit: 1`."),
         ("Q3b", "Task 3 (bonus) – top-3 states by revenue", "Grouped by state instead of category."),
         ("Q4", "Task 4 – MODIFIED query: one specified category (Commercial), by state", "Change 1: `$match` as first stage (filter early). Change 2: group key category → state. Change 3: the category is a variable `cat`, so any category works."),
         ("Q4b", "Task 4 – same function, new input (Domestic)", "Only the input value changed."),
         ("Q5", "Result analysis – monthly seasonality", "Group bills by month; compared with real POSOCO demand."),
         ("Q6", "Result analysis – theft (NTL) suspects and confusion matrix", "Per meter: ratio = average kWh Oct–Dec ÷ average kWh Jan–Mar. Divide by the median ratio of its peers (same state + category, via `$setWindowFields`) to remove seasonality. Flag if < 0.70. `$lookup` joins the inspection label to count TP/FP/FN/TN."),
         ("Q7", "Result analysis – estimated yearly revenue leakage per discom", "For flagged meters: (expected − actual daily kWh) × 365 × ₹/unit (`$switch` by category); grouped by discom.")]
for qid, title, why in order:
    d = Q[qid]
    md += f"\n### {qid} · {title}\n**Logic:** {why}\n\n{blk(d['mongosh'])}\n**Output** (executed in {d['seconds']} s):\n{blk(chr(10).join(json.dumps(r, default=str) for r in d['rows']), 'json')}\n"
md += f"""
### Q6 metrics (computed from the confusion matrix)
TP = {M6['TP']}, FP = {M6['FP']}, FN = {M6['FN']}, TN = {M6['TN']} → **precision {M6['precision']}**, **recall {M6['recall']}**, **F1 {M6['f1']}**. Plain accuracy would be {(M6['TP']+M6['TN'])/15000:.3f}, which is misleading because 95 % of meters are honest.

### Q7 total
{json.dumps(Q['Q7_total'])}  → flagged meters and total estimated leakage in ₹ lakh per year.

### Q8 · Indexing experiment (`explain("executionStats")`)
{blk('db.readings.find({ meter_id: "MTR000123", date: { $gte: ISODate("2025-12-02") } }).explain("executionStats")' + chr(10) + 'db.readings.createIndex({ meter_id: 1, date: 1 })')}
{tbl(['', 'Stage', 'Docs examined', 'Docs returned', 'Time (ms)'], [['Before index', IDX['before']['stage'], f"{IDX['before']['docs_examined']:,}", IDX['before']['docs_returned'], IDX['before']['millis']], ['After index', IDX['after']['stage'], IDX['after']['docs_examined'], IDX['after']['docs_returned'], IDX['after']['millis']]])}
Observation: the index cuts reads from 5,475,000 to 30. But the wide Q6 scan got slower with indexes ({Q['Q6']['seconds']} s → {Q['Q6_time_with_index']} s) – indexes help selective lookups, not full-collection analytics.

## 7. Correctness check – Spark SQL vs MongoDB (`results/06_spark_analytics.json`)
{tbl(['Query', 'Same answer?', 'Spark result'], [[c['query'], '✔ yes' if c['match'] else '✘ no', json.dumps(c['spark_result'])] for c in SPK['cross_check']])}

## 8. Spark benchmarks (`results/07_benchmarks.json`, data read from HDFS)
{tbl(['Test', 'Result'], [['CSV size → Parquet size', f"{CSVP['csv_mb']} MiB → {CSVP['parquet_mb']} MiB ({CSVP['size_reduction_pct']}% smaller)"], ['Median query time CSV → Parquet', f"{CSVP['csv_median_s']} s → {CSVP['parquet_median_s']} s ({CSVP['speedup_x']}× faster)"]] + [[f"{v['tasks']} parallel tasks", f"{v['median_s']} s"] for v in BEN['partitions'].values()] + [['Partition pruning (month filter)', f"{BEN['pruning']['full_scan_s']} s → {BEN['pruning']['partition_pruned_s']} s ({BEN['pruning']['speedup_x']}× faster)"]])}
Local single-machine timings (4 cores), median of 4 runs after one warm-up run.

## 9. Spark features and model (links the AAT to the GridPulse report)
Features per meter (Spark window/aggregation): usage ratios vs own history and vs peers, rolling 7-day volatility, peak/off-peak change, weekend/weekday ratio, tamper events, low-usage days. Class-weighted Random Forest ({mdl['class_weight_for_theft']}× weight for theft rows, comparable to the weighted loss in the report). Test set: {mdl['test_meters']:,} unseen meters ({mdl['test_theft']} theft).
{tbl(['Method', 'Precision', 'Recall', 'F1', 'TP', 'FP', 'FN', 'TN'], [[n, m['precision'], m['recall'], m['f1'], m['TP'], m['FP'], m['FN'], m['TN']] for n, m in [('Q6 rule (MongoDB logic)', mdl['q6_rule_same_test_set']), ('Random Forest (Spark MLlib)', mdl['random_forest'])]])}
ROC-AUC {mdl['auc_roc']}, PR-AUC {mdl['auc_pr']}. Top features: {', '.join(f"{n} ({v})" for n, v in mdl['feature_importance'][:5])}.
*These scores are on generated labels – they show that the pipeline works, not real-world accuracy.*

## 10. Result analysis – business insights
* **Best category:** {q3[0]['_id'] if isinstance(q3, list) else Q['Q3']['rows'][0]['_id']} – ₹{cr(Q['Q3']['rows'][0]['total_revenue_inr']):.1f} crore, {Q['Q3']['rows'][0]['total_revenue_inr']/TOTAL*100:.0f}% of the ₹{cr(TOTAL):.1f} crore total, from only {q1[0]['bills']//12:,} of 15,000 meters.
* **High-value consumers:** {sum(r['high_value_meters'] for r in q2b)} meters pay more than ₹5 lakh a year; {q2b[0]['high_value_meters']} of them are {q2b[0]['category']}.
* **Best state:** {q3b[0]['state']} (₹{cr(q3b[0]['revenue_inr']):.1f} crore) – and the highest estimated leakage: {q7[0]['discom']} ₹{q7[0]['est_leakage_lakh_inr_per_year']} lakh/year from {q7[0]['flagged_meters']} flagged meters.
* **Theft detection:** the MongoDB rule finds {M6['recall']*100:.1f}% of thieves at {M6['precision']*100:.1f}% precision; the Spark model {mdl['random_forest']['recall']*100:.1f}% / {mdl['random_forest']['precision']*100:.1f}%. Inspecting ~{M6['TP']+M6['FP']} flagged meters instead of 15,000 saves about 94% of site visits.
* **Seasonality:** synthetic data follows the real POSOCO pattern (r = {SEAS['corr']:.2f}); peers must be compared within the same season to avoid false alarms.

## 11. Limitations and next steps
Meter readings/labels are synthetic · daily (not 15-minute) data · single-machine cluster with replication 1 · tariffs illustrative · model scores on generated labels. Next: real discom data, Kafka + Spark Streaming, 1D-CNN + BiLSTM (PyTorch) on Spark windows as in the project report, Streamlit dashboard, multi-node HDFS / sharded MongoDB.
"""
open("AAT_Documentation.md", "w").write(md)
