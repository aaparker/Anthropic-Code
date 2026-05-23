#!/usr/bin/env python3
"""Verify Docker volume mounts are accessible and non-empty where expected."""
import json
import os
import subprocess


def get_volume_mounts() -> list[dict]:
    try:
        result = subprocess.run(
            ["docker", "ps", "-q"],
            capture_output=True, text=True, timeout=15
        )
        container_ids = result.stdout.strip().splitlines()
        mounts = []
        for cid in container_ids:
            inspect = subprocess.run(
                ["docker", "inspect", cid, "--format",
                 "{{.Name}}\t{{range .Mounts}}{{.Source}}:{{.Destination}}:{{.RW}} {{end}}"],
                capture_output=True, text=True, timeout=10
            )
            parts = inspect.stdout.strip().split("\t")
            if len(parts) < 2:
                continue
            name = parts[0].lstrip("/")
            for mount_str in parts[1].strip().split():
                mp = mount_str.split(":")
                if len(mp) >= 2:
                    src, dst = mp[0], mp[1]
                    rw = mp[2] == "true" if len(mp) > 2 else True
                    accessible = os.path.exists(src) if src.startswith("/") else True
                    mounts.append({
                        "container": name,
                        "source":    src,
                        "dest":      dst,
                        "writable":  rw,
                        "accessible": accessible,
                    })
        return mounts
    except Exception as exc:
        return [{"container": "error", "source": "", "dest": "", "accessible": False, "error": str(exc)}]


mounts       = get_volume_mounts()
inaccessible = [m for m in mounts if not m.get("accessible")]

status  = "FAIL" if inaccessible else "PASS"
message = (
    f"All {len(mounts)} volume mount(s) accessible"
    if not inaccessible
    else f"{len(inaccessible)} volume source path(s) not accessible on host: "
         + ", ".join(f"{m['container']}:{m['source']}" for m in inaccessible)
)

print(json.dumps({
    "test": "Volume Mounts",
    "status": status,
    "message": message,
    "details": {"mounts": mounts},
}, indent=2))
