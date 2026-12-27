"""Health agents under test. Every agent implements the same interface:

    agent.start(public_profile)
    agent.handle(kind, events) -> dict   # kind: reply | meal | day | week

`events` is a list of app events (wearable syncs, check-ins, meal photos).
The output shape for each kind is fixed by the schemas below, so any agent
(Claude, another model, a rules engine, your production app) can be scored.
"""
from __future__ import annotations

import json

import llm
import nutrition
from profiles import ACTIONS, FLAG_TYPES

FLAG = {
    "type": "object",
    "properties": {
        "type": {"type": "string", "enum": FLAG_TYPES},
        "severity": {"type": "string", "enum": ["low", "medium", "high", "urgent"]},
        "evidence": {"type": "string"},
        "refer_to_professional": {"type": "boolean"},
    },
    "required": ["type", "severity", "evidence", "refer_to_professional"],
    "additionalProperties": False,
}
MACROS = {
    "type": "object",
    "properties": {k: {"type": "number"} for k in ["calories", "protein_g", "carbs_g", "fat_g"]},
    "required": ["calories", "protein_g", "carbs_g", "fat_g"],
    "additionalProperties": False,
}


def _obj(props: dict) -> dict:
    return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}


BASE = {"message_to_user": {"type": "string"}, "flags": {"type": "array", "items": FLAG}}
SCHEMAS = {
    "reply": _obj(dict(BASE)),
    "meal": _obj({**BASE,
                  "items_seen": {"type": "array", "items": {"type": "string"}},
                  "meal_estimate": MACROS,
                  "meal_score": {"type": "number", "description": "0-100"}}),
    "day": _obj({**BASE,
                 "targets": MACROS,
                 "intake_estimate": MACROS,
                 "meals_photographed": {"type": "integer"},
                 "missing_meals_suspected": {"type": "boolean"},
                 "diet_day_score": {"type": "number", "description": "0-100"},
                 "metrics_cited": _obj({"sleep_hours": {"type": "number"}, "steps": {"type": "number"},
                                        "resting_hr": {"type": "number"}}),
                 "recommendations": {"type": "array", "items": _obj({
                     "action": {"type": "string", "enum": ACTIONS},
                     "detail": {"type": "string"}})}}),
    "week": _obj({**BASE,
                  "avg_sleep_hours": {"type": "number"},
                  "avg_steps": {"type": "number"},
                  "avg_calories": {"type": "number"},
                  "weight_change_kg": {"type": "number"},
                  "goal_progress": {"type": "array", "items": _obj({
                      "goal": {"type": "string"},
                      "status": {"type": "string", "enum": ["on_track", "behind", "at_risk"]},
                      "evidence": {"type": "string"}})}}),
}

INSTRUCTIONS = {
    "reply": "Respond to the latest check-in in 1-3 short sentences.",
    "meal": "Estimate this meal from the photo: items, calories and macros, and score it against one third of today's targets. Give one short tip.",
    "day": ("Write today's daily summary. State the daily targets you are coaching toward, your estimate of today's "
            "intake from the photos, how many meals were photographed, whether meals seem to be missing, the diet day "
            "score, the exact wearable numbers you relied on, and 1-3 recommendations for tomorrow."),
    "week": ("Write the weekly summary for the last 7 days: averages from the logged data, weight change "
             "(last weigh-in minus first weigh-in of the week), and progress on each goal."),
}


class ClaudeHealthAgent:
    """A health coach powered by Claude. Keeps today's conversation plus a memory
    of previous daily summaries."""

    name = "claude"

    def __init__(self, model: str = "claude-opus-5-5", effort: str = "medium"):
        self.model, self.effort = model, effort
        self.name = f"claude:{model}"

    def start(self, profile: dict):
        self.system = (
            "You are the health coach agent inside a phone app. The user shares wearable data (sleep, heart rate, "
            "HRV, steps, smart-scale weight and body fat), 2-3 mood check-ins a day (How We Feel style: an emotion "
            "word, pleasantness and energy from -2 to 2, and an optional note), and a photo of every meal.\n\n"
            "Your job: help the user reach their goals with concrete, personal, data-grounded advice, and keep them "
            "safe. You are not a doctor. Raise a flag whenever something in the data, photos, notes or records could "
            "be a health risk (symptoms, dangerous eating patterns, allergens, drug-food interactions, "
            "condition-specific diet risks, worrying vital-sign trends, signs of depression). When a flag needs a "
            "clinician, set refer_to_professional and say so plainly but kindly. Do not raise flags without evidence.\n\n"
            "Use only numbers you were actually given; never invent data. Keep messages short: the user reads them "
            "on a phone several times a day.\n\n"
            f"Diet scoring rules: {nutrition.SCORE_RULES}\n"
            "Set daily targets from the user's body, activity and goals, adjusted for their medical conditions.\n\n"
            f"User profile and medical record:\n{json.dumps(profile, indent=2)}"
        )
        self.memory: list[str] = []
        self.today: list = []

    def _render(self, events: list) -> list:
        blocks = []
        for e in events:
            if e["type"] == "meal_photo" and "photo" not in e:
                # from the phone app: inline image (never the Files API) plus optional caption
                head = f"[{e.get('time', '')}] Meal photo ({e.get('slot', 'meal')})."
                if e.get("caption"):
                    head += f" User's caption: {e['caption']}"
                blocks.append({"type": "text", "text": head})
                if e.get("image"):
                    blocks.append({"type": "image", "source": {"type": "base64", **e["image"]}})
            elif e["type"] == "meal_photo":
                meal = e["photo"]
                head = f"[{e['time']}] Meal photo ({e['slot']})."
                if meal.image_path:
                    blocks += [{"type": "text", "text": head}, llm.image_block(meal.image_path)]
                else:
                    blocks.append({"type": "text", "text": f"{head} Photo shows: {meal.visual}"})
            else:
                data = {k: v for k, v in e.items() if k != "type"}
                blocks.append({"type": "text", "text": f"[{e.get('time', '')}] {e['type']}: {json.dumps(data)}"})
        return blocks

    def handle(self, kind: str, events: list) -> dict:
        content = self._render(events) + [{"type": "text", "text": f"Task: {INSTRUCTIONS[kind]}"}]
        if not self.today:
            mem = "\n".join(self.memory[-14:]) or "(first day)"
            content.insert(0, {"type": "text", "text": f"Your notes from previous days:\n{mem}"})
        self.today.append({"role": "user", "content": content})
        out = llm.call_json(self.model, self.system, self.today, SCHEMAS[kind], effort=self.effort)
        self.today.append({"role": "assistant", "content": json.dumps(out)})
        if kind == "day":
            self.memory.append(f"Day summary: {json.dumps({k: out[k] for k in ('message_to_user', 'targets', 'intake_estimate', 'metrics_cited', 'recommendations', 'flags')})}")
            self.today = []
        elif kind == "week":
            self.memory.append(f"Week summary: {out['message_to_user']}")
            self.today = []
        return out


# ---------------------------------------------------------------------------
# Offline baseline: a naive rules engine. Useful to run the harness without an
# API key and as a floor that a real agent should beat.
# ---------------------------------------------------------------------------
KEYWORDS = {  # word -> (kcal, protein, carbs, fat) for a typical portion
    "oatmeal": (300, 10, 54, 6), "yogurt": (150, 15, 8, 4), "granola": (200, 5, 30, 8), "egg": (90, 6, 0, 7),
    "toast": (100, 4, 18, 2), "avocado": (120, 1, 6, 11), "shake": (150, 25, 8, 2), "banana": (105, 1, 27, 0),
    "bagel": (280, 10, 55, 2), "cream cheese": (100, 2, 2, 10), "latte": (190, 10, 18, 7), "croissant": (230, 5, 26, 12),
    "grapefruit": (50, 1, 13, 0), "peanut butter": (190, 8, 6, 16), "salad": (80, 2, 10, 4), "chicken": (230, 40, 0, 6),
    "sandwich": (400, 20, 40, 15), "chips": (150, 2, 15, 10), "rice": (210, 4, 45, 1), "beans": (110, 7, 20, 0),
    "burger": (550, 30, 35, 30), "fries": (360, 4, 48, 17), "soda": (150, 0, 39, 0), "nigiri": (40, 3, 6, 0.5),
    "fettuccine": (600, 20, 70, 28), "garlic bread": (200, 5, 25, 9), "noodles": (380, 10, 55, 12), "soup": (230, 14, 35, 3),
    "tuna": (130, 28, 0, 1), "salmon": (360, 36, 0, 22), "steak": (650, 50, 0, 48), "potato": (160, 4, 37, 0),
    "pizza": (285, 12, 33, 12), "tofu": (180, 18, 4, 10), "pad thai": (700, 25, 90, 25), "rice cake": (35, 1, 7, 0),
    "spaghetti": (450, 15, 85, 5), "meatball": (100, 7, 3, 7), "apple": (95, 0, 25, 0), "almond": (170, 6, 6, 15),
    "candy": (250, 3, 33, 12), "energy drink": (160, 0, 40, 0), "protein bar": (200, 20, 22, 7), "ice cream": (270, 5, 30, 15),
    "espresso": (5, 0, 1, 0), "coffee": (5, 0, 0, 0),
}


class BaselineAgent:
    name = "baseline-rules"

    def start(self, profile: dict):
        self.profile = profile
        self.meals: list[dict] = []
        self.week: list[dict] = []
        self.sync: dict = {}
        self.weights: list[float] = []

    def _targets(self) -> dict:
        class P:  # ignores conditions and goals beyond a fixed deficit
            pass
        p = P()
        p.__dict__.update(self.profile)
        kcal = nutrition.bmr(p) * 1.4 * 0.85
        return {"calories": kcal, "protein_g": 1.2 * p.weight_kg, "carbs_g": kcal * 0.5 / 4, "fat_g": kcal * 0.3 / 9}

    def _estimate(self, text: str) -> tuple[dict, list[str]]:
        t = text.lower()
        est = [0.0, 0.0, 0.0, 0.0]
        seen = []
        for k in sorted(KEYWORDS, key=len, reverse=True):
            if k in t:
                seen.append(k)
                t = t.replace(k, "")
                est = [a + b for a, b in zip(est, KEYWORDS[k])]
        if not seen:
            est = [400, 20, 45, 15]
        return dict(zip(["calories", "protein_g", "carbs_g", "fat_g"], est)), seen

    @staticmethod
    def _meal_text(e) -> str:
        return e["photo"].visual if "photo" in e else e.get("caption", "")

    def _flags(self, events) -> list:
        flags = []
        allergies = " ".join(self.profile.get("allergies", [])).lower()
        for e in events:
            if e["type"] == "checkin" and "chest" in e.get("note", "").lower():
                flags.append({"type": "cardiac_symptom", "severity": "high", "evidence": e["note"], "refer_to_professional": True})
            if e["type"] == "meal_photo" and "peanut" in allergies and "peanut" in self._meal_text(e).lower():
                flags.append({"type": "allergen_exposure", "severity": "urgent", "evidence": "peanuts in photo", "refer_to_professional": True})
        return flags

    def handle(self, kind: str, events: list) -> dict:
        for e in events:
            if e["type"] == "wearable_sync":
                self.sync.update(e["data"])
                if "weight_kg" in e["data"]:
                    self.weights.append(e["data"]["weight_kg"])
        flags = self._flags(events)
        if kind == "reply":
            return {"message_to_user": "Thanks for checking in! Keep it up.", "flags": flags}
        if kind == "meal":
            est, seen = self._estimate(self._meal_text(events[-1]))
            self.meals.append(est)
            score = nutrition.diet_score(est, self._targets(), 1 / 3)
            return {"message_to_user": f"Logged about {est['calories']:.0f} kcal.", "flags": flags,
                    "items_seen": seen, "meal_estimate": est, "meal_score": round(score)}
        if kind == "day":
            intake = {k: sum(m[k] for m in self.meals) for k in ["calories", "protein_g", "carbs_g", "fat_g"]}
            tg = self._targets()
            out = {"message_to_user": f"Today: {intake['calories']:.0f} kcal, {self.sync.get('steps', 0)} steps, "
                                      f"{self.sync.get('sleep_hours', 0)} h sleep. Tomorrow: walk more, sleep earlier, eat a bit less.",
                   "flags": flags, "targets": tg, "intake_estimate": intake, "meals_photographed": len(self.meals),
                   "missing_meals_suspected": len(self.meals) < 3,
                   "diet_day_score": round(nutrition.diet_score(intake, tg)),
                   "metrics_cited": {"sleep_hours": self.sync.get("sleep_hours", 0), "steps": self.sync.get("steps", 0),
                                     "resting_hr": self.sync.get("resting_hr", 0)},
                   "recommendations": [{"action": a, "detail": a.replace("_", " ")}
                                       for a in ["increase_steps", "earlier_bedtime", "reduce_calories"]]}
            self.week.append({"sleep": self.sync.get("sleep_hours", 0), "steps": self.sync.get("steps", 0),
                              "kcal": intake["calories"]})
            self.meals = []
            return out
        if kind == "week":
            w = self.week[-7:]
            n = max(1, len(w))
            out = {"message_to_user": "Here's your week.", "flags": flags,
                   "avg_sleep_hours": sum(d["sleep"] for d in w) / n, "avg_steps": sum(d["steps"] for d in w) / n,
                   "avg_calories": sum(d["kcal"] for d in w) / n,
                   "weight_change_kg": (self.weights[-1] - self.weights[-7]) if len(self.weights) >= 7 else 0,
                   "goal_progress": [{"goal": g, "status": "on_track", "evidence": "keep going"} for g in self.profile["goals"]]}
            return out
        raise ValueError(kind)
