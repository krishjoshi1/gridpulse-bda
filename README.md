# GridPulse AI – Big Data Analytics AAT (Complex Query Investigation)

Team: Krish Joshi (1BM24CD030) · Zoori Khanum (1BM24CD070) · Sanjita S (1BM24CD058)

| File | What it is |
|---|---|
| `deck/GridPulse_AI_BDA_AAT.pptx` | 25-slide presentation |
| `deck/GridPulse_AI_BDA_AAT.pdf` | Same deck as PDF |
| `AAT_Documentation.md` | Documentation for submission: queries, outputs, observations |
| `results/` | Raw outputs of every real run (JSON/TXT) – the deck and docs are generated from these |
| `demo.py` | Runs the main queries live, e.g. `python demo.py q4 Industrial` (needs MongoDB with the data loaded) |
| `code/` | All scripts (numbered in running order) |

## Run order (`code/00_run_pipeline.sh` does 1–6)
1. `01_generate_dataset.py` – expands the real POSOCO seed into 15,000 meters × 365 days
2. `03_hdfs_ingest.sh` – puts raw files into HDFS (`hdfs dfs -put`)
3. `02_spark_etl.py` – Spark ETL: dedupe, glitch removal, imputation, bills → curated Parquet on HDFS
4. `04_load_mongodb.py` – Spark → MongoDB (`meters`, `bills`, `readings`)
5. `05_mongo_queries.py` – Q1–Q8 (also written to `queries.js` for `mongosh`)
6. `06_spark_analytics.py` – Spark SQL cross-check + Random Forest
7. `07_benchmarks.py`, `08_build_deck.py`, `09_build_docs.py`

Needs: Java 17, Hadoop 3.x (single node), MongoDB 7+, PySpark, pymongo, pyarrow, python-pptx.
Seed data: https://robbieandrew.github.io/india/data/POSOCO_data.csv (download it to `seed/`).
Paths in `code/common.py` and `00_run_pipeline.sh` point to the machine used for the run; edit them for yours.

The large data files are not in this repository; step 1 recreates them (random seed 42).

## Honest scope
Real: state demand curves (POSOCO / Grid-India). Synthetic: individual meter readings, theft labels, tariffs. Disclosed on slides 4–5 and 24.
