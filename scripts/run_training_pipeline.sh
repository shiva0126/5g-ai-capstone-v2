#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

python3 src/pipeline/dataset_builder.py --external-dir data/external --out data/raw/master_dataset.parquet
python3 src/training/train_semisupervised.py --data data/raw/master_dataset.parquet --model-out models/champion/self_training_rf.joblib --metrics-out models/metrics.json

echo "Pipeline complete."
