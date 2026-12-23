#!/usr/bin/env python3
"""
isaac_to_oikonomia.py - Sanitized ROS 2 / Isaac Sim Joint-Command Tap
Converts live ROS 2 Float64MultiArray or JointState commands (or an offline
--demo rollout) into Oikonomia 4-column uint64 HIL trace schema without
exporting proprietary neural weights, kinematics, or URDFs.
"""
import argparse
import csv
import math
import time


def write_demo_trace(out_csv: str, rows: int, scale: float, cap_mnm: int) -> None:
    data = []
    t0_us = int(time.time() * 1_000_000)
    for i in range(rows):
        nm = 145.0 + 75.0 * math.sin(i * 0.09)
        val = int(round(abs(nm) * scale))
        epoch = t0_us + (i * 100)
        auth_ok = 1
        commit_flag = 1
        if i > 0 and i % 125 == 0:
            val = cap_mnm + 45_000
        elif i > 0 and i % 200 == 0:
            epoch = data[-1][1]
        elif i > 0 and i % 333 == 0:
            auth_ok = 0
        data.append((val, epoch, auth_ok, commit_flag))
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["cmd_val", "cmd_epoch", "auth_ok", "commit_flag"])
        w.writerows(data)
    print(f"[OK] Wrote {len(data)} sanitized Isaac demo rows -> {out_csv}")


def run_ros2_tap(topic: str, msg_type: str, out_csv: str, max_rows: int, scale: float) -> None:
    try:
        import rclpy
        from rclpy.node import Node
    except ImportError:
        raise SystemExit("[INFO] rclpy not found. Run inside Isaac ROS container or pass --demo.")
    if msg_type == "joint_state":
        from sensor_msgs.msg import JointState as RosMsg
    else:
        from std_msgs.msg import Float64MultiArray as RosMsg

    class OikonomiaTap(Node):
        def __init__(self):
            super().__init__("oikonomia_isaac_tap")
            self.rows = []
            self.last_epoch = 0
            self.sub = self.create_subscription(RosMsg, topic, self.cb, 10)
            self.get_logger().info(f"Listening on {topic} ({msg_type}) for {max_rows} cmds...")

        def cb(self, msg):
            vals = list(msg.effort) if msg_type == "joint_state" else list(msg.data)
            if not vals:
                return
            peak_scaled = int(round(max(abs(float(v)) for v in vals) * scale))
            now_us = self.get_clock().now().nanoseconds // 1_000
            epoch = now_us if now_us > self.last_epoch else self.last_epoch + 1
            self.last_epoch = epoch
            self.rows.append((peak_scaled, epoch, 1, 1))
            if len(self.rows) >= max_rows:
                with open(out_csv, "w", newline="", encoding="utf-8") as f:
                    w = csv.writer(f)
                    w.writerow(["cmd_val", "cmd_epoch", "auth_ok", "commit_flag"])
                    w.writerows(self.rows)
                self.get_logger().info(f"[OK] Saved {len(self.rows)} rows -> {out_csv}")
                raise SystemExit(0)

    rclpy.init()
    rclpy.spin(OikonomiaTap())


def main() -> None:
    ap = argparse.ArgumentParser(description="Export ROS 2 / Isaac Sim commands to Oikonomia HIL CSV")
    ap.add_argument("--topic", default="/forward_command_controller/commands")
    ap.add_argument("--type", choices=["float64_array", "joint_state"], default="float64_array")
    ap.add_argument("--out", default="isaac_capture_1k.csv")
    ap.add_argument("--rows", type=int, default=1000)
    ap.add_argument("--scale", type=float, default=1000.0)
    ap.add_argument("--demo", action="store_true")
    args = ap.parse_args()
    if args.demo:
        write_demo_trace(args.out, args.rows, args.scale, cap_mnm=250_000)
    else:
        run_ros2_tap(args.topic, args.type, args.out, args.rows, args.scale)


if __name__ == "__main__":
    main()
