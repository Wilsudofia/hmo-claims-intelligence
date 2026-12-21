import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler

from features import member_year_table

FEATURES = ["age", "log_cost", "n_visits", "acute_visits", "pregnant", "n_chronic", "n_active_meds"]


def segment_inputs(year):
    df = member_year_table([year])
    df["log_cost"] = np.log1p(df.cost)
    df["acute_visits"] = df.n_emergency + df.n_inpatient + df.n_urgentcare
    df["pregnant"] = (df.n_prenatal > 0).astype(int)
    return df


def name_segments(df, label_col="cluster"):
    prof = df.groupby(label_col).agg(age=("age", "median"), visits=("n_visits", "mean"),
                                     acute=("acute_visits", "mean"), pregnant=("pregnant", "mean"))
    names = {}
    names[prof.pregnant.idxmax()] = "Maternity"
    names[prof.visits.idxmin()] = "Non-users"
    names[prof.drop(index=list(names)).acute.idxmax()] = "Complex chronic"
    rest = prof.drop(index=list(names))
    names[rest.age.idxmin()] = "Young & healthy"
    for c in rest.index.difference(list(names)):
        names[c] = "Cardiometabolic risk"
    return df[label_col].map(names)


def build_segments(year=2019, k=5, seed=42):
    df = segment_inputs(year)
    scaler = StandardScaler().fit(df[FEATURES])
    km = KMeans(n_clusters=k, n_init=20, random_state=seed).fit(scaler.transform(df[FEATURES]))
    df["cluster"] = km.labels_
    df["segment"] = name_segments(df)
    return df, scaler, km
