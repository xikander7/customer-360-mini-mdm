import json
import pandas as pd
import pandera as pa
from sqlalchemy import text
from src.io_utils import pg_engine

schema = pa.DataFrameSchema({
    "golden_customer_id": pa.Column(pa.Int, nullable=False),
    "version": pa.Column(pa.Int, nullable=False),
    "valid_from": pa.Column(pa.DateTime, nullable=False),
    "valid_to": pa.Column(pa.DateTime, nullable=True),
    "is_current": pa.Column(pa.Bool, nullable=False),
    "email": pa.Column(pa.String, nullable=True, checks=pa.Check.str_matches(r"^[^@\s]+@[^@\s]+\.[^@\s]+$"), required=False),
    "trust_score": pa.Column(pa.Float, nullable=True, checks=pa.Check.in_range(0.0, 1.0), required=False),
})

if __name__ == "__main__":
    eng = pg_engine()
    df = pd.read_sql("""
        SELECT golden_customer_id, version, valid_from, valid_to, is_current, email, trust_score
        FROM mdm.golden_customers
    """, eng)
    try:
        schema.validate(df, lazy=True)
        status = "PASS"
        details = {"rows_checked": len(df)}
    except pa.errors.SchemaErrors as err:
        status = "FAIL"
        details = {"failure_cases": err.failure_cases.to_dict(orient="records")}

    with eng.begin() as con:
        con.execute(text("""
            INSERT INTO dq.golden_checks(check_time, check_name, status, details)
            VALUES (NOW(), :name, :status, :details)
        """), {"name": "golden_table_basic_checks", "status": status, "details": json.dumps(details)})
    print(f"✅ DQ {status}", details)
