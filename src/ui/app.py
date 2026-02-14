from __future__ import annotations

import io
import os
from pathlib import Path
from datetime import datetime

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import requests
import streamlit as st

try:
    from streamlit_autorefresh import st_autorefresh
except Exception:  # pragma: no cover
    st_autorefresh = None


def get_json(url: str, timeout: int = 60):
    r = requests.get(url, timeout=timeout)
    r.raise_for_status()
    return r.json()


def post(url: str, params: dict | None = None, timeout: int = 60):
    r = requests.post(url, params=params, timeout=timeout)
    r.raise_for_status()
    return r.json()


def post_json(url: str, json_body: dict, params: dict | None = None, timeout: int = 60):
    r = requests.post(url, params=params, json=json_body, timeout=timeout)
    r.raise_for_status()
    return r.json()


def post_upload(url: str, uploaded_file, params: dict | None = None, timeout: int = 1800):
    # Stream the file object to avoid loading multi-GB CSVs into RAM.
    uploaded_file.seek(0)
    files = {"file": (uploaded_file.name, uploaded_file, "text/csv")}
    r = requests.post(url, params=params, files=files, timeout=timeout)
    r.raise_for_status()
    return r.json()


st.set_page_config(page_title="5G IDS Control Center", layout="wide")


def _default_url(env_value: str | None, *, docker_default: str, local_default: str) -> str:
    if env_value:
        return env_value
    # When UI runs inside Docker, 127.0.0.1 points to the UI container, not API containers.
    if Path("/.dockerenv").exists():
        return docker_default
    return local_default


# Sidebar
st.sidebar.title("5G IDS")
_IN_DOCKER = Path("/.dockerenv").exists()
_API2_DEFAULT = _default_url(os.getenv("API2_BASE_URL"), docker_default="http://api2:8002", local_default="http://127.0.0.1:8002")

# Make the app feel like a web app: hide endpoint knobs by default.
override = False
if not _IN_DOCKER:
    override = st.sidebar.toggle("Override API-2 URL", value=False, help="Only enable this if you are running API-2 outside Docker.")
else:
    st.sidebar.caption("Running in Docker: using internal service URLs.")
if not override:
    API2_URL = _API2_DEFAULT
else:
    if "API2_URL" not in st.session_state:
        st.session_state["API2_URL"] = _API2_DEFAULT
    API2_URL = st.sidebar.text_input("API-2 URL", key="API2_URL")
    if st.sidebar.button("Reset URLs"):
        st.session_state["API2_URL"] = _API2_DEFAULT
        st.rerun()

if _IN_DOCKER and (("127.0.0.1" in API2_URL) or ("localhost" in API2_URL)):
    st.sidebar.error("UI is inside Docker; API-2 must be `http://api2:8002` (not 127.0.0.1).")

page = st.sidebar.radio(
    "Navigate",
    ["Dashboard", "Datasets", "Inference", "Evaluation", "Training Summary", "Train Models", "Jobs", "Lab", "Run History"],
    index=0,
)

st.sidebar.divider()

# Status
api1_ok = False
api2_ok = False
models_payload = {"models": [], "champion_model": None}

try:
    h2 = get_json(f"{API2_URL}/health", timeout=10)
    api2_ok = h2.get("status") == "ok"
    st.sidebar.success(f"API-2: {h2.get('status','?')}")
except Exception as exc:
    st.sidebar.error("API-2 unreachable")
    st.sidebar.caption(str(exc)[:200])

try:
    h1 = get_json(f"{API2_URL}/api1/health", timeout=10)
    api1_ok = h1.get("status") == "ok"
    st.sidebar.success(f"API-1: {h1.get('status','?')}")
    st.sidebar.caption(f"Champion: {h1.get('champion_model','-')}")
except Exception as exc:
    st.sidebar.error("API-1 unreachable (via API-2)")
    st.sidebar.caption(str(exc)[:200])

try:
    models_payload = get_json(f"{API2_URL}/api1/models", timeout=20)
    st.sidebar.info(f"Models: {len(models_payload.get('models', []))}")
except Exception as exc:
    st.sidebar.warning("No model registry")
    st.sidebar.caption(str(exc)[:160])

model_names = [m.get("model_name") for m in models_payload.get("models", [])]
champion = models_payload.get("champion_model")
default_idx = model_names.index(champion) if champion in model_names else 0

st.title("5G IDS Control Center")
st.caption("CSV-first 5G intrusion detection with model zoo, evaluation, jobs, and lab dataset generation.")


def dashboard_page() -> None:
    st.subheader("Dashboard")

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("API-1", "ok" if api1_ok else "down")
    c2.metric("API-2", "ok" if api2_ok else "down")
    c3.metric("Models", len(models_payload.get("models", [])))

    try:
        jobs = get_json(f"{API2_URL}/jobs", timeout=20).get("jobs", [])
        c4.metric("Jobs", len(jobs))
    except Exception:
        c4.metric("Jobs", "-")

    if api1_ok:
        champ = (models_payload or {}).get("champion_model")
        if champ:
            st.caption(f"Champion model: `{champ}`")

    if api2_ok:
        try:
            ds = get_json(f"{API2_URL}/datasets?limit=1000", timeout=30).get("datasets", [])
            df = pd.DataFrame(ds)
            if not df.empty:
                k1, k2 = st.columns(2)
                k1.metric("Registered CSVs", len(df))
                if "bytes" in df.columns:
                    k2.metric("Total bytes", f"{int(df['bytes'].sum()):,}")
                if "bytes" in df.columns:
                    st.plotly_chart(px.histogram(df, x="bytes", nbins=40, title="Dataset Size Distribution (bytes)"), use_container_width=True)
        except Exception:
            pass

    if api2_ok:
        st.divider()
        st.subheader("Latest Training Evidence")
        try:
            summ = get_json(f"{API2_URL}/training/summary", timeout=30)
            champ = summ.get("champion") or {}
            if champ:
                m1, m2, m3, m4 = st.columns(4)
                m1.metric("Champion", str(champ.get("model_name")))
                m2.metric("Accuracy", f"{float(champ.get('accuracy') or 0):.4f}")
                m3.metric("Binary Acc", f"{float(champ.get('binary_accuracy') or 0):.4f}")
                m4.metric("Attack Recall", f"{float(champ.get('binary_attack_recall') or 0):.4f}")
        except Exception:
            pass

        cdl1, cdl2, cdl3 = st.columns(3)
        if cdl1.button("Open TRAINING_REPORT.md"):
            try:
                md = requests.get(f"{API2_URL}/evidence/training_report.md", timeout=30).text
                st.code(md[:6000])
            except Exception as exc:
                st.error(f"Could not fetch report: {exc}")
        if cdl2.button("Download TRAINING_REPORT.json"):
            try:
                js = requests.get(f"{API2_URL}/evidence/training_report.json", timeout=30).content
                st.download_button("Download", data=js, file_name="TRAINING_REPORT.json", mime="application/json")
            except Exception as exc:
                st.error(f"Could not fetch report JSON: {exc}")
        if cdl3.button("List training runs/logs"):
            try:
                runs = get_json(f"{API2_URL}/evidence/training_runs?limit=20", timeout=30).get("runs", [])
                st.json(runs)
            except Exception as exc:
                st.error(f"Could not list evidence: {exc}")


def inference_page() -> None:
    st.subheader("Inference")

    mode = st.radio("Mode", ["single", "all"], horizontal=True)
    selected_model = None
    if mode == "single":
        selected_model = st.selectbox("Model", model_names, index=default_idx if model_names else None) if model_names else None

    src = st.radio("CSV source", ["Upload (browser)", "Dataset (DB)", "Server file (mounted)"], horizontal=True)
    file = None
    server_path = None
    dataset_id = None
    if src == "Upload (browser)":
        file = st.file_uploader("Upload CSV", type=["csv"])
        if file is None:
            st.info("Upload a CSV to run inference.")
            return
    elif src == "Dataset (DB)":
        cscan1, cscan2, cscan3 = st.columns([2, 1, 1])
        scan_root = cscan1.text_input("Scan root (relative)", value="data/external")
        scan_max = int(cscan2.number_input("Max files", min_value=1, max_value=20000, value=5000, step=100))
        if cscan3.button("Scan/register CSVs"):
            try:
                out = post(f"{API2_URL}/datasets/scan", params={"root": scan_root, "max_files": scan_max}, timeout=3600)
                st.success(f"Registered: {out.get('count')}")
            except Exception as exc:
                st.error(f"Scan failed: {exc}")

        try:
            datasets = get_json(f"{API2_URL}/datasets?limit=500", timeout=60).get("datasets", [])
        except Exception as exc:
            st.error(f"Could not load datasets: {exc}")
            return
        if not datasets:
            st.info("No datasets registered yet. Click Scan/register CSVs.")
            return

        ds_label = lambda d: f"{d.get('dataset_id')} | {d.get('filename')} | {d.get('relative_path') or d.get('path')}"
        selected = st.selectbox("Dataset", datasets, format_func=ds_label)
        dataset_id = selected.get("dataset_id")
        st.caption(f"Path: {selected.get('path')}")
    else:
        st.caption("Uses files available inside the UI container at `/app/data/raw` (no browser upload).")
        server_path = st.text_input("CSV path (relative to /app/data/raw)", value="")
        if not server_path.strip():
            st.info("Enter a CSV path (example: `5GDatasets/csv/005-icmp-flood.csv`).")
            return

    if file is not None:
        # Preview from a small sample so huge files don't get fully read into memory.
        file.seek(0)
        sample = file.read(2 * 1024 * 1024)
        try:
            preview = pd.read_csv(io.BytesIO(sample), nrows=12)
            st.dataframe(preview, use_container_width=True)
        except Exception:
            st.info("Preview unavailable (CSV may be very wide or require different parsing).")

    cbtn1, cbtn2 = st.columns(2)

    if cbtn1.button("Run Inference (sync)", type="primary"):
        try:
            if src == "Server file (mounted)":
                st.warning("For server-side files, use async jobs (sync runs require upload).")
                return
            if mode == "all":
                if src == "Dataset (DB)":
                    out = post(f"{API2_URL}/runs/from_dataset/{int(dataset_id)}", params={"mode": "all"}, timeout=3600)
                else:
                    out = post_upload(f"{API2_URL}/runs", file, params={"mode": "all"}, timeout=3600)
                detail = get_json(f"{API2_URL}/runs/{out['run_id']}", timeout=120)
                st.success(f"Run created: {out['run_id']}")
                models = detail.get("api1_response", {}).get("models", {})
                rows = []
                for k, v in models.items():
                    rows.append(
                        {
                            "model": k,
                            "risk_score": v.get("risk_score"),
                            "malicious_rows": v.get("malicious_rows"),
                            "benign_rows": v.get("benign_rows"),
                            "macro_f1": (v.get("metrics") or {}).get("macro_f1"),
                            "attack_recall": (v.get("metrics") or {}).get("attack_recall"),
                        }
                    )
                df = pd.DataFrame(rows).sort_values(["macro_f1", "attack_recall"], ascending=False)
                st.dataframe(df, use_container_width=True)
                st.plotly_chart(px.bar(df, x="model", y="risk_score", title="Risk Score by Model"), use_container_width=True)
            else:
                params = {"mode": "single"}
                if selected_model:
                    params["model"] = selected_model
                if src == "Dataset (DB)":
                    out = post(f"{API2_URL}/runs/from_dataset/{int(dataset_id)}", params=params, timeout=3600)
                else:
                    out = post_upload(f"{API2_URL}/runs", file, params=params, timeout=3600)
                detail = get_json(f"{API2_URL}/runs/{out['run_id']}", timeout=120)
                st.success(f"Run created: {out['run_id']}")
                pred = detail.get("api1_response", {})
                k1, k2, k3, k4 = st.columns(4)
                k1.metric("Rows", pred.get("total_rows", 0))
                k2.metric("Malicious", pred.get("malicious_rows", 0))
                k3.metric("Benign", pred.get("benign_rows", 0))
                k4.metric("Risk", f"{pred.get('risk_score', 0)}%")
                # More graphical "risk gauge"
                risk = float(pred.get("risk_score") or 0.0)
                fig = go.Figure(
                    go.Indicator(
                        mode="gauge+number",
                        value=risk,
                        title={"text": "Risk Score (%)"},
                        gauge={"axis": {"range": [0, 100]}},
                    )
                )
                st.plotly_chart(fig, use_container_width=True)
                counts = pred.get("class_counts", {})
                cdf = pd.DataFrame([{"class": k, "count": v} for k, v in counts.items()])
                st.plotly_chart(px.pie(cdf, names="class", values="count", title="Class Distribution"), use_container_width=True)
                st.plotly_chart(px.bar(cdf, x="class", y="count", title="Class Counts"), use_container_width=True)
        except Exception as exc:
            st.error(f"Inference failed: {exc}")

    if cbtn2.button("Queue Inference Job (async)"):
        try:
            params = {"mode": mode}
            if mode == "single" and selected_model:
                params["model"] = selected_model
            if src == "Upload (browser)":
                out = post_upload(f"{API2_URL}/jobs/predict", file, params=params, timeout=300)
            elif src == "Dataset (DB)":
                out = post(f"{API2_URL}/jobs/predict_dataset/{int(dataset_id)}", params=params, timeout=60)
            else:
                out = post_json(f"{API2_URL}/jobs/predict_path", {"path": server_path.strip()}, params=params, timeout=60)
            st.success(f"Queued job: {out.get('job_id')} (see Jobs page)")
        except Exception as exc:
            st.error(f"Queue failed: {exc}")


def evaluation_page() -> None:
    st.subheader("Evaluation")
    st.caption("Requires a CSV `label` column.")

    mode = st.radio("Mode", ["single", "all"], horizontal=True, key="eval_mode")
    selected_model_eval = None
    if mode == "single":
        selected_model_eval = st.selectbox("Model", model_names, index=default_idx if model_names else None, key="eval_model") if model_names else None

    src = st.radio("CSV source", ["Upload (browser)", "Dataset (DB)", "Server file (mounted)"], horizontal=True, key="eval_src")
    file = None
    server_path = None
    dataset_id = None
    if src == "Upload (browser)":
        file = st.file_uploader("Upload labeled CSV", type=["csv"], key="eval_file")
        if file is None:
            st.info("Upload a labeled CSV to evaluate.")
            return
    elif src == "Dataset (DB)":
        cscan1, cscan2, cscan3 = st.columns([2, 1, 1])
        scan_root = cscan1.text_input("Scan root (relative)", value="data/external", key="eval_scan_root")
        scan_max = int(cscan2.number_input("Max files", min_value=1, max_value=20000, value=5000, step=100, key="eval_scan_max"))
        if cscan3.button("Scan/register CSVs", key="eval_scan_btn"):
            try:
                out = post(f"{API2_URL}/datasets/scan", params={"root": scan_root, "max_files": scan_max}, timeout=3600)
                st.success(f"Registered: {out.get('count')}")
            except Exception as exc:
                st.error(f"Scan failed: {exc}")

        try:
            datasets = get_json(f"{API2_URL}/datasets?limit=500", timeout=60).get("datasets", [])
        except Exception as exc:
            st.error(f"Could not load datasets: {exc}")
            return
        if not datasets:
            st.info("No datasets registered yet. Click Scan/register CSVs.")
            return

        ds_label = lambda d: f"{d.get('dataset_id')} | {d.get('filename')} | {d.get('relative_path') or d.get('path')}"
        selected = st.selectbox("Dataset", datasets, format_func=ds_label, key="eval_ds")
        dataset_id = selected.get("dataset_id")
        st.caption(f"Path: {selected.get('path')}")
    else:
        st.caption("Uses files available inside the UI container at `/app/data/raw` (no browser upload).")
        server_path = st.text_input("CSV path (relative to /app/data/raw)", value="", key="eval_path")
        if not server_path.strip():
            st.info("Enter a CSV path to evaluate (example: `5GDatasets/csv/benignRequests_1.csv`).")
            return

    cbtn1, cbtn2 = st.columns(2)

    if cbtn1.button("Run Evaluation (sync)", type="primary"):
        try:
            if src == "Server file (mounted)":
                st.warning("For server-side files, use async jobs (sync runs require upload).")
                return
            if mode == "all":
                if src == "Dataset (DB)":
                    out = post(f"{API2_URL}/runs/evaluate/from_dataset/{int(dataset_id)}", params={"mode": "all"}, timeout=3600)
                else:
                    out = post_upload(f"{API2_URL}/runs/evaluate", file, params={"mode": "all"}, timeout=3600)
            else:
                params = {"mode": "single"}
                if selected_model_eval:
                    params["model"] = selected_model_eval
                if src == "Dataset (DB)":
                    out = post(f"{API2_URL}/runs/evaluate/from_dataset/{int(dataset_id)}", params=params, timeout=3600)
                else:
                    out = post_upload(f"{API2_URL}/runs/evaluate", file, params=params, timeout=3600)

            detail = get_json(f"{API2_URL}/runs/{out['run_id']}", timeout=120)
            st.success(f"Evaluation run: {out['run_id']}")
            payload = detail.get("api1_response", {})

            if mode == "all":
                rows = []
                for name, m in payload.get("models", {}).items():
                    rows.append({"model": name, "accuracy": m.get("accuracy"), "macro_f1": m.get("macro_f1"), "attack_recall": m.get("attack_recall")})
                df = pd.DataFrame(rows).sort_values(["attack_recall", "macro_f1"], ascending=False)
                st.dataframe(df, use_container_width=True)
                st.plotly_chart(px.bar(df, x="model", y=["accuracy", "macro_f1", "attack_recall"], barmode="group", title="Evaluation Metrics by Model"), use_container_width=True)
            else:
                st.write(f"Model: **{payload.get('model_name')}**")
                m1, m2, m3 = st.columns(3)
                m1.metric("Accuracy", f"{payload.get('accuracy',0):.4f}")
                m2.metric("Macro F1", f"{payload.get('macro_f1',0):.4f}")
                m3.metric("Attack Recall", f"{payload.get('attack_recall',0):.4f}")

                cm = payload.get("confusion_matrix", [])
                labels = payload.get("labels", [])
                if cm and labels:
                    cm_df = pd.DataFrame(cm, index=[str(x) for x in labels], columns=[str(x) for x in labels])
                    st.subheader("Confusion Matrix")
                    st.dataframe(cm_df, use_container_width=True)
                    try:
                        h = px.imshow(cm_df, text_auto=True, aspect="auto", title="Confusion Matrix Heatmap")
                        st.plotly_chart(h, use_container_width=True)
                    except Exception:
                        pass
        except Exception as exc:
            st.error(f"Evaluation failed: {exc}")

    if cbtn2.button("Queue Evaluation Job (async)"):
        try:
            params = {"mode": mode}
            if mode == "single" and selected_model_eval:
                params["model"] = selected_model_eval
            if src == "Upload (browser)":
                out = post_upload(f"{API2_URL}/jobs/evaluate", file, params=params, timeout=300)
            elif src == "Dataset (DB)":
                out = post(f"{API2_URL}/jobs/evaluate_dataset/{int(dataset_id)}", params=params, timeout=60)
            else:
                out = post_json(f"{API2_URL}/jobs/evaluate_path", {"path": server_path.strip()}, params=params, timeout=60)
            st.success(f"Queued job: {out.get('job_id')} (see Jobs page)")
        except Exception as exc:
            st.error(f"Queue failed: {exc}")


def datasets_page() -> None:
    st.subheader("Datasets (SQLite Index)")
    st.caption("Register CSVs once, then run inference/evaluation without uploading files again.")
    if not api2_ok:
        st.error("API-2 unreachable; cannot use dataset registry.")
        return

    c1, c2, c3 = st.columns([2, 1, 1])
    scan_root = c1.text_input("Scan root (relative)", value="data/external", key="ds_scan_root")
    scan_max = int(c2.number_input("Max files", min_value=1, max_value=20000, value=5000, step=100, key="ds_scan_max"))
    if c3.button("Scan/register CSVs", key="ds_scan_btn", type="primary"):
        try:
            out = post(f"{API2_URL}/datasets/scan", params={"root": scan_root, "max_files": scan_max}, timeout=3600)
            st.success(f"Registered: {out.get('count')}")
        except Exception as exc:
            st.error(f"Scan failed: {exc}")

    try:
        datasets = get_json(f"{API2_URL}/datasets?limit=1000", timeout=60).get("datasets", [])
    except Exception as exc:
        st.error(f"Could not load datasets: {exc}")
        return

    if not datasets:
        st.info("No datasets registered yet.")
        return

    df = pd.DataFrame(datasets)
    st.dataframe(df, use_container_width=True)
    if "filename" in df.columns:
        top = df["filename"].value_counts().head(25).reset_index()
        top.columns = ["filename", "count"]
        st.plotly_chart(px.bar(top, x="filename", y="count", title="Top Filenames"), use_container_width=True)

    st.divider()
    st.subheader("Training Pipeline (No Lab Needed)")
    st.caption("Build `data/raw/master_dataset.parquet` from `data/external`, then train the model zoo.")
    p1, p2 = st.columns(2)
    if p1.button("Queue: Build master dataset"):
        try:
            out = post(f"{API2_URL}/jobs/build_master_dataset", params={"external_dir": "data/external", "out": "data/raw/master_dataset.parquet"}, timeout=30)
            st.success(f"Queued job: {out.get('job_id')} (see Jobs page)")
        except Exception as exc:
            st.error(f"Queue failed: {exc}")
    if p2.button("Queue: Train model zoo"):
        try:
            out = post(f"{API2_URL}/jobs/train_model_zoo", params={"max_labeled": 120000, "seed": 42}, timeout=30)
            st.success(f"Queued job: {out.get('job_id')} (see Jobs page)")
        except Exception as exc:
            st.error(f"Queue failed: {exc}")


def train_page() -> None:
    st.subheader("Train / Retrain Model Zoo")
    st.caption("Use Jobs for background training; sync is still available.")

    t1, t2 = st.columns(2)
    max_labeled = t1.number_input("Max labeled rows", min_value=20000, max_value=500000, value=100000, step=5000)
    seed = t2.number_input("Seed", min_value=1, max_value=9999, value=42)

    ctrain1, ctrain2 = st.columns(2)
    if ctrain1.button("Train (sync)", type="primary"):
        try:
            out = post(f"{API2_URL}/admin/train_model_zoo", params={"max_labeled": int(max_labeled), "seed": int(seed)}, timeout=7200)
            st.success(f"Training complete. Champion: {out.get('champion_model')}")
            df = pd.DataFrame(out.get("models", []))
            if not df.empty:
                st.dataframe(df, use_container_width=True)
                st.plotly_chart(px.bar(df, x="model_name", y=["accuracy", "macro_f1", "attack_recall", "selection_score"], barmode="group", title="Training Results"), use_container_width=True)
        except Exception as exc:
            st.error(f"Training failed: {exc}")

    if ctrain2.button("Queue training job"):
        try:
            out = post(f"{API2_URL}/jobs/train_model_zoo", params={"max_labeled": int(max_labeled), "seed": int(seed)}, timeout=120)
            st.success(f"Queued job: {out.get('job_id')} (see Jobs page)")
        except Exception as exc:
            st.error(f"Queue failed: {exc}")

    st.divider()
    st.subheader("One-Click Pipeline")
    st.caption("Build master dataset from all CSVs in `data/external`, then train the model zoo.")
    if st.button("Queue: Build + Train (pipeline)", type="primary"):
        try:
            out = post(
                f"{API2_URL}/jobs/retrain_pipeline",
                params={
                    "external_dir": "data/external",
                    "out": "data/raw/master_dataset.parquet",
                    "max_labeled": int(max_labeled),
                    "seed": int(seed),
                },
                timeout=30,
            )
            st.success(f"Queued job: {out.get('job_id')} (see Jobs page)")
        except Exception as exc:
            st.error(f"Queue failed: {exc}")


def jobs_page() -> None:
    st.subheader("Background Jobs")

    jc1, jc2, jc3 = st.columns([1, 1, 2])
    auto_refresh = jc1.toggle("Auto-refresh", value=True)
    refresh_sec = int(jc2.number_input("Interval (sec)", min_value=2, max_value=60, value=5, step=1))
    jc3.caption("Poll job progress continuously.")

    if st.button("Refresh now"):
        st.rerun()

    if auto_refresh:
        if st_autorefresh is not None:
            st_autorefresh(interval=refresh_sec * 1000, key="jobs_tick")
        else:
            st.info("Install `streamlit-autorefresh` for timed polling; using manual refresh only.")

    try:
        jobs = get_json(f"{API2_URL}/jobs", timeout=60).get("jobs", [])
        if not jobs:
            st.info("No jobs yet")
            return

        jdf = pd.DataFrame(jobs)
        cols = [
            "job_id",
            "job_type",
            "status",
            "stage",
            "progress",
            "eta_seconds",
            "bytes_done",
            "bytes_total",
            "message",
            "created_at",
            "started_at",
            "finished_at",
        ]
        view_cols = [c for c in cols if c in jdf.columns]
        st.dataframe(jdf[view_cols], use_container_width=True)
        jid = st.selectbox("Job details", [j["job_id"] for j in jobs])
        jd = get_json(f"{API2_URL}/jobs/{jid}", timeout=60)
        st.progress(float(jd.get("progress", 0.0)))
        meta1, meta2, meta3, meta4 = st.columns(4)
        meta1.metric("Status", str(jd.get("status")))
        meta2.metric("Stage", str(jd.get("stage", "-")))
        eta = jd.get("eta_seconds")
        meta3.metric("ETA (sec)", f"{eta:.1f}" if isinstance(eta, (int, float)) else "-")
        bt = jd.get("bytes_total")
        bd = jd.get("bytes_done")
        if isinstance(bt, int) and bt > 0 and isinstance(bd, int):
            meta4.metric("Uploaded", f"{bd/1e6:.1f}MB / {bt/1e6:.1f}MB")
        else:
            meta4.metric("Uploaded", "-")
        st.json({k: v for k, v in jd.items() if k not in {"stdout_tail", "stderr_tail"}})
        with st.expander("stdout tail"):
            st.code(jd.get("stdout_tail", ""))
        with st.expander("stderr tail"):
            st.code(jd.get("stderr_tail", ""))

        run_id = (jd.get("result") or {}).get("run_id")
        if run_id:
            st.markdown(f"Run report id: `{run_id}`")
            if st.button("Open run report"):
                run = get_json(f"{API2_URL}/runs/{run_id}", timeout=60)
                st.json(run)
    except Exception as exc:
        st.error(f"Could not load jobs: {exc}")


def lab_page() -> None:
    st.subheader("Lab Dataset Generator")

    l1, l2, l3 = st.columns(3)
    rows = l1.number_input("Rows", min_value=1000, max_value=2_000_000, value=50000, step=1000)
    seed = l2.number_input("Seed", min_value=1, max_value=9999, value=42)
    benign_ratio = l3.slider("Benign ratio", min_value=0.1, max_value=0.95, value=0.55, step=0.05)

    if st.button("Generate lab CSV", type="primary"):
        try:
            out = post(f"{API2_URL}/lab/generate_demo_csv", params={"rows": int(rows), "seed": int(seed), "benign_ratio": float(benign_ratio)}, timeout=1800)
            st.success(f"Generated: {out.get('file')}")
        except Exception as exc:
            st.error(f"Lab generation failed: {exc}")

    try:
        exports = get_json(f"{API2_URL}/lab/exports", timeout=60).get("exports", [])
        if exports:
            st.dataframe(pd.DataFrame(exports), use_container_width=True)
        else:
            st.info("No lab exports yet")
    except Exception as exc:
        st.error(f"Could not list lab exports: {exc}")


def history_page() -> None:
    st.subheader("Run History")
    try:
        runs = get_json(f"{API2_URL}/runs", timeout=60).get("runs", [])
        if not runs:
            st.info("No runs found yet")
            return

        rdf = pd.DataFrame(runs)
        st.dataframe(rdf, use_container_width=True)
        run_id = st.selectbox("Open run", [r["run_id"] for r in runs])
        detail = get_json(f"{API2_URL}/runs/{run_id}", timeout=60)
        st.json(detail.get("summary", {}))
        with st.expander("Full report"):
            st.json(detail)
    except Exception as exc:
        st.error(f"Could not load run history: {exc}")


def training_summary_page() -> None:
    st.subheader("Training Summary")
    st.caption("Current champion metrics, how training works, and any recorded iteration history.")
    if not api2_ok:
        st.error("API-2 unreachable")
        return

    try:
        summary = get_json(f"{API2_URL}/training/summary", timeout=60)
    except Exception as exc:
        st.error(f"Could not load training summary: {exc}")
        return

    champ = summary.get("champion") or {}
    if champ:
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Champion", str(champ.get("model_name")))
        c2.metric("Accuracy", f"{float(champ.get('accuracy') or 0):.4f}")
        c3.metric("Attack Recall", f"{float(champ.get('attack_recall') or 0):.4f}")
        c4.metric("Benign Recall", f"{float(champ.get('benign_recall') or 0):.4f}")

        st.subheader("Binary (Benign vs Attack) Metrics")
        b1, b2, b3, b4 = st.columns(4)
        b1.metric("Binary Acc", f"{float(champ.get('binary_accuracy') or 0):.4f}")
        b2.metric("Attack Prec", f"{float(champ.get('binary_attack_precision') or 0):.4f}")
        b3.metric("Attack Recall", f"{float(champ.get('binary_attack_recall') or 0):.4f}")
        b4.metric("Benign Recall", f"{float(champ.get('binary_benign_recall') or 0):.4f}")
    else:
        st.warning("No trained model zoo found yet (train from 'Train Models' or queue the pipeline job).")

    st.divider()
    st.subheader("What We Did")
    st.markdown(
        """
- Downloaded public datasets into `data/external/`.
- Built a harmonized master dataset `data/raw/master_dataset.parquet` with a canonical 8-feature contract.
- Trained a model zoo (Random Forest, XGBoost, MLP) and selected a champion model.
- Added threshold policies and imbalance handling improvements to reduce false positives.
- Implemented API-1 (inference/evaluation) and API-2 (orchestration, jobs, dataset registry, run persistence).
        """
    )

    st.divider()
    st.subheader("Iteration History")
    iterations = summary.get("iterations") or []
    if iterations:
        st.dataframe(pd.DataFrame(iterations), use_container_width=True)
    else:
        st.info("No iteration summaries found under `models/iterations/` yet.")

if page == "Dashboard":
    dashboard_page()
elif page == "Datasets":
    datasets_page()
elif page == "Inference":
    inference_page()
elif page == "Evaluation":
    evaluation_page()
elif page == "Training Summary":
    training_summary_page()
elif page == "Train Models":
    train_page()
elif page == "Jobs":
    jobs_page()
elif page == "Lab":
    lab_page()
else:
    history_page()

st.caption(f"Last refresh: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
