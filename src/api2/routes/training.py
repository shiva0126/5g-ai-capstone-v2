from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import APIRouter


router = APIRouter(prefix="/training", tags=["training"])


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[3]


def _safe_read_json(path: Path) -> dict[str, Any] | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


@router.get("/summary")
async def training_summary(limit_iterations: int = 20) -> dict[str, Any]:
    """
    High-level training view for UIs:
    - current model zoo registry + champion metrics
    - recent iteration summaries (if present)
    """
    root = _repo_root()
    reg_path = root / "models" / "zoo" / "registry.json"
    registry = _safe_read_json(reg_path) if reg_path.exists() else None

    champion_metrics: dict[str, Any] | None = None
    if isinstance(registry, dict):
        champ = registry.get("champion_model")
        models = registry.get("models") or []
        if champ and isinstance(models, list):
            for m in models:
                if isinstance(m, dict) and m.get("model_name") == champ:
                    champion_metrics = {
                        "model_name": m.get("model_name"),
                        "accuracy": m.get("accuracy"),
                        "macro_f1": m.get("macro_f1"),
                        "attack_recall": m.get("attack_recall"),
                        "benign_recall": m.get("benign_recall"),
                        "binary_accuracy": m.get("binary_accuracy"),
                        "binary_attack_precision": m.get("binary_attack_precision"),
                        "binary_attack_recall": m.get("binary_attack_recall"),
                        "binary_benign_recall": m.get("binary_benign_recall"),
                        "selection_score": m.get("selection_score"),
                        "threshold_policy": m.get("threshold_policy"),
                    }
                    break

    # Iteration history (created by scripts/iterate_training.py)
    it_root = root / "models" / "iterations"
    iterations: list[dict[str, Any]] = []
    if it_root.exists():
        # newest first
        dirs = sorted([p for p in it_root.iterdir() if p.is_dir()], key=lambda p: p.stat().st_mtime, reverse=True)
        for d in dirs[: max(0, int(limit_iterations))]:
            summary_path = d / "summary.json"
            s = _safe_read_json(summary_path) if summary_path.exists() else None
            if isinstance(s, dict):
                s = dict(s)
                s["dir"] = str(d)
                iterations.append(s)

    return {
        "registry_path": str(reg_path),
        "registry": registry,
        "champion": champion_metrics,
        "iterations": iterations,
    }
