from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

import sqlite3


@dataclass(frozen=True)
class DatasetRow:
    dataset_id: int
    path: str
    filename: str
    sha256: str
    bytes: int
    created_at: str


def _sha256_file(path: Path) -> tuple[str, int]:
    h = hashlib.sha256()
    total = 0
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            total += len(chunk)
            h.update(chunk)
    return h.hexdigest(), total


class DatasetStore:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def count(self) -> int:
        row = self._conn.execute("SELECT COUNT(1) AS n FROM datasets").fetchone()
        return int(dict(row)["n"]) if row else 0

    def upsert_dataset(self, path: Path) -> DatasetRow:
        path = path.resolve()
        if not path.exists() or not path.is_file():
            raise FileNotFoundError(str(path))

        sha, size = _sha256_file(path)
        created_at = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        filename = path.name

        self._conn.execute(
            """
            INSERT INTO datasets (path, filename, sha256, bytes, created_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(path) DO UPDATE SET
              filename=excluded.filename,
              sha256=excluded.sha256,
              bytes=excluded.bytes
            """,
            (str(path), filename, sha, int(size), created_at),
        )
        self._conn.commit()

        row = self._conn.execute(
            "SELECT dataset_id, path, filename, sha256, bytes, created_at FROM datasets WHERE path=?",
            (str(path),),
        ).fetchone()
        assert row is not None
        return DatasetRow(**dict(row))

    def get_dataset(self, dataset_id: int) -> DatasetRow | None:
        row = self._conn.execute(
            "SELECT dataset_id, path, filename, sha256, bytes, created_at FROM datasets WHERE dataset_id=?",
            (int(dataset_id),),
        ).fetchone()
        return DatasetRow(**dict(row)) if row else None

    def list_datasets(self, limit: int = 200) -> list[DatasetRow]:
        rows = self._conn.execute(
            "SELECT dataset_id, path, filename, sha256, bytes, created_at FROM datasets ORDER BY dataset_id DESC LIMIT ?",
            (int(limit),),
        ).fetchall()
        return [DatasetRow(**dict(r)) for r in rows]

    def scan_and_register(
        self,
        root: Path,
        *,
        max_files: int = 5000,
    ) -> Iterable[DatasetRow]:
        root = root.resolve()
        count = 0
        for dirpath, _, filenames in os.walk(root):
            for name in filenames:
                if not name.lower().endswith(".csv"):
                    continue
                path = Path(dirpath) / name
                yield self.upsert_dataset(path)
                count += 1
                if count >= max_files:
                    return
