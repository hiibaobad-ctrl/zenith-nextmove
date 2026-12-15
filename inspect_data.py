import duckdb
from pathlib import Path

connection = duckdb.connect()

for path in sorted(Path("data/raw").rglob("*.parquet")):

    print("\n" + "=" * 65)
    print("NEXTMOVE DATA INSPECTION:", path.name)
    print("=" * 65)

    dataset = connection.read_parquet(str(path))
    dataset.create_view("retail", replace=True)

    print("\nDATASET SUMMARY")

    print(connection.execute("""
        SELECT
            COUNT(*) AS total_rows,
            COUNT(DISTINCT city_id) AS cities,
            COUNT(DISTINCT store_id) AS stores,
            COUNT(DISTINCT product_id) AS products,
            MIN(dt) AS start_date,
            MAX(dt) AS end_date,
            COUNT(DISTINCT dt) AS days
        FROM retail
    """).df().to_string(index=False))

    print("\nSCHEMA")

    print(connection.execute("""
        DESCRIBE retail
    """).df().to_string(index=False))

    print("\nSAMPLE RECORDS")

    print(connection.execute("""
        SELECT
            city_id,
            store_id,
            product_id,
            dt,
            sale_amount,
            stock_hour6_22_cnt
        FROM retail
        LIMIT 5
    """).df().to_string(index=False))

print("\nINSPECTION COMPLETE")
