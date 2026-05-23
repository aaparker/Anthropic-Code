#!/usr/bin/env python3
"""Check network interfaces and gateway reachability."""
import json
import os
import socket
import subprocess


def get_interfaces() -> list[dict]:
    ifaces = []
    # Try ip -j addr (modern Linux)
    try:
        result = subprocess.run(["ip", "-j", "addr"], capture_output=True, text=True, timeout=10)
        if result.returncode == 0:
            import json as _j
            for iface in _j.loads(result.stdout):
                if iface.get("link_type") == "loopback":
                    continue
                addrs = [a["local"] for a in iface.get("addr_info", []) if a.get("family") in ("inet", "inet6")]
                ifaces.append({
                    "name":      iface["ifname"],
                    "state":     iface.get("operstate", "UNKNOWN"),
                    "addresses": addrs,
                })
            return ifaces
    except FileNotFoundError:
        pass
    except Exception:
        pass

    # Fallback: /proc/net/if_inet6 + /proc/net/fib_trie, or just read /proc/net/dev
    try:
        with open("/proc/net/dev") as f:
            for line in f:
                parts = line.strip().split()
                if ":" not in parts[0]:
                    continue
                name = parts[0].rstrip(":")
                if name == "lo":
                    continue
                rx_bytes = int(parts[1]) if len(parts) > 1 else 0
                ifaces.append({
                    "name":      name,
                    "state":     "UP" if rx_bytes > 0 else "UNKNOWN",
                    "addresses": [],
                })
    except Exception:
        ifaces.append({"name": "unknown", "state": "query_failed", "addresses": []})
    return ifaces


def get_default_gateway() -> str | None:
    # Try ip route first
    try:
        result = subprocess.run(["ip", "route", "show", "default"], capture_output=True, text=True, timeout=10)
        if result.returncode == 0:
            for line in result.stdout.splitlines():
                parts = line.split()
                if "via" in parts:
                    return parts[parts.index("via") + 1]
    except FileNotFoundError:
        pass
    except Exception:
        pass

    # Fallback: parse /proc/net/route
    try:
        with open("/proc/net/route") as f:
            next(f)  # skip header
            for line in f:
                parts = line.strip().split()
                if parts[1] == "00000000":  # destination 0.0.0.0
                    gw_hex = parts[2]
                    # little-endian hex to IP
                    gw_bytes = bytes.fromhex(gw_hex)
                    return ".".join(str(b) for b in reversed(gw_bytes))
    except Exception:
        pass
    return None


def ping(host: str) -> bool:
    try:
        result = subprocess.run(
            ["ping", "-c", "2", "-W", "2", host],
            capture_output=True, timeout=10
        )
        return result.returncode == 0
    except Exception:
        return False


def dns_check(hostname: str = "google.com") -> bool:
    try:
        socket.getaddrinfo(hostname, None)
        return True
    except Exception:
        return False


ifaces   = get_interfaces()
gateway  = get_default_gateway()
up_ifaces = [i for i in ifaces if i["state"] == "UP"]

gw_reachable  = ping(gateway) if gateway else None
dns_reachable = dns_check()

issues = []
if not up_ifaces:
    issues.append("No network interfaces are UP")
if gateway and not gw_reachable:
    issues.append(f"Default gateway {gateway} unreachable")
if not dns_reachable:
    issues.append("DNS resolution failed")

status = "FAIL" if issues else "PASS"
message = (
    "; ".join(issues) if issues
    else f"{len(up_ifaces)} interface(s) UP; gateway {gateway} reachable; DNS OK"
)

print(json.dumps({
    "test": "Network Connectivity",
    "status": status,
    "message": message,
    "details": {
        "interfaces":       ifaces,
        "default_gateway":  gateway,
        "gateway_reachable": gw_reachable,
        "dns_ok":           dns_reachable,
    },
}, indent=2))
