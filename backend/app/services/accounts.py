"""Emails about your own account: a link to reset a forgotten password, and a
link to confirm your email address.

Reset links are the same one-time links managers make in Team access, but
expire sooner, since anyone can ask for one. Asking never says whether an
account exists, so it can't be used to find out who uses the app.
"""

import datetime as dt
import secrets

from fastapi import HTTPException
from sqlalchemy import delete
from sqlalchemy.orm import Session

from .. import mailer
from .. import models as m
from ..auth import as_utc, find_user, token_hash
from .team import new_password_link

RESET_HOURS = 1
CONFIRM_DAYS = 7


def send_reset(session: Session, email: str) -> None:
    """Emails a reset link if there's an account with this email; otherwise does nothing."""
    user = find_user(session, email)
    if user is None:
        return
    token = new_password_link(session, user, created_by=None, hours=RESET_HOURS)
    mailer.send(
        user.email,
        "Reset your Program Ops password",
        f"Hi {user.name.split(' ')[0]},\n\n"
        f"Someone asked to reset the password for your Program Ops account. "
        f"To choose a new one, open this link within {RESET_HOURS} hour:\n\n"
        f"{mailer.link(f'/invite/{token}')}\n\n"
        "If it wasn't you, ignore this email. Your password stays the same.\n",
    )


def send_confirmation(session: Session, user: m.User) -> None:
    """Emails a link that confirms the account's current address, replacing any earlier one."""
    session.execute(delete(m.EmailToken).where(m.EmailToken.user_id == user.id))
    token = secrets.token_urlsafe(32)
    session.add(
        m.EmailToken(
            id=token_hash(token), user_id=user.id, email=user.email,
            expires_at=m.now() + dt.timedelta(days=CONFIRM_DAYS),
        )
    )
    mailer.send(
        user.email,
        "Confirm your email for Program Ops",
        f"Hi {user.name.split(' ')[0]},\n\n"
        f"Open this link to confirm this is your email address:\n\n"
        f"{mailer.link(f'/verify/{token}')}\n\n"
        f"The link works for {CONFIRM_DAYS} days. If you didn't make a Program Ops account, ignore this email.\n",
    )


def confirm(session: Session, token: str) -> m.User:
    record = session.get(m.EmailToken, token_hash(token))
    user = session.get(m.User, record.user_id) if record else None
    if record is None or user is None or record.email.lower() != user.email.lower():
        raise HTTPException(status_code=404, detail="This link isn't valid or has already been used.")
    if as_utc(record.expires_at) < m.now():
        raise HTTPException(status_code=410, detail="This link has expired. Sign in and send yourself a new one.")
    user.email_verified = True
    session.delete(record)
    return user
