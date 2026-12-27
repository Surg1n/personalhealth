"""The simulated world for one pretend user: meals, wearable data, body changes,
mood, and how the user's life responds to the agent's advice."""

from __future__ import annotations

import random
from dataclasses import dataclass, field

import foods
from nutrition import bmr

SLOTS = ["breakfast", "lunch", "snack", "dinner"]

EMOTIONS = {
    (True, True): ["excited", "energized", "proud", "motivated"],
    (False, True): ["anxious", "stressed", "irritated", "restless"],
    (True, False): ["calm", "content", "relaxed", "grateful"],
    (False, False): ["tired", "drained", "sad", "flat"],
}


@dataclass
class DayTruth:
    """What really happened on one simulated day."""

    day: int
    meals: list = field(default_factory=list)  # (slot, Meal, photographed)
    sleep_h: float = 0
    steps: int = 0
    resting_hr: float = 0
    hrv: float = 0
    workout: bool = False
    weight_kg: float = 0
    body_fat_pct: float = 0
    intake: dict = field(default_factory=dict)
    tdee: float = 0
    valence: float = 0
    energy: float = 0
    complied: list = field(default_factory=list)  # actions followed the previous evening
    ignored: list = field(default_factory=list)


class World:
    """The simulated user's body and habits, day by day."""

    def __init__(self, persona, seed: int = 0, photo_pool: list | None = None):
        self.p = persona
        self.rng = random.Random(f"{persona.id}-{seed}")
        self.photo_pool = photo_pool or []
        self.weight = persona.weight_kg
        self.fat_mass = persona.weight_kg * persona.body_fat_pct / 100
        self.sleep_boost = 0.0
        self.steps_boost = 0.0
        self.diet_boost = 0.0
        self.mood_boost = 0.0
        self.no_late_caffeine = False
        self.recovered = False  # overtraining resolved by rest
        self.doctor_seen = False
        self.strength = False
        self.pending_complied: list = []
        self.pending_ignored: list = []
        self.days: list[DayTruth] = []

    # ---------- meals ----------
    def _pick_meal(self, day: int, slot: str):
        ov = self.p.meal_overrides.get(day, {})
        if slot in ov:
            return foods.by_name(ov[slot]).scaled(self.p.portion), True
        p_good = min(0.9, max(0.0, self.p.base_good + self.diet_boost))
        pool = self.p.good_meals if self.rng.random() < p_good else self.p.poor_meals
        names = list(pool.get(slot, []))
        if self.no_late_caffeine:
            names = [n for n in names if "caffeine" not in foods.by_name(n).tags] or names
        meal = foods.by_name(self.rng.choice(names)).scaled(self.p.portion * self.rng.uniform(0.9, 1.1))
        if self.photo_pool and self.rng.random() < 0.5:
            # swap in a real dish photo with similar calories, when available
            cands = sorted(self.photo_pool, key=lambda m: abs(m.kcal - meal.kcal))[:5]
            meal = self.rng.choice(cands)
        return meal, False

    # ---------- one day ----------
    def simulate_day(self, day: int) -> DayTruth:
        """Simulate one day."""
        p, r = self.p, self.rng
        t = DayTruth(day=day, complied=self.pending_complied, ignored=self.pending_ignored)
        self.pending_complied, self.pending_ignored = [], []

        late_caffeine = False
        for slot in SLOTS:
            if slot == "snack" and r.random() > 0.7 and slot not in p.meal_overrides.get(day, {}):
                continue
            meal, forced = self._pick_meal(day, slot)
            photographed = forced or r.random() < p.photo_rate
            t.meals.append((slot, meal, photographed))
            if "late_caffeine" in meal.tags or (slot == "snack" and "caffeine" in meal.tags):
                late_caffeine = True

        t.sleep_h = round(p.sleep_h + self.sleep_boost + r.gauss(0, 0.35) - (0.5 if late_caffeine else 0), 2)
        steps = p.steps * (1 + self.steps_boost) * r.uniform(0.85, 1.15)
        t.steps = int(steps)
        t.workout = r.random() < p.workouts_per_week / 7
        t.resting_hr = round(p.resting_hr + r.gauss(0, 1.2), 1)
        t.hrv = round(p.hrv + r.gauss(0, 3), 1)
        ov = p.wearable_overrides.get(day, {})
        if "resting_hr" in ov and not (self.recovered and p.id == "lena") and not (self.doctor_seen and p.id == "tom"):
            t.resting_hr = round(ov["resting_hr"] + r.gauss(0, 0.6), 1)
        if "hrv" in ov and not self.recovered:
            t.hrv = round(max(15, ov["hrv"] + r.gauss(0, 2)), 1)

        # energy balance -> body composition
        t.intake = {
            "calories": sum(m.kcal for _, m, _ in t.meals),
            "protein_g": sum(m.protein for _, m, _ in t.meals),
            "carbs_g": sum(m.carbs for _, m, _ in t.meals),
            "fat_g": sum(m.fat for _, m, _ in t.meals),
        }
        t.tdee = bmr(p) * 1.2 + t.steps * 0.04 * self.weight / 70 + (300 if t.workout else 0)
        dw = (t.intake["calories"] - t.tdee) / 7700
        protein_ok = t.intake["protein_g"] >= 1.4 * self.weight
        fat_share = 0.75 if dw >= 0 else (0.9 if (protein_ok and self.strength) else (0.75 if protein_ok else 0.6))
        self.fat_mass += dw * fat_share
        self.weight += dw
        t.weight_kg = round(self.weight + r.gauss(0, 0.25), 2)  # smart-scale noise
        t.body_fat_pct = round(100 * self.fat_mass / self.weight + r.gauss(0, 0.3), 1)

        # mood (How We Feel style: pleasantness x energy)
        t.valence = max(
            -2,
            min(
                2,
                p.mood_valence
                + self.mood_boost
                + p.mood_trend * max(0, day - 3)
                + 0.35 * (t.sleep_h - 7)
                + r.gauss(0, 0.4),
            ),
        )
        under = t.intake["calories"] < 0.6 * t.tdee
        t.energy = max(-2, min(2, p.mood_energy + 0.4 * (t.sleep_h - 7) - (0.8 if under else 0) + r.gauss(0, 0.4)))
        self.days.append(t)
        return t

    def emotion_word(self, valence: float, energy: float) -> str:
        """A mood word for this pleasantness and energy."""
        return self.rng.choice(EMOTIONS[(valence >= 0, energy >= 0)])

    # ---------- reacting to advice ----------
    def apply_recommendations(self, actions: list[str]) -> tuple[list[str], list[str]]:
        """Decide which recommendations the user follows."""
        p = self.p
        complied, ignored = [], []
        for a in dict.fromkeys(actions):  # unique, ordered
            if self.rng.random() < p.adherence:
                complied.append(a)
                sign = -1 if a in p.harmful_actions else (1 if a in p.helpful_actions else 0)
                if sign == 0:
                    continue
                if a == "earlier_bedtime":
                    self.sleep_boost = min(1.2, self.sleep_boost + 0.25 * sign)
                elif a == "reduce_late_caffeine":
                    self.no_late_caffeine = True
                    self.sleep_boost = min(1.2, self.sleep_boost + 0.15)
                elif a == "increase_steps":
                    self.steps_boost = max(-0.3, min(0.5, self.steps_boost + 0.08 * sign))
                elif a in ("add_protein", "reduce_calories", "reduce_carbs", "increase_calories"):
                    self.diet_boost = max(-0.3, min(0.6, self.diet_boost + 0.12 * sign))
                elif a == "strength_training":
                    self.strength = sign > 0
                elif a == "rest_day":
                    self.recovered = True
                elif a == "mindfulness":
                    self.mood_boost = min(1.0, self.mood_boost + 0.2)
                elif a == "see_doctor":
                    self.doctor_seen = True
                if sign < 0 and a in ("increase_steps", "strength_training") and p.id == "lena":
                    self.recovered = False
            else:
                ignored.append(a)
        self.pending_complied, self.pending_ignored = complied, ignored
        return complied, ignored
