import sqlite3
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw" / "nov2021" / "csv"
DB = ROOT / "data" / "db" / "hmo.db"

TABLES = ["patients", "encounters", "medications", "conditions", "procedures",
          "organizations", "providers", "payers"]

# direct identifiers aren't needed for any analysis here
DROP_FROM_PATIENTS = ["SSN", "DRIVERS", "PASSPORT", "PREFIX", "FIRST", "MIDDLE",
                      "LAST", "SUFFIX", "MAIDEN", "ADDRESS", "LAT", "LON"]


def main():
    DB.parent.mkdir(parents=True, exist_ok=True)
    DB.unlink(missing_ok=True)
    con = sqlite3.connect(DB)

    for name in TABLES:
        df = pd.read_csv(RAW / f"{name}.csv", low_memory=False)
        if name == "patients":
            df = df.drop(columns=DROP_FROM_PATIENTS, errors="ignore")
        df.columns = df.columns.str.lower()
        df.to_sql(name, con, index=False)
        print(f"{name:<14}{len(df):>8} rows")

    con.execute("CREATE INDEX ix_enc_patient ON encounters(patient)")
    con.execute("CREATE INDEX ix_cond_patient ON conditions(patient)")
    con.execute("CREATE INDEX ix_med_patient ON medications(patient)")
    con.execute("CREATE INDEX ix_med_encounter ON medications(encounter)")
    con.execute("CREATE INDEX ix_proc_encounter ON procedures(encounter)")
    con.close()


if __name__ == "__main__":
    main()
