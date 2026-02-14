from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


def main() -> None:
    ap = argparse.ArgumentParser(description="Build dataset + train zoo and save full logs for evidence.")
    ap.add_argument("--include-datasets", type=str, default="", help="Comma-separated dataset tags to include (empty = all public sources present).")
    ap.add_argument("--split", type=str, default="row", choices=["row", "group_file"])
    ap.add_argument("--max-labeled", type=int, default=120000)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    repo_root = Path(__file__).resolve().parents[1]
    logs_dir = repo_root / "models" / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    log_path = logs_dir / f"train_{stamp}.log"
    meta_path = logs_dir / f"train_{stamp}.json"

    raw_parquet = repo_root / "data" / "raw" / "master_dataset.parquet"

    cmd_build = [
        sys.executable,
        "src/pipeline/dataset_builder.py",
        "--external-dir",
        "data/external",
        "--out",
        str(raw_parquet),
    ]
    if args.include_datasets:
        cmd_build += ["--include-datasets", args.include_datasets]

    cmd_train = [
        sys.executable,
        "src/training/train_model_zoo.py",
        "--data",
        str(raw_parquet),
        "--out-dir",
        "models/zoo",
        "--max-labeled",
        str(int(args.max_labeled)),
        "--seed",
        str(int(args.seed)),
        "--split",
        str(args.split),
    ]

    cmd_report = [
        sys.executable,
        "scripts/export_training_report.py",
        "--registry",
        "models/zoo/registry.json",
        "--out-md",
        "models/zoo/TRAINING_REPORT.md",
        "--out-json",
        "models/zoo/TRAINING_REPORT.json",
    ]

    with log_path.open("w", encoding="utf-8") as log:
        log.write("=== BUILD ===\n")
        log.write(" ".join(cmd_build) + "\n\n")
        subprocess.run(cmd_build, cwd=str(repo_root), check=True, stdout=log, stderr=log, text=True)

        log.write("\n=== TRAIN ===\n")
        log.write(" ".join(cmd_train) + "\n\n")
        subprocess.run(cmd_train, cwd=str(repo_root), check=True, stdout=log, stderr=log, text=True)

        log.write("\n=== EXPORT REPORT ===\n")
        log.write(" ".join(cmd_report) + "\n\n")
        subprocess.run(cmd_report, cwd=str(repo_root), check=True, stdout=log, stderr=log, text=True)

    meta = {
        "timestamp_utc": stamp,
        "include_datasets": args.include_datasets,
        "split": args.split,
        "max_labeled": int(args.max_labeled),
        "seed": int(args.seed),
        "log_path": str(log_path),
        "report_md": str(repo_root / "models" / "zoo" / "TRAINING_REPORT.md"),
        "report_json": str(repo_root / "models" / "zoo" / "TRAINING_REPORT.json"),
    }
    meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()

