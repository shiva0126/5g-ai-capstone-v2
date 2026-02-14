from __future__ import annotations

import argparse
import csv
import re
import zipfile
from pathlib import Path
from typing import Iterable

import pandas as pd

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

LABEL_TO_CLASS = {
    "benign": 0,
    "normal": 0,
    "background": 0,
    "legitimate": 0,
    "flooding": 1,
    "malicious_flooding": 1,
    "fuzzing": 2,
    "replay": 3,
    "pfcp_dos": 4,
}


def safe_float(v: object) -> float:
    if v is None:
        return 0.0
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip()
    if not s:
        return 0.0
    try:
        return float(s)
    except ValueError:
        # Protocol style values (TCP/UDP/ICMP) appear in some datasets.
        m = {"tcp": 6.0, "udp": 17.0, "icmp": 1.0}
        return m.get(s.lower(), 0.0)


def pick(row: dict[str, object], keys: Iterable[str], default: float = 0.0) -> float:
    lowered = {k.lower(): k for k in row.keys()}
    for key in keys:
        k = lowered.get(key.lower())
        if k is not None:
            return safe_float(row.get(k))
    return default


def build_feature_vector(row: dict[str, object]) -> list[float]:
    # Case 1: canonical feature set already present.
    if all(c in row for c in FEATURE_COLUMNS):
        return [safe_float(row.get(c)) for c in FEATURE_COLUMNS]

    src2dst_packets = pick(row, ["src2dst_packets", "fwd_packets", "Tot Fwd Pkts", "Total Fwd Packet"])
    dst2src_packets = pick(row, ["dst2src_packets", "bwd_packets", "Tot Bwd Pkts", "Total Backward Packet"])
    total_packets = pick(row, ["bidirectional_packets", "tot pkts", "Flow Packets/s"])
    if total_packets <= 0:
        total_packets = src2dst_packets + dst2src_packets

    total_bytes = pick(
        row,
        [
            "bidirectional_bytes",
            "TotLen Fwd Pkts",
            "TotLen Bwd Pkts",
            "bearer_0_dl_total_bytes",
            "bearer_0_ul_total_bytes",
            "bearer_1_dl_total_bytes",
            "bearer_1_ul_total_bytes",
        ],
    )
    if total_bytes <= 0:
        total_bytes = (
            pick(row, ["TotLen Fwd Pkts"]) + pick(row, ["TotLen Bwd Pkts"]) +
            pick(row, ["bearer_0_dl_total_bytes"]) + pick(row, ["bearer_0_ul_total_bytes"]) +
            pick(row, ["bearer_1_dl_total_bytes"]) + pick(row, ["bearer_1_ul_total_bytes"])
        )

    mean_ps = pick(row, ["bidirectional_mean_ps", "Pkt Len Mean", "Fwd Pkt Len Mean"])
    mean_iat = pick(row, ["bidirectional_mean_piat_ms", "Flow IAT Mean", "RequestIAT"])
    protocol = pick(row, ["protocol", "Protocol"])
    dst_port = pick(row, ["dst_port", "Dst Port", "destination port"])
    src_port = pick(row, ["src_port", "Src Port", "source port"])

    request_messages = total_packets
    successful_responses = dst2src_packets
    request_response_ratio = successful_responses / (src2dst_packets + 1.0)
    registration_rate = total_bytes
    pdu_request_rate = mean_ps
    request_iat = mean_iat
    procedure_code_number = protocol
    procedure_code_rate = dst_port if dst_port > 0 else src_port

    return [
        request_messages,
        successful_responses,
        request_response_ratio,
        registration_rate,
        pdu_request_rate,
        request_iat,
        procedure_code_number,
        procedure_code_rate,
    ]


def canonical_label(raw_label: str, source_name: str) -> tuple[str, str]:
    s = (raw_label or "").strip().lower()

    if s in {"benign", "normal", "background", "legitimate"}:
        return "benign", "dataset_label"

    if s in {"fuzzing", "replay", "flooding", "pfcp_dos"}:
        return s, "dataset_label"

    if s in {"malicious", "attack", "mal_del", "mal_mod", "mal_est"}:
        source = source_name.lower()
        if "fuzz" in source:
            return "fuzzing", "weak_filename"
        if "replay" in source or re.search(r"\b009|\b010|\b011|\b012|\b013|\b014|\b015", source):
            return "replay", "weak_filename"
        if "pfcp" in source or "mal_del" in s or "mal_mod" in s or "mal_est" in s:
            return "pfcp_dos", "weak_label_rule"
        return "flooding", "weak_label_rule"

    if not s:
        source = source_name.lower()
        if "replay" in source or "009a" in source:
            return "replay", "weak_filename"
        return "unlabeled", "unlabeled"

    return "unlabeled", "unmapped_label"


def csv_rows_from_path(path: Path) -> Iterable[dict[str, object]]:
    with path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            yield row


def csv_rows_from_zip(zip_path: Path) -> Iterable[tuple[str, dict[str, object]]]:
    with zipfile.ZipFile(zip_path) as zf:
        for name in zf.namelist():
            if not name.lower().endswith(".csv"):
                continue
            with zf.open(name) as f:
                text = f.read().decode("utf-8", "ignore").splitlines()
            reader = csv.DictReader(text)
            for row in reader:
                yield name, row


def build_master_dataframe(external_dir: Path, *, include_lab: bool = False) -> pd.DataFrame:
    # Allow selecting only certain sources for experiments (e.g., "best dataset" selection).
    # If None, includes all known public sources present on disk.
    rows: list[dict[str, object]] = []

    # 1) 5GDatasets CSVs
    repo_csv = external_dir / "5GDatasets" / "csv"
    if repo_csv.exists():
        for csv_path in sorted(repo_csv.glob("*.csv")):
            for row in csv_rows_from_path(csv_path):
                feats = build_feature_vector(row)
                raw_label = str(row.get("label", ""))
                label_name, label_source = canonical_label(raw_label, csv_path.name)
                rows.append({
                    **{FEATURE_COLUMNS[i]: feats[i] for i in range(len(FEATURE_COLUMNS))},
                    "label_name": label_name,
                    "label_source": label_source,
                    "dataset": "5GDatasets",
                    "source_file": csv_path.name,
                })

    # 2) Balanced PFCP/TCP-IP zip datasets (labeled)
    for zip_name in ["Balanced_PFCP_APP_Layer.zip", "Balanced_TCP_IP_Layer.zip"]:
        zip_path = external_dir / zip_name
        if not zip_path.exists():
            continue
        for member_name, row in csv_rows_from_zip(zip_path):
            feats = build_feature_vector(row)
            raw_label = str(row.get("Label", row.get("label", "")))
            label_name, label_source = canonical_label(raw_label, f"{zip_name}:{member_name}")
            rows.append({
                **{FEATURE_COLUMNS[i]: feats[i] for i in range(len(FEATURE_COLUMNS))},
                "label_name": label_name,
                "label_source": label_source,
                "dataset": zip_name,
                "source_file": member_name,
            })

    # 3) NCSRD mini tabular (mostly unlabeled telemetry)
    amari = external_dir / "amari_ue_data_mini_tabular.csv"
    if amari.exists():
        for row in csv_rows_from_path(amari):
            feats = build_feature_vector(row)
            raw_label = str(row.get("label", row.get("Label", "")))
            label_name, label_source = canonical_label(raw_label, amari.name)
            rows.append({
                **{FEATURE_COLUMNS[i]: feats[i] for i in range(len(FEATURE_COLUMNS))},
                "label_name": label_name,
                "label_source": label_source,
                "dataset": "NCSRD_5GDDoS",
                "source_file": amari.name,
            })

    # 3b) Manual datasets (IEEE DataPort etc.) if you placed them under these folders.
    for manual_dir, tag in [
        (external_dir / "ieee_dataport_R7", "IEEE_DataPort_R7"),
        (external_dir / "ieee_dataport_R8", "IEEE_DataPort_R8"),
    ]:
        if manual_dir.exists():
            # CSVs directly on disk
            for csv_path in sorted(manual_dir.rglob("*.csv")):
                for row in csv_rows_from_path(csv_path):
                    feats = build_feature_vector(row)
                    raw_label = str(row.get("label", row.get("Label", "")))
                    label_name, label_source = canonical_label(raw_label, csv_path.name)
                    rows.append(
                        {
                            **{FEATURE_COLUMNS[i]: feats[i] for i in range(len(FEATURE_COLUMNS))},
                            "label_name": label_name,
                            "label_source": label_source,
                            "dataset": tag,
                            "source_file": str(csv_path.relative_to(manual_dir)),
                        }
                    )

            # ZIP archives (common for DataPort downloads)
            for zip_path in sorted(manual_dir.rglob("*.zip")):
                for member_name, row in csv_rows_from_zip(zip_path):
                    feats = build_feature_vector(row)
                    raw_label = str(row.get("label", row.get("Label", "")))
                    label_name, label_source = canonical_label(raw_label, f"{zip_path.name}:{member_name}")
                    rows.append(
                        {
                            **{FEATURE_COLUMNS[i]: feats[i] for i in range(len(FEATURE_COLUMNS))},
                            "label_name": label_name,
                            "label_source": label_source,
                            "dataset": tag,
                            "source_file": f"{zip_path.name}:{member_name}",
                        }
                    )

    # 4) Lab-generated CSVs (explicit labels) are optional.
    # Default is OFF so public-dataset evaluations aren't contaminated by synthetic data.
    if include_lab:
        repo_root = external_dir.resolve().parents[1] if external_dir.name == "external" else external_dir.resolve().parents[0]
        lab_dir = repo_root / "data" / "lab_exports"
        if lab_dir.exists():
            for csv_path in sorted(lab_dir.glob("*.csv")):
                for row in csv_rows_from_path(csv_path):
                    feats = build_feature_vector(row)
                    raw_label = str(row.get("label", row.get("Label", "")))
                    label_name, label_source = canonical_label(raw_label, csv_path.name)
                    rows.append({
                        **{FEATURE_COLUMNS[i]: feats[i] for i in range(len(FEATURE_COLUMNS))},
                        "label_name": label_name,
                        "label_source": label_source,
                        "dataset": "LAB",
                        "source_file": csv_path.name,
                    })

    df = pd.DataFrame(rows)
    df["class_id"] = df["label_name"].map(LABEL_TO_CLASS).fillna(-1).astype(int)
    return df


def main() -> None:
    parser = argparse.ArgumentParser(description="Build harmonized master dataset for 5G IDS")
    parser.add_argument("--external-dir", type=Path, default=Path("data/external"))
    parser.add_argument("--out", type=Path, default=Path("data/raw/master_dataset.parquet"))
    parser.add_argument("--include-lab", action="store_true", help="Include data/lab_exports/*.csv in the master dataset")
    parser.add_argument(
        "--include-datasets",
        type=str,
        default="",
        help="Comma-separated dataset tags to include (example: '5GDatasets' or '5GDatasets,Balanced_PFCP_APP_Layer.zip'). Empty means include all.",
    )
    args = parser.parse_args()

    include_set = {s.strip() for s in (args.include_datasets or "").split(",") if s.strip()}
    df = build_master_dataframe(args.external_dir, include_lab=bool(args.include_lab))
    if include_set and "dataset" in df.columns:
        df = df[df["dataset"].isin(include_set)].copy()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(args.out, index=False)

    summary = (
        df.groupby(["label_name", "label_source"]).size().reset_index(name="rows")
        .sort_values("rows", ascending=False)
    )
    print(f"Saved {len(df):,} rows to {args.out}")
    print(summary.to_string(index=False))


if __name__ == "__main__":
    main()
