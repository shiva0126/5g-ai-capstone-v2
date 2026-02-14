from __future__ import annotations

import tempfile
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from pydantic import BaseModel

from src.api2.config import get_settings
from src.api2.dependencies import get_api1_client, get_dataset_store
from src.api2.repositories.dataset_store import DatasetStore
from src.api2.services.api1_client import Api1Client, Api1RequestError
from src.api2.services.job_manager import get_job_manager

router = APIRouter(prefix="/jobs", tags=["jobs"])


def _save_upload_to_temp(file: UploadFile) -> Path:
    suffix = Path(file.filename or "upload.csv").suffix or ".csv"
    tmp = tempfile.NamedTemporaryFile(prefix="api2_upload_", suffix=suffix, delete=False)
    try:
        file.file.seek(0)
        while True:
            chunk = file.file.read(1024 * 1024)
            if not chunk:
                break
            tmp.write(chunk)
    finally:
        tmp.close()
    return Path(tmp.name)


class PathRequest(BaseModel):
    # Path relative to API-2 raw dir OR absolute path under raw dir.
    path: str


def _resolve_raw_csv(path_str: str, raw_dir: Path) -> Path:
    # Allow either absolute path under raw_dir, or relative path inside raw_dir.
    p = Path(path_str)
    if not p.is_absolute():
        p = raw_dir / p
    try:
        p = p.resolve(strict=True)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=f"CSV not found: {path_str}") from exc

    raw_dir_resolved = raw_dir.resolve()
    if raw_dir_resolved not in p.parents and p != raw_dir_resolved:
        raise HTTPException(status_code=400, detail="Path must be inside API-2 raw directory")
    if not p.name.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only .csv paths are supported")
    return p


@router.post("/train_model_zoo")
async def submit_train_model_zoo(
    max_labeled: int = Query(default=100000, ge=20000, le=500000),
    seed: int = Query(default=42),
) -> dict:
    repo_root = Path(__file__).resolve().parents[3]
    jm = get_job_manager()
    job_id = jm.submit_train_model_zoo(repo_root=repo_root, max_labeled=max_labeled, seed=seed)
    return {"status": "accepted", "job_id": job_id}


@router.post("/build_master_dataset")
async def submit_build_master_dataset(
    external_dir: str = Query(default="data/external"),
    out: str = Query(default="data/raw/master_dataset.parquet"),
) -> dict:
    repo_root = Path(__file__).resolve().parents[3]
    jm = get_job_manager()
    job_id = jm.submit_build_master_dataset(
        repo_root=repo_root,
        external_dir=(repo_root / external_dir).resolve() if not Path(external_dir).is_absolute() else Path(external_dir).resolve(),
        out_path=(repo_root / out).resolve() if not Path(out).is_absolute() else Path(out).resolve(),
    )
    return {"status": "accepted", "job_id": job_id}


@router.post("/retrain_pipeline")
async def submit_retrain_pipeline(
    external_dir: str = Query(default="data/external"),
    out: str = Query(default="data/raw/master_dataset.parquet"),
    max_labeled: int = Query(default=100000, ge=20000, le=500000),
    seed: int = Query(default=42),
    include_datasets: str = Query(default="", description="Comma-separated dataset tags from dataset_builder (e.g. 5GDatasets,Balanced_PFCP_APP_Layer.zip)"),
    split: str = Query(default="row", pattern="^(row|group_file)$"),
) -> dict:
    repo_root = Path(__file__).resolve().parents[3]
    jm = get_job_manager()
    job_id = jm.submit_retrain_pipeline(
        repo_root=repo_root,
        external_dir=(repo_root / external_dir).resolve() if not Path(external_dir).is_absolute() else Path(external_dir).resolve(),
        out_path=(repo_root / out).resolve() if not Path(out).is_absolute() else Path(out).resolve(),
        max_labeled=max_labeled,
        seed=seed,
        include_datasets=include_datasets.strip() or None,
        split=split,
    )
    return {"status": "accepted", "job_id": job_id}


@router.post("/predict")
async def submit_predict_job(
    file: UploadFile = File(...),
    mode: str = Query(default="single", pattern="^(single|all)$"),
    model: str | None = Query(default=None),
) -> dict:
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only .csv files are supported")

    settings = get_settings()
    temp_path = _save_upload_to_temp(file)

    jm = get_job_manager()
    job_id = jm.submit_api1_run_job(
        kind="predict",
        mode=mode,
        model=model,
        file_path=temp_path,
        delete_file=True,
        source_filename=file.filename,
        content_type=file.content_type,
        api1_base_url=settings.api1_base_url,
        api1_predict_path=settings.api1_predict_path,
        timeout_seconds=settings.request_timeout_seconds,
        runs_dir=settings.runs_dir,
    )
    return {"status": "accepted", "job_id": job_id}


@router.post("/predict_path")
async def submit_predict_job_by_path(
    body: PathRequest,
    mode: str = Query(default="single", pattern="^(single|all)$"),
    model: str | None = Query(default=None),
) -> dict:
    settings = get_settings()
    csv_path = _resolve_raw_csv(body.path, settings.raw_dir)

    jm = get_job_manager()
    job_id = jm.submit_api1_run_job(
        kind="predict",
        mode=mode,
        model=model,
        file_path=csv_path,
        delete_file=False,
        source_filename=csv_path.name,
        content_type="text/csv",
        api1_base_url=settings.api1_base_url,
        api1_predict_path=settings.api1_predict_path,
        timeout_seconds=settings.request_timeout_seconds,
        runs_dir=settings.runs_dir,
    )
    return {"status": "accepted", "job_id": job_id}


@router.post("/predict_dataset/{dataset_id}")
async def submit_predict_job_by_dataset(
    dataset_id: int,
    mode: str = Query(default="single", pattern="^(single|all)$"),
    model: str | None = Query(default=None),
    dataset_store: DatasetStore = Depends(get_dataset_store),
) -> dict:
    settings = get_settings()
    ds = dataset_store.get_dataset(dataset_id)
    if ds is None:
        raise HTTPException(status_code=404, detail=f"Dataset '{dataset_id}' not found.")

    csv_path = Path(ds.path)
    if not csv_path.exists():
        raise HTTPException(status_code=404, detail=f"Dataset file not found on disk: {ds.path}")
    if not csv_path.name.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only .csv datasets are supported")

    jm = get_job_manager()
    job_id = jm.submit_api1_run_job(
        kind="predict",
        mode=mode,
        model=model,
        file_path=csv_path,
        delete_file=False,
        source_filename=csv_path.name,
        content_type="text/csv",
        api1_base_url=settings.api1_base_url,
        api1_predict_path=settings.api1_predict_path,
        timeout_seconds=settings.request_timeout_seconds,
        runs_dir=settings.runs_dir,
    )
    return {"status": "accepted", "job_id": job_id, "dataset_id": dataset_id}


@router.post("/evaluate")
async def submit_evaluate_job(
    file: UploadFile = File(...),
    mode: str = Query(default="single", pattern="^(single|all)$"),
    model: str | None = Query(default=None),
) -> dict:
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only .csv files are supported")

    settings = get_settings()
    temp_path = _save_upload_to_temp(file)

    jm = get_job_manager()
    job_id = jm.submit_api1_run_job(
        kind="evaluate",
        mode=mode,
        model=model,
        file_path=temp_path,
        delete_file=True,
        source_filename=file.filename,
        content_type=file.content_type,
        api1_base_url=settings.api1_base_url,
        api1_predict_path=settings.api1_predict_path,
        timeout_seconds=settings.request_timeout_seconds,
        runs_dir=settings.runs_dir,
    )
    return {"status": "accepted", "job_id": job_id}


@router.post("/evaluate_path")
async def submit_evaluate_job_by_path(
    body: PathRequest,
    mode: str = Query(default="single", pattern="^(single|all)$"),
    model: str | None = Query(default=None),
) -> dict:
    settings = get_settings()
    csv_path = _resolve_raw_csv(body.path, settings.raw_dir)

    jm = get_job_manager()
    job_id = jm.submit_api1_run_job(
        kind="evaluate",
        mode=mode,
        model=model,
        file_path=csv_path,
        delete_file=False,
        source_filename=csv_path.name,
        content_type="text/csv",
        api1_base_url=settings.api1_base_url,
        api1_predict_path=settings.api1_predict_path,
        timeout_seconds=settings.request_timeout_seconds,
        runs_dir=settings.runs_dir,
    )
    return {"status": "accepted", "job_id": job_id}


@router.post("/evaluate_dataset/{dataset_id}")
async def submit_evaluate_job_by_dataset(
    dataset_id: int,
    mode: str = Query(default="single", pattern="^(single|all)$"),
    model: str | None = Query(default=None),
    dataset_store: DatasetStore = Depends(get_dataset_store),
) -> dict:
    settings = get_settings()
    ds = dataset_store.get_dataset(dataset_id)
    if ds is None:
        raise HTTPException(status_code=404, detail=f"Dataset '{dataset_id}' not found.")

    csv_path = Path(ds.path)
    if not csv_path.exists():
        raise HTTPException(status_code=404, detail=f"Dataset file not found on disk: {ds.path}")
    if not csv_path.name.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only .csv datasets are supported")

    jm = get_job_manager()
    job_id = jm.submit_api1_run_job(
        kind="evaluate",
        mode=mode,
        model=model,
        file_path=csv_path,
        delete_file=False,
        source_filename=csv_path.name,
        content_type="text/csv",
        api1_base_url=settings.api1_base_url,
        api1_predict_path=settings.api1_predict_path,
        timeout_seconds=settings.request_timeout_seconds,
        runs_dir=settings.runs_dir,
    )
    return {"status": "accepted", "job_id": job_id, "dataset_id": dataset_id}


@router.get("")
async def list_jobs() -> dict:
    jm = get_job_manager()
    return {"jobs": jm.list_jobs()}


@router.get("/{job_id}")
async def get_job(job_id: str, api1_client: Api1Client = Depends(get_api1_client)) -> dict:
    jm = get_job_manager()
    job = jm.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found")

    if job.get("job_type") in {"train_model_zoo", "retrain_pipeline"} and job.get("status") == "completed" and not job.get("result", {}).get("api1_reloaded"):
        try:
            reload_info = await api1_client.reload_models()
            job["result"]["api1_reloaded"] = True
            job["result"]["api1_reload"] = reload_info
        except Api1RequestError as exc:
            job["result"]["api1_reloaded"] = False
            job["result"]["api1_reload_error"] = str(exc)

    return job
