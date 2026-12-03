import json

import flask

from main import hello

app = flask.Flask(__name__)


def test_default_name():
    with app.test_request_context("/"):
        assert hello(flask.request) == {"message": "Hello, GDG!"}


def test_query_name():
    with app.test_request_context("/?name=NYC"):
        assert hello(flask.request) == {"message": "Hello, NYC!"}


def test_json_name():
    with app.test_request_context("/", method="POST", json={"name": "Ada"}):
        assert hello(flask.request) == {"message": "Hello, Ada!"}


from main import track_commit

PUSH = {
    "repo": "dabibhabi/score",
    "ref": "refs/heads/master",
    "pusher": "dabibhabi",
    "commits": [
        {"id": "abc123", "message": "fix bug", "author": "Dev", "timestamp": "2026-12-02T10:00:00Z", "url": "https://github.com/x"},
        {"id": "def456", "message": "add test", "author": "Dev", "timestamp": "2026-12-02T10:01:00Z", "url": "https://github.com/y"},
    ],
}


def _call(monkeypatch, method="POST", token="s3cret", body=PUSH):
    monkeypatch.setenv("TRACKER_TOKEN", "s3cret")
    with app.test_request_context("/", method=method, json=body, headers={"X-Tracker-Token": token}):
        return track_commit(flask.request)


def test_track_commit_logs_each_commit(monkeypatch, capsys):
    assert _call(monkeypatch) == {"received": 2, "discord": False}
    lines = [json.loads(l) for l in capsys.readouterr().out.splitlines()]
    assert [l["sha"] for l in lines] == ["abc123", "def456"]
    assert lines[0]["repo"] == "dabibhabi/score"


def test_track_commit_rejects_bad_token(monkeypatch):
    assert _call(monkeypatch, token="wrong")[1] == 401


def test_track_commit_rejects_missing_server_token(monkeypatch):
    monkeypatch.delenv("TRACKER_TOKEN", raising=False)
    with app.test_request_context("/", method="POST", json=PUSH, headers={"X-Tracker-Token": ""}):
        assert track_commit(flask.request)[1] == 401


def test_track_commit_rejects_bad_body(monkeypatch):
    assert _call(monkeypatch, body={"nope": 1})[1] == 400


def test_track_commit_post_only(monkeypatch):
    assert _call(monkeypatch, method="GET", body=None)[1] == 405


import main


def test_discord_message_format():
    msg = main.format_discord_message(PUSH)
    assert msg.startswith("**dabibhabi/score** `master`: 2 new commit(s) pushed by dabibhabi")
    assert "[`abc123`](<https://github.com/x>) fix bug (Dev)" in msg


def test_discord_message_caps_long_pushes():
    many = dict(PUSH, commits=[dict(PUSH["commits"][0], message="m" * 300)] * 25)
    msg = main.format_discord_message(many)
    assert "...and 15 more" in msg and len(msg) <= 2000


def test_track_commit_posts_to_discord(monkeypatch, capsys):
    sent = []
    monkeypatch.setenv("DISCORD_WEBHOOK_URL", "https://discord.test/hook")
    monkeypatch.setattr(main, "post_to_discord", lambda url, content: sent.append((url, content)))
    assert _call(monkeypatch) == {"received": 2, "discord": True}
    assert sent[0][0] == "https://discord.test/hook"


def test_discord_failure_does_not_fail_request(monkeypatch, capsys):
    def boom(url, content):
        raise OSError("discord down")
    monkeypatch.setenv("DISCORD_WEBHOOK_URL", "https://discord.test/hook")
    monkeypatch.setattr(main, "post_to_discord", boom)
    assert _call(monkeypatch) == {"received": 2, "discord": False}
    assert "discord_failed" in capsys.readouterr().out


def test_empty_push_skips_discord(monkeypatch):
    monkeypatch.setenv("DISCORD_WEBHOOK_URL", "https://discord.test/hook")
    monkeypatch.setattr(main, "post_to_discord", lambda *a: (_ for _ in ()).throw(AssertionError("called")))
    assert _call(monkeypatch, body=dict(PUSH, commits=[])) == {"received": 0, "discord": False}


def _c(message, timestamp="2026-12-02T14:00:00-05:00"):
    return {"id": "abc", "message": message, "author": "dabibhabi", "timestamp": timestamp, "url": "u"}


def test_roast_rules():
    assert "future you" in main.roast([_c("wip")])
    assert "future you" in main.roast([_c("fix.")])
    assert "Fixing your own fix" in main.roast([_c("fix typo in parser")])
    assert "6 commits" in main.roast([_c("add parser module")] * 6)
    assert "03:12" in main.roast([_c("add parser module", "2026-12-02T03:12:00-05:00")])
    assert "merge commit" in main.roast([_c("add parser"), _c("Merge pull request #9 from x/y")])
    assert "Suspiciously clean" in main.roast([_c("add database interface")])


def test_discord_message_ends_with_roast():
    assert main.format_discord_message(PUSH).splitlines()[-1].startswith("Roast: ")


def test_gemini_roast_used_when_model_set(monkeypatch):
    monkeypatch.setenv("GEMINI_MODEL", "m")
    monkeypatch.setattr(main, "gemini_roast", lambda commits, model: f"ai roast via {model}")
    assert main.pick_roast([_c("wip")]) == "ai roast via m"


def test_gemini_failure_falls_back_to_rules(monkeypatch, capsys):
    monkeypatch.setenv("GEMINI_MODEL", "m")
    monkeypatch.setattr(main, "gemini_roast", lambda *a: (_ for _ in ()).throw(TimeoutError("slow")))
    assert "future you" in main.pick_roast([_c("wip")])
    assert "gemini_failed" in capsys.readouterr().out


def test_no_model_uses_rules(monkeypatch):
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    monkeypatch.setattr(main, "gemini_roast", lambda *a: (_ for _ in ()).throw(AssertionError("called")))
    assert "future you" in main.pick_roast([_c("wip")])
