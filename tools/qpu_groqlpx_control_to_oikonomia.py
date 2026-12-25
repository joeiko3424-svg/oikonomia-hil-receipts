#!/usr/bin/env python3
"""
qpu_groqlpx_control_to_oikonomia.py - Hybrid GPU-QPU (Slurm HRES) & Groq 3 LPX Low-Latency Control Tap
Maps cryogenic pulse-energy microjoule ceilings and ultra-low-latency security decision actions into OIK-TRACE-v1.
Zero proprietary weights, prompts, URDFs, or secrets exported. Zero software FPGA simulation.
"""
import argparse
import csv
import json
import time
from pathlib import Path

METRIC_KEYS = ['pulse_energy_pj', 'decision_risk_score_scaled', 'cryo_budget_units', 'cmd_val']


def write_demo(out_csv: str, rows: int, cap: int) -> None:
    data = []
    t0_us = int(time.time() * 1_000_000)
    for i in range(rows):
        val = 24000 + ((i * 2749) % 165000)
        epoch = t0_us + ((i + 1) * 25)
        auth_ok = 1
        commit_flag = 1
        if i > 0 and i % 50 == 0:
            mode = (i // 50) % 4
            if mode == 0:
                val = cap + 90000
            elif mode == 1:
                epoch = data[-1][1]
            elif mode == 2:
                auth_ok = 0
            else:
                commit_flag = 0
        data.append((val, epoch, auth_ok, commit_flag))

    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["cmd_val", "cmd_epoch", "auth_ok", "commit_flag"])
        w.writerows(data)
    print(f"[OK] Wrote {len(data)} sanitized OIK-TRACE-v1 rows -> {out_csv}")


def convert_jsonl(in_jsonl: str, out_csv: str, scale: float) -> None:
    raw_text = Path(in_jsonl).read_text(encoding="utf-8-sig").strip()
    records = json.loads(raw_text) if raw_text.startswith("[") else [
        json.loads(line) for line in raw_text.splitlines() if line.strip()
    ]
    rows = []
    last_epoch = 0
    for rec in records:
        raw_val = 0.0
        for k in METRIC_KEYS:
            if k in rec:
                v = rec[k]
                raw_val = max(abs(float(x)) for x in v) if isinstance(v, list) and v else float(v)
                break
        val = max(0, int(round(abs(raw_val) * scale)))
        epoch = max(0, int(rec.get("timestamp_us", rec.get("cmd_epoch", last_epoch + 25))))
        auth_ok = 1 if rec.get("auth_ok", rec.get("token_valid", 1)) else 0
        commit_flag = 1 if rec.get("commit_flag", rec.get("commit", 1)) else 0
        rows.append((val, epoch, auth_ok, commit_flag))
        last_epoch = max(last_epoch, epoch)

    if not rows:
        raise SystemExit(f"[ERR] No records parsed from {in_jsonl}")

    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["cmd_val", "cmd_epoch", "auth_ok", "commit_flag"])
        w.writerows(rows)
    print(f"[OK] Converted {len(rows)} records -> {out_csv}")


def main() -> None:
    ap = argparse.ArgumentParser(description="Convert hybrid QPU / Groq 3 LPX control streams to OIK-TRACE-v1 CSV")
    ap.add_argument("--in-jsonl", help="Path to sanitized input JSON or JSONL telemetry")
    ap.add_argument("--out", default="qpu_groqlpx_1k.csv")
    ap.add_argument("--rows", type=int, default=1000)
    ap.add_argument("--cap", type=int, default=250000)
    ap.add_argument("--scale", type=float, default=1.0)
    ap.add_argument("--demo", action="store_true")
    args = ap.parse_args()
    if args.demo or not args.in_jsonl:
        write_demo(args.out, args.rows, args.cap)
    else:
        convert_jsonl(args.in_jsonl, args.out, args.scale)


if __name__ == "__main__":
    main()
