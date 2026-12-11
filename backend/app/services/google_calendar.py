"""A program's events kept in Google Calendar, updated as soon as they change.

A manager connects a Google account once. The app makes a calendar in it named
after the program, and from then on every saved change sends Google just the
events that changed (deps.saved calls sync). It only goes one way: edits made in
Google aren't read back, and the next change to that event here overwrites them.

Google's side is set up in Google Cloud Console: an OAuth client whose keys go in
GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET, with <site_url>/api/google/callback as
its redirect URI. The scope only reaches calendars this app made, never the
person's own. While the app is unverified, Google lets only listed test users
connect, and their connection lapses after 7 days; the app then asks to connect
again.

Every call to Google goes through _request, which the tests replace.
"""

import base64
import datetime as dt
import hashlib
import hmac
import json
import logging
import time
import urllib.error
import urllib.parse
import urllib.request

from cryptography.fernet import Fernet, InvalidToken
from fastapi import HTTPException
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .. import models as m
from .. import schemas as s
from ..config import settings
from .calendar_feed import describe, event_span, partner_names, program_events, program_zone

log = logging.getLogger("program_ops")

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
REVOKE_URL = "https://oauth2.googleapis.com/revoke"
API = "https://www.googleapis.com/calendar/v3"
# Only calendars this app makes, and the account's address to show who connected.
SCOPES = "openid email https://www.googleapis.com/auth/calendar.app.created"
STATE_MINUTES = 15
# Google won't take an event that ends when it starts, which deadlines do here.
SHORTEST = dt.timedelta(minutes=15)


class GoogleError(Exception):
    def __init__(self, message: str, status: int = 0, reconnect: bool = False):
        super().__init__(message)
        self.message, self.status, self.reconnect = message, status, reconnect


def configured() -> bool:
    return bool(settings.google_client_id and settings.google_client_secret)


def redirect_uri() -> str:
    return settings.site_url.rstrip("/") + "/api/google/callback"


# ---- Keeping tokens and links safe ----


def _key(purpose: bytes) -> bytes:
    """A key made from the client secret, so there's no other secret to set up."""
    return hashlib.sha256(purpose + (settings.google_client_secret or "").encode()).digest()


def _cipher() -> Fernet:
    return Fernet(base64.urlsafe_b64encode(_key(b"tokens:")))


def _seal(token: str) -> str:
    return _cipher().encrypt(token.encode()).decode()


def _open(sealed: str) -> str:
    try:
        return _cipher().decrypt(sealed.encode()).decode()
    except InvalidToken:
        # The client secret changed since this was saved.
        raise GoogleError("The Google connection needs to be made again.", reconnect=True)


def _state(program_id: str, name: str) -> str:
    """Says which program the person was connecting, signed so it can't be changed or reused later."""
    expires = int(time.time()) + STATE_MINUTES * 60
    payload = base64.urlsafe_b64encode(json.dumps([program_id, name, expires]).encode()).decode().rstrip("=")
    signature = hmac.new(_key(b"state:"), payload.encode(), hashlib.sha256).hexdigest()
    return f"{payload}.{signature}"


def _read_state(state: str) -> tuple[str, str]:
    payload, _, signature = state.partition(".")
    expected = hmac.new(_key(b"state:"), payload.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(signature, expected):
        raise HTTPException(status_code=400, detail="This Google link isn't valid. Try connecting again.")
    program_id, name, expires = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
    if expires < time.time():
        raise HTTPException(status_code=400, detail="That took too long. Try connecting again.")
    return program_id, name


# ---- Talking to Google ----


def _request(method: str, url: str, *, token: str | None = None, body: dict | None = None,
             form: dict | None = None) -> dict | None:
    """One call to Google. Its errors become GoogleError with Google's own message."""
    headers = {"Accept": "application/json"}
    data = None
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if body is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(body).encode()
    elif form is not None:
        headers["Content-Type"] = "application/x-www-form-urlencoded"
        data = urllib.parse.urlencode(form).encode()
    request = urllib.request.Request(url, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            raw = response.read()
    except urllib.error.HTTPError as e:
        try:
            details = json.loads(e.read() or b"{}")
        except ValueError:
            details = {}
        error = details.get("error")
        message = (error.get("message") if isinstance(error, dict) else details.get("error_description")) or str(e)
        # invalid_grant: the connection lapsed or was taken back in the Google account.
        raise GoogleError(message, e.code, reconnect=error == "invalid_grant")
    except (urllib.error.URLError, TimeoutError) as e:
        raise GoogleError(f"Couldn't reach Google ({e}).")
    return json.loads(raw) if raw else None


def connect_url(program: m.Program, name: str) -> str:
    if not configured():
        raise HTTPException(status_code=400, detail="Google Calendar isn't set up on this site yet.")
    return AUTH_URL + "?" + urllib.parse.urlencode({
        "client_id": settings.google_client_id,
        "redirect_uri": redirect_uri(),
        "response_type": "code",
        "scope": SCOPES,
        # A refresh token, so the app can keep updating the calendar later.
        "access_type": "offline",
        "prompt": "consent",
        "include_granted_scopes": "true",
        "state": _state(program.id, name),
    })


def _email_from(id_token: str | None) -> str:
    """The Google account's address, from the ID token Google just handed over directly."""
    try:
        payload = id_token.split(".")[1]
        return json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))["email"]
    except (AttributeError, IndexError, KeyError, ValueError):
        return "your Google account"


def finish_connect(session: Session, code: str, state: str) -> m.Program:
    """Google sent the person back with a code: swap it for tokens, make the calendar and fill it."""
    program_id, name = _read_state(state)
    program = session.get(m.Program, program_id)
    if program is None:
        raise HTTPException(status_code=404, detail="That program no longer exists.")
    tokens = _request("POST", TOKEN_URL, form={
        "code": code, "client_id": settings.google_client_id, "client_secret": settings.google_client_secret,
        "redirect_uri": redirect_uri(), "grant_type": "authorization_code",
    })
    if not tokens.get("refresh_token"):
        raise GoogleError("Google didn't allow updating the calendar later. Try connecting again.")
    email = _email_from(tokens.get("id_token"))
    timezone, _ = program_zone(session, program)

    link = session.get(m.GoogleCalendar, program.id)
    if link is not None and link.google_email != email:
        # Another account: its calendar is new, so everything is sent again.
        session.execute(delete(m.GoogleEvent).where(m.GoogleEvent.program_id == program.id))
        session.delete(link)
        session.flush()
        link = None
    access = tokens["access_token"]
    calendar_id = link.calendar_id if link else None
    if calendar_id:
        try:
            _request("GET", f"{API}/calendars/{_quote(calendar_id)}", token=access)
        except GoogleError as e:
            if e.status not in (403, 404):
                raise
            # Deleted in Google since: make a new one and send everything to it.
            calendar_id = None
            session.execute(delete(m.GoogleEvent).where(m.GoogleEvent.program_id == program.id))
    if calendar_id is None:
        calendar = _request("POST", f"{API}/calendars", token=access, body={
            "summary": program.name, "timeZone": timezone,
            "description": f"{program.name}'s events, kept up to date by Program Ops.",
        })
        calendar_id = calendar["id"]
    if link is None:
        link = m.GoogleCalendar(program_id=program.id)
        session.add(link)
    link.google_email = email
    link.calendar_id = calendar_id
    link.refresh_token = _seal(tokens["refresh_token"])
    link.access_token = _seal(access)
    link.access_expires_at = _now() + dt.timedelta(seconds=int(tokens.get("expires_in", 3600)))
    link.connected_by = name
    link.connected_at = _now()
    link.needs_reconnect = False
    link.problem = None
    session.commit()
    sync(session, program, everything=True)
    return program


def _access_token(link: m.GoogleCalendar) -> str:
    if link.access_token and link.access_expires_at and _aware(link.access_expires_at) > _now() + dt.timedelta(minutes=1):
        return _open(link.access_token)
    tokens = _request("POST", TOKEN_URL, form={
        "refresh_token": _open(link.refresh_token), "client_id": settings.google_client_id,
        "client_secret": settings.google_client_secret, "grant_type": "refresh_token",
    })
    link.access_token = _seal(tokens["access_token"])
    link.access_expires_at = _now() + dt.timedelta(seconds=int(tokens.get("expires_in", 3600)))
    return tokens["access_token"]


# ---- Keeping the calendar up to date ----


def google_id(event_id: str) -> str:
    """The event's id in Google, made from ours. Google takes only 0-9 and a-v."""
    return "po" + hashlib.sha256(event_id.encode()).hexdigest()[:30]


def event_body(event: m.Event, timezone: str, zone, partner: str | None) -> dict:
    start, end = event_span(event, zone)
    if isinstance(start, dt.datetime):
        end = max(end, start + SHORTEST)
        when = {"start": {"dateTime": start.isoformat(), "timeZone": timezone},
                "end": {"dateTime": end.isoformat(), "timeZone": timezone}}
    else:
        when = {"start": {"date": start.isoformat()}, "end": {"date": end.isoformat()}}
    body = {
        "summary": event.title,
        **when,
        "status": "confirmed",
        # Deadlines don't make anyone look busy.
        "transparency": "transparent" if event.category == "deadline" else "opaque",
        "source": {"title": "Program Ops", "url": f"{settings.site_url.rstrip('/')}/admin/events/{event.id}"},
    }
    if event.location:
        body["location"] = event.location
    description = describe(event, partner)
    if description:
        body["description"] = description
    return body


def _fingerprint(body: dict) -> str:
    return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()


def sync(session: Session, program: m.Program, everything: bool = False) -> None:
    """Sends Google the events that changed since last time, and deletes the ones
    deleted here. Never fails the change that called it: a problem is kept on the
    link to show staff, and the next sync tries again."""
    link = session.get(m.GoogleCalendar, program.id)
    if link is None or link.needs_reconnect or not configured():
        return
    timezone, zone = program_zone(session, program)
    partners = partner_names(session, program)
    wanted = {
        e.id: event_body(e, timezone, zone, partners.get(e.partner_id or ""))
        for e in program_events(session, program)
    }
    sent = {row.event_id: row for row in session.scalars(
        select(m.GoogleEvent).where(m.GoogleEvent.program_id == program.id)
    )}
    to_send = [i for i, body in wanted.items() if everything or i not in sent or sent[i].fingerprint != _fingerprint(body)]
    to_delete = [i for i in sent if i not in wanted]
    if not to_send and not to_delete:
        return
    calendar = _quote(link.calendar_id)
    try:
        token = _access_token(link)
        for event_id in to_send:
            body, gid = wanted[event_id], google_id(event_id)
            try:
                _request("PUT", f"{API}/calendars/{calendar}/events/{gid}", token=token, body=body)
            except GoogleError as e:
                if e.status != 404:
                    raise
                _request("POST", f"{API}/calendars/{calendar}/events", token=token, body={"id": gid, **body})
            row = sent.get(event_id) or m.GoogleEvent(program_id=program.id, event_id=event_id, google_id=gid)
            row.fingerprint = _fingerprint(body)
            session.add(row)
        for event_id in to_delete:
            try:
                _request("DELETE", f"{API}/calendars/{calendar}/events/{sent[event_id].google_id}", token=token)
            except GoogleError as e:
                if e.status not in (404, 410):  # Already gone.
                    raise
            session.delete(sent[event_id])
        link.synced_at = _now()
        link.problem = None
    except GoogleError as e:
        log.warning("google calendar sync for %s failed: %s", program.id, e.message)
        link.problem = e.message
        if e.reconnect or e.status == 401:
            link.needs_reconnect = True
            link.problem = "Google stopped accepting the connection. Connect again to keep the calendar updated."
        elif e.status == 404:
            link.needs_reconnect = True
            link.problem = "The Google calendar was deleted. Connect again to make a new one."
    session.commit()


def sync_quietly(session: Session, program_id: str) -> None:
    """After any saved change. Nothing to do for programs without a Google calendar."""
    if not configured() or session.get(m.GoogleCalendar, program_id) is None:
        return
    try:
        sync(session, session.get(m.Program, program_id))
    except Exception:
        # The change itself is saved; a bug here mustn't make it look like it wasn't.
        log.exception("google calendar sync for %s crashed", program_id)
        session.rollback()


def disconnect(session: Session, program: m.Program) -> None:
    """Stops updating the calendar and lets go of the tokens. The calendar stays in Google."""
    link = session.get(m.GoogleCalendar, program.id)
    if link is None:
        return
    try:
        _request("POST", REVOKE_URL, form={"token": _open(link.refresh_token)})
    except GoogleError:
        pass  # Already taken back, or Google is unreachable: forgetting it here is what matters.
    session.execute(delete(m.GoogleEvent).where(m.GoogleEvent.program_id == program.id))
    session.delete(link)
    session.commit()


def status(session: Session, program: m.Program) -> s.GoogleStatus:
    link = session.get(m.GoogleCalendar, program.id)
    if link is None:
        return s.GoogleStatus(configured=configured(), connected=False)
    return s.GoogleStatus(
        configured=configured(), connected=True, email=link.google_email, calendar_name=program.name,
        connected_by=link.connected_by, synced_at=link.synced_at, problem=link.problem,
        needs_reconnect=link.needs_reconnect,
    )


def _quote(calendar_id: str) -> str:
    return urllib.parse.quote(calendar_id, safe="")


def _now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def _aware(moment: dt.datetime) -> dt.datetime:
    """SQLite gives times back without their zone; they were saved in UTC."""
    return moment if moment.tzinfo else moment.replace(tzinfo=dt.timezone.utc)
