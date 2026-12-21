import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.append(str(Path(__file__).resolve().parent.parent / "app"))
from api import app  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_predict_healthy_member(client):
    r = client.post("/predict", json={"age": 30, "male": False, "n_wellness": 1, "cost": 800})
    assert r.status_code == 200
    body = r.json()
    assert body["predicted_cost_next_year"] >= 0
    assert body["high_risk"] is False


def test_sicker_member_costs_more(client):
    healthy = client.post("/predict", json={"age": 70, "male": True, "n_wellness": 1, "cost": 1000}).json()
    sick = client.post("/predict", json={
        "age": 70, "male": True, "n_inpatient": 3, "n_emergency": 4, "cost": 150000, "cost_prev": 120000,
        "n_active_meds": 8, "conditions": ["diabetes", "heart_disease", "kidney", "hypertension"],
    }).json()
    assert sick["predicted_cost_next_year"] > healthy["predicted_cost_next_year"]


def test_rejects_bad_input(client):
    assert client.post("/predict", json={"age": -5, "male": True}).status_code == 422
    assert client.post("/predict", json={"age": 40, "male": True, "conditions": ["flu"]}).status_code == 422


def test_unknown_member(client):
    assert client.get("/members/not-a-real-id").status_code == 404
