"""Passwords and sign-in sessions.

Passwords are stored as scrypt hashes, never as text. A session is a random
token kept in an HttpOnly cookie; the database stores only its hash, so a
leaked database can't be used to sign in.
"""

import datetime as dt
import hashlib
import hmac
import secrets

from fastapi import Depends, HTTPException, Request
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from . import models as m
from .config import settings
from .db import get_session

COOKIE = "session"
SESSION_DAYS = 30
MIN_PASSWORD = 10
MAX_FAILED_LOGINS = 5
LOCK_MINUTES = 15

# scrypt cost settings (OWASP's recommended minimum).
N, R, P = 2**14, 8, 1


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=N, r=R, p=P)
    return f"scrypt${N}${R}${P}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str | None) -> bool:
    if not stored:
        return False
    try:
        _, n, r, p, salt, digest = stored.split("$")
        check = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=int(n), r=int(r), p=int(p))
    except ValueError:
        return False
    return hmac.compare_digest(check.hex(), digest)


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def as_utc(value: dt.datetime) -> dt.datetime:
    """SQLite drops the timezone; everything is stored in UTC."""
    return value if value.tzinfo else value.replace(tzinfo=dt.timezone.utc)


def is_locked(user: m.User) -> bool:
    return user.locked_until is not None and as_utc(user.locked_until) > dt.datetime.now(dt.timezone.utc)


def record_login(user: m.User, success: bool) -> None:
    """Counts wrong passwords; too many in a row locks the account for a while."""
    if success:
        user.failed_logins, user.locked_until = 0, None
        return
    user.failed_logins = (user.failed_logins or 0) + 1
    if user.failed_logins >= MAX_FAILED_LOGINS:
        user.failed_logins = 0
        user.locked_until = dt.datetime.now(dt.timezone.utc) + dt.timedelta(minutes=LOCK_MINUTES)


def start_session(session: Session, user: m.User) -> str:
    """Creates a session and returns the token to put in the cookie."""
    token = secrets.token_urlsafe(32)
    session.add(
        m.UserSession(
            id=token_hash(token),
            user_id=user.id,
            expires_at=dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=SESSION_DAYS),
        )
    )
    return token


def end_session(session: Session, token: str | None) -> None:
    if token:
        record = session.get(m.UserSession, token_hash(token))
        if record:
            session.delete(record)


def signed_in_user(request: Request, session: Session = Depends(get_session)) -> m.User:
    token = request.cookies.get(COOKIE)
    record = session.get(m.UserSession, token_hash(token)) if token else None
    if record is None or as_utc(record.expires_at) < dt.datetime.now(dt.timezone.utc):
        if not settings.require_sign_in:
            return demo_user(session)
        raise HTTPException(status_code=401, detail="Please sign in.")
    user = session.get(m.User, record.user_id)
    if user is None:
        raise HTTPException(status_code=401, detail="Please sign in.")
    return user


def demo_user(session: Session) -> m.User:
    """Who you are while sign-in is off: the demo organization's program manager,
    preferring a real account (one with a password) over the sample one. Never
    someone from another organization, so the open demo can't reach their data."""
    user = session.scalars(
        select(m.User)
        .where(m.User.organization_id == m.DEMO_ORG_ID, m.User.role == "manager")
        .order_by(m.User.password_hash.is_(None), m.User.id)
    ).first()
    if user is None:
        raise HTTPException(status_code=401, detail="No manager account yet. Run app.create_user first.")
    return user


def require_admin(user: m.User = Depends(signed_in_user)) -> m.User:
    if user.role not in ("admin", "manager"):
        raise HTTPException(status_code=403, detail="This page is for program admins.")
    return user


def require_manager(user: m.User = Depends(signed_in_user)) -> m.User:
    if user.role != "manager":
        raise HTTPException(status_code=403, detail="Only a manager can do this.")
    return user


def find_user(session: Session, email: str) -> m.User | None:
    return session.scalars(select(m.User).where(func.lower(m.User.email) == email.strip().lower())).first()


# ---- Limits on public actions ----
# Login locks an account after too many wrong passwords. Sign-up and reset
# emails have no account to lock, so they limit attempts from one computer
# instead: settings.attempt_limit tries (5 unless changed) per LOCK_MINUTES.
# Pages that need no sign-in (check-in, personal links, forms, the calendar
# feed) count only wrong guesses, settings.public_failure_limit (20) per
# LOCK_MINUTES for each visitor, so a room checking in together isn't stopped.
# Hand-ins and form answers have their own caps (settings.hand_in_limit and
# form_limit); see routes/public.py. Attempts are kept in the database, so the
# limits survive restarts and are shared by every server process.

LOCAL = {"127.0.0.1", "::1", "localhost", "testclient"}


PROXY_HEADER = "x-program-ops-proxy"
CLIENT_HEADER = "x-program-ops-client"


def client_key(request: Request) -> str:
    """Who's asking. Anyone can send forwarding headers, so they're only trusted
    from the website: with the shared proxy secret (a hosted site, where the
    website reaches this server over the internet), or from a proxy on this
    machine (running both on one computer)."""
    host = request.client.host if request.client else "unknown"
    secret = settings.proxy_secret
    sent = request.headers.get(PROXY_HEADER)
    client = request.headers.get(CLIENT_HEADER)
    if secret and sent and client and hmac.compare_digest(sent.encode(), secret.encode()):
        return client.split(",")[0].strip()[:64]
    forwarded = request.headers.get("x-forwarded-for")
    if host in LOCAL and forwarded:
        return forwarded.split(",")[0].strip()[:64]
    return host


def _recent(session: Session, key: str) -> int:
    since = dt.datetime.now(dt.timezone.utc) - dt.timedelta(minutes=LOCK_MINUTES)
    session.execute(delete(m.RateLimitHit).where(m.RateLimitHit.at < since))
    return session.scalar(select(func.count()).select_from(m.RateLimitHit).where(m.RateLimitHit.key == key)) or 0


def check_limit(session: Session, key: str, message: str, limit: int | None = None) -> None:
    """Counts this attempt and commits it, so it counts even if the request
    then fails; refuses it once there have been too many recently."""
    if _recent(session, key) >= (limit or settings.attempt_limit):
        session.commit()
        raise HTTPException(status_code=429, detail=message)
    session.add(m.RateLimitHit(key=key))
    session.commit()


def refuse_after_failures(session: Session, key: str, message: str) -> None:
    """For guesses: refuses once this key has had too many wrong ones recently.
    Right answers aren't counted (see count_failure)."""
    if _recent(session, key) >= settings.public_failure_limit:
        session.commit()
        raise HTTPException(status_code=429, detail=message)


def count_failure(session: Session, key: str) -> None:
    """Counts one wrong guess, in its own commit so it counts whatever happens next."""
    session.rollback()
    session.add(m.RateLimitHit(key=key))
    session.commit()


def check_signup_limit(session: Session, request: Request) -> None:
    check_limit(
        session, f"signup:{client_key(request)}",
        f"Too many sign-up attempts. Wait {LOCK_MINUTES} minutes and try again.",
    )
