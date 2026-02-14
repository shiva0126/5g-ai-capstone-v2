from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path


def _require_python_docx():
    try:
        import docx  # type: ignore
    except Exception as exc:  # pragma: no cover
        raise SystemExit(
            "Missing dependency: python-docx.\n"
            "Install:\n"
            "  python3 -m pip install --user -r scripts/report/requirements-report.txt\n"
        ) from exc
    return docx


def _read_text(doc) -> str:
    # Flatten paragraphs; tables are ignored on purpose for safety/simplicity.
    parts: list[str] = []
    for p in doc.paragraphs:
        t = (p.text or "").strip()
        if t:
            parts.append(t)
    return "\n".join(parts)


def _add_heading(doc, text: str, level: int) -> None:
    doc.add_heading(text, level=level)


def _add_para(doc, text: str) -> None:
    doc.add_paragraph(text)


def build_new_report(out_path: Path, *, project_title: str) -> None:
    docx = _require_python_docx()
    d = docx.Document()

    _add_heading(d, project_title, level=0)
    _add_para(d, f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    _add_heading(d, "Abstract", level=1)
    _add_para(
        d,
        "This project presents a CSV-first 5G intrusion detection system (IDS) that detects malicious control/traffic patterns "
        "using a trained model zoo (RF/XGBoost/MLP) and a champion selection policy. The system provides a professional web dashboard, "
        "an orchestration API for large-file processing and background jobs, a dataset registry (SQLite), and reproducible evidence artifacts.",
    )

    _add_heading(d, "Problem Statement", level=1)
    _add_para(
        d,
        "5G core and signaling environments are exposed to high-rate abnormal traffic, fuzzing, replay, and protocol-layer abuse. "
        "Lab reproduction of all attack variants is expensive; therefore this work focuses on dataset-driven simulation and scalable evaluation "
        "from curated CSV datasets while still supporting a defensible lab-evidence workflow.",
    )

    _add_heading(d, "System Architecture", level=1)
    _add_para(d, "High-level components:")
    for line in [
        "React UI (Nginx): Dashboard, Datasets, Inference, Evaluation, Jobs, Lab Console",
        "API-2 (FastAPI): orchestration, dataset registry (SQLite), background jobs, evidence packs",
        "API-1 (FastAPI): ML inference/evaluation endpoints + model zoo registry + champion model",
        "Artifacts: runs JSON reports, model registry, evidence pack ZIP",
    ]:
        _add_para(d, f"- {line}")

    _add_heading(d, "Tech Stack", level=1)
    for line in [
        "Backend: Python, FastAPI, Uvicorn",
        "ML: scikit-learn, xgboost, pandas, numpy, joblib",
        "Data: CSV + parquet master dataset, SQLite dataset registry (API-2)",
        "Frontend: React + Vite + Nginx, charts via Recharts",
        "Deployment: Docker Compose (Windows + WSL2 compatible)",
    ]:
        _add_para(d, f"- {line}")

    _add_heading(d, "Datasets and Labeling", level=1)
    _add_para(
        d,
        "Multiple public CSV sources are harmonized into a unified feature space. Labels are normalized to canonical classes "
        "(benign, flooding, fuzzing, replay, pfcp_dos). Unlabeled samples are supported for semi-supervised workflows.",
    )

    _add_heading(d, "Model Training", level=1)
    _add_para(
        d,
        "A model zoo is trained using labeled data, with thresholds tuned to improve attack recall. A champion model is selected "
        "based on an IDS-focused objective (macro-F1 + attack recall weighting).",
    )

    _add_heading(d, "Evaluation Methodology", level=1)
    _add_para(
        d,
        "Evaluation supports single-model and all-model comparisons. Metrics include accuracy, macro-F1, attack recall, "
        "and confusion matrices. Runs are stored as JSON reports for auditability.",
    )

    _add_heading(d, "Lab Setup and Simulated Attacks", level=1)
    _add_heading(d, "Phase 1: Full 5G Lab Setup (Architecture View)", level=2)
    _add_para(
        d,
        "Target lab components: srsRAN (gNB), Open5GS (5G core), UERANSIM (UE simulator). "
        "This report includes an evidence checklist and an evidence pack mechanism to attach real logs/screenshots when available.",
    )
    _add_heading(d, "Phase 2: Simulated Attacks (Dataset-Driven)", level=2)
    _add_para(
        d,
        "Instead of providing offensive tooling commands, attack behavior is simulated using labeled datasets that reflect flooding, "
        "replay, fuzzing, and PFCP-style abuse. Experiments are executed via background jobs and stored run reports.",
    )

    _add_heading(d, "Deployment", level=1)
    _add_para(d, "The project is containerized with Docker Compose. See docs/deploy/DEPLOYMENT.md for commands and troubleshooting.")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    d.save(str(out_path))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="in_path", type=Path, required=False, help="Old .docx (optional, for reference extraction)")
    ap.add_argument("--out", dest="out_path", type=Path, required=True)
    ap.add_argument("--title", dest="title", type=str, default="5G IDS: Blockchain-Enabled Audit Trails and Behavioral Analytics (CSV-first)")
    args = ap.parse_args()

    # If an old doc exists, we don't mutate it; we only optionally print its text for manual comparison.
    if args.in_path and args.in_path.exists():
        docx = _require_python_docx()
        old = docx.Document(str(args.in_path))
        text = _read_text(old)
        print(f"[info] Loaded old docx: {args.in_path} ({len(text):,} chars of paragraph text)")

    build_new_report(args.out_path, project_title=args.title)
    print(f"[ok] Wrote: {args.out_path}")


if __name__ == "__main__":
    main()

