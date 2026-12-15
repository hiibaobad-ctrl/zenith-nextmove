from pathlib import Path
import duckdb
import pandas as pd
import numpy as np
import time
import json

start = time.time()

OUT = Path("results/E002")
OUT.mkdir(parents=True, exist_ok=True)

con = duckdb.connect()

con.execute("SET threads = 4")
con.execute("SET memory_limit = '3GB'")

path = Path("data/raw/data/train.parquet")

con.read_parquet(str(path)).create_view("retail")

def section(title):
    print("\n" + "=" * 75)
    print(title)
    print("=" * 75, flush=True)

section("NEXTMOVE | E002 — FORECASTING BASELINES")

print("Decision time: 17:00")
print("Forecast horizon: 17:00-21:59")
print("Validation: 2024-06-12 to 2024-06-25")
print("Official evaluation file: untouched")

section("01 | BUILDING FORECAST TARGETS")

con.execute("""
CREATE TEMP TABLE daily AS
SELECT
    city_id,
    store_id,
    product_id,
    CAST(dt AS DATE) AS day,

    list_sum(hours_sale[7:17]) AS sales_before_17,

    list_sum(hours_stock_status[15:17]) AS recent_stockout,

    list_sum(hours_sale[18:22]) AS evening_sales,

    list_sum(hours_stock_status[18:22]) AS evening_stockout,

    CASE
        WHEN list_sum(hours_stock_status[18:22]) = 0
        THEN list_sum(hours_sale[18:22])
        ELSE NULL
    END AS observed_target

FROM retail
""")

print(con.execute("""
SELECT
    COUNT(*) AS records,
    COUNT(observed_target) AS observable_evenings,
    COUNT(*) - COUNT(observed_target) AS censored_evenings,
    ROUND(
        100.0 * COUNT(observed_target) / COUNT(*), 2
    ) AS observable_pct
FROM daily
""").df().to_string(index=False))

section("02 | COMPUTING HISTORICAL BASELINES")

con.execute("""
CREATE TEMP TABLE forecasts AS
SELECT
    *,

    AVG(observed_target) OVER w14 AS historical_mean,

    AVG(observed_target) OVER w7 AS recent_mean,

    COUNT(observed_target) OVER w14 AS history_14,

    COUNT(observed_target) OVER w7 AS history_7,

    MAX(observed_target) OVER (
        PARTITION BY city_id, store_id, product_id
        ORDER BY day
        RANGE BETWEEN INTERVAL 7 DAY PRECEDING
        AND INTERVAL 7 DAY PRECEDING
    ) AS seasonal_naive

FROM daily

WINDOW
    w14 AS (
        PARTITION BY city_id, store_id, product_id
        ORDER BY day
        RANGE BETWEEN INTERVAL 14 DAY PRECEDING
        AND INTERVAL 1 DAY PRECEDING
    ),

    w7 AS (
        PARTITION BY city_id, store_id, product_id
        ORDER BY day
        RANGE BETWEEN INTERVAL 7 DAY PRECEDING
        AND INTERVAL 1 DAY PRECEDING
    )
""")

section("03 | VALIDATION POPULATION")

validation = con.execute("""
SELECT *
FROM forecasts
WHERE day BETWEEN DATE '2024-06-12'
AND DATE '2024-06-25'
AND observed_target IS NOT NULL
ORDER BY day, city_id, store_id, product_id
""").df()

print("Observable validation records:", len(validation))

if validation.empty:
    raise RuntimeError("No observable validation records")

validation.loc[
    validation["history_14"] < 5,
    "historical_mean"
] = np.nan

validation.loc[
    validation["history_7"] < 3,
    "recent_mean"
] = np.nan

models = [
    "historical_mean",
    "seasonal_naive",
    "recent_mean"
]

section("04 | INDIVIDUAL MODEL COVERAGE")

coverage = []

for model in models:
    count = int(validation[model].notna().sum())

    coverage.append({
        "model": model,
        "available_predictions": count,
        "eligible_records": len(validation),
        "coverage_pct": round(
            100 * count / len(validation), 4
        )
    })

coverage = pd.DataFrame(coverage)

print(coverage.to_string(index=False))

coverage.to_csv(OUT / "coverage.csv", index=False)

section("05 | IDENTICAL COMPARISON DATASET")

common = validation.dropna(
    subset=models
).copy()

shortage = common[
    (common["recent_stockout"] == 3)
    & (common["sales_before_17"] > 0)
].copy()

print("Common prediction records:", len(common))
print("Recent shortage records:", len(shortage))

print(
    "Common coverage:",
    round(100 * len(common) / len(validation), 2),
    "%"
)

if common.empty:
    raise RuntimeError("No common prediction records")

def calculate_metrics(frame, population):

    rows = []

    if frame.empty:
        return rows

    actual = frame["observed_target"].to_numpy(
        dtype=float
    )

    for model in models:

        predicted = frame[model].to_numpy(
            dtype=float
        )

        error = predicted - actual

        denominator = np.abs(actual).sum()

        rows.append({
            "population": population,
            "model": model,
            "N": len(actual),
            "MAE": np.mean(np.abs(error)),
            "RMSE": np.sqrt(np.mean(error ** 2)),
            "WAPE_pct": (
                100 * np.abs(error).sum() / denominator
                if denominator > 0 else np.nan
            ),
            "Bias": np.mean(error),
            "Mean_actual": np.mean(actual),
            "Mean_prediction": np.mean(predicted)
        })

    return rows

section("06 | BASELINE PERFORMANCE")

rows = []

rows.extend(
    calculate_metrics(common, "general")
)

rows.extend(
    calculate_metrics(shortage, "recent_shortage")
)

metrics = pd.DataFrame(rows)

metrics = metrics.sort_values(
    ["population", "MAE"]
).reset_index(drop=True)

print(metrics.round(5).to_string(index=False))

metrics.to_csv(OUT / "baseline_metrics.csv", index=False)

section("07 | BEST BASELINES")

best = metrics.loc[
    metrics.groupby("population")["MAE"].idxmin()
].copy()

print(best.round(5).to_string(index=False))

best.to_csv(OUT / "best_baselines.csv", index=False)

section("08 | SAVING PREDICTIONS FOR E003")

common.to_parquet(
    OUT / "baseline_predictions.parquet",
    index=False
)

validation.to_parquet(
    OUT / "validation_population.parquet",
    index=False
)

section("09 | ACCEPTANCE REVIEW")

checks = {
    "Three general baselines evaluated":
        len(metrics[metrics["population"] == "general"]) == 3,

    "Identical comparison rows":
        not common[models].isna().any().any(),

    "Valid chronological window":
        bool(
            common["day"].min() >= pd.Timestamp("2024-06-12")
            and common["day"].max() <= pd.Timestamp("2024-06-25")
        ),

    "Finite primary metrics":
        bool(np.isfinite(metrics["MAE"]).all()),

    "Recent shortage subgroup available":
        len(shortage) > 0
}

for name, passed in checks.items():
    print(f"{'PASS' if passed else 'REVIEW':8} | {name}")

report = {
    "experiment": "E002",
    "target": "normalized evening sales under availability",
    "decision_time": "17:00",
    "forecast_hours": [17, 18, 19, 20, 21],
    "validation_records": len(validation),
    "common_records": len(common),
    "shortage_records": len(shortage),
    "best_models": json.loads(
        best.to_json(orient="records")
    ),
    "checks": checks,
    "status": (
        "COMPLETED"
        if all(checks.values())
        else "REVIEW_REQUIRED"
    ),
    "runtime_seconds": round(time.time() - start, 2)
}

with (OUT / "report.json").open("w", encoding="utf-8") as file:
    json.dump(report, file, indent=2)

print("\nFINAL STATUS:", report["status"])
print("Runtime:", report["runtime_seconds"], "seconds")
print("Saved results:", OUT.resolve())

print("\nE002 EXECUTION COMPLETE")
