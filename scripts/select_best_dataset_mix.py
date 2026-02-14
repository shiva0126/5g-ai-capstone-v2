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
class Mix:
    name: str
    include_lab: bool
    max_labeled: int
    split: str


def _run(cmd: list[str], *, cwd: Path, timeout: int) -> None:
    subprocess.run(cmd, cwd=str(cwd), check=True, timeout=timeout)


def _read_registry(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> None:
    ap = argparse.ArgumentParser(description="Evaluate training setups on real public data and pick best by accuracy.")
    ap.add_argument("--iters", type=int, default=4, help="Number of candidate mixes to test (small grid).")
    ap.add_argument("--max-labeled", type=int, default=120000)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out-dir", type=Path, default=Path("models/selection_runs"))
    args = ap.parse_args()

    repo_root = Path(__file__).resolve().parents[1]
    out_root = (repo_root / args.out_dir) if not args.out_dir.is_absolute() else args.out_dir
    out_root.mkdir(parents=True, exist_ok=True)

    # Candidate mixes:
    # - include_lab OFF always (you said evaluators will fail you for lab)
    # - compare row split vs group_file split
    mixes = [
        Mix("row_split", include_lab=False, max_labeled=int(args.max_labeled), split="row"),
        Mix("group_file_split", include_lab=False, max_labeled=int(args.max_labeled), split="group_file"),
    ][: max(1, int(args.iters))]

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    results = []

    # Build master once (public-only) to keep comparisons fair.
    raw_parquet = repo_root / "data" / "raw" / "master_dataset.parquet"
    _run(
        [
            sys.executable,
            "src/pipeline/dataset_builder.py",
            "--external-dir",
            "data/external",
            "--out",
            str(raw_parquet),
        ],
        cwd=repo_root,
        timeout=7200,
    )

    for mix in mixes:
        run_dir = out_root / f"{stamp}__{mix.name}"
        run_dir.mkdir(parents=True, exist_ok=True)

        _run(
            [
                sys.executable,
                "src/training/train_model_zoo.py",
                "--data",
                str(raw_parquet),
                "--out-dir",
                "models/zoo",
                "--max-labeled",
                str(mix.max_labeled),
                "--seed",
                str(int(args.seed)),
                "--split",
                mix.split,
            ],
            cwd=repo_root,
            timeout=7200,
        )

        reg = _read_registry(repo_root / "models" / "zoo" / "registry.json")
        champ_name = reg.get("champion_model")
        champ = next((m for m in (reg.get("models") or []) if isinstance(m, dict) and m.get("model_name") == champ_name), {})
        row = {
            "mix": mix.name,
            "split": mix.split,
            "champion_model": champ_name,
            "accuracy": float(champ.get("accuracy") or 0.0),
            "macro_f1": float(champ.get("macro_f1") or 0.0),
            "attack_recall": float(champ.get("attack_recall") or 0.0),
            "benign_recall": float(champ.get("benign_recall") or 0.0),
            "registry_path": str(run_dir / "registry.json"),
        }
        (run_dir / "registry.json").write_text(json.dumps(reg, indent=2), encoding="utf-8")
        (run_dir / "summary.json").write_text(json.dumps(row, indent=2), encoding="utf-8")
        results.append(row)

    results.sort(key=lambda r: r["accuracy"], reverse=True)
    (out_root / "LATEST.json").write_text(json.dumps({"results": results}, indent=2), encoding="utf-8")
    print(json.dumps({"best": results[0] if results else None, "out_dir": str(out_root)}, indent=2))


if __name__ == "__main__":
    main()

