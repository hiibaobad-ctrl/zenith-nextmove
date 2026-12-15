from pathlib import Path
import ast
import json
import time
import duckdb
import numpy as np
import pandas as pd
import lightgbm as lgb

ROOT = Path(__file__).resolve().parents[1]

OUT = ROOT / "results/E009"
OUT.mkdir(parents=True, exist_ok=True)

start = time.time()

def section(title):
    print("\n" + "=" * 76)
    print(title)
    print("=" * 76, flush=True)

section("NEXTMOVE | E009 — INDEPENDENT FORECAST EVALUATION")

model = lgb.Booster(
    model_file=str(
        ROOT / "models/E003/lightgbm_demand.txt"
    )
)

features = json.loads(
    (ROOT / "models/E003/features.json").read_text(
        encoding="utf-8-sig"
    )
)

calibration = json.loads(
    (
        ROOT / "results/E004/calibration_config.json"
    ).read_text(encoding="utf-8-sig")
)

assert model.feature_name() == features

con = duckdb.connect()

con.execute("SET threads = 4")
con.execute("SET memory_limit = '3GB'")

con.read_parquet(
    str(ROOT / "data/raw/data/train.parquet")
).create_view("train_data")

con.read_parquet(
    str(ROOT / "data/raw/data/eval.parquet")
).create_view("evaluation_data")

con.execute("""
CREATE TEMP VIEW retail AS
SELECT *
FROM train_data
WHERE CAST(dt AS DATE) >= DATE '2024-06-12'

UNION ALL

SELECT *
FROM evaluation_data
""")

source = (
    ROOT / "experiments/E003_lightgbm_demand.py"
).read_text(encoding="utf-8-sig")

tree = ast.parse(source)

queries = {}

for node in ast.walk(tree):

    if not isinstance(node, ast.Call):
        continue

    if not isinstance(node.func, ast.Attribute):
        continue

    if node.func.attr != "execute" or not node.args:
        continue

    argument = node.args[0]

    if not isinstance(argument, ast.Constant):
        continue

    sql = argument.value

    if not isinstance(sql, str):
        continue

    normalized = " ".join(sql.upper().split())

    for name in ["DAILY", "FEATURES"]:

        if normalized.startswith(
            f"CREATE TEMP TABLE {name} AS"
        ):
            queries[name] = sql

assert set(queries) == {"DAILY", "FEATURES"}

section("01 | REUSING FROZEN E003 FEATURE DEFINITIONS")

con.execute(queries["DAILY"])
con.execute(queries["FEATURES"])

evaluation = con.execute("""
SELECT
    f.*,
    h.history_7
FROM features f
JOIN (
    SELECT
        city_id,
        store_id,
        product_id,
        day,
        COUNT(target) OVER (
            PARTITION BY city_id, store_id, product_id
            ORDER BY day
            RANGE BETWEEN INTERVAL 7 DAY PRECEDING
            AND INTERVAL 1 DAY PRECEDING
        ) AS history_7
    FROM daily
) h
USING (city_id, store_id, product_id, day)

WHERE f.day BETWEEN DATE '2024-06-26'
AND DATE '2024-07-02'

ORDER BY f.day, f.city_id, f.store_id, f.product_id
""").df()

con.close()

print("Official evaluation rows:", len(evaluation))

assert len(evaluation) == 350000
assert evaluation["day"].nunique() == 7

categorical = [
    "city_id",
    "store_id",
    "product_id",
    "category_id",
    "weekday"
]

for column in features:

    if column in categorical:
        evaluation[column] = (
            evaluation[column]
            .fillna(-1)
            .astype("int32")
        )
    else:
        evaluation[column] = (
            evaluation[column].astype("float32")
        )

evaluation["lightgbm"] = np.maximum(
    model.predict(evaluation[features]),
    0
)

assert np.isfinite(evaluation["lightgbm"]).all()

df = evaluation[
    evaluation["target"].notna()
].copy()

df["historical_mean"] = df[
    "evening_mean_14"
].where(
    df["valid_history_14"] >= 5
)

df["recent_mean"] = df[
    "evening_mean_7"
].where(
    df["history_7"] >= 3
)

df["seasonal_naive"] = df["lag_7"]

methods = [
    "historical_mean",
    "recent_mean",
    "seasonal_naive",
    "lightgbm"
]

common = df.dropna(
    subset=methods
).copy()

shortage = common[
    (common["recent_stockout"] == 3)
    & (common["sales_before_17"] > 0)
].copy()

section("02 | EVALUATION POPULATIONS")

print("All records:", len(evaluation))
print("Observable evenings:", len(df))
print("Censored evenings:", len(evaluation)-len(df))
print("Common baseline records:", len(common))
print("Recent shortage records:", len(shortage))

assert len(common) > 0

def evaluate(frame, method, population):

    actual = frame["target"].to_numpy(dtype=float)
    prediction = frame[method].to_numpy(dtype=float)

    error = prediction - actual

    denominator = np.abs(actual).sum()

    return {
        "population": population,
        "model": method,
        "N": len(frame),
        "MAE": float(np.abs(error).mean()),
        "RMSE": float(np.sqrt(np.mean(error**2))),
        "WAPE_pct": (
            float(100 * np.abs(error).sum()/denominator)
            if denominator > 0 else None
        ),
        "Bias": float(error.mean())
    }

rows = []

for population, frame in [
    ("general", common),
    ("recent_shortage", shortage)
]:

    if frame.empty:
        continue

    for method in methods:
        rows.append(
            evaluate(frame, method, population)
        )

rows.append(
    evaluate(
        df,
        "lightgbm",
        "full_observable"
    )
)

metrics = pd.DataFrame(rows).sort_values(
    ["population", "MAE"]
)

section("03 | INDEPENDENT MODEL PERFORMANCE")

print(metrics.round(6).to_string(index=False))

metrics.to_csv(
    OUT / "forecast_metrics.csv",
    index=False
)

general = metrics[
    metrics["population"] == "general"
]

best = general[
    general["model"] != "lightgbm"
].sort_values("MAE").iloc[0]

ml = general[
    general["model"] == "lightgbm"
].iloc[0]

improvement = 100 * (
    best["MAE"] - ml["MAE"]
) / best["MAE"]

print("\nBest baseline:", best["model"])
print(f"Independent MAE improvement: {improvement:+.4f}%")

section("04 | FROZEN UNCERTAINTY CALIBRATION")

df["band"] = pd.cut(
    df["lightgbm"],
    bins=[
        -np.inf,
        *calibration["demand_thresholds"],
        np.inf
    ],
    labels=[
        "very_low",
        "low",
        "medium",
        "high",
        "very_high"
    ]
).astype(str)

df["context"] = np.select(
    [
        df["recent_stockout"] == 3,
        df["recent_stockout"] > 0,
        df["stockout_before_17"] > 0
    ],
    [
        "recent_full_shortage",
        "recent_partial_shortage",
        "earlier_shortage"
    ],
    default="available"
)

df["group"] = df["band"] + "__" + df["context"]

df["global_q"] = calibration["global_quantile"]

df["adaptive_q"] = df["group"].map(
    calibration["group_quantiles"]
).fillna(
    calibration["global_quantile"]
)

interval_rows = []

populations = {
    "all": df,
    "any_stockout": df[
        df["stockout_before_17"] > 0
    ],
    "recent_shortage": df[
        (df["recent_stockout"] == 3)
        & (df["sales_before_17"] > 0)
    ],
    "high_forecast": df[
        df["lightgbm"] > 0.5
    ],
    "very_high": df[
        df["lightgbm"] > 1.0
    ]
}

for population, frame in populations.items():

    if frame.empty:
        continue

    actual = frame["target"].to_numpy(dtype=float)

    for method in ["global", "adaptive"]:

        prediction = frame["lightgbm"].to_numpy()
        q = frame[f"{method}_q"].to_numpy()

        lower = np.maximum(0, prediction - q)
        upper = prediction + q

        covered = (
            (actual >= lower)
            & (actual <= upper)
        )

        width = upper - lower

        score = (
            width
            + 20 * np.maximum(lower - actual, 0)
            + 20 * np.maximum(actual - upper, 0)
        )

        interval_rows.append({
            "population": population,
            "method": method,
            "N": len(frame),
            "coverage_pct": float(100 * covered.mean()),
            "mean_width": float(width.mean()),
            "interval_score": float(score.mean())
        })

intervals = pd.DataFrame(interval_rows)

print(intervals.round(5).to_string(index=False))

intervals.to_csv(
    OUT / "interval_metrics.csv",
    index=False
)

overall = intervals[
    intervals["population"] == "all"
].set_index("method")

score_gain = 100 * (
    overall.loc["global", "interval_score"]
    - overall.loc["adaptive", "interval_score"]
) / overall.loc["global", "interval_score"]

print(
    f"\nIndependent interval score improvement: "
    f"{score_gain:+.4f}%"
)

section("05 | DAILY PAIRED COMPARISON")

daily_rows = []

for day, data in common.groupby("day"):

    actual = data["target"]

    baseline_error = (
        data[best["model"]] - actual
    ).abs().mean()

    ml_error = (
        data["lightgbm"] - actual
    ).abs().mean()

    daily_rows.append({
        "day": str(day.date()),
        "records": len(data),
        "baseline_MAE": baseline_error,
        "lightgbm_MAE": ml_error,
        "improvement_pct":
            100 * (baseline_error-ml_error)
            / baseline_error
    })

daily = pd.DataFrame(daily_rows)

print(daily.round(6).to_string(index=False))

daily.to_csv(
    OUT / "daily_comparison.csv",
    index=False
)

print(
    "\nDays LightGBM wins:",
    int((daily["improvement_pct"] > 0).sum()),
    "/ 7"
)

section("06 | SAVE INDEPENDENT RESULTS")

evaluation.to_parquet(
    OUT / "official_predictions.parquet",
    index=False
)

report = {
    "experiment": "E009",
    "evaluation_period": [
        "2024-06-26",
        "2024-07-02"
    ],
    "evaluation_protocol":
        "Rolling daily evaluation with frozen model and calibration",
    "training_performed": False,
    "official_rows": len(evaluation),
    "observable_rows": len(df),
    "common_rows": len(common),
    "shortage_rows": len(shortage),
    "best_baseline": best["model"],
    "mae_improvement_pct": float(improvement),
    "interval_score_improvement_pct": float(score_gain),
    "daily_wins": int(
        (daily["improvement_pct"] > 0).sum()
    ),
    "runtime_seconds": round(time.time()-start, 3)
}

with (OUT / "report.json").open("w") as file:
    json.dump(report, file, indent=2)

print("\nRuntime:", report["runtime_seconds"], "seconds")
print("\nE009 FORECAST EVALUATION COMPLETE")
