from pathlib import Path
import duckdb
import pandas as pd
import numpy as np
import lightgbm as lgb
import json
import time

start = time.time()

OUT = Path("results/E005")
OUT.mkdir(parents=True, exist_ok=True)

CONTRACTS = Path("contracts")
CONTRACTS.mkdir(exist_ok=True)

def section(title):
    print("\n" + "=" * 75)
    print(title)
    print("=" * 75, flush=True)

section("NEXTMOVE | E005-A — INTELLIGENCE INTEGRATION")

model = lgb.Booster(
    model_file="models/E003/lightgbm_demand.txt"
)

features = json.loads(
    Path("models/E003/features.json").read_text(
        encoding="utf-8-sig"
    )
)

calibration = json.loads(
    Path("results/E004/calibration_config.json").read_text(
        encoding="utf-8-sig"
    )
)

cases = json.loads(
    Path("results/E001/demo_cases.json").read_text(
        encoding="utf-8-sig"
    )
)

groups = pd.read_csv(
    "results/E004/calibration_groups.csv"
).set_index("group")

print("Loaded cases:", len(cases))
print("Model features:", len(features))
print("Model trees:", model.num_trees())

assert model.feature_name() == features

section("01 | BUILDING DECISION REQUESTS")

requests = []

for case in cases:

    for role, field in [
        ("source", "candidate_source_store"),
        ("receiver", "receiving_store")
    ]:

        requests.append({
            "case_id": case["case_id"],
            "role": role,
            "city_id": case["city_id"],
            "store_id": case[field],
            "product_id": case["product_id"],
            "decision_date": case["date"]
        })

requests = pd.DataFrame(requests)

con = duckdb.connect()

con.execute("SET threads = 4")
con.execute("SET memory_limit = '3GB'")

con.register("requests", requests)

con.read_parquet(
    "data/raw/data/train.parquet"
).create_view("retail")

section("02 | RECONSTRUCTING HISTORICAL FEATURES")

df = con.execute("""
WITH daily AS (
    SELECT
        q.case_id,
        q.role,
        CAST(q.decision_date AS DATE) AS decision_date,

        r.city_id::INTEGER AS city_id,
        r.store_id::INTEGER AS store_id,
        r.product_id::INTEGER AS product_id,
        r.second_category_id::INTEGER AS category_id,

        CAST(r.dt AS DATE) AS day,

        dayofweek(CAST(r.dt AS DATE))::INTEGER
            AS weekday,

        CAST(
            dayofweek(CAST(r.dt AS DATE)) IN (0,6)
            AS INTEGER
        ) AS weekend,

        r.holiday_flag::INTEGER AS holiday_flag,

        list_sum(r.hours_sale[7:12])
            AS morning_sales,

        list_sum(r.hours_sale[13:17])
            AS afternoon_sales,

        list_sum(r.hours_sale[7:17])
            AS sales_before_17,

        list_sum(r.hours_sale[15:17])
            AS recent_sales,

        list_sum(r.hours_stock_status[7:17])
            AS stockout_before_17,

        list_sum(r.hours_stock_status[15:17])
            AS recent_stockout,

        CASE
            WHEN CAST(r.dt AS DATE)
                 < CAST(q.decision_date AS DATE)
            AND list_sum(
                r.hours_stock_status[18:22]
            ) = 0
            THEN list_sum(r.hours_sale[18:22])
            ELSE NULL
        END AS target

    FROM requests q

    JOIN retail r

    ON q.city_id = r.city_id
    AND q.store_id = r.store_id
    AND q.product_id = r.product_id

    WHERE CAST(r.dt AS DATE)
    BETWEEN CAST(q.decision_date AS DATE)
            - INTERVAL 14 DAY
    AND CAST(q.decision_date AS DATE)
),

engineered AS (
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
            PARTITION BY case_id, role
            ORDER BY day
            RANGE BETWEEN INTERVAL 1 DAY PRECEDING
            AND INTERVAL 1 DAY PRECEDING
        ) AS lag_1,

        MAX(target) OVER (
            PARTITION BY case_id, role
            ORDER BY day
            RANGE BETWEEN INTERVAL 7 DAY PRECEDING
            AND INTERVAL 7 DAY PRECEDING
        ) AS lag_7

    FROM daily

    WINDOW
        w7 AS (
            PARTITION BY case_id, role
            ORDER BY day
            RANGE BETWEEN INTERVAL 7 DAY PRECEDING
            AND INTERVAL 1 DAY PRECEDING
        ),

        w14 AS (
            PARTITION BY case_id, role
            ORDER BY day
            RANGE BETWEEN INTERVAL 14 DAY PRECEDING
            AND INTERVAL 1 DAY PRECEDING
        )
)

SELECT *
FROM engineered
WHERE day = decision_date
ORDER BY case_id, role
""").df()

con.close()

print("Decision requests:", len(requests))
print("Feature records:", len(df))

assert len(df) == len(requests)
assert not df.duplicated(["case_id", "role"]).any()

section("03 | APPLYING TRAINED MODEL")

categorical = [
    "city_id",
    "store_id",
    "product_id",
    "category_id",
    "weekday"
]

for column in features:

    if column in categorical:
        df[column] = df[column].fillna(-1).astype("int32")
    else:
        df[column] = df[column].astype("float32")

df["forecast"] = np.maximum(
    model.predict(df[features]), 0
)

assert np.isfinite(df["forecast"]).all()

section("04 | APPLYING ADAPTIVE UNCERTAINTY")

thresholds = calibration["demand_thresholds"]

df["band"] = pd.cut(
    df["forecast"],
    bins=[-np.inf, *thresholds, np.inf],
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

df["quantile"] = df["group"].map(
    calibration["group_quantiles"]
).fillna(
    calibration["global_quantile"]
)

df["calibration_source"] = df["group"].map(
    groups["source"]
).fillna("global_fallback")

df["group_samples"] = df["group"].map(
    groups["calibration_n"]
).fillna(0).astype(int)

df["lower"] = np.maximum(
    0, df["forecast"] - df["quantile"]
)

df["upper"] = df["forecast"] + df["quantile"]

df["interval_width"] = df["upper"] - df["lower"]

df["evidence_limited"] = (
    (df["calibration_source"] == "global_fallback")
    | (df["valid_history_14"] < 5)
)

columns = [
    "case_id",
    "role",
    "store_id",
    "forecast",
    "lower",
    "upper",
    "valid_history_14",
    "group_samples",
    "calibration_source",
    "evidence_limited"
]

print(df[columns].round(5).to_string(index=False))

section("05 | EVIDENCE LIMITATIONS")

print(
    "Total forecasts:",
    len(df)
)

print(
    "Limited evidence forecasts:",
    int(df["evidence_limited"].sum())
)

print(
    "Group-calibrated forecasts:",
    int((df["calibration_source"] == "group").sum())
)

print(
    "Fallback forecasts:",
    int((df["calibration_source"] == "global_fallback").sum())
)

section("06 | EXPORTING INTELLIGENCE FOR FRONTEND")

output = []

for case in cases:

    case_id = case["case_id"]

    selected = df[
        df["case_id"] == case_id
    ]

    item = {
        "case_id": case_id,
        "city_id": case["city_id"],
        "product_id": case["product_id"],
        "date": case["date"],
        "decision_time": "17:00",
        "forecast_horizon": "17:00-21:59",
        "unit": "normalized_sales_quantity",
        "usage": "retrospective_demo",
        "model": "LightGBM_E003",
        "uncertainty_method": "E004_group_adaptive",
        "nominal_coverage": 0.90,
        "independent_test": False,
        "stores": []
    }

    for _, row in selected.iterrows():

        item["stores"].append({
            "role": row["role"],
            "store_id": int(row["store_id"]),
            "forecast": round(float(row["forecast"]), 6),
            "lower": round(float(row["lower"]), 6),
            "upper": round(float(row["upper"]), 6),
            "historical_days": int(row["valid_history_14"]),
            "calibration_source": row["calibration_source"],
            "calibration_group_samples": int(
                row["group_samples"]
            ),
            "evidence_limited": bool(row["evidence_limited"]),
            "stockout_hours": int(row["stockout_before_17"])
        })

    output.append(item)

checks = {
    "Ten demonstration cases": len(output) == 10,

    "Twenty store forecasts": len(df) == 20,

    "Both roles available": all(
        {store["role"] for store in case["stores"]}
        == {"source", "receiver"}
        for case in output
    ),

    "Nonnegative forecasts":
        bool((df["forecast"] >= 0).all()),

    "Valid prediction intervals":
        bool((
            (df["lower"] <= df["forecast"])
            & (df["forecast"] <= df["upper"])
        ).all()),

    "Current evening targets excluded":
        bool(df["target"].isna().all())
}

section("07 | ACCEPTANCE REVIEW")

for name, passed in checks.items():
    print(f"{'PASS' if passed else 'REVIEW':8} | {name}")

if not all(checks.values()):
    raise RuntimeError("E005-A integration checks failed")

for path in [
    OUT / "case_forecasts.json",
    CONTRACTS / "case_forecasts.json"
]:

    with path.open("w", encoding="utf-8") as file:
        json.dump(
            output,
            file,
            indent=2,
            allow_nan=False
        )

df[columns].to_csv(
    OUT / "case_forecasts.csv",
    index=False
)

report = {
    "experiment": "E005-A",
    "cases": len(output),
    "forecasts": len(df),
    "limited_evidence": int(df["evidence_limited"].sum()),
    "checks": checks,
    "runtime_seconds": round(time.time() - start, 2)
}

with (OUT / "integration_report.json").open("w") as file:
    json.dump(report, file, indent=2)

print("\nFrontend contract: contracts/case_forecasts.json")
print("Runtime:", report["runtime_seconds"], "seconds")
print("\nE005-A EXECUTION COMPLETE")
