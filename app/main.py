"""
MLOps Demo App - Iris Classifier REST API
Demonstrates: FastAPI + ML model serving + health checks + metrics
"""

import time
import logging
from contextlib import asynccontextmanager

import joblib
import numpy as np
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST
from starlette.responses import Response

# ---------- Logging ----------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s - %(message)s"
)
logger = logging.getLogger(__name__)

# ---------- Prometheus metrics ----------
PREDICTION_COUNTER = Counter(
    "predictions_total", "Total predictions made", ["class_name"]
)
PREDICTION_LATENCY = Histogram(
    "prediction_latency_seconds", "Prediction latency in seconds"
)
REQUEST_COUNTER = Counter(
    "http_requests_total", "Total HTTP requests", ["method", "endpoint", "status"]
)

# ---------- Global model holder ----------
model = None
MODEL_PATH = "model/iris_model.joblib"
CLASS_NAMES = ["setosa", "versicolor", "virginica"]


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Load model on startup, cleanup on shutdown."""
    global model
    logger.info("Loading ML model...")
    try:
        model = joblib.load(MODEL_PATH)
        logger.info("Model loaded successfully")
    except FileNotFoundError:
        logger.error(f"Model not found at {MODEL_PATH}. Train first.")
    yield
    logger.info("Shutting down")


app = FastAPI(
    title="Iris Classifier API",
    description="MLOps demo: FastAPI + sklearn + AKS deployment",
    version="1.0.0",
    lifespan=lifespan,
)


# ---------- Schemas ----------
class PredictRequest(BaseModel):
    sepal_length: float = Field(..., example=5.1, ge=0)
    sepal_width: float = Field(..., example=3.5, ge=0)
    petal_length: float = Field(..., example=1.4, ge=0)
    petal_width: float = Field(..., example=0.2, ge=0)


class PredictResponse(BaseModel):
    predicted_class: str
    confidence: float
    class_probabilities: dict


# ---------- Routes ----------
@app.get("/health", tags=["ops"])
def health():
    """Liveness probe - is the app running?"""
    return {"status": "ok"}


@app.get("/ready", tags=["ops"])
def ready():
    """Readiness probe - is model loaded?"""
    if model is None:
        raise HTTPException(status_code=503, detail="Model not loaded")
    return {"status": "ready"}


@app.get("/metrics", tags=["ops"])
def metrics():
    """Prometheus metrics endpoint."""
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.post("/predict", response_model=PredictResponse, tags=["ml"])
def predict(request: PredictRequest):
    """Run inference on iris features."""
    if model is None:
        raise HTTPException(status_code=503, detail="Model not loaded")

    start = time.time()
    features = np.array([[
        request.sepal_length,
        request.sepal_width,
        request.petal_length,
        request.petal_width,
    ]])

    pred_idx = int(model.predict(features)[0])
    proba = model.predict_proba(features)[0]
    latency = time.time() - start

    class_name = CLASS_NAMES[pred_idx]
    PREDICTION_COUNTER.labels(class_name=class_name).inc()
    PREDICTION_LATENCY.observe(latency)
    REQUEST_COUNTER.labels(method="POST", endpoint="/predict", status="200").inc()

    logger.info(f"Prediction: {class_name} ({proba[pred_idx]:.2f}) in {latency:.4f}s")

    return PredictResponse(
        predicted_class=class_name,
        confidence=round(float(proba[pred_idx]), 4),
        class_probabilities={
            CLASS_NAMES[i]: round(float(p), 4) for i, p in enumerate(proba)
        },
    )


@app.get("/", tags=["info"])
def root():
    return {
        "app": "Iris Classifier API",
        "version": "1.0.0",
        "docs": "/docs",
        "health": "/health",
        "predict": "/predict",
    }
