#!/bin/bash
# GridPulse AI - Step 3: load raw data into HDFS (data lake "raw zone") and show HDFS facts
# usage: source hdfs_env.sh; bash 03_hdfs_ingest.sh <local data dir>
D=${1:-data}
hdfs dfs -mkdir -p /gridpulse/raw /gridpulse/curated /gridpulse/analytics
hdfs dfs -put -f $D/readings_raw.csv $D/readings_raw.parquet $D/meters.csv /gridpulse/raw/
echo "--- hdfs dfs -ls -h /gridpulse/raw"
hdfs dfs -ls -h /gridpulse/raw
echo "--- hdfs dfs -du -h /gridpulse"
hdfs dfs -du -h /gridpulse
echo "--- hdfs fsck /gridpulse/raw/readings_raw.csv -files -blocks"
hdfs fsck /gridpulse/raw/readings_raw.csv -files -blocks 2>/dev/null | grep -E "readings_raw|Total blocks|Average block|Replicat|Status|Total size" 
