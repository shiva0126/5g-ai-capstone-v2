from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    app_name: str
    api1_base_url: str
    api1_predict_path: str
    request_timeout_seconds: float
    runs_dir: Path
    raw_dir: Path
    uploads_dir: Path
    db_path: Path


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    repo_root = Path(__file__).resolve().parents[2]
    runs_dir = Path(os.getenv("API2_RUNS_DIR", repo_root / "data" / "runs"))
    raw_dir = Path(os.getenv("API2_RAW_DIR", repo_root / "data" / "raw"))
    uploads_dir = Path(os.getenv("API2_UPLOADS_DIR", repo_root / "data" / "uploads"))
    db_path = Path(os.getenv("API2_DB_PATH", repo_root / "data" / "api2.db"))

    return Settings(
        app_name=os.getenv("API2_APP_NAME", "5G Orchestration API-2"),
        api1_base_url=os.getenv("API1_BASE_URL", "http://127.0.0.1:8001"),
        api1_predict_path=os.getenv("API1_PREDICT_PATH", "/predict_csv"),
        request_timeout_seconds=float(os.getenv("API2_TIMEOUT_SECONDS", "3600")),
        runs_dir=runs_dir,
        raw_dir=raw_dir,
        uploads_dir=uploads_dir,
        db_path=db_path,
    )
