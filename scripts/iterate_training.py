from __future__ import annotations

import argparse
import json
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class Candidate:
    max_class_weight: float
    benign_margin: float
    obj_macro_f1: float
    obj_attack_recall: float
    obj_benign_recall: float


def _run(cmd: list[str], *, cwd: Path, timeout: int) -> None:
    subprocess.run(cmd, cwd=str(cwd), check=True, timeout=timeout)


def _read_registry(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _champion_metrics(reg: dict[str, Any]) -> dict[str, float]:
    champ_name = reg.get("champion_model")
    models = reg.get("models", [])
    champ = next((m for m in models if m.get("model_name") == champ_name), None)
    if not champ:
        raise RuntimeError("registry.json missing champion metrics")
    return {
        "accuracy": float(champ.get("accuracy") or 0.0),
        "macro_f1": float(champ.get("macro_f1") or 0.0),
        "attack_recall": float(champ.get("attack_recall") or 0.0),
        "benign_recall": float(champ.get("benign_recall") or 0.0),
        "selection_score": float(champ.get("selection_score") or 0.0),
        "champion_model": str(champ_name),
    }


def main() -> None:
    p = argparse.ArgumentParser(description="Iterative build+train loop until metrics hit target.")
    p.add_argument("--iters", type=int, default=8)
    p.add_argument("--max-labeled", type=int, default=120000)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--include-lab", action="store_true", help="Augment training with synthetic lab CSVs in data/lab_exports/")
    p.add_argument("--lab-files", type=int, default=4)
    p.add_argument("--lab-rows", type=int, default=50000)
    p.add_argument("--lab-benign-ratio", type=float, default=0.55)

    # Targets: evaluators typically ask for accuracy; IDS needs extra constraints to avoid false alarms.
    p.add_argument("--target-accuracy", type=float, default=0.75)
    p.add_argument("--min-attack-recall", type=float, default=0.0)
    p.add_argument("--min-benign-recall", type=float, default=0.0)

    # Report export
    p.add_argument("--export-dir", type=Path, default=Path("models/iterations"))

    args = p.parse_args()

    repo_root = Path(__file__).resolve().parents[1]
    lab_dir = repo_root / "data" / "lab_exports"
    raw_parquet = repo_root / "data" / "raw" / "master_dataset.parquet"
    zoo_dir = repo_root / "models" / "zoo"
    registry_path = zoo_dir / "registry.json"
    iter_root = (repo_root / args.export_dir) if not args.export_dir.is_absolute() else args.export_dir
    iter_root.mkdir(parents=True, exist_ok=True)

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    if args.include_lab:
        # Generate lab CSVs (explicit class labels).
        lab_dir.mkdir(parents=True, exist_ok=True)
        gen_script = repo_root / "scripts" / "lab" / "generate_demo_dataset.py"
        for i in range(int(args.lab_files)):
            out = lab_dir / f"lab_iter_{stamp}_{i:02d}.csv"
            _run(
                [
                    sys.executable,
                    str(gen_script),
                    "--out",
                    str(out),
                    "--rows",
                    str(int(args.lab_rows)),
                    "--seed",
                    str(int(args.seed) + i),
                    "--benign-ratio",
                    str(float(args.lab_benign_ratio)),
                ],
                cwd=repo_root,
                timeout=1800,
            )

    # Candidate grid: keep small so iteration is feasible.
    candidates = [
        Candidate(4.0, 0.05, 0.30, 0.55, 0.15),
        Candidate(6.0, 0.05, 0.30, 0.55, 0.15),
        Candidate(8.0, 0.10, 0.30, 0.55, 0.15),
        Candidate(10.0, 0.10, 0.30, 0.55, 0.15),
    ]

    best: dict[str, Any] | None = None
    best_score = -1.0

    for it in range(int(args.iters)):
        cand = candidates[it % len(candidates)]
        run_dir = iter_root / f"iter_{stamp}_{it:02d}"
        run_dir.mkdir(parents=True, exist_ok=True)

        # 1) Build master dataset (public datasets only by default)
        _run(
            [
                sys.executable,
                "src/pipeline/dataset_builder.py",
                "--external-dir",
                "data/external",
                "--out",
                str(raw_parquet),
                *(["--include-lab"] if args.include_lab else []),
            ],
            cwd=repo_root,
            timeout=7200,
        )

        # 2) Train zoo with knobs
        _run(
            [
                sys.executable,
                "src/training/train_model_zoo.py",
                "--data",
                str(raw_parquet),
                "--out-dir",
                str(zoo_dir),
                "--max-labeled",
                str(int(args.max_labeled)),
                "--seed",
                str(int(args.seed)),
                "--max-class-weight",
                str(float(cand.max_class_weight)),
                "--benign-margin",
                str(float(cand.benign_margin)),
                "--obj-macro-f1",
                str(float(cand.obj_macro_f1)),
                "--obj-attack-recall",
                str(float(cand.obj_attack_recall)),
                "--obj-benign-recall",
                str(float(cand.obj_benign_recall)),
            ],
            cwd=repo_root,
            timeout=7200,
        )

        reg = _read_registry(registry_path)
        metrics = _champion_metrics(reg)
        metrics["candidate"] = cand.__dict__
        (run_dir / "registry.json").write_text(json.dumps(reg, indent=2), encoding="utf-8")
        (run_dir / "summary.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
        (run_dir / "report.md").write_text(_make_markdown_report(reg, metrics), encoding="utf-8")

        score = float(metrics.get("selection_score") or 0.0)
        if score > best_score:
            best_score = score
            best = metrics

        if (
            metrics["accuracy"] >= float(args.target_accuracy)
            and metrics["attack_recall"] >= float(args.min_attack_recall)
            and metrics["benign_recall"] >= float(args.min_benign_recall)
        ):
            break

    if best is None:
        raise SystemExit("No iterations produced a registry.json")

    # Write a single pointer file for evaluators.
    (iter_root / "LATEST.json").write_text(json.dumps({"best": best, "iterations_dir": str(iter_root)}, indent=2), encoding="utf-8")
    print(json.dumps({"best": best, "iterations_dir": str(iter_root)}, indent=2))


def _top_confusions(reg: dict[str, Any], champ: dict[str, Any], k: int = 10) -> list[str]:
    labels = champ.get("labels") or []
    cm = champ.get("confusion_matrix") or []
    id_to_name = {int(i): n for i, n in (reg.get("class_names") or {}).items()}
    pairs = []
    for i, t in enumerate(labels):
        for j, p in enumerate(labels):
            if i == j:
                continue
            v = int(cm[i][j])
            if v > 0:
                pairs.append((v, int(t), int(p)))
    pairs.sort(reverse=True)
    out = []
    for v, t, p in pairs[:k]:
        out.append(f"- {v}: true `{id_to_name.get(t, t)}` -> pred `{id_to_name.get(p, p)}`")
    return out


def _make_markdown_report(reg: dict[str, Any], metrics: dict[str, Any]) -> str:
    champ_name = reg.get("champion_model")
    champ = next((m for m in (reg.get("models") or []) if isinstance(m, dict) and m.get("model_name") == champ_name), {})
    lines = []
    lines.append("# Training Iteration Report")
    lines.append("")
    lines.append(f"- Champion: `{metrics.get('champion_model')}`")
    lines.append(f"- Accuracy: `{metrics.get('accuracy'):.4f}`")
    lines.append(f"- Macro-F1: `{metrics.get('macro_f1'):.4f}`")
    lines.append(f"- Attack recall (avg): `{metrics.get('attack_recall'):.4f}`")
    lines.append(f"- Benign recall: `{metrics.get('benign_recall'):.4f}`")
    lines.append(f"- Selection score: `{metrics.get('selection_score'):.4f}`")
    lines.append("")
    lines.append("## Tuning Knobs (This Iteration)")
    cand = metrics.get("candidate") or {}
    for k in ["max_class_weight", "benign_margin", "obj_macro_f1", "obj_attack_recall", "obj_benign_recall"]:
        if k in cand:
            lines.append(f"- `{k}`: `{cand[k]}`")
    lines.append("")
    lines.append("## Threshold Policy (Champion)")
    thr = champ.get("threshold_policy") or {}
    if thr:
        for k in sorted(thr.keys(), key=lambda x: int(x)):
            lines.append(f"- class_id `{k}` threshold `{thr[k]}`")
    else:
        lines.append("- (none)")
    lines.append("")
    lines.append("## Per-Class Metrics (Champion)")
    rep = champ.get("classification_report") or {}
    for cls in ["benign", "flooding", "fuzzing", "replay", "pfcp_dos"]:
        if cls in rep:
            lines.append(
                f"- `{cls}`: precision `{rep[cls].get('precision',0):.3f}`, recall `{rep[cls].get('recall',0):.3f}`, f1 `{rep[cls].get('f1-score',0):.3f}`"
            )
    lines.append("")
    lines.append("## Top Confusions (Champion)")
    lines.extend(_top_confusions(reg, champ, k=12) or ["- (none)"])
    lines.append("")
    return "\n".join(lines)


if __name__ == "__main__":
    main()
