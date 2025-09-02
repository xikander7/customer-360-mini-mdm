from datetime import datetime
import pandas as pd
from sqlalchemy import text
from src.io_utils import pg_engine

def _golden_id_for_cluster(con, cluster_id: int) -> int:
    # If mapping already exists, reuse; else create a new golden id
    row = con.execute(text("""
        SELECT golden_customer_id FROM mdm.source_to_golden
        WHERE source_system = 'cluster' AND source_record_id = :cid
    """), {"cid": str(cluster_id)}).fetchone()
    if row:
        return int(row[0])
    # allocate
    gid = con.execute(text("SELECT COALESCE(MAX(golden_customer_id),0)+1 FROM mdm.golden_customers")).scalar() or 1
    con.execute(text("""
        INSERT INTO mdm.source_to_golden (source_system, source_record_id, golden_customer_id)
        VALUES ('cluster', :cid, :gid)
    """), {"cid": str(cluster_id), "gid": gid})
    return gid

def upsert_scd2(goldens: pd.DataFrame):
    eng = pg_engine()
    now = datetime.utcnow()
    with eng.begin() as con:
        for _, r in goldens.iterrows():
            gid = _golden_id_for_cluster(con, int(r["cluster_id"]))
            # find current version
            current = con.execute(text("""
                SELECT * FROM mdm.golden_customers
                WHERE golden_customer_id = :gid AND is_current = true
                ORDER BY version DESC LIMIT 1
            """), {"gid": gid}).mappings().first()

            attrs = {k: r[k] for k in ["first_name","last_name","email","phone","address1","address2","city","state","postal_code","country_code"]}
            changed = True
            if current:
                same = all((str(current[k] or "") == str(attrs[k] or "")) for k in attrs.keys())
                changed = not same

            if not current:
                # first insert
                con.execute(text("""
                    INSERT INTO mdm.golden_customers
                    (golden_customer_id, version, valid_from, valid_to, is_current,
                     first_name,last_name,email,phone,address1,address2,city,state,postal_code,country_code,
                     trust_score, source_record_ids, change_reason)
                    VALUES (:gid, 1, :now, NULL, true,
                            :first_name,:last_name,:email,:phone,:address1,:address2,:city,:state,:postal_code,:country_code,
                            :trust_score, :source_record_ids, :reason)
                """), {"gid": gid, "now": now, **attrs,
                         "trust_score": float(r.get("trust_score", 0.0)),
                         "source_record_ids": r.get("source_record_ids"),
                         "reason": r.get("change_reason", "initial_load")})
            elif changed:
                # close previous
                con.execute(text("""
                    UPDATE mdm.golden_customers
                       SET valid_to = :now, is_current = false
                     WHERE golden_customer_id = :gid AND is_current = true
                """), {"gid": gid, "now": now})
                # new version number
                ver = (current["version"] or 1) + 1
                con.execute(text("""
                    INSERT INTO mdm.golden_customers
                    (golden_customer_id, version, valid_from, valid_to, is_current,
                     first_name,last_name,email,phone,address1,address2,city,state,postal_code,country_code,
                     trust_score, source_record_ids, change_reason)
                    VALUES (:gid, :ver, :now, NULL, true,
                            :first_name,:last_name,:email,:phone,:address1,:address2,:city,:state,:postal_code,:country_code,
                            :trust_score, :source_record_ids, :reason)
                """), {"gid": gid, "ver": ver, "now": now, **attrs,
                         "trust_score": float(r.get("trust_score", 0.0)),
                         "source_record_ids": r.get("source_record_ids"),
                         "reason": r.get("change_reason", "survivorship_update")})
            else:
                # only metadata updates (e.g. trust) → patch current
                con.execute(text("""
                    UPDATE mdm.golden_customers
                       SET trust_score = :trust_score,
                           source_record_ids = :source_record_ids,
                           change_reason = :reason
                     WHERE golden_customer_id = :gid AND is_current = true
                """), {"gid": gid,
                         "trust_score": float(r.get("trust_score", 0.0)),
                         "source_record_ids": r.get("source_record_ids"),
                         "reason": r.get("change_reason", "metadata_update")})
