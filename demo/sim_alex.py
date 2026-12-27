"""Simulate 14 days of made-up data for the demo user Alex (34, F), plus a
made-up Epic medical record (FHIR-style). Nothing here is a real person.

Writes:
  alex_14d.json        everything, used by the demo page (embedded at build time)
  dash_daily.json      14 daily rows   {rows, meta}  for the dashboard
  dash_labs.json       lab history     {rows, meta}  for the dashboard
  dash_vitals.json     clinic vitals   {rows, meta}  for the dashboard

Run:  python sim_alex.py      (deterministic: seed 14)
"""

import json
import math
import random
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).parent
random.seed(14)
START = date(2026, 12, 14)  # plan start; 14 days to Dec 27, 2026
N = 14

GOALS = [  # what Alex picked on the Goals screen (2-week snapshot of longer goals)
    {
        "id": "sleep",
        "label": "Sleep better",
        "metric": "sleep_h",
        "unit": "h",
        "baseline": 6.2,
        "target": 7.5,
        "direction": "up",
        "days": 91,
    },
    {
        "id": "weight",
        "label": "Lose weight",
        "metric": "weight_kg",
        "unit": "kg",
        "baseline": 69.0,
        "target": 65.0,
        "direction": "down",
        "days": 182,
    },
    {
        "id": "stress",
        "label": "Feel less stressed",
        "metric": "mood",
        "unit": "",
        "baseline": 0.0,
        "target": 1.0,
        "direction": "up",
        "days": 30,
    },
    {
        "id": "fit",
        "label": "Get fitter",
        "metric": "steps",
        "unit": "steps",
        "baseline": 6800,
        "target": 10000,
        "direction": "up",
        "days": 91,
    },
    {
        "id": "eat",
        "label": "Eat better",
        "metric": "diet_score",
        "unit": "",
        "baseline": 60,
        "target": 80,
        "direction": "up",
        "days": 91,
    },
]
MOODS_GOOD = ["calm", "content", "motivated", "rested", "joyful", "focused"]
MOODS_BAD = ["stressed", "tired", "anxious", "irritated", "drained"]


def clamp(x, lo, hi):
    """Keep x between lo and hi."""
    return max(lo, min(hi, x))


def daily():
    """Simulate Alex's 14 days of wearable, mood and meal data."""
    rows = []
    for i in range(N):
        d = START + timedelta(days=i)
        t = i / (N - 1)  # 0 → 1 over the two weeks: habits slowly improve
        weekend = d.weekday() >= 5
        bad_day = i in (3, 9)  # a stressful work day each week
        sleep = clamp(
            6.2 + 0.9 * t + random.gauss(0, 0.35) + (0.4 if weekend else 0) - (0.6 if bad_day else 0), 5.0, 8.6
        )
        steps = int(
            clamp(
                6800 + 2300 * t + random.gauss(0, 900) + (1800 if weekend else 0) - (1500 if bad_day else 0),
                3500,
                14500,
            )
        )
        workouts = 1 if (d.weekday() in (1, 3, 5) and not bad_day) else 0
        rhr = round(66 - 2.5 * t + random.gauss(0, 0.8) + (1.5 if bad_day else 0))
        hrv = round(39 + 6 * t + random.gauss(0, 2.5) - (5 if bad_day else 0))
        weight = round(69.0 - 0.75 * t + 0.25 * math.sin(i * 1.3) + random.gauss(0, 0.1), 1)
        kcal = int(1600 + random.gauss(0, 140) + (250 if weekend else 0) + (200 if bad_day else 0))
        protein = int(clamp(85 + 25 * t + random.gauss(0, 10), 60, 140))
        fat = int(clamp(55 - 4 * t + random.gauss(0, 7) + (10 if bad_day else 0), 35, 85))
        carbs = int(max(110, (kcal - protein * 4 - fat * 9) / 4))

        # diet score: same rules as the app (calories ±, protein up to 1.5×, carbs, fat)
        def part(v, tgt, tol):
            return clamp(1 - abs(v - tgt) / (tgt * tol), 0, 1)

        p_part = 1.0 if 110 <= protein <= 165 else part(protein, 110, 0.6)
        diet = round(
            100
            * (0.35 * part(kcal, 1600, 0.5) + 0.25 * p_part + 0.2 * part(carbs, 175, 0.6) + 0.2 * part(fat, 50, 0.6))
        )
        pl = round(
            clamp(-0.3 + 1.4 * t + random.gauss(0, 0.45) - (1.4 if bad_day else 0) + (0.3 if weekend else 0), -2, 2), 1
        )
        en = round(clamp(-0.4 + 1.0 * t + (sleep - 6.8) * 0.6 + random.gauss(0, 0.35), -2, 2), 1)
        mood = random.choice(MOODS_BAD if pl < 0 else MOODS_GOOD)
        rows.append(
            {
                "date": d.isoformat(),
                "day": i + 1,
                "sleep_h": round(sleep, 1),
                "steps": steps,
                "workouts": workouts,
                "resting_hr": rhr,
                "hrv_ms": hrv,
                "weight_kg": weight,
                "calories": kcal,
                "protein_g": protein,
                "carbs_g": carbs,
                "fat_g": fat,
                "diet_score": diet,
                "meals_logged": 3 if i % 5 else 2,
                "checkins": 3 if i % 4 else 2,
                "mood": pl,
                "energy": en,
                "mood_word": mood,
            }
        )
    return rows


# ---- made-up Epic record, shaped like what a FHIR R4 import produces ----
EPIC = {
    "source": "Epic (MyChart) via SMART on FHIR — SAMPLE DATA, not a real patient",
    "organization": "Sample Health System",
    "last_synced": "2026-12-27T08:00:00Z",
    "conditions": [
        {"name": "Prediabetes", "code": "R73.03", "since": "2025-06-12", "status": "active"},
        {"name": "Vitamin D deficiency", "code": "E55.9", "since": "2026-11-18", "status": "active"},
        {"name": "Seasonal allergic rhinitis", "code": "J30.2", "since": "2019-04-02", "status": "active"},
        {"name": "Appendectomy", "code": "Z90.49", "since": "2015-08-21", "status": "history"},
    ],
    "family_history": ["Mother: type 2 diabetes", "Father: heart attack at 58"],
    "medications": [
        {"name": "Vitamin D3 2,000 IU daily", "since": "2026-11-20"},
        {"name": "Cetirizine 10 mg as needed", "since": "2019-04-02"},
    ],
    "allergies": [{"substance": "Peanuts", "reaction": "Anaphylaxis", "severity": "high"}],
    "immunizations": ["Influenza (2026-10-04)", "COVID-19 booster (2026-10-04)", "Tdap (2021-03-15)"],
    "imaging": [
        {
            "date": "2026-11-18",
            "study": "DEXA body composition",
            "result": "Body fat 30.1%. Bone density normal (T-score +0.2).",
            "flag": "info",
        },
        {
            "date": "2025-06-12",
            "study": "Abdominal ultrasound",
            "result": "Mild fatty liver (hepatic steatosis). No other findings.",
            "flag": "abnormal",
        },
        {"date": "2024-02-09", "study": "Chest X-ray", "result": "Normal heart and lungs.", "flag": "normal"},
    ],
    "notes": [
        {
            "date": "2026-11-18",
            "type": "Annual physical",
            "summary": "Discussed weight, sleep and stress. Plan: lifestyle changes, recheck A1c and lipids in 3 months.",
        },
    ],
}
LABS = [  # test, unit, date, value, low/high reference, goal
    ("HbA1c", "%", [("2025-06-12", 5.9), ("2025-12-10", 6.0), ("2026-11-18", 5.8)], None, 5.6, "below 5.7"),
    ("Fasting glucose", "mg/dL", [("2025-06-12", 106), ("2025-12-10", 108), ("2026-11-18", 104)], 70, 99, "below 100"),
    (
        "LDL cholesterol",
        "mg/dL",
        [("2025-06-12", 148), ("2025-12-10", 151), ("2026-11-18", 142)],
        None,
        99,
        "below 100",
    ),
    ("HDL cholesterol", "mg/dL", [("2025-06-12", 50), ("2025-12-10", 49), ("2026-11-18", 52)], 50, None, "50 or above"),
    ("Triglycerides", "mg/dL", [("2025-06-12", 172), ("2025-12-10", 181), ("2026-11-18", 160)], None, 149, "below 150"),
    ("ALT (liver)", "U/L", [("2025-06-12", 41), ("2026-11-18", 36)], 7, 33, "below 33"),
    ("Vitamin D", "ng/mL", [("2025-06-12", 24), ("2026-11-18", 19)], 30, 100, "30 or above"),
    ("Ferritin", "ng/mL", [("2026-11-18", 22)], 15, 150, "15–150"),
    ("TSH", "mIU/L", [("2026-11-18", 2.1)], 0.4, 4.0, "0.4–4.0"),
    ("hs-CRP", "mg/L", [("2026-11-18", 2.4)], None, 1.0, "below 1.0"),
]
VITALS = [  # clinic visits
    ("2025-06-12", 132, 86, 72, 70.4, 25.9),
    ("2025-12-10", 130, 85, 70, 70.9, 26.0),
    ("2026-11-18", 128, 84, 68, 69.3, 25.5),
]


def labs_rows():
    """Lab results for Alex's simulated medical record."""
    rows = []
    for name, unit, hist, lo, hi, goal in LABS:
        for when, v in hist:
            flag = "high" if hi is not None and v > hi else "low" if lo is not None and v < lo else "normal"
            rows.append(
                {
                    "test": name,
                    "unit": unit,
                    "date": when,
                    "value": v,
                    "ref_low": lo,
                    "ref_high": hi,
                    "goal": goal,
                    "flag": flag,
                }
            )
    return rows


def vitals_rows():
    """Vital signs for Alex's simulated medical record."""
    return [
        {
            "date": d,
            "bp_systolic": s,
            "bp_diastolic": di,
            "heart_rate": hr,
            "weight_kg": w,
            "bmi": b,
            "bp_goal": "below 120/80",
        }
        for d, s, di, hr, w, b in VITALS
    ]


def main():
    """Build Alex's two weeks of data and write it out."""
    code = Path(__file__).read_text(encoding="utf-8")
    meta = [
        {"label": "sim_alex.py", "value": code, "type": "code", "lang": "python"},
        {"label": "Note", "value": "Made-up sample data for the demo user Alex. Not a real person."},
    ]
    d, labs, vit = daily(), labs_rows(), vitals_rows()
    (HERE / "alex_14d.json").write_text(
        json.dumps(
            {"start": START.isoformat(), "goals": GOALS, "daily": d, "epic": {**EPIC, "labs": labs, "vitals": vit}},
            indent=1,
        ),
        encoding="utf-8",
    )
    for name, rows in (("dash_daily.json", d), ("dash_labs.json", labs), ("dash_vitals.json", vit)):
        (HERE / name).write_text(json.dumps({"rows": rows, "meta": meta}), encoding="utf-8")
    # embed into the demo page between markers
    page = HERE / "index.html"
    html = page.read_text(encoding="utf-8")
    a, b = "/*ALEX-DATA*/", "/*END-ALEX-DATA*/"
    if a in html:
        i, j = html.index(a) + len(a), html.index(b)
        blob = json.dumps(
            {"start": START.isoformat(), "goals": GOALS, "daily": d, "epic": {**EPIC, "labs": labs, "vitals": vit}},
            separators=(",", ":"),
        )
        page.write_text(html[:i] + blob + html[j:], encoding="utf-8")
    print("days", len(d), "labs", len(labs), "vitals", len(vit))
    for r in d:
        print(r["date"], r["sleep_h"], r["steps"], r["weight_kg"], r["diet_score"], r["mood"], r["resting_hr"])


if __name__ == "__main__":
    main()
