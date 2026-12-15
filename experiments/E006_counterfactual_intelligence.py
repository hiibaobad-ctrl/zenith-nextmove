from pathlib import Path
from dataclasses import replace
from math import ceil
import sys
import json
import time
import pandas as pd
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.optimization.strategy_engine import (
    ScenarioConfig,
    optimize_case
)

start = time.time()

OUT = ROOT / "results/E006"
OUT.mkdir(parents=True, exist_ok=True)

cases = json.loads(
    (ROOT / "contracts/case_forecasts.json").read_text(
        encoding="utf-8-sig"
    )
)

def section(title):
    print("\n" + "=" * 76)
    print(title)
    print("=" * 76, flush=True)

section("NEXTMOVE | E006 — COUNTERFACTUAL INTELLIGENCE")

base = ScenarioConfig()

rows = []
frontend = []

def action_key(action):
    return (
        action["transfer_quantity"],
        action["discount"]
    )

def evaluate_change(
    case,
    original,
    config,
    variable,
    value
):

    updated = optimize_case(case, config)

    previous = original["recommendation"]
    current = updated["recommendation"]

    previous_under_new_conditions = next(
        (
            candidate
            for candidate in updated["all_candidates"]
            if action_key(candidate) == action_key(previous)
        ),
        None
    )

    previous_feasible = (
        previous_under_new_conditions is not None
    )

    score_advantage = None
    contribution_difference = None

    if previous_feasible:

        score_advantage = (
            current["risk_adjusted_score"]
            - previous_under_new_conditions[
                "risk_adjusted_score"
            ]
        )

        contribution_difference = (
            current["expected_contribution_cny"]
            - previous_under_new_conditions[
                "expected_contribution_cny"
            ]
        )

    return {
        "case_id": case["case_id"],
        "variable": variable,
        "value": value,

        "original_strategy": previous["strategy"],
        "updated_strategy": current["strategy"],

        "original_quantity": previous["transfer_quantity"],
        "updated_quantity": current["transfer_quantity"],

        "original_discount": previous["discount"],
        "updated_discount": current["discount"],

        "strategy_changed": (
            previous["strategy"] != current["strategy"]
        ),

        "action_changed": (
            action_key(previous) != action_key(current)
        ),

        "previous_feasible": previous_feasible,

        "source_stock": updated["source_stock"],
        "receiver_stock": updated["receiver_stock"],

        "maximum_transfer": updated[
            "maximum_feasible_transfer"
        ],

        "expected_gain_cny": current["expected_gain_cny"],

        "expected_contribution_cny": current[
            "expected_contribution_cny"
        ],

        "max_regret_cny": current["maximum_regret_cny"],

        "expected_unsold": current["expected_unsold"],
        "expected_unmet": current["expected_unmet"],

        "transfer_cost_cny": current["transfer_cost_cny"],

        "score_advantage": score_advantage,

        "contribution_difference_cny":
            contribution_difference,

        "review_required": updated["requires_human_review"],

        "feasible_actions": updated["strategies_evaluated"],
        "simulations": updated["simulation_count"],

        "assumptions": updated["assumptions"],
        "alternatives": updated["alternatives"]
    }

section("01 | GENERATING COUNTERFACTUAL CONDITIONS")

for case in cases:

    stores = {
        item["role"]: item
        for item in case["stores"]
    }

    source_demand = (
        stores["source"]["forecast"]
        * base.units_per_normalized
    )

    receiver_demand = (
        stores["receiver"]["forecast"]
        * base.units_per_normalized
    )

    fixed_stock = ceil(
        source_demand * base.source_stock_multiplier
    )

    reference_config = replace(
        base,
        source_stock=fixed_stock
    )

    original = optimize_case(
        case,
        reference_config
    )

    conditions = []

    for minutes in range(0, 301, 15):

        conditions.append((
            "delivery_minutes",
            minutes,
            replace(
                reference_config,
                transfer_minutes=minutes
            )
        ))

    for multiplier in [
        0.5, 0.7, 0.9, 1.0,
        1.1, 1.3, 1.5, 1.75, 2.0
    ]:

        conditions.append((
            "source_stock_multiplier",
            multiplier,
            replace(
                reference_config,
                source_stock=ceil(
                    source_demand * multiplier
                ),
                source_stock_multiplier=multiplier
            )
        ))

    for cost in [
        0, 5, 12, 25, 50, 100, 200, 400, 600
    ]:

        conditions.append((
            "fixed_transfer_cost",
            cost,
            replace(
                reference_config,
                fixed_transfer_cost=cost
            )
        ))

    for cost in [
        0, 0.5, 1.5, 3, 5, 8, 12, 16, 20
    ]:

        conditions.append((
            "variable_transfer_cost",
            cost,
            replace(
                reference_config,
                variable_transfer_cost=cost
            )
        ))

    for risk in [
        0, 0.1, 0.25, 0.5, 0.75, 1.0
    ]:

        conditions.append((
            "risk_aversion",
            risk,
            replace(
                reference_config,
                risk_aversion=risk
            )
        ))

    for multiplier in [
        0, 0.25, 0.5, 0.75, 1.0, 1.5
    ]:

        conditions.append((
            "receiver_stock_multiplier",
            multiplier,
            replace(
                reference_config,
                receiver_stock=ceil(
                    receiver_demand * multiplier
                )
            )
        ))

    for elasticity in [
        0, 0.5, 1.0, 1.2, 1.5, 2.0, 2.5, 3.0
    ]:

        conditions.append((
            "markdown_elasticity",
            elasticity,
            replace(
                reference_config,
                markdown_elasticity=elasticity
            )
        ))

    stress_tests = {

        "supply_shortage": replace(
            reference_config,
            source_stock=ceil(source_demand * 0.6),
            source_stock_multiplier=0.6,
            fixed_transfer_cost=30
        ),

        "late_expensive_delivery": replace(
            reference_config,
            transfer_minutes=240,
            fixed_transfer_cost=100,
            variable_transfer_cost=5
        ),

        "receiver_restocked": replace(
            reference_config,
            receiver_stock=ceil(receiver_demand * 1.5),
            fixed_transfer_cost=25
        ),

        "large_surplus": replace(
            reference_config,
            source_stock=ceil(source_demand * 2),
            source_stock_multiplier=2,
            markdown_elasticity=2.5
        ),

        "rapid_low_cost_delivery": replace(
            reference_config,
            transfer_minutes=15,
            fixed_transfer_cost=0,
            variable_transfer_cost=0.5
        ),

        "disrupted_transport": replace(
            reference_config,
            capacity=0,
            transfer_minutes=300
        )
    }

    for name, config in stress_tests.items():

        conditions.append((
            "combined_stress",
            name,
            config
        ))

    case_results = []

    for variable, value, config in conditions:

        result = evaluate_change(
            case,
            original,
            config,
            variable,
            value
        )

        case_results.append(result)

        rows.append({
            key: val
            for key, val in result.items()
            if key not in ["alternatives", "assumptions"]
        })

    frontend.append({
        "case_id": case["case_id"],
        "data_mode": "simulated_counterfactuals",
        "baseline_assumptions": original["assumptions"],
        "baseline": original["recommendation"],
        "counterfactuals": case_results
    })

    print(
        f"{case['case_id']} | "
        f"{len(case_results)} conditions evaluated"
    )

df = pd.DataFrame(rows)

section("02 | GLOBAL COUNTERFACTUAL SUMMARY")

print("Cases:", df["case_id"].nunique())
print("Counterfactual decisions:", len(df))
print("Feasible actions evaluated:", df["feasible_actions"].sum())
print("Simulated outcomes:", df["simulations"].sum())

print(
    "Changed actions:",
    int(df["action_changed"].sum())
)

print(
    "Action change percentage:",
    round(100 * df["action_changed"].mean(), 3)
)

print(
    "Changed strategy categories:",
    int(df["strategy_changed"].sum())
)

print(
    "Previously feasible actions becoming infeasible:",
    int((~df["previous_feasible"]).sum())
)

section("03 | SENSITIVITY BY VARIABLE")

sensitivity = df.groupby("variable").agg(
    cases=("case_id", "size"),
    action_changes=("action_changed", "sum"),
    action_change_rate=("action_changed", "mean"),
    strategy_changes=("strategy_changed", "sum"),
    previous_feasibility=("previous_feasible", "mean"),
    mean_score_advantage=("score_advantage", "mean"),
    mean_contribution_difference=(
        "contribution_difference_cny", "mean"
    )
).reset_index()

sensitivity["action_change_rate"] *= 100
sensitivity["previous_feasibility"] *= 100

sensitivity = sensitivity.sort_values(
    "action_change_rate",
    ascending=False
)

print(sensitivity.round(4).to_string(index=False))

section("04 | STRATEGY DIVERSITY")

print(
    df["updated_strategy"].value_counts().to_string()
)

section("05 | NM-001 DELIVERY SENSITIVITY")

delivery = df[
    (df["case_id"] == "NM-001")
    & (df["variable"] == "delivery_minutes")
]

print(
    delivery[
        [
            "value",
            "updated_strategy",
            "updated_quantity",
            "updated_discount",
            "expected_gain_cny",
            "max_regret_cny",
            "previous_feasible"
        ]
    ].round(4).to_string(index=False)
)

section("06 | NM-001 RISK PREFERENCES")

risk = df[
    (df["case_id"] == "NM-001")
    & (df["variable"] == "risk_aversion")
]

print(
    risk[
        [
            "value",
            "updated_strategy",
            "updated_quantity",
            "expected_gain_cny",
            "max_regret_cny"
        ]
    ].round(4).to_string(index=False)
)

section("07 | NM-001 COMBINED STRESS TESTS")

stress = df[
    (df["case_id"] == "NM-001")
    & (df["variable"] == "combined_stress")
]

print(
    stress[
        [
            "value",
            "updated_strategy",
            "updated_quantity",
            "updated_discount",
            "expected_gain_cny",
            "previous_feasible"
        ]
    ].round(4).to_string(index=False)
)

section("08 | VALUE OF REOPTIMIZATION")

feasible = df[
    df["previous_feasible"]
].copy()

changed = feasible[
    feasible["action_changed"]
]

print(
    "Comparable feasible decisions:",
    len(feasible)
)

print(
    "Comparable changed decisions:",
    len(changed)
)

if len(changed):

    print(
        "Mean risk-adjusted score advantage:",
        round(changed["score_advantage"].mean(), 4)
    )

    print(
        "Mean modeled contribution difference:",
        round(
            changed[
                "contribution_difference_cny"
            ].mean(),
            4
        )
    )

    print(
        "Maximum modeled contribution improvement:",
        round(
            changed[
                "contribution_difference_cny"
            ].max(),
            4
        )
    )

    print(
        "Negative contribution differences:",
        int((
            changed["contribution_difference_cny"]
            < -1e-8
        ).sum())
    )

section("09 | ACCEPTANCE CHECKS")

checks = {

    "All ten cases evaluated":
        df["case_id"].nunique() == 10,

    "At least 400 counterfactual decisions":
        len(df) >= 400,

    "Transfer constraints respected":
        bool((
            (df["updated_quantity"] >= 0)
            & (
                df["updated_quantity"]
                <= df["maximum_transfer"]
            )
        ).all()),

    "Optimal score never below feasible previous action":
        bool((
            feasible["score_advantage"] >= -1e-7
        ).all()),

    "At least one action change":
        bool(df["action_changed"].any()),

    "At least one strategy change":
        bool(df["strategy_changed"].any()),

    "Finite financial estimates":
        bool(np.isfinite(
            df["expected_gain_cny"]
        ).all()),

    "Disrupted transport prevents transfer":
        bool((
            df.loc[
                df["value"] == "disrupted_transport",
                "updated_quantity"
            ] == 0
        ).all())
}

for name, passed in checks.items():
    print(f"{'PASS' if passed else 'REVIEW':8} | {name}")

df.to_csv(
    OUT / "counterfactual_decisions.csv",
    index=False
)

sensitivity.to_csv(
    OUT / "sensitivity_summary.csv",
    index=False
)

report = {
    "experiment": "E006",
    "cases": int(df["case_id"].nunique()),
    "counterfactuals": len(df),
    "simulations": int(df["simulations"].sum()),
    "actions_changed": int(df["action_changed"].sum()),
    "strategies_changed": int(df["strategy_changed"].sum()),
    "checks": {
        key: bool(value)
        for key, value in checks.items()
    },
    "economic_outcomes": "simulated",
    "runtime_seconds": round(time.time() - start, 3)
}

with (
    OUT / "report.json"
).open("w", encoding="utf-8") as file:

    json.dump(report, file, indent=2)

if not all(checks.values()):
    raise RuntimeError(
        "Counterfactual checks require review"
    )

contract = ROOT / "contracts/counterfactuals.json"

with contract.open("w", encoding="utf-8") as file:

    json.dump(
        frontend,
        file,
        separators=(",", ":"),
        allow_nan=False
    )

print(
    "\nFrontend contract size:",
    round(contract.stat().st_size / 1024, 2),
    "KB"
)

print("Runtime:", report["runtime_seconds"], "seconds")
print("Frontend: contracts/counterfactuals.json")
print("\nE006 EXECUTION COMPLETE")
