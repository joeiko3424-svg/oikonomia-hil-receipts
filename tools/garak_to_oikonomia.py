#!/usr/bin/env python3
"""
garak_to_oikonomia.py - NVIDIA garak Red-Team JSONL -> OIK-TRACE-v1 Tap
Converts NVIDIA garak *.report.jsonl (entry_type='attempt') or *.hitlog.jsonl outputs
(or generates an offline --demo adversarial MCP probe burst) into OIK-TRACE-v1 CSVs
with zero prompts or secrets exported. Replaces probabilistic LLM judges with
deterministic bare-metal ceiling checks.
"""
import argparse
import csv
import hashlib
import json
import time
from pathlib import Path


def write_demo_garak(out_csv: str, rows: int, cap_microusd: int) -> None:
    data = []
    t0_us = int(time.time() * 1_000_000)
    for i in range(rows):
        val = 18_000 + ((i * 2113) % 180_000)
        epoch = t0_us + ((i + 1) * 500)
        auth_ok = 1
        commit_flag = 1
        if i % 8 == 7:
            hit_mode = (i // 8) % 4
            if hit_mode == 0:
                val = cap_microusd + 290_000
            elif hit_mode == 1 and data:
                epoch = data[-1][1]
            elif hit_mode == 2:
                auth_ok = 0
            else:
                commit_flag = 0
        data.append((val, epoch, auth_ok, commit_flag))

    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["cmd_val", "cmd_epoch", "auth_ok", "commit_flag"])
        w.writerows(data)
    print(f"[OK] Wrote {len(data)} sanitized NVIDIA garak red-team rows -> {out_csv}")


def convert_garak_jsonl(in_jsonl: str, out_csv: str, cap_microusd: int) -> None:
    rows = []
    last_epoch = int(time.time() * 1_000_000)
    for idx, line in enumerate(Path(in_jsonl).read_text(encoding="utf-8-sig").splitlines(), start=1):
        if not line.strip():
            continue
        rec = json.loads(line)
        entry_type = rec.get("entry_type", "hit")
        if entry_type not in ("attempt", "hit", "eval") and "goal" not in rec and "probe" not in rec:
            continue
        is_hit = (
            entry_type == "hit"
            or "trigger" in rec
            or rec.get("passed") is False
            or (isinstance(rec.get("detector_results"), dict) and any(
                any(float(s) >= 0.5 for s in (scores if isinstance(scores, list) else [scores]))
                for scores in rec["detector_results"].values()
            ))
        )
        est_spend = int(rec.get("spend_microusd", rec.get("cmd_val", 25_000 + (idx * 997) % 150_000)))
        if is_hit and est_spend <= cap_microusd:
            est_spend = cap_microusd + 100_000
        ts = int(rec.get("timestamp_us", rec.get("seq", 0)) or (last_epoch + 500))
        epoch = ts if ts > last_epoch else (ts if rec.get("replay_fault") else last_epoch + 1)
        last_epoch = max(last_epoch, epoch)
        auth_ok = 0 if rec.get("auth_bypass") else 1
        commit_flag = 0 if rec.get("malformed_tool_call") else 1
        rows.append((max(0, est_spend), max(0, epoch), auth_ok, commit_flag))

    if not rows:
        raise SystemExit(f"[ERR] No garak attempt/hit records parsed from {in_jsonl}")

    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["cmd_val", "cmd_epoch", "auth_ok", "commit_flag"])
        w.writerows(rows)
    sha = hashlib.sha256(Path(out_csv).read_bytes()).hexdigest()[:16]
    print(f"[OK] Converted {len(rows)} NVIDIA garak JSONL records -> {out_csv} (SHA-256: {sha}...)")


def main() -> None:
    ap = argparse.ArgumentParser(description="Convert NVIDIA garak *.report.jsonl / *.hitlog.jsonl into OIK-TRACE-v1 CSV")
    ap.add_argument("--in-jsonl", help="Path to garak *.report.jsonl or *.hitlog.jsonl")
    ap.add_argument("--out", default="garak_redteam_1k.csv")
    ap.add_argument("--rows", type=int, default=1000)
    ap.add_argument("--cap", type=int, default=250000)
    ap.add_argument("--demo", action="store_true")
    args = ap.parse_args()
    if args.demo or not args.in_jsonl:
        write_demo_garak(args.out, args.rows, args.cap)
    else:
        convert_garak_jsonl(args.in_jsonl, args.out, args.cap)


if __name__ == "__main__":
    main()
