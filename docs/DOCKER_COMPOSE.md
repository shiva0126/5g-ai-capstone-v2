# Docker Compose Stack

This starts three services:
- `api1`: ML inference API (`:8001`)
- `api2`: orchestration API (`:8002`)
- `ui`: Streamlit dashboard (`:8501`)

## Prerequisites
- Docker + Docker Compose plugin
- Trained model present at `models/champion/self_training_rf.joblib`

## Start
```bash
docker compose up --build
```

## Start in background
```bash
docker compose up -d --build
```

## Stop
```bash
docker compose down
```

## Health checks
```bash
curl -s http://127.0.0.1:8001/health
curl -s http://127.0.0.1:8002/health
```

## End-to-end via API-2
```bash
curl -s -X POST "http://127.0.0.1:8002/runs" \
  -F "file=@data/external/5GDatasets/csv/005-icmp-flood.csv"
```

## Open UI
- http://127.0.0.1:8501
