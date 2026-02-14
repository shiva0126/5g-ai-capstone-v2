from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse


router = APIRouter(prefix="/evidence", tags=["evidence"])


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[3]


@router.get("/training_runs")
async def list_training_runs(limit: int = 50) -> dict:
    """
    Lists persisted training runs produced by scripts/train_and_log.py
    under models/logs/*.json and their associated .log files.
    """
    root = _repo_root()
    logs_dir = root / "models" / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)

    items = []
    for meta_path in sorted(logs_dir.glob("train_*.json"), key=lambda p: p.stat().st_mtime, reverse=True)[: max(1, int(limit))]:
        try:
            meta = meta_path.read_text(encoding="utf-8")
        except Exception:
            continue

        run_id = meta_path.stem.replace("train_", "")
        log_path = logs_dir / f"train_{run_id}.log"
        items.append(
            {
                "run_id": run_id,
                "meta_path": str(meta_path),
                "log_path": str(log_path) if log_path.exists() else None,
                "meta_json": meta,
                "meta_mtime": meta_path.stat().st_mtime,
            }
        )

    return {"runs": items}


@router.get("/training_runs/{run_id}/log")
async def download_training_log(run_id: str) -> FileResponse:
    root = _repo_root()
    logs_dir = root / "models" / "logs"
    path = logs_dir / f"train_{run_id}.log"
    if not path.exists():
        raise HTTPException(status_code=404, detail="Training log not found")
    return FileResponse(str(path), media_type="text/plain", filename=path.name)


@router.get("/training_runs/{run_id}/meta")
async def download_training_meta(run_id: str) -> FileResponse:
    root = _repo_root()
    logs_dir = root / "models" / "logs"
    path = logs_dir / f"train_{run_id}.json"
    if not path.exists():
        raise HTTPException(status_code=404, detail="Training meta not found")
    return FileResponse(str(path), media_type="application/json", filename=path.name)

@router.get("/jobs/{job_id}/log")
async def download_job_evidence_log(job_id: str) -> FileResponse:
    root = _repo_root()
    logs_dir = root / "models" / "logs"
    path = logs_dir / f"job_{job_id}.log"
    if not path.exists():
        raise HTTPException(status_code=404, detail="Job evidence log not found")
    return FileResponse(str(path), media_type="text/plain", filename=path.name)

@router.get("/jobs/{job_id}/meta")
async def download_job_evidence_meta(job_id: str) -> FileResponse:
    root = _repo_root()
    logs_dir = root / "models" / "logs"
    path = logs_dir / f"job_{job_id}.json"
    if not path.exists():
        raise HTTPException(status_code=404, detail="Job evidence meta not found")
    return FileResponse(str(path), media_type="application/json", filename=path.name)


@router.get("/training_report.md")
async def download_training_report_md() -> FileResponse:
    root = _repo_root()
    path = root / "models" / "zoo" / "TRAINING_REPORT.md"
    if not path.exists():
        raise HTTPException(status_code=404, detail="TRAINING_REPORT.md not found")
    return FileResponse(str(path), media_type="text/markdown", filename=path.name)


@router.get("/training_report.json")
async def download_training_report_json() -> FileResponse:
    root = _repo_root()
    path = root / "models" / "zoo" / "TRAINING_REPORT.json"
    if not path.exists():
        raise HTTPException(status_code=404, detail="TRAINING_REPORT.json not found")
    return FileResponse(str(path), media_type="application/json", filename=path.name)
