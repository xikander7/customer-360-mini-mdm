import pandas as pd
from src.io_utils import pg_engine
from sqlalchemy import text

def load_to_staging():
    a = pd.read_csv("data/raw/customers_system_a.csv")
    b = pd.read_csv("data/raw/customers_system_b.csv")

    # ensure updated_at as timestamp
    for df in [a,b]:
        df["updated_at"] = pd.to_datetime(df["updated_at"], errors="coerce", utc=True)

    eng = pg_engine()
    with eng.begin() as con:
        con.execute(text("TRUNCATE staging.customers_a"))
        con.execute(text("TRUNCATE staging.customers_b"))
    a.to_sql("customers_a", eng, schema="staging", if_exists="append", index=False)
    b.to_sql("customers_b", eng, schema="staging", if_exists="append", index=False)
    print("✅ Loaded staging.customers_a and staging.customers_b")

if __name__ == "__main__":
    load_to_staging()
