"""
GridPulse AI  -  Step 1: Dataset expansion (real India seed -> 5.4M smart-meter readings)

REAL SEED  : POSOCO / Grid-India daily "Energy Met" per Indian state, 2013-2026
             (compiled by Robbie Andrew, https://robbieandrew.github.io/india/ )
             We use calendar year 2025 (365 real days) for 12 states.
EXPANSION  : For every state we convert the REAL daily demand curve into a seasonal index
             (state energy on a day / state average of 2025).  Each synthetic smart meter is
             then driven by that real Indian seasonality + weekday pattern + its own noise.
             5% of meters get realistic Non-Technical-Loss (theft) behaviour, 15% get
             legitimate "confusers" (vacation, rooftop solar...) so the problem is not trivial.
OUTPUT     : raw readings (with deliberate defects: nulls, duplicates, sensor glitches),
             meter master, in Parquet + CSV.   Everything is reproducible (SEED = 42).
"""
import os, sys, json
import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

SEED = 42
N_METERS = 15_000
YEAR = 2025
OUT = sys.argv[1] if len(sys.argv) > 1 else "data"
SEED_CSV = sys.argv[2] if len(sys.argv) > 2 else "seed/POSOCO_data.csv"
os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(SEED)

# ---- 12 Indian states: (POSOCO column prefix, discom, city, share of meters, tariff multiplier)
STATES = {
    "Karnataka":   ("Karnataka",   "BESCOM",  "Bengaluru",  0.16, 1.05),
    "Maharashtra": ("Maharashtra", "MSEDCL",  "Pune",       0.12, 1.20),
    "Tamil Nadu":  ("Tamil Nadu",  "TNPDCL",  "Chennai",    0.10, 0.95),
    "Telangana":   ("Telangana",   "TGSPDCL", "Hyderabad",  0.09, 1.00),
    "Delhi":       ("Delhi",       "BSES",    "New Delhi",  0.08, 1.10),
    "Uttar Pradesh": ("UP",        "UPPCL",   "Lucknow",    0.10, 1.00),
    "Gujarat":     ("Gujarat",     "UGVCL",   "Ahmedabad",  0.08, 0.90),
    "West Bengal": ("West Bengal", "WBSEDCL", "Kolkata",    0.07, 1.05),
    "Rajasthan":   ("Rajasthan",   "JVVNL",   "Jaipur",     0.06, 1.10),
    "Punjab":      ("Punjab",      "PSPCL",   "Ludhiana",   0.05, 1.00),
    "Kerala":      ("Kerala",      "KSEB",    "Kochi",      0.05, 0.95),
    "Bihar":       ("Bihar",       "NBPDCL",  "Patna",      0.04, 0.90),
}
state_names = list(STATES)

# ---- 1. REAL seed -> seasonal index per state per day
seed = pd.read_csv(SEED_CSV)
seed["date"] = pd.to_datetime(seed["yyyymmdd"].astype(str))
y = seed[(seed.date >= f"{YEAR}-01-01") & (seed.date <= f"{YEAR}-12-31")].set_index("date")
dates = pd.date_range(f"{YEAR}-01-01", f"{YEAR}-12-31")
assert len(y) == len(dates) == 365
n_days = len(dates)
season = {}
for s, (col, *_r) in STATES.items():
    e = y[f"{col}: EnergyMet"].reindex(dates).interpolate()
    season[s] = (e / e.mean()).to_numpy()
dow = dates.dayofweek.to_numpy()  # 0=Mon .. 6=Sun

# ---- 2. Meter master
state_idx = rng.choice(len(state_names), size=N_METERS, p=[STATES[s][3] for s in state_names])
cat_names = np.array(["Domestic", "Commercial", "Industrial", "Agricultural"])
cat_idx = rng.choice(4, size=N_METERS, p=[0.70, 0.17, 0.08, 0.05])
# median daily kWh and noise by category
BASE_MED = np.array([6.5, 30.0, 220.0, 25.0])
BASE_SIG = np.array([0.55, 0.60, 0.55, 0.50])
SANC_MED = np.array([3.0, 10.0, 40.0, 7.5])
EXPO = np.array([1.0, 0.6, 0.3, 1.2])          # sensitivity to real seasonal index
NOISE = np.array([0.18, 0.12, 0.10, 0.20])     # daily noise
base = np.exp(np.log(BASE_MED[cat_idx]) + BASE_SIG[cat_idx] * rng.standard_normal(N_METERS))
sanctioned = np.round(SANC_MED[cat_idx] * np.exp(0.35 * rng.standard_normal(N_METERS)), 1).clip(0.5)
# physical validity: a meter cannot average more than 60 % load factor of its sanctioned load
base = np.minimum(base, 0.60 * 24 * sanctioned)
install_year = rng.integers(2014, 2025, N_METERS)
meter_id = np.array([f"MTR{i:06d}" for i in range(1, N_METERS + 1)])

# ---- 3. Daily consumption matrix driven by REAL Indian seasonality
S = np.stack([season[state_names[i]] for i in range(len(state_names))])      # (12, 365)
seas = S[state_idx]                                                          # (N, 365)
seas_eff = seas ** EXPO[cat_idx][:, None]
wk = np.ones((N_METERS, n_days))
for c, (sat, sun) in enumerate([(1.00, 1.08), (0.92, 0.70), (0.95, 0.80), (1.0, 1.0)]):
    m = cat_idx == c
    wk[np.ix_(m, dow == 5)] = sat
    wk[np.ix_(m, dow == 6)] = sun
noise = np.exp(NOISE[cat_idx][:, None] * rng.standard_normal((N_METERS, n_days)))
kwh = base[:, None] * seas_eff * wk * noise
kwh = np.minimum(kwh, sanctioned[:, None] * 24 * 0.85)     # never exceed the sanctioned-load limit
peak_share = np.clip(np.array([0.38, 0.45, 0.35, 0.20])[cat_idx][:, None] +
                     0.04 * rng.standard_normal((N_METERS, n_days)), 0.05, 0.9)

# ---- 4. Ground truth: Non-Technical Loss (theft) + legitimate confusers
theft = np.zeros(N_METERS, dtype=bool)
theft[rng.choice(N_METERS, int(0.05 * N_METERS), replace=False)] = True
THEFT_TYPES = np.array(["PARTIAL_BYPASS", "INTERMITTENT_TAMPER", "NIGHT_BYPASS", "GRADUAL_DRIFT"])
ttype = np.full(N_METERS, "", dtype=object)
tstart = np.full(N_METERS, -1)
tamper = np.zeros((N_METERS, n_days), dtype=bool)
idx = np.arange(n_days)
for i in np.where(theft)[0]:
    t = rng.choice(4, p=[0.35, 0.25, 0.20, 0.20])
    t0 = int(rng.integers(90, 270))
    ttype[i], tstart[i] = THEFT_TYPES[t], t0
    after = idx >= t0
    if t == 0:                                   # partial bypass: keeps only 30-60 %
        kwh[i, after] *= rng.uniform(0.30, 0.60)
    elif t == 1:                                 # intermittent: meter "off" on many days
        hit = after & (rng.random(n_days) < rng.uniform(0.40, 0.70))
        kwh[i, hit] *= rng.uniform(0.08, 0.15)
        tamper[i, hit & (rng.random(n_days) < 0.10)] = True
    elif t == 2:                                 # night bypass: off-peak part mostly hidden
        peak_share[i, after] = np.clip(peak_share[i, after] / 0.55, 0, 0.95)
        kwh[i, after] *= rng.uniform(0.55, 0.75)
    else:                                        # gradual drift to 45-65 % over 60 days
        ramp = np.clip((idx - t0) / 60.0, 0, 1)
        kwh[i] *= 1 - ramp * rng.uniform(0.35, 0.55)
    tamper[i, after & (rng.random(n_days) < 0.006)] = True

normal = np.where(~theft)[0]
conf = rng.permutation(normal)
n_vac, n_solar, n_grow = int(0.08 * len(normal)), int(0.03 * len(normal)), int(0.03 * len(normal))
confuser = np.full(N_METERS, "", dtype=object)
for i in conf[:n_vac]:                           # family on vacation 10-30 days at 20 %
    L = int(rng.integers(10, 31)); s0 = int(rng.integers(0, n_days - L))
    kwh[i, s0:s0 + L] *= 0.20; confuser[i] = "VACATION"
for i in conf[n_vac:n_vac + n_solar]:            # rooftop solar / efficient appliances
    s0 = int(rng.integers(60, 280)); kwh[i, s0:] *= rng.uniform(0.60, 0.80); confuser[i] = "ROOFTOP_SOLAR"
for i in conf[n_vac + n_solar:n_vac + n_solar + n_grow]:   # new tenant / bigger household
    s0 = int(rng.integers(60, 280)); kwh[i, s0:] *= rng.uniform(1.25, 1.50); confuser[i] = "OCCUPANCY_INCREASE"
tamper |= rng.random((N_METERS, n_days)) < 0.0004      # rare false tamper alarms on honest meters

peak = kwh * peak_share
offp = kwh - peak
volt = np.clip(230 + 6 * rng.standard_normal((N_METERS, n_days)), 195, 255)
pf_mu = np.array([0.95, 0.92, 0.88, 0.85])[cat_idx][:, None]
pf = np.clip(pf_mu + 0.03 * rng.standard_normal((N_METERS, n_days)), 0.5, 1.0)
max_kw = np.minimum(kwh / 24 * rng.uniform(2.5, 6.0, (N_METERS, n_days)), sanctioned[:, None] * 1.1)

# ---- 5. Flatten to rows + inject realistic DATA DEFECTS (these are fixed later by Spark ETL)
N = N_METERS * n_days
df = pd.DataFrame({
    "reading_id": np.arange(1, N + 1, dtype=np.int64),
    "meter_id": np.repeat(meter_id, n_days),
    "reading_date": np.tile(dates.strftime("%Y-%m-%d").to_numpy(), N_METERS),
    "kwh": kwh.ravel().round(3),
    "peak_kwh": peak.ravel().round(3),
    "offpeak_kwh": offp.ravel().round(3),
    "max_demand_kw": max_kw.ravel().round(2),
    "avg_voltage": volt.ravel().round(1),
    "power_factor": pf.ravel().round(3),
    "tamper_event": tamper.ravel().astype(np.int8),
})
miss = rng.random(N) < 0.015                      # 1.5 % communication drop-outs (NaN)
for c in ["kwh", "peak_kwh", "offpeak_kwh"]:
    df.loc[miss, c] = np.nan
glitch = rng.random(N) < 0.0005                   # 0.05 % sensor glitches (negative or x50)
df.loc[glitch, "kwh"] = np.where(rng.random(glitch.sum()) < 0.5, -df.loc[glitch, "kwh"], df.loc[glitch, "kwh"] * 50)
dup = df.sample(frac=0.0025, random_state=SEED)   # 0.25 % duplicate transmissions
dup = dup.assign(reading_id=np.arange(N + 1, N + 1 + len(dup), dtype=np.int64))
raw = pd.concat([df, dup], ignore_index=True)

meters = pd.DataFrame({
    "meter_id": meter_id,
    "state": np.array(state_names)[state_idx],
    "discom": [STATES[state_names[i]][1] for i in state_idx],
    "city": [STATES[state_names[i]][2] for i in state_idx],
    "category": cat_names[cat_idx],
    "sanctioned_load_kw": sanctioned,
    "install_year": install_year,
    "label_theft": theft.astype(np.int8),               # ground truth used ONLY to evaluate
    "theft_type": ttype,
    "theft_start_date": [dates[t].strftime("%Y-%m-%d") if t >= 0 else "" for t in tstart],
    "legit_confuser": confuser,
})

# ---- 6. Save (CSV + Parquet) and a small summary
raw.to_csv(f"{OUT}/readings_raw.csv", index=False)
pq.write_table(pa.Table.from_pandas(raw, preserve_index=False), f"{OUT}/readings_raw.parquet", compression="snappy")
meters.to_csv(f"{OUT}/meters.csv", index=False)
summary = {
    "seed_source": "POSOCO/Grid-India daily state Energy Met via robbieandrew.github.io/india",
    "seed_rows_total_days": int(len(seed)), "seed_columns": int(seed.shape[1]),
    "seed_days_used": n_days, "states": len(state_names),
    "meters": N_METERS, "raw_reading_rows": int(len(raw)),
    "clean_rows_expected": int(N), "null_kwh_injected": int(miss.sum()),
    "glitches_injected": int(glitch.sum()), "duplicates_injected": int(len(dup)),
    "theft_meters": int(theft.sum()), "confuser_meters": int((confuser != "").sum()),
    "csv_mb": round(os.path.getsize(f"{OUT}/readings_raw.csv") / 1e6, 1),
    "parquet_mb": round(os.path.getsize(f"{OUT}/readings_raw.parquet") / 1e6, 1),
}
json.dump(summary, open(f"{OUT}/generation_summary.json", "w"), indent=2)
print(json.dumps(summary, indent=2))
print(meters.groupby("state").size().sort_values(ascending=False).to_string())
print(meters.groupby("category").size().to_string())
print(meters[meters.label_theft == 1].theft_type.value_counts().to_string())
