import numpy as np
import pandas as pd

from anomaly import claim_table, provider_outliers, score_claims
from rules import run_rules

COLUMNS = ["signal", "record_type", "record_id", "patient", "amount", "detail"]


def build_review_queue(since="2019-01-01"):
    rules = run_rules(since=since).rename(columns={"rule": "signal"})[COLUMNS]
    rules["record_id"] = rules.record_id.astype(str)

    claims = claim_table()
    claims = claims[claims.start >= since]

    scored = score_claims(claims)
    flagged = scored[scored.iforest_flag]
    model_rows = flagged.assign(
        signal="iforest_outlier", record_type="encounter", record_id=flagged.id, amount=flagged.cost,
        detail=flagged.description + ": " + np.exp(flagged.log_peer_ratio).round(0).astype(int).astype(str)
               + "x typical for this visit type",
    )[COLUMNS]

    prov = provider_outliers(claims)
    labels = {org: f"Provider {chr(65 + i)}" for i, org in enumerate(prov[prov.outlier].index)}
    prov_claims = claims[claims.organization.isin(labels)]
    prov_rows = prov_claims.assign(
        signal="provider_outlier", record_type="encounter", record_id=prov_claims.id, amount=prov_claims.cost,
        detail=prov_claims.organization.map(labels) + ": " + prov_claims.description,
    )[COLUMNS]

    signals = pd.concat([rules, model_rows, prov_rows], ignore_index=True)
    return (signals.groupby(["record_type", "record_id"])
            .agg(patient=("patient", "first"),
                 signals=("signal", lambda s: ", ".join(sorted(set(s)))),
                 n_signals=("signal", "nunique"),
                 amount=("amount", "max"),
                 detail=("detail", "first"))
            .reset_index()
            .sort_values(["n_signals", "amount"], ascending=False))
