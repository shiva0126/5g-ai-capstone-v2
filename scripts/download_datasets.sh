#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT_DIR="$ROOT_DIR/data/external"
mkdir -p "$OUT_DIR"

log(){ echo "[download] $1"; }

# 1) Primary 5G dataset repo
if [ ! -d "$OUT_DIR/5GDatasets" ]; then
  log "Cloning DLTeamTUC/5GDatasets"
  git clone --depth 1 https://github.com/DLTeamTUC/5GDatasets.git "$OUT_DIR/5GDatasets"
else
  log "5GDatasets already present; skipping clone"
fi

# 2) 5GC PFCP IDS (smaller balanced subsets for quick start)
log "Downloading PFCP balanced datasets"
curl -L --fail -o "$OUT_DIR/Balanced_PFCP_APP_Layer.zip" \
  "https://zenodo.org/records/7888347/files/Balanced%20PFCP%20APP%20Layer.zip?download=1"
curl -L --fail -o "$OUT_DIR/Balanced_TCP_IP_Layer.zip" \
  "https://zenodo.org/records/7888347/files/Balanced%20TCP-IP%20Layer.zip?download=1"

# 3) NCSRD 5G DDoS (mini tabular for manageable size)
log "Downloading NCSRD mini tabular CSV"
curl -L --fail -o "$OUT_DIR/amari_ue_data_mini_tabular.csv" \
  "https://zenodo.org/records/13900057/files/amari_ue_data_mini_tabular.csv?download=1"

# 4) Optional 5G CVE (small)
log "Downloading 5G CVE CSV"
curl -L --fail -o "$OUT_DIR/DatasetCVE5G_2014-2024.csv" \
  "https://zenodo.org/records/16736495/files/DatasetCVE5G_2014-2024.csv?download=1"

log "Done. Files saved in $OUT_DIR"
