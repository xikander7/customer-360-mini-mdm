from dotenv import load_dotenv
from sqlalchemy import create_engine, text
import os, glob

load_dotenv()
host = os.getenv("PGHOST","localhost")
port = os.getenv("PGPORT","5432")
user = os.getenv("PGUSER","mdm_user")
pwd  = os.getenv("PGPASSWORD","mdm_pass")
db   = os.getenv("PGDATABASE","mdm")
eng = create_engine(f"postgresql+psycopg2://{user}:{pwd}@{host}:{port}/{db}", pool_pre_ping=True)

def run_sql_folder(path):
    with eng.begin() as con:
        for f in sorted(glob.glob(path + "/*.sql")):
            sql = open(f, "r", encoding="utf-8").read()
            con.execute(text(sql))
            print("Applied:", f)

if __name__ == "__main__":
    run_sql_folder("db/init")
    print("✅ Schema initialized.")
