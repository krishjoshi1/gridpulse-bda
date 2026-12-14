#!/bin/bash
# GridPulse AI - run the whole pipeline end to end (needs: HDFS + MongoDB running, venv with pyspark/pymongo/pyarrow)
# usage: bash 00_run_pipeline.sh <scratch dir containing venv/ work/ hdfs_env.sh>
SP=${1:?scratch dir}; P="$(cd "$(dirname "$0")/.." && pwd)"
source "$SP/hdfs_env.sh"; export JAVA_HOME PYTHONPATH="$P/code"; PY="$SP/venv/bin/python"
cd "$SP/work"
"$PY" "$P/code/01_generate_dataset.py" data seed/POSOCO_data.csv > "$P/results/01_generation_log.txt" 2>&1
hdfs dfs -rm -r -f -skipTrash /gridpulse > /dev/null 2>&1
bash "$P/code/03_hdfs_ingest.sh" data 2>&1 | grep -v -E "WARN|log4j" > "$P/results/03_hdfs_ingest.txt"
cd "$P"
"$PY" code/02_spark_etl.py 2>&1 | grep -v -E "WARN|log4j|FutureWarning|require_minimum" | tail -14
"$PY" code/04_load_mongodb.py 2>&1 | grep -v -E "WARN|log4j|FutureWarning|require_minimum" | tail -4
