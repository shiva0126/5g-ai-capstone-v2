# 5G Network Vulnerabilities: Analyzing the Security Risks in Next-Generation Wireless Technology

This draft is written to be consistent with the code and artifacts in this repository (`5g-ai-capstone-v2`). It focuses on a **CSV-first** IDS workflow (public datasets + lab-generated CSVs) with a two-API architecture (API-1 inference + API-2 orchestration) and dashboards (React + Streamlit).

If you performed a full over-the-air 5G lab (srsRAN/Open5GS/SDR/UE), keep that content in the report but label it clearly as **Lab Setup (Optional / External to This Repo)** unless you also have reproducible configs/scripts captured here.

---

## Abstract
The deployment of 5G networks expands the attack surface due to reliance on virtualization, service-based architectures (SBA), and cloud-native operations. Traditional security controls often struggle to provide timely detection of protocol-based threats and high-volume denial-of-service patterns. This project delivers an AI-driven 5G IDS workflow that bridges raw dataset ingestion and actionable operator outputs. Publicly available CSV datasets are harmonized into a canonical feature contract and used to train a multi-model “zoo” (Random Forest, XGBoost, MLP). A production-style microservice stack is implemented: **API-1** performs inference/evaluation, while **API-2** orchestrates long-running jobs (dataset build, training, inference), maintains a **SQLite-backed dataset registry**, and stores run reports. A dashboard layer (React/Vite “professional” UI and an optional Streamlit control center) provides visibility into datasets, job status, and inference summaries.

---

## Chapter 1: Introduction

### 1.1 Background
5G introduces new operational and security challenges through virtualization, network function decomposition, and distributed edge deployment. These characteristics increase the number of exposed interfaces and misconfiguration opportunities, and they amplify the impact of volumetric attacks and protocol abuse.

### 1.2 Need for the Study
Signature-driven IDS approaches and static rule sets can lag behind rapidly evolving 5G traffic patterns and attack variants. There is a need for an automated, data-driven pipeline that can:
- ingest heterogeneous 5G-related datasets,
- learn discriminative patterns for attack families,
- deliver near-real-time inference via APIs,
- and expose operator-friendly summaries for decision-making.

---

## Chapter 2: Literature Review (Template)

### 2.1 Taxonomy of Threats
(Add your citations here) Summarize threat categories relevant to 5G (control plane abuse, SBA endpoint attacks, slice isolation failures, subscriber identity threats, volumetric DoS).

### 2.2 Network Slicing Risks
(Add your citations here) Discuss slicing isolation, authentication, policy errors, and lateral movement risks.

### 2.3 Mitigation Strategies
(Add your citations here) Highlight ML-based IDS approaches and why tabular models remain competitive for structured metrics/flow features.

---

## Chapter 3: Problem Statement

### 3.1 Core Problem
5G ecosystems create operational complexity and a broader attack surface. Operators require a practical IDS workflow that can rapidly evaluate large volumes of traffic-derived data and provide high-signal alerts and summaries.

### 3.2 Technical Challenges
- **Heterogeneous schemas**: datasets use different columns, label names, and semantics.
- **Data volume**: CSV files can be large; APIs must stream where possible.
- **Operational integration**: inference results must be accessible via stable API contracts and UI.
- **Class imbalance**: rare attack categories can destabilize training and produce false positives.

---

## Chapter 4: Objectives
1. **Dataset harmonization**: map multiple public 5G security datasets into a canonical feature schema.
2. **Model training**: train a model zoo and select a champion model for deployment.
3. **Orchestration**: support long-running jobs (build dataset, train, inference, evaluation).
4. **Operator UX**: provide dashboards for dataset inventory, job status, and run history.
5. **Iterative improvement**: enable repeated train/evaluate cycles and lab dataset augmentation.

---

## Chapter 5: Methodology

### Phase 1: Dataset Collection (Public)
Datasets are downloaded into `data/external/` using `scripts/download_datasets.sh`. Sources are documented in `docs/DATASET_SOURCES.md`.

### Phase 2: Schema Harmonization (Master Dataset Build)
`src/pipeline/dataset_builder.py` converts heterogeneous rows into a canonical feature vector:
- `RequestMessages`
- `SuccessfulResponseMessages`
- `RequestResponseRatio`
- `RegistrationRate`
- `PDURequestRate`
- `RequestIAT`
- `ProcedureCodeNumber`
- `ProcedureCodeRate`

The output is written to `data/raw/master_dataset.parquet`.

### Phase 3: Model Zoo Training
`src/training/train_model_zoo.py` trains:
- `rf_balanced` (RandomForestClassifier)
- `xgb_weighted` (XGBClassifier)
- `mlp_scaled` (MLPClassifier with StandardScaler)

The training process includes:
- train/validation/test splits with stratification,
- per-class thresholds for attack classes (post-processing),
- a selection score to choose a champion model for deployment,
- model artifacts saved under `models/zoo/` plus a champion copy under `models/champion/`.

### Phase 4: Inference + Evaluation APIs
- **API-1** (`src/api/main.py`) exposes:
  - `GET /health`
  - `GET /models`
  - inference endpoints (`/predict_rows`, `/predict_csv`, `/predict_csv_all`)
  - evaluation endpoints (`/evaluate_csv`, `/evaluate_csv_all`)
- **API-2** (`src/api2/main.py`) orchestrates:
  - synchronous runs (`/runs`, `/runs/evaluate`, `/runs/from_dataset/{dataset_id}`)
  - background jobs (`/jobs/*`) for training, dataset build, inference, evaluation
  - dataset registry (`/datasets/*`) backed by SQLite (`data/api2.db`)
  - persistence of run reports (`data/runs/*.json`)

### Phase 5: Dashboards (Presentation Layer)
- **React/Vite dashboard**: `ui-react/` (served via Nginx in Docker setups; proxies `/api/*` to API-2).
- **Streamlit control center**: `src/ui/app.py` (optional; provides rich diagnostics and charts).

---

## Chapter 6: Resource Requirements Specification

### 6.1 Software Requirements (Implemented Here)
- Python 3.11+ (project code uses modern typing and libraries)
- Data/ML: `pandas`, `numpy`, `pyarrow`, `scikit-learn`, `xgboost`, `joblib`
- APIs: `fastapi`, `uvicorn`, `httpx`, `python-multipart`
- UI: `streamlit`, `plotly`, (optional) `streamlit-autorefresh`
- DB: SQLite (via Python stdlib `sqlite3`) for dataset registry
- Node.js tooling for React UI (`ui-react/`): Vite + TypeScript

### 6.2 Software Requirements (Optional / Lab Environment)
Only include this as “lab environment” if you actually deployed it:
- Open5GS (5G core)
- srsRAN (gNB)
- UERANSIM (UE simulation)
- Attack tools (hping3, etc.)
- Packet inspection/monitoring (Suricata, Zeek)

### 6.3 Hardware Requirements
- CPU/RAM sufficient for tabular model training (Random Forest and XGBoost can be CPU-heavy)
- Disk space for datasets + parquet + model artifacts

---

## Chapter 7: System Design

### 7.1 System Architecture (Microservices)
1. **Data layer**: `data/external/` inputs; `data/raw/master_dataset.parquet` master dataset; `models/zoo/` artifacts.
2. **Intelligence layer**:
   - API-1: low-latency inference and evaluation
   - API-2: orchestration, job control, dataset registry, report persistence
3. **Presentation layer**:
   - React UI + optional Streamlit UI

### 7.2 Data Flow
Public CSV datasets + lab-generated CSVs → build master parquet → train model zoo → deploy champion → inference requests → persisted run reports → dashboard visualization.

---

## Chapter 8: Implementation (What We Built)

### 8.1 Dataset Download
- Script: `scripts/download_datasets.sh`
- Output: `data/external/` (GitHub + Zenodo sources)

### 8.2 Dataset Registry (SQLite)
API-2 provides `/datasets/scan` to register CSV files found under `data/external/` into `data/api2.db`.
This enables “select and run” inference/evaluation from dataset IDs without re-uploading.

### 8.3 Training Pipeline
Two execution paths:
- CLI/Make:
  - `make build-master`
  - `make train-zoo`
  - `make retrain`
- Orchestrated job via API-2:
  - `POST /jobs/retrain_pipeline` (build master + train zoo)

### 8.4 Orchestration and Run Persistence
API-2 stores run JSON under `data/runs/` and stores uploaded inputs under `data/uploads/`.

### 8.5 Lab Dataset Generation
- Script: `scripts/lab/generate_demo_dataset.py`
- Output: `data/lab_exports/*.csv`
Lab CSVs include explicit labels (benign/flooding/replay/fuzzing) and are incorporated into the master dataset build.

---

## Chapter 9: Testing and Validation (What to Include)
Include a table of:
- dataset sizes scanned
- number of datasets registered
- training iteration(s) and champion metrics
- inference latency for small vs large CSV

Artifacts to cite:
- `models/zoo/registry.json` (model metrics + confusion matrices)
- `data/runs/*.json` (inference/evaluation run summaries)

---

## Chapter 10: Analysis and Results (Template)
Include:
- confusion matrix analysis for champion model
- false positive discussion (benign misclassified as attack)
- how iterative training/lab augmentation affects results

---

## Chapter 11: Conclusion and Future Scope

### 11.1 Conclusion
Summarize the delivered pipeline: dataset harmonization, multi-model training, orchestration, and dashboards.

### 11.2 Future Scope
- Source-heldout evaluation (leave-one-dataset-out)
- Protocol-aware feature extraction (beyond CSV)
- Active learning / semi-supervised refinement
- Automated mitigation hooks (rate limiting, alert routing)

