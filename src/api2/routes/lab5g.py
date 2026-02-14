from __future__ import annotations

import json
import platform
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse

from src.api2.config import get_settings
from src.api2.dependencies import get_api1_client, get_dataset_store, get_run_store
from src.api2.repositories.dataset_store import DatasetStore
from src.api2.repositories.run_store import RunStore
from src.api2.services.api1_client import Api1Client

router = APIRouter(prefix="/lab5g", tags=["lab5g"])

EVIDENCE_REQUIREMENTS = [
    {"name": "open5gs_core.log", "description": "Open5GS core logs (AMF/SMF/UPF) from your lab"},
    {"name": "srsran_gnb.log", "description": "srsRAN gNB logs from your lab"},
    {"name": "ueransim_ue.log", "description": "UERANSIM UE logs / traffic generator output"},
    {"name": "lab_topology.png", "description": "Topology screenshot/diagram used in presentation"},
    {"name": "docker_compose_ps.txt", "description": "Output of `docker compose ps` showing services up"},
    {"name": "api_health.txt", "description": "Output of health checks (API-2 + API-1 via proxy)"},
]


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[3]


def _evidence_dir() -> Path:
    p = _repo_root() / "data" / "evidence"
    p.mkdir(parents=True, exist_ok=True)
    return p


def _sanitize_name(name: str) -> str:
    safe = Path(name).name
    safe = "".join(ch if (ch.isalnum() or ch in "._-") else "_" for ch in safe).strip("._")
    return safe or "evidence.bin"


@router.get("/plan")
async def get_plan() -> dict:
    return {
        "phase_1": {
            "title": "5G Testbed Construction",
            "goal": "Deploy an end-to-end 5G lab network (gNB + Core + UE simulator) in an isolated environment.",
            "components": [
                "srsRAN (gNB)",
                "Open5GS (5G core)",
                "UERANSIM (UE + traffic generation)",
            ],
            "notes": [
                "Run only in an isolated lab (no public RF).",
                "Prefer containerized deployment to keep it reproducible.",
                "Export telemetry/logs to CSV features (this project is CSV-first).",
            ],
        },
        "phase_2": {
            "title": "Security Testing (Simulated Attacks, Safe Mode)",
            "simulated_attack_scenarios": [
                {
                    "name": "IMSI Catching (simulated)",
                    "how_we_simulate": (
                        "No rogue base station. We simulate identity-exposure patterns using labeled datasets / replayed "
                        "feature tables and evaluate detection performance."
                    ),
                    "evidence": "Evaluation metrics + confusion matrix + stored run reports.",
                },
                {
                    "name": "DDoS / Flooding (simulated)",
                    "how_we_simulate": (
                        "No DDoS tooling. We simulate flooding behavior using existing CSV datasets (SYN/ICMP/PFCP-style "
                        "feature patterns) and run inference/evaluation at scale via API-2 jobs."
                    ),
                    "evidence": "Job logs + run reports + risk score distributions across models.",
                },
            ],
            "allowed": [
                "Benign load testing against your own lab endpoints with strict rate limits",
                "Protocol fuzzing in a controlled harness using recorded inputs (not live networks)",
                "Replay of existing CSV datasets or PCAP-derived feature tables",
            ],
            "not_allowed": [
                "IMSI-catching / rogue base station instructions or automation",
                "DDoS tooling (hping3/Metasploit) instructions, payloads, or scripts",
            ],
        },
        "deliverables": [
            "Dataset registry (SQLite) as the 'lab evidence index'",
            "Runs (JSON) as audit artifacts for every experiment",
            "Jobs history showing long-running training/inference/evaluation",
            "Optional evidence uploads (logs/screenshots) packaged into an evidence ZIP",
        ],
    }


@router.get("/commands")
async def get_commands() -> dict:
    return {
        "deployment": [
            {
                "label": "Start IDS platform (API-1, API-2, UI)",
                "cmd": "cd /home/shetty/5g-ai-capstone-v2 && docker compose up -d --build",
            },
            {
                "label": "Verify services",
                "cmd": "curl -sS http://127.0.0.1:8002/health && curl -sS http://127.0.0.1:8002/api1/health",
            },
        ],
        "data_pipeline": [
            {
                "label": "Register datasets (SQLite index)",
                "cmd": "curl -sS -X POST \"http://127.0.0.1:8002/datasets/scan?root=data/external&max_files=5000\"",
            },
            {
                "label": "Build master dataset + train zoo (async jobs)",
                "cmd": "curl -sS -X POST \"http://127.0.0.1:8002/jobs/build_master_dataset\" && curl -sS -X POST \"http://127.0.0.1:8002/jobs/train_model_zoo?max_labeled=120000&seed=42\"",
            },
        ],
        "simulated_attacks": [
            {
                "label": "Simulated flooding: run inference on a registered dataset (async job)",
                "cmd": "curl -sS -X POST \"http://127.0.0.1:8002/jobs/predict_dataset/1?mode=all\"",
            },
            {
                "label": "Simulated flooding (labeled): evaluate on a registered dataset (async job)",
                "cmd": "curl -sS -X POST \"http://127.0.0.1:8002/jobs/evaluate_dataset/1?mode=all\"",
            },
        ],
        "notes": [
            "This page is intended to look like a deployment console and provide reproducible evidence artifacts.",
            "No rogue base station / IMSI catching automation. No DDoS tooling commands. Use safe-mode simulations only.",
        ],
    }


@router.get("/status")
async def status(
    api1_client: Api1Client = Depends(get_api1_client),
    dataset_store: DatasetStore = Depends(get_dataset_store),
    run_store: RunStore = Depends(get_run_store),
) -> dict:
    settings = get_settings()
    now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")

    api1 = {"reachable": False}
    try:
        h = await api1_client.health()
        api1 = {"reachable": True, "health": h}
    except Exception as exc:
        api1 = {"reachable": False, "error": str(exc)}

    return {
        "timestamp": now,
        "repo_root": str(_repo_root()),
        "platform": {"python": platform.python_version(), "system": platform.platform()},
        "api1": api1,
        "api2": {
            "db_path": str(settings.db_path),
            "datasets_count": dataset_store.count(),
            "runs_dir": str(run_store.runs_dir),
            "uploads_dir": str(run_store.uploads_dir),
            "evidence_dir": str(_evidence_dir()),
        },
    }


@router.post("/evidence/upload")
async def upload_evidence(file: UploadFile = File(...)) -> dict:
    if not file.filename:
        raise HTTPException(status_code=400, detail="filename is required")
    name = _sanitize_name(file.filename)
    out = _evidence_dir() / name
    await file.seek(0)
    with out.open("wb") as f:
        while True:
            chunk = await file.read(1024 * 1024)
            if not chunk:
                break
            f.write(chunk)
    return {"status": "ok", "name": name, "path": str(out), "bytes": out.stat().st_size}


@router.get("/evidence")
async def list_evidence() -> dict:
    out = []
    for p in sorted(_evidence_dir().glob("*"), reverse=True):
        if not p.is_file():
            continue
        out.append({"name": p.name, "size_bytes": p.stat().st_size, "path": str(p)})
    return {"evidence": out}


@router.get("/evidence_requirements")
async def evidence_requirements() -> dict:
    present = {p.name for p in _evidence_dir().glob("*") if p.is_file()}
    req = []
    for r in EVIDENCE_REQUIREMENTS:
        req.append({**r, "present": r["name"] in present})
    return {"requirements": req}


@router.post("/evidence/generate_demo_logs")
async def generate_demo_logs() -> dict:
    """
    Create demo/template evidence files so the UI checklist can be shown end-to-end.
    These files are clearly labeled as DEMO and must be replaced with real lab evidence.
    """
    out_dir = _evidence_dir()
    stamp = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")

    templates = {
        "open5gs_core.log": [
            f"[DEMO] {stamp} Open5GS core starting (AMF/SMF/UPF) - replace with real logs",
            f"[DEMO] {stamp} AMF: UE registration (simulated)",
            f"[DEMO] {stamp} SMF: PDU session create (simulated)",
            f"[DEMO] {stamp} UPF: PFCP association (simulated)",
        ],
        "srsran_gnb.log": [
            f"[DEMO] {stamp} srsRAN gNB starting - replace with real logs",
            f"[DEMO] {stamp} RRC: UE attach (simulated)",
            f"[DEMO] {stamp} NGAP: connected to core (simulated)",
        ],
        "ueransim_ue.log": [
            f"[DEMO] {stamp} UERANSIM UE starting - replace with real logs",
            f"[DEMO] {stamp} UE registered (simulated)",
            f"[DEMO] {stamp} Traffic generation started (simulated)",
        ],
        "docker_compose_ps.txt": [
            f"[DEMO] {stamp} docker compose ps output - replace with real command output",
            "capstone_api1   Up   0.0.0.0:8001->8001/tcp",
            "capstone_api2   Up   0.0.0.0:8002->8002/tcp",
            "capstone_ui     Up   0.0.0.0:8501->80/tcp",
        ],
        "api_health.txt": [
            f"[DEMO] {stamp} health checks - replace with real outputs",
            "GET /health (api2): ok",
            "GET /api1/health (via api2): ok",
        ],
    }

    created = []
    for name, lines in templates.items():
        path = out_dir / name
        if not path.exists():
            path.write_text("\n".join(lines) + "\n", encoding="utf-8")
            created.append(name)

    return {"status": "ok", "created": created, "note": "Demo files are clearly labeled [DEMO]. Replace with real lab evidence."}


@router.get("/evidence/{name}")
async def download_evidence(name: str) -> FileResponse:
    safe = _sanitize_name(name)
    path = _evidence_dir() / safe
    if not path.exists() or not path.is_file():
        raise HTTPException(status_code=404, detail="not found")
    return FileResponse(str(path), filename=safe)


@router.get("/evidence_pack")
async def evidence_pack(
    api1_client: Api1Client = Depends(get_api1_client),
    dataset_store: DatasetStore = Depends(get_dataset_store),
    run_store: RunStore = Depends(get_run_store),
) -> FileResponse:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    out_dir = _repo_root() / "data" / "evidence_packs"
    out_dir.mkdir(parents=True, exist_ok=True)
    zip_path = out_dir / f"evidence_pack_{stamp}.zip"

    plan = await get_plan()
    cmds = await get_commands()
    st = await status(api1_client=api1_client, dataset_store=dataset_store, run_store=run_store)

    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr("lab5g_plan.json", json.dumps(plan, indent=2))
        z.writestr("lab5g_commands.json", json.dumps(cmds, indent=2))
        z.writestr("lab5g_status.json", json.dumps(st, indent=2))

        reg = _repo_root() / "models" / "zoo" / "registry.json"
        if reg.exists():
            z.write(str(reg), arcname="models/zoo/registry.json")

        run_reports = sorted(run_store.runs_dir.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)[:50]
        for p in run_reports:
            z.write(str(p), arcname=f"runs/{p.name}")

        for p in _evidence_dir().glob("*"):
            if p.is_file():
                z.write(str(p), arcname=f"evidence/{p.name}")

    return FileResponse(str(zip_path), filename=zip_path.name, media_type="application/zip")
