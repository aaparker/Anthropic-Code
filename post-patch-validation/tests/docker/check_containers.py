#!/usr/bin/env python3
"""Verify all Docker containers are in the expected running state."""
import json
import subprocess

EXPECTED_RUNNING = [
    name.strip()
    for name in __import__("os").environ.get("TEST_EXPECTED_CONTAINERS", "").split(",")
    if name.strip()
]


def list_containers() -> list[dict]:
    try:
        result = subprocess.run(
            ["docker", "ps", "-a", "--format",
             "{{.Names}}\t{{.Status}}\t{{.Image}}\t{{.RunningFor}}"],
            capture_output=True, text=True, timeout=15
        )
        containers = []
        for line in result.stdout.strip().splitlines():
            parts = line.split("\t")
            if len(parts) >= 2:
                containers.append({
                    "name":        parts[0],
                    "status":      parts[1],
                    "image":       parts[2] if len(parts) > 2 else "",
                    "running_for": parts[3] if len(parts) > 3 else "",
                    "running":     parts[1].startswith("Up"),
                })
        return containers
    except Exception as exc:
        return [{"name": "error", "status": str(exc), "running": False}]


containers = list_containers()
stopped    = [c for c in containers if not c["running"]]

if EXPECTED_RUNNING:
    missing = [name for name in EXPECTED_RUNNING if not any(c["name"] == name and c["running"] for c in containers)]
    status  = "FAIL" if missing else ("WARN" if stopped else "PASS")
    message = (
        f"All {len(containers)} container(s) running"
        if status == "PASS"
        else (
            f"Expected containers not running: {', '.join(missing)}"
            if missing
            else f"{len(stopped)} container(s) stopped: {', '.join(c['name'] for c in stopped)}"
        )
    )
else:
    status  = "WARN" if stopped else "PASS"
    message = (
        f"All {len(containers)} container(s) are running"
        if not stopped
        else f"{len(stopped)} container(s) stopped: {', '.join(c['name'] for c in stopped)}"
    )

print(json.dumps({
    "test": "Container Status",
    "status": status,
    "message": message,
    "details": {
        "total":      len(containers),
        "running":    len([c for c in containers if c["running"]]),
        "stopped":    len(stopped),
        "containers": containers,
    },
}, indent=2))
