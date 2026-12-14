# GridPulse AI – Big Data Analytics AAT: Complete Documentation
**Complex Query Investigation · NoSQL (MongoDB) + Hadoop (HDFS) + Apache Spark**
Team: Krish Joshi (1BM24CD030) · Zoori Khanum (1BM24CD070) · Sanjita S (1BM24CD058) — B.M.S. College of Engineering, Dept. of CSE (Data Science), AY 2026–27 (Odd)

> Every number below is copied automatically from the files in `results/` produced by the scripts in `code/`.

## 1. Problem statement
Indian power distribution companies (discoms) lose revenue through **Non-Technical Loss (NTL)** – electricity theft, meter bypass, tampering and faulty meters. Smart meters report every 15 minutes (96 readings a day per meter), which is too much data for one spreadsheet or one SQL server. GridPulse AI proposes a Big Data architecture that (1) stores meter, bill and reading data in NoSQL, (2) keeps history in Hadoop HDFS, (3) processes it with Spark and (4) answers business questions with complex queries.

## 2. Dataset (source, size, records, pre-processing) – required by the workflow sheet
| Item | Details |
|---|---|
| Real seed dataset | POSOCO / Grid-India daily power-supply reports (state-wise *Energy Met*), compiled by Robbie Andrew – https://robbieandrew.github.io/india/ |
| Original size | `POSOCO_data.csv` 3.97 MB · 5,083 days (2013 – Dec 2026) × 144 columns |
| Used from seed | 365 days of 2025 for 12 states (Karnataka, Maharashtra, Tamil Nadu, Telangana, Delhi, Uttar Pradesh, Gujarat, West Bengal, Rajasthan, Punjab, Kerala, Bihar) |
| Why expand | No open large India smart-meter dataset with theft labels exists; real consumer data is private. The sheet allows expansion if it is justified. |
| Expanded dataset | 15,000 smart meters × 365 days = **5,475,000 daily readings**; raw file has 5,488,688 rows because 13,688 duplicate transmissions were injected |
| Raw size | 346.3 MiB CSV · 87.7 MiB Parquet |
| Defects injected (to be cleaned) | 81,920 missing readings (1.5%), 2,743 sensor glitches (negative or ×50), 13,688 duplicates (0.25%) |
| Ground truth | 750 theft meters (5%) of 4 types, 1,994 honest meters with look-alike behaviour (vacation, rooftop solar, new tenant) |
| Reproducibility | fixed random seed 42 – `code/01_generate_dataset.py` |

### How the real seed drives the synthetic meters
1. For each state: seasonal index(day) = state *Energy Met* on that day ÷ state's 2025 average (REAL data).
2. Meter daily kWh = base load × seasonal index^k × weekday factor × random noise (k depends on category), capped by sanctioned load.
3. 5 % of meters get one of four theft patterns starting between day 90 and day 270: partial bypass, intermittent tamper, night bypass, gradual drift.
4. Defects are injected so the Spark ETL has real work to do.
5. **Validation:** monthly consumption of the synthetic data correlates **0.94** with the real POSOCO monthly demand of the same 12 states (`results/09_seasonality_check.json`).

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
| Parquet | curated format | 75% smaller and 5.4× faster than CSV in our test |

### HDFS facts (`results/03_hdfs_ingest.txt`, `results/08_hdfs_final.txt`)
```text
--- hdfs dfs -ls -h /gridpulse/raw
Found 3 items
-rw-r--r--   1 krishjoshi supergroup    900.5 K 2026-12-12 00:23 /gridpulse/raw/meters.csv
-rw-r--r--   1 krishjoshi supergroup    346.3 M 2026-12-12 00:23 /gridpulse/raw/readings_raw.csv
-rw-r--r--   1 krishjoshi supergroup     87.7 M 2026-12-12 00:23 /gridpulse/raw/readings_raw.parquet
--- hdfs dfs -du -h /gridpulse
0        0        /gridpulse/analytics
0        0        /gridpulse/curated
434.9 M  434.9 M  /gridpulse/raw
--- hdfs fsck /gridpulse/raw/readings_raw.csv -files -blocks
FSCK started by krishjoshi (auth:SIMPLE) from /127.0.0.1 for path /gridpulse/raw/readings_raw.csv at Sat Dec 12 00:23:13 IST 2026
/gridpulse/raw/readings_raw.csv 363144053 bytes, replicated: replication=1, 6 block(s):  OK
Status: HEALTHY
Replicated Blocks:
 Total size:	363144053 B
 Total blocks (validated):	6 (avg. block size 60524008 B)
 Average block replication:	1.0
 Total size:	0 B
 Average block group size:	0.0
The filesystem under path '/gridpulse/raw/readings_raw.csv' is HEALTHY
```

## 4. Spark ETL result (`results/02_etl_report.json`)
| Step | Rows |
|---|---|
| Raw rows read from HDFS | 5,488,688 |
| Duplicates removed | 13,688 |
| Sensor glitches set to NULL | 2,687 |
| Missing kWh imputed (incl. glitches) | 84,607 |
| Curated readings | 5,475,000  (= 15,000 meters × 365 days ✔) |
| Monthly bills created | 180,000 |
| Runtime on a laptop | 76.8 s |

## 5. MongoDB data model (`results/04_mongo_load.json`)
Collections: `meters` (15,000), `bills` (180,000), `readings` (5,475,000); 1,506 MB of data, 421 MB on disk. Readings are loaded from HDFS by Spark in 40 s.
Mapping to the workflow sheet: `orders(order_id, customer_id, category, amount)` ⇔ `bills(bill_id, meter_id, category, amount_inr)`.
Sample documents:
```json
{
  "meters": {
    "_id": "MTR000003",
    "state": "Rajasthan",
    "discom": "JVVNL",
    "city": "Jaipur",
    "category": "Domestic",
    "sanctioned_load_kw": 2.6,
    "install_year": 2017,
    "label_theft": true,
    "theft_type": "INTERMITTENT_TAMPER",
    "theft_start_date": "2025-07-13 00:00:00",
    "legit_confuser": null
  },
  "bills": {
    "_id": "B-2025-07-MTR000040",
    "meter_id": "MTR000040",
    "state": "Gujarat",
    "discom": "UGVCL",
    "category": "Commercial",
    "month": "2025-07",
    "units_kwh": 1791.75,
    "days_billed": 31,
    "amount_inr": 15427.46
  },
  "readings": {
    "_id": 44531,
    "meter_id": "MTR000123",
    "state": "Karnataka",
    "discom": "BESCOM",
    "category": "Domestic",
    "date": "2025-01-01 00:00:00",
    "kwh": 8.7,
    "peak_kwh": 3.246,
    "offpeak_kwh": 5.454,
    "max_demand_kw": 0.92,
    "avg_voltage": 233.1,
    "power_factor": 0.905,
    "tamper_event": false,
    "was_imputed": false,
    "month": "2025-01"
  }
}
```

## 6. Complex Query Investigation
Run any query yourself: `mongosh gridpulse code/queries.js` (all queries) – or open `results/05_mongo_queries.txt` for the full transcript.

### Q1 · Task 1 – Total billed amount per category
**Logic:** A `$group` stage creates one bucket per category and adds up `amount_inr`; `$sort` shows the biggest first.

```javascript
db.bills.aggregate([
  {
    $group: {
      _id: "$category",
      total_revenue_inr: {
        $sum: "$amount_inr"
      },
      total_units_kwh: {
        $sum: "$units_kwh"
      },
      bills: {
        $sum: 1
      }
    }
  },
  {
    $project: {
      _id: 0,
      category: "$_id",
      total_revenue_inr: {
        $round: ["$total_revenue_inr", 0]
      },
      total_units_kwh: {
        $round: ["$total_units_kwh", 0]
      },
      bills: 1
    }
  },
  {
    $sort: {
      total_revenue_inr: -1
    }
  }
])
```
**Output** (executed in 0.07 s):
```json
{"bills": 14400, "category": "Industrial", "total_revenue_inr": 798158686.0, "total_units_kwh": 102352813.0}
{"bills": 31908, "category": "Commercial", "total_revenue_inr": 322465425.0, "total_units_kwh": 32519457.0}
{"bills": 124644, "category": "Domestic", "total_revenue_inr": 191080010.0, "total_units_kwh": 28819551.0}
{"bills": 9048, "category": "Agricultural", "total_revenue_inr": 16507699.0, "total_units_kwh": 7982398.0}
```

### Q2a · Task 2 – High-value consumers (yearly bill > ₹5,00,000)
**Logic:** Group bills by meter, total the year, then `$match` after `$group` (= SQL HAVING). The sheet threshold ₹20,000 would select half our meters, so we scaled it to ₹5 lakh.

```javascript
db.bills.aggregate([
  {
    $group: {
      _id: "$meter_id",
      category: {
        $first: "$category"
      },
      state: {
        $first: "$state"
      },
      annual_bill_inr: {
        $sum: "$amount_inr"
      }
    }
  },
  {
    $match: {
      annual_bill_inr: {
        $gt: 500000
      }
    }
  },
  {
    $sort: {
      annual_bill_inr: -1
    }
  },
  {
    $limit: 5
  },
  {
    $project: {
      _id: 0,
      meter_id: "$_id",
      category: 1,
      state: 1,
      annual_bill_inr: {
        $round: ["$annual_bill_inr", 0]
      }
    }
  }
])
```
**Output** (executed in 0.07 s):
```json
{"category": "Industrial", "state": "Telangana", "meter_id": "MTR014123", "annual_bill_inr": 2472249.0}
{"category": "Industrial", "state": "West Bengal", "meter_id": "MTR002642", "annual_bill_inr": 2450969.0}
{"category": "Industrial", "state": "Maharashtra", "meter_id": "MTR002696", "annual_bill_inr": 2443270.0}
{"category": "Industrial", "state": "Maharashtra", "meter_id": "MTR013328", "annual_bill_inr": 2329012.0}
{"category": "Industrial", "state": "Maharashtra", "meter_id": "MTR006464", "annual_bill_inr": 2242392.0}
```

### Q2b · Task 2 (continued) – how many high-value consumers per category
**Logic:** Same filter, regrouped by category.

```javascript
db.bills.aggregate([
  {
    $group: {
      _id: "$meter_id",
      category: {
        $first: "$category"
      },
      annual_bill_inr: {
        $sum: "$amount_inr"
      }
    }
  },
  {
    $match: {
      annual_bill_inr: {
        $gt: 500000
      }
    }
  },
  {
    $group: {
      _id: "$category",
      high_value_meters: {
        $sum: 1
      },
      their_revenue_inr: {
        $sum: "$annual_bill_inr"
      }
    }
  },
  {
    $project: {
      _id: 0,
      category: "$_id",
      high_value_meters: 1,
      their_revenue_inr: {
        $round: ["$their_revenue_inr", 0]
      }
    }
  },
  {
    $sort: {
      high_value_meters: -1
    }
  }
])
```
**Output** (executed in 0.06 s):
```json
{"high_value_meters": 732, "category": "Industrial", "their_revenue_inr": 629112855.0}
{"high_value_meters": 6, "category": "Commercial", "their_revenue_inr": 3197446.0}
```

### Q3 · Task 3 – Category with the highest total sales
**Logic:** Task 1 + `$limit: 1`.

```javascript
db.bills.aggregate([
  {
    $group: {
      _id: "$category",
      total_revenue_inr: {
        $sum: "$amount_inr"
      },
      total_units_kwh: {
        $sum: "$units_kwh"
      },
      bills: {
        $sum: 1
      }
    }
  },
  {
    $sort: {
      total_revenue_inr: -1
    }
  },
  {
    $limit: 1
  }
])
```
**Output** (executed in 0.06 s):
```json
{"_id": "Industrial", "total_revenue_inr": 798158685.88, "total_units_kwh": 102352813.16, "bills": 14400}
```

### Q3b · Task 3 (bonus) – top-3 states by revenue
**Logic:** Grouped by state instead of category.

```javascript
db.bills.aggregate([
  {
    $group: {
      _id: "$state",
      revenue_inr: {
        $sum: "$amount_inr"
      }
    }
  },
  {
    $sort: {
      revenue_inr: -1
    }
  },
  {
    $limit: 3
  },
  {
    $project: {
      _id: 0,
      state: "$_id",
      revenue_inr: {
        $round: ["$revenue_inr", 0]
      }
    }
  }
])
```
**Output** (executed in 0.05 s):
```json
{"state": "Karnataka", "revenue_inr": 228374741.0}
{"state": "Maharashtra", "revenue_inr": 198602551.0}
{"state": "Uttar Pradesh", "revenue_inr": 134531725.0}
```

### Q4 · Task 4 – MODIFIED query: one specified category (Commercial), by state
**Logic:** Change 1: `$match` as first stage (filter early). Change 2: group key category → state. Change 3: the category is a variable `cat`, so any category works.

```javascript
db.bills.aggregate([
  {
    $match: {
      category: "Commercial"
    }
  },
  {
    $group: {
      _id: "$state",
      revenue_inr: {
        $sum: "$amount_inr"
      },
      units_kwh: {
        $sum: "$units_kwh"
      },
      meters: {
        $addToSet: "$meter_id"
      }
    }
  },
  {
    $project: {
      _id: 0,
      state: "$_id",
      revenue_inr: {
        $round: ["$revenue_inr", 0]
      },
      units_kwh: {
        $round: ["$units_kwh", 0]
      },
      meters: {
        $size: "$meters"
      }
    }
  },
  {
    $sort: {
      revenue_inr: -1
    }
  },
  {
    $limit: 5
  }
])
```
**Output** (executed in 0.02 s):
```json
{"state": "Karnataka", "revenue_inr": 52365355.0, "units_kwh": 5184329.0, "meters": 431}
{"state": "Maharashtra", "revenue_inr": 44955311.0, "units_kwh": 3896156.0, "meters": 312}
{"state": "Uttar Pradesh", "revenue_inr": 30470909.0, "units_kwh": 3166689.0, "meters": 269}
{"state": "Telangana", "revenue_inr": 29472042.0, "units_kwh": 3065789.0, "meters": 241}
{"state": "Delhi", "revenue_inr": 28724833.0, "units_kwh": 2718017.0, "meters": 203}
```

### Q4b · Task 4 – same function, new input (Domestic)
**Logic:** Only the input value changed.

```javascript
db.bills.aggregate([
  {
    $match: {
      category: "Domestic"
    }
  },
  {
    $group: {
      _id: "$state",
      revenue_inr: {
        $sum: "$amount_inr"
      },
      units_kwh: {
        $sum: "$units_kwh"
      },
      meters: {
        $addToSet: "$meter_id"
      }
    }
  },
  {
    $project: {
      _id: 0,
      state: "$_id",
      revenue_inr: {
        $round: ["$revenue_inr", 0]
      },
      units_kwh: {
        $round: ["$units_kwh", 0]
      },
      meters: {
        $size: "$meters"
      }
    }
  },
  {
    $sort: {
      revenue_inr: -1
    }
  },
  {
    $limit: 5
  }
])
```
**Output** (executed in 0.07 s):
```json
{"state": "Karnataka", "revenue_inr": 30747238.0, "units_kwh": 4554409.0, "meters": 1636}
{"state": "Maharashtra", "revenue_inr": 27038128.0, "units_kwh": 3508655.0, "meters": 1275}
{"state": "Uttar Pradesh", "revenue_inr": 18849606.0, "units_kwh": 2921329.0, "meters": 1062}
{"state": "Telangana", "revenue_inr": 17372208.0, "units_kwh": 2680194.0, "meters": 936}
{"state": "Tamil Nadu", "revenue_inr": 17181946.0, "units_kwh": 2824470.0, "meters": 1034}
```

### Q5 · Result analysis – monthly seasonality
**Logic:** Group bills by month; compared with real POSOCO demand.

```javascript
db.bills.aggregate([
  {
    $group: {
      _id: "$month",
      units_kwh: {
        $sum: "$units_kwh"
      },
      revenue_inr: {
        $sum: "$amount_inr"
      }
    }
  },
  {
    $project: {
      _id: 0,
      month: "$_id",
      units_gwh: {
        $round: [
          {
            $divide: ["$units_kwh", 1000000.0]
          },
          2
        ]
      },
      revenue_cr: {
        $round: [
          {
            $divide: ["$revenue_inr", 10000000.0]
          },
          2
        ]
      }
    }
  },
  {
    $sort: {
      month: 1
    }
  }
])
```
**Output** (executed in 0.05 s):
```json
{"month": "2025-01", "units_gwh": 14.37, "revenue_cr": 11.15}
{"month": "2025-02", "units_gwh": 13.33, "revenue_cr": 10.31}
{"month": "2025-03", "units_gwh": 15.07, "revenue_cr": 11.66}
{"month": "2025-04", "units_gwh": 14.75, "revenue_cr": 11.41}
{"month": "2025-05", "units_gwh": 14.88, "revenue_cr": 11.51}
{"month": "2025-06", "units_gwh": 14.53, "revenue_cr": 11.22}
{"month": "2025-07", "units_gwh": 15.06, "revenue_cr": 11.65}
{"month": "2025-08", "units_gwh": 14.62, "revenue_cr": 11.3}
{"month": "2025-09", "units_gwh": 14.32, "revenue_cr": 11.06}
{"month": "2025-10", "units_gwh": 13.75, "revenue_cr": 10.65}
{"month": "2025-11", "units_gwh": 12.95, "revenue_cr": 10.03}
{"month": "2025-12", "units_gwh": 14.03, "revenue_cr": 10.88}
```

### Q6 · Result analysis – theft (NTL) suspects and confusion matrix
**Logic:** Per meter: ratio = average kWh Oct–Dec ÷ average kWh Jan–Mar. Divide by the median ratio of its peers (same state + category, via `$setWindowFields`) to remove seasonality. Flag if < 0.70. `$lookup` joins the inspection label to count TP/FP/FN/TN.

```javascript
db.readings.aggregate([
  {
    $match: {
      $or: [
        {
          date: {
            $lt: ISODate("2025-04-01")
          }
        },
        {
          date: {
            $gte: ISODate("2025-10-01")
          }
        }
      ]
    }
  },
  {
    $group: {
      _id: "$meter_id",
      state: {
        $first: "$state"
      },
      discom: {
        $first: "$discom"
      },
      category: {
        $first: "$category"
      },
      base_avg: {
        $avg: {
          $cond: [
            {
              $lt: ["$date", ISODate("2025-04-01")]
            },
            "$kwh",
            "$$REMOVE"
          ]
        }
      },
      recent_avg: {
        $avg: {
          $cond: [
            {
              $gte: ["$date", ISODate("2025-10-01")]
            },
            "$kwh",
            "$$REMOVE"
          ]
        }
      }
    }
  },
  {
    $set: {
      ratio: {
        $divide: ["$recent_avg", "$base_avg"]
      }
    }
  },
  {
    $setWindowFields: {
      partitionBy: {
        state: "$state",
        category: "$category"
      },
      output: {
        peer_median_ratio: {
          $median: {
            input: "$ratio",
            method: "approximate"
          }
        }
      }
    }
  },
  {
    $set: {
      relative_ratio: {
        $divide: ["$ratio", "$peer_median_ratio"]
      }
    }
  },
  {
    $set: {
      flagged: {
        $lt: ["$relative_ratio", 0.7]
      }
    }
  },
  {
    $lookup: {
      from: "meters",
      localField: "_id",
      foreignField: "_id",
      as: "m"
    }
  },
  {
    $set: {
      actual_theft: {
        $first: "$m.label_theft"
      }
    }
  },
  {
    $group: {
      _id: {
        flagged: "$flagged",
        actual_theft: "$actual_theft"
      },
      meters: {
        $sum: 1
      }
    }
  },
  {
    $project: {
      _id: 0,
      flagged: "$_id.flagged",
      actual_theft: "$_id.actual_theft",
      meters: 1
    }
  },
  {
    $sort: {
      flagged: -1,
      actual_theft: -1
    }
  }
])
```
**Output** (executed in 2.07 s):
```json
{"meters": 707, "flagged": true, "actual_theft": true}
{"meters": 194, "flagged": true, "actual_theft": false}
{"meters": 43, "flagged": false, "actual_theft": true}
{"meters": 14056, "flagged": false, "actual_theft": false}
```

### Q7 · Result analysis – estimated yearly revenue leakage per discom
**Logic:** For flagged meters: (expected − actual daily kWh) × 365 × ₹/unit (`$switch` by category); grouped by discom.

```javascript
db.readings.aggregate([
  {
    $match: {
      $or: [
        {
          date: {
            $lt: ISODate("2025-04-01")
          }
        },
        {
          date: {
            $gte: ISODate("2025-10-01")
          }
        }
      ]
    }
  },
  {
    $group: {
      _id: "$meter_id",
      state: {
        $first: "$state"
      },
      discom: {
        $first: "$discom"
      },
      category: {
        $first: "$category"
      },
      base_avg: {
        $avg: {
          $cond: [
            {
              $lt: ["$date", ISODate("2025-04-01")]
            },
            "$kwh",
            "$$REMOVE"
          ]
        }
      },
      recent_avg: {
        $avg: {
          $cond: [
            {
              $gte: ["$date", ISODate("2025-10-01")]
            },
            "$kwh",
            "$$REMOVE"
          ]
        }
      }
    }
  },
  {
    $set: {
      ratio: {
        $divide: ["$recent_avg", "$base_avg"]
      }
    }
  },
  {
    $setWindowFields: {
      partitionBy: {
        state: "$state",
        category: "$category"
      },
      output: {
        peer_median_ratio: {
          $median: {
            input: "$ratio",
            method: "approximate"
          }
        }
      }
    }
  },
  {
    $set: {
      relative_ratio: {
        $divide: ["$ratio", "$peer_median_ratio"]
      }
    }
  },
  {
    $match: {
      relative_ratio: {
        $lt: 0.7
      }
    }
  },
  {
    $set: {
      lost_kwh_per_day: {
        $subtract: [
          {
            $multiply: ["$base_avg", "$peer_median_ratio"]
          },
          "$recent_avg"
        ]
      }
    }
  },
  {
    $set: {
      leak_inr_per_year: {
        $multiply: [
          "$lost_kwh_per_day",
          365,
          {
            $switch: {
              branches: [
                {
                  case: {
                    $eq: ["$category", "Domestic"]
                  },
                  then: 6.5
                },
                {
                  case: {
                    $eq: ["$category", "Commercial"]
                  },
                  then: 9.5
                },
                {
                  case: {
                    $eq: ["$category", "Industrial"]
                  },
                  then: 7.5
                }
              ],
              default: 2.0
            }
          }
        ]
      }
    }
  },
  {
    $group: {
      _id: {
        state: "$state",
        discom: "$discom"
      },
      flagged_meters: {
        $sum: 1
      },
      est_leakage_inr: {
        $sum: "$leak_inr_per_year"
      }
    }
  },
  {
    $project: {
      _id: 0,
      state: "$_id.state",
      discom: "$_id.discom",
      flagged_meters: 1,
      est_leakage_lakh_inr_per_year: {
        $round: [
          {
            $divide: ["$est_leakage_inr", 100000]
          },
          1
        ]
      }
    }
  },
  {
    $sort: {
      est_leakage_lakh_inr_per_year: -1
    }
  },
  {
    $limit: 5
  }
])
```
**Output** (executed in 1.91 s):
```json
{"flagged_meters": 156, "state": "Karnataka", "discom": "BESCOM", "est_leakage_lakh_inr_per_year": 42.1}
{"flagged_meters": 102, "state": "Maharashtra", "discom": "MSEDCL", "est_leakage_lakh_inr_per_year": 39.9}
{"flagged_meters": 84, "state": "Uttar Pradesh", "discom": "UPPCL", "est_leakage_lakh_inr_per_year": 35.7}
{"flagged_meters": 88, "state": "Tamil Nadu", "discom": "TNPDCL", "est_leakage_lakh_inr_per_year": 35.6}
{"flagged_meters": 72, "state": "Delhi", "discom": "BSES", "est_leakage_lakh_inr_per_year": 31.7}
```

### Q6 metrics (computed from the confusion matrix)
TP = 707, FP = 194, FN = 43, TN = 14056 → **precision 0.785**, **recall 0.943**, **F1 0.856**. Plain accuracy would be 0.984, which is misleading because 95 % of meters are honest.

### Q7 total
[{"_id": null, "meters": 901, "lakh": 308.0}]  → flagged meters and total estimated leakage in ₹ lakh per year.

### Q8 · Indexing experiment (`explain("executionStats")`)
```javascript
db.readings.find({ meter_id: "MTR000123", date: { $gte: ISODate("2025-12-02") } }).explain("executionStats")
db.readings.createIndex({ meter_id: 1, date: 1 })
```
|  | Stage | Docs examined | Docs returned | Time (ms) |
|---|---|---|---|---|
| Before index | COLLSCAN | 5,475,000 | 30 | 1246 |
| After index | IXSCAN | 30 | 30 | 3 |
Observation: the index cuts reads from 5,475,000 to 30. But the wide Q6 scan got slower with indexes (2.07 s → 4.34 s) – indexes help selective lookups, not full-collection analytics.

## 7. Correctness check – Spark SQL vs MongoDB (`results/06_spark_analytics.json`)
| Query | Same answer? | Spark result |
|---|---|---|
| Q1 revenue per category | ✔ yes | {"Industrial": 798158686.0, "Commercial": 322465425.0, "Domestic": 191080010.0, "Agricultural": 16507699.0} |
| Q2 high-value consumers (> Rs 5 lakh) | ✔ yes | {"Industrial": 732, "Commercial": 6} |
| Q3 top category | ✔ yes | "Industrial" |
| Q4 Commercial revenue by state (top-5) | ✔ yes | [["Karnataka", 52365355.0], ["Maharashtra", 44955311.0], ["Uttar Pradesh", 30470909.0]] |
| Q6 NTL rule confusion matrix | ✔ yes | {"Spark": [707, 194, 43, 14056], "MongoDB": [707, 194, 43, 14056]} |

## 8. Spark benchmarks (`results/07_benchmarks.json`, data read from HDFS)
| Test | Result |
|---|---|
| CSV size → Parquet size | 346.3 MiB → 87.7 MiB (74.7% smaller) |
| Median query time CSV → Parquet | 1.231 s → 0.228 s (5.4× faster) |
| 4 parallel tasks | 0.265 s |
| 6 parallel tasks | 0.284 s |
| 11 parallel tasks | 0.263 s |
| 20 parallel tasks | 0.274 s |
| 60 parallel tasks | 0.353 s |
| 135 parallel tasks | 0.383 s |
| Partition pruning (month filter) | 0.106 s → 0.041 s (2.59× faster) |
Local single-machine timings (4 cores), median of 4 runs after one warm-up run.

## 9. Spark features and model (links the AAT to the GridPulse report)
Features per meter (Spark window/aggregation): usage ratios vs own history and vs peers, rolling 7-day volatility, peak/off-peak change, weekend/weekday ratio, tamper events, low-usage days. Class-weighted Random Forest (19.0× weight for theft rows, comparable to the weighted loss in the report). Test set: 4,422 unseen meters (231 theft).
| Method | Precision | Recall | F1 | TP | FP | FN | TN |
|---|---|---|---|---|---|---|---|
| Q6 rule (MongoDB logic) | 0.781 | 0.939 | 0.853 | 217 | 61 | 14 | 4130 |
| Random Forest (Spark MLlib) | 0.854 | 0.987 | 0.916 | 228 | 39 | 3 | 4152 |
ROC-AUC 0.9991, PR-AUC 0.9833. Top features: rel_ratio_30 (0.332), rel_ratio_90 (0.321), ratio_90 (0.189), tamper_events_90d (0.053), low_day_frac (0.036).
*These scores are on generated labels – they show that the pipeline works, not real-world accuracy.*

## 10. Result analysis – business insights
* **Best category:** Industrial – ₹79.8 crore, 60% of the ₹132.8 crore total, from only 1,200 of 15,000 meters.
* **High-value consumers:** 738 meters pay more than ₹5 lakh a year; 732 of them are Industrial.
* **Best state:** Karnataka (₹22.8 crore) – and the highest estimated leakage: BESCOM ₹42.1 lakh/year from 156 flagged meters.
* **Theft detection:** the MongoDB rule finds 94.3% of thieves at 78.5% precision; the Spark model 98.7% / 85.4%. Inspecting ~901 flagged meters instead of 15,000 saves about 94% of site visits.
* **Seasonality:** synthetic data follows the real POSOCO pattern (r = 0.94); peers must be compared within the same season to avoid false alarms.

## 11. Limitations and next steps
Meter readings/labels are synthetic · daily (not 15-minute) data · single-machine cluster with replication 1 · tariffs illustrative · model scores on generated labels. Next: real discom data, Kafka + Spark Streaming, 1D-CNN + BiLSTM (PyTorch) on Spark windows as in the project report, Streamlit dashboard, multi-node HDFS / sharded MongoDB.
