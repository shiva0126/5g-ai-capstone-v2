from __future__ import annotations

from functools import lru_cache

from src.api2.config import get_settings
from src.api2.repositories.dataset_store import DatasetStore
from src.api2.repositories.run_store import RunStore
from src.api2.repositories.sqlite_db import connect, init_db
from src.api2.services.api1_client import Api1Client


def get_run_store() -> RunStore:
    settings = get_settings()
    return RunStore(settings.runs_dir, settings.uploads_dir)


@lru_cache(maxsize=1)
def _db_conn():
    settings = get_settings()
    conn = connect(settings.db_path)
    init_db(conn)
    return conn


def get_dataset_store() -> DatasetStore:
    return DatasetStore(_db_conn())


def get_api1_client() -> Api1Client:
    settings = get_settings()
    return Api1Client(
        base_url=settings.api1_base_url,
        predict_path=settings.api1_predict_path,
        timeout_seconds=settings.request_timeout_seconds,
    )
