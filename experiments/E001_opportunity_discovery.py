from pathlib import Path
import duckdb
import json
import time

start = time.time()

OUT = Path("results/E001")
OUT.mkdir(parents=True, exist_ok=True)

con = duckdb.connect()
con.execute("SET threads = 4")
con.execute("SET memory_limit = '3GB'")

path = Path("data/raw/data/train.parquet")

con.read_parquet(str(path)).create_view("retail")

def section(title):
    print("\n" + "=" * 72)
    print(title)
    print("=" * 72, flush=True)

def show(query):
    result = con.execute(query).df()
    print(result.to_string(index=False), flush=True)
    return result

section("NEXTMOVE | E001 — DECISION OPPORTUNITY DISCOVERY")

section("01 | BUILDING DECISION-TIME FEATURES")

con.execute("""
CREATE TEMP TABLE features AS
SELECT
    city_id,
    store_id,
    product_id,
    CAST(dt AS DATE) AS decision_date,

    list_sum(hours_sale[7:17]) AS sales_before_17,

    list_sum(hours_stock_status[7:17])
        AS stockout_hours_before_17,

    list_sum(hours_stock_status[15:17])
        AS recent_stockout_hours,

    hours_stock_status[17]
        AS status_at_16,

    list_sum(hours_sale[15:17])
        AS recent_sales

FROM retail
""")

show("""
SELECT
    COUNT(*) AS records,
    COUNT(DISTINCT store_id) AS stores,
    COUNT(DISTINCT product_id) AS products
FROM features
""")

section("02 | HISTORICAL DEMAND EVIDENCE")

con.execute("""
CREATE TEMP TABLE history AS
SELECT
    *,
    AVG(sales_before_17)
        FILTER (WHERE stockout_hours_before_17 = 0)
        OVER (
            PARTITION BY city_id, store_id, product_id
            ORDER BY decision_date
            RANGE BETWEEN INTERVAL 14 DAY PRECEDING
            AND INTERVAL 1 DAY PRECEDING
        ) AS historical_sales,

    COUNT(*)
        FILTER (WHERE stockout_hours_before_17 = 0)
        OVER (
            PARTITION BY city_id, store_id, product_id
            ORDER BY decision_date
            RANGE BETWEEN INTERVAL 14 DAY PRECEDING
            AND INTERVAL 1 DAY PRECEDING
        ) AS historical_days

FROM features
""")

section("03 | IDENTIFYING SHORTAGE STORES")

con.execute("""
CREATE TEMP TABLE shortage AS
SELECT *
FROM history
WHERE recent_stockout_hours = 3
AND status_at_16 = 1
AND historical_days >= 5
AND historical_sales > 0
AND sales_before_17 > 0
""")

show("""
SELECT
    COUNT(*) AS shortage_records,
    COUNT(DISTINCT city_id) AS cities,
    COUNT(DISTINCT store_id) AS stores,
    COUNT(DISTINCT product_id) AS products
FROM shortage
""")

section("04 | IDENTIFYING POSSIBLE SUPPLYING STORES")

con.execute("""
CREATE TEMP TABLE available AS
SELECT *
FROM history
WHERE stockout_hours_before_17 = 0
AND status_at_16 = 0
AND historical_days >= 5
AND historical_sales > 0
AND sales_before_17 > 0
""")

show("""
SELECT
    COUNT(*) AS available_records,
    COUNT(DISTINCT city_id) AS cities,
    COUNT(DISTINCT store_id) AS stores
FROM available
""")

section("05 | DISCOVERING CROSS-STORE OPPORTUNITIES")

con.execute("""
CREATE TEMP TABLE supply_candidates AS
SELECT
    *,
    ROW_NUMBER() OVER (
        PARTITION BY city_id, product_id, decision_date
        ORDER BY
            sales_before_17 / historical_sales ASC,
            historical_days DESC,
            store_id
    ) AS candidate_rank
FROM available
""")

con.execute("""
CREATE TEMP TABLE opportunities AS
SELECT
    s.city_id,
    s.product_id,
    s.decision_date,
    s.store_id AS receiving_store,
    a.store_id AS candidate_source_store,

    s.sales_before_17 AS receiving_sales,
    a.sales_before_17 AS source_sales,

    s.stockout_hours_before_17 AS receiving_stockout_hours,

    ROUND(s.historical_sales, 4) AS receiving_history,
    ROUND(a.historical_sales, 4) AS source_history,

    s.historical_days AS receiving_history_days,
    a.historical_days AS source_history_days,

    ROUND(
        a.sales_before_17 / a.historical_sales, 4
    ) AS source_sales_ratio

FROM shortage s

JOIN supply_candidates a
ON s.city_id = a.city_id
AND s.product_id = a.product_id
AND s.decision_date = a.decision_date
AND s.store_id <> a.store_id

WHERE a.candidate_rank = 1
""")

summary = show("""
SELECT
    COUNT(*) AS candidate_events,
    COUNT(DISTINCT city_id) AS cities,
    COUNT(DISTINCT product_id) AS products,
    COUNT(DISTINCT receiving_store) AS receiving_stores,
    COUNT(DISTINCT candidate_source_store) AS source_stores,
    COUNT(DISTINCT decision_date) AS active_dates,

    ROUND(AVG(receiving_stockout_hours), 2)
        AS avg_stockout_hours

FROM opportunities
""")

section("06 | SELECTING TEN DIVERSE DEMONSTRATION CASES")

cases = show("""
WITH ranked AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY city_id
            ORDER BY
                receiving_history_days DESC,
                source_history_days DESC,
                receiving_history DESC,
                decision_date,
                product_id,
                receiving_store
        ) AS city_rank
    FROM opportunities
)
SELECT * EXCLUDE (city_rank)
FROM ranked
ORDER BY
    city_rank,
    receiving_history DESC,
    city_id,
    product_id,
    decision_date,
    receiving_store
LIMIT 10
""")

section("07 | EXPORTING REPRODUCIBLE RESEARCH ARTIFACTS")

con.execute("""
COPY opportunities
TO 'results/E001/opportunities.parquet'
(FORMAT PARQUET, COMPRESSION ZSTD)
""")

cases.to_csv(OUT / "demo_cases.csv", index=False)

summary.to_csv(OUT / "summary.csv", index=False)

demo = []

for i, row in cases.iterrows():

    date = str(row["decision_date"])[:10]

    records = con.execute("""
        SELECT
            store_id,
            hours_sale[7:17],
            hours_stock_status[7:17]
        FROM retail
        WHERE city_id = ?
        AND product_id = ?
        AND dt = ?
        AND store_id IN (?, ?)
        ORDER BY store_id
    """, [
        int(row["city_id"]),
        int(row["product_id"]),
        date,
        int(row["receiving_store"]),
        int(row["candidate_source_store"])
    ]).fetchall()

    item = {
        "case_id": f"NM-{i+1:03d}",
        "dataset": "FreshRetailNet-50K",
        "data_mode": "observed_historical",
        "date": date,
        "decision_time": "17:00",
        "city_id": int(row["city_id"]),
        "product_id": int(row["product_id"]),
        "receiving_store": int(row["receiving_store"]),
        "candidate_source_store": int(row["candidate_source_store"]),
        "sales_unit": "normalized_quantity",
        "inventory_surplus_verified": False,
        "transfer_feasibility_verified": False,
        "hours": list(range(6, 17)),
        "observations": [
            {
                "store_id": int(store),
                "hourly_sales": sales,
                "hourly_stockout": status
            }
            for store, sales, status in records
        ]
    }

    demo.append(item)

with (OUT / "demo_cases.json").open("w", encoding="utf-8") as file:
    json.dump(demo, file, indent=2)

section("08 | ACCEPTANCE REVIEW")

checks = {
    "At least 100 candidate events":
        int(summary.iloc[0]["candidate_events"]) >= 100,

    "At least 3 cities":
        int(summary.iloc[0]["cities"]) >= 3,

    "At least 10 products":
        int(summary.iloc[0]["products"]) >= 10,

    "Ten complete demonstration cases":
        len(demo) == 10
        and all(len(x["observations"]) == 2 for x in demo)
}

for name, passed in checks.items():
    print(f"{'PASS' if passed else 'REVIEW':8} | {name}")

report = {
    "experiment": "E001",
    "decision_time": "17:00",
    "data_source": str(path),
    "history_days": 14,
    "minimum_valid_history": 5,
    "checks": checks,
    "status": "QUALIFIED" if all(checks.values()) else "REVIEW_REQUIRED",
    "runtime_seconds": round(time.time() - start, 2)
}

with (OUT / "report.json").open("w", encoding="utf-8") as file:
    json.dump(report, file, indent=2)

print("\nFINAL STATUS:", report["status"])
print("Runtime:", report["runtime_seconds"], "seconds")
print("Results:", OUT.resolve())
print("\nE001 EXECUTION COMPLETE")
