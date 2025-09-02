import json
import math
import yaml
import pandas as pd
from datetime import datetime, timezone
from sqlalchemy import text
from src.io_utils import pg_engine

def load_policy(path="mdm/configs/survivorship_policy.yaml"):
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)

def _freshness_weight(updated_at: pd.Timestamp, half_life_days: int) -> float:
    if pd.isna(updated_at):
        return 0.0
    now = pd.Timestamp.now(tz=timezone.utc)
    if updated_at.tzinfo is None:
        updated_at = updated_at.tz_localize(timezone.utc)
    days = (now - updated_at).days
    # exponential decay by half-life
    return 0.5 ** (days / max(half_life_days, 1))

def compute_trust(row, policy):
    weights = policy.get("trust_weights", {})
    half_life = int(weights.get("freshness_days_half_life", 30))
    completeness = 0.0
    verification = 0.0
    system_priority = 0.0

    # completeness: ratio of non-null among key attrs
    attrs = ["first_name","last_name","email","phone","address1","city","state","postal_code","country_code"]
    available = sum(1 for a in attrs if pd.notna(row.get(a)) and str(row.get(a)).strip() != "")
    completeness = available / len(attrs)

    # verification: basic signal
    ver_flags = 0
    if row.get("is_email_verified"):
        ver_flags += 1
    if row.get("is_phone_verified"):
        ver_flags += 1
    verification = ver_flags / 2.0

    # system priority: A preferred over B
    priority = policy.get("system_priority", [])
    if row.get("source_system") in priority:
        # higher priority → closer to 1
        rank = priority.index(row.get("source_system"))
        system_priority = 1.0 - (rank / max(len(priority)-1, 1))
    else:
        system_priority = 0.0

    # freshness
    freshness = _freshness_weight(pd.to_datetime(row.get("updated_at", None), errors="coerce"), half_life)

    # weighted sum
    return (weights.get("completeness", 0.4) * completeness +
            weights.get("verification", 0.3) * verification +
            weights.get("system_priority", 0.3) * system_priority) * (0.5 + 0.5 * freshness)

def apply_survivorship():
    policy = load_policy()
    eng = pg_engine()
    # join staging with clusters
    q = text("""
        SELECT c.source_system, c.source_record_id, rc.cluster_id,
               c.first_name, c.last_name, c.email, c.phone,
               c.address1, c.address2, c.city, c.state, c.postal_code, c.country_code,
               c.updated_at, c.is_email_verified, c.is_phone_verified
        FROM (
          SELECT * FROM staging.customers_a
          UNION ALL
          SELECT * FROM staging.customers_b
        ) c
        JOIN mdm.record_clusters rc
          ON rc.source_system = c.source_system
         AND rc.source_record_id = c.source_record_id
        ORDER BY rc.cluster_id
    """)
    df = pd.read_sql(q, eng)
    if df.empty:
        return pd.DataFrame()

    # Compute trust per row
    df["trust_component"] = df.apply(lambda r: compute_trust(r, policy), axis=1)

    # Choose winner per cluster per attribute
    winners = []
    for cid, g in df.groupby("cluster_id"):
        # For each attribute pick best row based on policy
        attrs = ["first_name","last_name","email","phone","address1","address2","city","state","postal_code","country_code"]
        pick = {}
        for a in attrs:
            # prefer non-null
            g2 = g[g[a].notna() & (g[a].astype(str).str.strip() != "")].copy()
            if a in ["email","phone"]:
                # prefer verified, then higher trust_component
                g2 = g2.sort_values(by=[f"is_{a}_verified","trust_component","updated_at"], ascending=[False, False, False])
            else:
                # choose latest then trust
                g2 = g2.sort_values(by=["updated_at","trust_component"], ascending=[False, False])
            if len(g2)==0:
                # fallback to any (system priority order handled by trust_component already)
                g2 = g.sort_values(by=["trust_component","updated_at"], ascending=[False, False])
            pick[a] = g2.iloc[0][a]

        # representative for metadata
        best = g.sort_values(by=["trust_component","updated_at"], ascending=[False, False]).iloc[0]
        trust_score = float(best["trust_component"])
        src_ids = [{"system": r["source_system"], "id": r["source_record_id"]} for _, r in g.iterrows()]

        winners.append({
            "cluster_id": int(cid),
            "first_name": pick["first_name"],
            "last_name": pick["last_name"],
            "email": pick["email"],
            "phone": pick["phone"],
            "address1": pick["address1"],
            "address2": pick["address2"],
            "city": pick["city"],
            "state": pick["state"],
            "postal_code": pick["postal_code"],
            "country_code": pick["country_code"],
            "trust_score": trust_score,
            "source_record_ids": json.dumps(src_ids),
            "change_reason": "survivorship_update:freshness_trust_policy"
        })

    goldens = pd.DataFrame(winners)
    return goldens
