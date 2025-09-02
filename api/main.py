from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel
from typing import Optional, List, Any, Dict
import os
from dotenv import load_dotenv
from sqlalchemy import create_engine, text

load_dotenv()

PGHOST = os.getenv("PGHOST", "localhost")
PGPORT = os.getenv("PGPORT", "5432")
PGUSER = os.getenv("PGUSER", "mdm_user")
PGPASSWORD = os.getenv("PGPASSWORD", "mdm_pass")
PGDATABASE = os.getenv("PGDATABASE", "mdm")

engine = create_engine(f"postgresql+psycopg2://{PGUSER}:{PGPASSWORD}@{PGHOST}:{PGPORT}/{PGDATABASE}", pool_pre_ping=True)

app = FastAPI(title="Customer 360 Mini API")

class GoldenRecord(BaseModel):
    golden_customer_id: int
    version: int
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    address1: Optional[str] = None
    address2: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    postal_code: Optional[str] = None
    country_code: Optional[str] = None
    trust_score: Optional[float] = None
    source_record_ids: Optional[Dict[str, Any]] = None
    is_current: bool
    valid_from: Optional[str] = None
    valid_to: Optional[str] = None
    change_reason: Optional[str] = None

@app.get("/status")
def status():
    with engine.connect() as con:
        r = con.execute(text("SELECT NOW()")).fetchone()
    return {"status": "ok", "db_time": str(r[0])}

@app.get("/golden/{golden_id}", response_model=List[GoldenRecord])
def get_golden(golden_id: int, current_only: bool = True):
    q = text("""
        SELECT golden_customer_id, version, first_name, last_name, email, phone,
               address1, address2, city, state, postal_code, country_code,
               trust_score, source_record_ids, is_current, valid_from, valid_to, change_reason
        FROM mdm.golden_customers
        WHERE golden_customer_id = :gid
          AND (:co::boolean IS FALSE OR is_current = TRUE)
        ORDER BY version DESC
    """)
    with engine.connect() as con:
        rows = con.execute(q, {"gid": golden_id, "co": current_only}).mappings().all()
    if not rows:
        raise HTTPException(status_code=404, detail="Golden not found")
    return [dict(r) for r in rows]

@app.get("/search", response_model=List[GoldenRecord])
def search(email: Optional[str] = None, phone: Optional[str] = None, name: Optional[str] = Query(None, description="partial first/last")):
    filters = []
    params = {}
    if email:
        filters.append("email ILIKE :email")
        params["email"] = f"%{email}%"
    if phone:
        filters.append("phone ILIKE :phone")
        params["phone"] = f"%{phone}%"
    if name:
        filters.append("(first_name ILIKE :name OR last_name ILIKE :name)")
        params["name"] = f"%{name}%"

    where = " AND ".join(filters) if filters else "TRUE"
    q = text(f"""
        SELECT golden_customer_id, version, first_name, last_name, email, phone,
               address1, address2, city, state, postal_code, country_code,
               trust_score, source_record_ids, is_current, valid_from, valid_to, change_reason
        FROM mdm.golden_customers
        WHERE is_current = TRUE AND {where}
        ORDER BY trust_score DESC NULLS LAST, golden_customer_id ASC
        LIMIT 50
    """)
    with engine.connect() as con:
        rows = con.execute(q, params).mappings().all()
    return [dict(r) for r in rows]
