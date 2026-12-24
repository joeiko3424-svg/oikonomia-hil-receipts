#!/usr/bin/env python3
"""
nemoclaw_mcp_to_oikonomia.py - Sanitized NemoClaw / OpenClaw / OpenShell / MCP Tap
Normalizes autonomous agent JSONL tool-call streams (or generates an offline --demo
runaway spend burst) into Oikonomia's 4-column uint64 HIL trace schema
(cmd_val, cmd_epoch, auth_ok, commit_flag) with zero prompts or API keys exported.
"""
import argparse
import csv
import json
import time
from pathlib import Path


def write_demo_agent_burst(out_csv: str, rows: int, cap_units: int) -> None:
    data = []
    t0_us = int(time.time() * 1_000_000)
    for i in range(rows):
        spend_units = 12_500 + ((i * 1733) % 195_000)
        epoch = t0_us + ((i + 1) * 1000)
        auth_ok = 1
        commit_flag = 1
        if i % 10 == 9:
            fault = (i // 10) % 4
            if fault == 0:
                spend_units = cap_units + 175_000  # Runaway recursive tool/API spend
            elif fault == 1 and data:
                epoch = data[-1][1]                # Replayed tool-call nonce
            elif fault == 2:
                auth_ok = 0                        # Revoked OpenShell delegation token
            else:
                commit_flag = 0                    # Uncommitted speculative tool call
        data.append((spend_units, epoch, auth_ok, commit_flag))

    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["cmd_val", "cmd_epoch", "auth_ok", "commit_flag"])
        w.writerows(data)
    print(f"[OK] Wrote {len(data)} sanitized NemoClaw/OpenShell rows -> {out_csv}")


def convert_jsonl(in_jsonl: str, out_csv: str) -> None:
    rows = []
    last_epoch = 0
    for line in Path(in_jsonl).read_text(encoding="utf-8-sig").splitlines():
        if not line.strip():
            continue
        rec = json.loads(line)
        val = int(rec.get("spend_units", rec.get("cmd_val", 0)))
        epoch = int(rec.get("timestamp_us", rec.get("cmd_epoch", last_epoch + 1)))
        auth_ok = 1 if rec.get("delegation_valid", rec.get("auth_ok", 1)) else 0
        commit_flag = 1 if rec.get("commit", rec.get("commit_flag", 1)) else 0
        rows.append((val, epoch, auth_ok, commit_flag))
        last_epoch = max(last_epoch, epoch)

    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["cmd_val", "cmd_epoch", "auth_ok", "commit_flag"])
        w.writerows(rows)
    print(f"[OK] Converted {len(rows)} JSONL agent tool calls -> {out_csv}")


def main() -> None:
    ap = argparse.ArgumentParser(description="Export NemoClaw / OpenClaw / MCP logs to Oikonomia 4-col CSV")
    ap.add_argument("--in-jsonl", help="Path to sanitized agent JSONL log")
    ap.add_argument("--out", default="nemoclaw_capture_1k.csv")
    ap.add_argument("--rows", type=int, default=1000)
    ap.add_argument("--cap", type=int, default=250000)
    ap.add_argument("--demo", action="store_true")
    args = ap.parse_args()
    if args.demo or not args.in_jsonl:
        write_demo_agent_burst(args.out, args.rows, args.cap)
    else:
        convert_jsonl(args.in_jsonl, args.out)


if __name__ == "__main__":
    main()
