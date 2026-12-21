import sqlite3
from pathlib import Path

import pandas as pd

DB = Path(__file__).resolve().parent.parent / "data" / "db" / "hmo.db"

CHRONIC = {
    "diabetes":      "(description LIKE '%diabet%' AND description NOT LIKE 'Prediabetes%')",
    "prediabetes":   "description = 'Prediabetes'",
    "hypertension":  "description = 'Hypertension'",
    "heart_disease": "(description LIKE '%heart%' AND description NOT LIKE 'Injury%')",
    "stroke":        "description = 'Stroke'",
    "kidney":        "(description LIKE '%kidney disease%' OR description LIKE '%renal disease%')",
    "cancer":        "(description LIKE '%malignant%' OR description LIKE '%carcinoma%' OR description LIKE '%cancer%' OR description LIKE 'Neoplasm%')",
    "lung":          "(description LIKE '%asthma%' OR description LIKE '%obstructive%' OR description LIKE '%emphysema%')",
    "dementia":      "description LIKE '%alzheimer%'",
    "obesity":       "description LIKE 'Body mass index 30+%' OR description LIKE 'Body mass index 40+%'",
    "opioid_misuse": "description LIKE '%opioid abuse%'",
}

VISIT_TYPES = ["wellness", "ambulatory", "outpatient", "urgentcare", "emergency", "inpatient"]


def build_sql(year):
    end = f"{year}-12-31"
    flags = ",\n        ".join(f"MAX(CASE WHEN {cond} THEN 1 ELSE 0 END) AS {name}"
                               for name, cond in CHRONIC.items())
    visits = ",\n        ".join(f"SUM(encounterclass = '{v}') AS n_{v}" for v in VISIT_TYPES)

    return f"""
    WITH members AS (
        SELECT id AS patient,
               gender,
               ({year} - CAST(substr(birthdate, 1, 4) AS INT)) AS age
        FROM patients
        WHERE birthdate < '{year}-01-01'
          AND (deathdate IS NULL OR deathdate > '{year + 1}-12-31')
    ),
    enc AS (
        SELECT patient, CAST(substr(start, 1, 4) AS INT) AS yr,
               encounterclass, description, total_claim_cost
        FROM encounters
        WHERE substr(start, 1, 4) BETWEEN '{year - 1}' AND '{year + 1}'
    ),
    this_year AS (
        SELECT patient,
        COUNT(*) AS n_visits,
        {visits},
        SUM(description LIKE 'Prenatal%') AS n_prenatal,
        SUM(total_claim_cost) AS cost
        FROM enc WHERE yr = {year}
        GROUP BY patient
    ),
    last_year AS (
        SELECT patient, SUM(total_claim_cost) AS cost_prev
        FROM enc WHERE yr = {year - 1} GROUP BY patient
    ),
    next_year AS (
        SELECT patient, SUM(total_claim_cost) AS cost_next
        FROM enc WHERE yr = {year + 1} GROUP BY patient
    ),
    conds AS (
        SELECT patient,
        {flags}
        FROM conditions
        WHERE start <= '{end}' AND (stop IS NULL OR stop > '{end}')
        GROUP BY patient
    ),
    meds AS (
        SELECT patient, COUNT(DISTINCT description) AS n_active_meds
        FROM medications
        WHERE start <= '{end}T23:59:59Z' AND (stop IS NULL OR stop > '{end}T23:59:59Z')
        GROUP BY patient
    )
    SELECT m.patient, {year} AS year, m.age, (m.gender = 'M') AS male,
           t.*, l.cost_prev, c.*, md.n_active_meds, n.cost_next
    FROM members m
    LEFT JOIN this_year t ON t.patient = m.patient
    LEFT JOIN last_year l ON l.patient = m.patient
    LEFT JOIN conds c     ON c.patient = m.patient
    LEFT JOIN meds md     ON md.patient = m.patient
    LEFT JOIN next_year n ON n.patient = m.patient
    """


def member_year_table(years, db=DB):
    con = sqlite3.connect(db)
    frames = [pd.read_sql(build_sql(y), con) for y in years]
    con.close()

    df = pd.concat(frames, ignore_index=True)
    df = df.loc[:, ~df.columns.duplicated()]
    df = df.fillna(0)
    df["n_chronic"] = df[list(CHRONIC)].sum(axis=1)
    return df


if __name__ == "__main__":
    df = member_year_table(range(2015, 2020))
    print(df.shape)
    print(df.groupby("year")[["cost", "cost_next"]].describe().T)
