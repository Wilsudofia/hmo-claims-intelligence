import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

DB = Path(__file__).resolve().parent.parent / "data" / "db" / "hmo.db"
FEATURES = ["log_cost", "log_peer_ratio", "log_hours", "n_procedures", "n_meds"]


def claim_table(db=DB):
    con = sqlite3.connect(db)
    df = pd.read_sql("""
        WITH pr AS (SELECT encounter, COUNT(*) AS n FROM procedures GROUP BY encounter),
             md AS (SELECT encounter, COUNT(*) AS n FROM medications GROUP BY encounter)
        SELECT e.id, e.patient, e.organization, e.start, e.stop,
               e.encounterclass, e.description, e.total_claim_cost AS cost,
               COALESCE(pr.n, 0) AS n_procedures, COALESCE(md.n, 0) AS n_meds
        FROM encounters e
        LEFT JOIN pr ON pr.encounter = e.id
        LEFT JOIN md ON md.encounter = e.id
    """, con)
    con.close()

    hours = (pd.to_datetime(df.stop) - pd.to_datetime(df.start)).dt.total_seconds() / 3600
    df["log_hours"] = np.log1p(hours)
    df["log_cost"] = np.log1p(df.cost)
    df["log_peer_ratio"] = df.log_cost - df.groupby("description").log_cost.transform("median")
    return df


def score_claims(claims, contamination=0.01, seed=42):
    model = IsolationForest(n_estimators=300, contamination=contamination, random_state=seed)
    model.fit(claims[FEATURES])
    out = claims.copy()
    out["anomaly_score"] = -model.score_samples(claims[FEATURES])
    out["iforest_flag"] = model.predict(claims[FEATURES]) == -1
    return out


def provider_outliers(claims, min_claims=30, z_cut=3.0):
    prov = (claims.groupby("organization")
            .agg(claims=("id", "size"),
                 mean_peer_ratio=("log_peer_ratio", "mean"),
                 total_cost=("cost", "sum"))
            .query("claims >= @min_claims"))
    mu, sd = prov.mean_peer_ratio.mean(), prov.mean_peer_ratio.std()
    prov["z"] = (prov.mean_peer_ratio - mu) / sd
    prov["outlier"] = prov.z > z_cut
    return prov.sort_values("z", ascending=False)
