#!/usr/bin/env python3
"""Check PostgreSQL systemd service status."""
import json
import subprocess


def check_pg_service() -> dict:
    candidates = ["postgresql", "postgresql-15", "postgresql-14", "postgresql-16", "postgresql-13"]
    for svc in candidates:
        try:
            result = subprocess.run(
                ["systemctl", "is-active", svc],
                capture_output=True, text=True, timeout=10
            )
            active = result.stdout.strip()
            if active != "inactive" or svc == candidates[-1]:
                return {
                    "service": svc,
                    "active":  active,
                    "running": active == "active",
                }
        except FileNotFoundError:
            # Not a systemd system — try pg_ctl or pg_isready
            break

    # Fallback: pg_isready
    try:
        result = subprocess.run(
            ["pg_isready"], capture_output=True, text=True, timeout=10
        )
        running = result.returncode == 0
        return {
            "service":  "pg_isready",
            "active":   "active" if running else "inactive",
            "running":  running,
            "output":   result.stdout.strip(),
        }
    except FileNotFoundError:
        return {"service": "unknown", "active": "error", "running": False,
                "error": "pg_isready not found; ensure PostgreSQL is in PATH"}


result = check_pg_service()
status = "PASS" if result["running"] else "FAIL"
message = (
    f"PostgreSQL service '{result['service']}' is active"
    if result["running"]
    else f"PostgreSQL service '{result['service']}' is {result.get('active', 'unknown')}"
)

print(json.dumps({
    "test": "PostgreSQL Service",
    "status": status,
    "message": message,
    "details": result,
}, indent=2))
