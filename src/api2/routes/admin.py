from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query

from src.api2.dependencies import get_api1_client
from src.api2.services.api1_client import Api1Client, Api1RequestError

router = APIRouter(prefix="/admin", tags=["admin"])


@router.post("/build_master_dataset")
async def build_master_dataset(
    external_dir: str = Query(default="data/external"),
    out: str = Query(default="data/raw/master_dataset.parquet"),
) -> dict:
    repo_root = Path(__file__).resolve().parents[3]
    script = repo_root / "src" / "pipeline" / "dataset_builder.py"
    ext_path = (repo_root / external_dir).resolve() if not Path(external_dir).is_absolute() else Path(external_dir).resolve()
    out_path = (repo_root / out).resolve() if not Path(out).is_absolute() else Path(out).resolve()

    cmd = [
        sys.executable,
        str(script),
        "--external-dir",
        str(ext_path),
        "--out",
        str(out_path),
    ]

    try:
        proc = subprocess.run(
            cmd,
            cwd=str(repo_root),
            capture_output=True,
            text=True,
            timeout=3600,
            check=True,
        )
    except subprocess.CalledProcessError as exc:
        raise HTTPException(
            status_code=500,
            detail={
                "message": "Dataset build failed",
                "stdout": exc.stdout[-4000:],
                "stderr": exc.stderr[-4000:],
            },
        ) from exc
    except subprocess.TimeoutExpired as exc:
        raise HTTPException(status_code=504, detail="Dataset build timed out") from exc

    return {"status": "ok", "external_dir": str(ext_path), "out": str(out_path), "stdout_tail": proc.stdout[-3000:]}


@router.post("/train_model_zoo")
async def train_model_zoo(
    max_labeled: int = Query(default=100000, ge=20000, le=500000),
    seed: int = Query(default=42),
    api1_client: Api1Client = Depends(get_api1_client),
) -> dict:
    repo_root = Path(__file__).resolve().parents[3]
    script = repo_root / "src" / "training" / "train_model_zoo.py"
    data_path = repo_root / "data" / "raw" / "master_dataset.parquet"
    out_dir = repo_root / "models" / "zoo"

    if not data_path.exists():
        raise HTTPException(status_code=400, detail=f"Dataset not found: {data_path}")

    cmd = [
        sys.executable,
        str(script),
        "--data",
        str(data_path),
        "--out-dir",
        str(out_dir),
        "--max-labeled",
        str(max_labeled),
        "--seed",
        str(seed),
    ]

    try:
        proc = subprocess.run(
            cmd,
            cwd=str(repo_root),
            capture_output=True,
            text=True,
            timeout=7200,
            check=True,
        )
    except subprocess.CalledProcessError as exc:
        raise HTTPException(
            status_code=500,
            detail={
                "message": "Training failed",
                "stdout": exc.stdout[-4000:],
                "stderr": exc.stderr[-4000:],
            },
        ) from exc
    except subprocess.TimeoutExpired as exc:
        raise HTTPException(status_code=504, detail="Training timed out") from exc

    reg_path = out_dir / "registry.json"
    if not reg_path.exists():
        raise HTTPException(status_code=500, detail="Training completed but registry.json was not found")

    registry = json.loads(reg_path.read_text(encoding="utf-8"))

    try:
        reload_info = await api1_client.reload_models()
    except Api1RequestError as exc:
        reload_info = {"status": "warning", "error": str(exc)}

    return {
        "status": "ok",
        "champion_model": registry.get("champion_model"),
        "models": [
            {
                "model_name": m.get("model_name"),
                "accuracy": m.get("accuracy"),
                "macro_f1": m.get("macro_f1"),
                "attack_recall": m.get("attack_recall"),
                "selection_score": m.get("selection_score"),
            }
            for m in registry.get("models", [])
        ],
        "api1_reload": reload_info,
        "stdout_tail": proc.stdout[-3000:],
    }
