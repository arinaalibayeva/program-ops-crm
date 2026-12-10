"""Sends emails: password resets and email confirmations.

With SMTP set up (see config.py), emails go out through that server. Without
it, they're written to the server's log, so you can still open the links while
trying things on your own computer.
"""

import logging
import smtplib
from dataclasses import dataclass
from email.message import EmailMessage

from .config import settings

log = logging.getLogger("program_ops.mail")
log.setLevel(logging.INFO)
if not log.handlers:
    log.addHandler(logging.StreamHandler())


@dataclass
class Mail:
    to: str
    subject: str
    body: str


# The last few emails, so tests can read the links in them.
outbox: list[Mail] = []
OUTBOX_SIZE = 20


def link(path: str) -> str:
    return settings.site_url.rstrip("/") + path


def send(to: str, subject: str, body: str) -> None:
    outbox.append(Mail(to, subject, body))
    del outbox[:-OUTBOX_SIZE]
    if not settings.smtp_host:
        log.info("Email to %s (not sent: no SMTP server set up)\nSubject: %s\n\n%s\n", to, subject, body)
        if settings.mail_file:
            with open(settings.mail_file, "a", encoding="utf-8") as f:
                f.write(f"To: {to}\nSubject: {subject}\n\n{body}\n---\n")
        return
    message = EmailMessage()
    message["From"] = settings.smtp_from
    message["To"] = to
    message["Subject"] = subject
    message.set_content(body)
    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as server:
            server.starttls()
            if settings.smtp_user:
                server.login(settings.smtp_user, settings.smtp_password or "")
            server.send_message(message)
    except (OSError, smtplib.SMTPException):
        # Don't fail the request or reveal anything about the account; the person can ask again.
        log.exception("Couldn't send an email to %s", to)
