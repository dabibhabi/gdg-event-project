import hmac
import json
import os
import re
import urllib.request

import functions_framework

MAX_LISTED_COMMITS = 10
LAZY_MESSAGE = re.compile(r"^(wip|fix|fixes|fixed|update|updates|changes|stuff|test|asdf|\.+)\W*$", re.I)


def roast(commits):
    """One light-hearted line about the push. First matching rule wins, so the same push always gets the same roast."""
    messages = [(c.get("message") or "").splitlines()[0].strip() if c.get("message") else "" for c in commits]
    for m in messages:
        if LAZY_MESSAGE.match(m) or len(m) < 8:
            return f'"{m}". Bold of you to assume future you will know what that means.'
    if any(re.search(r"\b(typo|oops|again)\b", m, re.I) for m in messages):
        return "Fixing your own fix. The bug is winning on points."
    if len(commits) >= 5:
        return f"{len(commits)} commits in one push. Saving them up like loyalty points?"
    for c in commits:
        hour = (c.get("timestamp") or "")[11:13]
        if hour.isdigit() and int(hour) < 5:
            return f"Committed at {hour}:{c['timestamp'][14:16]}. Nothing good gets written after midnight."
    if messages and messages[-1].startswith("Merge "):
        return "A merge commit. Somebody pressed the green button and called it a day."
    return "Clean commit message. Suspiciously clean. Who wrote this for you?"


def format_discord_message(body):
    """One Discord message summarizing a push. Discord caps content at 2000 chars."""
    commits = [c for c in body["commits"] if isinstance(c, dict)]
    branch = (body.get("ref") or "").removeprefix("refs/heads/")
    lines = [f"**{body.get('repo')}** `{branch}`: {len(commits)} new commit(s) pushed by {body.get('pusher')}"]
    for c in commits[:MAX_LISTED_COMMITS]:
        first_line = (c.get("message") or "").splitlines()[0][:100] if c.get("message") else ""
        lines.append(f"[`{(c.get('id') or '')[:7]}`](<{c.get('url')}>) {first_line} ({c.get('author')})")
    if len(commits) > MAX_LISTED_COMMITS:
        lines.append(f"...and {len(commits) - MAX_LISTED_COMMITS} more")
    if commits:
        lines.append(f"Roast: {roast(commits)}")
    return "\n".join(lines)[:1990]


def post_to_discord(webhook_url, content):
    """POST to a Discord channel webhook. Mentions are disabled so commit text can't ping @everyone."""
    data = json.dumps({"content": content, "allowed_mentions": {"parse": []}}).encode()
    req = urllib.request.Request(
        webhook_url,
        data=data,
        # Discord rejects requests without a descriptive User-Agent.
        headers={"Content-Type": "application/json", "User-Agent": "gdg-commit-tracker (1.0)"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        return resp.status


@functions_framework.http
def hello(request):
    """HTTP Cloud Function. Name comes from ?name=... or JSON body {"name": ...}."""
    body = request.get_json(silent=True) or {}
    name = request.args.get("name") or body.get("name") or "GDG"
    return {"message": f"Hello, {name}!"}


@functions_framework.http
def track_commit(request):
    """Receives a GitHub push summary from GitHub Actions and logs one line per commit.

    Expects header X-Tracker-Token matching env var TRACKER_TOKEN, and a JSON body:
    {"repo": "...", "ref": "...", "pusher": "...", "commits": [{"id", "message", "author", "timestamp", "url"}]}
    """
    if request.method != "POST":
        return {"error": "POST only"}, 405

    expected = os.environ.get("TRACKER_TOKEN", "")
    given = request.headers.get("X-Tracker-Token", "")
    if not expected or not hmac.compare_digest(given, expected):
        return {"error": "unauthorized"}, 401

    body = request.get_json(silent=True)
    if not isinstance(body, dict) or not isinstance(body.get("commits"), list):
        return {"error": "body must be JSON with a 'commits' list"}, 400

    for c in body["commits"]:
        if not isinstance(c, dict):
            continue
        # Cloud Logging parses JSON lines on stdout into structured jsonPayload.
        print(json.dumps({
            "severity": "INFO",
            "event": "commit",
            "repo": body.get("repo"),
            "ref": body.get("ref"),
            "pusher": body.get("pusher"),
            "sha": c.get("id"),
            "author": c.get("author"),
            "message": (c.get("message") or "")[:500],
            "timestamp": c.get("timestamp"),
            "url": c.get("url"),
        }))

    result = {"received": len(body["commits"]), "discord": False}
    webhook = os.environ.get("DISCORD_WEBHOOK_URL")
    if webhook and body["commits"]:
        try:
            post_to_discord(webhook, format_discord_message(body))
            result["discord"] = True
        except Exception as e:  # Commits are already logged; a Discord outage must not fail the push job.
            print(json.dumps({"severity": "WARNING", "event": "discord_failed", "error": str(e)}))
    return result
