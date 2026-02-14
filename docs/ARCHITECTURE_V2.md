# Architecture V2 (Greenfield)

## 1) Data Ingestion
- Inputs: local/public CSV datasets from 5G security sources.
- Component: `src/pipeline/ingest.py`
- Output: standardized parquet/csv in `data/processed/`.

## 2) Schema Harmonization
- Component: `src/pipeline/schema_map.py`
- Maps heterogeneous datasets into a common feature contract:
  - Canonical 5G features (control-plane)
  - Flow-level features (fallback)
- Output labels: `benign`, `flooding`, `fuzzing`, `replay`, `pfcp_dos`.

## 3) Data Quality + Label Governance
- Component: `src/pipeline/validate.py`
- Checks:
  - missing labels
  - duplicate rows
  - impossible values
  - class distribution drift
- File-level override rules for weak labels.

## 4) Training & Evaluation
- Component: `src/training/train.py`
- Models: RF, XGBoost, MLP baseline.
- Metrics:
  - macro-F1 (primary)
  - recall for malicious classes
  - confusion matrix
  - inference latency
- Output:
  - `models/champion/`
  - `models/metrics.json`

## 5) Inference Service
- Component: `src/api/main.py`
- Endpoint(s):
  - `POST /predict_csv`
  - `GET /health`
- Returns:
  - per-row prediction + confidence
  - summary counts and risk score

## 6) Operator Dashboard
- Component: `src/ui/app.py`
- Features:
  - upload CSV
  - class distribution + confidence histogram
  - confusion matrix (when labels available)
  - downloadable report

## 7) Deployment
- Local dev: python venv
- Demo/prod-like: docker-compose with `api`, `ui`, optional `mlflow`
