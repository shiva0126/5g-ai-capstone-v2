from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


def _top_confusions(reg: dict[str, Any], champ: dict[str, Any], k: int = 12) -> list[str]:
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


def main() -> None:
    ap = argparse.ArgumentParser(description="Export a report from models/zoo/registry.json")
    ap.add_argument("--registry", type=Path, default=Path("models/zoo/registry.json"))
    ap.add_argument("--out-md", type=Path, default=Path("models/zoo/TRAINING_REPORT.md"))
    ap.add_argument("--out-json", type=Path, default=Path("models/zoo/TRAINING_REPORT.json"))
    args = ap.parse_args()

    reg = json.loads(args.registry.read_text(encoding="utf-8"))
    champ_name = reg.get("champion_model")
    champ = next((m for m in (reg.get("models") or []) if isinstance(m, dict) and m.get("model_name") == champ_name), None)
    if not champ:
        raise SystemExit("Champion not found in registry.json")

    # Minimal JSON export for evaluators.
    out = {
        "champion_model": champ_name,
        "accuracy": champ.get("accuracy"),
        "macro_f1": champ.get("macro_f1"),
        "attack_recall": champ.get("attack_recall"),
        "benign_recall": champ.get("benign_recall"),
        "binary_accuracy": champ.get("binary_accuracy"),
        "binary_attack_recall": champ.get("binary_attack_recall"),
        "binary_attack_precision": champ.get("binary_attack_precision"),
        "binary_benign_recall": champ.get("binary_benign_recall"),
        "selection_score": champ.get("selection_score"),
        "threshold_policy": champ.get("threshold_policy"),
        "dataset": reg.get("dataset"),
        "split": reg.get("split"),
        "data_mix": reg.get("data_mix"),
        "top_confusions": _top_confusions(reg, champ, k=12),
    }
    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(json.dumps(out, indent=2), encoding="utf-8")

    rep = champ.get("classification_report") or {}
    lines: list[str] = []
    lines.append("# Training Report (Public Datasets)")
    lines.append("")
    lines.append(f"- Champion: `{champ_name}`")
    lines.append(f"- Accuracy: `{float(champ.get('accuracy') or 0):.4f}`")
    lines.append(f"- Macro-F1: `{float(champ.get('macro_f1') or 0):.4f}`")
    lines.append(f"- Attack recall (avg): `{float(champ.get('attack_recall') or 0):.4f}`")
    lines.append(f"- Benign recall: `{float(champ.get('benign_recall') or 0):.4f}`")
    lines.append("")
    lines.append("## Binary (Benign vs Attack) Metrics")
    lines.append(f"- Binary accuracy: `{float(champ.get('binary_accuracy') or 0):.4f}`")
    lines.append(f"- Attack precision: `{float(champ.get('binary_attack_precision') or 0):.4f}`")
    lines.append(f"- Attack recall: `{float(champ.get('binary_attack_recall') or 0):.4f}`")
    lines.append(f"- Benign recall: `{float(champ.get('binary_benign_recall') or 0):.4f}`")
    lines.append("")

    lines.append("## Data Mix (Proof Of Training Sources)")
    dm = reg.get("data_mix") or {}
    dc = (dm.get("dataset_counts") or {}) if isinstance(dm, dict) else {}
    if dc:
        lines.append("- Dataset counts (labeled rows used):")
        for k in sorted(dc.keys()):
            lines.append(f"  - `{k}`: `{dc[k]}`")
    else:
        lines.append("- (unavailable)")
    if isinstance(dm, dict) and dm.get("unique_source_files") is not None:
        lines.append(f"- Unique source files: `{dm.get('unique_source_files')}`")
    lines.append("")

    lines.append("## Split Strategy")
    split = reg.get("split") or {}
    if isinstance(split, dict):
        lines.append(f"- `{split.get('strategy')}`")
    else:
        lines.append("- (unavailable)")
    lines.append("")

    lines.append("## Threshold Policy")
    thr = champ.get("threshold_policy") or {}
    if thr:
        for k in sorted(thr.keys(), key=lambda x: int(x)):
            lines.append(f"- class_id `{k}` threshold `{thr[k]}`")
    else:
        lines.append("- (none)")
    lines.append("")
    lines.append("## Per-Class Metrics")
    for cls in ["benign", "flooding", "fuzzing", "replay", "pfcp_dos"]:
        if cls in rep:
            lines.append(
                f"- `{cls}`: precision `{rep[cls].get('precision',0):.3f}`, recall `{rep[cls].get('recall',0):.3f}`, f1 `{rep[cls].get('f1-score',0):.3f}`"
            )
    lines.append("")
    lines.append("## Top Confusions")
    lines.extend(_top_confusions(reg, champ, k=12) or ["- (none)"])
    lines.append("")
    args.out_md.write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()
