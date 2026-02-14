# Next-Level UI Features Added

## Tabs
- Inference
- Evaluation
- Train Models
- Run History

## Inference
- Single model or all-model comparison
- KPI cards + pie/bar charts
- Saves each run through API-2

## Evaluation
- Single/all model evaluation from labeled CSV
- Accuracy, macro-F1, attack recall
- Confusion matrix view for single-model evaluation

## Training from UI
- Calls `POST /admin/train_model_zoo` on API-2
- Trains RF + XGBoost + MLP
- Reloads API-1 model registry automatically
- Displays champion and model metrics in charts/tables

## Large file readiness
- Streamlit upload limit set to 5000 MB
- API-1 uses chunked CSV processing
- API-2 streams files to API-1 to reduce memory pressure
