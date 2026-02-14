# Large CSV Support

## Upload limits
- Streamlit upload limit is set to **5000 MB** (5 GB):
  - `scripts/run_ui.sh`
  - `docker-compose.yml` (`--server.maxUploadSize 5000`)

## Processing strategy
- API-1 processes CSVs in chunks (`CHUNK_SIZE=50000`) for:
  - `POST /predict_csv`
  - `POST /predict_csv_all`
  - `POST /evaluate_csv`
  - `POST /evaluate_csv_all`
- API-2 streams uploaded files to API-1 without loading full content into RAM.

## Recommendation for very large files (GB scale)
- Prefer **async Jobs** (`/jobs/*`) so the UI stays responsive and you can monitor progress.
- For multi-GB CSVs, avoid browser upload entirely:
  - Put the CSV under `data/raw/` on the host (it is mounted into containers).
  - In the UI choose **Server file (mounted)** and queue a job.
  - API-2 will read the file from disk and stream it to API-1.
