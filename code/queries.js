// GridPulse AI - queries for mongosh:  mongosh gridpulse queries.js
use("gridpulse");

// Q1: Total billed amount (Rs) per consumer category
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
]).forEach(printjson);

// Q2a: Top-5 high-value consumers (yearly bill > Rs 5 lakh)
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
]).forEach(printjson);

// Q2b: How many high-value consumers, by category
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
]).forEach(printjson);

// Q3: Category with the highest total sales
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
]).forEach(printjson);

// Q3b: Bonus: top-3 states by revenue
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
]).forEach(printjson);

// Q4: MODIFIED query: revenue of category = "Commercial" by state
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
]).forEach(printjson);

// Q4b: Same function, new input: category = "Domestic"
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
]).forEach(printjson);

// Q5: Monthly consumption (GWh) and revenue (Rs crore)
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
]).forEach(printjson);

// Q6: NTL (theft) suspect detection + confusion matrix vs inspection labels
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
]).forEach(printjson);

// Q7: Estimated yearly revenue leakage (Rs lakh) of flagged meters, top-5 discoms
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
]).forEach(printjson);