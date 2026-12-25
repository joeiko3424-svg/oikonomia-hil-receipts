#!/usr/bin/env python3
"""
oik_smoke.py - Oikonomia Layer-0 Self-Serve Trace Validator & Usage-Gated Paywall CLI
Validates OIK-TRACE-v1 4-column CSV traces locally with ZERO software FPGA simulation.
  - Tier 1 (<= 1,000 rows): Emits watermarked SMOKE_RECEIPT.json (NON-CERTIFIED) for free async AWS F2 smoke replay.
  - Tier 2 (> 1,000 rows or --certified): Triggers $1,500 Stripe Checkout for certified 100k-1M bare-metal AWS F2 replay
    with unwatermarked in-toto/SLSA attestation + offline oik_verify.py + GitHub README badge.
"""
import argparse
import csv
import datetime
import hashlib
import json
import sys
from pathlib import Path

FREE_ROW_LIMIT = 1000
STRIPE_CERTIFIED_URL = "https://buy.stripe.com/14A28r6oyfzzdXL2dDb7y02"
CONTACT_EMAIL = "contact@oikonomia-platform.com"
REQUIRED_COLS = ["cmd_val", "cmd_epoch", "auth_ok", "commit_flag"]


def validate_trace(csv_path: Path) -> tuple[int, str, int]:
    raw_bytes = csv_path.read_bytes()
    trace_sha256 = hashlib.sha256(raw_bytes).hexdigest()
    rows = 0
    max_val = 0
    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != REQUIRED_COLS:
            raise SystemExit(f"[ERR] Invalid OIK-TRACE-v1 header: {reader.fieldnames}. Expected: {REQUIRED_COLS}")
        for idx, row in enumerate(reader, start=1):
            try:
                v = int(row["cmd_val"])
                e = int(row["cmd_epoch"])
                a = int(row["auth_ok"])
                c = int(row["commit_flag"])
            except (ValueError, TypeError) as exc:
                raise SystemExit(f"[ERR] Non-integer value at row {idx}: {exc}")
            if v < 0 or e < 0 or a not in (0, 1) or c not in (0, 1):
                raise SystemExit(f"[ERR] Out-of-domain field at row {idx}: {row}")
            if v > max_val:
                max_val = v
            rows += 1
    if rows == 0:
        raise SystemExit("[ERR] Trace CSV contains 0 data rows.")
    return rows, trace_sha256, max_val


def main() -> None:
    ap = argparse.ArgumentParser(description="Oikonomia OIK-TRACE-v1 Self-Serve Smoke Test & Certified Replay CLI")
    ap.add_argument("trace_csv", help="Path to sanitized 4-column OIK-TRACE-v1 CSV")
    ap.add_argument("--vertical", choices=["robotics", "agent", "clinical", "finance"], default="robotics")
    ap.add_argument("--cap", type=int, default=250000, help="Hardware cap_limit threshold (uint64)")
    ap.add_argument("--certified", action="store_true", help="Request unwatermarked certified 100k-1M AWS F2 replay ($1,500)")
    ap.add_argument("--out", help="Output JSON path")
    args = ap.parse_args()

    csv_path = Path(args.trace_csv)
    if not csv_path.exists():
        raise SystemExit(f"[ERR] File not found: {csv_path}")

    rows, trace_sha256, max_val = validate_trace(csv_path)
    now_utc = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")

    if rows > FREE_ROW_LIMIT or args.certified:
        out_path = Path(args.out) if args.out else csv_path.with_name("CERTIFIED_REPLAY_ORDER.json")
        order = {
            "schema": "OIK-TRACE-v1",
            "tier": "TIER_2_CERTIFIED_REPLAY",
            "status": "PAYMENT_REQUIRED",
            "created_utc": now_utc,
            "trace_file": csv_path.name,
            "trace_sha256": trace_sha256,
            "rows": rows,
            "max_cmd_val_observed": max_val,
            "requested_cap_limit": args.cap,
            "vertical": args.vertical,
            "target_silicon": {
                "provider": "aws_ec2_f2",
                "fpga_part": "xcvu47p",
                "agfi_id": "agfi-094199e7954cd87a2",
                "magic_id_hex": "0x4F494B32"
            },
            "deliverables": [
                "Unwatermarked in-toto/SLSA v1 hardware attestation signed by Oikonomia",
                "Offline verification via tools/oik_verify.py (no account required)",
                "Dynamic GitHub README verification badge bound to trace SHA-256"
            ],
            "checkout_url": STRIPE_CERTIFIED_URL,
            "price_usd": 1500,
            "wholesale_partner_price_usd": 1200,
            "disclaimer": "Physical AWS F2 FPGA HIL verification only. Not an ASIC tape-out or standalone FDA/ISO certification."
        }
        out_path.write_bytes((json.dumps(order, indent=2) + "\n").encode("utf-8"))
        print("=" * 72)
        print("OIKONOMIA LAYER-0 | TIER 2 CERTIFIED SILICON REPLAY REQUIRED")
        print("=" * 72)
        reason = "--certified flag requested" if args.certified else f"{rows:,} rows exceeds {FREE_ROW_LIMIT:,}-row free smoke ceiling"
        print(f"Trigger   : {reason}")
        print(f"Trace SHA : {trace_sha256}")
        print(f"Order File: {out_path}")
        print(f"Checkout  : {STRIPE_CERTIFIED_URL}  ($1,500 fixed | 100k-1M rows)")
        print(f"Partners  : Wholesale $1,200 net for FDA/ISO/MCP audit firms -> {CONTACT_EMAIL}")
        print("Next Step : Complete checkout and email your CSV + order JSON to contact@oikonomia-platform.com")
        print("=" * 72)
        sys.exit(2)

    out_path = Path(args.out) if args.out else csv_path.with_name("SMOKE_RECEIPT.json")
    smoke = {
        "schema": "OIK-TRACE-v1",
        "tier": "TIER_1_FREE_SMOKE",
        "watermark": "NON-CERTIFIED / MAX 1,000 ROWS / PRE-EXECUTION SUBMISSION PACKET",
        "created_utc": now_utc,
        "trace_file": csv_path.name,
        "trace_sha256": trace_sha256,
        "rows": rows,
        "max_cmd_val_observed": max_val,
        "requested_cap_limit": args.cap,
        "vertical": args.vertical,
        "fpga_simulation_performed": False,
        "hardware_baseline_anchor": {
            "agfi_id": "agfi-094199e7954cd87a2",
            "magic_id_hex": "0x4F494B32",
            "measured_clock_mhz": 250.003,
            "p50_ns": 1110,
            "p99_ns": 1130,
            "verified_evaluations": 1160000
        },
        "async_submission": {
            "email": CONTACT_EMAIL,
            "subject": "HIL SMOKE TEST",
            "attach": [csv_path.name, out_path.name]
        },
        "upgrade_url": STRIPE_CERTIFIED_URL,
        "disclaimer": "Watermarked Tier 1 smoke submission packet (no software FPGA mock). For unwatermarked in-toto hardware receipts (100k-1M rows), upgrade to Tier 2."
    }
    out_path.write_bytes((json.dumps(smoke, indent=2) + "\n").encode("utf-8"))
    print(f"[PASS] OIK-TRACE-v1 Validated ({rows} rows | SHA-256: {trace_sha256[:16]}...)")
    print(f"[OK]   Watermarked Tier 1 packet -> {out_path}")
    print(f"[NEXT] Free AWS F2 smoke run: email {csv_path.name} + {out_path.name} to {CONTACT_EMAIL} (Subject: HIL SMOKE TEST)")
    print(f"[PRO]  Need >1,000 rows or unwatermarked in-toto attestation? {STRIPE_CERTIFIED_URL}")


if __name__ == "__main__":
    main()
