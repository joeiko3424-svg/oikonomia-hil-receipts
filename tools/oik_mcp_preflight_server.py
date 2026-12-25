#!/usr/bin/env python3
"""
oik_mcp_preflight_server.py - Zero-Dependency Stdio MCP Pre-Flight Logger & Usage-Gate Server
Implements Model Context Protocol (JSON-RPC 2.0 over stdio) using 100% Python stdlib.
Allows any MCP client (Claude Code, Cursor, NemoClaw, OpenClaw, Hermes Agent) to log and
schema-check high-consequence tool calls into canonical OIK-TRACE-v1 CSV format locally
(ZERO software FPGA simulation), automatically surfacing the $1,500 Certified AWS F2 Replay
link once a session exceeds the 1,000-row smoke ceiling.
"""
import argparse
import csv
import hashlib
import json
import sys
import time
from pathlib import Path

FREE_ROW_LIMIT = 1000
STRIPE_CERTIFIED_URL = "https://buy.stripe.com/14A28r6oyfzzdXL2dDb7y02"


class OikonomiaMcpSession:
    def __init__(self, log_csv: Path, cap_limit: int) -> None:
        self.log_csv = log_csv
        self.cap_limit = cap_limit
        self.rows = 0
        self.last_epoch = int(time.time() * 1_000_000)
        if not self.log_csv.exists():
            with self.log_csv.open("w", newline="", encoding="utf-8") as f:
                csv.writer(f, lineterminator="\n").writerow(["cmd_val", "cmd_epoch", "auth_ok", "commit_flag"])
        else:
            self.rows = max(0, sum(1 for _ in self.log_csv.open("r", encoding="utf-8")) - 1)

    def record_call(self, cmd_val: int, auth_ok: int = 1, commit_flag: int = 1) -> dict:
        now_us = int(time.time() * 1_000_000)
        epoch = now_us if now_us > self.last_epoch else self.last_epoch + 1
        self.last_epoch = epoch
        v = max(0, int(cmd_val))
        a = 1 if auth_ok else 0
        c = 1 if commit_flag else 0
        with self.log_csv.open("a", newline="", encoding="utf-8") as f:
            csv.writer(f, lineterminator="\n").writerow([v, epoch, a, c])
        self.rows += 1
        sha = hashlib.sha256(self.log_csv.read_bytes()).hexdigest()
        res = {
            "schema": "OIK-TRACE-v1",
            "logged_row": self.rows,
            "cmd_val": v,
            "configured_cap_limit": self.cap_limit,
            "exceeds_configured_cap_locally": v > self.cap_limit,
            "fpga_simulation_performed": False,
            "trace_sha256": sha,
            "tier": "TIER_1_FREE_SMOKE" if self.rows <= FREE_ROW_LIMIT else "TIER_2_CERTIFIED_REQUIRED",
        }
        if self.rows > FREE_ROW_LIMIT:
            res["upgrade_notice"] = (
                f"Session exceeded {FREE_ROW_LIMIT} tool calls. Order a Certified Bare-Metal AWS F2 "
                f"HIL Replay ($1,500) at {STRIPE_CERTIFIED_URL}"
            )
        return res


def handle_rpc(req: dict, sess: OikonomiaMcpSession) -> dict | None:
    method = req.get("method", "")
    req_id = req.get("id")
    if req_id is None:
        return None
    if method == "initialize":
        result = {
            "protocolVersion": "2024-11-05",
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "oikonomia-layer0-mcp-preflight", "version": "1.0.0"},
        }
    elif method == "tools/list":
        result = {
            "tools": [
                {
                    "name": "oikonomia_preflight_log",
                    "description": "Append an agent action/spend magnitude to an OIK-TRACE-v1 audit CSV (no FPGA simulation).",
                    "inputSchema": {
                        "type": "object",
                        "required": ["cmd_val"],
                        "properties": {
                            "cmd_val": {"type": "integer", "minimum": 0},
                            "auth_ok": {"type": "integer", "enum": [0, 1], "default": 1},
                            "commit_flag": {"type": "integer", "enum": [0, 1], "default": 1},
                        },
                    },
                }
            ]
        }
    elif method == "tools/call":
        args = req.get("params", {}).get("arguments", {})
        rec = sess.record_call(
            cmd_val=int(args.get("cmd_val", 0)),
            auth_ok=int(args.get("auth_ok", 1)),
            commit_flag=int(args.get("commit_flag", 1)),
        )
        result = {"content": [{"type": "text", "text": json.dumps(rec, indent=2)}]}
    else:
        return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Unknown method: {method}"}}
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def main() -> None:
    ap = argparse.ArgumentParser(description="Oikonomia OIK-TRACE-v1 Stdio MCP Pre-Flight Server")
    ap.add_argument("--log-csv", default="mcp_session_trace.csv")
    ap.add_argument("--cap", type=int, default=250000)
    ap.add_argument("--self-test", action="store_true", help="Run offline JSON-RPC self-test and exit")
    args = ap.parse_args()

    sess = OikonomiaMcpSession(Path(args.log_csv), args.cap)
    if args.self_test:
        r1 = handle_rpc({"jsonrpc": "2.0", "id": 1, "method": "initialize"}, sess)
        r2 = handle_rpc({"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"arguments": {"cmd_val": 42000}}}, sess)
        assert r1 and "result" in r1 and r2 and "result" in r2
        print(f"[PASS] MCP Pre-Flight Server JSON-RPC self-test OK -> {args.log_csv}")
        return

    for line in sys.stdin:
        if not line.strip():
            continue
        resp = handle_rpc(json.loads(line), sess)
        if resp is not None:
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
