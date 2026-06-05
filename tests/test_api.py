"""
API tests - run with: pytest tests/ -v
"""

import pytest
from fastapi.testclient import TestClient
from unittest.mock import MagicMock, patch
import numpy as np


# Patch model loading so tests run without a real model file
@pytest.fixture(autouse=True)
def mock_model():
    mock = MagicMock()
    mock.predict.return_value = np.array([0])
    mock.predict_proba.return_value = np.array([[0.9, 0.07, 0.03]])
    with patch("app.main.model", mock):
        yield mock


@pytest.fixture
def client():
    from app.main import app
    return TestClient(app)


# ---- Health checks ----
def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_ready(client):
    r = client.get("/ready")
    assert r.status_code == 200
    assert r.json()["status"] == "ready"


# ---- Prediction ----
def test_predict_valid(client):
    payload = {
        "sepal_length": 5.1,
        "sepal_width": 3.5,
        "petal_length": 1.4,
        "petal_width": 0.2,
    }
    r = client.post("/predict", json=payload)
    assert r.status_code == 200
    data = r.json()
    assert "predicted_class" in data
    assert data["predicted_class"] in ["setosa", "versicolor", "virginica"]
    assert 0.0 <= data["confidence"] <= 1.0
    assert len(data["class_probabilities"]) == 3


def test_predict_missing_field(client):
    r = client.post("/predict", json={"sepal_length": 5.1})
    assert r.status_code == 422


def test_predict_negative_value(client):
    r = client.post("/predict", json={
        "sepal_length": -1,
        "sepal_width": 3.5,
        "petal_length": 1.4,
        "petal_width": 0.2,
    })
    assert r.status_code == 422


# ---- Metrics endpoint ----
def test_metrics_endpoint(client):
    r = client.get("/metrics")
    assert r.status_code == 200
    assert "predictions_total" in r.text or "python_info" in r.text


# ---- Root ----
def test_root(client):
    r = client.get("/")
    assert r.status_code == 200
    assert "version" in r.json()
