# MLOps AKS Project — Complete Learning Guide

A production-grade ML API deployed on AKS with full CI/CD, code scanning,
image scanning, and monitoring. Built specifically to prepare for MLOps/DevOps interviews.

---

## Project Structure

```
mlops-aks-project/
├── app/
│   └── main.py                    # FastAPI ML app with /predict, /health, /metrics
├── model/
│   └── train.py                   # sklearn training + MLflow tracking
├── tests/
│   └── test_api.py                # pytest unit tests
├── k8s/
│   ├── base/
│   │   └── deployment.yaml        # Namespace, Deployment, Service, HPA, Secret
│   └── monitoring/
│       └── prometheus-grafana.yaml # Prometheus + Grafana on AKS
├── azure-devops/
│   └── azure-pipelines.yml        # Full 7-stage CI/CD pipeline
├── sonarqube/
│   └── sonar-project.properties   # SonarQube config
├── scripts/
│   └── terraform/
│       └── main.tf                # AKS + ACR provisioning
├── Dockerfile                     # Multi-stage build
└── requirements.txt
```

---

## WHY AKS instead of VM or App Service?

| Feature | VM | App Service | AKS |
|---|---|---|---|
| Auto-scaling | Manual | Limited | HPA — automatic |
| Self-healing | No | Partial | Yes — restarts failed pods |
| Rolling deploys | No | Yes | Yes — zero downtime |
| Sidecar containers | No | No | Yes — Prometheus exporter |
| GPU node pools | Yes | No | Yes — for training |
| ML workload fit | Poor | Medium | Best |
| Cost at scale | High | Medium | Optimized |

**Interview answer:** "AKS gives us declarative infrastructure, horizontal pod autoscaling,
self-healing, and zero-downtime rolling updates. For ML workloads specifically, we can add
GPU node pools for training while keeping CPU nodes for inference, optimizing cost."

---

## DEPLOYMENT STRATEGY: RollingUpdate

We use `RollingUpdate` with `maxSurge: 1, maxUnavailable: 0`.

**What this means:**
- New pod starts BEFORE old pod stops
- At no point do we go below 2 healthy pods
- AKS only routes traffic to pods that pass `/ready` probe

**Other strategies and when to use them:**
- `Recreate`: All pods killed, then new ones start. Causes downtime. Use only for dev.
- `Blue/Green`: Two full environments, instant DNS switch. Zero downtime, but 2x cost.
  Use when you need instant rollback.
- `Canary`: 5% traffic to new version, monitor, then increase. Needs Istio or NGINX.
  Use for high-risk releases.

---

## CI/CD Pipeline Stages (Why this order?)

```
Test → CodeScan → Build → ImageScan → Push → DeployDev → DeployProd
```

**Fail fast principle:** Tests and scans run BEFORE building the Docker image.
No point building a 500MB image if the code is broken or has critical vulnerabilities.

| Stage | Tool | What it checks |
|---|---|---|
| Test | pytest + coverage | Code correctness, >70% coverage |
| CodeScan | SonarQube | Code smells, bugs, security hotspots |
| Build | Docker (multi-stage) | Image builds successfully |
| ImageScan | Trivy | CVEs in OS packages + Python deps |
| Push | Azure Container Registry | Stores versioned image |
| DeployDev | kubectl rolling update | Dev environment validation |
| DeployProd | kubectl (manual approval) | Production |

---

## SonarQube — What it checks

SonarQube is a **static code analysis** tool. It does NOT run your code.

It checks:
- **Bugs** — code patterns likely to cause runtime errors
- **Vulnerabilities** — security issues (SQL injection, hardcoded secrets)
- **Code smells** — maintainability issues (too-long functions, duplication)
- **Coverage** — % of code covered by tests (we set minimum 70%)

**Quality Gate** = a set of conditions. Pipeline fails if they are not met.
We check the gate via SonarQube REST API after the scan.

---

## Trivy — Docker Image Scanning

Trivy scans the final Docker image for CVEs (Common Vulnerabilities and Exposures).

```bash
# What Trivy scans inside your image:
# - OS packages (Ubuntu/Debian/Alpine packages)
# - Python packages (from requirements.txt inside the image)
# - Binary files

trivy image --severity CRITICAL --exit-code 1 yourimage:tag
```

Pipeline fails on CRITICAL CVEs. HIGH CVEs generate a report but don't fail.

**Interview tip:** "We scan the image, not just the code, because a vulnerability
can come from the base OS image (e.g. an outdated OpenSSL) not from our Python code."

---

## Monitoring Architecture

```
App (/metrics) --> Prometheus (scrapes every 15s) --> Grafana (dashboards)
                                                  --> AlertManager (alerts)

AKS Nodes --> Azure Monitor + Log Analytics --> Azure Portal dashboards
```

**Our app exposes these Prometheus metrics:**
- `predictions_total` — counter, labelled by class name
- `prediction_latency_seconds` — histogram, tracks p50/p95/p99
- `http_requests_total` — counter, labelled by method/endpoint/status

Prometheus finds pods automatically via annotations:
```yaml
annotations:
  prometheus.io/scrape: "true"
  prometheus.io/port: "8000"
  prometheus.io/path: "/metrics"
```

---

## K8s Files Explained

### deployment.yaml
- **Namespace** — isolates resources (`mlops` namespace)
- **Deployment** — manages pod lifecycle, rolling updates
- **Service** — stable IP/DNS for pods (pods are ephemeral, Service is permanent)
- **HPA** — scales pods 2→10 when CPU > 70%
- **Secret** — stores MLFLOW_TRACKING_URI

### Probes
- `livenessProbe` → K8s restarts pod if `/health` fails 3 times
- `readinessProbe` → K8s stops sending traffic if `/ready` fails (model not loaded)

---

## How to Run Locally (Windows + PowerShell)

### Step 1 — Setup virtual environment (one time only)
```powershell
# Install Python 3.11: https://www.python.org/downloads/release/python-3119/
py -3.11 -m venv venv
.\venv\Scripts\activate
# You will see (venv) in prompt — always activate before working

pip install --upgrade pip
pip install -r requirements.txt
```

### Step 2 — Train the model
```powershell
python model/train.py
# Expected output:
# Experiment with name 'iris-classifier' does not exist. Creating a new experiment.
# Successfully registered model 'iris-classifier'.
# Created version '1' of model 'iris-classifier'.
# Training complete. Accuracy: 1.0000
# Model saved to: model/iris_model.joblib
# MLflow run ID: <some-id>
```

### Step 3 — View MLflow UI (experiment tracking dashboard)
```powershell
# Open a NEW terminal, activate venv, then run:
mlflow ui
# Open browser: http://localhost:5000
# You will see:
#   - iris-classifier experiment
#   - Run with accuracy=1.0, n_estimators=100, max_depth=5
#   - Registered model: iris-classifier version 1
# This is what you demo as "ML experiment tracking" in the interview
```

### Step 4 — Run the API
```powershell
uvicorn app.main:app --reload
# API running at: http://localhost:8000
# Swagger docs:   http://localhost:8000/docs   <-- try all endpoints here
# Health check:   http://localhost:8000/health
# Readiness:      http://localhost:8000/ready
# Metrics:        http://localhost:8000/metrics
```

### Step 5 — Test prediction (PowerShell)
```powershell
# Option A: Swagger UI at http://localhost:8000/docs -> POST /predict -> Try it out

# Option B: PowerShell native
$body = '{"sepal_length":5.1,"sepal_width":3.5,"petal_length":1.4,"petal_width":0.2}'
Invoke-RestMethod -Uri http://localhost:8000/predict `
  -Method POST -ContentType "application/json" -Body $body

# Option C: curl (Windows 10+ built-in, use double quotes)
curl -X POST http://localhost:8000/predict -H "Content-Type: application/json" -d "{\"sepal_length\":5.1,\"sepal_width\":3.5,\"petal_length\":1.4,\"petal_width\":0.2}"

# Expected response:
# {
#   "predicted_class": "setosa",
#   "confidence": 1.0,
#   "class_probabilities": {"setosa": 1.0, "versicolor": 0.0, "virginica": 0.0}
# }
```

### Step 6 — View Prometheus metrics
```powershell
# After making a prediction, open:
# http://localhost:8000/metrics
# You will see:
#   predictions_total{class_name="setosa"} 1.0
#   prediction_latency_seconds_sum 0.045
#   http_requests_total{method="POST",endpoint="/predict",status="200"} 1.0
# These are the metrics Prometheus scrapes in production
```

### Step 7 — Run tests with coverage
```powershell
pytest tests/ -v --cov=app --cov-report=term-missing
# Expected: 7 passed
# Coverage report shows exact lines tested
# This coverage.xml is what SonarQube reads in the pipeline
```

### Step 8 — Build and run Docker image
```powershell
# Make sure Docker Desktop is running first
docker build -t iris-api:local .
# Multi-stage build: stage1=train model, stage2=runtime only (smaller image)

docker run -p 8000:8000 iris-api:local

# Verify it works inside container:
curl http://localhost:8000/health
# {"status":"ok"}
```

### What you verified locally (interview talking points)

| What you did | What it proves in interview |
|---|---|
| `python model/train.py` | MLflow tracking: params, metrics, model registry |
| `mlflow ui` | Experiment dashboard, model versioning (staging→production) |
| `uvicorn app.main:app` | FastAPI serving ML model as REST API |
| `/health` vs `/ready` | Liveness probe vs readiness probe difference |
| `/metrics` endpoint | Prometheus metrics — predictions_total, latency histogram |
| `/predict` POST | Real-time inference, batch would be a scheduled job |
| `pytest --cov=app` | Coverage report → feeds into SonarQube Quality Gate |
| `docker build` | Multi-stage Dockerfile: builder stage + minimal runtime stage |

---

## How to Set Up Azure DevOps

1. Create a new ADO project → Repos → import this repo
2. **Service Connections** (Project Settings → Service Connections):
   - `ACR-ServiceConnection` → Docker Registry → Azure Container Registry
   - `AKS-ServiceConnection` → Kubernetes → AKS cluster
   - `SonarQube-ServiceConnection` → SonarQube server URL + token
3. **Pipeline Variables** (secret):
   - `SONAR_TOKEN` → your SonarQube token
4. **Environments** (Pipelines → Environments):
   - Create `aks-dev` and `aks-prod`
   - On `aks-prod`: add Approvals and Checks → require manual approval
5. Create pipeline → select `azure-devops/azure-pipelines.yml`

---

## Key Interview Questions You Can Now Answer

**Q: Why AKS over VM?**
AKS gives auto-scaling (HPA), self-healing, zero-downtime rolling updates,
and declarative config. A VM requires manual scaling and has no self-healing.

**Q: What is your deployment strategy?**
RollingUpdate with maxSurge 1, maxUnavailable 0. New pods start before old
ones stop. K8s only routes traffic to pods passing the readiness probe.

**Q: How do you scan for security issues?**
Two layers: SonarQube for static code analysis (bugs, vulnerabilities in source code),
and Trivy for image scanning (CVEs in OS packages and Python dependencies inside Docker image).

**Q: How does monitoring work?**
App exposes a /metrics endpoint in Prometheus format. Prometheus scrapes it every 15s.
Grafana visualizes the data. Azure Monitor handles node and cluster-level metrics.

**Q: What is a readiness vs liveness probe?**
Liveness: is the app alive? Fail → K8s restarts the pod.
Readiness: is the app ready to serve traffic? Fail → K8s removes it from the Service.
We use /health for liveness and /ready (checks model is loaded) for readiness.

**Q: What is MLflow used for here?**
MLflow tracks every training run — parameters (n_estimators, max_depth), metrics (accuracy, f1),
and artifacts (the model file). The model registry promotes versions: None → Staging → Production.
In the CI/CD pipeline, we train, register, and deploy the Production version automatically.

**Q: What is the difference between batch and real-time inference?**
Real-time: this API — request comes in, prediction returned immediately, low latency.
Batch: a scheduled job (CronJob in K8s) reads a CSV of inputs, runs predictions on all rows,
writes output to storage. Used when you don't need instant results but have large volumes.