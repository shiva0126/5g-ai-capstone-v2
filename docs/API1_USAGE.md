# API-1 Usage

## Start API-1
```bash
bash scripts/run_api1.sh
```

## Health check
```bash
curl -s http://127.0.0.1:8001/health
```

## List models
```bash
curl -s http://127.0.0.1:8001/models
```

## Predict from CSV
```bash
curl -s -X POST "http://127.0.0.1:8001/predict_csv" \
  -F "file=@data/external/5GDatasets/csv/005-icmp-flood.csv"
```

## Predict from CSV (specific model)
```bash
curl -s -X POST "http://127.0.0.1:8001/predict_csv?model=rf_balanced" \
  -F "file=@data/external/5GDatasets/csv/005-icmp-flood.csv"
```

## Predict from CSV (all models summary)
```bash
curl -s -X POST "http://127.0.0.1:8001/predict_csv_all" \
  -F "file=@data/external/5GDatasets/csv/005-icmp-flood.csv"
```

## Predict from rows JSON
```bash
curl -s -X POST "http://127.0.0.1:8001/predict_rows" \
  -H "Content-Type: application/json" \
  -d '{
    "rows": [
      {"RequestMessages": 10, "SuccessfulResponseMessages": 2, "RequestResponseRatio": 0.2, "RegistrationRate": 300, "PDURequestRate": 30, "RequestIAT": 1, "ProcedureCodeNumber": 11, "ProcedureCodeRate": 2}
    ]
  }'
```

## Start UI
```bash
bash scripts/run_ui.sh
```
Open `http://127.0.0.1:8501`.
