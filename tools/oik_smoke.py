#!/usr/bin/env python3
"""
oik_smoke.py - Oikonomia Layer-0 Self-Serve Trace Validator & Hash-Locked Paywall CLI
Validates OIK-TRACE-v1 4-column CSV traces locally with ZERO software FPGA simulation.
  - Tier 1 (<= 1,000 rows): Emits watermarked SMOKE_RECEIPT.json (NON-CERTIFIED).
  - Tier 2 (> 1,000 rows or --certified):
      1. Enforces strict uint64 bounds & row cap (<= 1,000,000) BEFORE payment.
      2. Calls https://oikonomia-platform.com/api/preflight for a ChecksumSHA256-locked
         10-minute S3 Presigned PUT URL, uploads the exact bytes directly to S3,
         and calls /api/checkout to mint a hash-locked Stripe Checkout Session URL.
      3. If --offline is passed (or staging env is in maintenance), gracefully writes
         CERTIFIED_REPLAY_ORDER.json with a hash-tagged fallback checkout link.
"""
import argparse
import base64
import csv
import datetime
import hashlib
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

FREE_ROW_LIMIT = 1000
MAX_CERTIFIED_ROWS = 1_000_000
MAX_UINT64 = 18_446_744_073_709_551_615
PLATFORM_ORIGIN = os.environ.get("OIK_API_ORIGIN", "https://oikonomia-platform.com").rstrip("/")
FALLBACK_STRIPE_URL = "https://buy.stripe.com/14A28r6oyfzzdXL2dDb7y02"
CONTACT_EMAIL = "contact@oikonomia-platform.com"
REQUIRED_COLS = ["cmd_val", "cmd_epoch", "auth_ok", "commit_flag"]


def validate_trace(csv_path: Path) -> tuple[int, str, int, bytes]:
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
            if v < 0 or v > MAX_UINT64 or e < 0 or e > MAX_UINT64 or a not in (0, 1) or c not in (0, 1):
                raise SystemExit(f"[ERR] Out-of-domain uint64 field at row {idx}: {row}")
            if v > max_val:
                max_val = v
            rows += 1
    if rows == 0:
        raise SystemExit("[ERR] Trace CSV contains 0 data rows.")
    if rows > MAX_CERTIFIED_ROWS:
        raise SystemExit(f"[ERR] Trace CSV has {rows:,} rows (max single-replay ceiling is {MAX_CERTIFIED_ROWS:,}).")
    return rows, trace_sha256, max_val, raw_bytes


def stage_and_lock_checkout(raw_bytes: bytes, trace_sha256: str, rows: int, vertical: str, cap: int, partner_code: str) -> dict:
    pre_payload = json.dumps({
        "sha256": trace_sha256,
        "rows": rows,
        "byte_length": len(raw_bytes),
        "vertical": vertical,
        "cap_limit": cap,
    }).encode("utf-8")
    pre_req = urllib.request.Request(
        f"{PLATFORM_ORIGIN}/api/preflight",
        data=pre_payload,
        headers={"Content-Type": "application/json", "User-Agent": "oik_smoke/1.1"},
        method="POST",
    )
    with urllib.request.urlopen(pre_req, timeout=15) as resp:
        pre_data = json.loads(resp.read().decode("utf-8"))

    if not pre_data.get("ok"):
        raise RuntimeError(pre_data.get("error", "Preflight API returned ok=false"))

    put_headers = dict(pre_data["required_headers"])
    put_headers["Content-Length"] = str(len(raw_bytes))
    put_req = urllib.request.Request(
        pre_data["upload_url"],
        data=raw_bytes,
        headers=put_headers,
        method="PUT",
    )
    with urllib.request.urlopen(put_req, timeout=60) as put_resp:
        if put_resp.status not in (200, 201, 204):
            raise RuntimeError(f"S3 staging PUT failed with HTTP {put_resp.status}")

    chk_payload = json.dumps({
        "sha256": trace_sha256,
        "rows": rows,
        "vertical": vertical,
        "cap_limit": cap,
        "partner_code": partner_code,
    }).encode("utf-8")
    chk_req = urllib.request.Request(
        f"{PLATFORM_ORIGIN}/api/checkout",
        data=chk_payload,
        headers={"Content-Type": "application/json", "User-Agent": "oik_smoke/1.1"},
        method="POST",
    )
    with urllib.request.urlopen(chk_req, timeout=15) as chk_resp:
        chk_data = json.loads(chk_resp.read().decode("utf-8"))

    if not chk_data.get("ok"):
        raise RuntimeError(chk_data.get("error", "Checkout API returned ok=false"))
    return chk_data


def main() -> None:
    ap = argparse.ArgumentParser(description="Oikonomia OIK-TRACE-v1 Self-Serve Smoke Test & Hash-Locked Certified Replay CLI")
    ap.add_argument("trace_csv", help="Path to sanitized 4-column OIK-TRACE-v1 CSV")
    ap.add_argument("--vertical", choices=["robotics", "agent", "clinical", "finance"], default="robotics")
    ap.add_argument("--cap", type=int, default=250000, help="Hardware cap_limit threshold (uint64)")
    ap.add_argument("--certified", action="store_true", help="Request unwatermarked certified 100k-1M AWS F2 replay ($1,500)")
    ap.add_argument("--partner-code", default="", help="Optional Wholesale Audit Partner token ($1,200 net)")
    ap.add_argument("--offline", action="store_true", help="Skip live S3 preflight upload and emit local order packet only")
    ap.add_argument("--out", help="Output JSON path")
    args = ap.parse_args()

    csv_path = Path(args.trace_csv)
    if not csv_path.exists():
        raise SystemExit(f"[ERR] File not found: {csv_path}")

    rows, trace_sha256, max_val, raw_bytes = validate_trace(csv_path)
    now_utc = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")

    if rows > FREE_ROW_LIMIT or args.certified:
        out_path = Path(args.out) if args.out else csv_path.with_name("CERTIFIED_REPLAY_ORDER.json")
        checkout_url = f"{FALLBACK_STRIPE_URL}?client_reference_id={trace_sha256}"
        staging_mode = "LOCAL_HASH_TAGGED_FALLBACK"
        s3_key = f"staged/{trace_sha256}.csv"
        price_usd = 1500

        if not args.offline:
            try:
                chk = stage_and_lock_checkout(raw_bytes, trace_sha256, rows, args.vertical, args.cap, args.partner_code)
                checkout_url = chk["checkout_url"]
                s3_key = chk.get("s3_key", s3_key)
                price_usd = chk.get("price_usd", 1500)
                staging_mode = "S3_CHECKSUM_LOCKED_ZERO_TOUCH"
            except (urllib.error.URLError, urllib.error.HTTPError, RuntimeError, TimeoutError):
                staging_mode = "LOCAL_HASH_TAGGED_FALLBACK"

        order = {
            "schema": "OIK-TRACE-v1",
            "tier": "TIER_2_CERTIFIED_REPLAY",
            "status": "PREFLIGHT_VERIFIED_AWAITING_PAYMENT",
            "fulfillment_mode": staging_mode,
            "created_utc": now_utc,
            "trace_file": csv_path.name,
            "trace_sha256": trace_sha256,
            "staged_s3_key": s3_key,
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
                "Unwatermarked in-toto/SLSA v1 hardware attestation signed by AWS KMS Ed25519",
                "Offline verification via tools/oik_verify.py (no account required)",
                "Dynamic GitHub README verification badge bound to trace SHA-256"
            ],
            "checkout_url": checkout_url,
            "price_usd": price_usd,
            "wholesale_partner_price_usd": 1200,
            "disclaimer": "Physical AWS F2 FPGA HIL verification only. Not an ASIC tape-out or standalone FDA/ISO certification."
        }
        out_path.write_bytes((json.dumps(order, indent=2) + "\n").encode("utf-8"))
        print("=" * 72)
        print("OIKONOMIA LAYER-0 | TIER 2 CERTIFIED SILICON REPLAY READY")
        print("=" * 72)
        reason = "--certified flag requested" if args.certified else f"{rows:,} rows exceeds {FREE_ROW_LIMIT:,}-row free smoke ceiling"
        print(f"Trigger   : {reason}")
        print(f"Gate Mode : {staging_mode}")
        print(f"Trace SHA : {trace_sha256}")
        print(f"Order File: {out_path}")
        print(f"Checkout  : {checkout_url}  (${price_usd:,} fixed | 100k-1M rows)")
        if staging_mode == "S3_CHECKSUM_LOCKED_ZERO_TOUCH":
            print("Next Step : Complete Stripe Checkout above. Bare-metal AWS F2 execution & SES receipt delivery trigger automatically.")
        else:
            print(f"Partners  : Wholesale $1,200 net for FDA/ISO/MCP audit firms -> {CONTACT_EMAIL}")
            print(f"Next Step : Complete hash-locked checkout above; zero-touch S3 upload activates automatically when online.")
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
        "upgrade_url": f"{PLATFORM_ORIGIN}/silicon#oik-browser-gate",
        "disclaimer": "Watermarked Tier 1 smoke submission packet (no software FPGA mock). For unwatermarked in-toto hardware receipts (100k-1M rows), upgrade to Tier 2."
    }
    out_path.write_bytes((json.dumps(smoke, indent=2) + "\n").encode("utf-8"))
    print(f"[PASS] OIK-TRACE-v1 Validated ({rows} rows | SHA-256: {trace_sha256[:16]}...)")
    print(f"[OK]   Watermarked Tier 1 packet -> {out_path}")
    print(f"[NEXT] Free AWS F2 smoke run: email {csv_path.name} + {out_path.name} to {CONTACT_EMAIL} (Subject: HIL SMOKE TEST)")
    print(f"[PRO]  Need >1,000 rows or zero-touch unwatermarked in-toto attestation? Run with --certified")


if __name__ == "__main__":
    main()
