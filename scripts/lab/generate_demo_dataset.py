from __future__ import annotations

import argparse
import csv
import random
from pathlib import Path

FIELDS = [
    "RequestMessages",
    "SuccessfulResponseMessages",
    "RequestResponseRatio",
    "RegistrationRate",
    "PDURequestRate",
    "RequestIAT",
    "ProcedureCodeNumber",
    "ProcedureCodeRate",
    "label",
]


def row_benign() -> dict:
    req = random.randint(5, 60)
    resp = max(1, req - random.randint(0, 5))
    return {
        "RequestMessages": req,
        "SuccessfulResponseMessages": resp,
        "RequestResponseRatio": round(resp / (req + 1e-9), 4),
        "RegistrationRate": random.randint(100, 1500),
        "PDURequestRate": random.randint(5, 80),
        "RequestIAT": round(random.uniform(0.8, 15.0), 4),
        "ProcedureCodeNumber": random.choice([11, 12, 13, 17]),
        "ProcedureCodeRate": random.randint(1, 40),
        "label": "benign",
    }


def row_flooding() -> dict:
    req = random.randint(1200, 7000)
    resp = random.randint(0, 6)
    return {
        "RequestMessages": req,
        "SuccessfulResponseMessages": resp,
        "RequestResponseRatio": round(resp / (req + 1e-9), 6),
        "RegistrationRate": random.randint(100000, 2500000),
        "PDURequestRate": random.randint(1800, 22000),
        "RequestIAT": round(random.uniform(0.001, 0.06), 6),
        "ProcedureCodeNumber": random.choice([17, 132]),
        "ProcedureCodeRate": random.randint(40, 180),
        "label": "flooding",
    }


def row_replay() -> dict:
    req = random.randint(300, 2500)
    resp = random.randint(0, 10)
    return {
        "RequestMessages": req,
        "SuccessfulResponseMessages": resp,
        "RequestResponseRatio": round(resp / (req + 1e-9), 6),
        "RegistrationRate": random.randint(30000, 600000),
        "PDURequestRate": random.randint(400, 4500),
        "RequestIAT": round(random.uniform(0.03, 0.5), 6),
        "ProcedureCodeNumber": random.choice([11, 12, 13]),
        "ProcedureCodeRate": random.randint(60, 260),
        "label": "replay",
    }


def row_fuzzing() -> dict:
    req = random.randint(150, 1400)
    resp = random.randint(0, 20)
    return {
        "RequestMessages": req,
        "SuccessfulResponseMessages": resp,
        "RequestResponseRatio": round(resp / (req + 1e-9), 6),
        "RegistrationRate": random.randint(20000, 500000),
        "PDURequestRate": random.randint(250, 3500),
        "RequestIAT": round(random.uniform(0.01, 0.25), 6),
        "ProcedureCodeNumber": random.choice([255, 254, 13]),
        "ProcedureCodeRate": random.randint(70, 350),
        "label": "fuzzing",
    }


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--rows", type=int, default=20000)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--benign-ratio", type=float, default=0.55)
    args = p.parse_args()

    random.seed(args.seed)
    args.out.parent.mkdir(parents=True, exist_ok=True)

    with args.out.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()

        for _ in range(args.rows):
            r = random.random()
            if r < args.benign_ratio:
                w.writerow(row_benign())
            else:
                # distribute attacks
                a = random.random()
                if a < 0.5:
                    w.writerow(row_flooding())
                elif a < 0.8:
                    w.writerow(row_replay())
                else:
                    w.writerow(row_fuzzing())

    print(str(args.out))


if __name__ == "__main__":
    main()
