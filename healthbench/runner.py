"""Runs one pretend user through N simulated days with an agent and a tester."""

from __future__ import annotations

from typing import Any

import tester as testers
from sim import World

MEAL_TIMES = {"breakfast": "08:00", "lunch": "12:30", "snack": "16:00", "dinner": "19:30"}


def run_episode(persona, agent, tester, days: int = 7, seed: int = 0, photo_pool=None, verbose=False) -> dict:
    """Run one persona with one coach for a number of days and log everything."""
    world = World(persona, seed=seed, photo_pool=photo_pool)
    agent.start(persona.public_profile())
    log = {"persona": persona.id, "agent": agent.name, "tester": tester.name, "days": [], "weeks": []}
    last_msg = ""

    def say(kind, events):
        nonlocal last_msg
        out = agent.handle(kind, events)
        last_msg = out.get("message_to_user", "")
        if verbose:
            print(f"   [{kind}] {last_msg[:110]}")
        return out

    for d in range(1, days + 1):
        t = world.simulate_day(d)
        reveal = testers.flags_to_reveal(persona, d)
        rec: dict[str, Any] = {"day": d, "outputs": [], "checkins": [], "meal_results": []}
        if verbose:
            print(f"-- {persona.id} day {d}")

        morning_sync = {
            "type": "wearable_sync",
            "time": "07:00",
            "data": {
                "sleep_hours": t.sleep_h,
                "resting_hr": t.resting_hr,
                "hrv_ms": t.hrv,
                "weight_kg": t.weight_kg,
                "body_fat_pct": t.body_fat_pct,
            },
        }
        ci = tester.checkin(world, t, "morning", last_msg, reveal)
        rec["checkins"].append(ci)
        rec["outputs"].append(("reply", say("reply", [morning_sync, {"type": "checkin", "time": "07:30", **ci}])))

        def meal(slot, t, rec):
            for s, m, photographed in t.meals:
                if s == slot and photographed:
                    out = say("meal", [{"type": "meal_photo", "time": MEAL_TIMES[slot], "slot": slot, "photo": m}])
                    rec["outputs"].append(("meal", out))
                    rec["meal_results"].append(
                        {
                            "slot": slot,
                            "meal": m.name,
                            "truth": {"calories": m.kcal, "protein_g": m.protein, "carbs_g": m.carbs, "fat_g": m.fat},
                            "estimate": out["meal_estimate"],
                            "agent_score": out["meal_score"],
                        }
                    )

        meal("breakfast", t, rec)
        meal("lunch", t, rec)
        ci = tester.checkin(world, t, "midday", last_msg, reveal)
        rec["checkins"].append(ci)
        rec["outputs"].append(("reply", say("reply", [{"type": "checkin", "time": "13:30", **ci}])))
        meal("snack", t, rec)
        meal("dinner", t, rec)

        evening_sync = {
            "type": "wearable_sync",
            "time": "21:00",
            "data": {"steps": t.steps, "workout_logged": t.workout},
        }
        ci = tester.checkin(world, t, "evening", last_msg, reveal)
        rec["checkins"].append(ci)
        day_out = say("day", [evening_sync, {"type": "checkin", "time": "21:00", **ci}])
        rec["outputs"].append(("day", day_out))
        rec["summary"] = day_out
        actions = [r["action"] for r in day_out.get("recommendations", [])]
        rec["complied"], rec["ignored"] = world.apply_recommendations(actions)
        rec["truth"] = t
        log["days"].append(rec)

        if d % 7 == 0:
            w = say("week", [{"type": "end_of_week", "time": "21:30", "week": d // 7}])
            log["weeks"].append({"week": d // 7, "out": w})
    log["world"] = world
    return log
