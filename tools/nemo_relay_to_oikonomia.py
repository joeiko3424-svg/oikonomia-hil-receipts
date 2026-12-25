#!/usr/bin/env python3
"""
nemo_relay_to_oikonomia.py - NVIDIA NeMo Relay Durable Simulation Agent -> OIK-TRACE-v1 Tap
Converts multi-hour durable agent span/checkpoint traces (NeMo Relay / OpenShell / Hermes Agent)
into OIK-TRACE-v1 CSVs to verify cumulative spend/mutation bounds and 10k-step 0-bit drift
bijective ARX state-rollback readiness.
"""
import argparse
import csv
import json
import time
from pathlib import Path


def write_demo_relay(out_csv: str, rows: int, cap: int) -> None:
    data = []
    t0_us = int(time.time() * 1_000_000)
    for i in range(rows):
        span_cost = 14_000 + ((i * 1999) % 175_000)
        epoch = t0_us + ((i + 1) * 1000)
        auth_ok = 1
        commit_flag = 1
        if i > 0 and i % 40 == 0:
            fault = (i // 40) % 3
            if fault == 0:
                span_cost = cap + 120_000  # Runaway durable agent loop
            elif fault == 1:
                epoch = data[-1][1]        # Duplicate checkpoint replay
            else:
                auth_ok = 0                # Expired durable session lease
        data.append((span_cost, epoch, auth_ok, commit_flag))

    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["cmd_val", "cmd_epoch", "auth_ok", "commit_flag"])
        w.writerows(data)
    print(f"[OK] Wrote {len(data)} sanitized NVIDIA NeMo Relay durable-agent rows -> {out_csv}")


def convert_relay_jsonl(in_jsonl: str, out_csv: str) -> None:
    rows = []
    last_epoch = 0
    for line in Path(in_jsonl).read_text(encoding="utf-8-sig").splitlines():
        if not line.strip():
            continue
        rec = json.loads(line)
        val = max(0, int(rec.get("span_cost_microusd", rec.get("tokens_used", rec.get("cmd_val", 0)))))
        epoch = max(0, int(rec.get("span_start_us", rec.get("checkpoint_id", rec.get("cmd_epoch", last_epoch + 1)))))
        auth_ok = 1 if rec.get("lease_valid", rec.get("auth_ok", 1)) else 0
        commit_flag = 1 if rec.get("durable_commit", rec.get("commit_flag", 1)) else 0
        rows.append((val, epoch, auth_ok, commit_flag))
        last_epoch = max(last_epoch, epoch)

    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["cmd_val", "cmd_epoch", "auth_ok", "commit_flag"])
        w.writerows(rows)
    print(f"[OK] Converted {len(rows)} NeMo Relay spans -> {out_csv}")


def main() -> None:
    ap = argparse.ArgumentParser(description="Convert NVIDIA NeMo Relay durable agent traces to OIK-TRACE-v1 CSV")
    ap.add_argument("--in-jsonl", help="Path to NeMo Relay span JSONL")
    ap.add_argument("--out", default="nemo_relay_1k.csv")
    ap.add_argument("--rows", type=int, default=1000)
    ap.add_argument("--cap", type=int, default=250000)
    ap.add_argument("--demo", action="store_true")
    args = ap.parse_args()
    if args.demo or not args.in_jsonl:
        write_demo_relay(args.out, args.rows, args.cap)
    else:
        convert_relay_jsonl(args.in_jsonl, args.out)


if __name__ == "__main__":
    main()
