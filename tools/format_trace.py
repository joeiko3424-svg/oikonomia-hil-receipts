#!/usr/bin/env python3
"""
Oikonomia HIL Trace Formatter & Schema Validator (Client Utility - Zero Proprietary RTL)
Validates sanitized robotics, surgical dosing, or pre-trade risk CSV streams for
hardware-in-the-loop replay against physical AWS F2 VU47P silicon (agfi-094199e7954cd87a2).
"""
import csv
import hashlib
import json
import sys
from pathlib import Path

REQUIRED_COLS = ("cmd_val", "cmd_epoch", "auth_ok", "commit_flag")

def validate_and_pack(csv_path: str, cap_limit: int, max_evals: int) -> dict:
    path = Path(csv_path)
    rows = []
    with path.open("r", newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames or any(c not in reader.fieldnames for c in REQUIRED_COLS):
            raise ValueError(f"CSV must contain columns: {REQUIRED_COLS}")
        for idx, r in enumerate(reader, start=1):
            val = int(r["cmd_val"])
            epoch = int(r["cmd_epoch"])
            auth_ok = 1 if int(r["auth_ok"]) == 1 else 0
            commit = 1 if int(r["commit_flag"]) == 1 else 0
            if val < 0 or epoch < 0:
                raise ValueError(f"Row {idx}: cmd_val and cmd_epoch must be non-negative integers.")
            rows.append((val, epoch, auth_ok, commit))

    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    manifest = {
        "input_file": path.name,
        "input_sha256": digest,
        "row_count": len(rows),
        "requested_cap_limit": int(cap_limit),
        "requested_max_evals": int(max_evals),
        "service_tier": "FREE_1K_SMOKE_TEST" if len(rows) <= 1000 else "CERTIFIED_100K_HIL_REPLAY",
        "target_silicon": "aws_ec2_f2_xcvu47p",
        "target_agfi": "agfi-094199e7954cd87a2"
    }
    out_manifest = path.with_suffix(".manifest.json")
    out_manifest.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"[OK] Validated {len(rows)} commands | SHA-256: {digest[:16]}... -> {out_manifest.name}")
    return manifest

if __name__ == "__main__":
    if len(sys.argv) != 4:
        print("Usage: python format_trace.py <trace.csv> <cap_limit_uint64> <max_evals_uint64>")
        sys.exit(1)
    validate_and_pack(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]))
