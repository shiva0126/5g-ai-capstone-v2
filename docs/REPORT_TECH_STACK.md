# Tech Stack (Report-Ready)

This section is derived from the implementation in this repository. It is written to be pasted directly into a formal report.

## Core Languages
- **Python 3.11+**: primary language for data processing, model training, and backend APIs.
- **TypeScript (React/Vite)**: professional dashboard UI (`ui-react/`).

## Data Engineering
- **pandas**: CSV parsing, tabular manipulation.
- **numpy**: numerical compute, array ops.
- **pyarrow**: efficient Parquet serialization for the master dataset (`data/raw/master_dataset.parquet`).

## Machine Learning
- **scikit-learn**:
  - Random Forest classifier (`rf_balanced`)
  - MLP classifier (`mlp_scaled`)
  - training utilities (train/val/test split, metrics, pipelines)
- **XGBoost**:
  - gradient-boosted tree model (`xgb_weighted`)
- **Model serialization**: `joblib` for `.joblib` artifacts in `models/zoo/` and `models/champion/`.

## Model Governance and Selection
- **Model zoo approach**: multiple algorithms trained and evaluated consistently.
- **Champion selection**: a selection score is computed from validation/test metrics to choose a champion.
- **Threshold policies**: per-attack-class post-processing thresholds are tuned to balance detection vs false positives.
- **Metrics artifacts**: full reports (classification report + confusion matrix) persisted to `models/zoo/registry.json`.

## Backend APIs (Microservices)
- **FastAPI**: HTTP APIs for inference (API-1) and orchestration (API-2).
- **Uvicorn**: ASGI server for running FastAPI apps.
- **httpx**: async HTTP client (API-2 calling API-1).
- **python-multipart**: file upload support for CSV inference endpoints.

## Service Responsibilities
- **API-1 (Inference Service)**:
  - exposes `/health`, `/models`, and CSV/row prediction endpoints
  - loads model zoo artifacts and applies threshold policy during inference
- **API-2 (Orchestration Service)**:
  - synchronous “runs” endpoints and downloadable JSON run reports
  - background job manager for long-running tasks (build dataset, train zoo, inference/evaluation)
  - dataset registry backed by SQLite for scan/register/list operations

## Storage and Persistence
- **SQLite** (stdlib `sqlite3`): lightweight DB for dataset registry (`data/api2.db`).
- **File persistence**:
  - run reports: `data/runs/<run_id>.json`
  - stored inputs: `data/uploads/`
  - model artifacts: `models/zoo/`, `models/champion/`

## Dashboards (Presentation Layer)
- **React/Vite dashboard** (`ui-react/`):
  - operator-facing web UI
  - served via Nginx in containerized setups
  - proxies API requests to API-2
- **Streamlit control center** (`src/ui/app.py`):
  - optional admin/diagnostic UI for datasets, runs, jobs, evaluation charts
- **Plotly**: charts/visualizations (class distribution, risk scores, job status, dataset histograms).

## Automation and Developer Tooling
- **Makefile**: common targets for building master dataset and training (`make build-master`, `make train-zoo`, `make retrain`).
- **Shell scripts**:
  - dataset download automation (`scripts/download_datasets.sh`)
  - training/inference run helpers (as present under `scripts/`)

## Optional Lab/Testbed Components (Only If Deployed)
If your project includes a full 5G lab outside this codebase, list it as a separate layer:
- Open5GS (core), srsRAN (RAN), UERANSIM (UE simulation), SDR (optional), monitoring tools (Suricata/Zeek).

