from __future__ import annotations

import json
import io
from typing import Any

import joblib
import numpy as np
import pandas as pd
from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from pydantic import BaseModel, Field

from src.pipeline.dataset_builder import FEATURE_COLUMNS, build_feature_vector, canonical_label

CLASS_NAMES = {
    0: "benign",
    1: "flooding",
    2: "fuzzing",
    3: "replay",
    4: "pfcp_dos",
}
NAME_TO_CLASS = {v: k for k, v in CLASS_NAMES.items()}

ATTACK_CLASSES = [1, 2, 3, 4]
ALL_CLASSES = sorted(CLASS_NAMES.keys())

LEGACY_MODEL_PATH = "models/champion/self_training_rf.joblib"
ZOO_REGISTRY_PATH = "models/zoo/registry.json"

CHUNK_SIZE = 50_000
MAX_DETAILED_PREDICTIONS = 50_000


class PredictRowsRequest(BaseModel):
    rows: list[dict[str, Any]] = Field(default_factory=list)


class PredictionRecord(BaseModel):
    row_id: int
    class_id: int
    class_name: str
    confidence: float


class PredictResponse(BaseModel):
    model_name: str
    total_rows: int
    malicious_rows: int
    benign_rows: int
    risk_score: float
    class_counts: dict[str, int]
    predictions: list[PredictionRecord]
    predictions_truncated: bool = False


app = FastAPI(title="5G IDS API-1", version="0.4.0")
model_store: dict[str, Any] = {}
champion_model: str | None = None
model_metrics: dict[str, dict[str, Any]] = {}
threshold_policies: dict[str, dict[int, float]] = {}


def class_ordered_proba(model, x: np.ndarray) -> np.ndarray:
    proba = model.predict_proba(x)
    cls = getattr(model, "classes_", np.asarray(ALL_CLASSES))
    out = np.zeros((len(x), len(ALL_CLASSES)), dtype=float)
    pos = {int(c): i for i, c in enumerate(ALL_CLASSES)}
    for j, c in enumerate(cls):
        c_int = int(c)
        if c_int in pos:
            out[:, pos[c_int]] = proba[:, j]
    return out


def predict_with_threshold_policy(
    proba: np.ndarray,
    thresholds: dict[int, float] | None,
) -> tuple[np.ndarray, np.ndarray]:
    if not thresholds:
        idx = np.argmax(proba, axis=1)
        y_pred = np.asarray([ALL_CLASSES[i] for i in idx], dtype=int)
        conf = np.max(proba, axis=1)
        return y_pred, conf

    class_to_idx = {c: i for i, c in enumerate(ALL_CLASSES)}
    idx = np.argmax(proba, axis=1)
    y_pred = np.asarray([ALL_CLASSES[i] for i in idx], dtype=int)
    conf = np.max(proba, axis=1)
    benign_idx = class_to_idx.get(0)

    for i in range(len(y_pred)):
        p_benign = float(proba[i, benign_idx]) if benign_idx is not None else 0.0
        candidates: list[tuple[int, float]] = []
        for c in ATTACK_CLASSES:
            p_idx = class_to_idx[c]
            p = float(proba[i, p_idx])
            thr = float(thresholds.get(c, 0.5))
            strong_vs_benign = (p >= p_benign + 0.10) if benign_idx is not None else True
            if thr > 0 and p >= thr and strong_vs_benign:
                candidates.append((c, p / thr))

        if candidates:
            chosen = max(candidates, key=lambda x: x[1])[0]
            p_idx = class_to_idx[chosen]
            y_pred[i] = chosen
            conf[i] = float(proba[i, p_idx])

    return y_pred, conf


def load_models() -> None:
    global model_store, champion_model, model_metrics, threshold_policies
    if model_store:
        return

    try:
        with open(ZOO_REGISTRY_PATH, encoding="utf-8") as f:
            reg = json.load(f)
        champion_model = reg.get("champion_model")
        for m in reg.get("models", []):
            name = m["model_name"]
            path = m["model_path"]
            model_store[name] = joblib.load(path)
            model_metrics[name] = {
                "accuracy": m.get("accuracy"),
                "macro_f1": m.get("macro_f1"),
                "attack_recall": m.get("attack_recall"),
                "selection_score": m.get("selection_score"),
            }
            raw_thr = m.get("threshold_policy") or {}
            threshold_policies[name] = {int(k): float(v) for k, v in raw_thr.items()}
    except FileNotFoundError:
        pass

    if not model_store:
        try:
            model_store["self_training_rf"] = joblib.load(LEGACY_MODEL_PATH)
            champion_model = "self_training_rf"
            threshold_policies["self_training_rf"] = {}
        except FileNotFoundError as exc:
            raise RuntimeError("No model artifacts found. Train models first.") from exc

    if champion_model not in model_store:
        champion_model = next(iter(model_store.keys()))


def get_model(name: str | None = None):
    load_models()
    if not name:
        return champion_model, model_store[champion_model]
    if name not in model_store:
        raise HTTPException(status_code=404, detail=f"Unknown model '{name}'")
    return name, model_store[name]


def rows_to_features(rows: list[dict[str, Any]]) -> np.ndarray:
    feature_rows = [build_feature_vector(r) for r in rows]
    return np.asarray(feature_rows, dtype=float)


def infer_arrays(model_name: str, model, x: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    proba = class_ordered_proba(model, x)
    thr = threshold_policies.get(model_name, {})
    return predict_with_threshold_policy(proba, thr)


def summarize_from_predictions(
    model_name: str,
    y_pred: np.ndarray,
    conf: np.ndarray,
    start_row: int = 0,
    include_predictions: bool = True,
) -> tuple[dict[str, int], list[PredictionRecord], bool]:
    counts: dict[str, int] = {v: 0 for v in CLASS_NAMES.values()}
    preds: list[PredictionRecord] = []
    truncated = False

    for i, c in enumerate(y_pred.tolist()):
        c_int = int(c)
        class_name = CLASS_NAMES.get(c_int, "unknown")
        counts[class_name] = counts.get(class_name, 0) + 1

        if include_predictions:
            if len(preds) < MAX_DETAILED_PREDICTIONS:
                preds.append(
                    PredictionRecord(
                        row_id=start_row + i,
                        class_id=c_int,
                        class_name=class_name,
                        confidence=round(float(conf[i]), 6),
                    )
                )
            else:
                truncated = True

    return counts, preds, truncated


def merge_counts(acc: dict[str, int], chunk: dict[str, int]) -> None:
    for k, v in chunk.items():
        acc[k] = acc.get(k, 0) + int(v)


def make_predict_response(model_name: str, counts: dict[str, int], predictions: list[PredictionRecord], total_rows: int, truncated: bool) -> PredictResponse:
    benign = counts.get("benign", 0)
    malicious = max(total_rows - benign, 0)
    risk_score = round((malicious / total_rows) * 100, 2) if total_rows else 0.0
    return PredictResponse(
        model_name=model_name,
        total_rows=total_rows,
        malicious_rows=malicious,
        benign_rows=benign,
        risk_score=risk_score,
        class_counts=counts,
        predictions=predictions,
        predictions_truncated=truncated,
    )


def metrics_from_confusion(cm: np.ndarray) -> dict[str, Any]:
    labels = ALL_CLASSES
    per_class: dict[str, Any] = {}
    recalls = []
    f1s = []
    total = int(cm.sum())
    correct = int(np.trace(cm))

    for i, cls in enumerate(labels):
        tp = cm[i, i]
        fp = cm[:, i].sum() - tp
        fn = cm[i, :].sum() - tp
        support = cm[i, :].sum()
        precision = float(tp / (tp + fp)) if (tp + fp) > 0 else 0.0
        recall = float(tp / (tp + fn)) if (tp + fn) > 0 else 0.0
        f1 = float(2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
        per_class[CLASS_NAMES[cls]] = {
            "precision": precision,
            "recall": recall,
            "f1-score": f1,
            "support": int(support),
        }
        recalls.append(recall)
        f1s.append(f1)

    attack_recalls = [per_class[CLASS_NAMES[c]]["recall"] for c in ATTACK_CLASSES]
    return {
        "accuracy": float(correct / total) if total else 0.0,
        "macro_f1": float(np.mean(f1s)) if f1s else 0.0,
        "attack_recall": float(np.mean(attack_recalls)) if attack_recalls else 0.0,
        "classification_report": per_class,
        "confusion_matrix": cm.tolist(),
        "labels": labels,
    }


def parse_truth_labels(df: pd.DataFrame, source_name: str) -> np.ndarray:
    y_true = []
    label_col = None
    for col in df.columns:
        if col.lower() == "label":
            label_col = col
            break
    if not label_col:
        raise HTTPException(status_code=400, detail="CSV must include a label column for evaluation")

    for raw in df[label_col].astype(str).tolist():
        name, _ = canonical_label(raw, source_name)
        y_true.append(NAME_TO_CLASS.get(name, 0))
    return np.asarray(y_true, dtype=int)


@app.get("/health")
def health() -> dict[str, Any]:
    try:
        load_models()
        return {
            "status": "ok",
            "model_loaded": True,
            "feature_columns": FEATURE_COLUMNS,
            "champion_model": champion_model,
            "models": list(model_store.keys()),
        }
    except Exception as exc:
        return {"status": "degraded", "model_loaded": False, "error": str(exc)}


@app.get("/models")
def models() -> dict[str, Any]:
    load_models()
    return {
        "champion_model": champion_model,
        "models": [
            {
                "model_name": name,
                **model_metrics.get(name, {}),
                "threshold_policy": threshold_policies.get(name, {}),
            }
            for name in model_store.keys()
        ],
    }


@app.post("/reload_models")
def reload_models() -> dict[str, Any]:
    global model_store, champion_model, model_metrics, threshold_policies
    model_store = {}
    champion_model = None
    model_metrics = {}
    threshold_policies = {}
    load_models()
    return {
        "status": "ok",
        "champion_model": champion_model,
        "models": list(model_store.keys()),
    }


@app.post("/predict_rows", response_model=PredictResponse)
def predict_rows(
    req: PredictRowsRequest,
    model: str | None = Query(default=None, description="Model name from /models"),
) -> PredictResponse:
    if not req.rows:
        raise HTTPException(status_code=400, detail="rows must not be empty")

    model_name, m = get_model(model)
    x = rows_to_features(req.rows)
    y_pred, conf = infer_arrays(model_name, m, x)
    counts, preds, truncated = summarize_from_predictions(model_name, y_pred, conf, include_predictions=True)
    return make_predict_response(model_name, counts, preds, len(req.rows), truncated)


@app.post("/predict_csv", response_model=PredictResponse)
async def predict_csv(
    file: UploadFile = File(...),
    model: str | None = Query(default=None, description="Model name from /models"),
    include_predictions: bool = Query(default=True),
) -> PredictResponse:
    if not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only .csv files are supported")

    model_name, m = get_model(model)
    total_rows = 0
    total_counts: dict[str, int] = {v: 0 for v in CLASS_NAMES.values()}
    all_preds: list[PredictionRecord] = []
    truncated = False

    try:
        for chunk in pd.read_csv(file.file, chunksize=CHUNK_SIZE):
            rows = chunk.to_dict(orient="records")
            x = rows_to_features(rows)
            y_pred, conf = infer_arrays(model_name, m, x)
            counts, preds, chunk_trunc = summarize_from_predictions(
                model_name,
                y_pred,
                conf,
                start_row=total_rows,
                include_predictions=include_predictions,
            )
            merge_counts(total_counts, counts)
            if include_predictions and len(all_preds) < MAX_DETAILED_PREDICTIONS:
                remaining = MAX_DETAILED_PREDICTIONS - len(all_preds)
                all_preds.extend(preds[:remaining])
            total_rows += len(rows)
            truncated = truncated or chunk_trunc or (include_predictions and len(all_preds) >= MAX_DETAILED_PREDICTIONS)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid CSV: {exc}") from exc

    if total_rows == 0:
        raise HTTPException(status_code=400, detail="CSV has no data rows")

    return make_predict_response(model_name, total_counts, all_preds if include_predictions else [], total_rows, truncated if include_predictions else False)


@app.post("/predict_csv_all")
async def predict_csv_all(
    file: UploadFile = File(...),
    include_predictions: bool = Query(default=False),
) -> dict[str, Any]:
    if not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only .csv files are supported")

    load_models()
    total_rows = 0
    model_counts: dict[str, dict[str, int]] = {
        n: {v: 0 for v in CLASS_NAMES.values()} for n in model_store.keys()
    }
    out: dict[str, Any] = {
        "champion_model": champion_model,
        "total_rows": 0,
        "models": {},
    }

    try:
        await file.seek(0)
        for chunk in pd.read_csv(file.file, chunksize=CHUNK_SIZE):
            rows = chunk.to_dict(orient="records")
            x = rows_to_features(rows)
            for name, m in model_store.items():
                y_pred, conf = infer_arrays(name, m, x)
                counts, _, _ = summarize_from_predictions(
                    name,
                    y_pred,
                    conf,
                    include_predictions=False,
                )
                merge_counts(model_counts[name], counts)
            total_rows += len(rows)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid CSV: {exc}") from exc

    if total_rows == 0:
        raise HTTPException(status_code=400, detail="CSV has no data rows")

    out["total_rows"] = total_rows
    for name, counts in model_counts.items():
        res = make_predict_response(name, counts, [], total_rows, False)
        out["models"][name] = {
            "model_name": res.model_name,
            "total_rows": res.total_rows,
            "malicious_rows": res.malicious_rows,
            "benign_rows": res.benign_rows,
            "risk_score": res.risk_score,
            "class_counts": res.class_counts,
            "metrics": model_metrics.get(name, {}),
            "threshold_policy": threshold_policies.get(name, {}),
            "predictions_truncated": False,
            "predictions": [],
        }

    return out


@app.post("/evaluate_csv")
async def evaluate_csv(
    file: UploadFile = File(...),
    model: str | None = Query(default=None),
) -> dict[str, Any]:
    if not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only .csv files are supported")

    model_name, m = get_model(model)
    cm = np.zeros((len(ALL_CLASSES), len(ALL_CLASSES)), dtype=np.int64)
    total_rows = 0

    try:
        for chunk in pd.read_csv(file.file, chunksize=CHUNK_SIZE):
            y_true = parse_truth_labels(chunk, file.filename)
            rows = chunk.to_dict(orient="records")
            x = rows_to_features(rows)
            y_pred, _ = infer_arrays(model_name, m, x)
            for t, p in zip(y_true.tolist(), y_pred.tolist()):
                cm[int(t), int(p)] += 1
            total_rows += len(rows)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid CSV for evaluation: {exc}") from exc

    if total_rows == 0:
        raise HTTPException(status_code=400, detail="CSV has no data rows")

    metrics = metrics_from_confusion(cm)
    return {
        "mode": "single",
        "model_name": model_name,
        "total_rows": total_rows,
        **metrics,
        "threshold_policy": threshold_policies.get(model_name, {}),
    }


@app.post("/evaluate_csv_all")
async def evaluate_csv_all(file: UploadFile = File(...)) -> dict[str, Any]:
    if not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only .csv files are supported")

    load_models()
    cms = {
        name: np.zeros((len(ALL_CLASSES), len(ALL_CLASSES)), dtype=np.int64)
        for name in model_store.keys()
    }
    total_rows = 0

    try:
        await file.seek(0)
        for chunk in pd.read_csv(file.file, chunksize=CHUNK_SIZE):
            y_true = parse_truth_labels(chunk, file.filename)
            rows = chunk.to_dict(orient="records")
            x = rows_to_features(rows)
            for name, m in model_store.items():
                y_pred, _ = infer_arrays(name, m, x)
                cm = cms[name]
                for t, p in zip(y_true.tolist(), y_pred.tolist()):
                    cm[int(t), int(p)] += 1
            total_rows += len(rows)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid CSV for evaluation: {exc}") from exc

    if total_rows == 0:
        raise HTTPException(status_code=400, detail="CSV has no data rows")

    out = {
        "mode": "all",
        "champion_model": champion_model,
        "total_rows": total_rows,
        "models": {},
    }

    for name in model_store.keys():
        cm = cms[name]
        metrics = metrics_from_confusion(cm)
        out["models"][name] = {
            "model_name": name,
            **metrics,
            "threshold_policy": threshold_policies.get(name, {}),
            "train_metrics": model_metrics.get(name, {}),
        }

    return out
