# Tech Stack (CSV-First 5G IDS)

## Goal
Build a production-style ML pipeline for 5G threat detection using existing CSV datasets only (no live 5G lab setup).

## Stack Choices
- Language: Python 3.11+
- Data processing: pandas, numpy, pyarrow
- ML models: scikit-learn (RandomForest), XGBoost, optional LightGBM, optional PyTorch MLP
- Imbalance handling: imbalanced-learn (SMOTE/undersampling), class weights
- API inference: FastAPI + Uvicorn
- Validation/config: pydantic, pyyaml
- Experiment tracking: MLflow (local file backend)
- Model serialization: joblib / ONNX (optional export)
- Dashboard: Streamlit (fastest), with Plotly for charts
- Testing: pytest
- Packaging/runtime: Docker + docker-compose

## Why this stack
- Fast to deliver for capstone timeline.
- Works well with mixed CSV schemas and tabular classification.
- Reproducible training/evaluation and easy demo deployment.

## Non-goals (for this version)
- No browser-side model training.
- No dependency on real-time packet capture.
- No mandatory 5G testbed deployment.
