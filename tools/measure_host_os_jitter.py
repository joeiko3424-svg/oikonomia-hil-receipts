#!/usr/bin/env python3
"""
Local Host OS Scheduler & Guardrail Jitter Baseline
Run locally to observe user-space wakeup/IPC tail spikes vs. 100 us (100,000 ns) servo/risk budgets.
Compare output against receipts/oikonomia_multivertical_silicon_receipt.json (1,110 ns p50 / 1,130 ns p99).
"""
import time

ITERS = 20000
BUDGET_NS = 100_000  # 100 microseconds

def run_baseline():
    samples = []
    for _ in range(ITERS):
        t0 = time.perf_counter_ns()
        time.sleep(0)
        t1 = time.perf_counter_ns()
        samples.append(t1 - t0)
    samples.sort()
    p50 = samples[int(ITERS * 0.50)]
    p99 = samples[int(ITERS * 0.99)]
    p999 = samples[int(ITERS * 0.999)]
    mx = samples[-1]
    misses = sum(1 for s in samples if s > BUDGET_NS)
    print(f"Host OS Scheduler Yield ({ITERS} iters):")
    print(f"  p50   : {p50:>9,} ns")
    print(f"  p99   : {p99:>9,} ns")
    print(f"  p99.9 : {p999:>9,} ns")
    print(f"  max   : {mx:>9,} ns")
    print(f"  >100us budget spikes: {misses} (vs. 0 misses across 100,000 cmds on AWS F2 agfi-094199e7954cd87a2)")

if __name__ == "__main__":
    run_baseline()
