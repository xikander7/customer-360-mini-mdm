import pandas as pd
from src.scd2 import upsert_scd2

if __name__ == "__main__":
    df = pd.read_parquet("data/goldens.parquet")
    upsert_scd2(df)
    print("✅ Published SCD2 golden records to mdm.golden_customers")
