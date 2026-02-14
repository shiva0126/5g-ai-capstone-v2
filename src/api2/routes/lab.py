from __future__ import annotations

import subprocess
import sys
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, HTTPException, Query

router = APIRouter(prefix="/lab", tags=["lab"])


@router.post("/generate_demo_csv")
async def generate_demo_csv(
    rows: int = Query(default=20000, ge=1000, le=2_000_000),
    seed: int = Query(default=42),
    benign_ratio: float = Query(default=0.55, ge=0.1, le=0.95),
) -> dict:
    repo_root = Path(__file__).resolve().parents[3]
    script = repo_root / "scripts" / "lab" / "generate_demo_dataset.py"
    out_dir = repo_root / "data" / "lab_exports"
    out_dir.mkdir(parents=True, exist_ok=True)

    stamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    out_path = out_dir / f"lab_demo_{stamp}.csv"

    cmd = [
        sys.executable,
        str(script),
        "--out",
        str(out_path),
        "--rows",
        str(rows),
        "--seed",
        str(seed),
        "--benign-ratio",
        str(benign_ratio),
    ]

    try:
        subprocess.run(cmd, cwd=str(repo_root), check=True, capture_output=True, text=True, timeout=1800)
    except subprocess.CalledProcessError as exc:
        raise HTTPException(status_code=500, detail={"message": "lab data generation failed", "stderr": exc.stderr[-2000:]}) from exc

    return {
        "status": "ok",
        "file": str(out_path),
        "rows": rows,
        "seed": seed,
        "benign_ratio": benign_ratio,
    }


@router.get("/exports")
async def list_exports() -> dict:
    repo_root = Path(__file__).resolve().parents[3]
    out_dir = repo_root / "data" / "lab_exports"
    out_dir.mkdir(parents=True, exist_ok=True)

    files = []
    for p in sorted(out_dir.glob("*.csv"), reverse=True):
        files.append(
            {
                "name": p.name,
                "path": str(p),
                "size_bytes": p.stat().st_size,
            }
        )

    return {"exports": files}
