#!/usr/bin/env python3
"""Check disk space on all mounted filesystems."""
import json
import os
import shutil

WARN_PCT = int(os.environ.get("TEST_WARN_PCT", "80"))
CRIT_PCT = int(os.environ.get("TEST_CRIT_PCT", "90"))

SKIP_FS_TYPES = {"tmpfs", "devtmpfs", "overlay", "squashfs", "proc", "sysfs", "cgroup"}


def get_mounts() -> list[dict]:
    mounts = []
    try:
        with open("/proc/mounts") as f:
            for line in f:
                parts = line.split()
                if len(parts) < 3 or parts[2] in SKIP_FS_TYPES:
                    continue
                mount_point = parts[1]
                try:
                    usage = shutil.disk_usage(mount_point)
                    used_pct = round(usage.used / usage.total * 100, 1) if usage.total > 0 else 0
                    mounts.append({
                        "mount": mount_point,
                        "fs_type": parts[2],
                        "total_gb": round(usage.total / 1e9, 2),
                        "free_gb": round(usage.free / 1e9, 2),
                        "used_pct": used_pct,
                    })
                except (PermissionError, OSError):
                    pass
    except FileNotFoundError:
        import shutil as sh
        usage = sh.disk_usage("/")
        used_pct = round(usage.used / usage.total * 100, 1)
        mounts.append({"mount": "/", "total_gb": round(usage.total / 1e9, 2),
                        "free_gb": round(usage.free / 1e9, 2), "used_pct": used_pct})
    seen = set()
    return [m for m in mounts if not (m["mount"] in seen or seen.add(m["mount"]))]


mounts = get_mounts()
critical = [m for m in mounts if m["used_pct"] >= CRIT_PCT]
warnings = [m for m in mounts if WARN_PCT <= m["used_pct"] < CRIT_PCT]

status = "FAIL" if critical else ("WARN" if warnings else "PASS")
if status == "PASS":
    message = f"All {len(mounts)} filesystem(s) below {WARN_PCT}% utilization"
elif status == "WARN":
    message = f"Filesystems approaching capacity: {', '.join(m['mount'] + ' ' + str(m['used_pct']) + '%' for m in warnings)}"
else:
    message = f"Filesystems critically low: {', '.join(m['mount'] + ' ' + str(m['used_pct']) + '%' for m in critical)}"

print(json.dumps({
    "test": "Disk Space",
    "status": status,
    "message": message,
    "details": {
        "warn_threshold_pct": WARN_PCT,
        "crit_threshold_pct": CRIT_PCT,
        "filesystems": mounts,
    },
}, indent=2))
