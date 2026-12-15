"""Catppuccin Mocha footer for Codex's MCP status line provider."""

from functools import lru_cache
import json
from pathlib import Path
import subprocess
import sys
import time


URI = "ui://catppuccin-statusline/footer"
STATE_KEY = "com.openai/codex-statusline-state"
TOOL = {
    "name": "statusline",
    "title": "Catppuccin status line",
    "description": "Render Git, context usage, session cost, and model in the terminal footer.",
    "inputSchema": {"type": "object", "properties": {}},
    "_meta": {
        "openai/ui": {"entrypoints": [{"type": "statusline", "resourceUri": URI}]}
    },
}
BASE = "#1e1e2e"
SURFACE = "#313244"
TEXT = "#cdd6f4"
DIM = "#a6adc8"
OVERLAY = "#6c7086"
BLUE = "#89b4fa"
GREEN = "#a6e3a1"
YELLOW = "#f9e2af"
RED = "#f38ba8"


def plain(value, limit=64):
    return "".join(char for char in value if char.isprintable())[:limit]


@lru_cache(maxsize=32)
def git_state(cwd, _cache_window):
    def git(*args):
        return subprocess.check_output(
            ["git", "--no-optional-locks", "-C", cwd, *args],
            stderr=subprocess.DEVNULL,
            timeout=0.8,
        )

    try:
        root = git("rev-parse", "--show-toplevel").decode(errors="replace").rstrip("\n")
        branch = git("branch", "--show-current").decode(errors="replace").rstrip("\n")
        if not branch:
            branch = git("rev-parse", "--short", "HEAD").decode().strip()
    except (OSError, subprocess.SubprocessError):
        return Path(cwd).name, "", 0, 0

    try:
        staged = git("diff", "--cached", "--name-only", "-z").count(b"\0")
        modified = git("diff", "--name-only", "-z").count(b"\0")
    except (OSError, subprocess.SubprocessError):
        staged = modified = 0
    return Path(root).name, branch, staged, modified


def text(value, color, *, bold=False, whitespace=False):
    props = {"color": color}
    if bold:
        props["weight"] = "bold"
    if whitespace:
        props["preserveWhitespace"] = True
    return {"type": "text", "props": props, "children": [value]}


def row(*children, **props):
    return {"type": "row", "props": {"gap": 0, **props}, "children": list(children)}


def render(state):
    thread = state.get("thread", {})
    cwd = thread.get("workspace", {}).get("cwd")
    project, branch, staged, modified = (
        git_state(cwd, int(time.monotonic() // 5)) if cwd else ("", "", 0, 0)
    )
    left = []
    if branch:
        counts = []
        if staged:
            counts.append(text(f" +{staged}", GREEN, whitespace=True))
        if modified:
            counts.append(text(f" ~{modified}", YELLOW, whitespace=True))
        left.extend((
            row(text(f"  {plain(branch, 42)}", TEXT, whitespace=True), *counts,
                text(" ", TEXT, whitespace=True), background=SURFACE),
            text("", SURFACE),
        ))
    if project:
        left.append(text(f" {plain(project, 28)} ", TEXT, whitespace=True))

    usage = thread.get("usage", {})
    context = usage.get("context", {})
    percent = context.get("used_percentage")
    if percent is None and context.get("used_tokens") == 0:
        percent = 0
    if percent is None:
        right = [text(" ──────────", OVERLAY, whitespace=True),
                 text(" Ctx —%", DIM, whitespace=True)]
    else:
        percent = max(0, min(100, int(percent)))
        fill = percent // 10
        color = RED if percent >= 80 else YELLOW if percent >= 50 else GREEN
        right = [
            text(f" {'━' * fill}", color, whitespace=True),
            text("─" * (10 - fill), OVERLAY),
            text(f" Ctx {percent}%", color, whitespace=True),
        ]

    cost = usage.get("cost") or {}
    dollars = cost.get("total_cost_usd")
    credits = cost.get("total_credits")
    if dollars is not None:
        cost_label = f"≈${dollars:.2f}"
    elif credits is not None:
        cost_label = f"{credits:.2f} credits"
    else:
        cost_label = "Cost —"
    right.append(text(f" · {cost_label}", DIM, whitespace=True))

    model = thread.get("model") or {}
    label = plain(model.get("display_name") or "Codex", 40)
    rationale = model.get("reasoning_level")
    if rationale:
        label += f" · {plain(rationale, 16)}"
    return row(
        row(*left),
        {"type": "spacer"},
        row(
            text("", SURFACE),
            row(*right, text(" ", TEXT, whitespace=True), background=SURFACE),
            row(text("", BLUE), background=SURFACE),
            row(text(f" {label} ", BASE, bold=True, whitespace=True), background=BLUE),
        ),
        wrap="wrap",
    )


def respond(method, params):
    resource = {"name": "footer", "uri": URI, "mimeType": "application/json"}
    if method == "initialize":
        return {
            "protocolVersion": "2025-06-18",
            "capabilities": {"tools": {}, "resources": {}},
            "serverInfo": {"name": "catppuccin-statusline", "version": "1.0"},
        }
    if method == "ping":
        return {}
    if method == "tools/list":
        return {"tools": [TOOL]}
    if method == "tools/call" and params.get("name") == TOOL["name"]:
        return {"content": [{"type": "text", "text": f"The footer resource is {URI}."}]}
    if method == "resources/list":
        return {"resources": [resource]}
    if method == "resources/templates/list":
        return {"resourceTemplates": []}
    if method == "resources/read" and params.get("uri") == URI:
        tree = render(params.get("_meta", {}).get(STATE_KEY, {}))
        return {"contents": [{
            "uri": URI, "mimeType": "application/json",
            "text": json.dumps(tree, ensure_ascii=False),
        }]}
    if method in {"tools/call", "resources/read"}:
        raise ValueError("Unknown tool or resource")
    raise KeyError(method)


def main():
    for line in sys.stdin.buffer:
        reply = {"jsonrpc": "2.0", "id": None}
        try:
            request = json.loads(line)
            if not isinstance(request, dict) or not isinstance(request.get("method"), str):
                reply["error"] = {"code": -32600, "message": "Invalid request"}
            elif "id" not in request:
                continue
            else:
                reply["id"] = request["id"]
                reply["result"] = respond(request["method"], request.get("params", {}))
        except json.JSONDecodeError:
            reply["error"] = {"code": -32700, "message": "Parse error"}
        except KeyError:
            reply["error"] = {"code": -32601, "message": "Method not found"}
        except (TypeError, ValueError, AttributeError):
            reply["error"] = {"code": -32602, "message": "Invalid parameters"}
        print(json.dumps(reply), flush=True)


if __name__ == "__main__":
    main()
