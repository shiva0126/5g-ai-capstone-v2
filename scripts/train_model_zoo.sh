#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python3 src/training/train_model_zoo.py --data data/raw/master_dataset.parquet --out-dir models/zoo --max-labeled 120000
