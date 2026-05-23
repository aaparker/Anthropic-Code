#!/usr/bin/env python3
"""Verify Filebound document storage path is accessible and writable."""
import json
import os
import tempfile
import time

STORAGE_PATH = os.environ.get("TEST_FILEBOUND_STORAGE", r"C:\FileBound\Documents")
CHECK_WRITABLE = os.environ.get("TEST_CHECK_WRITABLE", "true").lower() == "true"


def check_path(path: str, check_write: bool) -> dict:
    if not os.path.exists(path):
        return {"exists": False, "readable": False, "writable": False,
                "error": f"Path does not exist: {path}"}

    readable = os.access(path, os.R_OK)
    writable = False
    write_error = None

    if check_write and readable:
        try:
            tmp = tempfile.NamedTemporaryFile(dir=path, prefix=".ppv_test_", delete=False)
            tmp.write(b"post-patch-validation-write-test")
            tmp.close()
            os.unlink(tmp.name)
            writable = True
        except Exception as exc:
            write_error = str(exc)

    try:
        stat = os.stat(path)
        entry_count = len(os.listdir(path)) if readable else None
    except Exception:
        stat = None
        entry_count = None

    return {
        "exists":      True,
        "readable":    readable,
        "writable":    writable,
        "write_error": write_error,
        "entry_count": entry_count,
    }


result  = check_path(STORAGE_PATH, CHECK_WRITABLE)
issues  = []
if not result["exists"]:
    issues.append(f"Storage path does not exist: {STORAGE_PATH}")
elif not result["readable"]:
    issues.append(f"Storage path not readable: {STORAGE_PATH}")
elif CHECK_WRITABLE and not result["writable"]:
    issues.append(f"Storage path not writable: {result.get('write_error', 'permission denied')}")

status  = "FAIL" if issues else "PASS"
message = (
    f"Filebound storage at '{STORAGE_PATH}' is accessible"
    + (f" ({result.get('entry_count', '?')} items)" if result.get("entry_count") is not None else "")
    if not issues
    else "; ".join(issues)
)

print(json.dumps({
    "test": "File Storage Access",
    "status": status,
    "message": message,
    "details": {"path": STORAGE_PATH, **result},
}, indent=2))
