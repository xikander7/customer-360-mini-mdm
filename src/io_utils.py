import os
import pandas as pd
from sqlalchemy import create_engine
from dotenv import load_dotenv

load_dotenv()

def pg_engine():
    host = os.getenv("PGHOST", "localhost")
    port = os.getenv("PGPORT", "5432")
    user = os.getenv("PGUSER", "mdm_user")
    pwd  = os.getenv("PGPASSWORD", "mdm_pass")
    db   = os.getenv("PGDATABASE", "mdm")
    url = f"postgresql+psycopg2://{user}:{pwd}@{host}:{port}/{db}"
    return create_engine(url, pool_pre_ping=True)

def load_csv(path: str) -> pd.DataFrame:
    return pd.read_csv(path)

def write_df(df: pd.DataFrame, table: str, schema: str, if_exists="append"):
    eng = pg_engine()
    df.to_sql(table, eng, schema=schema, if_exists=if_exists, index=False)
