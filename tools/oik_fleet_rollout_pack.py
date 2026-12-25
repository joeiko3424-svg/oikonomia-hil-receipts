#!/usr/bin/env python3
"""
oik_fleet_rollout_pack.py - Multi-Robot (Mega Omniverse) & Multi-Agent Swarm Trace Bundler
Interleaves multiple individual OIK-TRACE-v1 CSV streams (or generates a --demo 8-agent / 8-robot
2,400-row fleet rollout) into a single strictly monotonic, fleet-wide OIK-TRACE-v1 batch trace.
Naturally aggregates multi-unit production rollouts (>1,000 rows) for Tier 2 Certified AWS F2
Hardware Replay ($1,500) and Enterprise Fleet CI/CD ($75K/yr) onboarding.
"""
import argparse
import csv
import hashlib
import time
from pathlib import Path


def build_demo_fleet(units: int, steps_per_unit: int, cap: int, out_csv: str) -> int:
    t0_us = int(time.time() * 1_000_000)
    rows = []
    seq = 0
    for step in range(steps_per_unit):
        for unit in range(units):
            seq += 1
            val = 25_000 + ((seq * 1931 + unit * 773) % 180_000)
            epoch = t0_us + (seq * 50)
            auth_ok = 1
            commit_flag = 1
            if seq % 75 == 0:
                val = cap + 80_000
            rows.append((val, epoch, auth_ok, commit_flag))

    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["cmd_val", "cmd_epoch", "auth_ok", "commit_flag"])
        w.writerows(rows)
    return len(rows)


def merge_fleet_csvs(inputs: list[str], out_csv: str) -> int:
    raw_rows = []
    for p_str in inputs:
        with Path(p_str).open("r", encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                raw_rows.append((int(r["cmd_val"]), int(r["cmd_epoch"]), int(r["auth_ok"]), int(r["commit_flag"])))
    raw_rows.sort(key=lambda x: x[1])
    norm_rows = []
    last_e = -1
    for v, e, a, c in raw_rows:
        adj_e = e if e > last_e else last_e + 1
        last_e = adj_e
        norm_rows.append((v, adj_e, a, c))

    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["cmd_val", "cmd_epoch", "auth_ok", "commit_flag"])
        w.writerows(norm_rows)
    return len(norm_rows)


def main() -> None:
    ap = argparse.ArgumentParser(description="Bundle multi-robot Mega Omniverse or multi-agent swarm traces into one OIK-TRACE-v1 batch")
    ap.add_argument("--inputs", nargs="*", help="List of unit OIK-TRACE-v1 CSV files to interleave")
    ap.add_argument("--units", type=int, default=8, help="Demo fleet size (robots or agent pods)")
    ap.add_argument("--steps-per-unit", type=int, default=300, help="Demo steps per unit (8x300 = 2,400 rows)")
    ap.add_argument("--cap", type=int, default=250000)
    ap.add_argument("--out", default="fleet_rollout_2400.csv")
    ap.add_argument("--demo", action="store_true")
    args = ap.parse_args()

    if args.demo or not args.inputs:
        total = build_demo_fleet(args.units, args.steps_per_unit, args.cap, args.out)
    else:
        total = merge_fleet_csvs(args.inputs, args.out)

    sha = hashlib.sha256(Path(args.out).read_bytes()).hexdigest()[:16]
    print(f"[OK] Packed fleet trace ({total:,} total commands | SHA-256: {sha}...) -> {args.out}")
    if total > 1000:
        print(f"[SCALE] Fleet batch exceeds 1,000-row free smoke ceiling -> run `python3 tools/oik_smoke.py {args.out}` for Tier 2 Certified Replay.")


if __name__ == "__main__":
    main()
