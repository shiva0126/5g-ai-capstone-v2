# API Contract (API-2 Orchestration)

Base URL example: `http://127.0.0.1:8002`

API-2 orchestrates CSV inference by calling API-1 `POST /predict_csv`, then storing run reports in `data/runs/<run_id>.json`.

## 1) `GET /health`

### Response: `200 OK`

```json
{
  "status": "ok",
  "service": "api2"
}
```

## 2) `POST /runs`

Creates a run, forwards CSV to API-1, stores report JSON on disk, and returns run metadata.

### Request

- Content-Type: `multipart/form-data`
- Form field:
  - `file` (required): CSV file upload (`.csv`)

### Response: `201 Created`

```json
{
  "run_id": "2f2eb82ce9b5486381ef78b8ef8f2f8e",
  "created_at": "2026-02-12T14:35:47.283917Z",
  "status": "completed",
  "summary": {
    "total_rows": 1200,
    "risk_score": 0.18,
    "counts": {
      "benign": 1064,
      "flooding": 96,
      "fuzzing": 40
    }
  }
}
```

### Error responses

- `400 Bad Request`
  - Missing filename
  - Non-CSV extension
  - Empty file
- `502 Bad Gateway` (API-1 call failed)

Example:
```json
{
  "detail": {
    "message": "Failed to get predictions from API-1.",
    "run_id": "f59f1c2bbdce4b47bfac69fa1381fdff",
    "error": "API-1 request failed: ..."
  }
}
```

## 3) `GET /runs`

Lists all persisted runs, newest first.

### Response: `200 OK`

```json
{
  "runs": [
    {
      "run_id": "2f2eb82ce9b5486381ef78b8ef8f2f8e",
      "created_at": "2026-02-12T14:35:47.283917Z",
      "status": "completed",
      "source_filename": "batch.csv",
      "summary": {
        "total_rows": 1200,
        "risk_score": 0.18
      }
    }
  ]
}
```

## 4) `GET /runs/{run_id}`

Returns full stored run report.

### Response: `200 OK`

```json
{
  "run_id": "2f2eb82ce9b5486381ef78b8ef8f2f8e",
  "created_at": "2026-02-12T14:35:47.283917Z",
  "status": "completed",
  "source_filename": "batch.csv",
  "api1_endpoint": "http://127.0.0.1:8001/predict_csv",
  "summary": {
    "total_rows": 1200
  },
  "api1_response": {
    "summary": {
      "total_rows": 1200
    },
    "predictions": []
  },
  "error": null
}
```

### Error response

- `404 Not Found` when run id does not exist.

## 5) `GET /runs/{run_id}/report`

Downloads the same report JSON as an attachment.

### Response: `200 OK`

- Content-Type: `application/json`
- Content-Disposition: `attachment; filename="<run_id>.json"`

### Error response

- `404 Not Found` when run id does not exist.

