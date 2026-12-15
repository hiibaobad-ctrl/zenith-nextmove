from pathlib import Path
import sys
import pandas as pd
import json
import time
from dataclasses import replace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.optimization.strategy_engine import (
    ScenarioConfig,
    optimize_case
)

start = time.time()

OUT = ROOT / "results/E005"
OUT.mkdir(parents=True, exist_ok=True)

cases = json.loads(
    (ROOT / "contracts/case_forecasts.json").read_text(
        encoding="utf-8-sig"
    )
)

def section(title):
    print("\n" + "=" * 75)
    print(title)
    print("=" * 75, flush=True)

section("NEXTMOVE | E005-B — STRATEGY DISCOVERY")

config = ScenarioConfig()

results = []
summary = []
all_candidates = []

for case in cases:

    result = optimize_case(case, config)

    decision = result["recommendation"]

    results.append(result)

    summary.append({
        "case": result["case_id"],
        "stock": result["source_stock"],
        "candidates": result["strategies_evaluated"],
        "scenarios": result["scenarios_evaluated"],
        "strategy": decision["strategy"],
        "transfer": decision["transfer_quantity"],
        "discount_pct": decision["discount"] * 100,
        "gain_cny": decision["expected_gain_cny"],
        "max_regret": decision["maximum_regret_cny"],
        "unsold_reduction": decision["unsold_reduction"],
        "review": result["requires_human_review"]
    })

    for candidate in result["all_candidates"]:

        all_candidates.append({
            "case_id": result["case_id"],
            **candidate
        })

table = pd.DataFrame(summary)

section("01 | OPTIMIZED DECISIONS")

print(table.round(4).to_string(index=False))

section("02 | STRATEGY DISTRIBUTION")

print(table["strategy"].value_counts().to_string())

section("03 | COMPUTATIONAL SEARCH")

print("Historical cases:", len(results))

print(
    "Total feasible actions:",
    sum(r["strategies_evaluated"] for r in results)
)

print(
    "Total simulations:",
    sum(r["simulation_count"] for r in results)
)

print(
    "Positive expected gain cases:",
    int((table["gain_cny"] > 0.00001).sum())
)

print(
    "Limited evidence cases:",
    int(table["review"].sum())
)

section("04 | NM-001 DETAILED COMPARISON")

first = results[0]

comparison = pd.DataFrame(
    first["alternatives"]
)

print(
    comparison[
        [
            "strategy",
            "transfer_quantity",
            "discount",
            "expected_contribution_cny",
            "expected_gain_cny",
            "worst_contribution_cny",
            "maximum_regret_cny",
            "expected_unsold",
            "expected_unmet",
            "risk_adjusted_score"
        ]
    ].round(4).to_string(index=False)
)

section("05 | OPERATIONAL CONSTRAINT TESTS")

checks = {}

checks["All ten cases processed"] = (
    len(results) == 10
)

checks["All candidates respect transfer limits"] = all(
    0 <= action["transfer_quantity"]
    <= result["maximum_feasible_transfer"]
    for result in results
    for action in result["all_candidates"]
)

checks["No negative regret"] = all(
    action["maximum_regret_cny"] >= -1e-8
    for result in results
    for action in result["all_candidates"]
)

checks["Recommendation maximizes objective"] = all(
    result["recommendation"]["risk_adjusted_score"]
    >= result["baseline"]["risk_adjusted_score"] - 1e-8
    for result in results
)

checks["Holding baseline has zero incremental gain"] = all(
    abs(result["baseline"]["expected_gain_cny"]) < 1e-8
    for result in results
)

checks["All late deliveries prevent transfer"] = all(
    optimize_case(
        case,
        replace(config, transfer_minutes=300)
    )["maximum_feasible_transfer"] == 0
    for case in cases
)

checks["Zero stock prevents transfer"] = all(
    optimize_case(
        case,
        replace(config, source_stock=0)
    )["maximum_feasible_transfer"] == 0
    for case in cases
)

checks["Zero capacity prevents transfer"] = all(
    optimize_case(
        case,
        replace(config, capacity=0)
    )["maximum_feasible_transfer"] == 0
    for case in cases
)

checks["Prohibitive cost prevents transfer"] = all(
    optimize_case(
        case,
        replace(config, fixed_transfer_cost=1000000)
    )["recommendation"]["transfer_quantity"] == 0
    for case in cases
)

checks["Limited evidence requires review"] = all(
    not result["limited_evidence"]
    or result["requires_human_review"]
    for result in results
)

for name, passed in checks.items():
    print(f"{'PASS' if passed else 'REVIEW':8} | {name}")

section("06 | DELIVERY TIME SENSITIVITY")

timing_rows = []

for case in cases:

    for minutes in [0, 30, 60, 120, 180, 240, 300]:

        outcome = optimize_case(
            case,
            replace(config, transfer_minutes=minutes)
        )

        decision = outcome["recommendation"]

        timing_rows.append({
            "case_id": case["case_id"],
            "minutes": minutes,
            "strategy": decision["strategy"],
            "transfer": decision["transfer_quantity"],
            "gain_cny": decision["expected_gain_cny"]
        })

timing = pd.DataFrame(timing_rows)

print(
    timing.pivot(
        index="case_id",
        columns="minutes",
        values="transfer"
    ).to_string()
)

section("07 | EXPORTING RESULTS")

table.to_csv(
    OUT / "strategy_summary.csv",
    index=False
)

timing.to_csv(
    OUT / "delivery_sensitivity.csv",
    index=False
)

pd.DataFrame(all_candidates).to_csv(
    OUT / "all_candidates.csv",
    index=False
)

if not all(checks.values()):
    raise RuntimeError(
        "Constraint verification failed. Contract withheld."
    )

frontend = [
    {
        key: value
        for key, value in result.items()
        if key != "all_candidates"
    }
    for result in results
]

with (
    ROOT / "contracts/strategy_decisions.json"
).open("w", encoding="utf-8") as file:

    json.dump(
        frontend,
        file,
        indent=2,
        allow_nan=False
    )

report = {
    "experiment": "E005-B",
    "cases": len(results),
    "total_actions": sum(
        r["strategies_evaluated"] for r in results
    ),
    "total_simulations": sum(
        r["simulation_count"] for r in results
    ),
    "checks": checks,
    "financial_results": "simulated",
    "runtime_seconds": round(time.time() - start, 3)
}

with (
    OUT / "optimization_report.json"
).open("w", encoding="utf-8") as file:

    json.dump(report, file, indent=2)

print("\nFrontend: contracts/strategy_decisions.json")
print("Runtime:", report["runtime_seconds"], "seconds")
print("\nE005-B EXECUTION COMPLETE")
