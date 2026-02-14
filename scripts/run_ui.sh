#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -m streamlit run src/ui/app.py \
  --server.port 8501 \
  --server.address 0.0.0.0 \
  --server.maxUploadSize 5000 \
  --browser.gatherUsageStats false
