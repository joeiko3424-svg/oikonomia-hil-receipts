#!/usr/bin/env python3
"""
aifactory_power_to_oikonomia.py - AI Factory Liquid-Cooling & Rack Power Excursion Tap
Targets pre-delivery validation workflows (NVIDIA Mokka / DSX Air / Mission Control / Redfish).
Normalizes rack power transient watts and liquid-cooling CDU valve telemetry into OIK-TRACE-v1
4-column bounds so operators verify microsecond breaker/thermal shunts before hardware energizes.
"""
import argparse
import csv
import json
import math
import time
from pathlib import Path


def write_demo_aifactory(out_csv: str, rows: int, cap_watts: int) -> None:
    data = []
    t0_us = int(time.time() * 1_000_000)
    for i in range(rows):
        # Simulated dense GPU rack draw in watts (e.g. 120,000 W nominal, 250,000 W cap)
        rack_watts = int(round(135_000 + 55_000 * math.sin(i * 0.08)))
        epoch = t0_us + ((i + 1) * 250)
        auth_ok = 1
        commit_flag = 1
        if i > 0 and i % 50 == 0:
            rack_watts = cap_watts + 45_000  # Synchronous RL rollout power transient excursion
        data.append((rack_watts, epoch, auth_ok, commit_flag))

    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["cmd_val", "cmd_epoch", "auth_ok", "commit_flag"])
        w.writerows(data)
    print(f"[OK] Wrote {len(data)} sanitized AI Factory rack-power/cooling rows -> {out_csv}")


def convert_redfish_jsonl(in_jsonl: str, out_csv: str) -> None:
    rows = []
    last_epoch = 0
    for line in Path(in_jsonl).read_text(encoding="utf-8-sig").splitlines():
        if not line.strip():
            continue
        rec = json.loads(line)
        watts = max(0, int(round(float(rec.get("PowerConsumedWatts", rec.get("rack_watts", rec.get("cmd_val", 0)))))))
        epoch = max(0, int(rec.get("timestamp_us", rec.get("cmd_epoch", last_epoch + 250))))
        auth_ok = 1 if rec.get("bmc_token_ok", rec.get("auth_ok", 1)) else 0
        commit_flag = 1 if rec.get("cdu_flow_ok", rec.get("commit_flag", 1)) else 0
        rows.append((watts, epoch, auth_ok, commit_flag))
        last_epoch = max(last_epoch, epoch)

    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["cmd_val", "cmd_epoch", "auth_ok", "commit_flag"])
        w.writerows(rows)
    print(f"[OK] Converted {len(rows)} AI Factory telemetry records -> {out_csv}")


def main() -> None:
    ap = argparse.ArgumentParser(description="Convert AI Factory DSX Air / Mission Control / Redfish logs to OIK-TRACE-v1 CSV")
    ap.add_argument("--in-jsonl", help="Path to Redfish / DSX Air telemetry JSONL")
    ap.add_argument("--out", default="aifactory_power_1k.csv")
    ap.add_argument("--rows", type=int, default=1000)
    ap.add_argument("--cap", type=int, default=250000)
    ap.add_argument("--demo", action="store_true")
    args = ap.parse_args()
    if args.demo or not args.in_jsonl:
        write_demo_aifactory(args.out, args.rows, args.cap)
    else:
        convert_redfish_jsonl(args.in_jsonl, args.out)


if __name__ == "__main__":
    main()
