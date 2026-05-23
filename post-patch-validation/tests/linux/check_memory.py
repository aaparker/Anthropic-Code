#!/usr/bin/env python3
"""Check system memory and swap utilization."""
import json
import os

WARN_PCT = int(os.environ.get("TEST_WARN_PCT", "85"))
CRIT_PCT = int(os.environ.get("TEST_CRIT_PCT", "95"))


def parse_meminfo() -> dict:
    info = {}
    try:
        with open("/proc/meminfo") as f:
            for line in f:
                parts = line.split()
                if len(parts) >= 2:
                    info[parts[0].rstrip(":")] = int(parts[1])
    except FileNotFoundError:
        pass
    return info


mem = parse_meminfo()
total_kb    = mem.get("MemTotal", 0)
available_kb = mem.get("MemAvailable", mem.get("MemFree", 0))
used_kb     = total_kb - available_kb
swap_total  = mem.get("SwapTotal", 0)
swap_free   = mem.get("SwapFree", 0)
swap_used   = swap_total - swap_free

mem_pct  = round(used_kb / total_kb * 100, 1) if total_kb > 0 else 0
swap_pct = round(swap_used / swap_total * 100, 1) if swap_total > 0 else 0

issues = []
if mem_pct >= CRIT_PCT:
    issues.append(f"Memory critically high: {mem_pct}%")
elif mem_pct >= WARN_PCT:
    issues.append(f"Memory high: {mem_pct}%")

if swap_pct >= WARN_PCT:
    issues.append(f"Swap high: {swap_pct}%")

status = "FAIL" if any("critically" in i for i in issues) else ("WARN" if issues else "PASS")
message = (
    "; ".join(issues) if issues
    else f"Memory {mem_pct}% used ({round(available_kb/1024/1024, 1)} GB available)"
)

print(json.dumps({
    "test": "Memory Usage",
    "status": status,
    "message": message,
    "details": {
        "memory": {
            "total_gb":     round(total_kb / 1024 / 1024, 2),
            "used_gb":      round(used_kb / 1024 / 1024, 2),
            "available_gb": round(available_kb / 1024 / 1024, 2),
            "used_pct":     mem_pct,
        },
        "swap": {
            "total_gb": round(swap_total / 1024 / 1024, 2),
            "used_gb":  round(swap_used / 1024 / 1024, 2),
            "used_pct": swap_pct,
        },
    },
}, indent=2))
