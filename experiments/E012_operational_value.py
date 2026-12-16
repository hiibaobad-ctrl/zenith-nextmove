from pathlib import Path
from dataclasses import replace
import sys
import json
import time
import ast

import numpy as np
import pandas as pd
import duckdb

ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(ROOT))

from backend.optimization.strategy_engine import (
    ScenarioConfig
)

from backend.resolution.operational_resolution import (
    resolve_operational,
    investigation_options
)

OUT = ROOT / "results/E012"
OUT.mkdir(parents=True, exist_ok=True)

start = time.time()

def section(title):
    print("\n" + "=" * 75)
    print(title)
    print("=" * 75, flush=True)

section("NEXTMOVE | E012 — OPERATIONAL VALUE OF INFORMATION")

# Reuse E011's independent economic accounting functions
# without executing its full experiment.

source = (
    ROOT / "experiments/E011_economic_replay.py"
).read_text(encoding="utf-8-sig")

tree = ast.parse(source)

functions = [
    node for node in tree.body
    if isinstance(node, ast.FunctionDef)
    and node.name in {
        "demand_band",
        "build_store",
        "realized_outcome"
    }
]

assert len(functions) == 3

module = ast.Module(
    body=functions,
    type_ignores=[]
)

calibration = json.loads(
    (
        ROOT / "results/E004/calibration_config.json"
    ).read_text(encoding="utf-8-sig")
)

exec(
    compile(module, "E011_equations", "exec"),
    globals()
)

section("01 | RESTORING E011 HISTORICAL PAIRS")

replay = pd.read_csv(
    ROOT / "results/E011/economic_replay.csv"
)

cases = replay[
    replay["method"] == "B0_Hold"
].copy().reset_index(drop=True)

cases["day"] = pd.to_datetime(cases["day"])

pred = pd.read_parquet(
    ROOT / "results/E009/official_predictions.parquet"
)

pred["day"] = pd.to_datetime(pred["day"])

con = duckdb.connect()

con.read_parquet(
    str(ROOT / "data/raw/data/eval.parquet")
).create_view("retail")

hourly = con.execute("""
SELECT
    city_id,
    store_id,
    product_id,
    CAST(dt AS DATE) AS day,
    hours_sale[18:22] AS evening_hourly
FROM retail
""").df()

con.close()

hourly["day"] = pd.to_datetime(hourly["day"])

keys = [
    "city_id",
    "store_id",
    "product_id",
    "day"
]

data = pred.merge(
    hourly,
    on=keys,
    validate="one_to_one"
)

lookup = data.set_index(keys)

print("Historical pairs:", len(cases))
print("Cities:", cases["city_id"].nunique())
print("Products:", cases["product_id"].nunique())

assert len(cases) == 500

rng = np.random.default_rng(12122026)

records = []
decisions = []

section("02 | EVALUATING OPERATIONAL INVESTIGATIONS")

for index, row in cases.iterrows():

    source_key = (
        int(row["city_id"]),
        int(row["source_store"]),
        int(row["product_id"]),
        row["day"]
    )

    receiver_key = (
        int(row["city_id"]),
        int(row["receiver_store"]),
        int(row["product_id"]),
        row["day"]
    )

    s = lookup.loc[source_key]
    r = lookup.loc[receiver_key]

    feature_row = {
        "lightgbm_s": float(s["lightgbm"]),
        "lightgbm_r": float(r["lightgbm"]),
        "store_id_s": int(row["source_store"]),
        "store_id_r": int(row["receiver_store"])
    }

    case = {
        "case_id": row["case_id"],
        "stores": [
            build_store(feature_row, "s", "source"),
            build_store(feature_row, "r", "receiver")
        ]
    }

    config = ScenarioConfig(
        source_stock=int(row["source_stock"]),
        receiver_stock=0,
        transfer_minutes=float(row["delivery_minutes"]),
        fixed_transfer_cost=float(
            rng.choice([5, 12, 25, 50])
        ),
        variable_transfer_cost=float(
            rng.choice([1.0, 1.5, 3.0])
        ),
        capacity=15,
        source_reserve=2,
        discounts=(0.0,)
    )

    resolution = resolve_operational(case, config)

    decisions.append({
        "case_id": case["case_id"],
        "selected": resolution["selected"],
        "predicted_information_value":
            resolution["net_information_value"],
        "perfect_operational_information_value":
            resolution["perfect_information_value"]
    })

    source_demand = float(
        np.sum(s["evening_hourly"]) * 10
    )

    receiver_hourly = np.asarray(
        r["evening_hourly"],
        dtype=float
    ) * 10

    policies = {
        "P0_Hold": None,
        "P1_Immediate": "act_now",
        "P2_CheckCost": "check_cost",
        "P3_CheckETA": "check_eta",
        "P4_CheckBoth": "check_both",
        "P5_NEXTMOVE": resolution["selected"],
        "P6_PerfectOperations": "perfect_information"
    }

    for world_index, world in enumerate(
        resolution["worlds"]
    ):

        world_config = replace(
            config,
            transfer_minutes=world["minutes"],
            fixed_transfer_cost=world["fixed_cost"]
        )

        maximum = min(
            config.capacity,
            max(
                0,
                config.source_stock-config.source_reserve
            )
        )

        if world["minutes"] >= config.remaining_minutes:
            maximum = 0

        oracle = max(
            realized_outcome(
                q,
                config.source_stock,
                0,
                source_demand,
                receiver_hourly,
                world_config
            )["contribution"]
            for q in range(maximum+1)
        )

        for label, policy_name in policies.items():

            if policy_name is None:

                quantity = 0
                cost = 0.0
                delay = 0

            else:

                policy = resolution[
                    "policies"
                ][policy_name]

                quantity = policy["actions"][
                    world_index
                ]["executed_quantity"]

                cost = policy["cost"]
                delay = policy["delay"]

            outcome = realized_outcome(
                quantity,
                config.source_stock,
                0,
                source_demand,
                receiver_hourly,
                world_config,
                delay,
                cost
            )

            records.append({
                "case_id": case["case_id"],
                "day": str(row["day"].date()),
                "world": world_index,
                "method": label,
                "quantity": quantity,
                "contribution": outcome["contribution"],
                "unsold": outcome["unsold"],
                "unmet": outcome["unmet"],
                "investigation_cost": cost,
                "regret": (
                    oracle - outcome["contribution"]
                )
            })

    if (index+1) % 50 == 0:
        print(
            f"Completed {index+1}/{len(cases)}",
            flush=True
        )

results = pd.DataFrame(records)
choices = pd.DataFrame(decisions)

section("03 | INVESTIGATION SELECTION")

print(
    choices["selected"].value_counts().to_string()
)

print(
    "\nMean predicted net information value:",
    round(
        choices["predicted_information_value"].mean(),
        5
    )
)

section("04 | ECONOMIC PERFORMANCE")

summary = results.groupby("method").agg(
    evaluations=("case_id", "size"),
    contribution=("contribution", "mean"),
    unsold=("unsold", "mean"),
    unmet=("unmet", "mean"),
    mean_regret=("regret", "mean"),
    regret_p95=(
        "regret",
        lambda values: values.quantile(0.95)
    ),
    investigation_cost=("investigation_cost", "mean")
)

print(summary.round(5).to_string())

section("05 | PAIRED DECISION COMPARISON")

paired = results.groupby(
    ["case_id", "method"]
)["contribution"].mean().unstack()

comparisons = []

for method in paired.columns:

    if method == "P5_NEXTMOVE":
        continue

    delta = paired["P5_NEXTMOVE"] - paired[method]

    comparisons.append({
        "baseline": method,
        "mean_gain": delta.mean(),
        "median_gain": delta.median(),
        "wins": int((delta > 1e-7).sum()),
        "ties": int((delta.abs() <= 1e-7).sum()),
        "losses": int((delta < -1e-7).sum())
    })

comparison = pd.DataFrame(comparisons)

print(comparison.round(5).to_string(index=False))

section("06 | VALUE OF INVESTIGATION")

values = choices.set_index("case_id").copy()

values["realized_gain"] = (
    paired["P5_NEXTMOVE"]
    - paired["P1_Immediate"]
)

investigated = values[
    values["selected"] != "act_now"
]

print("Investigated cases:", len(investigated))

if not investigated.empty:

    print(
        "Mean predicted gain:",
        round(
            investigated[
                "predicted_information_value"
            ].mean(), 5
        )
    )

    print(
        "Mean realized simulated gain:",
        round(
            investigated["realized_gain"].mean(),
            5
        )
    )

    print(
        "Beneficial investigations:",
        int((investigated["realized_gain"] > 1e-7).sum())
    )

    print(
        "Harmful investigations:",
        int((investigated["realized_gain"] < -1e-7).sum())
    )

section("07 | DAILY PERFORMANCE")

daily = results.pivot_table(
    index="day",
    columns="method",
    values="contribution",
    aggfunc="mean"
)

print(daily.round(4).to_string())

section("08 | ACCEPTANCE REVIEW")

checks = {
    "500 historical cases":
        len(cases) == 500,

    "Seven policies":
        results["method"].nunique() == 7,

    "Four operational worlds per case":
        len(results) == 500 * 4 * 7,

    "No missing policy comparisons":
        not paired.isna().any().any(),

    "Finite financial outcomes":
        bool(np.isfinite(
            results["contribution"]
        ).all()),

    "Nonnegative realized regret":
        bool((results["regret"] >= -1e-6).all()),

    "Nonnegative selected modeled information value":
        bool((
            choices["predicted_information_value"] >= -1e-6
        ).all()),

    "Selected value bounded by perfect information":
        bool((
            choices["predicted_information_value"]
            <= choices[
                "perfect_operational_information_value"
            ] + 1e-6
        ).all())
}

for name, passed in checks.items():
    print(
        f"{'PASS' if passed else 'REVIEW':8} | {name}"
    )

results.to_csv(
    OUT / "operational_replay.csv",
    index=False
)

summary.to_csv(
    OUT / "policy_summary.csv"
)

comparison.to_csv(
    OUT / "paired_comparison.csv",
    index=False
)

values.to_csv(
    OUT / "investigation_values.csv"
)

daily.to_csv(
    OUT / "daily_performance.csv"
)

report = {
    "experiment": "E012",
    "historical_cases": len(cases),
    "operational_worlds": 4,
    "policies": 7,
    "evaluations": len(results),
    "investigated_cases": len(investigated),
    "mean_realized_gain_against_immediate": float(
        values["realized_gain"].mean()
    ),
    "economic_results": "simulated",
    "exploratory_evaluation": True,
    "checks": {
        key: bool(value)
        for key, value in checks.items()
    },
    "runtime_seconds": round(time.time()-start, 3)
}

with (OUT / "report.json").open("w") as file:
    json.dump(report, file, indent=2)

print("\nRuntime:", report["runtime_seconds"], "seconds")
print("Results:", OUT.resolve())

print(
    "\nE012 EXECUTION COMPLETE"
    if all(checks.values())
    else "\nE012 REVIEW REQUIRED"
)
