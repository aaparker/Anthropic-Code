#!/usr/bin/env python3
"""
Post-Patch Validation Orchestrator

Uses the Claude API as an intelligent orchestration layer to select, execute,
and interpret validation tests after patching operations. Results are posted
to a Microsoft Teams channel via Incoming Webhook.

Usage:
    python orchestrator.py --patch-type SQL [--target hostname] [--dry-run]
"""
import argparse
import json
import os
import sys
from pathlib import Path

import anthropic

BASE_DIR = Path(__file__).parent

sys.path.insert(0, str(BASE_DIR))
from utils.test_runner import run_test
from notifications import teams_notifier


def load_config() -> dict:
    config_path = BASE_DIR / "config" / "patch_config.json"
    with open(config_path) as f:
        return json.load(f)


# ---------------------------------------------------------------------------
# Tool handlers
# ---------------------------------------------------------------------------

def handle_get_test_catalog(patching_type: str, config: dict) -> dict:
    pt = config["patching_types"].get(patching_type)
    if not pt:
        return {"error": f"Unknown patching type: {patching_type}"}
    return {
        "patching_type": patching_type,
        "description": pt["description"],
        "applications": pt["applications"],
    }


def handle_execute_test(
    test_name: str,
    application: str,
    parameters: dict | None,
    config: dict,
    patching_type: str,
    collected_results: list,
    dry_run: bool,
) -> dict:
    pt = config["patching_types"].get(patching_type, {})
    script_path = None
    for app in pt.get("applications", []):
        if app["name"].lower() == application.lower():
            for test in app.get("tests", []):
                if test["name"].lower() == test_name.lower():
                    script_path = test["script"]
                    break

    if script_path is None:
        result = {
            "test": test_name,
            "application": application,
            "status": "ERROR",
            "message": f"Test '{test_name}' for application '{application}' not found in config",
            "details": {},
        }
        collected_results.append(result)
        return result

    print(f"  [{application}] Running: {test_name} ...", flush=True)

    if dry_run:
        result = {
            "test": test_name,
            "application": application,
            "status": "PASS",
            "message": "[DRY RUN] Test skipped",
            "details": {},
        }
    else:
        raw = run_test(script_path, parameters)
        result = {
            "test": test_name,
            "application": application,
            **raw,
        }

    status_sym = {"PASS": "✅", "FAIL": "❌", "WARN": "⚠️", "ERROR": "🔴"}.get(
        result.get("status", "ERROR"), "🔴"
    )
    print(f"    {status_sym} {result.get('status')}: {result.get('message', '')}", flush=True)

    collected_results.append(result)
    return result


# ---------------------------------------------------------------------------
# Agentic loop
# ---------------------------------------------------------------------------

SYSTEM_PROMPT = """You are a post-patch validation orchestrator for an IT operations team.

Your responsibilities:
1. Use get_test_catalog to retrieve all available tests for the given patching type
2. Execute ALL tests using execute_test — do not skip any unless they are clearly not applicable
3. For critical applications, run their tests first
4. After all tests complete, provide a concise validation summary including:
   - Overall result (PASS / FAIL / WARN)
   - Any failed or warning tests with likely root causes
   - Specific recommended actions for any failures
   - Confirmation that all expected tests were run

Important rules:
- Always continue testing even if one test fails — document everything
- Keep your intermediate reasoning brief; save detail for the final summary
- The final summary will be posted to a Teams channel, so write it for an operations audience"""


def run_validation(patch_type: str, target: str, dry_run: bool, webhook_url: str | None) -> int:
    config = load_config()

    if patch_type not in config["patching_types"]:
        valid = ", ".join(config["patching_types"].keys())
        print(f"ERROR: Unknown patch type '{patch_type}'. Valid types: {valid}")
        return 1

    print(f"\n{'='*60}")
    print(f"Post-Patch Validation: {patch_type}")
    print(f"Target: {target}")
    if dry_run:
        print("Mode: DRY RUN (scripts will not execute)")
    print(f"{'='*60}\n")

    client = anthropic.Anthropic()
    collected_results: list[dict] = []

    tools = [
        {
            "name": "get_test_catalog",
            "description": (
                "Retrieve the catalog of available validation tests for a given patching type. "
                "Call this first to see what tests are available before executing any."
            ),
            "input_schema": {
                "type": "object",
                "properties": {
                    "patching_type": {
                        "type": "string",
                        "description": "The patching type (e.g. SQL, Windows, Linux, Postgres, Docker, Filebound)",
                    }
                },
                "required": ["patching_type"],
            },
        },
        {
            "name": "execute_test",
            "description": (
                "Execute a single validation test for a specific application. "
                "Returns the test result including status (PASS/FAIL/WARN/ERROR), message, and details."
            ),
            "input_schema": {
                "type": "object",
                "properties": {
                    "test_name": {
                        "type": "string",
                        "description": "Exact name of the test as listed in the test catalog",
                    },
                    "application": {
                        "type": "string",
                        "description": "Application name as listed in the test catalog",
                    },
                    "parameters": {
                        "type": "object",
                        "description": "Optional parameters passed to the test script (e.g. server name, port)",
                    },
                },
                "required": ["test_name", "application"],
            },
        },
    ]

    messages = [
        {
            "role": "user",
            "content": [
                {
                    "type": "text",
                    "text": (
                        f"Post-patch validation requested.\n"
                        f"Patching Type: {patch_type}\n"
                        f"Target System: {target}\n\n"
                        "Please validate all applications affected by this patching type. "
                        "Start by getting the test catalog, then execute every test. "
                        "After all tests complete, provide a final validation summary."
                    ),
                    "cache_control": {"type": "ephemeral"},
                }
            ],
        }
    ]

    summary_text = ""
    max_iterations = 50

    for iteration in range(max_iterations):
        response = client.messages.create(
            model="claude-sonnet-4-6",
            max_tokens=4096,
            system=[
                {
                    "type": "text",
                    "text": SYSTEM_PROMPT,
                    "cache_control": {"type": "ephemeral"},
                }
            ],
            tools=tools,
            messages=messages,
        )

        messages.append({"role": "assistant", "content": response.content})

        if response.stop_reason == "end_turn":
            for block in response.content:
                if hasattr(block, "text"):
                    summary_text = block.text
            break

        if response.stop_reason == "tool_use":
            tool_results = []
            for block in response.content:
                if block.type != "tool_use":
                    continue

                if block.name == "get_test_catalog":
                    result = handle_get_test_catalog(block.input["patching_type"], config)
                elif block.name == "execute_test":
                    result = handle_execute_test(
                        test_name=block.input["test_name"],
                        application=block.input["application"],
                        parameters=block.input.get("parameters"),
                        config=config,
                        patching_type=patch_type,
                        collected_results=collected_results,
                        dry_run=dry_run,
                    )
                else:
                    result = {"error": f"Unknown tool: {block.name}"}

                tool_results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": json.dumps(result),
                    }
                )

            messages.append({"role": "user", "content": tool_results})

    print(f"\n{'='*60}")
    print("VALIDATION SUMMARY")
    print(f"{'='*60}")
    print(summary_text)

    if webhook_url and not dry_run:
        print("\nPosting results to Teams...")
        teams_notifier.post_results(
            webhook_url=webhook_url,
            patch_type=patch_type,
            target=target,
            results=collected_results,
            summary=summary_text,
        )
    elif not webhook_url:
        print("\nNote: TEAMS_WEBHOOK_URL not set — skipping Teams notification")

    fail_count = sum(1 for r in collected_results if r.get("status") in ("FAIL", "ERROR"))
    return 1 if fail_count > 0 else 0


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Post-patch validation orchestrator with LLM-driven test selection"
    )
    parser.add_argument(
        "--patch-type",
        required=True,
        choices=["SQL", "Windows", "Linux", "Postgres", "Docker", "Filebound"],
        help="Type of patching being validated",
    )
    parser.add_argument(
        "--target",
        default="localhost",
        help="Target hostname or IP (default: localhost)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Simulate test execution without running scripts",
    )
    parser.add_argument(
        "--webhook-url",
        default=None,
        help="Override Teams webhook URL (falls back to TEAMS_WEBHOOK_URL env var)",
    )
    args = parser.parse_args()

    webhook_url = args.webhook_url or os.environ.get("TEAMS_WEBHOOK_URL")
    sys.exit(run_validation(args.patch_type, args.target, args.dry_run, webhook_url))


if __name__ == "__main__":
    main()
