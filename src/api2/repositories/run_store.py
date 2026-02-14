from __future__ import annotations

import json
import re
from pathlib import Path
from typing import BinaryIO

from src.api2.schemas import RunListItem, RunReport


class RunStore:
    def __init__(self, runs_dir: Path, uploads_dir: Path) -> None:
        self._runs_dir = runs_dir
        self._runs_dir.mkdir(parents=True, exist_ok=True)
        self._uploads_dir = uploads_dir
        self._uploads_dir.mkdir(parents=True, exist_ok=True)

    @property
    def runs_dir(self) -> Path:
        return self._runs_dir

    @property
    def uploads_dir(self) -> Path:
        return self._uploads_dir

    def report_path(self, run_id: str) -> Path:
        return self._runs_dir / f"{run_id}.json"

    def input_path(self, run_id: str, source_filename: str) -> Path:
        safe = Path(source_filename).name
        safe = re.sub(r"[^A-Za-z0-9._-]+", "_", safe).strip("._")
        if not safe:
            safe = "input.csv"
        if not safe.lower().endswith(".csv"):
            safe = f"{safe}.csv"
        return self._uploads_dir / f"{run_id}__{safe}"

    def save_input(self, run_id: str, source_filename: str, content: bytes) -> Path:
        path = self.input_path(run_id, source_filename)
        path.write_bytes(content)
        return path

    def save_input_stream(self, run_id: str, source_filename: str, file_obj: BinaryIO) -> Path:
        path = self.input_path(run_id, source_filename)
        with path.open("wb") as out:
            while True:
                chunk = file_obj.read(1024 * 1024)
                if not chunk:
                    break
                out.write(chunk)
        return path

    def save_report(self, report: RunReport) -> Path:
        path = self.report_path(report.run_id)
        path.write_text(report.model_dump_json(indent=2), encoding="utf-8")
        return path

    def load_report(self, run_id: str) -> RunReport | None:
        path = self.report_path(run_id)
        if not path.exists():
            return None

        data = json.loads(path.read_text(encoding="utf-8"))
        return RunReport.model_validate(data)

    def list_runs(self) -> list[RunListItem]:
        runs: list[RunListItem] = []
        for json_path in self._runs_dir.glob("*.json"):
            try:
                report_data = json.loads(json_path.read_text(encoding="utf-8"))
                report = RunReport.model_validate(report_data)
            except (json.JSONDecodeError, ValueError):
                continue

            runs.append(
                RunListItem(
                    run_id=report.run_id,
                    created_at=report.created_at,
                    status=report.status,
                    source_filename=report.source_filename,
                    summary=report.summary,
                )
            )

        runs.sort(key=lambda item: item.created_at, reverse=True)
        return runs
