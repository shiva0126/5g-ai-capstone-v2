from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from src.api2.dependencies import get_api1_client
from src.api2.services.api1_client import Api1Client, Api1RequestError

router = APIRouter(prefix="/api1", tags=["api1-proxy"])


@router.get("/health")
async def api1_health(api1_client: Api1Client = Depends(get_api1_client)) -> dict:
    try:
        return await api1_client.health()
    except Api1RequestError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.get("/models")
async def api1_models(api1_client: Api1Client = Depends(get_api1_client)) -> dict:
    try:
        return await api1_client.list_models()
    except Api1RequestError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post("/reload_models")
async def api1_reload_models(api1_client: Api1Client = Depends(get_api1_client)) -> dict:
    try:
        return await api1_client.reload_models()
    except Api1RequestError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

