# 5G AI Security Capstone V2 (Greenfield)

CSV-first 5G intrusion detection project built from scratch (no reuse of prior dashboard code).

## Market Review
- Repo market review: `docs/MARKET_REVIEW.md`
- Portfolio market review: `/home/shetty/market-review/PORTFOLIO_MARKET_REVIEW.md`

## Implemented
- New architecture and tech stack docs.
- Dataset ingestion from multiple public sources.
- Harmonized data builder for mixed schemas.
- Semi-supervised training pipeline using labeled + unlabeled data.

## Project docs
- `docs/TECH_STACK.md`
- `docs/ARCHITECTURE_V2.md`
- `docs/DATASET_SOURCES.md`
- `docs/TRAINING_APPROACH.md`

## Data sources downloaded
- `data/external/5GDatasets/`
- `data/external/Balanced_PFCP_APP_Layer.zip`
- `data/external/Balanced_TCP_IP_Layer.zip`
- `data/external/amari_ue_data_mini_tabular.csv`
- `data/external/DatasetCVE5G_2014-2024.csv`

## Python dependencies
```bash
python3 -m pip install -r requirements.txt
```

## Build + train (labeled + unlabeled)
```bash
bash scripts/run_training_pipeline.sh
```

## Train Model Zoo (RF + XGBoost + MLP)
```bash
bash scripts/train_model_zoo.sh
```
This writes `models/zoo/registry.json` and sets a champion model for API-1.

## Manual commands
```bash
python3 src/pipeline/dataset_builder.py --external-dir data/external --out data/raw/master_dataset.parquet
python3 src/training/train_semisupervised.py --data data/raw/master_dataset.parquet --model-out models/champion/self_training_rf.joblib --metrics-out models/metrics.json
```

## API-1 (Inference)
```bash
bash scripts/run_api1.sh
```
Endpoints:
- `GET /health`
- `GET /models`
- `POST /predict_rows`
- `POST /predict_csv`
- `POST /predict_csv_all`

See `docs/API1_USAGE.md` for curl examples.

## UI
```bash
bash scripts/run_ui.sh
```
Open `http://127.0.0.1:8501`.


## Docker Compose (All Services)
```bash
docker compose up -d --build
```

Services:
- API-1: `http://127.0.0.1:8001`
- API-2: `http://127.0.0.1:8002`
- React UI: `http://127.0.0.1:8501`
- (Optional) Streamlit UI: `http://127.0.0.1:8502`

React UI docs: `docs/REACT_UI.md`

Stop:
```bash
docker compose down
```

See `docs/DOCKER_COMPOSE.md` for details.


## Large File Uploads
- UI upload limit is configured to **5000 MB**.
- For GB-scale CSVs, use API-2 (`/runs` and `/runs/evaluate`) to avoid huge per-row response payloads.
- See `docs/LARGE_FILE_NOTES.md`.


## Evaluate via API-2
Single model:
```bash
curl -s -X POST "http://127.0.0.1:8002/runs/evaluate?mode=single&model=xgb_weighted" \
  -F "file=@data/external/5GDatasets/csv/005-icmp-flood.csv"
```

All models:
```bash
curl -s -X POST "http://127.0.0.1:8002/runs/evaluate?mode=all" \
  -F "file=@data/external/5GDatasets/csv/005-icmp-flood.csv"
```

## Train From UI/API-2
```bash
curl -s -X POST "http://127.0.0.1:8002/admin/train_model_zoo?max_labeled=100000&seed=42"
```


## Jobs + Lab (API-2)
Background training jobs:
```bash
curl -s -X POST "http://127.0.0.1:8002/jobs/train_model_zoo?max_labeled=100000&seed=42"
curl -s "http://127.0.0.1:8002/jobs"
```

Lab dataset generation:
```bash
curl -s -X POST "http://127.0.0.1:8002/lab/generate_demo_csv?rows=50000&seed=42&benign_ratio=0.55"
curl -s "http://127.0.0.1:8002/lab/exports"
```

See `docs/JOBS_AND_LAB_API2.md`.


Queue large-file background inference/evaluation jobs:
```bash
curl -s -X POST "http://127.0.0.1:8002/jobs/predict?mode=all" \
  -F "file=@data/external/5GDatasets/csv/005-icmp-flood.csv"

curl -s -X POST "http://127.0.0.1:8002/jobs/evaluate?mode=all" \
  -F "file=@data/external/5GDatasets/csv/005-icmp-flood.csv"
```
Then poll:
```bash
curl -s "http://127.0.0.1:8002/jobs"
curl -s "http://127.0.0.1:8002/jobs/<job_id>"
```
