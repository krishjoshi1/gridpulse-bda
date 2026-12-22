"""Builds deck/GridPulse_Theft_Risk_Score_no_notes.pptx. Numbers come from results/10_risk_score.json and results/05_mongo_queries.json."""
import calendar, json, sys
sys.path.insert(0, "code")
from pptx_helpers import *
import risk_score as RS

R = json.load(open("results/10_risk_score.json")); OLD = json.load(open("results/05_mongo_queries.json"))["Q6_metrics"]
A, H = R["all"], R["held_out"]; hi, me, lo = A["High"], A["Medium"], A["Low"]
thieves = hi["thieves"] + me["thieves"] + lo["thieves"]; old_n = OLD["TP"] + OLD["FP"]
prec, rec = hi["thieves"] / hi["meters"], hi["thieves"] / thieves
hprec, hrec = H["High"]["thieves"] / H["High"]["meters"], H["High"]["thieves"] / sum(v["thieves"] for v in H.values())
false_new = hi["meters"] - hi["thieves"]
ORANGE = "C96A00"; SRC = "results/10_risk_score.json"
D = Deck("GRIDPULSE AI  /  THEFT RISK SCORE")

# 1 cover
s = D.slide(NAVY)
D.text(s, 0.72, 0.6, 11.8, 0.35, "BIG DATA ANALYTICS  /  AAT  –  NEW FEATURE", 14, True, SAFFRON)
D.text(s, 0.72, 1.3, 11.8, 1.1, "Theft Risk Score", 56, True, WHITE)
D.text(s, 0.76, 2.5, 11.8, 0.7, "Which meter should we inspect first?", 32, True, MINT)
D.text(s, 0.78, 3.4, 11.3, 0.9, "GridPulse AI now gives every smart meter a score from 0 to 100, calculated inside MongoDB", 20, False, "E0ECEB")
D.text(s, 0.78, 4.45, 11.8, 0.4, "Krish Joshi (1BM24CD030)   ·   Zoori Khanum (1BM24CD070)   ·   Sanjita S (1BM24CD058)", 16, True, WHITE)
D.text(s, 0.78, 4.88, 11.8, 0.3, "B.M.S. College of Engineering, Bengaluru  ·  Dept. of CSE (Data Science)  ·  AY 2026–27", 12.5, False, "A9C0C1")
for i, (b, t) in enumerate([("15,000", "meters scored"), ("5.47 million", "daily readings used"), (f"{R['seconds']:.0f} seconds", "to score every meter on one laptop")]):
    D.text(s, 0.76 + i * 4.05, 5.65, 3.9, 0.66, b, 31, True, SAFFRON); D.text(s, 0.78 + i * 4.05, 6.35, 3.9, 0.4, t, 14, False, WHITE)

# 2 why
s = D.slide(); D.header(s, "01 / WHY WE ADDED IT", "Yes or no was not enough", "Our earlier query (Q6) only said “suspicious” or “not suspicious”.", "results/05_mongo_queries.json (Q6)")
D.card(s, 0.60, 2.0, 5.93, 4.15, "Before: Q6 rule", ORANGE)
D.text(s, 0.8, 2.6, 5.5, 0.9, f"{old_n} meters", 40, True, NAVY)
D.bullets(s, 0.8, 3.6, 5.5, 2.4, ["One long list, every meter looks equally suspicious", f"**{OLD['FP']} false alarms**: honest consumers would get an inspection", "Uses one signal only: the fall in usage", "Does not tell us **why** a meter is suspicious"], 16, gap=9)
D.card(s, 6.80, 2.0, 5.93, 4.15, "Now: Theft Risk Score")
D.text(s, 7.0, 2.6, 5.5, 0.9, "0 to 100", 40, True, TEAL)
D.bullets(s, 7.0, 3.6, 5.5, 2.4, ["Meters are ranked, so the riskiest come first", "Three levels: **High, Medium and Low**", "Uses three signals together", "Shows the points, so every score has a **reason**"], 16, gap=9)
D.callout(s, "Inspectors have limited time. A ranked list tells them where to go first.")

# 3 rules
s = D.slide(); D.header(s, "02 / HOW IT WORKS", "Three signals add up to 100 points", "Each signal gives points. The total decides the level.", "code/risk_score.py")
def rng(rules, unit): return [f"{l}{unit} or more" for l, _ in rules], [p for _, p in rules]
cols = [("Usage drop", 60, "How much usage fell compared with similar meters (same state and category)", RS.DROP_POINTS, " %"),
        ("Tamper events", 25, "How many times the meter raised a tamper alarm in the year", RS.TAMPER_POINTS, ""),
        ("Night usage", 15, "Fall in the night share of usage, in percentage points: a sign of night bypass", RS.NIGHT_POINTS, "")]
for i, (t, mx, d, rules, u) in enumerate(cols):
    x = 0.60 + i * 4.11; D.card(s, x, 2.0, 3.91, 3.45, t, tsize=19)
    D.text(s, x + 2.1, 2.1, 1.62, 0.45, f"max {mx}", 16, True, ORANGE, align="r")
    D.text(s, x + 0.2, 2.62, 3.5, 0.85, d, 13.5, False, TEXT)
    D.table(s, x + 0.2, 3.52, 3.51, [["If it is", "Points"]] + [[f"{l}{u} or more", f"+{p}"] for l, p in rules], [2.4, 1.1], row_h=0.35, size=13, align=["l", "r"])
for i, (n, r, t, c) in enumerate([("HIGH", f"{RS.HIGH}–100", "inspect first", RED), ("MEDIUM", f"{RS.MEDIUM}–{RS.HIGH-1}", "watch or phone", ORANGE), ("LOW", f"0–{RS.MEDIUM-1}", "no action", GREEN)]):
    x = 0.60 + i * 4.11; D.rect(s, x, 5.68, 3.91, 0.58, fill=c, line=None)
    D.text(s, x + 0.1, 5.68, 3.71, 0.58, f"{n}  {r}  ·  {t}", 15, True, WHITE, align="c", anchor="m")
D.callout(s, "Example: 30 % drop (45) + 1 tamper event (10) + night fall of 32 (15) = 70 → HIGH")

# 4 query
s = D.slide(); D.header(s, "03 / MONGODB QUERY", "The whole score is one aggregation pipeline", f"MongoDB reads 5.47 million documents and scores 15,000 meters in about {R['seconds']:.0f} seconds.", "code/risk_score.py (shortened for the slide)")
D.code(s, 0.60, 2.0, 7.0, 4.25, ["db.readings.aggregate([", "  { $group: { _id: \"$meter_id\", ... } },", "  { $setWindowFields: {", "      partitionBy: { state, category },", "      output: { peer_ratio: { $median: ... } } } },",
  "  { $set: { drop_points: { $switch: {", "      branches: [", "        { case: { $gte: [\"$drop_pct\", 40] }, then: 60 },", "        { case: { $gte: [\"$drop_pct\", 30] }, then: 45 },", "        ... ], default: 0 } } } },",
  "  { $set: { score: { $add: [\"$drop_points\",", "      \"$tamper_points\", \"$night_points\"] } } },", "  { $set: { level: { $switch: ... } } },", "  { $out: \"risk_scores\" }", "])"], size=12.5, title="MONGODB")
D.table(s, 7.85, 2.0, 4.88, [["Stage", "What it does"], ["$group", "Makes one row per meter: usage before and after"], ["$setWindowFields", "Finds the middle value for similar meters"], ["$switch", "Turns each signal into points"], ["$add", "Adds the points into one score"], ["$out", "Saves a new collection"]], [1.9, 3.0], row_h=0.70, size=13, bold_first_col=True, head_h=0.45)
D.callout(s, "Before = January to March.  After = October to December.  Theft labels are never used in the score.")

# 5 examples
ex = R["examples"]; ids = ["MTR001443", "MTR010365", "MTR008020"]; nm = ["Night-bypass thief", "Rooftop solar home (honest)", "Normal home"]; colr = [RED, ORANGE, GREEN]
def rel(m):
    v = [x["units_kwh"] / calendar.monthrange(2025, i + 1)[1] for i, x in enumerate(ex[m]["months"])]; b = sum(v[:3]) / 3; return [round(100 * x / b) for x in v]
s = D.slide(); D.header(s, "04 / EXAMPLES", "Three meters, three different scores", "Daily usage each month, as a percentage of the meter’s own January–March average.", SRC)
D.card(s, 0.60, 2.0, 6.7, 4.25)
D.chart(s, XL_CHART_TYPE.LINE, 0.7, 2.1, 6.5, 4.05, list(calendar.month_abbr)[1:], {f"{m}": rel(m) for m in ids}, colors=colr, numfmt='0"%"', legend=True, labels=False, font=12, vmin=0, vmax=200, major=50)
rows = [["", "Usage drop", "Tamper", "Night fall", "Score"]]
for i, m in enumerate(ids):
    e = ex[m]; y = 2.0 + i * 1.45
    D.rect(s, 7.55, y, 5.18, 1.35, fill=WHITE, line=BORDER)
    D.text(s, 7.7, y + 0.1, 3.4, 0.35, f"{m}", 15, True, NAVY); D.text(s, 7.7, y + 0.42, 3.5, 0.3, nm[i], 13, False, MUTED)
    D.text(s, 7.7, y + 0.8, 3.7, 0.4, f"{e['drop_points']} drop + {e['tamper_points']} tamper + {e['night_points']} night", 13, False, TEXT)
    D.text(s, 11.3, y + 0.12, 1.3, 0.7, str(e["score"]), 36, True, colr[i], align="c", anchor="m"); D.text(s, 11.3, y + 0.86, 1.3, 0.3, e["level"].upper(), 13, True, colr[i], align="c")
D.callout(s, "The solar home also uses less grid power, but it has no other warning sign, so it is only Medium.")

# 6 results
s = D.slide(); D.header(s, "05 / RESULTS", f"False alarms fell from {OLD['FP']} to {false_new}", f"We compared the list with the {thieves} known thieves in our simulated dataset.", f"{SRC}; results/05_mongo_queries.json (Q6)")
D.table(s, 0.60, 2.0, 6.6, [["", "Old Q6 list", "New High list"], ["Meters to inspect", f"{old_n}", f"{hi['meters']}"], ["Real thieves in the list", f"{OLD['TP']}", f"{hi['thieves']}"], ["False alarms", f"{OLD['FP']}", f"**{false_new}**"], ["Precision", f"{OLD['TP']/old_n:.1%}", f"**{prec:.1%}**"], ["Thieves caught (recall)", f"{OLD['TP']/thieves:.1%}", f"{rec:.1%}"]], [2.8, 1.8, 1.9], row_h=0.54, size=15, bold_first_col=True, align=["l", "r", "r"])
D.text(s, 0.60, 5.42, 6.6, 0.8, f"Fair test: we chose the points on half of the meters. On the other half, precision was {hprec:.1%} and recall was {hrec:.1%}.", 14, False, TEXT)
D.card(s, 7.45, 2.0, 5.28, 4.2, "Where the real thieves are")
for i, (k, v, c) in enumerate([("High", hi, RED), ("Medium", me, ORANGE), ("Low", lo, GREEN)]):
    y = 2.75 + i * 1.1
    D.text(s, 7.65, y - 0.06, 4.8, 0.34, f"**{k}**: {v['thieves']} thieves among {v['meters']:,} meters", 14.5)
    D.rect(s, 7.69, y + 0.36, 4.75, 0.26, fill=TRACK, line=None)
    if v["thieves"]: D.rect(s, 7.69, y + 0.36, 4.75 * v["thieves"] / thieves, 0.26, fill=c, line=None)
D.callout(s, f"The High list has {OLD['TP']-hi['thieves']} fewer thieves than Q6, but the rest are all in Medium. None were scored Low.")

# 7 modify
c80 = R["high_80_check"]["High"]
s = D.slide(); D.header(s, "06 / LIVE DEMO", "Change one number and the list changes", "We can modify the query in front of you.", SRC)
D.code(s, 0.60, 2.0, 5.9, 2.85, ["bash demo.sh risk", "bash demo.sh risk top 10", "bash demo.sh risk MTR001443", "bash demo.sh risk high 80", "bash demo.sh risk check"], size=20, title="COMMANDS WE RUN")
D.text(s, 0.60, 5.05, 5.9, 1.2, ["**top 10**: the inspection list", "**high 80**: a stricter limit for the High level", "**check**: compares the levels with the known thieves"], 14, spacing=3)
D.table(s, 6.80, 2.0, 5.93, [["High limit", "60 (now)", "80 (stricter)"], ["Meters in High", f"{hi['meters']}", f"{c80['meters']}"], ["Real thieves in High", f"{hi['thieves']}", f"{c80['thieves']}"], ["False alarms", f"{false_new}", f"{c80['meters']-c80['thieves']}"], ["Thieves caught in High", f"{rec:.0%}", f"{c80['thieves']/thieves:.0%}"]], [2.6, 1.6, 1.8], row_h=0.57, size=15, bold_first_col=True, align=["l", "r", "r"])
D.text(s, 6.80, 5.05, 5.93, 1.2, "A stricter limit gives a shorter list with fewer false alarms, but it leaves more thieves for later. The company can pick the limit that suits its number of inspectors.", 14)
D.callout(s, "Higher limit = fewer visits, fewer false alarms.  Lower limit = more thieves caught.")

# 8 close
s = D.slide(); D.header(s, "07 / CONCLUSION", "What we gained and what is still limited", "The feature is useful, but the numbers come from simulated meters.", "code/01_generate_dataset.py")
D.card(s, 0.60, 2.0, 5.93, 4.15, "What we gained")
D.bullets(s, 0.8, 2.65, 5.5, 3.4, ["A ranked list in place of a yes or no answer", f"Precision went from {OLD['TP']/old_n:.0%} to {prec:.0%}", "Every score shows its reasons", "The limits and points are easy to change", "It runs fully inside MongoDB"], 16.5, gap=11)
D.card(s, 6.80, 2.0, 5.93, 4.15, "Limits to remember", ORANGE)
D.bullets(s, 7.0, 2.65, 5.5, 3.4, ["Meters and theft labels are **simulated**, so real results will be lower", "All simulated thefts start between April and September, which suits our before and after months", "A consumer with rooftop solar can still look risky", "A score is a reason to inspect, **not proof of theft**"], 16.5, gap=11)
D.callout(s, "Next step: run the score every month and add a “has solar” field to remove those false alarms.")
D.prs.save("deck/GridPulse_Theft_Risk_Score_no_notes.pptx")
