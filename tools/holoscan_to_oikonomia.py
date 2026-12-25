#!/usr/bin/env python3
"""
holoscan_to_oikonomia.py - NVIDIA Holoscan Finance 1.0 & Holoscan SDK 5 Operator Tap
Normalizes outputs from:
  - Mode 'finance' : Holoscan Finance (RiskSummaryOp / market_data_bench notional windows)
                     into finance.notional_bps for 414.76 kOPS 0-overshoot kill-switch verification.
  - Mode 'clinical': Holoscan 5 / Isaac for Healthcare surgical arm torque & infusion operators
                     into clinical.dose_ug / robotics.torque_mNm for zero-egress fault verification.
"""
import argparse
import csv
import json
import math
import time
from pathlib import Path


def write_demo_holoscan(mode: str, out_csv: str, rows: int, cap: int) -> None:
    data = []
    t0_us = int(time.time() * 1_000_000)
    step_us = 50 if mode == "finance" else 100
    for i in range(rows):
        if mode == "finance":
            val = int(45_000 + ((i * 3571) % 185_000))
        else:
            val = int(round((110.0 + 60.0 * math.sin(i * 0.07)) * 1000.0))
        epoch = t0_us + ((i + 1) * step_us)
        auth_ok = 1
        commit_flag = 1
        if i > 0 and i % 20 == 0:
            fault = (i // 20) % 4
            if fault == 0:
                val = cap + (150_000 if mode == "finance" else 55_000)
            elif fault == 1:
                epoch = data[-1][1]
            elif fault == 2:
                auth_ok = 0
            else:
                commit_flag = 0
        data.append((val, epoch, auth_ok, commit_flag))

    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["cmd_val", "cmd_epoch", "auth_ok", "commit_flag"])
        w.writerows(data)
    print(f"[OK] Wrote {len(data)} sanitized Holoscan ({mode}) rows -> {out_csv}")


def convert_holoscan_json(in_path: str, mode: str, out_csv: str, scale: float) -> None:
    raw_text = Path(in_path).read_text(encoding="utf-8-sig").strip()
    records = json.loads(raw_text) if raw_text.startswith("[") else [
        json.loads(line) for line in raw_text.splitlines() if line.strip()
    ]
    rows = []
    last_epoch = 0
    for rec in records:
        if mode == "finance":
            metric = rec.get("notional_bps", rec.get("volatility_bps", rec.get("cmd_val", 0)))
        else:
            metric = rec.get("dose_ug", rec.get("torque_mnm", rec.get("cmd_val", 0)))
        val = max(0, int(round(abs(float(metric)) * scale)))
        epoch = int(rec.get("event_time_us", rec.get("timestamp_us", rec.get("cmd_epoch", last_epoch + 1))))
        auth_ok = 1 if rec.get("operator_auth_ok", rec.get("auth_ok", 1)) else 0
        commit_flag = 1 if rec.get("valid_window", rec.get("commit_flag", 1)) else 0
        rows.append((val, max(0, epoch), auth_ok, commit_flag))
        last_epoch = max(last_epoch, epoch)

    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["cmd_val", "cmd_epoch", "auth_ok", "commit_flag"])
        w.writerows(rows)
    print(f"[OK] Converted {len(rows)} Holoscan ({mode}) operator records -> {out_csv}")


def main() -> None:
    ap = argparse.ArgumentParser(description="Convert NVIDIA Holoscan Finance / Surgical telemetry to OIK-TRACE-v1 CSV")
    ap.add_argument("--mode", choices=["finance", "clinical"], default="finance")
    ap.add_argument("--in-json", help="Path to Holoscan JSON or JSONL export")
    ap.add_argument("--out", default="holoscan_trace_1k.csv")
    ap.add_argument("--rows", type=int, default=1000)
    ap.add_argument("--cap", type=int, default=250000)
    ap.add_argument("--scale", type=float, default=1.0)
    ap.add_argument("--demo", action="store_true")
    args = ap.parse_args()
    if args.demo or not args.in_json:
        write_demo_holoscan(args.mode, args.out, args.rows, args.cap)
    else:
        convert_holoscan_json(args.in_json, args.mode, args.out, args.scale)


if __name__ == "__main__":
    main()
