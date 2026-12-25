[![Launch Isaac & Host Jitter Bench on NVIDIA Brev](https://img.shields.io/badge/NVIDIA_Brev-Launch_Isaac_%26_Host_Jitter_Bench-76B900?style=for-the-badge&logo=nvidia&logoColor=white)](https://brev.nvidia.com/launchable/deploy/now?launchableID=env-3Nu6snS9RhnYciJfFftPfezBpKi) [![Launch NemoClaw & OpenShell Gate on NVIDIA Brev](https://img.shields.io/badge/NVIDIA_Brev-Launch_NemoClaw_Agent_Spend_Gate-76B900?style=for-the-badge&logo=nvidia&logoColor=white)](https://brev.nvidia.com/launchable/deploy/now?launchableID=env-3NwFF7cnhT37Hp2W5UE6RyrS5o0)

# Oikonomia Hardware Safety Gate (`agfi-094199e7954cd87a2`) - Bare-Metal AWS F2 HIL Receipts & Trace Replay Kit

Empirical hardware-in-the-loop (HIL) silicon receipts, JSON schemas, and zero-dependency client trace formatting utilities for **Oikonomia Layer-0** executing on physical **AMD/Xilinx Virtex UltraScale+ (`VU47P`)** FPGA silicon on AWS EC2 `f2.6xlarge` (`PCIe BDF 0000:34:00.0`).

> **Verification Status:** 1,160,000+ live bare-metal HIL evaluations archived on physical AWS F2 FPGA silicon (`MAGIC_ID = 0x4F494B32` / `"OIK2"`, Vivado 2024.1 timing-closed at `+0.097 ns` WNS with `0` violated paths). Not a CPU simulation or software mock.

---

## 1. Empirical AWS F2 (`VU47P`) Silicon Benchmarks

All multi-vertical benchmarks were executed bare-metal in C over memory-mapped PCIe `BAR0` (`O_RDWR | O_SYNC` with `mfence`/`lfence` barriers, CPU-pinned via `sched_setaffinity` + `mlockall`):

| Workload Suite | Commands Evaluated | Pass / Shunted | CPU-Pinned BAR0 Latency (`p50` / `p99`) | Verified Hardware Safety & Audit Invariant |
| :--- | :--- | :--- | :--- | :--- |
| **Core Silicon Bring-Up** | `10,000` (unpinned) | `5,000` / `5,000` | `1,300 ns` / `1,411 ns` | `250.003-250.004 MHz` live clock (`4.000 ns` gate period); `5/5` fault shunts verified |
| **Surgical & Healthcare Actuation** | `50,000` | `40,000` / `10,000` | **`1,110 ns` / `1,130 ns`** | `egress_val = 0` on `10,000 / 10,000` injected faults; hardware counter parity OK |
| **Robotics & Servo Control Loops** | `100,000` | `90,000` / `10,000` | **`1,110 ns` / `1,130 ns`** | **`0` missed deadlines** against both `100 us` (10 kHz) and `1 ms` (1 kHz) control budgets |
| **Electronic Trading & Risk Kill-Switch** | `1,000,000` | `750,000` / `250,001` | **`1,280 ns` / `1,300 ns`** | **`414.76 kOPS`** sustained (`2.411 s`); **0-overshoot** hardware ceiling cutoff |
| **Deep Bijective State Unwind** | `10,000` fwd + `10,000` inv | `STEP_IDX = 0` | `20.50 ms` total sweep | **`0` bits drift** across 256-byte reversible state manifold for post-incident forensics |

Raw machine-readable receipts are archived in [`receipts/oikonomia_hil_silicon_receipt.json`](receipts/oikonomia_hil_silicon_receipt.json) and [`receipts/oikonomia_multivertical_silicon_receipt.json`](receipts/oikonomia_multivertical_silicon_receipt.json).

---

## 2. Two-Minute Local Quickstart (Test Your Own Trace Schema)

No proprietary model weights, ROS 2 nodes, or trading strategies leave your machine. Format a sanitized 4-column integer CSV (`cmd_val,cmd_epoch,auth_ok,commit_flag`):

```bash
# 1. Observe your local OS scheduler wakeup tail spikes vs. a 100 us control budget
python tools/measure_host_os_jitter.py

# 2. Validate & SHA-256 hash a 1,000-row surgical, ROS 2, or pre-trade sample trace
python tools/format_trace.py samples/surgical_dosing_fault_1k.csv 500 50000
```

---

## 3. Run Your Trace on Physical AWS F2 `VU47P` Silicon (Zero VPC / Driver Install)

Oikonomia provides **Verification-as-an-Output** - executing your sanitized command trace directly against locked `agfi-094199e7954cd87a2` hardware and returning the signed JSON silicon receipt and engineering report without requiring third-party AMI deployment or kernel drivers:

1. **Free 1,000-Row Live Smoke Test (Async JSON Silicon Receipt):**
   Email your `.csv` and `.manifest.json` (up to 1,000 rows) to **`contact@oikonomia-platform.com`** with subject `HIL SMOKE TEST`.
2. **[**Book Certified 100k-1M Command Trace-Replay & Fault-Injection Packet ($1,500, 48-Hr Turnaround)**](https://buy.stripe.com/14A28r6oyfzzdXL2dDb7y02):**
   Includes full CPU-pinned `BAR0` latency distribution (`p50` / `p99` / `p99.9` / `max`), `5/5` fault-injection zero-egress verification (`cap`, monotonic `epoch` anti-replay, `auth` token, `commit` flag, and cumulative `usage` ceiling), 10,000-step reversible manifold bit-drift check, and S3-archived JSON receipt suitable for internal **FDA 510(k) PCCP**, **ISO 10218**, or **Pre-Trade Risk** engineering appendices.

---

## 4. Scope & Diligence Guardrails

* **Physical Substrate:** All benchmarks reflect live FPGA silicon execution on AWS EC2 `f2.6xlarge` (`AMD/Xilinx VU47P`, `agfi-094199e7954cd87a2`) driven by CPU-pinned host C HIL harnesses - not a taped-out ASIC.
* **Regulatory Scope:** Verification packets provide repeatable hardware engineering evidence to support internal R&D and pre-submission preparation; they do not constitute standalone FDA clearance, ISO 13485 certification, or ISO 10218 certification.
* **IP Boundary:** Proprietary SystemVerilog RTL and routed DCPs remain encapsulated inside Oikonomia's AWS environment; client utilities and schemas in this repository are released under the MIT License.

## Isaac Sim 6.2 ROS 2 Tap, OpenShell Agent Backstop & Brev Launchable

### A. One-Command ROS 2 / Isaac Sim Joint-Torque Tap (`tools/isaac_to_oikonomia.py`)
Capture live `std_msgs/Float64MultiArray` or `sensor_msgs/JointState` actuation streams into a sanitized 4-column integer trace (zero neural weights or URDFs exported), or generate an offline demo trace anywhere:

```bash
python3 tools/isaac_to_oikonomia.py --demo --out samples/ros2_demo_1k.csv
python3 tools/format_trace.py samples/ros2_demo_1k.csv 250000 100000
```

### B. Autonomous Agent Hardware Spend & Action Ceiling (`OpenShell` / `NemoClaw` Backstop)
Enforces out-of-band numeric spend/action caps, monotonic tool-call replay nonces, and hardware capability tokens in `4.000 ns` on physical FPGA silicon:

```bash
python3 tools/nemoclaw_mcp_to_oikonomia.py --demo --out samples/nemoclaw_demo_1k.csv
python3 tools/format_trace.py samples/nemoclaw_demo_1k.csv 250000 100000
python3 tools/format_trace.py samples/openshell_agent_spend_ceiling_1k.csv 250000 100000
```

### C. NVIDIA Brev Launchable Notebook
Open `notebooks/oikonomia_brev_launchable.ipynb` in Jupyter or NVIDIA Brev to benchmark container scheduler wakeup spikes side-by-side against physical AWS F2 (`VU47P`, `agfi-094199e7954cd87a2`) receipts.

## Self-Serve Smoke Test, Automated Paywall & Offline Verifier (`OIK-TRACE-v1`)

Validate any 4-column `OIK-TRACE-v1` CSV (`schemas/oik-trace-v1.schema.json`) locally with zero software FPGA simulation, generate a watermarked Tier 1 smoke packet (`<=1,000` rows) or trigger Tier 2 Certified Replay (`>1,000` rows / `--certified`), and verify `in-toto` v1 hardware receipts offline:

```bash
# 1. Tier 1 Free Smoke Validation (<=1,000 rows -> watermarked SMOKE_RECEIPT.json)
python3 tools/oik_smoke.py samples/ros2_servo_100us_1k.csv --vertical robotics --cap 250000

# 2. Tier 2 Certified Hardware Replay (>1,000 rows or --certified -> $1,500 Stripe Checkout)
python3 tools/oik_smoke.py samples/openshell_agent_spend_ceiling_1k.csv --vertical agent --certified

# 3. One-Command Offline in-toto Verification + Dynamic GitHub README Badge
python3 tools/oik_verify.py receipts/oikonomia_reference_attestation.intoto.json --trace receipts/oikonomia_multivertical_silicon_receipt.json --badge
```

## Multi-Domain NVIDIA Ecosystem Taps, MCP Server, GitHub Action & Partner Kit

Every domain normalizer below converts real logs into the exact same 4-column `OIK-TRACE-v1` integer protocol (`cmd_val,cmd_epoch,auth_ok,commit_flag`) with **zero software FPGA mocks** and **zero RTL changes**:

| Domain / NVIDIA Stack Hook | MIT CLI Adapter / Module | Command Quickstart (`--demo` or Live Input) |
| :--- | :--- | :--- |
| **Isaac Sim 6.2 / ROS 2 Live Topics** | `tools/isaac_to_oikonomia.py` | `python3 tools/isaac_to_oikonomia.py --demo --out samples/ros2_1k.csv` |
| **Isaac Lab-Arena / Alpamayo / Offline `.mcap`** | `tools/mcap_ros2_to_oikonomia.py` | `python3 tools/mcap_ros2_to_oikonomia.py --demo --out samples/arena_1k.csv` |
| **NemoClaw / OpenShell / MCP Spend Gate** | `tools/nemoclaw_mcp_to_oikonomia.py` | `python3 tools/nemoclaw_mcp_to_oikonomia.py --demo --out samples/nc_1k.csv` |
| **NVIDIA `garak` Adversarial Red-Team JSONL** | `tools/garak_to_oikonomia.py` | `python3 tools/garak_to_oikonomia.py --demo --out samples/garak_1k.csv` |
| **NVIDIA NeMo Relay Durable Sim Agents** | `tools/nemo_relay_to_oikonomia.py` | `python3 tools/nemo_relay_to_oikonomia.py --demo --out samples/relay_1k.csv` |
| **NVIDIA Holoscan Finance 1.0 & Surgical 5.0** | `tools/holoscan_to_oikonomia.py` | `python3 tools/holoscan_to_oikonomia.py --mode finance --demo` |
| **AI Factory Power & Cooling (`DSX Air` / Redfish)** | `tools/aifactory_power_to_oikonomia.py` | `python3 tools/aifactory_power_to_oikonomia.py --demo` |
| **Orbital Space Compute & CCSDS Thrusters** | `tools/space_ccsds_to_oikonomia.py` | `python3 tools/space_ccsds_to_oikonomia.py --demo` |
| **Stdio MCP Pre-Flight Logger Server** | `tools/oik_mcp_preflight_server.py` | `python3 tools/oik_mcp_preflight_server.py --self-test` |
| **Pre-510(k) PCCP / Pre-Halos ISO 10218 / OWASP Annex** | `tools/oik_pccp_export.py` | `python3 tools/oik_pccp_export.py receipts/oikonomia_reference_attestation.intoto.json` |
| **Wholesale (`$1,200`) & Academic (`$0`) Programs** | `docs/WHOLESALE_AND_ACADEMIC_PROGRAM.md` | Net-15 partner kit, audit intake clause & `CITATION.cff` rules |

### Drop-In GitHub Actions CI/CD Pull-Request Gate (`action.yml`)
```yaml
- uses: joeiko3424-svg/oikonomia-hil-receipts@main
  with:
    trace_csv: samples/ros2_servo_100us_1k.csv
    vertical: robotics
    cap_limit: '250000'
```

### Wave-2 Physical AI, DPU, Enterprise Solver, 6G RAN, QPU & SARIF Extensions

| Emerging NVIDIA Ecosystem Workflow | MIT CLI Module | Quickstart (`--demo` or Live Telemetry) |
| :--- | :--- | :--- |
| **Halos SAFE & DRIVE AGX Thor AV Bounds** | `tools/halos_safe_drive_to_oikonomia.py` | `python3 tools/halos_safe_drive_to_oikonomia.py --demo` |
| **SOMA Retargeter & Cosmos 3 Humanoid Motion** | `tools/soma_cosmos_humanoid_to_oikonomia.py` | `python3 tools/soma_cosmos_humanoid_to_oikonomia.py --demo` |
| **BlueField-4 Sentry & DOCA Pre-Flight Gate** | `tools/bluefield_sentry_doca_to_oikonomia.py` | `python3 tools/bluefield_sentry_doca_to_oikonomia.py --demo` |
| **cuOpt MIP Solvers & Auto-Ontology Commitments** | `tools/cuopt_auto_ontology_to_oikonomia.py` | `python3 tools/cuopt_auto_ontology_to_oikonomia.py --demo` |
| **Verifiable OCI-Packaged Agent Skills** | `tools/oci_skill_manifest_to_oikonomia.py` | `python3 tools/oci_skill_manifest_to_oikonomia.py --demo` |
| **NeMo Gym Chip-Design & Factory Ops Agents** | `tools/nemo_gym_eda_to_oikonomia.py` | `python3 tools/nemo_gym_eda_to_oikonomia.py --demo` |
| **NVIDIA Aerial Sense 6G & Telecom RAN EIRP** | `tools/aerial_sense_ran_to_oikonomia.py` | `python3 tools/aerial_sense_ran_to_oikonomia.py --demo` |
| **Groq 3 LPX & Slurm HRES Hybrid QPU Control** | `tools/qpu_groqlpx_control_to_oikonomia.py` | `python3 tools/qpu_groqlpx_control_to_oikonomia.py --demo` |
| **GitHub Code Scanning SARIF v2.1.0 Exporter** | `tools/oik_sarif_export.py` | `python3 tools/oik_sarif_export.py samples/ros2_servo_100us_1k.csv` |
| **Mega Omniverse & Multi-Agent Fleet Bundler** | `tools/oik_fleet_rollout_pack.py` | `python3 tools/oik_fleet_rollout_pack.py --demo --units 8 --steps-per-unit 300` |

