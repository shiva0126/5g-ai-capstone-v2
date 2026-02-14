from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse

from src.api2.dependencies import get_api1_client, get_dataset_store, get_run_store
from src.api2.repositories.dataset_store import DatasetStore
from src.api2.repositories.run_store import RunStore
from src.api2.schemas import RunCreateResponse, RunListResponse, RunReport
from src.api2.services.api1_client import Api1Client, Api1RequestError

router = APIRouter(prefix="/runs", tags=["runs"])


def _extract_summary(payload: dict[str, Any]) -> dict[str, Any]:
    if "models" in payload and isinstance(payload.get("models"), dict):
        models = payload.get("models", {})
        return {
            "mode": "all",
            "champion_model": payload.get("champion_model"),
            "total_rows": payload.get("total_rows"),
            "model_count": len(models),
            "models": {
                k: {
                    "risk_score": v.get("risk_score"),
                    "malicious_rows": v.get("malicious_rows"),
                    "benign_rows": v.get("benign_rows"),
                    "accuracy": v.get("accuracy"),
                    "macro_f1": v.get("macro_f1"),
                    "attack_recall": v.get("attack_recall"),
                    "metrics": v.get("metrics", {}),
                }
                for k, v in models.items()
                if isinstance(v, dict)
            },
        }

    if isinstance(payload.get("summary"), dict):
        return payload["summary"]

    summary: dict[str, Any] = {}
    for key in (
        "model_name",
        "risk_score",
        "counts",
        "class_counts",
        "total_rows",
        "accuracy",
        "macro_f1",
        "attack_recall",
    ):
        if key in payload:
            summary[key] = payload[key]

    predictions = payload.get("predictions")
    if "total_rows" not in summary and isinstance(predictions, list):
        summary["total_rows"] = len(predictions)

    return summary


async def _forward_to_api1(
    *,
    file: UploadFile,
    mode: Literal["single", "all"],
    model: str | None,
    api1_client: Api1Client,
    kind: Literal["predict", "evaluate"],
) -> dict[str, Any]:
    await file.seek(0)

    if kind == "predict":
        if mode == "all":
            return await api1_client.predict_csv_all(
                file_obj=file.file,
                filename=file.filename,
                content_type=file.content_type,
                include_predictions=False,
            )
        return await api1_client.predict_csv(
            file_obj=file.file,
            filename=file.filename,
            content_type=file.content_type,
            model=model,
            include_predictions=False,
        )

    if mode == "all":
        return await api1_client.evaluate_csv_all(
            file_obj=file.file,
            filename=file.filename,
            content_type=file.content_type,
        )
    return await api1_client.evaluate_csv(
        file_obj=file.file,
        filename=file.filename,
        content_type=file.content_type,
        model=model,
    )


async def _create_run_common(
    *,
    file: UploadFile,
    mode: Literal["single", "all"],
    model: str | None,
    api1_client: Api1Client,
    run_store: RunStore,
    kind: Literal["predict", "evaluate"],
) -> RunCreateResponse:
    if not file.filename:
        raise HTTPException(status_code=400, detail="Uploaded file must include a filename.")
    if not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only .csv files are supported.")

    run_id = uuid4().hex
    created_at = datetime.now(timezone.utc)
    file.file.seek(0)
    stored_input = run_store.save_input_stream(run_id, file.filename, file.file)
    file.file.seek(0)

    try:
        api1_response = await _forward_to_api1(
            file=file,
            mode=mode,
            model=model,
            api1_client=api1_client,
            kind=kind,
        )

        run_report = RunReport(
            run_id=run_id,
            created_at=created_at,
            status="completed",
            source_filename=file.filename,
            stored_input_path=str(stored_input),
            api1_endpoint=api1_client.endpoint,
            summary={"kind": kind, **_extract_summary(api1_response)},
            api1_response=api1_response,
        )
    except Api1RequestError as exc:
        run_report = RunReport(
            run_id=run_id,
            created_at=created_at,
            status="failed",
            source_filename=file.filename,
            stored_input_path=str(stored_input),
            api1_endpoint=api1_client.endpoint,
            summary={"kind": kind, "mode": mode, "model": model},
            api1_response={},
            error=str(exc),
        )
        run_store.save_report(run_report)
        raise HTTPException(
            status_code=502,
            detail={
                "message": f"Failed to {kind} via API-1.",
                "run_id": run_id,
                "error": str(exc),
            },
        ) from exc

    run_store.save_report(run_report)
    return RunCreateResponse(
        run_id=run_report.run_id,
        created_at=run_report.created_at,
        status=run_report.status,
        summary=run_report.summary,
    )


@router.post("", response_model=RunCreateResponse, status_code=status.HTTP_201_CREATED)
async def create_run(
    file: UploadFile = File(...),
    mode: Literal["single", "all"] = Query(default="single"),
    model: str | None = Query(default=None, description="Model name for single mode"),
    api1_client: Api1Client = Depends(get_api1_client),
    run_store: RunStore = Depends(get_run_store),
) -> RunCreateResponse:
    return await _create_run_common(
        file=file,
        mode=mode,
        model=model,
        api1_client=api1_client,
        run_store=run_store,
        kind="predict",
    )


@router.post("/evaluate", response_model=RunCreateResponse, status_code=status.HTTP_201_CREATED)
async def evaluate_run(
    file: UploadFile = File(...),
    mode: Literal["single", "all"] = Query(default="single"),
    model: str | None = Query(default=None, description="Model name for single mode"),
    api1_client: Api1Client = Depends(get_api1_client),
    run_store: RunStore = Depends(get_run_store),
) -> RunCreateResponse:
    return await _create_run_common(
        file=file,
        mode=mode,
        model=model,
        api1_client=api1_client,
        run_store=run_store,
        kind="evaluate",
    )


@router.get("", response_model=RunListResponse)
async def list_runs(run_store: RunStore = Depends(get_run_store)) -> RunListResponse:
    return RunListResponse(runs=run_store.list_runs())


@router.get("/{run_id}", response_model=RunReport)
async def get_run(run_id: str, run_store: RunStore = Depends(get_run_store)) -> RunReport:
    report = run_store.load_report(run_id)
    if report is None:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found.")
    return report


@router.get("/{run_id}/report")
async def download_run_report(run_id: str, run_store: RunStore = Depends(get_run_store)) -> FileResponse:
    report_path = run_store.report_path(run_id)
    if not report_path.exists():
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found.")

    return FileResponse(
        path=str(report_path),
        media_type="application/json",
        filename=f"{run_id}.json",
    )


@router.get("/{run_id}/input")
async def download_run_input(run_id: str, run_store: RunStore = Depends(get_run_store)) -> FileResponse:
    report = run_store.load_report(run_id)
    if report is None:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found.")
    if not report.stored_input_path:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' has no stored input.")

    input_path = Path(report.stored_input_path)
    if not input_path.exists():
        raise HTTPException(status_code=404, detail=f"Stored input for run '{run_id}' not found on disk.")

    return FileResponse(
        path=str(input_path),
        media_type="text/csv",
        filename=Path(report.source_filename).name or f"{run_id}.csv",
    )


@router.post("/from_dataset/{dataset_id}", response_model=RunCreateResponse, status_code=status.HTTP_201_CREATED)
async def create_run_from_dataset(
    dataset_id: int,
    mode: Literal["single", "all"] = Query(default="single"),
    model: str | None = Query(default=None, description="Model name for single mode"),
    api1_client: Api1Client = Depends(get_api1_client),
    run_store: RunStore = Depends(get_run_store),
    dataset_store: DatasetStore = Depends(get_dataset_store),
) -> RunCreateResponse:
    ds = dataset_store.get_dataset(dataset_id)
    if ds is None:
        raise HTTPException(status_code=404, detail=f"Dataset '{dataset_id}' not found.")

    csv_path = Path(ds.path)
    if not csv_path.exists():
        raise HTTPException(status_code=404, detail=f"Dataset file not found on disk: {ds.path}")
    if not csv_path.name.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only .csv datasets are supported.")

    run_id = uuid4().hex
    created_at = datetime.now(timezone.utc)
    stored_input = run_store.save_input_stream(run_id, csv_path.name, csv_path.open("rb"))

    try:
        with csv_path.open("rb") as f:
            if mode == "all":
                api1_response = await api1_client.predict_csv_all(
                    file_obj=f,
                    filename=csv_path.name,
                    content_type="text/csv",
                    include_predictions=False,
                )
            else:
                api1_response = await api1_client.predict_csv(
                    file_obj=f,
                    filename=csv_path.name,
                    content_type="text/csv",
                    model=model,
                    include_predictions=False,
                )
        run_report = RunReport(
            run_id=run_id,
            created_at=created_at,
            status="completed",
            source_filename=csv_path.name,
            stored_input_path=str(stored_input),
            api1_endpoint=api1_client.endpoint,
            summary={"kind": "predict", **_extract_summary(api1_response)},
            api1_response=api1_response,
        )
    except Api1RequestError as exc:
        run_report = RunReport(
            run_id=run_id,
            created_at=created_at,
            status="failed",
            source_filename=csv_path.name,
            stored_input_path=str(stored_input),
            api1_endpoint=api1_client.endpoint,
            summary={"kind": "predict", "mode": mode, "model": model, "dataset_id": dataset_id},
            api1_response={},
            error=str(exc),
        )
        run_store.save_report(run_report)
        raise HTTPException(
            status_code=502,
            detail={"message": "Failed to predict via API-1.", "run_id": run_id, "error": str(exc)},
        ) from exc

    run_store.save_report(run_report)
    return RunCreateResponse(run_id=run_id, created_at=created_at, status=run_report.status, summary=run_report.summary)


@router.post("/evaluate/from_dataset/{dataset_id}", response_model=RunCreateResponse, status_code=status.HTTP_201_CREATED)
async def evaluate_run_from_dataset(
    dataset_id: int,
    mode: Literal["single", "all"] = Query(default="single"),
    model: str | None = Query(default=None, description="Model name for single mode"),
    api1_client: Api1Client = Depends(get_api1_client),
    run_store: RunStore = Depends(get_run_store),
    dataset_store: DatasetStore = Depends(get_dataset_store),
) -> RunCreateResponse:
    ds = dataset_store.get_dataset(dataset_id)
    if ds is None:
        raise HTTPException(status_code=404, detail=f"Dataset '{dataset_id}' not found.")

    csv_path = Path(ds.path)
    if not csv_path.exists():
        raise HTTPException(status_code=404, detail=f"Dataset file not found on disk: {ds.path}")
    if not csv_path.name.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only .csv datasets are supported.")

    run_id = uuid4().hex
    created_at = datetime.now(timezone.utc)
    stored_input = run_store.save_input_stream(run_id, csv_path.name, csv_path.open("rb"))

    try:
        with csv_path.open("rb") as f:
            if mode == "all":
                api1_response = await api1_client.evaluate_csv_all(
                    file_obj=f,
                    filename=csv_path.name,
                    content_type="text/csv",
                )
            else:
                api1_response = await api1_client.evaluate_csv(
                    file_obj=f,
                    filename=csv_path.name,
                    content_type="text/csv",
                    model=model,
                )
        run_report = RunReport(
            run_id=run_id,
            created_at=created_at,
            status="completed",
            source_filename=csv_path.name,
            stored_input_path=str(stored_input),
            api1_endpoint=api1_client.endpoint,
            summary={"kind": "evaluate", **_extract_summary(api1_response)},
            api1_response=api1_response,
        )
    except Api1RequestError as exc:
        run_report = RunReport(
            run_id=run_id,
            created_at=created_at,
            status="failed",
            source_filename=csv_path.name,
            stored_input_path=str(stored_input),
            api1_endpoint=api1_client.endpoint,
            summary={"kind": "evaluate", "mode": mode, "model": model, "dataset_id": dataset_id},
            api1_response={},
            error=str(exc),
        )
        run_store.save_report(run_report)
        raise HTTPException(
            status_code=502,
            detail={"message": "Failed to evaluate via API-1.", "run_id": run_id, "error": str(exc)},
        ) from exc

    run_store.save_report(run_report)
    return RunCreateResponse(run_id=run_id, created_at=created_at, status=run_report.status, summary=run_report.summary)
