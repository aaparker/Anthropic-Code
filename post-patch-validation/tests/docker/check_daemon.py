#!/usr/bin/env python3
"""Verify Docker daemon is running and responsive."""
import json
import subprocess


def check_docker_daemon() -> dict:
    try:
        result = subprocess.run(
            ["docker", "info", "--format", "{{json .}}"],
            capture_output=True, text=True, timeout=15
        )
        if result.returncode != 0:
            return {"running": False, "error": result.stderr.strip()}

        import json as _j
        info = _j.loads(result.stdout)
        return {
            "running":          True,
            "server_version":   info.get("ServerVersion"),
            "containers_total": info.get("Containers", 0),
            "containers_running": info.get("ContainersRunning", 0),
            "containers_stopped": info.get("ContainersStopped", 0),
            "images":           info.get("Images", 0),
            "os":               info.get("OperatingSystem"),
            "kernel":           info.get("KernelVersion"),
        }
    except FileNotFoundError:
        return {"running": False, "error": "docker CLI not found on PATH"}
    except Exception as exc:
        return {"running": False, "error": str(exc)}


info = check_docker_daemon()
status  = "PASS" if info.get("running") else "FAIL"
message = (
    f"Docker {info.get('server_version', '')} running — "
    f"{info.get('containers_running', 0)} container(s) active"
    if info.get("running")
    else f"Docker daemon not responsive: {info.get('error', 'unknown error')}"
)

print(json.dumps({
    "test": "Docker Daemon",
    "status": status,
    "message": message,
    "details": info,
}, indent=2))
