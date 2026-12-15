from pathlib import Path
import pandas as pd
import numpy as np
import json
import time
import math

start = time.time()

OUT = Path("results/E004")
OUT.mkdir(parents=True, exist_ok=True)

ALPHA = 0.10
MIN_GROUP_SIZE = 200

def section(title):
    print("\n" + "=" * 75)
    print(title)
    print("=" * 75, flush=True)

section("NEXTMOVE | E004 — UNCERTAINTY INTELLIGENCE")

df = pd.read_parquet(
    "results/E003/validation_predictions.parquet"
)

df["day"] = pd.to_datetime(df["day"])

df["absolute_error"] = (
    df["target"] - df["lightgbm"]
).abs()

assert np.isfinite(
    df[["target", "lightgbm", "absolute_error"]].to_numpy()
).all()

section("01 | CHRONOLOGICAL CALIBRATION SPLIT")

cal = df[
    df["day"] <= pd.Timestamp("2024-06-18")
].copy()

test = df[
    df["day"] >= pd.Timestamp("2024-06-19")
].copy()

assert cal["day"].max() < test["day"].min()

print("Calibration records:", len(cal))
print("Evaluation records:", len(test))
print("Nominal coverage:", 1 - ALPHA)
print("Official evaluation untouched")

section("02 | FORECAST ERROR DISTRIBUTION")

print(
    cal["absolute_error"].describe(
        percentiles=[0.50, 0.75, 0.90, 0.95, 0.99]
    ).round(6).to_string()
)

def conformal_quantile(values, alpha=ALPHA):
    values = np.asarray(values, dtype=float)
    n = len(values)

    if n == 0:
        raise ValueError("Empty calibration sample")

    rank = math.ceil((n + 1) * (1 - alpha))

    if rank > n:
        return float("inf")

    return float(
        np.partition(values, rank - 1)[rank - 1]
    )

section("03 | GLOBAL CONFORMAL INTERVAL")

global_q = conformal_quantile(
    cal["absolute_error"]
)

print(f"Global residual quantile: {global_q:.6f}")

test["global_lower"] = np.maximum(
    0, test["lightgbm"] - global_q
)

test["global_upper"] = (
    test["lightgbm"] + global_q
)

section("04 | ADAPTIVE UNCERTAINTY GROUPS")

bins = [-np.inf, 0.1, 0.25, 0.5, 1.0, np.inf]

labels = [
    "very_low",
    "low",
    "medium",
    "high",
    "very_high"
]

def build_groups(frame):

    frame["demand_band"] = pd.cut(
        frame["lightgbm"],
        bins=bins,
        labels=labels
    ).astype(str)

    frame["stock_context"] = np.select(
        [
            frame["recent_stockout"] == 3,
            frame["recent_stockout"] > 0,
            frame["stockout_before_17"] > 0
        ],
        [
            "recent_full_shortage",
            "recent_partial_shortage",
            "earlier_shortage"
        ],
        default="available"
    )

    frame["group"] = (
        frame["demand_band"]
        + "__"
        + frame["stock_context"]
    )

build_groups(cal)
build_groups(test)

group_quantiles = {}
group_rows = []

for name, group in cal.groupby("group"):

    n = len(group)

    if n >= MIN_GROUP_SIZE:
        q = conformal_quantile(
            group["absolute_error"]
        )
        source = "group"
    else:
        q = global_q
        source = "global_fallback"

    group_quantiles[name] = q

    group_rows.append({
        "group": name,
        "calibration_n": n,
        "quantile": q,
        "source": source
    })

group_table = pd.DataFrame(group_rows)

print(group_table.round(5).to_string(index=False))

group_table.to_csv(
    OUT / "calibration_groups.csv",
    index=False
)

test["adaptive_q"] = (
    test["group"]
    .map(group_quantiles)
    .fillna(global_q)
)

test["adaptive_lower"] = np.maximum(
    0,
    test["lightgbm"] - test["adaptive_q"]
)

test["adaptive_upper"] = (
    test["lightgbm"] + test["adaptive_q"]
)

section("05 | INTERVAL EVALUATION")

def evaluate(frame, method, population):

    lower = frame[f"{method}_lower"].to_numpy()
    upper = frame[f"{method}_upper"].to_numpy()
    actual = frame["target"].to_numpy()

    covered = (
        (actual >= lower)
        & (actual <= upper)
    )

    width = upper - lower

    score = (
        width
        + (2 / ALPHA) * np.maximum(lower - actual, 0)
        + (2 / ALPHA) * np.maximum(actual - upper, 0)
    )

    return {
        "population": population,
        "method": method,
        "N": len(frame),
        "coverage_pct": 100 * covered.mean(),
        "coverage_gap_pp": 100 * covered.mean() - 90,
        "mean_width": width.mean(),
        "median_width": np.median(width),
        "interval_score": score.mean(),
        "above_upper_pct": 100 * (actual > upper).mean(),
        "below_lower_pct": 100 * (actual < lower).mean()
    }

populations = {
    "all": test,
    "no_stockout": test[
        test["stockout_before_17"] == 0
    ],
    "any_stockout": test[
        test["stockout_before_17"] > 0
    ],
    "recent_shortage": test[
        (test["recent_stockout"] == 3)
        & (test["sales_before_17"] > 0)
    ],
    "high_forecast": test[
        test["lightgbm"] > 0.5
    ]
}

rows = []

for name, frame in populations.items():

    if frame.empty:
        continue

    for method in ["global", "adaptive"]:
        rows.append(
            evaluate(frame, method, name)
        )

metrics = pd.DataFrame(rows)

print(metrics.round(5).to_string(index=False))

metrics.to_csv(
    OUT / "interval_metrics.csv",
    index=False
)

section("06 | ADAPTIVE VS GLOBAL")

overall = metrics[
    metrics["population"] == "all"
].set_index("method")

global_width = overall.loc[
    "global", "mean_width"
]

adaptive_width = overall.loc[
    "adaptive", "mean_width"
]

global_score = overall.loc[
    "global", "interval_score"
]

adaptive_score = overall.loc[
    "adaptive", "interval_score"
]

width_improvement = (
    100 * (global_width - adaptive_width)
    / global_width
)

score_improvement = (
    100 * (global_score - adaptive_score)
    / global_score
)

print(
    "Global coverage:",
    round(overall.loc["global", "coverage_pct"], 4)
)

print(
    "Adaptive coverage:",
    round(overall.loc["adaptive", "coverage_pct"], 4)
)

print(
    f"Width reduction: {width_improvement:+.3f}%"
)

print(
    f"Interval score improvement: {score_improvement:+.3f}%"
)

section("07 | COVERAGE BY DEMAND LEVEL")

band_rows = []

for name, frame in test.groupby("demand_band"):

    for method in ["global", "adaptive"]:

        band_rows.append(
            evaluate(frame, method, name)
        )

band_metrics = pd.DataFrame(band_rows)

print(
    band_metrics.round(5).to_string(index=False)
)

band_metrics.to_csv(
    OUT / "demand_band_metrics.csv",
    index=False
)

section("08 | EXAMPLE UNCERTAINTY RECORDS")

columns = [
    "city_id",
    "store_id",
    "product_id",
    "day",
    "lightgbm",
    "adaptive_lower",
    "adaptive_upper",
    "target",
    "stock_context"
]

examples = test[columns].sample(
    n=min(10, len(test)),
    random_state=42
)

print(examples.round(5).to_string(index=False))

examples.to_csv(
    OUT / "examples.csv",
    index=False
)

section("09 | ARTIFACT EXPORT")

test.to_parquet(
    OUT / "uncertainty_predictions.parquet",
    index=False
)

calibration_config = {
    "alpha": ALPHA,
    "global_quantile": global_q,
    "minimum_group_size": MIN_GROUP_SIZE,
    "demand_thresholds": [0.1, 0.25, 0.5, 1.0],
    "group_quantiles": group_quantiles
}

with (OUT / "calibration_config.json").open("w") as file:
    json.dump(calibration_config, file, indent=2)

checks = {
    "Chronological separation":
        bool(cal["day"].max() < test["day"].min()),

    "Nonnegative bounds":
        bool((test["adaptive_lower"] >= 0).all()),

    "Valid interval ordering":
        bool((
            test["adaptive_upper"]
            >= test["adaptive_lower"]
        ).all()),

    "Finite predictions":
        bool(np.isfinite(
            test[
                ["adaptive_lower", "adaptive_upper"]
            ].to_numpy()
        ).all()),

    "Both methods evaluated":
        len(overall) == 2
}

section("10 | ACCEPTANCE REVIEW")

for name, passed in checks.items():
    print(f"{'PASS' if passed else 'REVIEW':8} | {name}")

report = {
    "experiment": "E004",
    "calibration_records": len(cal),
    "evaluation_records": len(test),
    "nominal_coverage": 0.90,
    "global_quantile": global_q,
    "global_coverage_pct": float(
        overall.loc["global", "coverage_pct"]
    ),
    "adaptive_coverage_pct": float(
        overall.loc["adaptive", "coverage_pct"]
    ),
    "width_reduction_pct": float(width_improvement),
    "score_improvement_pct": float(score_improvement),
    "checks": checks,
    "official_evaluation_used": False,
    "runtime_seconds": round(time.time() - start, 2)
}

with (OUT / "report.json").open("w") as file:
    json.dump(report, file, indent=2)

print("\nRuntime:", report["runtime_seconds"], "seconds")
print("Saved results:", OUT.resolve())
print("\nE004 EXECUTION COMPLETE")
