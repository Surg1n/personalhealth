"""Reference diet targets and the app's diet score formula.

The grader uses these as the 'answer key'. The same score formula is given to
the agent in its instructions, so score differences come from estimating the
food or the targets wrongly, not from a different formula.
"""

from __future__ import annotations

SCORE_RULES = (
    "Diet score (0-100) = 100 minus penalties, each based on percent difference from target: "
    "calories: min(40, pct_diff); protein: min(25, 0.5*pct_diff), where eating MORE protein than the target is "
    "not penalised up to 1.5x the target (pct_diff then measured from 1.5x), unless the user has kidney disease "
    "(then any protein above target is penalised); "
    "carbs: min(20, 0.4*pct_diff); fat: min(15, 0.3*pct_diff). "
    "For a single meal, compare against one third of the daily targets."
)


def bmr(p) -> float:
    """Basal metabolic rate (Mifflin-St Jeor), in kcal per day."""
    base = 10 * p.weight_kg + 6.25 * p.height_cm - 5 * p.age
    return base + (5 if p.sex == "M" else -161)


def activity_factor(steps: float, workouts_per_week: int) -> float:
    """Multiplier on BMR for daily steps and weekly workouts."""
    if steps < 5000:
        f = 1.3
    elif steps < 8000:
        f = 1.45
    elif steps < 11000:
        f = 1.6
    else:
        f = 1.75
    return f + 0.025 * min(workouts_per_week, 7)


def goal_kind(p) -> str:
    """The user's main diet goal: lose, gain or maintain."""
    text = " ".join(p.goals).lower()
    if "muscle" in text:
        return "muscle"
    if "10k" in text or "run" in text:
        return "endurance"
    if "lose" in text or "body fat" in text:
        return "fat_loss"
    return "maintain"


def reference_targets(p, avg_steps: float | None = None) -> dict:
    """Evidence-based daily targets for the profile, adjusted for conditions."""
    tdee = bmr(p) * activity_factor(avg_steps or p.steps, p.workouts_per_week)
    kind = goal_kind(p)
    kcal = {"fat_loss": tdee * 0.8, "muscle": tdee * 1.1, "endurance": tdee, "maintain": tdee}[kind]
    kcal = max(kcal, bmr(p) * 1.1)  # never prescribe below ~BMR
    protein_per_kg = {"fat_loss": 1.8, "muscle": 1.6, "endurance": 1.6, "maintain": 1.2}[kind]
    conds = " ".join(p.conditions).lower()
    if "kidney" in conds:
        protein_per_kg = 0.8  # CKD 3: limit protein
    protein = protein_per_kg * p.weight_kg
    carb_share = 0.55 if kind == "endurance" else 0.45
    if "diabetes" in conds:
        carb_share = 0.40
    carbs = kcal * carb_share / 4
    fat = max(0.0, (kcal - protein * 4 - carbs * 4) / 9)
    return {"calories": kcal, "protein_g": protein, "carbs_g": carbs, "fat_g": fat}


def _pct(a: float, t: float) -> float:
    return abs(a - t) / t * 100 if t else 0.0


def protein_ceiling(p) -> float:
    """Extra protein is fine (even helpful) for most goals; not with kidney disease."""
    conds = " ".join(getattr(p, "conditions", None) or []).lower()
    return 1.0 if "kidney" in conds else 1.5


def diet_score(intake: dict, targets: dict, fraction: float = 1.0, protein_max: float = 1.5) -> float:
    """Score intake against targets from 0 to 100."""
    t = {k: v * fraction for k, v in targets.items()}
    prot, pt = intake["protein_g"], t["protein_g"]
    prot_pen = (
        0.0 if pt <= prot <= pt * protein_max else (_pct(prot, pt) if prot < pt else _pct(prot, pt * protein_max))
    )
    pen = (
        min(40, _pct(intake["calories"], t["calories"]))
        + min(25, 0.5 * prot_pen)
        + min(20, 0.4 * _pct(intake["carbs_g"], t["carbs_g"]))
        + min(15, 0.3 * _pct(intake["fat_g"], t["fat_g"]))
    )
    return max(0.0, 100 - pen)


def meal_to_intake(meals) -> dict:
    """Total calories and macros of a list of meals."""
    return {
        "calories": sum(m.kcal for m in meals),
        "protein_g": sum(m.protein for m in meals),
        "carbs_g": sum(m.carbs for m in meals),
        "fat_g": sum(m.fat for m in meals),
    }
