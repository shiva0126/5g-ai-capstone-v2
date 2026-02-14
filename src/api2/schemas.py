from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str = "ok"
    service: str = "api2"


class RunReport(BaseModel):
    run_id: str
    created_at: datetime
    status: str
    source_filename: str
    stored_input_path: str | None = None
    api1_endpoint: str
    summary: dict[str, Any] = Field(default_factory=dict)
    api1_response: dict[str, Any] = Field(default_factory=dict)
    error: str | None = None


class RunCreateResponse(BaseModel):
    run_id: str
    created_at: datetime
    status: str
    summary: dict[str, Any] = Field(default_factory=dict)


class RunListItem(BaseModel):
    run_id: str
    created_at: datetime
    status: str
    source_filename: str
    summary: dict[str, Any] = Field(default_factory=dict)


class RunListResponse(BaseModel):
    runs: list[RunListItem]


class PathJobRequest(BaseModel):
    # Path to a CSV inside API-2's allowed raw directory (default: /app/data/raw).
    path: str
