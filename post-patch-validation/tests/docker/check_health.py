#!/usr/bin/env python3
"""Check Docker health status for containers that have health checks configured."""
import json
import subprocess


def get_health_statuses() -> list[dict]:
    try:
        result = subprocess.run(
            ["docker", "ps", "--format", "{{.Names}}\t{{.Status}}"],
            capture_output=True, text=True, timeout=15
        )
        statuses = []
        for line in result.stdout.strip().splitlines():
            parts = line.split("\t")
            if len(parts) < 2:
                continue
            name   = parts[0]
            status = parts[1]
            if "(healthy)" in status:
                health = "healthy"
            elif "(unhealthy)" in status:
                health = "unhealthy"
            elif "(starting)" in status:
                health = "starting"
            else:
                health = None  # no health check configured

            if health is not None:
                statuses.append({"name": name, "health": health, "full_status": status})
        return statuses
    except Exception as exc:
        return [{"name": "error", "health": "error", "error": str(exc)}]


statuses   = get_health_statuses()
unhealthy  = [c for c in statuses if c["health"] == "unhealthy"]
starting   = [c for c in statuses if c["health"] == "starting"]

if not statuses:
    status  = "PASS"
    message = "No containers have health checks configured"
else:
    status  = "FAIL" if unhealthy else ("WARN" if starting else "PASS")
    message = (
        f"All {len(statuses)} health-checked container(s) are healthy"
        if status == "PASS"
        else (
            f"{len(unhealthy)} container(s) unhealthy: {', '.join(c['name'] for c in unhealthy)}"
            if unhealthy
            else f"{len(starting)} container(s) still starting: {', '.join(c['name'] for c in starting)}"
        )
    )

print(json.dumps({
    "test": "Container Health Checks",
    "status": status,
    "message": message,
    "details": {"containers_with_health_checks": statuses},
}, indent=2))
