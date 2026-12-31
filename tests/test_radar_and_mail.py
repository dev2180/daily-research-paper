import json
import shutil
import smtplib

import pytest

from src import mailer, radar
from src.topics import apply_command, load_topics


@pytest.fixture
def topics_file(tmp_path):
    path = tmp_path / "topics.json"
    shutil.copy("topics.json", path)
    return str(path)


def names(path):
    return [t["name"] for t in load_topics(path)]


def test_add_and_remove_topic(topics_file):
    before = names(topics_file)
    apply_command("topic: game engines", topics_file)
    assert names(topics_file) == before + ["game engines"]
    assert load_topics(topics_file)[-1]["keywords"] == ["game engines", "game engine"]
    assert "Already" in apply_command("Topic: Game Engines", topics_file)
    apply_command("topic: game engines | godot, bevy", topics_file)
    assert load_topics(topics_file)[-1]["keywords"] == ["godot", "bevy"]
    apply_command("topic: remove Game Engines", topics_file)
    assert names(topics_file) == before


def test_topic_text_is_reduced_to_plain_words(topics_file):
    apply_command('topic: x" OR $(rm -rf /) | a"b, `id`', topics_file)
    added = load_topics(topics_file)[-1]
    assert not set('"$()`/') & set(added["name"] + "".join(added["keywords"]))


def test_empty_title_changes_nothing(topics_file):
    before = names(topics_file)
    apply_command("topic: ", topics_file)
    assert names(topics_file) == before


def _item(i, title="t"):
    return {"id": f"p{i}", "kind": "paper", "title": title, "text": "x", "score": 1, "note": "n", "url": "u"}


def test_radar_survives_bad_model_output(monkeypatch):
    monkeypatch.setattr(radar, "load_topics", lambda: [{"name": "A", "keywords": ["a"]}])
    monkeypatch.setattr(radar, "_candidates", lambda *a: [_item(1), _item(2)])
    monkeypatch.setattr(radar.time, "sleep", lambda s: None)
    assert [x["id"] for x in radar.build_radar(lambda p: "not json")[0]["items"]] == ["p1", "p2"]
    good = json.dumps({"picks": [{"n": 2, "why": "w"}, {"n": 2, "why": "dup"}, {"n": 99}, {"n": None}, "junk"]})
    assert [(x["id"], x["why"]) for x in radar.build_radar(lambda p: good)[0]["items"]] == [("p2", "w")]


class FakeServer:
    accept_login = True
    log = []

    def __init__(self, host, port, timeout):
        self.port = port

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def starttls(self):
        pass

    def login(self, user, password):
        self.log.append((self.port, password))
        if not self.accept_login:
            raise smtplib.SMTPServerDisconnected("Connection unexpectedly closed")

    def sendmail(self, *a):
        self.log.append("sent")


def test_mail_login(monkeypatch):
    monkeypatch.setattr(smtplib, "SMTP_SSL", FakeServer)
    monkeypatch.setattr(smtplib, "SMTP", FakeServer)
    FakeServer.log = []
    mailer._deliver("u", "ab cd", "r", "m")
    assert FakeServer.log == [(465, "abcd"), "sent"]
    monkeypatch.setattr(FakeServer, "accept_login", False)
    FakeServer.log = []
    with pytest.raises(mailer.MailLoginError, match="app password"):
        mailer._deliver("u", "abcd", "r", "m")
    assert [x[0] for x in FakeServer.log] == [465, 587]


class Reply:
    def __init__(self, status):
        self.status_code, self.ok, self.text = status, status < 400, "body"


def _send(monkeypatch, replies):
    """Run send_digest against canned Resend replies. Returns (resend calls, gmail sends)."""
    calls, gmail = [], []

    def post(url, headers, json, timeout):
        calls.append((headers["Idempotency-Key"], json))
        reply = replies[len(calls) - 1]
        if isinstance(reply, Exception):
            raise reply
        return Reply(reply)

    monkeypatch.setattr(mailer.requests, "post", post)
    monkeypatch.setattr(mailer.time, "sleep", lambda s: None)
    monkeypatch.setattr(mailer, "_deliver", lambda *a: gmail.append(a))
    for k, v in {"RESEND_API_KEY": "re_x", "GMAIL_USER": "u", "GMAIL_APP_PASSWORD": "p", "RECIPIENT_EMAIL": "r@x.y"}.items():
        monkeypatch.setenv(k, v)
    try:
        mailer.send_digest({"edition_date": "2026-12-31"})
    except RuntimeError:
        gmail.append("raised")
    return calls, gmail


def test_resend_is_used_first(monkeypatch):
    calls, gmail = _send(monkeypatch, [200])
    assert calls[0][1]["to"] == ["r@x.y"] and "digest@devayana.dev" in calls[0][1]["from"]
    assert gmail == []


def test_retries_share_one_key(monkeypatch):
    calls, gmail = _send(monkeypatch, [mailer.requests.Timeout(), 500, 200])
    assert len({c[0] for c in calls}) == 1 and len(calls) == 3 and gmail == []


def test_refusal_falls_back_to_gmail(monkeypatch):
    calls, gmail = _send(monkeypatch, [401])
    assert len(calls) == 1 and len(gmail) == 1 and gmail != ["raised"]


def test_unclear_outcome_never_sends_twice(monkeypatch):
    assert _send(monkeypatch, [500, 500, 500])[1] == ["raised"]
