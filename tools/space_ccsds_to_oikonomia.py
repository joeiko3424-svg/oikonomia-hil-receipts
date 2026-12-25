#!/usr/bin/env python3
"""
space_ccsds_to_oikonomia.py - Orbital Thruster, Reaction-Wheel & Space Agent Tap
Complements onboard orbital edge compute & geospatial autonomy (CCSDS / cFS / F Prime).
Normalizes thruster impulse (micro-Newton-seconds) and reaction-wheel slewing commands
into OIK-TRACE-v1 bounds for deterministic delta-v cap and 0-bit drift state-unwind verification.
"""
import argparse
import csv
import json
import time
from pathlib import Path


def write_demo_space(out_csv: str, rows: int, cap_impulse: int) -> None:
    data = []
    t0_us = int(time.time() * 1_000_000)
    for i in range(rows):
        impulse_uns = 22_000 + ((i * 1459) % 165_000)
        epoch = t0_us + ((i + 1) * 1000)
        auth_ok = 1
        commit_flag = 1
        if i > 0 and i % 64 == 0:
            impulse_uns = cap_impulse + 80_000  # Unbounded hydrazine burn / wheel saturation fault
        data.append((impulse_uns, epoch, auth_ok, commit_flag))

    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["cmd_val", "cmd_epoch", "auth_ok", "commit_flag"])
        w.writerows(data)
    print(f"[OK] Wrote {len(data)} sanitized orbital CCSDS thruster/slew rows -> {out_csv}")


def convert_ccsds_jsonl(in_jsonl: str, out_csv: str) -> None:
    rows = []
    last_epoch = 0
    for line in Path(in_jsonl).read_text(encoding="utf-8-sig").splitlines():
        if not line.strip():
            continue
        rec = json.loads(line)
        impulse = max(0, int(rec.get("impulse_uNs", rec.get("slew_mrad_s", rec.get("cmd_val", 0)))))
        epoch = max(0, int(rec.get("met_us", rec.get("ccsds_seq", rec.get("cmd_epoch", last_epoch + 1)))))
        auth_ok = 1 if rec.get("uplink_auth_ok", rec.get("auth_ok", 1)) else 0
        commit_flag = 1 if rec.get("arm_burn", rec.get("commit_flag", 1)) else 0
        rows.append((impulse, epoch, auth_ok, commit_flag))
        last_epoch = max(last_epoch, epoch)

    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["cmd_val", "cmd_epoch", "auth_ok", "commit_flag"])
        w.writerows(rows)
    print(f"[OK] Converted {len(rows)} orbital CCSDS records -> {out_csv}")


def main() -> None:
    ap = argparse.ArgumentParser(description="Convert orbital CCSDS / space agent commands to OIK-TRACE-v1 CSV")
    ap.add_argument("--in-jsonl", help="Path to CCSDS / flight-software JSONL telemetry")
    ap.add_argument("--out", default="space_orbital_1k.csv")
    ap.add_argument("--rows", type=int, default=1000)
    ap.add_argument("--cap", type=int, default=250000)
    ap.add_argument("--demo", action="store_true")
    args = ap.parse_args()
    if args.demo or not args.in_jsonl:
        write_demo_space(args.out, args.rows, args.cap)
    else:
        convert_ccsds_jsonl(args.in_jsonl, args.out)


if __name__ == "__main__":
    main()
