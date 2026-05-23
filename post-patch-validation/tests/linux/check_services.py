#!/usr/bin/env python3
"""Check systemd service status for critical services."""
import json
import os
import subprocess

CRITICAL_SERVICES = os.environ.get(
    "TEST_SERVICES",
    "sshd,chronyd,rsyslog,NetworkManager,firewalld",
).split(",")


def check_service(name: str) -> dict:
    try:
        result = subprocess.run(
            ["systemctl", "is-active", name.strip()],
            capture_output=True, text=True, timeout=10
        )
        active = result.stdout.strip()

        prop = subprocess.run(
            ["systemctl", "show", name.strip(), "--property=ActiveState,SubState,LoadState"],
            capture_output=True, text=True, timeout=10
        )
        props = dict(line.split("=", 1) for line in prop.stdout.strip().splitlines() if "=" in line)

        return {
            "name": name.strip(),
            "active": active,
            "load_state": props.get("LoadState", "unknown"),
            "sub_state": props.get("SubState", "unknown"),
            "running": active == "active",
        }
    except Exception as exc:
        return {"name": name.strip(), "active": "error", "error": str(exc), "running": False}


services = [check_service(s) for s in CRITICAL_SERVICES if s.strip()]
failed = [s for s in services if not s["running"]]

status = "PASS" if not failed else "FAIL"
message = (
    f"All {len(services)} critical service(s) are active"
    if not failed
    else f"{len(failed)} service(s) not running: {', '.join(s['name'] for s in failed)}"
)

print(json.dumps({
    "test": "System Services",
    "status": status,
    "message": message,
    "details": {"services": services},
}, indent=2))
