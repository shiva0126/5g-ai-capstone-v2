#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT_DIR="$ROOT_DIR/data/external"
mkdir -p "$OUT_DIR"

log(){ echo "[download-ext] $1"; }

# 0) Run the existing baseline downloader (GitHub + key Zenodo files)
log "Running baseline download_datasets.sh"
bash "$ROOT_DIR/scripts/download_datasets.sh"

# 1) Placeholder: IEEE DataPort datasets (manual download)
log "NOTE: IEEE DataPort datasets (R7/R8) often require login/terms; download manually."
log "Place files under:"
log "  $OUT_DIR/ieee_dataport_R7/"
log "  $OUT_DIR/ieee_dataport_R8/"

# 2) Placeholder: Other paper-linked resources (IEEE Xplore docs are papers, not directly downloadable datasets)
log "NOTE: IEEE Xplore links (R1/R2/R3/R6) are publications; dataset artifacts must be obtained from their companion sources if provided."

log "Done."

