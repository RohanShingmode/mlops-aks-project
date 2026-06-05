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
App (/metrics) ──→ Prometheus (scrapes every 15s) ──→ Grafana (dashboards)
                                                   ──→ AlertManager (alerts)

AKS Nodes ──→ Azure Monitor + Log Analytics ──→ Azure Portal dashboards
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

## How to Run Locally

```bash
# 1. Train the model
pip install -r requirements.txt
python model/train.py

# 2. Run the API
uvicorn app.main:app --reload --port 8000

# 3. Test it
curl -X POST http://localhost:8000/predict \
  -H "Content-Type: application/json" \
  -d '{"sepal_length":5.1,"sepal_width":3.5,"petal_length":1.4,"petal_width":0.2}'

# 4. Run tests
pytest tests/ -v --cov=app

# 5. Build Docker image
docker build -t iris-api:local .
docker run -p 8000:8000 iris-api:local
```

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
