# Model Zoo Training + Inference

## Train all models
```bash
bash scripts/train_model_zoo.sh
```

Artifacts:
- `models/zoo/registry.json`
- `models/zoo/rf_balanced.joblib`
- `models/zoo/xgb_weighted.joblib`
- `models/zoo/mlp_scaled.joblib`
- Champion copy: `models/champion/best_model.joblib`

The trainer performs:
- train/validation/test split
- per-model threshold tuning on validation set (attack classes)
- IDS-focused champion selection using `macro_f1` + `attack_recall`

## API-1 model endpoints
- `GET /models`
- `POST /predict_csv?model=<model_name>`
- `POST /predict_csv_all`

## API-2 orchestration
- single model:
```bash
curl -s -X POST "http://127.0.0.1:8002/runs?mode=single&model=rf_balanced" \
  -F "file=@data/external/5GDatasets/csv/005-icmp-flood.csv"
```

- all models:
```bash
curl -s -X POST "http://127.0.0.1:8002/runs?mode=all" \
  -F "file=@data/external/5GDatasets/csv/005-icmp-flood.csv"
```


## Evaluation on labeled CSV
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
