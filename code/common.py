"""Shared helpers: Spark session, HDFS paths, MongoDB connection."""
import os
from pyspark.sql import SparkSession

HDFS = "hdfs://localhost:9000"
RAW_CSV = f"{HDFS}/gridpulse/raw/readings_raw.csv"
RAW_PQ = f"{HDFS}/gridpulse/raw/readings_raw.parquet"
METERS_CSV = f"{HDFS}/gridpulse/raw/meters.csv"
CUR_READINGS = f"{HDFS}/gridpulse/curated/readings"
CUR_BILLS = f"{HDFS}/gridpulse/curated/bills"
CUR_METERS = f"{HDFS}/gridpulse/curated/meters"
MONGO_URI = "mongodb://127.0.0.1:27017"
MONGO_DB = "gridpulse"


def spark(app="GridPulse-AI", cores=4, mem="2g", shuffle=16):
    os.environ.setdefault("JAVA_HOME", "/opt/homebrew/opt/openjdk@17/libexec/openjdk.jdk/Contents/Home")
    s = (SparkSession.builder.appName(app).master(f"local[{cores}]")
         .config("spark.driver.memory", mem)
         .config("spark.sql.shuffle.partitions", str(shuffle))
         .config("spark.sql.session.timeZone", "Asia/Kolkata")
         .config("spark.ui.showConsoleProgress", "false")
         .config("spark.driver.extraJavaOptions", "-Dlog4j.rootCategory=ERROR,console")
         .getOrCreate())
    s.sparkContext.setLogLevel("ERROR")
    return s


def mongo():
    from pymongo import MongoClient
    return MongoClient(MONGO_URI)[MONGO_DB]
