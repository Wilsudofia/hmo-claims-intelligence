import sys
from contextlib import asynccontextmanager
from pathlib import Path

import joblib
import pandas as pd
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parent.parent
sys.path.append(str(ROOT / "src"))
from features import CHRONIC, member_year_table  # noqa: E402

SCORING_YEAR = 2020
state = {}


class Member(BaseModel):
    age: int = Field(ge=0, le=120)
    male: bool
    n_wellness: int = Field(0, ge=0)
    n_ambulatory: int = Field(0, ge=0)
    n_outpatient: int = Field(0, ge=0)
    n_urgentcare: int = Field(0, ge=0)
    n_emergency: int = Field(0, ge=0)
    n_inpatient: int = Field(0, ge=0)
    n_prenatal: int = Field(0, ge=0)
    cost: float = Field(0, ge=0, description="claim cost this year")
    cost_prev: float = Field(0, ge=0, description="claim cost last year")
    n_active_meds: int = Field(0, ge=0)
    conditions: list[str] = Field(default_factory=list, description=f"any of: {', '.join(CHRONIC)}")


class Prediction(BaseModel):
    predicted_cost_next_year: float
    high_risk: bool
    model_version: str


def to_row(m: Member):
    unknown = set(m.conditions) - set(CHRONIC)
    if unknown:
        raise HTTPException(422, f"unknown conditions: {sorted(unknown)}")
    row = m.model_dump(exclude={"conditions"})
    row["male"] = int(m.male)
    row["n_visits"] = sum(row[f"n_{v}"] for v in
                          ["wellness", "ambulatory", "outpatient", "urgentcare", "emergency", "inpatient"])
    for c in CHRONIC:
        row[c] = int(c in m.conditions)
    row["n_chronic"] = len(set(m.conditions))
    return row


def predict(rows: pd.DataFrame):
    bundle = state["bundle"]
    preds = bundle["model"].predict(rows[bundle["features"]])
    return [Prediction(predicted_cost_next_year=round(float(p), 2),
                       high_risk=bool(p >= bundle["high_risk_threshold"]),
                       model_version=bundle["version"]) for p in preds]


@asynccontextmanager
async def lifespan(app):
    state["bundle"] = joblib.load(ROOT / "models" / "cost_model.joblib")
    state["members"] = member_year_table([SCORING_YEAR]).set_index("patient")
    yield
    state.clear()


app = FastAPI(title="HMO cost prediction API", lifespan=lifespan)


@app.get("/health")
def health():
    b = state["bundle"]
    return {"status": "ok", "model_version": b["version"], "trained_on": b["trained_on"], "backtest": b["backtest"]}


@app.post("/predict", response_model=Prediction)
def predict_one(member: Member):
    return predict(pd.DataFrame([to_row(member)]))[0]


@app.get("/members/{patient_id}", response_model=Prediction)
def predict_member(patient_id: str):
    members = state["members"]
    if patient_id not in members.index:
        raise HTTPException(404, "member not found")
    return predict(members.loc[[patient_id]])[0]
