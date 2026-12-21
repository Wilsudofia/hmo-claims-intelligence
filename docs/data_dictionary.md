# Data dictionary

All data is synthetic, from the Synthea sample dataset (Nov 2021 release): 1,163 members, records from 1912 to Nov 2021. Costs are in US dollars. The SQLite database is built by `src/load_to_sqlite.py` at `data/db/hmo.db`. Column names are lower-cased on load.

## Source tables

### patients (1,163 rows): one row per member

| Column | Type | Description |
|---|---|---|
| id | text | Member ID (UUID). Primary key |
| birthdate | date | Date of birth |
| deathdate | date | Date of death, empty if alive |
| gender | text | `M` / `F` |
| marital, race, ethnicity, birthplace | text | Demographics (not used in modelling) |
| city, state, county, zip | text | Residence (not used in modelling) |
| healthcare_expenses, healthcare_coverage | number | Lifetime totals from the simulator (not used) |

Dropped on load as direct identifiers: SSN, driver's licence, passport, prefix, first/middle/last/maiden names, suffix, street address, latitude/longitude.

### encounters (61,459 rows): one row per visit; used as the claims table

| Column | Type | Description |
|---|---|---|
| id | text | Encounter ID. Primary key |
| start, stop | timestamp | Visit start and end (UTC) |
| patient | text | → patients.id |
| organization | text | Facility → organizations.id |
| provider | text | Clinician → providers.id |
| payer | text | → payers.id |
| encounterclass | text | `wellness`, `ambulatory`, `outpatient`, `urgentcare`, `emergency`, `inpatient` |
| code, description | text | SNOMED-CT visit type |
| base_encounter_cost | number | Base fee for the visit type |
| total_claim_cost | number | **Claim amount**: the main cost measure in this project |
| payer_coverage | number | Amount paid by the payer. Unreliable in this dataset (several payers show ~0%), so not used |
| reasoncode, reasondescription | text | Reason for the visit, if recorded |

### medications (56,430 rows): one row per prescription

| Column | Type | Description |
|---|---|---|
| start, stop | timestamp | Prescription period. `stop` is empty if still active |
| patient | text | → patients.id |
| encounter | text | Prescribing visit → encounters.id |
| code, description | text | RxNorm drug code and name, including strength and form |
| base_cost | number | Cost per dispense |
| dispenses | integer | Number of dispenses. For daily oral medicines this is roughly days' supply |
| totalcost | number | Total cost over the prescription period |
| reasoncode, reasondescription | text | Indication. Missing on all opioid prescriptions in this dataset |

### conditions (38,094 rows): one row per diagnosis

| Column | Type | Description |
|---|---|---|
| start, stop | date | Onset and resolution. `stop` is empty if still active |
| patient, encounter | text | → patients.id, encounters.id |
| code, description | text | SNOMED-CT diagnosis |

### procedures (83,823 rows): one row per procedure performed

| Column | Type | Description |
|---|---|---|
| start, stop | timestamp | When the procedure was performed |
| patient, encounter | text | → patients.id, encounters.id |
| code, description | text | SNOMED-CT procedure |
| base_cost | number | Procedure cost |

### payers (10), organizations (1,127), providers (5,056)

Reference tables. Only `payers.name` (notebook 01) and `organizations.id` (provider peer comparison) are used. Facility names are real US names borrowed by the simulator, so they are never shown next to outlier results.

## Derived tables

### Member-year features (`src/features.py → member_year_table(years)`)

One row per member per year *Y*, for members born before *Y* and alive at the end of *Y+1*.

| Column | Description |
|---|---|
| patient, year | Member and feature year *Y* |
| age | *Y* minus birth year |
| male | 1 if male |
| n_visits | All visits in *Y* |
| n_wellness, n_ambulatory, n_outpatient, n_urgentcare, n_emergency, n_inpatient | Visits by class in *Y* |
| n_prenatal | Visits whose description starts with "Prenatal" in *Y* |
| cost | Sum of total_claim_cost in *Y* |
| cost_prev | Sum of total_claim_cost in *Y-1* |
| diabetes, prediabetes, hypertension, heart_disease, stroke, kidney, cancer, lung, dementia, obesity, opioid_misuse | 1 if a matching condition is active on 31 Dec *Y* (definitions in `CHRONIC`) |
| n_chronic | Number of the flags above |
| n_active_meds | Distinct medicines active on 31 Dec *Y* |
| **cost_next** | **Target:** sum of total_claim_cost in *Y+1* |

### Segment inputs (`src/segments.py`)

Adds to the member-year table: `log_cost` = ln(1 + cost); `acute_visits` = emergency + inpatient + urgent care; `pregnant` = 1 if any prenatal visit in *Y*; `segment` = one of Complex chronic, Maternity, Cardiometabolic risk, Young & healthy, Non-users.

### Claim features (`src/anomaly.py → claim_table()`)

| Column | Description |
|---|---|
| log_cost | ln(1 + total_claim_cost) |
| log_peer_ratio | log_cost minus the median log_cost of claims with the same `description` |
| log_hours | ln(1 + visit duration in hours) |
| n_procedures, n_meds | Procedures and prescriptions linked to the visit |

### Review queue (`data/review_queue.csv`, built by `src/review_queue.py`)

| Column | Description |
|---|---|
| record_type | `encounter` or `medication` |
| record_id | encounters.id, or medications rowid |
| patient | Member |
| signals | Comma-separated: rule names, `iforest_outlier`, `provider_outlier` |
| n_signals | Number of distinct signals (sort key) |
| amount | Claim amount or prescription total cost |
| detail | Human-readable reason |

Rule definitions are documented in `notebooks/04_claims_anomalies.ipynb` and implemented in `src/rules.py`. The review period is records active on or after 2019-01-01.
