"""System status: speak a one-liner, file the details as a vault report."""

import os
import shutil
import time


def run(args, ctx):
    disk = shutil.disk_usage("/")
    disk_pct = disk.used / disk.total * 100
    try:
        load1, load5, load15 = os.getloadavg()
    except OSError:
        load1 = load5 = load15 = 0.0
    try:
        with open("/proc/uptime") as f:
            uptime_h = float(f.read().split()[0]) / 3600
    except OSError:
        uptime_h = 0.0

    if ctx.reports:
        ctx.reports.write(
            "System Status",
            f"| metric | value |\n|---|---|\n"
            f"| disk used | {disk_pct:.1f}% ({disk.used / 2**30:.1f} / {disk.total / 2**30:.1f} GiB) |\n"
            f"| load (1/5/15m) | {load1:.2f} / {load5:.2f} / {load15:.2f} |\n"
            f"| uptime | {uptime_h:.1f} h |\n"
            f"| checked | {time.strftime('%Y-%m-%d %H:%M:%S')} |",
            source="system-status",
            links=["Home"],
        )

    return (f"Disk is {disk_pct:.0f} percent full, load is {load1:.1f}, "
            f"and we've been up {uptime_h:.0f} hours. Report filed.")
