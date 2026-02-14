from __future__ import annotations

import argparse
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import classification_report, confusion_matrix, f1_score
from sklearn.model_selection import train_test_split
from sklearn.semi_supervised import SelfTrainingClassifier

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


def evaluate(model: SelfTrainingClassifier, x_test: np.ndarray, y_test: np.ndarray) -> dict[str, object]:
    y_pred = model.predict(x_test)

    labels = sorted(set(y_test.tolist()))
    cm = confusion_matrix(y_test, y_pred, labels=labels)

    report = classification_report(
        y_test,
        y_pred,
        labels=labels,
        target_names=[CLASS_NAMES[l] for l in labels],
        output_dict=True,
        zero_division=0,
    )

    macro_f1 = f1_score(y_test, y_pred, average="macro")

    # Attack recall excludes benign class.
    attack_idxs = [i for i, l in enumerate(labels) if l != 0]
    if attack_idxs:
        recalls = [report[CLASS_NAMES[labels[i]]]["recall"] for i in attack_idxs]
        attack_recall = float(np.mean(recalls))
    else:
        attack_recall = 0.0

    return {
        "macro_f1": float(macro_f1),
        "attack_recall": attack_recall,
        "labels": labels,
        "classification_report": report,
        "confusion_matrix": cm.tolist(),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Train semi-supervised 5G IDS model")
    parser.add_argument("--data", type=Path, default=Path("data/raw/master_dataset.parquet"))
    parser.add_argument("--model-out", type=Path, default=Path("models/champion/self_training_rf.joblib"))
    parser.add_argument("--metrics-out", type=Path, default=Path("models/metrics.json"))
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--n-estimators", type=int, default=120)
    parser.add_argument("--max-unlabeled", type=int, default=120000)
    args = parser.parse_args()

    df = pd.read_parquet(args.data)
    x = df[FEATURE_COLUMNS].to_numpy(dtype=float)
    y = df["class_id"].to_numpy(dtype=int)

    labeled_mask = y >= 0
    unlabeled_mask = y < 0

    x_l, y_l = x[labeled_mask], y[labeled_mask]
    x_u = x[unlabeled_mask]

    if len(x_u) > args.max_unlabeled:
        rng = np.random.default_rng(args.seed)
        idx = rng.choice(len(x_u), size=args.max_unlabeled, replace=False)
        x_u = x_u[idx]

    x_train_l, x_test, y_train_l, y_test = train_test_split(
        x_l,
        y_l,
        test_size=0.2,
        random_state=args.seed,
        stratify=y_l,
    )

    if len(x_u) > 0:
        x_train = np.vstack([x_train_l, x_u])
        y_train = np.concatenate([y_train_l, np.full(len(x_u), -1, dtype=int)])
    else:
        x_train = x_train_l
        y_train = y_train_l

    base = RandomForestClassifier(
        n_estimators=args.n_estimators,
        max_depth=None,
        min_samples_leaf=2,
        class_weight="balanced_subsample",
        random_state=args.seed,
        n_jobs=1,
    )

    model = SelfTrainingClassifier(
        estimator=base,
        threshold=0.85,
        criterion="threshold",
        max_iter=10,
        verbose=True,
    )

    model.fit(x_train, y_train)

    metrics = evaluate(model, x_test, y_test)
    metrics["dataset"] = {
        "rows_total": int(len(df)),
        "rows_labeled": int(labeled_mask.sum()),
        "rows_unlabeled": int(unlabeled_mask.sum()),
    }

    args.model_out.parent.mkdir(parents=True, exist_ok=True)
    args.metrics_out.parent.mkdir(parents=True, exist_ok=True)

    joblib.dump(model, args.model_out)
    with args.metrics_out.open("w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2)

    print(f"Model saved: {args.model_out}")
    print(f"Metrics saved: {args.metrics_out}")
    print(json.dumps({
        "macro_f1": metrics["macro_f1"],
        "attack_recall": metrics["attack_recall"],
        "rows_total": metrics["dataset"]["rows_total"],
        "rows_labeled": metrics["dataset"]["rows_labeled"],
        "rows_unlabeled": metrics["dataset"]["rows_unlabeled"],
    }, indent=2))


if __name__ == "__main__":
    main()
