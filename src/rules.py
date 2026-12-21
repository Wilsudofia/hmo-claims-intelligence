import sqlite3
from pathlib import Path

import pandas as pd

DB = Path(__file__).resolve().parent.parent / "data" / "db" / "hmo.db"
DATA_END = "2021-12-01"

# approximate year of first US approval / launch of the specific product
FIRST_AVAILABLE = [
    ("Acetaminophen 325 MG / oxyCODONE%", 1976),
    ("Acetaminophen 325 MG / Oxycodone%", 1976),
    ("Abuse-Deterrent 12 HR Oxycodone%", 2010),
    ("12 HR Hydrocodone Bitartrate 10 MG Extended Release%", 2013),
    ("72 HR Fentanyl%", 1990),
    ("tramadol%", 1995),
    ("buprenorphine 2 MG / naloxone%", 2002),
    ("24 HR Metformin%", 2000),
    ("lisinopril%", 1987),
    ("Atorvastatin%", 1996),
    ("Clopidogrel%", 1997),
    ("Sertraline%", 1991),
]

OPIOID = """(lower(m.description) GLOB '*codone*' OR lower(m.description) GLOB '*fentanyl*'
             OR lower(m.description) GLOB '*tramadol*' OR lower(m.description) GLOB '*meperidine*'
             OR lower(m.description) GLOB '*morphine*')"""
SHORT_ACTING = """(m.description NOT LIKE '%Extended Release%' AND m.description NOT LIKE '%72 HR%'
                   AND m.description NOT LIKE '%Inject%')"""
BENZO = """((lower(b.description) GLOB '*azepam*' OR lower(b.description) GLOB '*zolam*')
            AND lower(b.description) NOT GLOB '*inject*')"""


def _available_case():
    whens = "\n".join(f"WHEN m.description LIKE '{p}' THEN {y}" for p, y in FIRST_AVAILABLE)
    return f"CASE {whens} END"


RULES = {
    "claim_after_death": ("encounter", """
        SELECT e.id AS record_id, e.patient, e.start AS date, e.stop AS active_until, e.total_claim_cost AS amount,
               e.description || ' on ' || substr(e.start, 1, 10) || ', member died ' || p.deathdate AS detail
        FROM encounters e
        JOIN patients p ON p.id = e.patient
        WHERE p.deathdate IS NOT NULL AND substr(e.start, 1, 10) > p.deathdate
          AND e.description NOT LIKE 'Death Certification%'
    """),

    "rx_after_death": ("medication", f"""
        SELECT m.rowid AS record_id, m.patient, m.start AS date, COALESCE(m.stop, '{DATA_END}') AS active_until,
               m.totalcost AS amount,
               m.description || ' started ' || substr(m.start, 1, 10) || ', member died ' || p.deathdate AS detail
        FROM medications m
        JOIN patients p ON p.id = m.patient
        WHERE p.deathdate IS NOT NULL AND substr(m.start, 1, 10) > p.deathdate
    """),

    "rx_before_drug_existed": ("medication", f"""
        SELECT record_id, patient, date, active_until, amount,
               description || ' started ' || substr(date, 1, 10) || ', not available before ~' || available AS detail
        FROM (
            SELECT m.rowid AS record_id, m.patient, m.start AS date,
                   COALESCE(m.stop, '{DATA_END}') AS active_until, m.totalcost AS amount,
                   m.description, {_available_case()} AS available
            FROM medications m
        )
        WHERE available IS NOT NULL AND CAST(substr(date, 1, 4) AS INT) < available
    """),

    "long_term_short_acting_opioid": ("medication", f"""
        SELECT m.rowid AS record_id, m.patient, m.start AS date, COALESCE(m.stop, '{DATA_END}') AS active_until,
               m.totalcost AS amount,
               m.description || ': ' || m.dispenses || ' dispenses since ' || substr(m.start, 1, 10)
               || ', no indication recorded' AS detail
        FROM medications m
        WHERE {OPIOID} AND {SHORT_ACTING}
          AND m.reasondescription IS NULL
          AND m.dispenses >= 90
    """),

    "opioid_with_benzodiazepine": ("medication", f"""
        SELECT m.rowid AS record_id, m.patient, m.start AS date, COALESCE(m.stop, '{DATA_END}') AS active_until,
               m.totalcost AS amount,
               m.description || ' overlaps ' || group_concat(DISTINCT b.description) AS detail
        FROM medications m
        JOIN medications b
          ON b.patient = m.patient
         AND m.start < COALESCE(b.stop, '{DATA_END}')
         AND b.start < COALESCE(m.stop, '{DATA_END}')
        WHERE {OPIOID} AND {BENZO}
        GROUP BY m.rowid
    """),

    "implausible_length_of_stay": ("encounter", """
        SELECT e.id AS record_id, e.patient, e.start AS date, e.stop AS active_until, e.total_claim_cost AS amount,
               e.encounterclass || ' visit lasting ' ||
               CAST(julianday(e.stop) - julianday(e.start) AS INT) || ' days' AS detail
        FROM encounters e
        WHERE (e.encounterclass != 'inpatient' AND julianday(e.stop) - julianday(e.start) > 1)
           OR (e.encounterclass = 'inpatient' AND julianday(e.stop) - julianday(e.start) > 90)
    """),

    "procedure_wrong_setting": ("encounter", """
        SELECT e.id AS record_id, e.patient, e.start AS date, e.stop AS active_until, e.total_claim_cost AS amount,
               group_concat(DISTINCT p.description) || ' billed on a ' || e.encounterclass
               || ' visit (' || e.description || ')' AS detail
        FROM encounters e
        JOIN procedures p ON p.encounter = e.id
        WHERE e.encounterclass IN ('urgentcare', 'wellness')
          AND (p.description LIKE 'Electrical cardioversion%' OR p.description LIKE 'Catheter ablation%')
        GROUP BY e.id
    """),
}


def run_rules(since=None, db=DB):
    con = sqlite3.connect(db)
    frames = []
    for name, (record_type, sql) in RULES.items():
        df = pd.read_sql(sql, con)
        if since:
            df = df[df.active_until >= since]
        df.insert(0, "rule", name)
        df.insert(1, "record_type", record_type)
        frames.append(df)
    con.close()
    return pd.concat(frames, ignore_index=True)


if __name__ == "__main__":
    for since in (None, "2019-01-01"):
        flags = run_rules(since)
        print("\nsince", since or "all time")
        print(flags.groupby("rule").agg(flags=("record_id", "size"),
                                        members=("patient", "nunique"),
                                        amount=("amount", "sum")).round(0))
