from __future__ import annotations

import argparse
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score
from sklearn.model_selection import train_test_split
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

FEATURE_COLUMNS = [
    "RequestMessages",
    "SuccessfulResponseMessages",
    "RequestResponseRatio",
    "RegistrationRate",
    "PDURequestRate",
    "RequestIAT",
    "ProcedureCodeNumber",
    "ProcedureCodeRate",
]

CLASS_NAMES = {
    0: "benign",
    1: "flooding",
    2: "fuzzing",
    3: "replay",
    4: "pfcp_dos",
}

ATTACK_CLASSES = [1, 2, 3, 4]


def class_weight_map(y: np.ndarray) -> dict[int, float]:
    classes, counts = np.unique(y, return_counts=True)
    total = counts.sum()
    n_classes = len(classes)
    # Inverse-frequency weighting can explode for very rare classes (e.g. fuzzing),
    # producing pathological false positives. Clip to keep training stable.
    raw = {int(c): float(total / (n_classes * cnt)) for c, cnt in zip(classes, counts)}
    max_w = 8.0
    return {k: float(min(v, max_w)) for k, v in raw.items()}


def sample_weights(y: np.ndarray, cw: dict[int, float]) -> np.ndarray:
    return np.asarray([cw[int(v)] for v in y], dtype=float)


def class_ordered_proba(model, x: np.ndarray, all_classes: list[int]) -> np.ndarray:
    proba = model.predict_proba(x)
    cls = getattr(model, "classes_", np.asarray(all_classes))
    out = np.zeros((len(x), len(all_classes)), dtype=float)
    pos = {int(c): i for i, c in enumerate(all_classes)}
    for j, c in enumerate(cls):
        c_int = int(c)
        if c_int in pos:
            out[:, pos[c_int]] = proba[:, j]
    return out


def predict_with_threshold_policy(
    proba: np.ndarray,
    thresholds: dict[int, float],
    all_classes: list[int],
    *,
    benign_margin: float = 0.10,
) -> tuple[np.ndarray, np.ndarray]:
    class_to_idx = {c: i for i, c in enumerate(all_classes)}
    y_pred = np.argmax(proba, axis=1).astype(int)
    conf = np.max(proba, axis=1)
    benign_idx = class_to_idx.get(0)

    for i in range(len(y_pred)):
        p_benign = float(proba[i, benign_idx]) if benign_idx is not None else 0.0
        candidates: list[tuple[int, float]] = []
        for c in ATTACK_CLASSES:
            if c not in class_to_idx:
                continue
            idx = class_to_idx[c]
            p = float(proba[i, idx])
            thr = float(thresholds.get(c, 0.5))
            # Only allow an attack class to override if it clears threshold AND is meaningfully stronger than benign.
            # This reduces benign->attack false positives (notably benign->fuzzing).
            strong_vs_benign = (p >= p_benign + float(benign_margin)) if benign_idx is not None else True
            if p >= thr and thr > 0 and strong_vs_benign:
                candidates.append((c, p / thr))

        if candidates:
            chosen = max(candidates, key=lambda x: x[1])[0]
            idx = class_to_idx[chosen]
            y_pred[i] = chosen
            conf[i] = float(proba[i, idx])

    return y_pred, conf


def metrics_from_predictions(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    macro_f1 = float(f1_score(y_true, y_pred, average="macro"))
    labels = sorted(set(y_true.tolist()))
    report = classification_report(
        y_true,
        y_pred,
        labels=labels,
        target_names=[CLASS_NAMES[l] for l in labels],
        output_dict=True,
        zero_division=0,
    )
    attack_recalls = [report[CLASS_NAMES[l]]["recall"] for l in labels if l != 0]
    attack_recall = float(np.mean(attack_recalls)) if attack_recalls else 0.0
    benign_recall = float(report.get("benign", {}).get("recall") or 0.0)
    return {
        "macro_f1": macro_f1,
        "attack_recall": attack_recall,
        "benign_recall": benign_recall,
    }


def tune_thresholds(
    y_val: np.ndarray,
    proba_val: np.ndarray,
    all_classes: list[int],
    seed: int,
    *,
    benign_margin: float = 0.10,
    w_macro_f1: float = 0.30,
    w_attack_recall: float = 0.55,
    w_benign_recall: float = 0.15,
) -> dict[int, float]:
    rng = np.random.default_rng(seed)
    thresholds = {c: 0.5 for c in ATTACK_CLASSES}
    grid = np.round(np.linspace(0.20, 0.80, 13), 3)

    def score(thr_map: dict[int, float]) -> float:
        y_hat, _ = predict_with_threshold_policy(proba_val, thr_map, all_classes, benign_margin=benign_margin)
        m = metrics_from_predictions(y_val, y_hat)
        return float(w_macro_f1 * m["macro_f1"] + w_attack_recall * m["attack_recall"] + w_benign_recall * m["benign_recall"])

    best_score = score(thresholds)

    # Coordinate ascent across attack classes.
    for _ in range(4):
        improved = False
        for c in rng.permutation(ATTACK_CLASSES):
            local_best = thresholds[c]
            local_score = best_score
            for t in grid:
                trial = dict(thresholds)
                trial[c] = float(t)
                s = score(trial)
                if s > local_score:
                    local_score = s
                    local_best = float(t)
            if local_best != thresholds[c]:
                thresholds[c] = local_best
                best_score = local_score
                improved = True
        if not improved:
            break

    return thresholds


def evaluate_model(
    name: str,
    model,
    x_test: np.ndarray,
    y_test: np.ndarray,
    all_classes: list[int],
    threshold_policy: dict[int, float] | None = None,
) -> dict[str, object]:
    proba_test = class_ordered_proba(model, x_test, all_classes)

    if threshold_policy:
        y_pred, _ = predict_with_threshold_policy(proba_test, threshold_policy, all_classes)
    else:
        y_pred = np.asarray([all_classes[i] for i in np.argmax(proba_test, axis=1)], dtype=int)

    labels = sorted(set(y_test.tolist()))
    report = classification_report(
        y_test,
        y_pred,
        labels=labels,
        target_names=[CLASS_NAMES[l] for l in labels],
        output_dict=True,
        zero_division=0,
    )

    cm = confusion_matrix(y_test, y_pred, labels=labels)
    macro_f1 = float(f1_score(y_test, y_pred, average="macro"))
    weighted_f1 = float(f1_score(y_test, y_pred, average="weighted"))
    acc = float(accuracy_score(y_test, y_pred))

    attack_labels = [l for l in labels if l != 0]
    attack_recalls = [report[CLASS_NAMES[l]]["recall"] for l in attack_labels] if attack_labels else [0.0]
    attack_recall = float(np.mean(attack_recalls))
    benign_recall = float(report.get("benign", {}).get("recall") or 0.0)

    # Binary (benign vs attack) metrics: often the most meaningful for IDS evaluation.
    y_true_bin = (y_test != 0).astype(int)
    y_pred_bin = (y_pred != 0).astype(int)
    bin_acc = float(accuracy_score(y_true_bin, y_pred_bin))
    # attack recall = TPR for class 1
    tp = float(((y_true_bin == 1) & (y_pred_bin == 1)).sum())
    fp = float(((y_true_bin == 0) & (y_pred_bin == 1)).sum())
    fn = float(((y_true_bin == 1) & (y_pred_bin == 0)).sum())
    tn = float(((y_true_bin == 0) & (y_pred_bin == 0)).sum())
    bin_attack_recall = float(tp / (tp + fn)) if (tp + fn) > 0 else 0.0
    bin_attack_precision = float(tp / (tp + fp)) if (tp + fp) > 0 else 0.0
    bin_benign_recall = float(tn / (tn + fp)) if (tn + fp) > 0 else 0.0

    out = {
        "model_name": name,
        "accuracy": acc,
        "macro_f1": macro_f1,
        "weighted_f1": weighted_f1,
        "attack_recall": attack_recall,
        "benign_recall": benign_recall,
        "binary_accuracy": bin_acc,
        "binary_attack_recall": bin_attack_recall,
        "binary_attack_precision": bin_attack_precision,
        "binary_benign_recall": bin_benign_recall,
        "labels": labels,
        "classification_report": report,
        "confusion_matrix": cm.tolist(),
    }
    if threshold_policy:
        out["threshold_policy"] = {str(k): float(v) for k, v in threshold_policy.items()}
    return out


def build_models(seed: int) -> dict[str, object]:
    rf = RandomForestClassifier(
        n_estimators=260,
        max_depth=None,
        min_samples_leaf=2,
        class_weight=None,
        random_state=seed,
        n_jobs=1,
    )

    mlp = Pipeline(
        steps=[
            ("scaler", StandardScaler()),
            (
                "mlp",
                MLPClassifier(
                    hidden_layer_sizes=(128, 64),
                    learning_rate_init=1e-3,
                    alpha=1e-4,
                    batch_size=512,
                    max_iter=140,
                    early_stopping=True,
                    n_iter_no_change=10,
                    random_state=seed,
                    verbose=False,
                ),
            ),
        ]
    )

    xgb = XGBClassifier(
        objective="multi:softprob",
        num_class=5,
        n_estimators=380,
        learning_rate=0.05,
        max_depth=8,
        min_child_weight=2,
        subsample=0.9,
        colsample_bytree=0.85,
        reg_lambda=1.0,
        tree_method="hist",
        random_state=seed,
        n_jobs=1,
        eval_metric="mlogloss",
    )

    return {
        "rf_balanced": rf,
        "mlp_scaled": mlp,
        "xgb_weighted": xgb,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Train a model zoo for 5G IDS")
    parser.add_argument("--data", type=Path, default=Path("data/raw/master_dataset.parquet"))
    parser.add_argument("--out-dir", type=Path, default=Path("models/zoo"))
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--max-labeled", type=int, default=120000)
    parser.add_argument("--max-class-weight", type=float, default=8.0)
    parser.add_argument("--benign-margin", type=float, default=0.10)
    parser.add_argument("--obj-macro-f1", type=float, default=0.30)
    parser.add_argument("--obj-attack-recall", type=float, default=0.55)
    parser.add_argument("--obj-benign-recall", type=float, default=0.15)
    parser.add_argument(
        "--split",
        type=str,
        default="row",
        choices=["row", "group_file"],
        help="Validation strategy: 'row' stratified row split, or 'group_file' hold out whole source files (realistic generalization).",
    )
    args = parser.parse_args()

    df = pd.read_parquet(args.data)
    df = df[df["class_id"] >= 0].copy()

    if len(df) > args.max_labeled:
        parts = []
        rng = np.random.default_rng(args.seed)
        for _, grp in df.groupby("class_id"):
            frac = len(grp) / len(df)
            n = max(60, int(args.max_labeled * frac))
            if len(grp) <= n:
                parts.append(grp)
            else:
                idx = rng.choice(grp.index.to_numpy(), size=n, replace=False)
                parts.append(grp.loc[idx])
        df = pd.concat(parts, ignore_index=True)

    x = df[FEATURE_COLUMNS].to_numpy(dtype=float)
    y = df["class_id"].to_numpy(dtype=int)

    # Train/Val/Test split for threshold tuning and unbiased final evaluation.
    if args.split == "row":
        x_train, x_tmp, y_train, y_tmp = train_test_split(
            x,
            y,
            test_size=0.30,
            random_state=args.seed,
            stratify=y,
        )
        x_val, x_test, y_val, y_test = train_test_split(
            x_tmp,
            y_tmp,
            test_size=0.50,
            random_state=args.seed,
            stratify=y_tmp,
        )
        split_meta = {"strategy": "row_stratified"}
    else:
        # Hold out whole source files for more realistic evaluation on unseen captures.
        # Group key includes dataset name to avoid collisions across sources.
        from sklearn.model_selection import GroupShuffleSplit

        groups = (df["dataset"].astype(str) + ":" + df["source_file"].astype(str)).to_numpy()
        gss1 = GroupShuffleSplit(n_splits=1, test_size=0.30, random_state=args.seed)
        train_idx, tmp_idx = next(gss1.split(x, y, groups=groups))

        x_train, y_train = x[train_idx], y[train_idx]
        x_tmp, y_tmp = x[tmp_idx], y[tmp_idx]
        groups_tmp = groups[tmp_idx]

        gss2 = GroupShuffleSplit(n_splits=1, test_size=0.50, random_state=args.seed)
        val_idx_rel, test_idx_rel = next(gss2.split(x_tmp, y_tmp, groups=groups_tmp))
        x_val, y_val = x_tmp[val_idx_rel], y_tmp[val_idx_rel]
        x_test, y_test = x_tmp[test_idx_rel], y_tmp[test_idx_rel]

        split_meta = {
            "strategy": "group_file_holdout",
            "groups_train": int(len(set(groups[train_idx].tolist()))),
            "groups_val": int(len(set(groups_tmp[val_idx_rel].tolist()))),
            "groups_test": int(len(set(groups_tmp[test_idx_rel].tolist()))),
        }

    cw = class_weight_map(y_train)
    if args.max_class_weight and args.max_class_weight > 0:
        cw = {k: float(min(v, float(args.max_class_weight))) for k, v in cw.items()}
    sw = sample_weights(y_train, cw)
    models = build_models(args.seed)

    all_classes = sorted(CLASS_NAMES.keys())
    args.out_dir.mkdir(parents=True, exist_ok=True)

    results: list[dict[str, object]] = []
    for name, model in models.items():
        print(f"Training {name}...")
        # Apply consistent sample weighting across models (helps control imbalance).
        if name == "mlp_scaled":
            model.fit(x_train, y_train, mlp__sample_weight=sw)
        else:
            model.fit(x_train, y_train, sample_weight=sw)

        # Tune thresholds on validation probabilities.
        proba_val = class_ordered_proba(model, x_val, all_classes)
        thresholds = tune_thresholds(
            y_val,
            proba_val,
            all_classes,
            args.seed,
            benign_margin=float(args.benign_margin),
            w_macro_f1=float(args.obj_macro_f1),
            w_attack_recall=float(args.obj_attack_recall),
            w_benign_recall=float(args.obj_benign_recall),
        )

        model_path = args.out_dir / f"{name}.joblib"
        joblib.dump(model, model_path)

        metrics = evaluate_model(
            name,
            model,
            x_test,
            y_test,
            all_classes=all_classes,
            threshold_policy=thresholds,
        )
        metrics["model_path"] = str(model_path)
        results.append(metrics)

    # IDS-first ranking: prioritize attack detection quality.
    for r in results:
        # Same tradeoff as threshold tuning: catch attacks but don't drown in false positives.
        r["selection_score"] = float(
            float(args.obj_macro_f1) * float(r["macro_f1"])
            + float(args.obj_attack_recall) * float(r["attack_recall"])
            + float(args.obj_benign_recall) * float(r.get("benign_recall", 0.0))
        )
    results.sort(key=lambda r: (r["selection_score"], r["macro_f1"]), reverse=True)
    champion = results[0]

    registry = {
        "feature_columns": FEATURE_COLUMNS,
        "class_names": CLASS_NAMES,
        "dataset": {
            "rows_labeled_used": int(len(df)),
            "train_rows": int(len(x_train)),
            "val_rows": int(len(x_val)),
            "test_rows": int(len(x_test)),
        },
        "split": split_meta,
        "data_mix": {
            "dataset_counts": df["dataset"].value_counts().to_dict() if "dataset" in df.columns else {},
            "unique_source_files": int(df["source_file"].nunique()) if "source_file" in df.columns else 0,
        },
        "models": results,
        "champion_model": champion["model_name"],
    }

    reg_path = args.out_dir / "registry.json"
    reg_path.write_text(json.dumps(registry, indent=2), encoding="utf-8")

    champion_src = Path(champion["model_path"])
    champion_dst = Path("models/champion") / "best_model.joblib"
    champion_dst.parent.mkdir(parents=True, exist_ok=True)
    champion_dst.write_bytes(champion_src.read_bytes())

    print(
        json.dumps(
            {
                "champion_model": registry["champion_model"],
                "results": [
                    {
                        "model_name": r["model_name"],
                        "accuracy": r["accuracy"],
                        "macro_f1": r["macro_f1"],
                        "attack_recall": r["attack_recall"],
                        "threshold_policy": r.get("threshold_policy", {}),
                    }
                    for r in results
                ],
                "registry": str(reg_path),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
