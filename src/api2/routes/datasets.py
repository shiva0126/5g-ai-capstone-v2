from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException

from src.api2.config import get_settings
from src.api2.dependencies import get_dataset_store
from src.api2.repositories.dataset_store import DatasetStore

router = APIRouter(prefix="/datasets", tags=["datasets"])


@router.post("/scan")
async def scan_datasets(
    root: str = "data/external",
    max_files: int = 5000,
    store: DatasetStore = Depends(get_dataset_store),
):
    settings = get_settings()
    repo_root = Path(__file__).resolve().parents[3]
    target = (repo_root / root).resolve() if not Path(root).is_absolute() else Path(root).resolve()

    # Safety: restrict scan to within repo_root.
    try:
        target.relative_to(repo_root)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="root must be within the project directory") from exc

    if not target.exists() or not target.is_dir():
        raise HTTPException(status_code=400, detail=f"root '{target}' does not exist or is not a directory")

    registered = []
    for row in store.scan_and_register(target, max_files=max_files):
        registered.append(row.__dict__)

    return {
        "db_path": str(settings.db_path),
        "scanned_root": str(target),
        "registered": registered,
        "count": len(registered),
    }


@router.get("")
async def list_datasets(limit: int = 200, store: DatasetStore = Depends(get_dataset_store)):
    repo_root = Path(__file__).resolve().parents[3]
    out = []
    for d in store.list_datasets(limit=limit):
        item = d.__dict__.copy()
        try:
            item["relative_path"] = str(Path(d.path).resolve().relative_to(repo_root))
        except Exception:
            item["relative_path"] = None
        out.append(item)
    return {"datasets": out}


@router.get("/{dataset_id}")
async def get_dataset(dataset_id: int, store: DatasetStore = Depends(get_dataset_store)):
    row = store.get_dataset(dataset_id)
    if row is None:
        raise HTTPException(status_code=404, detail=f"Dataset '{dataset_id}' not found.")
    return row.__dict__
