import os
import json
import pandas as pd
from typing import Tuple
from dotenv import load_dotenv
from sqlalchemy import text
from src.io_utils import pg_engine

load_dotenv()

# Simple fallback fuzzy matching using email/phone + name similarity.
# If Splink is installed, we can use it by toggling USE_SPLINK env or auto-detect.
def _try_import_splink():
    try:
        import splink  # noqa: F401
        import duckdb  # noqa: F401
        return True
    except Exception:
        return False

USE_SPLINK = os.getenv("USE_SPLINK", "auto")
SPLINK_AVAILABLE = _try_import_splink()
RUN_SPLINK = (USE_SPLINK == "true") or (USE_SPLINK == "auto" and SPLINK_AVAILABLE)

def load_staging() -> pd.DataFrame:
    eng = pg_engine()
    a = pd.read_sql("SELECT * FROM staging.customers_a", eng)
    b = pd.read_sql("SELECT * FROM staging.customers_b", eng)
    return a, b

def normalize(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    for c in ["first_name","last_name","email","phone","address1","address2","city","state","postal_code","country_code"]:
        if c in out.columns and out[c].dtype == object:
            out[c] = out[c].astype(str).str.strip()
    # Harmonize phone (drop non-digits)
    if "phone" in out.columns:
        out["phone_norm"] = out["phone"].str.replace(r"\D+","", regex=True)
    else:
        out["phone_norm"] = None
    return out

def run_matching() -> pd.DataFrame:
    a, b = load_staging()
    a["source_system"] = "A"
    b["source_system"] = "B"
    a = normalize(a); b = normalize(b)
    full = pd.concat([a, b], ignore_index=True, sort=False).reset_index(drop=True)

    if RUN_SPLINK:
        # Minimal Splink pipeline (DuckDB in-memory)
        from splink.duckdb.linker import DuckDBLinker
        from splink.duckdb.comparison_library import exact_match, jaro_winkler_at_thresholds, levenshtein_at_thresholds

        settings = {
            "link_type": "dedupe_only",
            "blocking_rules_to_generate_predictions": [
                "l.email = r.email",
                "l.phone_norm = r.phone_norm",
                "substr(l.last_name,1,1) = substr(r.last_name,1,1)"
            ],
            "comparisons": [
                exact_match("email"),
                exact_match("phone_norm"),
                jaro_winkler_at_thresholds("first_name", [0.9, 0.8, 0.7]),
                jaro_winkler_at_thresholds("last_name", [0.9, 0.8, 0.7]),
                levenshtein_at_thresholds("address1", [0,1,2]),
            ],
        }
        linker = DuckDBLinker(full, settings, set_up_basic_logging=False)
        df_pred = linker.predict().as_pandas_dataframe()
        # cluster id comes from splink's cluster method
        df_clusters = linker.cluster_pairwise_predictions_at_threshold(df_pred, threshold=0.85).as_pandas_dataframe()
        # conform to output: source_system, source_record_id, cluster_id, match_probability
        out_rows = []
        for _, r in df_clusters.iterrows():
            # r['cluster_id'], r['unique_id']
            rec = full.loc[full["source_record_id"] == r["unique_id"]].iloc[0]
            out_rows.append({
                "source_system": rec["source_system"],
                "source_record_id": rec["source_record_id"],
                "cluster_id": int(r["cluster_id"]),
                "match_probability": float(r.get("max_prob", 0.9))
            })
        clusters_df = pd.DataFrame(out_rows)

    else:
        # Fallback heuristic:
        from rapidfuzz import fuzz, process
        full["cluster_id"] = None
        cluster_counter = 1

        # First pass: exact email or phone matches
        by_email = full.groupby("email", dropna=False).groups
        for k, idxs in by_email.items():
            if k and k != "nan" and len(idxs) > 1:
                for i in idxs:
                    full.at[i, "cluster_id"] = cluster_counter
                cluster_counter += 1

        by_phone = full.groupby("phone_norm", dropna=False).groups
        for k, idxs in by_phone.items():
            if k and k != "nan" and len(idxs) > 1:
                # merge into existing cluster if any
                existing = [full.at[i, "cluster_id"] for i in idxs if full.at[i, "cluster_id"] is not None]
                cid = existing[0] if existing else cluster_counter
                for i in idxs:
                    full.at[i, "cluster_id"] = cid
                if not existing:
                    cluster_counter += 1

        # Second pass: same city+state and fuzzy name
        for i, ri in full.iterrows():
            if ri["cluster_id"] is not None: 
                continue
            for j, rj in full.iterrows():
                if j <= i: 
                    continue
                if rj["cluster_id"] is not None:
                    continue
                if (ri.get("city")==rj.get("city")) and (ri.get("state")==rj.get("state")):
                    name_i = f"{ri.get('first_name','')} {ri.get('last_name','')}"
                    name_j = f"{rj.get('first_name','')} {rj.get('last_name','')}"
                    if fuzz.token_set_ratio(name_i, name_j) >= 90:
                        full.at[i, "cluster_id"] = cluster_counter
                        full.at[j, "cluster_id"] = cluster_counter
                        cluster_counter += 1

        # Singletons become their own clusters
        for i, ri in full.iterrows():
            if ri["cluster_id"] is None:
                full.at[i, "cluster_id"] = cluster_counter
                cluster_counter += 1

        clusters_df = full[["source_system","source_record_id","cluster_id"]].copy()
        clusters_df["match_probability"] = 0.85  # heuristic default

    # Write to mdm.record_clusters
    eng = pg_engine()
    with eng.begin() as con:
        con.execute(text("TRUNCATE mdm.record_clusters"))
        clusters_df.to_sql("record_clusters", con, schema="mdm", if_exists="append", index=False)

    return clusters_df
