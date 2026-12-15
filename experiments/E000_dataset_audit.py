from pathlib import Path
import duckdb
import json
import time
import hashlib

start = time.time()

OUT = Path("results/E000")
OUT.mkdir(parents=True, exist_ok=True)

con = duckdb.connect()
con.execute("SET threads = 4")
con.execute("SET memory_limit = '3GB'")

report = {}

def section(title):
    print("\n" + "=" * 72)
    print(title)
    print("=" * 72, flush=True)

def record(name, query):
    result = con.execute(query).df()
    print(result.to_string(index=False), flush=True)
    result.to_csv(OUT / f"{name}.csv", index=False)
    report[name] = json.loads(result.to_json(orient="records"))
    return result

section("NEXTMOVE | E000 — DATASET QUALIFICATION")

files = {}

for split in ["train", "eval"]:
    matches = list(Path("data/raw").rglob(f"{split}.parquet"))

    if len(matches) != 1:
        raise RuntimeError(f"Expected one {split} file: {matches}")

    path = matches[0]
    files[split] = path

    fingerprint = hashlib.sha256()

    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            fingerprint.update(chunk)

    report[f"{split}_sha256"] = fingerprint.hexdigest()

    print(f"{split}: {path}")
    print(f"SHA256: {fingerprint.hexdigest()}")

    con.read_parquet(str(path)).create_view(split)

section("01 | ESSENTIAL DATA INTEGRITY")

integrity = record("integrity", """
SELECT
    split,
    COUNT(*) AS total_rows,
    COUNT(*) FILTER (
        WHERE city_id IS NULL
        OR store_id IS NULL
        OR product_id IS NULL
        OR TRY_CAST(dt AS DATE) IS NULL
    ) AS invalid_identifiers,
    COUNT(*) FILTER (
        WHERE sale_amount IS NULL
        OR NOT isfinite(sale_amount)
        OR sale_amount < 0
    ) AS invalid_daily_sales,
    COUNT(*) FILTER (
        WHERE hours_sale IS NULL
        OR hours_stock_status IS NULL
        OR stock_hour6_22_cnt IS NULL
    ) AS missing_hourly_data,
    COUNT(*) FILTER (
        WHERE length(hours_sale) <> 24
        OR length(hours_stock_status) <> 24
    ) AS invalid_array_lengths,
    COUNT(*) FILTER (
        WHERE list_count(hours_sale) <> length(hours_sale)
        OR list_count(hours_stock_status) <> length(hours_stock_status)
    ) AS arrays_with_nulls,
    COUNT(*) FILTER (
        WHERE list_min(hours_sale) < 0
        OR NOT isfinite(list_sum(hours_sale))
    ) AS invalid_hourly_sales
FROM (
    SELECT 'train' AS split, * FROM train
    UNION ALL
    SELECT 'eval' AS split, * FROM eval
)
GROUP BY split
ORDER BY split
""")

section("02 | DUPLICATE RECORDS")

duplicates = record("duplicates", """
SELECT
    split,
    COUNT(*) AS duplicate_groups,
    COALESCE(SUM(n - 1), 0) AS extra_rows
FROM (
    SELECT split, city_id, store_id, product_id, dt, COUNT(*) AS n
    FROM (
        SELECT 'train' AS split, city_id, store_id, product_id, dt
        FROM train
        UNION ALL
        SELECT 'eval' AS split, city_id, store_id, product_id, dt
        FROM eval
    )
    GROUP BY split, city_id, store_id, product_id, dt
    HAVING COUNT(*) > 1
)
GROUP BY split
""")

if duplicates.empty:
    print("No duplicate records detected.")

section("03 | TEMPORAL INTEGRITY")

temporal = record("temporal", """
SELECT
    (SELECT MIN(CAST(dt AS DATE))::VARCHAR FROM train) AS train_start,
    (SELECT MAX(CAST(dt AS DATE))::VARCHAR FROM train) AS train_end,
    (SELECT MIN(CAST(dt AS DATE))::VARCHAR FROM eval) AS eval_start,
    (SELECT MAX(CAST(dt AS DATE))::VARCHAR FROM eval) AS eval_end,
    (SELECT MAX(CAST(dt AS DATE)) FROM train)
    <
    (SELECT MIN(CAST(dt AS DATE)) FROM eval)
    AS chronological_separation
""")

section("04 | STOCKOUT STATUS VALIDATION")

status = record("stock_status", """
SELECT
    MIN(list_min(hours_stock_status)) AS minimum_status,
    MAX(list_max(hours_stock_status)) AS maximum_status,
    COUNT(*) FILTER (
        WHERE list_min(hours_stock_status) < 0
        OR list_max(hours_stock_status) > 1
    ) AS non_binary_rows,
    COUNT(*) FILTER (
        WHERE stock_hour6_22_cnt > 0
    ) AS affected_days,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE stock_hour6_22_cnt > 0
        ) / COUNT(*), 3
    ) AS affected_day_pct,
    MIN(stock_hour6_22_cnt) AS min_count,
    MAX(stock_hour6_22_cnt) AS max_count
FROM train
""")

section("05 | IDENTIFY STOCKOUT ENCODING")

encoding = record("encoding", """
WITH windows AS (
    SELECT
        stock_hour6_22_cnt AS actual,
        list_sum(hours_stock_status[7:22]) AS h06_21,
        list_sum(hours_stock_status[7:23]) AS h06_22,
        list_sum(hours_stock_status[6:22]) AS h05_21,
        list_sum(hours_stock_status[8:23]) AS h07_22
    FROM train
    WHERE stock_hour6_22_cnt IS NOT NULL
)
SELECT
    ROUND(100.0 * AVG((actual = h06_21)::INT), 4)
        AS one_is_out_06_21,
    ROUND(100.0 * AVG((actual = 16-h06_21)::INT), 4)
        AS zero_is_out_06_21,
    ROUND(100.0 * AVG((actual = h06_22)::INT), 4)
        AS one_is_out_06_22,
    ROUND(100.0 * AVG((actual = 17-h06_22)::INT), 4)
        AS zero_is_out_06_22,
    ROUND(100.0 * AVG((actual = h05_21)::INT), 4)
        AS one_is_out_05_21,
    ROUND(100.0 * AVG((actual = h07_22)::INT), 4)
        AS one_is_out_07_22
FROM windows
""")

section("06 | DAILY AND HOURLY SALES CONSISTENCY")

sales = record("sales_consistency", """
SELECT
    COUNT(*) AS total_rows,
    COUNT(*) FILTER (
        WHERE ABS(sale_amount - list_sum(hours_sale)) > 0.00001
    ) AS mismatched_rows,
    ROUND(AVG(
        ABS(sale_amount - list_sum(hours_sale))
    ), 6) AS mean_absolute_difference,
    ROUND(MAX(
        ABS(sale_amount - list_sum(hours_sale))
    ), 6) AS maximum_difference
FROM train
""")

section("07 | CROSS-STORE BUSINESS FEASIBILITY")

con.execute("""
CREATE TEMP TABLE opportunities AS
SELECT
    city_id,
    product_id,
    dt,
    COUNT(DISTINCT store_id) AS total_stores,
    COUNT(DISTINCT store_id) FILTER (
        WHERE stock_hour6_22_cnt >= 3
    ) AS shortage_stores,
    COUNT(DISTINCT store_id) FILTER (
        WHERE stock_hour6_22_cnt = 0
        AND sale_amount > 0
    ) AS available_stores
FROM train
GROUP BY city_id, product_id, dt
HAVING
    COUNT(DISTINCT store_id) FILTER (
        WHERE stock_hour6_22_cnt >= 3
    ) > 0
    AND
    COUNT(DISTINCT store_id) FILTER (
        WHERE stock_hour6_22_cnt = 0
        AND sale_amount > 0
    ) > 0
""")

opportunities = record("opportunity_summary", """
SELECT
    COUNT(*) AS candidate_events,
    COUNT(DISTINCT city_id) AS cities,
    COUNT(DISTINCT product_id) AS products,
    COUNT(DISTINCT dt) AS dates,
    SUM(shortage_stores * available_stores)
        AS possible_store_pairings
FROM opportunities
""")

section("08 | TOP CANDIDATE CITIES")

record("candidate_cities", """
SELECT
    city_id,
    COUNT(*) AS candidate_events,
    COUNT(DISTINCT product_id) AS products,
    SUM(shortage_stores * available_stores)
        AS possible_store_pairings
FROM opportunities
GROUP BY city_id
ORDER BY candidate_events DESC
LIMIT 10
""")

section("09 | TOP CANDIDATE PRODUCTS")

record("candidate_products", """
SELECT
    product_id,
    COUNT(*) AS candidate_events,
    COUNT(DISTINCT city_id) AS cities,
    COUNT(DISTINCT dt) AS active_dates
FROM opportunities
GROUP BY product_id
ORDER BY candidate_events DESC
LIMIT 10
""")

section("10 | E000 ACCEPTANCE REVIEW")

checks = {
    "Essential data integrity":
        int(integrity.iloc[:, 2:].sum().sum()) == 0,

    "Unique records":
        duplicates.empty,

    "Chronological separation":
        bool(temporal.iloc[0]["chronological_separation"]),

    "Binary stock status":
        int(status.iloc[0]["non_binary_rows"]) == 0,

    "Encoding agreement at least 99.9 percent":
        float(encoding.iloc[0].max()) >= 99.9,

    "Cross-store candidate events >= 1000":
        int(opportunities.iloc[0]["candidate_events"]) >= 1000,

    "Daily and hourly sales agreement":
        int(sales.iloc[0]["mismatched_rows"]) == 0
}

for name, passed in checks.items():
    print(f"{'PASS' if passed else 'REVIEW':8} | {name}")

report["checks"] = checks
report["runtime_seconds"] = round(time.time() - start, 2)

report["status"] = (
    "QUALIFIED"
    if all(checks.values())
    else "REVIEW_REQUIRED"
)

with (OUT / "audit.json").open("w", encoding="utf-8") as file:
    json.dump(report, file, indent=2)

print("\nFINAL STATUS:", report["status"])
print("Runtime:", report["runtime_seconds"], "seconds")
print("Saved results:", OUT.resolve())
print("\nE000 EXECUTION COMPLETE")
