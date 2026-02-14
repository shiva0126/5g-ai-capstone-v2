# API-2 Jobs + Lab Endpoints

## Background jobs
- `POST /jobs/train_model_zoo?max_labeled=100000&seed=42`
- `GET /jobs`
- `GET /jobs/{job_id}`

These provide progress/status for long model training.

## Lab dataset generation
- `POST /lab/generate_demo_csv?rows=50000&seed=42&benign_ratio=0.55`
- `GET /lab/exports`

Generated CSV files are saved under `data/lab_exports/`.

## Evaluation via API-2
- `POST /runs/evaluate?mode=single&model=xgb_weighted`
- `POST /runs/evaluate?mode=all`

## Large file guidance
- For very large CSVs (GB scale), prefer:
  - `POST /runs?mode=single|all`
  - `POST /runs/evaluate?mode=single|all`
- API-2 streams files to API-1 to reduce memory overhead.


## Background prediction/evaluation jobs
- `POST /jobs/predict?mode=single&model=xgb_weighted` (multipart CSV)
- `POST /jobs/predict?mode=all` (multipart CSV)
- `POST /jobs/evaluate?mode=single&model=xgb_weighted` (multipart labeled CSV)
- `POST /jobs/evaluate?mode=all` (multipart labeled CSV)

Each completed job stores a normal run report and returns `result.run_id` in job details.
