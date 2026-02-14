from __future__ import annotations

import json
import sqlite3
import subprocess
import sys
import threading
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

from src.api2.config import get_settings
from src.api2.repositories.sqlite_db import connect, init_db
from src.api2.schemas import RunReport


@dataclass
class Job:
    job_id: str
    job_type: str
    status: str
    created_at: str
    started_at: str | None = None
    finished_at: str | None = None
    progress: float = 0.0
    message: str = "queued"
    stage: str = "queued"
    bytes_total: int | None = None
    bytes_done: int = 0
    eta_seconds: float | None = None
    params: dict[str, Any] = field(default_factory=dict)
    stdout_tail: str = ""
    stderr_tail: str = ""
    result: dict[str, Any] = field(default_factory=dict)


class _ProgressFile:
    def __init__(self, file_obj, total_bytes: int, on_progress) -> None:
        self._f = file_obj
        self._total = max(int(total_bytes), 1)
        self._done = 0
        self._on_progress = on_progress

    def read(self, n: int = -1):
        data = self._f.read(n)
        if data:
            self._done += len(data)
            self._on_progress(self._done, self._total)
        return data

    def __getattr__(self, name: str):
        return getattr(self._f, name)


class JobManager:
    def __init__(self) -> None:
        self._jobs: dict[str, Job] = {}
        self._lock = threading.Lock()
        self._conn = self._init_conn()
        self._load_from_db()

    @staticmethod
    def _init_conn() -> sqlite3.Connection:
        settings = get_settings()
        conn = connect(settings.db_path)
        init_db(conn)
        return conn

    def _load_from_db(self) -> None:
        try:
            rows = self._conn.execute(
                """
                SELECT job_id, job_type, status, created_at, started_at, finished_at, progress,
                       message, stage, bytes_total, bytes_done, eta_seconds, params_json,
                       stdout_tail, stderr_tail, result_json
                FROM jobs
                ORDER BY created_at DESC
                LIMIT 500
                """
            ).fetchall()
        except Exception:
            return

        for r in rows:
            try:
                params = json.loads(r["params_json"] or "{}")
                result = json.loads(r["result_json"] or "{}")
            except Exception:
                params, result = {}, {}
            job = Job(
                job_id=r["job_id"],
                job_type=r["job_type"],
                status=r["status"],
                created_at=r["created_at"],
                started_at=r["started_at"],
                finished_at=r["finished_at"],
                progress=float(r["progress"] or 0.0),
                message=r["message"] or "",
                stage=r["stage"] or "",
                bytes_total=r["bytes_total"],
                bytes_done=int(r["bytes_done"] or 0),
                eta_seconds=r["eta_seconds"],
                params=params if isinstance(params, dict) else {},
                stdout_tail=r["stdout_tail"] or "",
                stderr_tail=r["stderr_tail"] or "",
                result=result if isinstance(result, dict) else {},
            )
            self._jobs[job.job_id] = job

    def _persist(self, job: Job) -> None:
        try:
            self._conn.execute(
                """
                INSERT INTO jobs (
                  job_id, job_type, status, created_at, started_at, finished_at, progress,
                  message, stage, bytes_total, bytes_done, eta_seconds, params_json,
                  stdout_tail, stderr_tail, result_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(job_id) DO UPDATE SET
                  job_type=excluded.job_type,
                  status=excluded.status,
                  started_at=excluded.started_at,
                  finished_at=excluded.finished_at,
                  progress=excluded.progress,
                  message=excluded.message,
                  stage=excluded.stage,
                  bytes_total=excluded.bytes_total,
                  bytes_done=excluded.bytes_done,
                  eta_seconds=excluded.eta_seconds,
                  params_json=excluded.params_json,
                  stdout_tail=excluded.stdout_tail,
                  stderr_tail=excluded.stderr_tail,
                  result_json=excluded.result_json
                """,
                (
                    job.job_id,
                    job.job_type,
                    job.status,
                    job.created_at,
                    job.started_at,
                    job.finished_at,
                    float(job.progress),
                    job.message,
                    job.stage,
                    job.bytes_total,
                    int(job.bytes_done),
                    job.eta_seconds,
                    json.dumps(job.params or {}),
                    job.stdout_tail,
                    job.stderr_tail,
                    json.dumps(job.result or {}),
                ),
            )
            self._conn.commit()
        except Exception:
            # Best-effort persistence; keep API responsive even if DB write fails.
            pass

    def list_jobs(self) -> list[dict[str, Any]]:
        with self._lock:
            vals = list(self._jobs.values())
        vals.sort(key=lambda j: j.created_at, reverse=True)
        return [j.__dict__.copy() for j in vals]

    def get_job(self, job_id: str) -> dict[str, Any] | None:
        with self._lock:
            j = self._jobs.get(job_id)
            return j.__dict__.copy() if j else None

    def _update(self, job_id: str, **kwargs: Any) -> None:
        with self._lock:
            job = self._jobs.get(job_id)
            if not job:
                return
            for k, v in kwargs.items():
                setattr(job, k, v)
            self._persist(job)

    def submit_train_model_zoo(self, *, repo_root: Path, max_labeled: int, seed: int) -> str:
        job_id = uuid.uuid4().hex
        now = datetime.now(timezone.utc).isoformat()
        job = Job(
            job_id=job_id,
            job_type="train_model_zoo",
            status="queued",
            created_at=now,
            params={"max_labeled": max_labeled, "seed": seed},
        )
        with self._lock:
            self._jobs[job_id] = job
            self._persist(job)

        t = threading.Thread(
            target=self._run_train_model_zoo,
            kwargs={"job_id": job_id, "repo_root": repo_root, "max_labeled": max_labeled, "seed": seed},
            daemon=True,
        )
        t.start()
        return job_id

    def submit_build_master_dataset(self, *, repo_root: Path, external_dir: Path, out_path: Path) -> str:
        job_id = uuid.uuid4().hex
        now = datetime.now(timezone.utc).isoformat()
        job = Job(
            job_id=job_id,
            job_type="build_master_dataset",
            status="queued",
            created_at=now,
            params={"external_dir": str(external_dir), "out": str(out_path)},
        )
        with self._lock:
            self._jobs[job_id] = job
            self._persist(job)

        t = threading.Thread(
            target=self._run_build_master_dataset,
            kwargs={"job_id": job_id, "repo_root": repo_root, "external_dir": external_dir, "out_path": out_path},
            daemon=True,
        )
        t.start()
        return job_id

    def submit_api1_run_job(
        self,
        *,
        kind: str,
        mode: str,
        model: str | None,
        file_path: Path,
        delete_file: bool,
        source_filename: str,
        content_type: str | None,
        api1_base_url: str,
        api1_predict_path: str,
        timeout_seconds: float,
        runs_dir: Path,
    ) -> str:
        job_id = uuid.uuid4().hex
        now = datetime.now(timezone.utc).isoformat()
        job = Job(
            job_id=job_id,
            job_type=f"{kind}_{mode}",
            status="queued",
            created_at=now,
            params={"kind": kind, "mode": mode, "model": model, "source_filename": source_filename},
            progress=0.0,
            message="queued",
        )
        with self._lock:
            self._jobs[job_id] = job
            self._persist(job)

        t = threading.Thread(
            target=self._run_api1_job,
            kwargs={
                "job_id": job_id,
                "kind": kind,
                "mode": mode,
                "model": model,
                "file_path": file_path,
                "delete_file": delete_file,
                "source_filename": source_filename,
                "content_type": content_type,
                "api1_base_url": api1_base_url,
                "api1_predict_path": api1_predict_path,
                "timeout_seconds": timeout_seconds,
                "runs_dir": runs_dir,
            },
            daemon=True,
        )
        t.start()
        return job_id

    def submit_retrain_pipeline(
        self,
        *,
        repo_root: Path,
        external_dir: Path,
        out_path: Path,
        max_labeled: int,
        seed: int,
        include_datasets: str | None = None,
        split: str = "row",
    ) -> str:
        job_id = uuid.uuid4().hex
        now = datetime.now(timezone.utc).isoformat()
        job = Job(
            job_id=job_id,
            job_type="retrain_pipeline",
            status="queued",
            created_at=now,
            params={
                "external_dir": str(external_dir),
                "out": str(out_path),
                "max_labeled": max_labeled,
                "seed": seed,
                "include_datasets": include_datasets,
                "split": split,
            },
            message="queued",
            stage="queued",
            progress=0.0,
        )
        with self._lock:
            self._jobs[job_id] = job
            self._persist(job)

        t = threading.Thread(
            target=self._run_retrain_pipeline,
            kwargs={
                "job_id": job_id,
                "repo_root": repo_root,
                "external_dir": external_dir,
                "out_path": out_path,
                "max_labeled": max_labeled,
                "seed": seed,
                "include_datasets": include_datasets,
                "split": split,
            },
            daemon=True,
        )
        t.start()
        return job_id

    @staticmethod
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
                    }
                    for k, v in models.items()
                    if isinstance(v, dict)
                },
            }

        summary: dict[str, Any] = {}
        for key in ("model_name", "risk_score", "class_counts", "total_rows", "accuracy", "macro_f1", "attack_recall"):
            if key in payload:
                summary[key] = payload[key]
        return summary

    def _run_api1_job(
        self,
        *,
        job_id: str,
        kind: str,
        mode: str,
        model: str | None,
        file_path: Path,
        delete_file: bool,
        source_filename: str,
        content_type: str | None,
        api1_base_url: str,
        api1_predict_path: str,
        timeout_seconds: float,
        runs_dir: Path,
    ) -> None:
        started = datetime.now(timezone.utc)
        self._update(job_id, status="running", started_at=started.isoformat(), progress=0.05, message="preparing", stage="preparing")

        run_id = uuid.uuid4().hex
        created_at = datetime.now(timezone.utc)
        runs_dir.mkdir(parents=True, exist_ok=True)

        if kind == "predict":
            if mode == "all":
                endpoint = f"{api1_base_url.rstrip('/')}/predict_csv_all"
                params = {"include_predictions": "false"}
            else:
                endpoint = f"{api1_base_url.rstrip('/')}{api1_predict_path}"
                params = {"include_predictions": "false"}
                if model:
                    params["model"] = model
        else:
            if mode == "all":
                endpoint = f"{api1_base_url.rstrip('/')}/evaluate_csv_all"
                params = None
            else:
                endpoint = f"{api1_base_url.rstrip('/')}/evaluate_csv"
                params = {"model": model} if model else None

        self._update(job_id, progress=0.20, message="sending to api1", stage="uploading")

        try:
            total_bytes = file_path.stat().st_size
            self._update(job_id, bytes_total=total_bytes, bytes_done=0, eta_seconds=None)

            def on_progress(done: int, total: int) -> None:
                now = datetime.now(timezone.utc)
                elapsed = max((now - started).total_seconds(), 0.001)
                rate = done / elapsed
                eta = (total - done) / rate if rate > 0 else None
                pct = min(max(done / total, 0.0), 1.0)
                prog = 0.20 + 0.50 * pct
                self._update(
                    job_id,
                    progress=prog,
                    message=f"uploading to api1: {pct*100:.1f}% ({done/1e6:.1f}MB/{total/1e6:.1f}MB)",
                    stage="uploading",
                    bytes_done=done,
                    eta_seconds=float(eta) if eta is not None else None,
                )

            with file_path.open("rb") as f:
                pf = _ProgressFile(f, total_bytes, on_progress)
                files = {"file": (source_filename, pf, content_type or "text/csv")}
                with httpx.Client(timeout=timeout_seconds) as client:
                    cur = self.get_job(job_id) or {}
                    cur_prog = float(cur.get("progress") or 0.0)
                    self._update(job_id, progress=max(cur_prog, 0.70), message="waiting for api1 response", stage="processing")
                    resp = client.post(endpoint, params=params, files=files)
                    resp.raise_for_status()
                    payload = resp.json()

            self._update(job_id, progress=0.90, message="saving run report", stage="saving")
            report = RunReport(
                run_id=run_id,
                created_at=created_at,
                status="completed",
                source_filename=source_filename,
                api1_endpoint=endpoint,
                summary={"kind": kind, **self._extract_summary(payload)},
                api1_response=payload,
            )
            report_path = runs_dir / f"{run_id}.json"
            report_path.write_text(report.model_dump_json(indent=2), encoding="utf-8")

            self._update(
                job_id,
                status="completed",
                finished_at=datetime.now(timezone.utc).isoformat(),
                progress=1.0,
                message="completed",
                stage="completed",
                result={"run_id": run_id, "status": "completed"},
            )
        except Exception as exc:
            report = RunReport(
                run_id=run_id,
                created_at=created_at,
                status="failed",
                source_filename=source_filename,
                api1_endpoint=endpoint,
                summary={"kind": kind, "mode": mode, "model": model},
                api1_response={},
                error=str(exc),
            )
            report_path = runs_dir / f"{run_id}.json"
            report_path.write_text(report.model_dump_json(indent=2), encoding="utf-8")

            self._update(
                job_id,
                status="failed",
                finished_at=datetime.now(timezone.utc).isoformat(),
                progress=1.0,
                message=f"failed: {exc}",
                stage="failed",
                stderr_tail=str(exc)[-4000:],
                result={"run_id": run_id, "status": "failed", "error": str(exc)},
            )
        finally:
            if delete_file:
                try:
                    file_path.unlink(missing_ok=True)
                except Exception:
                    pass

    def _run_train_model_zoo(self, *, job_id: str, repo_root: Path, max_labeled: int, seed: int) -> None:
        self._update(job_id, status="running", started_at=datetime.now(timezone.utc).isoformat(), message="starting", stage="starting", progress=0.05)

        script = repo_root / "src" / "training" / "train_model_zoo.py"
        data_path = repo_root / "data" / "raw" / "master_dataset.parquet"
        out_dir = repo_root / "models" / "zoo"

        if not data_path.exists():
            self._update(job_id, status="failed", finished_at=datetime.now(timezone.utc).isoformat(), message=f"dataset missing: {data_path}", stage="failed", progress=1.0)
            return

        cmd = [
            sys.executable,
            str(script),
            "--data",
            str(data_path),
            "--out-dir",
            str(out_dir),
            "--max-labeled",
            str(max_labeled),
            "--seed",
            str(seed),
        ]

        proc = subprocess.Popen(cmd, cwd=str(repo_root), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, bufsize=1)

        out_lines: list[str] = []
        err_lines: list[str] = []

        progress_map = {"Training rf_balanced": 0.25, "Training mlp_scaled": 0.55, "Training xgb_weighted": 0.85, '"registry"': 0.98}

        assert proc.stdout is not None
        for line in proc.stdout:
            out_lines.append(line.rstrip())
            msg = line.strip()[:180]
            prog = None
            for key, val in progress_map.items():
                if key in line:
                    prog = val
                    break
            if prog is None:
                prog = min(0.95, 0.1 + 0.002 * len(out_lines))
            self._update(job_id, message=msg or "running", progress=prog, stage="training", stdout_tail="\n".join(out_lines[-120:]))

        assert proc.stderr is not None
        err = proc.stderr.read().strip()
        if err:
            err_lines.append(err)

        rc = proc.wait()
        if rc != 0:
            self._update(
                job_id,
                status="failed",
                finished_at=datetime.now(timezone.utc).isoformat(),
                progress=1.0,
                message=f"failed (exit {rc})",
                stage="failed",
                stdout_tail="\n".join(out_lines[-120:]),
                stderr_tail="\n".join(err_lines)[-6000:],
            )
            return

        reg_path = out_dir / "registry.json"
        result: dict[str, Any] = {}
        if reg_path.exists():
            reg = json.loads(reg_path.read_text(encoding="utf-8"))
            result = {
                "champion_model": reg.get("champion_model"),
                "models": [
                    {
                        "model_name": m.get("model_name"),
                        "accuracy": m.get("accuracy"),
                        "macro_f1": m.get("macro_f1"),
                        "attack_recall": m.get("attack_recall"),
                        "selection_score": m.get("selection_score"),
                    }
                    for m in reg.get("models", [])
                ],
            }

        self._update(
            job_id,
            status="completed",
            finished_at=datetime.now(timezone.utc).isoformat(),
            progress=1.0,
            message="completed",
            stage="completed",
            stdout_tail="\n".join(out_lines[-120:]),
            stderr_tail="\n".join(err_lines)[-6000:],
            result=result,
        )

    def _run_build_master_dataset(self, *, job_id: str, repo_root: Path, external_dir: Path, out_path: Path) -> None:
        self._update(job_id, status="running", started_at=datetime.now(timezone.utc).isoformat(), progress=0.05, message="starting", stage="starting")

        script = repo_root / "src" / "pipeline" / "dataset_builder.py"
        cmd = [sys.executable, str(script), "--external-dir", str(external_dir), "--out", str(out_path)]

        proc = subprocess.Popen(cmd, cwd=str(repo_root), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, bufsize=1)

        out_lines: list[str] = []
        err_lines: list[str] = []

        assert proc.stdout is not None
        for line in proc.stdout:
            out_lines.append(line.rstrip())
            msg = line.strip()[:180]
            prog = min(0.95, 0.10 + 0.01 * len(out_lines))
            self._update(job_id, message=msg or "running", progress=prog, stage="building", stdout_tail="\n".join(out_lines[-160:]))

        assert proc.stderr is not None
        err = proc.stderr.read().strip()
        if err:
            err_lines.append(err)

        rc = proc.wait()
        if rc != 0:
            self._update(
                job_id,
                status="failed",
                finished_at=datetime.now(timezone.utc).isoformat(),
                progress=1.0,
                message=f"failed (exit {rc})",
                stage="failed",
                stdout_tail="\n".join(out_lines[-160:]),
                stderr_tail="\n".join(err_lines)[-6000:],
            )
            return

        self._update(
            job_id,
            status="completed",
            finished_at=datetime.now(timezone.utc).isoformat(),
            progress=1.0,
            message="completed",
            stage="completed",
            stdout_tail="\n".join(out_lines[-160:]),
            stderr_tail="\n".join(err_lines)[-6000:],
            result={"out": str(out_path)},
        )

    def _run_retrain_pipeline(
        self,
        *,
        job_id: str,
        repo_root: Path,
        external_dir: Path,
        out_path: Path,
        max_labeled: int,
        seed: int,
        include_datasets: str | None,
        split: str,
    ) -> None:
        started_at = datetime.now(timezone.utc).isoformat()
        self._update(job_id, status="running", started_at=started_at, stage="building_dataset", progress=0.05, message="starting")

        # Evidence log for evaluators (full stdout/stderr, not just tail fields).
        logs_dir = repo_root / "models" / "logs"
        logs_dir.mkdir(parents=True, exist_ok=True)
        evidence_log = logs_dir / f"job_{job_id}.log"
        evidence_meta = logs_dir / f"job_{job_id}.json"
        evidence_meta.write_text(
            json.dumps(
                {
                    "job_id": job_id,
                    "job_type": "retrain_pipeline",
                    "started_at": started_at,
                    "external_dir": str(external_dir),
                    "out_path": str(out_path),
                    "max_labeled": max_labeled,
                    "seed": seed,
                    "include_datasets": include_datasets,
                    "split": split,
                    "evidence_log": str(evidence_log),
                },
                indent=2,
            ),
            encoding="utf-8",
        )

        # 1) Build master dataset
        build_script = repo_root / "src" / "pipeline" / "dataset_builder.py"
        build_cmd = [sys.executable, str(build_script), "--external-dir", str(external_dir), "--out", str(out_path)]
        if include_datasets:
            build_cmd += ["--include-datasets", str(include_datasets)]

        try:
            with evidence_log.open("a", encoding="utf-8") as log:
                log.write("=== BUILD MASTER DATASET ===\n")
                log.write(" ".join(build_cmd) + "\n\n")
                proc = subprocess.run(build_cmd, cwd=str(repo_root), stdout=log, stderr=log, text=True, timeout=7200, check=True)
            self._update(job_id, progress=0.50, stage="building_dataset", message="master dataset built", stdout_tail=proc.stdout[-4000:], stderr_tail=proc.stderr[-4000:])
        except subprocess.CalledProcessError as exc:
            self._update(job_id, status="failed", finished_at=datetime.now(timezone.utc).isoformat(), stage="failed", progress=1.0, message="build_master_dataset failed", stdout_tail=exc.stdout[-4000:], stderr_tail=exc.stderr[-4000:])
            return
        except subprocess.TimeoutExpired:
            self._update(job_id, status="failed", finished_at=datetime.now(timezone.utc).isoformat(), stage="failed", progress=1.0, message="build_master_dataset timed out")
            return

        # 2) Train model zoo (uses master_dataset.parquet)
        train_script = repo_root / "src" / "training" / "train_model_zoo.py"
        out_dir = repo_root / "models" / "zoo"
        train_cmd = [
            sys.executable,
            str(train_script),
            "--data",
            str(out_path),
            "--out-dir",
            str(out_dir),
            "--max-labeled",
            str(max_labeled),
            "--seed",
            str(seed),
            "--split",
            str(split),
        ]

        self._update(job_id, stage="training", progress=0.55, message="training model zoo")
        try:
            with evidence_log.open("a", encoding="utf-8") as log:
                log.write("\n=== TRAIN MODEL ZOO ===\n")
                log.write(" ".join(train_cmd) + "\n\n")
                proc = subprocess.run(train_cmd, cwd=str(repo_root), stdout=log, stderr=log, text=True, timeout=7200, check=True)
        except subprocess.CalledProcessError as exc:
            self._update(job_id, status="failed", finished_at=datetime.now(timezone.utc).isoformat(), stage="failed", progress=1.0, message="train_model_zoo failed", stdout_tail=exc.stdout[-4000:], stderr_tail=exc.stderr[-4000:])
            return
        except subprocess.TimeoutExpired:
            self._update(job_id, status="failed", finished_at=datetime.now(timezone.utc).isoformat(), stage="failed", progress=1.0, message="train_model_zoo timed out")
            return

        # Parse registry.json if present.
        reg_path = out_dir / "registry.json"
        result: dict[str, Any] = {"out": str(out_path)}
        if reg_path.exists():
            reg = json.loads(reg_path.read_text(encoding="utf-8"))
            result["champion_model"] = reg.get("champion_model")
            result["models"] = [
                {
                    "model_name": m.get("model_name"),
                    "accuracy": m.get("accuracy"),
                    "macro_f1": m.get("macro_f1"),
                    "attack_recall": m.get("attack_recall"),
                    "selection_score": m.get("selection_score"),
                }
                for m in reg.get("models", [])
            ]
            result["registry_path"] = str(reg_path)
            result["evidence_log"] = str(evidence_log)
            result["evidence_meta"] = str(evidence_meta)

        self._update(
            job_id,
            status="completed",
            finished_at=datetime.now(timezone.utc).isoformat(),
            stage="completed",
            progress=1.0,
            message="completed",
            stdout_tail=proc.stdout[-4000:],
            stderr_tail=proc.stderr[-4000:],
            result=result,
        )


_job_manager_singleton = JobManager()


def get_job_manager() -> JobManager:
    return _job_manager_singleton
