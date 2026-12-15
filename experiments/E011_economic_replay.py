from pathlib import Path
from dataclasses import replace
import sys
import json
import time
import math
import duckdb
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.optimization.strategy_engine import (
    ScenarioConfig,
    optimize_case
)

from backend.resolution.resolution_engine import (
    resolve_case
)

OUT = ROOT / "results/E011"
OUT.mkdir(parents=True, exist_ok=True)

START = time.time()
SEED = 20261215
N_CASES = 500

rng = np.random.default_rng(SEED)

def section(name):
    print("\n" + "=" * 75)
    print(name)
    print("=" * 75, flush=True)

section("NEXTMOVE | E011 — ECONOMIC DECISION REPLAY")

predictions = pd.read_parquet(
    ROOT / "results/E009/official_predictions.parquet"
)

calibration = json.loads(
    (
        ROOT / "results/E004/calibration_config.json"
    ).read_text(encoding="utf-8-sig")
)

con = duckdb.connect()

con.execute("SET threads = 4")
con.execute("SET memory_limit = '3GB'")

con.read_parquet(
    str(ROOT / "data/raw/data/eval.parquet")
).create_view("raw_eval")

observations = con.execute("""
SELECT
    city_id,
    product_id,
    store_id,
    CAST(dt AS DATE) AS day,
    hours_sale[18:22] AS evening_hourly
FROM raw_eval
WHERE list_sum(hours_stock_status[7:22]) = 0
""").df()

con.close()

predictions["day"] = pd.to_datetime(
    predictions["day"]
)

observations["day"] = pd.to_datetime(
    observations["day"]
)

keys = [
    "city_id",
    "product_id",
    "store_id",
    "day"
]

df = predictions.merge(
    observations,
    on=keys,
    how="inner",
    validate="one_to_one"
)

df = df[
    (df["sales_before_17"] > 0)
    & (df["valid_history_14"] >= 5)
    & (df["lightgbm"] >= 0.1)
].copy()

df["random_order"] = rng.random(len(df))

df = df.sort_values(
    ["city_id", "product_id", "day", "random_order"]
)

pair_keys = ["city_id", "product_id", "day"]

df["pair_rank"] = df.groupby(
    pair_keys
).cumcount()

sources = df[df["pair_rank"] == 0].copy()
receivers = df[df["pair_rank"] == 1].copy()

pairs = sources.merge(
    receivers,
    on=pair_keys,
    suffixes=("_s", "_r"),
    validate="one_to_one"
)

section("01 | ELIGIBLE HISTORICAL PAIRS")

print("Eligible store observations:", len(df))
print("Eligible store pairs:", len(pairs))

if len(pairs) < 100:
    raise RuntimeError(
        "Insufficient eligible pairs for planned replay"
    )

pairs = pairs.sample(
    n=min(N_CASES, len(pairs)),
    random_state=SEED
).reset_index(drop=True)

print("Selected pairs:", len(pairs))
print("Cities:", pairs["city_id"].nunique())
print("Products:", pairs["product_id"].nunique())
print("Evaluation days:", pairs["day"].nunique())

def demand_band(value):

    thresholds = calibration["demand_thresholds"]

    labels = [
        "very_low",
        "low",
        "medium",
        "high",
        "very_high"
    ]

    return labels[
        int(np.searchsorted(
            thresholds,
            value,
            side="left"
        ))
    ]

def build_store(row, suffix, role):

    forecast = float(row[f"lightgbm_{suffix}"])

    group = demand_band(forecast) + "__available"

    q = calibration["group_quantiles"].get(
        group,
        calibration["global_quantile"]
    )

    return {
        "role": role,
        "store_id": int(row[f"store_id_{suffix}"]),
        "forecast": forecast,
        "lower": max(0.0, forecast-q),
        "upper": forecast+q,

        "evidence_limited": (
            group not in calibration["group_quantiles"]
        )
    }

def realized_outcome(
    quantity,
    source_stock,
    receiver_stock,
    source_demand,
    receiver_hourly,
    config,
    delay=0,
    investigation_cost=0
):

    arrival = config.transfer_minutes + delay

    if quantity > 0 and arrival >= config.remaining_minutes:
        raise ValueError("Transfer arrives after closing")

    if quantity > min(
        config.capacity,
        max(0, source_stock-config.source_reserve)
    ):
        raise ValueError("Infeasible transfer")

    source_sales = min(
        source_stock-quantity,
        source_demand
    )

    receiving_inventory = float(receiver_stock)
    receiver_sales = 0.0
    delivered = False

    for hour, demand in enumerate(receiver_hourly):

        hour_start = hour * 60

        before_fraction = np.clip(
            (arrival-hour_start)/60,
            0,
            1
        )

        before_demand = demand * before_fraction
        after_demand = demand - before_demand

        sold = min(
            receiving_inventory,
            before_demand
        )

        receiver_sales += sold
        receiving_inventory -= sold

        if (
            not delivered
            and arrival < hour_start + 60
        ):
            receiving_inventory += quantity
            delivered = True

        sold = min(
            receiving_inventory,
            after_demand
        )

        receiver_sales += sold
        receiving_inventory -= sold

    total_demand = (
        source_demand + sum(receiver_hourly)
    )

    total_sales = source_sales + receiver_sales

    unsold = max(
        0.0,
        source_stock + receiver_stock - total_sales
    )

    unmet = max(
        0.0,
        total_demand - total_sales
    )

    transport_cost = (
        config.fixed_transfer_cost
        + quantity * config.variable_transfer_cost
        if quantity > 0 else 0.0
    )

    contribution = (
        total_sales * config.selling_price
        - transport_cost
        - unsold * config.disposal_cost
        - investigation_cost
    )

    return {
        "contribution": float(contribution),
        "unsold": float(unsold),
        "unmet": float(unmet),
        "transport_cost": float(transport_cost),
        "investigation_cost": float(investigation_cost)
    }

def weighted_resolution(
    resolution,
    source_demand,
    receiver_demand,
    case,
    evaluate
):

    if resolution["resolution"] == "act_now":

        quantity = resolution[
            "immediate_action"
        ]["quantity"]

        return evaluate(quantity, 0, 0)

    option = next(
        item for item in resolution["options"]
        if item["id"]
        == resolution["recommended_investigation"]
    )

    stores = {
        s["role"]: s for s in case["stores"]
    }

    observed = {
        "source": source_demand,
        "receiver": receiver_demand
    }

    actual_classes = {
        name: (
            "high"
            if observed[name] >= stores[name]["forecast"] * 10
            else "low"
        )
        for name in observed
    }

    values = []
    probabilities = []

    for outcome in option["outcomes"]:

        tokens = outcome["signal"].split("_")

        probability = 1.0

        for i in range(0, len(tokens), 2):

            role = tokens[i]
            signal = tokens[i+1]

            probability *= (
                option["accuracy"]
                if signal == actual_classes[role]
                else 1-option["accuracy"]
            )

        quantity = outcome["revised_action"]["quantity"]

        values.append(
            evaluate(
                quantity,
                option["delay_minutes"],
                option["cost_cny"]
            )
        )

        probabilities.append(probability)

    assert np.isclose(sum(probabilities), 1)

    return {
        key: float(sum(
            p * value[key]
            for p, value in zip(probabilities, values)
        ))
        for key in values[0]
    }

section("02 | RUNNING FIVE DECISION POLICIES")

records = []

for index, row in pairs.iterrows():

    case = {
        "case_id": f"REPLAY-{index+1:04d}",
        "stores": [
            build_store(row, "s", "source"),
            build_store(row, "r", "receiver")
        ]
    }

    source_stock = int(rng.integers(3, 31))

    transfer_minutes = int(
        rng.choice([30, 60, 90, 120, 180, 240])
    )

    config = ScenarioConfig(
        source_stock=source_stock,
        receiver_stock=0,
        capacity=15,
        source_reserve=2,
        transfer_minutes=transfer_minutes,
        fixed_transfer_cost=float(
            rng.choice([5, 12, 25, 50])
        ),
        variable_transfer_cost=float(
            rng.choice([1.0, 1.5, 3.0])
        ),
        discounts=(0.0,)
    )

    solution = optimize_case(case, config)

    resolution = resolve_case(case, config)

    maximum = solution["maximum_feasible_transfer"]

    policies = {
        "B0_Hold": 0,

        "B1_Rule": math.ceil(maximum/2),

        "B2_ExpectedProfit":
            resolution["immediate_action"]["quantity"],

        "B3_NEXTMOVE_Risk":
            solution["recommendation"]["transfer_quantity"]
    }

    source_demand = float(
        sum(row["evening_hourly_s"]) * 10
    )

    receiver_hourly = np.asarray(
        row["evening_hourly_r"],
        dtype=float
    ) * 10

    receiver_demand = float(receiver_hourly.sum())

    def evaluate(quantity, delay=0, cost=0):

        return realized_outcome(
            quantity,
            source_stock,
            0,
            source_demand,
            receiver_hourly,
            config,
            delay,
            cost
        )

    oracle_value = max(
        evaluate(q)["contribution"]
        for q in range(maximum+1)
    )

    outcomes = {
        name: evaluate(quantity)
        for name, quantity in policies.items()
    }

    outcomes["B4_NEXTMOVE_Resolution"] = (
        weighted_resolution(
            resolution,
            source_demand,
            receiver_demand,
            case,
            evaluate
        )
    )

    for method, outcome in outcomes.items():

        records.append({
            "case_id": case["case_id"],
            "day": str(row["day"].date()),
            "city_id": int(row["city_id"]),
            "product_id": int(row["product_id"]),
            "source_store": int(row["store_id_s"]),
            "receiver_store": int(row["store_id_r"]),
            "source_stock": source_stock,
            "delivery_minutes": transfer_minutes,
            "method": method,
            **outcome,
            "regret": (
                oracle_value
                - outcome["contribution"]
            ),
            "oracle_contribution": oracle_value
        })

    if (index+1) % 50 == 0:
        print(
            f"Completed {index+1}/{len(pairs)}",
            flush=True
        )

results = pd.DataFrame(records)

section("03 | INDEPENDENT ECONOMIC COMPARISON")

summary = results.groupby("method").agg(
    cases=("case_id", "size"),
    mean_contribution=("contribution", "mean"),
    mean_unsold=("unsold", "mean"),
    mean_unmet=("unmet", "mean"),
    mean_regret=("regret", "mean"),
    median_regret=("regret", "median"),
    mean_investigation_cost=(
        "investigation_cost", "mean"
    )
)

print(summary.round(5).to_string())

section("04 | PAIRED POLICY COMPARISONS")

pivot = results.pivot(
    index="case_id",
    columns="method",
    values="contribution"
)

comparisons = []

for method in [
    "B2_ExpectedProfit",
    "B3_NEXTMOVE_Risk",
    "B4_NEXTMOVE_Resolution"
]:

    for baseline in [
        "B0_Hold",
        "B1_Rule",
        "B2_ExpectedProfit"
    ]:

        if method == baseline:
            continue

        difference = (
            pivot[method] - pivot[baseline]
        )

        comparisons.append({
            "method": method,
            "baseline": baseline,
            "mean_gain_cny": difference.mean(),
            "median_gain_cny": difference.median(),
            "wins": int((difference > 1e-7).sum()),
            "ties": int(
                (difference.abs() <= 1e-7).sum()
            ),
            "losses": int((difference < -1e-7).sum())
        })

comparison = pd.DataFrame(comparisons)

print(comparison.round(5).to_string(index=False))

section("05 | DOWNSIDE RISK")

risk = results.groupby("method").agg(
    regret_p90=(
        "regret",
        lambda x: x.quantile(0.90)
    ),
    regret_p95=(
        "regret",
        lambda x: x.quantile(0.95)
    ),
    worst_regret=("regret", "max"),
    worst_contribution=("contribution", "min")
)

print(risk.round(5).to_string())

section("06 | DAILY PERFORMANCE")

daily = results.pivot_table(
    index="day",
    columns="method",
    values="contribution",
    aggfunc="mean"
)

print(daily.round(4).to_string())

section("07 | ACCEPTANCE REVIEW")

checks = {
    "At least 100 historical pairs":
        len(pairs) >= 100,

    "Five policies evaluated":
        results["method"].nunique() == 5,

    "Complete paired comparison":
        not pivot.isna().any().any(),

    "Finite contributions":
        bool(np.isfinite(
            results["contribution"]
        ).all()),

    "Nonnegative unmet demand":
        bool((results["unmet"] >= -1e-7).all()),

    "Nonnegative unsold inventory":
        bool((results["unsold"] >= -1e-7).all()),

    "Nonnegative realized regret":
        bool((results["regret"] >= -1e-6).all()),

    "Distinct paired stores":
        bool((
            pairs["store_id_s"]
            != pairs["store_id_r"]
        ).all())
}

for name, passed in checks.items():
    print(f"{'PASS' if passed else 'REVIEW':8} | {name}")

results.to_csv(
    OUT / "economic_replay.csv",
    index=False
)

summary.to_csv(
    OUT / "economic_summary.csv"
)

comparison.to_csv(
    OUT / "paired_comparison.csv",
    index=False
)

risk.to_csv(
    OUT / "downside_risk.csv"
)

daily.to_csv(
    OUT / "daily_performance.csv"
)

report = {
    "experiment": "E011",
    "seed": SEED,
    "historical_pairs": len(pairs),
    "policy_evaluations": len(results),
    "economic_results": "simulated",
    "discounts_enabled": False,
    "information_signal_accuracy": "assumed",
    "demand_proxy": "observed in-stock evening sales",
    "checks": {
        key: bool(value)
        for key, value in checks.items()
    },
    "runtime_seconds": round(time.time()-START, 3)
}

with (OUT / "report.json").open("w") as file:
    json.dump(report, file, indent=2)

print("\nRuntime:", report["runtime_seconds"], "seconds")
print("Results:", OUT.resolve())

print(
    "\nE011 EXECUTION COMPLETE"
    if all(checks.values())
    else "\nE011 REVIEW REQUIRED"
)
