#!/usr/bin/env python3
"""HTTP health check on the Filebound web interface."""
import json
import os
import urllib.error
import urllib.request

FB_URL = os.environ.get("TEST_FILEBOUND_URL", "http://localhost/FileBound")
TIMEOUT = int(os.environ.get("TEST_TIMEOUT", "15"))
EXPECTED_STATUS = [200, 302, 401]  # 401/302 = redirect to login is fine


def check_url(url: str) -> dict:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "PostPatchValidator/1.0"})
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            return {
                "url":         url,
                "http_status": resp.status,
                "ok":          resp.status in EXPECTED_STATUS,
                "content_type": resp.headers.get("Content-Type", ""),
            }
    except urllib.error.HTTPError as exc:
        return {
            "url":         url,
            "http_status": exc.code,
            "ok":          exc.code in EXPECTED_STATUS,
        }
    except urllib.error.URLError as exc:
        return {"url": url, "http_status": None, "ok": False, "error": str(exc.reason)}
    except Exception as exc:
        return {"url": url, "http_status": None, "ok": False, "error": str(exc)}


result = check_url(FB_URL)
status  = "PASS" if result["ok"] else "FAIL"
message = (
    f"Filebound web app responding at {FB_URL} (HTTP {result.get('http_status')})"
    if result["ok"]
    else f"Filebound web app not reachable at {FB_URL}: "
         + (f"HTTP {result.get('http_status')}" if result.get("http_status") else result.get("error", "no response"))
)

print(json.dumps({
    "test": "Web Application Health",
    "status": status,
    "message": message,
    "details": result,
}, indent=2))
