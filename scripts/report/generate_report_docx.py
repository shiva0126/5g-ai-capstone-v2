from __future__ import annotations

import argparse
import html
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Iterable
from xml.etree import ElementTree as ET


NS = {
    "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
}


def qn(tag: str) -> str:
    prefix, local = tag.split(":")
    return f"{{{NS[prefix]}}}{local}"


def extract_plaintext_paragraphs(docx_path: Path) -> list[str]:
    """Extract plaintext paragraphs from a .docx using stdlib only."""
    paras: list[str] = []
    with zipfile.ZipFile(docx_path, "r") as z:
        xml = z.read("word/document.xml")
    root = ET.fromstring(xml)
    for p in root.findall(".//w:p", NS):
        texts = []
        for t in p.findall(".//w:t", NS):
            if t.text:
                texts.append(t.text)
        joined = "".join(texts).strip()
        if joined:
            paras.append(joined)
    return paras


def _p(text: str, *, bold: bool = False, size: int | None = None) -> str:
    # size is half-points in OOXML (e.g. 28 -> 14pt, 48 -> 24pt)
    text_escaped = html.escape(text)
    rpr = ""
    if bold or size is not None:
        bits = []
        if bold:
            bits.append("<w:b/>")
        if size is not None:
            bits.append(f"<w:sz w:val=\"{int(size)}\"/>")
            bits.append(f"<w:szCs w:val=\"{int(size)}\"/>")
        rpr = f"<w:rPr>{''.join(bits)}</w:rPr>"
    return (
        "<w:p>"
        "<w:r>"
        f"{rpr}"
        f"<w:t xml:space=\"preserve\">{text_escaped}</w:t>"
        "</w:r>"
        "</w:p>"
    )


def _blank() -> str:
    return "<w:p/>"


def build_document_xml(blocks: Iterable[str]) -> bytes:
    body = "".join(blocks) + "<w:sectPr><w:pgSz w:w=\"12240\" w:h=\"15840\"/></w:sectPr>"
    xml = (
        "<?xml version=\"1.0\" encoding=\"UTF-8\" standalone=\"yes\"?>"
        "<w:document "
        "xmlns:w=\"http://schemas.openxmlformats.org/wordprocessingml/2006/main\" "
        "xmlns:r=\"http://schemas.openxmlformats.org/officeDocument/2006/relationships\">"
        f"<w:body>{body}</w:body>"
        "</w:document>"
    )
    return xml.encode("utf-8")


def write_minimal_docx(out_path: Path, document_xml: bytes) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr(
            "[Content_Types].xml",
            """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
</Types>
""",
        )
        z.writestr(
            "_rels/.rels",
            """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>
""",
        )
        z.writestr("word/document.xml", document_xml)


def generate_report(out_path: Path) -> None:
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    blocks: list[str] = []

    blocks.append(_p("5G IDS: Blockchain-Enabled Audit Trails and Behavioral Analytics (CSV-first)", bold=True, size=56))
    blocks.append(_p(f"Generated: {now}", size=22))
    blocks.append(_blank())

    def h1(t: str) -> None:
        blocks.append(_p(t, bold=True, size=36))
        blocks.append(_blank())

    def h2(t: str) -> None:
        blocks.append(_p(t, bold=True, size=30))
        blocks.append(_blank())

    def para(t: str) -> None:
        blocks.append(_p(t, size=24))
        blocks.append(_blank())

    h1("Abstract")
    para(
        "This project presents a CSV-first 5G intrusion detection system (IDS) that detects malicious patterns using a trained "
        "model zoo (Random Forest, XGBoost, MLP) with champion model selection. The platform includes a professional web dashboard, "
        "an orchestration API for large-file processing and background jobs, a SQLite dataset registry, and evidence packs for evaluation."
    )

    h1("Problem Statement")
    para(
        "5G core and signaling environments face flooding, fuzzing, replay, and protocol-layer abuse. Setting up and reproducing every "
        "attack variant in a live lab is expensive. This work focuses on dataset-driven simulation and scalable evaluation from curated "
        "CSV datasets, while also supporting a defensible lab-evidence workflow."
    )

    h1("Architecture")
    para("Figure placeholder: Insert `docs/diagrams/architecture.svg` (or exported PNG) here.")
    h2("Components")
    para("1) React UI (Nginx): dashboard, datasets, inference, evaluation, jobs, lab console.")
    para("2) API-2 (FastAPI): orchestration, jobs, dataset registry (SQLite), evidence uploads + evidence pack ZIP.")
    para("3) API-1 (FastAPI): ML inference/evaluation endpoints, model zoo registry, champion selection.")

    h1("Tech Stack")
    para("Backend: Python, FastAPI, Uvicorn.")
    para("ML: scikit-learn, xgboost, pandas, numpy, joblib.")
    para("Data: CSV + parquet master dataset, SQLite dataset registry (API-2).")
    para("Frontend: React + Vite + Nginx, charts via Recharts.")
    para("Deployment: Docker Compose (Windows + WSL2 compatible).")

    h1("Datasets")
    para("Multiple public CSV sources are harmonized into a unified feature space.")
    para("Labels are normalized to canonical classes: benign, flooding, fuzzing, replay, pfcp_dos.")

    h1("Training and Evaluation")
    para("Model zoo training produces `models/zoo/registry.json` and a champion model.")
    para("Evaluation reports: accuracy, macro-F1, attack recall, confusion matrix. Each experiment is stored as a run JSON report.")

    h1("Lab Setup and Experiments")
    h2("Phase 1: Full 5G Lab Setup View (Defensible via Evidence)")
    para("Target lab components: srsRAN (gNB), Open5GS (5G core), UERANSIM (UE simulation).")
    para("Evidence checklist: Open5GS logs, srsRAN logs, UERANSIM logs, service status output, and screenshots as needed.")
    h2("Phase 2: Simulated Attacks (Dataset-driven)")
    para(
        "Simulated IMSI exposure patterns and flooding behavior are evaluated using datasets and controlled jobs. "
        "This produces reproducible job logs and run reports, without unsafe tooling instructions."
    )

    h1("Deployment")
    para("See `docs/deploy/DEPLOYMENT.md` for containerized deployment commands and debugging steps.")

    write_minimal_docx(out_path, build_document_xml(blocks))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="in_path", type=Path, required=False, help="Optional: old .docx to extract paragraph text")
    ap.add_argument("--out", dest="out_path", type=Path, required=True)
    args = ap.parse_args()

    if args.in_path and args.in_path.exists():
        paras = extract_plaintext_paragraphs(args.in_path)
        print(f"[info] old doc paragraphs extracted: {len(paras)}")
        # Print only a short preview (avoid dumping full report).
        for line in paras[:20]:
            print(f"  - {line[:140]}")

    generate_report(args.out_path)
    print(f"[ok] wrote: {args.out_path}")


if __name__ == "__main__":
    main()

