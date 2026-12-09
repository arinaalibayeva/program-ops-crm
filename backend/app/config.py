from datetime import date

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "sqlite:///./dev.db"
    # Fixed "today" for the demo organization only, so the sample cohort always
    # looks the same. None gives the demo the real date too. Every other
    # organization always uses the real date in its own time zone (see clock.py).
    demo_today: date | None = date(2026, 10, 19)
    allow_reset: bool = True
    # Send the sign-in cookie over HTTPS only. On by itself when site_url is
    # https (see secure_cookies), so a hosted site can't forget it.
    cookie_secure: bool = False
    # Off: nobody signs in and every request acts as the program manager, so
    # the hosted demo opens straight on the dashboard. Turn on to require it.
    require_sign_in: bool = False
    # Lets anyone open the demo organization from the sign-up page, signed in
    # as a "Demo visitor" admin. Visitors can see and change the sample data
    # and the demo's staff list, so only turn it on where that's fine.
    public_demo: bool = False

    # Sign-ups and reset emails allowed from one computer every 15 minutes.
    attempt_limit: int = 5
    # Wrong guesses allowed from one computer every 15 minutes on the pages
    # that need no sign-in: check-in emails and codes, and personal links.
    # Right answers don't count, so a room checking in together isn't stopped.
    public_failure_limit: int = 20
    # Hand-ins from one personal link, and form answers from one computer to
    # one form, every 15 minutes.
    hand_in_limit: int = 20
    form_limit: int = 40
    # Shared with the website (PROXY_SECRET there too). The website passes each
    # visitor's address on with it, so limits count each visitor, not the
    # website's own address. Unset, only a proxy on the same machine is trusted.
    proxy_secret: str | None = None

    # Where the site is, for links in emails.
    site_url: str = "http://localhost:3000"
    # Email. With no SMTP host, emails are written to the server's log instead
    # of being sent, which is enough to try things on your own computer.
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_user: str | None = None
    smtp_password: str | None = None
    smtp_from: str = "Program Ops <no-reply@localhost>"
    # Without SMTP, also add each email to this file. The browser tests read links from it.
    mail_file: str | None = None

    # Google Calendar: the keys from the OAuth client made in Google Cloud Console.
    # Unset, the app offers only the calendar link. Its redirect URI must be
    # <site_url>/api/google/callback.
    google_client_id: str | None = None
    google_client_secret: str | None = None

    # Logging: "info" logs every API request; slower ones are logged as warnings.
    log_level: str = "info"
    slow_request_ms: int = 1000

    @property
    def secure_cookies(self) -> bool:
        """HTTPS-only cookies wherever the site itself is on HTTPS."""
        return self.cookie_secure or self.site_url.startswith("https://")


settings = Settings()
