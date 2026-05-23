import subprocess
import json
import os
import sys
import shutil
from pathlib import Path
from typing import Any


BASE_DIR = Path(__file__).parent.parent


def _find_python() -> str:
    return sys.executable


def _find_powershell() -> str:
    for candidate in ("pwsh", "powershell"):
        if shutil.which(candidate):
            return candidate
    raise RuntimeError("Neither 'pwsh' nor 'powershell' found on PATH")


def run_test(script_path: str, parameters: dict[str, Any] | None = None) -> dict:
    full_path = BASE_DIR / script_path
    if not full_path.exists():
        return {
            "status": "ERROR",
            "message": f"Test script not found: {script_path}",
            "details": {},
        }

    ext = full_path.suffix.lower()
    env = os.environ.copy()

    if parameters:
        for key, value in parameters.items():
            env[f"TEST_{key.upper()}"] = str(value)

    try:
        if ext == ".py":
            result = subprocess.run(
                [_find_python(), str(full_path)],
                capture_output=True,
                text=True,
                timeout=60,
                env=env,
            )
        elif ext == ".ps1":
            ps_exe = _find_powershell()
            args = [ps_exe, "-NonInteractive", "-NoProfile", "-File", str(full_path)]
            if parameters:
                for key, value in parameters.items():
                    args += [f"-{key}", str(value)]
            result = subprocess.run(
                args,
                capture_output=True,
                text=True,
                timeout=60,
                env=env,
            )
        else:
            return {
                "status": "ERROR",
                "message": f"Unsupported script type: {ext}",
                "details": {},
            }
    except subprocess.TimeoutExpired:
        return {
            "status": "FAIL",
            "message": f"Test timed out after 60 seconds: {script_path}",
            "details": {},
        }
    except Exception as exc:
        return {
            "status": "ERROR",
            "message": f"Failed to execute script: {exc}",
            "details": {},
        }

    stdout = result.stdout.strip()
    stderr = result.stderr.strip()

    if result.returncode != 0 and not stdout:
        return {
            "status": "FAIL",
            "message": f"Script exited with code {result.returncode}",
            "details": {"stderr": stderr},
        }

    try:
        parsed = json.loads(stdout)
        if isinstance(parsed, dict):
            return parsed
        return {"status": "PASS", "message": "Script completed", "details": {"output": parsed}}
    except json.JSONDecodeError:
        status = "PASS" if result.returncode == 0 else "FAIL"
        return {
            "status": status,
            "message": stdout or "Script completed with no output",
            "details": {"stderr": stderr} if stderr else {},
        }
