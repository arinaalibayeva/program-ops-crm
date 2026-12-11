"""Keeping a program's events in Google Calendar, against a pretend Google."""

import base64
import json
import urllib.parse

import pytest

from app import models as m
from app.config import settings
from app.services import google_calendar as google
from tests.conftest import PASSWORD


def id_token(email: str) -> str:
    payload = base64.urlsafe_b64encode(json.dumps({"email": email}).encode()).decode().rstrip("=")
    return f"header.{payload}.signature"


class FakeGoogle:
    """Just enough of Google's token and Calendar APIs, keeping what was sent."""

    def __init__(self):
        self.calendars: dict[str, dict] = {}
        self.events: dict[str, dict[str, dict]] = {}
        self.calls: list[tuple[str, str]] = []
        self.refreshes = 0
        self.revoked: list[str] = []
        self.fail_with: google.GoogleError | None = None
        self.email = "coordinator@gmail.com"

    def __call__(self, method, url, *, token=None, body=None, form=None):
        path = url.split("googleapis.com")[-1]
        self.calls.append((method, path))
        if url == google.TOKEN_URL:
            if form["grant_type"] == "authorization_code":
                assert form["redirect_uri"] == "https://site.example/api/google/callback"
                return {"access_token": "access-1", "refresh_token": "refresh-1", "expires_in": 3600,
                        "id_token": id_token(self.email)}
            self.refreshes += 1
            if self.fail_with:
                raise self.fail_with
            assert form["refresh_token"] == "refresh-1"
            return {"access_token": f"access-{self.refreshes + 1}", "expires_in": 3600}
        if url == google.REVOKE_URL:
            self.revoked.append(form["token"])
            return None
        if self.fail_with:
            raise self.fail_with
        assert token and token.startswith("access-")
        parts = urllib.parse.unquote(path.removeprefix("/calendar/v3/")).split("/")
        if parts == ["calendars"] and method == "POST":
            calendar_id = f"cal{len(self.calendars) + 1}@group.calendar.google.com"
            self.calendars[calendar_id] = body
            self.events[calendar_id] = {}
            return {"id": calendar_id, **body}
        calendar_id = parts[1]
        if calendar_id not in self.calendars:
            raise google.GoogleError("Not Found", 404)
        if len(parts) == 2:
            return self.calendars[calendar_id]
        events = self.events[calendar_id]
        if method == "POST":
            events[body["id"]] = body
            return body
        event_id = parts[3]
        if event_id not in events:
            raise google.GoogleError("Not Found", 404)
        if method == "PUT":
            events[event_id] = body
            return body
        if method == "DELETE":
            del events[event_id]
            return None
        raise AssertionError(f"unexpected {method} {path}")

    def titles(self) -> set[str]:
        (events,) = self.events.values()
        return {e["summary"] for e in events.values()}


@pytest.fixture
def fake(monkeypatch):
    monkeypatch.setattr(settings, "google_client_id", "client-id")
    monkeypatch.setattr(settings, "google_client_secret", "client-secret")
    monkeypatch.setattr(settings, "site_url", "https://site.example")
    fake = FakeGoogle()
    monkeypatch.setattr(google, "_request", fake)
    return fake


def connect(client, fake) -> None:
    url = client.post("/api/google/connect").json()["url"]
    query = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
    assert query["scope"] == [google.SCOPES]
    assert query["access_type"] == ["offline"]
    reply = client.get(f"/api/google/callback?code=the-code&state={query['state'][0]}", follow_redirects=False)
    assert reply.status_code == 303
    assert reply.headers["location"] == "https://site.example/admin/events?google=connected"


def add_event(client, title="Kickoff", **values) -> str:
    data = client.post("/api/events", json={"title": title, "category": "workshop", "date": "2026-10-21",
                                            "startTime": "17:00", "endTime": "19:00", **values}).json()
    return next(e["id"] for e in data["events"] if e["title"] == title)


def test_without_keys_only_the_link_is_offered(client):
    assert client.get("/api/google").json() == {"configured": False, "connected": False, "needsReconnect": False}
    assert client.post("/api/google/connect").status_code == 400


def test_connecting_makes_a_calendar_with_every_event(client, fake, session_factory):
    connect(client, fake)
    (calendar,) = fake.calendars.values()
    with session_factory() as s:
        program = s.query(m.Program).filter(m.Program.organization_id == m.DEMO_ORG_ID).one()
        count = len(google.program_events(s, program))
        link = s.get(m.GoogleCalendar, program.id)
        # Tokens are kept encrypted.
        assert "refresh-1" not in link.refresh_token and "access-1" not in (link.access_token or "")
    assert calendar["summary"] == program.name
    assert len(fake.events[next(iter(fake.events))]) == count > 0

    status = client.get("/api/google").json()
    assert status["connected"] and status["email"] == "coordinator@gmail.com"
    assert status["connectedBy"] == "Test Admin" and status["syncedAt"] and "problem" not in status


def test_changes_go_to_google_straight_away_and_only_whats_changed(client, fake):
    connect(client, fake)
    fake.calls.clear()

    event_id = add_event(client)
    assert "Kickoff" in fake.titles()
    body = fake.events[next(iter(fake.events))][google.google_id(event_id)]
    assert body["start"] == {"dateTime": "2026-10-21T17:00:00+00:00", "timeZone": "UTC"}
    assert body["source"]["url"] == f"https://site.example/admin/events/{event_id}"
    # Only the new event went; the others hadn't changed.
    assert [c for c in fake.calls if c[0] in ("PUT", "POST")] == [
        ("PUT", f"/calendar/v3/calendars/{urllib.parse.quote(next(iter(fake.calendars)), safe='')}/events/{google.google_id(event_id)}"),
        ("POST", f"/calendar/v3/calendars/{urllib.parse.quote(next(iter(fake.calendars)), safe='')}/events"),
    ]

    fake.calls.clear()
    client.patch(f"/api/events/{event_id}", json={"title": "Kickoff night", "location": "Hall A"})
    assert "Kickoff night" in fake.titles() and "Kickoff" not in fake.titles()
    assert len([c for c in fake.calls if c[0] == "PUT"]) == 1

    # A change that isn't to an event sends nothing.
    fake.calls.clear()
    team = client.get("/api/cohort").json()["teams"][0]["id"]
    assert client.post("/api/notes", json={"subjectType": "team", "subjectId": team, "body": "Hi"}).status_code == 200
    assert [c for c in fake.calls if c[0] in ("PUT", "POST", "DELETE")] == []

    client.delete(f"/api/events/{event_id}")
    assert "Kickoff night" not in fake.titles()


def test_a_deadline_has_some_length_and_doesnt_make_anyone_busy(client, fake):
    connect(client, fake)
    event_id = add_event(client, "Report due", category="deadline", startTime="23:59", endTime=None)
    body = fake.events[next(iter(fake.events))][google.google_id(event_id)]
    assert body["start"]["dateTime"] == "2026-10-21T23:59:00+00:00"
    assert body["end"]["dateTime"] == "2026-10-22T00:14:00+00:00"
    assert body["transparency"] == "transparent"


def test_google_failing_never_fails_the_change(client, fake):
    connect(client, fake)
    fake.fail_with = google.GoogleError("Backend Error", 503)
    reply = client.post("/api/events", json={"title": "Retreat", "category": "social", "date": "2026-10-25"})
    assert reply.status_code == 200
    status = client.get("/api/google").json()
    assert status["problem"] == "Backend Error" and not status["needsReconnect"]

    # Sync now sends what was missed once Google is back.
    fake.fail_with = None
    status = client.post("/api/google/sync").json()
    assert "problem" not in status
    assert "Retreat" in fake.titles()


def test_a_lapsed_connection_asks_to_connect_again(client, fake):
    connect(client, fake)
    with pytest.MonkeyPatch.context() as patch:
        # The access token has run out, and Google won't give another: 7 days in testing mode.
        patch.setattr(google, "_now", lambda: google.dt.datetime(2099, 1, 1, tzinfo=google.dt.timezone.utc))
        fake.fail_with = google.GoogleError("Token has been expired or revoked.", 400, reconnect=True)
        add_event(client, "Late")
    status = client.get("/api/google").json()
    assert status["needsReconnect"] and "Connect again" in status["problem"]

    # Connecting again picks up where it left off, in the same calendar.
    fake.fail_with = None
    connect(client, fake)
    assert len(fake.calendars) == 1
    assert "Late" in fake.titles()
    assert not client.get("/api/google").json()["needsReconnect"]


def test_a_calendar_deleted_in_google_is_made_again_on_reconnecting(client, fake):
    connect(client, fake)
    fake.calendars.clear()
    fake.events.clear()
    add_event(client, "After deleting")
    assert client.get("/api/google").json()["needsReconnect"]
    connect(client, fake)
    assert len(fake.calendars) == 1 and "After deleting" in fake.titles()


def test_disconnecting_lets_go_of_the_tokens_and_stops_updates(client, fake, session_factory):
    connect(client, fake)
    status = client.post("/api/google/disconnect").json()
    assert status == {"configured": True, "connected": False, "needsReconnect": False}
    assert fake.revoked == ["refresh-1"]
    with session_factory() as s:
        assert s.query(m.GoogleEvent).count() == 0
    fake.calls.clear()
    add_event(client, "After disconnecting")
    assert fake.calls == []


def test_a_changed_or_stale_state_is_refused(client, fake, monkeypatch):
    url = client.post("/api/google/connect").json()["url"]
    state = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)["state"][0]
    payload, signature = state.split(".")
    other = base64.urlsafe_b64encode(json.dumps(["prog-other", "X", 9999999999]).encode()).decode().rstrip("=")
    reply = client.get(f"/api/google/callback?code=c&state={other}.{signature}", follow_redirects=False)
    assert "google=error" in reply.headers["location"] and "isn%27t+valid" in reply.headers["location"]

    monkeypatch.setattr(google.time, "time", lambda: 9_999_999_999)
    reply = client.get(f"/api/google/callback?code=c&state={state}", follow_redirects=False)
    assert "too+long" in reply.headers["location"]
    assert fake.calendars == {}


def test_saying_no_in_google_comes_back_with_a_reason(client, fake):
    reply = client.get("/api/google/callback?error=access_denied&state=x", follow_redirects=False)
    assert reply.headers["location"].endswith("reason=You+didn%27t+allow+access+in+Google.")


def test_only_managers_connect_or_disconnect(anonymous, fake):
    # The site is on https here, so sign-in cookies are only sent over https.
    anonymous.base_url = "https://testserver"
    assert anonymous.post("/api/auth/login", json={"email": "pat@example.edu", "password": PASSWORD}).status_code == 200
    assert anonymous.post("/api/google/connect").status_code == 403
    assert anonymous.post("/api/google/disconnect").status_code == 403
