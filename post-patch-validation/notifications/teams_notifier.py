import json
import urllib.request
import urllib.error
from datetime import datetime, timezone


STATUS_COLORS = {
    "PASS": "Good",
    "FAIL": "Attention",
    "WARN": "Warning",
    "ERROR": "Attention",
}

STATUS_ICONS = {
    "PASS": "✅",
    "FAIL": "❌",
    "WARN": "⚠️",
    "ERROR": "🔴",
}


def _overall_status(results: list[dict]) -> str:
    statuses = [r.get("status", "ERROR") for r in results]
    if any(s in ("FAIL", "ERROR") for s in statuses):
        return "FAIL"
    if any(s == "WARN" for s in statuses):
        return "WARN"
    return "PASS"


def _build_adaptive_card(
    patch_type: str,
    target: str,
    results: list[dict],
    summary: str,
    timestamp: str,
) -> dict:
    overall = _overall_status(results)
    overall_color = STATUS_COLORS.get(overall, "Attention")
    overall_icon = STATUS_ICONS.get(overall, "🔴")

    pass_count = sum(1 for r in results if r.get("status") == "PASS")
    fail_count = sum(1 for r in results if r.get("status") in ("FAIL", "ERROR"))
    warn_count = sum(1 for r in results if r.get("status") == "WARN")

    # Group results by application
    by_app: dict[str, list] = {}
    for r in results:
        app = r.get("application", "Unknown")
        by_app.setdefault(app, []).append(r)

    # Build per-application fact sets
    app_blocks = []
    for app_name, app_results in by_app.items():
        app_status = _overall_status(app_results)
        app_icon = STATUS_ICONS.get(app_status, "🔴")
        facts = []
        for r in app_results:
            icon = STATUS_ICONS.get(r.get("status", "ERROR"), "🔴")
            test_name = r.get("test", r.get("name", "Unknown Test"))
            message = r.get("message", "")
            facts.append({
                "title": f"{icon} {test_name}",
                "value": message,
            })
        app_blocks.append({
            "type": "Container",
            "style": "emphasis",
            "items": [
                {
                    "type": "TextBlock",
                    "text": f"{app_icon} **{app_name}**",
                    "weight": "Bolder",
                    "size": "Medium",
                },
                {
                    "type": "FactSet",
                    "facts": facts,
                },
            ],
        })

    card = {
        "type": "AdaptiveCard",
        "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
        "version": "1.4",
        "body": [
            {
                "type": "Container",
                "style": overall_color,
                "bleed": True,
                "items": [
                    {
                        "type": "TextBlock",
                        "text": f"{overall_icon} Post-Patch Validation — {patch_type}",
                        "weight": "Bolder",
                        "size": "Large",
                        "color": "Light",
                    },
                    {
                        "type": "TextBlock",
                        "text": f"Target: **{target}**  |  {timestamp}",
                        "color": "Light",
                        "spacing": "None",
                    },
                ],
            },
            {
                "type": "ColumnSet",
                "columns": [
                    {
                        "type": "Column",
                        "width": "stretch",
                        "items": [
                            {"type": "TextBlock", "text": "✅ Passed", "weight": "Bolder"},
                            {"type": "TextBlock", "text": str(pass_count), "size": "ExtraLarge", "color": "Good"},
                        ],
                    },
                    {
                        "type": "Column",
                        "width": "stretch",
                        "items": [
                            {"type": "TextBlock", "text": "❌ Failed", "weight": "Bolder"},
                            {"type": "TextBlock", "text": str(fail_count), "size": "ExtraLarge",
                             "color": "Attention" if fail_count > 0 else "Default"},
                        ],
                    },
                    {
                        "type": "Column",
                        "width": "stretch",
                        "items": [
                            {"type": "TextBlock", "text": "⚠️ Warnings", "weight": "Bolder"},
                            {"type": "TextBlock", "text": str(warn_count), "size": "ExtraLarge",
                             "color": "Warning" if warn_count > 0 else "Default"},
                        ],
                    },
                ],
            },
            {
                "type": "TextBlock",
                "text": "**Summary**",
                "weight": "Bolder",
                "separator": True,
            },
            {
                "type": "TextBlock",
                "text": summary,
                "wrap": True,
            },
            {
                "type": "TextBlock",
                "text": "**Test Results by Application**",
                "weight": "Bolder",
                "separator": True,
            },
            *app_blocks,
        ],
    }
    return card


def post_results(
    webhook_url: str,
    patch_type: str,
    target: str,
    results: list[dict],
    summary: str,
) -> None:
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    card = _build_adaptive_card(patch_type, target, results, summary, timestamp)

    payload = {
        "type": "message",
        "attachments": [
            {
                "contentType": "application/vnd.microsoft.card.adaptive",
                "contentUrl": None,
                "content": card,
            }
        ],
    }

    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        webhook_url,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            print(f"Teams notification posted (HTTP {resp.status})")
    except urllib.error.HTTPError as exc:
        print(f"Teams webhook error: HTTP {exc.code} — {exc.read().decode()}")
    except Exception as exc:
        print(f"Teams webhook error: {exc}")
