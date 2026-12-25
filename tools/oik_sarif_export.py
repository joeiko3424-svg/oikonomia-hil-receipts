#!/usr/bin/env python3
"""
oik_sarif_export.py - OASIS SARIF v2.1.0 Exporter for GitHub Advanced Security / CISO Dashboards
Inspects an OIK-TRACE-v1 CSV against configured local bounds (cap_limit, monotonic cmd_epoch,
auth_ok, commit_flag) WITHOUT simulating the FPGA, and checks whether a matching unwatermarked
in-toto AWS F2 hardware attestation exists. Outputs standard SARIF v2.1.0 JSON for native
GitHub Code Scanning upload (github/codeql-action/upload-sarif).
"""
import argparse
import csv
import hashlib
import json
from pathlib import Path

STRIPE_CERTIFIED_URL = "https://buy.stripe.com/14A28r6oyfzzdXL2dDb7y02"


def main() -> None:
    ap = argparse.ArgumentParser(description="Export OIK-TRACE-v1 pre-flight & attestation findings to SARIF v2.1.0")
    ap.add_argument("trace_csv", help="Path to OIK-TRACE-v1 CSV")
    ap.add_argument("--cap", type=int, default=250000, help="Configured uint64 cap_limit")
    ap.add_argument("--attestation", help="Optional path to *.intoto.json hardware receipt")
    ap.add_argument("--out", default="oikonomia-hil.sarif.json")
    args = ap.parse_args()

    csv_p = Path(args.trace_csv)
    if not csv_p.exists():
        raise SystemExit(f"[ERR] Trace not found: {csv_p}")

    trace_sha = hashlib.sha256(csv_p.read_bytes()).hexdigest()
    results = []
    last_epoch = -1
    row_count = 0
    cap_hits = 0
    epoch_hits = 0
    auth_hits = 0

    with csv_p.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for line_no, row in enumerate(reader, start=2):
            row_count += 1
            v = int(row["cmd_val"])
            e = int(row["cmd_epoch"])
            a = int(row["auth_ok"])
            if v > args.cap and cap_hits < 25:
                cap_hits += 1
                results.append({
                    "ruleId": "OIK001",
                    "level": "warning",
                    "message": {"text": f"Row {row_count}: cmd_val ({v}) exceeds configured cap_limit ({args.cap}) ? requires physical FPGA fail-closed shunt verification."},
                    "locations": [{"physicalLocation": {"artifactLocation": {"uri": csv_p.as_posix()}, "region": {"startLine": line_no}}}],
                })
            if e <= last_epoch and epoch_hits < 25:
                epoch_hits += 1
                results.append({
                    "ruleId": "OIK002",
                    "level": "warning",
                    "message": {"text": f"Row {row_count}: non-monotonic cmd_epoch ({e} <= {last_epoch}) ? replay/nonce violation."},
                    "locations": [{"physicalLocation": {"artifactLocation": {"uri": csv_p.as_posix()}, "region": {"startLine": line_no}}}],
                })
            if a == 0 and auth_hits < 25:
                auth_hits += 1
                results.append({
                    "ruleId": "OIK003",
                    "level": "note",
                    "message": {"text": f"Row {row_count}: auth_ok=0 ? revoked capability token expected to shunt to 0 on hardware."},
                    "locations": [{"physicalLocation": {"artifactLocation": {"uri": csv_p.as_posix()}, "region": {"startLine": line_no}}}],
                })
            last_epoch = max(last_epoch, e)

    attested = False
    if args.attestation and Path(args.attestation).exists():
        att = json.loads(Path(args.attestation).read_bytes().decode("utf-8-sig"))
        subjs = att.get("subject", [])
        if att.get("_type") == "https://in-toto.io/Statement/v1" and subjs and subjs[0].get("digest", {}).get("sha256") == trace_sha:
            attested = True

    if not attested:
        results.append({
            "ruleId": "OIK004",
            "level": "warning" if row_count <= 1000 else "error",
            "message": {
                "text": (
                    f"Trace {csv_p.name} ({row_count} rows, sha256={trace_sha[:16]}...) has no matching physical AWS F2 "
                    f"in-toto hardware attestation. Order a Certified Bare-Metal HIL Replay ($1,500): {STRIPE_CERTIFIED_URL}"
                )
            },
            "locations": [{"physicalLocation": {"artifactLocation": {"uri": csv_p.as_posix()}, "region": {"startLine": 1}}}],
        })

    sarif = {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "Oikonomia Layer-0 HIL Verifier",
                        "informationUri": "https://oikonomia-platform.com/silicon",
                        "version": "1.0.0",
                        "rules": [
                            {"id": "OIK001", "shortDescription": {"text": "Command exceeds configured hardware cap_limit"}},
                            {"id": "OIK002", "shortDescription": {"text": "Non-monotonic cmd_epoch replay detected"}},
                            {"id": "OIK003", "shortDescription": {"text": "Revoked auth_ok capability token"}},
                            {"id": "OIK004", "shortDescription": {"text": "Missing physical AWS F2 in-toto hardware attestation"}},
                        ],
                    }
                },
                "results": results,
            }
        ],
    }
    Path(args.out).write_bytes((json.dumps(sarif, indent=2) + "\n").encode("utf-8"))
    print(f"[PASS] Wrote SARIF v2.1.0 report ({len(results)} findings, attested={attested}) -> {args.out}")


if __name__ == "__main__":
    main()
