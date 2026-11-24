"""Each organization's own date and time zone, program settings, and teams made by hand."""

import datetime as dt

import pytest
from fastapi.testclient import TestClient

from app.auth import clear_signup_limits
from app.clock import today_in
from app.config import settings
from app.main import app

PASSWORD = "a long new password"
# Far apart, so they're often on different dates.
EAST, WEST = "Pacific/Kiritimati", "Pacific/Pago_Pago"


@pytest.fixture(autouse=True)
def fresh_limits():
    clear_signup_limits()
    yield
    clear_signup_limits()


def new_org(browser: TestClient, email="boss@neworg.example", timezone: str | None = EAST) -> dict:
    body = {"organizationName": "New Org", "programName": "New Program", "name": "Bo Boss",
            "email": email, "password": PASSWORD, "timezone": timezone}
    assert browser.post("/api/auth/signup", json=body).status_code == 200
    return browser.get("/api/cohort").json()


# ---- Today ----


def test_the_demo_keeps_its_fixed_date(client):
    data = client.get("/api/cohort").json()
    assert data["today"] == settings.demo_today.isoformat()
    assert data["organization"]["id"] == "org-demo"


@pytest.mark.parametrize("timezone", [EAST, WEST, "UTC"])
def test_a_new_organization_uses_the_real_date_where_it_runs(anonymous, timezone):
    data = new_org(anonymous, timezone=timezone)
    assert data["organization"]["timezone"] == timezone
    assert data["today"] == today_in(timezone).isoformat()
    assert data["cohort"]["startDate"] == data["today"]  # the first cohort starts today


@pytest.mark.parametrize("timezone", [None, "", "Not/AZone", "../etc"])
def test_a_missing_or_unknown_time_zone_falls_back_to_utc(anonymous, timezone):
    assert new_org(anonymous, timezone=timezone)["organization"]["timezone"] == "UTC"


def test_check_in_opens_on_the_programs_own_date(anonymous):
    data = new_org(anonymous)
    added = anonymous.post("/api/participants", json={"rows": [{"name": "Cleo Check", "email": "cleo@x.example"}]})
    assert added.json()["added"] == 1
    today = dt.date.fromisoformat(data["today"])
    tomorrow = today + dt.timedelta(days=1)
    anonymous.post("/api/events", json={"title": "Today", "category": "workshop", "date": today.isoformat()})
    anonymous.post("/api/events", json={"title": "Tomorrow", "category": "workshop", "date": tomorrow.isoformat()})
    token = {e["title"]: e["checkinToken"] for e in anonymous.get("/api/cohort").json()["events"]}
    assert anonymous.get(f"/api/checkin/{token['Today']}").json()["today"] == data["today"]
    check_in = {"email": "cleo@x.example"}
    assert anonymous.post(f"/api/checkin/{token['Today']}", json=check_in).json()["status"] == "checked_in"
    assert anonymous.post(f"/api/checkin/{token['Tomorrow']}", json=check_in).json()["status"] == "not_open"


