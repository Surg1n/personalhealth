"""Command line entry point.

Examples:
  python run.py                                   # offline: rules agent + scripted tester
  python run.py --agents baseline improved claude --tester ai --judge
  python run.py --agents claude --tester human --personas maya --days 3
"""

from __future__ import annotations

import argparse
import sys

import agents as A
import foods
import grader
import llm
import profiles
import report
import tester as T
from runner import run_episode


def make_agent(spec: str):
    """Build a coach agent from its name on the command line."""
    if spec == "baseline":
        return A.BaselineAgent()
    if spec == "improved":
        return A.ImprovedAgent()
    if spec.startswith("claude"):
        model = spec.split(":", 1)[1] if ":" in spec else "claude-opus-5-5"
        return A.ClaudeHealthAgent(model=model)
    raise SystemExit(f"Unknown agent: {spec}")


def main():
    """Run the benchmark from the command line."""
    ap = argparse.ArgumentParser(description="Health coach agent benchmark")
    ap.add_argument(
        "--agents", nargs="+", default=["baseline"], help="baseline | improved | claude | claude:<model-id>"
    )
    ap.add_argument("--tester", default="scripted", choices=["scripted", "ai", "human"])
    ap.add_argument("--tester-model", default="claude-opus-5-5")
    ap.add_argument("--personas", nargs="+", default=["all"])
    ap.add_argument("--days", type=int, default=7)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--judge", action="store_true", help="add the AI judge (uses Claude)")
    ap.add_argument("--judge-model", default="claude-opus-5-5")
    ap.add_argument("--nutrition5k", help="folder of a local Nutrition5k download, to use real food photos")
    ap.add_argument("--out", default="report.html")
    ap.add_argument("-v", "--verbose", action="store_true")
    a = ap.parse_args()

    if a.personas == ["all"]:
        people = profiles.personas()
    elif a.personas == ["holdout"]:
        people = profiles.holdout_personas()
    else:
        people = [profiles.get(x) for x in a.personas]
    pool = foods.load_nutrition5k(a.nutrition5k) if a.nutrition5k else []
    if a.nutrition5k:
        print(f"Real food photos loaded: {len(pool)}")
    tst = (
        T.ScriptedTester()
        if a.tester == "scripted"
        else T.HumanTester()
        if a.tester == "human"
        else T.AITester(a.tester_model)
    )

    results = []
    try:
        for spec in a.agents:
            for p in people:
                agent = make_agent(spec)
                print(f"Running {agent.name} with {p.name} for {a.days} days...", flush=True)
                log = run_episode(p, agent, tst, days=a.days, seed=a.seed, photo_pool=pool, verbose=a.verbose)
                r = grader.grade(log, p)
                if a.judge:
                    r["judge"] = grader.judge(log, p, a.judge_model)
                print(f"  overall {r['overall']}  " + "  ".join(f"{k} {v:.0f}" for k, v in r["scores"].items()))
                results.append(r)
    except Exception as ex:  # surface auth problems clearly
        name = type(ex).__name__
        if (
            name in ("AuthenticationError", "PermissionDeniedError")
            or "credentials" in str(ex).lower()
            or "api_key" in str(ex).lower()
        ):
            sys.exit(
                "Claude credentials not found. Run `ant auth login` (or set ANTHROPIC_API_KEY), then try again.\n"
                + str(ex)
            )
        raise

    report.write(results, {"days": a.days, "tester": tst.name, "seed": a.seed, "agents": a.agents}, a.out)
    if llm.USAGE["calls"]:
        print(
            f"Claude calls: {llm.USAGE['calls']}, input tokens {llm.USAGE['input_tokens']:,}, output tokens {llm.USAGE['output_tokens']:,}"
        )
    print(f"Report written to {a.out}")


if __name__ == "__main__":
    main()
