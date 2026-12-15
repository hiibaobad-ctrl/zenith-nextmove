from pathlib import Path
import duckdb
import pandas as pd
import numpy as np
import lightgbm as lgb
import json
import time
import gc

start = time.time()

OUT = Path("results/E003")
OUT.mkdir(parents=True, exist_ok=True)

MODEL = Path("models/E003")
MODEL.mkdir(parents=True, exist_ok=True)

def section(title):
    print("\n" + "=" * 75)
    print(title)
    print("=" * 75, flush=True)

section("NEXTMOVE | E003 — MACHINE LEARNING DEMAND INTELLIGENCE")

con = duckdb.connect()
con.execute("SET threads = 4")
con.execute("SET memory_limit = '3GB'")

con.read_parquet(
    "data/raw/data/train.parquet"
).create_view("retail")

section("01 | CAUSAL FEATURE CONSTRUCTION")

con.execute("""
CREATE TEMP TABLE daily AS
SELECT
    city_id::INTEGER AS city_id,
    store_id::INTEGER AS store_id,
    product_id::INTEGER AS product_id,
    second_category_id::INTEGER AS category_id,

    CAST(dt AS DATE) AS day,

    CAST(dayofweek(CAST(dt AS DATE)) AS INTEGER)
        AS weekday,

    CAST(
        dayofweek(CAST(dt AS DATE)) IN (0, 6)
        AS INTEGER
    ) AS weekend,

    holiday_flag::INTEGER AS holiday_flag,

    list_sum(hours_sale[7:12]) AS morning_sales,

    list_sum(hours_sale[13:17]) AS afternoon_sales,

    list_sum(hours_sale[7:17]) AS sales_before_17,

    list_sum(hours_sale[15:17]) AS recent_sales,

    list_sum(hours_stock_status[7:17])
        AS stockout_before_17,

    list_sum(hours_stock_status[15:17])
        AS recent_stockout,

    CASE
        WHEN list_sum(hours_stock_status[18:22]) = 0
        THEN list_sum(hours_sale[18:22])
        ELSE NULL
    END AS target

FROM retail
""")

section("02 | HISTORICAL FEATURES")

con.execute("""
CREATE TEMP TABLE features AS
SELECT
    *,

    AVG(target) OVER w7 AS evening_mean_7,

    AVG(target) OVER w14 AS evening_mean_14,

    STDDEV_SAMP(target) OVER w14
        AS evening_std_14,

    COUNT(target) OVER w14
        AS valid_history_14,

    AVG(sales_before_17) OVER w14
        AS daytime_mean_14,

    AVG(stockout_before_17) OVER w14
        AS stockout_mean_14,

    MAX(target) OVER (
        PARTITION BY city_id, store_id, product_id
        ORDER BY day
        RANGE BETWEEN INTERVAL 1 DAY PRECEDING
        AND INTERVAL 1 DAY PRECEDING
    ) AS lag_1,

    MAX(target) OVER (
        PARTITION BY city_id, store_id, product_id
        ORDER BY day
        RANGE BETWEEN INTERVAL 7 DAY PRECEDING
        AND INTERVAL 7 DAY PRECEDING
    ) AS lag_7

FROM daily

WINDOW
    w7 AS (
        PARTITION BY city_id, store_id, product_id
        ORDER BY day
        RANGE BETWEEN INTERVAL 7 DAY PRECEDING
        AND INTERVAL 1 DAY PRECEDING
    ),

    w14 AS (
        PARTITION BY city_id, store_id, product_id
        ORDER BY day
        RANGE BETWEEN INTERVAL 14 DAY PRECEDING
        AND INTERVAL 1 DAY PRECEDING
    )
""")

section("03 | CHRONOLOGICAL DATA SPLIT")

train = con.execute("""
SELECT *
FROM features
WHERE day BETWEEN DATE '2024-04-11'
AND DATE '2024-06-11'
AND target IS NOT NULL
ORDER BY day, city_id, store_id, product_id
""").df()

valid = con.execute("""
SELECT *
FROM features
WHERE day BETWEEN DATE '2024-06-12'
AND DATE '2024-06-25'
AND target IS NOT NULL
ORDER BY day, city_id, store_id, product_id
""").df()

con.close()

print("Training records:", len(train))
print("Validation records:", len(valid))
print("Training start:", train["day"].min())
print("Training end:", train["day"].max())
print("Validation start:", valid["day"].min())
print("Validation end:", valid["day"].max())

assert train["day"].max() < valid["day"].min()

section("04 | FEATURE CONFIGURATION")

categorical = [
    "city_id",
    "store_id",
    "product_id",
    "category_id",
    "weekday"
]

features = [
    "city_id",
    "store_id",
    "product_id",
    "category_id",
    "weekday",
    "weekend",
    "holiday_flag",
    "morning_sales",
    "afternoon_sales",
    "sales_before_17",
    "recent_sales",
    "stockout_before_17",
    "recent_stockout",
    "evening_mean_7",
    "evening_mean_14",
    "evening_std_14",
    "valid_history_14",
    "daytime_mean_14",
    "stockout_mean_14",
    "lag_1",
    "lag_7"
]

for column in features:
    if column in categorical:
        train[column] = train[column].fillna(-1).astype("int32")
        valid[column] = valid[column].fillna(-1).astype("int32")
    else:
        train[column] = train[column].astype("float32")
        valid[column] = valid[column].astype("float32")

print("Total features:", len(features))

for number, feature in enumerate(features, 1):
    print(f"{number:02d}. {feature}")

section("05 | TRAINING LIGHTGBM")

model = lgb.LGBMRegressor(
    objective="regression_l1",
    n_estimators=350,
    learning_rate=0.05,
    num_leaves=63,
    min_child_samples=100,
    reg_lambda=1.0,
    colsample_bytree=0.9,
    random_state=42,
    n_jobs=4,
    deterministic=True,
    force_col_wise=True,
    verbosity=-1
)

training_start = time.time()

model.fit(
    train[features],
    train["target"],
    categorical_feature=categorical,
    eval_set=[(valid[features], valid["target"])],
    eval_metric="l1",
    callbacks=[
        lgb.log_evaluation(25),
        lgb.early_stopping(40)
    ]
)

training_seconds = time.time() - training_start

print("Training seconds:", round(training_seconds, 2))
print("Best iteration:", model.best_iteration_)

model.booster_.save_model(
    str(MODEL / "lightgbm_demand.txt")
)

with (MODEL / "features.json").open("w") as file:
    json.dump(features, file, indent=2)

del train
gc.collect()

section("06 | GENERATING FORECASTS")

valid["lightgbm"] = np.maximum(
    model.predict(valid[features]), 0
)

assert np.isfinite(valid["lightgbm"]).all()

keys = [
    "city_id",
    "store_id",
    "product_id",
    "day"
]

baseline = pd.read_parquet(
    "results/E002/baseline_predictions.parquet"
)

baseline["day"] = pd.to_datetime(baseline["day"])
valid["day"] = pd.to_datetime(valid["day"])

common = baseline.merge(
    valid[keys + ["target", "lightgbm"]],
    on=keys,
    how="inner",
    validate="one_to_one"
)

assert len(common) == len(baseline)

assert np.allclose(
    common["target"],
    common["observed_target"]
)

shortage = common[
    (common["recent_stockout"] == 3)
    & (common["sales_before_17"] > 0)
].copy()

print("Full validation:", len(valid))
print("Common comparison:", len(common))
print("Recent shortage:", len(shortage))

section("07 | COMPARATIVE EVALUATION")

def evaluate(df, actual_column, model_column, population):

    actual = df[actual_column].to_numpy(dtype=float)
    pred = df[model_column].to_numpy(dtype=float)

    error = pred - actual
    denominator = np.abs(actual).sum()

    return {
        "population": population,
        "model": model_column,
        "N": len(df),
        "MAE": float(np.abs(error).mean()),
        "RMSE": float(np.sqrt(np.mean(error ** 2))),
        "WAPE_pct": float(
            100 * np.abs(error).sum() / denominator
        ) if denominator > 0 else None,
        "Bias": float(error.mean())
    }

rows = []

for name, frame in [
    ("general", common),
    ("recent_shortage", shortage)
]:
    if len(frame) == 0:
        continue

    for method in [
        "historical_mean",
        "recent_mean",
        "seasonal_naive",
        "lightgbm"
    ]:
        rows.append(
            evaluate(
                frame,
                "observed_target",
                method,
                name
            )
        )

rows.append(
    evaluate(
        valid,
        "target",
        "lightgbm",
        "full_observable_validation"
    )
)

metrics = pd.DataFrame(rows).sort_values(
    ["population", "MAE"]
)

print(metrics.round(6).to_string(index=False))

metrics.to_csv(
    OUT / "model_comparison.csv",
    index=False
)

section("08 | IMPROVEMENT AGAINST BEST BASELINE")

improvements = {}

for population in ["general", "recent_shortage"]:

    subset = metrics[
        metrics["population"] == population
    ]

    if subset.empty:
        continue

    best_baseline = subset[
        subset["model"] != "lightgbm"
    ].sort_values("MAE").iloc[0]

    machine_learning = subset[
        subset["model"] == "lightgbm"
    ].iloc[0]

    improvement = (
        100
        * (best_baseline["MAE"] - machine_learning["MAE"])
        / best_baseline["MAE"]
    )

    improvements[population] = float(improvement)

    print(f"\nPopulation: {population}")
    print(f"Best baseline: {best_baseline['model']}")
    print(f"Baseline MAE: {best_baseline['MAE']:.6f}")
    print(f"LightGBM MAE: {machine_learning['MAE']:.6f}")
    print(f"MAE improvement: {improvement:+.3f}%")

section("09 | FEATURE IMPORTANCE")

importance = pd.DataFrame({
    "feature": features,
    "gain": model.booster_.feature_importance(
        importance_type="gain"
    ),
    "splits": model.booster_.feature_importance(
        importance_type="split"
    )
})

importance = importance.sort_values(
    "gain", ascending=False
)

importance["gain_pct"] = (
    100 * importance["gain"]
    / importance["gain"].sum()
)

print(importance.round(3).to_string(index=False))

importance.to_csv(
    OUT / "feature_importance.csv",
    index=False
)

section("10 | MODEL RELOAD VERIFICATION")

reloaded = lgb.Booster(
    model_file=str(MODEL / "lightgbm_demand.txt")
)

check = np.maximum(
    reloaded.predict(valid[features].head(1000)),
    0
)

reload_pass = bool(
    np.allclose(
        check,
        valid["lightgbm"].head(1000).to_numpy()
    )
)

print("Model reload consistency:", reload_pass)

section("11 | SAVE EXPERIMENT ARTIFACTS")

valid.to_parquet(
    OUT / "validation_predictions.parquet",
    index=False
)

common.to_parquet(
    OUT / "paired_predictions.parquet",
    index=False
)

report = {
    "experiment": "E003",
    "model": "LightGBM",
    "objective": "regression_l1",
    "features": features,
    "best_iteration": int(model.best_iteration_),
    "training_seconds": round(training_seconds, 2),
    "validation_records": len(valid),
    "paired_records": len(common),
    "shortage_records": len(shortage),
    "improvement_pct": improvements,
    "reload_verified": reload_pass,
    "official_eval_used": False,
    "runtime_seconds": round(time.time() - start, 2)
}

with (OUT / "report.json").open("w", encoding="utf-8") as file:
    json.dump(report, file, indent=2)

print("\nModel saved:", MODEL.resolve())
print("Results saved:", OUT.resolve())
print("Runtime:", report["runtime_seconds"], "seconds")

print(
    "\nE003 EXECUTION COMPLETE"
    if reload_pass
    else "\nE003 MODEL RELOAD REVIEW REQUIRED"
)
