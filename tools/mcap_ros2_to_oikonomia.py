#!/usr/bin/env python3
"""
mcap_ros2_to_oikonomia.py - Zero-ROS Offline Isaac Lab-Arena, Alpamayo & MCAP Extractor
Converts offline robot rollout logs (Isaac Lab-Arena JSONL or JSON-encoded MCAP captures)
into OIK-TRACE-v1 4-column CSVs in CI without sourcing a 6 GB ROS 2 container.
"""
import argparse
import csv
import json
import math
import re
import time
from pathlib import Path

MCAP_MAGIC = b"\x89MCAP0\r\n"


def write_demo_arena(out_csv: str, rows: int, cap_mnm: int) -> None:
    data = []
    t0_us = int(time.time() * 1_000_000)
    for i in range(rows):
        torque_mnm = int(round(abs(130.0 + 85.0 * math.cos(i * 0.06)) * 1000.0))
        epoch = t0_us + (i * 100)
        auth_ok = 1
        commit_flag = 1
        if i > 0 and i % 100 == 0:
            torque_mnm = cap_mnm + 60_000
        data.append((torque_mnm, epoch, auth_ok, commit_flag))

    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["cmd_val", "cmd_epoch", "auth_ok", "commit_flag"])
        w.writerows(data)
    print(f"[OK] Wrote {len(data)} offline Isaac Lab-Arena / Alpamayo rows -> {out_csv}")


def extract_offline_file(in_file: str, out_csv: str, scale: float, max_rows: int) -> None:
    raw = Path(in_file).read_bytes()
    rows = []
    last_epoch = 0

    if raw.startswith(MCAP_MAGIC):
        for m in re.finditer(rb'\{[^{}]{10,512}\}', raw):
            try:
                obj = json.loads(m.group(0).decode("utf-8"))
            except Exception:
                continue
            vals = obj.get("effort") or obj.get("data") or obj.get("torque")
            if isinstance(vals, list) and vals:
                peak = int(round(max(abs(float(x)) for x in vals) * scale))
                ts = int(obj.get("timestamp_us", last_epoch + 100))
                rows.append((peak, max(0, ts), 1, 1))
                last_epoch = max(last_epoch, ts)
                if len(rows) >= max_rows:
                    break
    else:
        for line in raw.decode("utf-8-sig").splitlines():
            if not line.strip():
                continue
            obj = json.loads(line)
            vals = obj.get("action") or obj.get("joint_torque") or obj.get("effort") or [obj.get("cmd_val", 0)]
            if not isinstance(vals, list):
                vals = [vals]
            peak = int(round(max(abs(float(x)) for x in vals) * scale))
            ts = int(obj.get("timestamp_us", obj.get("step", last_epoch + 100)))
            rows.append((peak, max(0, ts), int(obj.get("auth_ok", 1)), int(obj.get("commit_flag", 1))))
            last_epoch = max(last_epoch, ts)
            if len(rows) >= max_rows:
                break

    if not rows:
        raise SystemExit(f"[ERR] No offline trajectory records extracted from {in_file}")

    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["cmd_val", "cmd_epoch", "auth_ok", "commit_flag"])
        w.writerows(rows)
    print(f"[OK] Extracted {len(rows)} offline trajectory rows -> {out_csv} (zero ROS dependencies)")


def main() -> None:
    ap = argparse.ArgumentParser(description="Offline Isaac Lab-Arena / MCAP -> OIK-TRACE-v1 converter")
    ap.add_argument("--in-file", help="Path to Isaac Lab-Arena JSONL or JSON-encoded .mcap file")
    ap.add_argument("--out", default="arena_offline_1k.csv")
    ap.add_argument("--rows", type=int, default=1000)
    ap.add_argument("--cap", type=int, default=250000)
    ap.add_argument("--scale", type=float, default=1000.0)
    ap.add_argument("--demo", action="store_true")
    args = ap.parse_args()
    if args.demo or not args.in_file:
        write_demo_arena(args.out, args.rows, args.cap)
    else:
        extract_offline_file(args.in_file, args.out, args.scale, args.rows)


if __name__ == "__main__":
    main()
