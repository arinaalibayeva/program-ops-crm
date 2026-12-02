"""Signing in and up, the signed-in person, invitations and team access."""

import datetime as dt

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import delete
from sqlalchemy.orm import Session

from .. import models as m
from .. import schemas as s
from ..auth import (
    COOKIE,
    LOCK_MINUTES,
    SESSION_DAYS,
    check_limit,
    check_signup_limit,
    client_key,
    demo_user,
    end_session,
    find_user,
    is_locked,
    record_login,
    require_admin,
    require_manager,
    start_session,
    verify_password,
)
from ..config import settings
from ..db import get_session
from ..deps import api, bump_organization
from ..services import accounts
from ..services import actions
from ..services import personal
from ..services import signup as signups
from ..services import team

public = APIRouter()
# Everything else needs a signed-in admin.
admin = APIRouter(dependencies=[Depends(require_admin)])


# The account visitors use when the public demo is on (settings.public_demo).
DEMO_VISITOR_ID = "user-demo-visitor"


# ---- Signed-in user ----


def profile_schema(user: m.User) -> s.Profile:
    return s.Profile(
        id=user.id, name=user.name, email=user.email, job_title=user.job_title,
        pronouns=user.pronouns, phone=user.phone, role=user.role, email_verified=user.email_verified,
    )


@admin.get("/api/me/items", response_model=list[s.PersonalItem], **api)
def get_my_items(session: Session = Depends(get_session), user: m.User = Depends(require_admin)):
    return personal.items(session, user)


@admin.post("/api/me/items", response_model=list[s.PersonalItem], **api)
def add_my_item(
    body: s.PersonalItemIn, session: Session = Depends(get_session), user: m.User = Depends(require_admin)
):
    personal.add(session, user, body)
    session.commit()
    return personal.items(session, user)


@admin.patch("/api/me/items/{item_id}", response_model=list[s.PersonalItem], **api)
def update_my_item(
    item_id: str, body: s.PersonalItemPatch, session: Session = Depends(get_session),
    user: m.User = Depends(require_admin),
):
    personal.update(session, user, item_id, body)
    session.commit()
    return personal.items(session, user)


@admin.delete("/api/me/items/{item_id}", response_model=list[s.PersonalItem], **api)
def delete_my_item(item_id: str, session: Session = Depends(get_session), user: m.User = Depends(require_admin)):
    personal.remove(session, user, item_id)
    session.commit()
    return personal.items(session, user)


@admin.get("/api/me", response_model=s.Profile, **api)
def get_me(user: m.User = Depends(require_admin)):
    return profile_schema(user)


@admin.put("/api/me", response_model=s.Profile, **api)
def update_me(body: s.ProfileIn, session: Session = Depends(get_session), user: m.User = Depends(require_admin)):
    old_email = user.email
    actions.update_profile(session, user, body)
    # A new address needs confirming, like at sign-up.
    if user.email.lower() != old_email.lower():
        user.email_verified = False
        accounts.send_confirmation(session, user)
    bump_organization(session, user.organization_id)
    session.commit()
    return profile_schema(user)


@admin.post("/api/me/confirm-email", status_code=204)
def resend_confirmation(session: Session = Depends(get_session), user: m.User = Depends(require_admin)):
    """Sends the confirmation link again."""
    if user.email_verified:
        return
    check_limit(session, f"confirm:{user.id}", f"Too many emails sent. Wait {LOCK_MINUTES} minutes and try again.")
    accounts.send_confirmation(session, user)
    session.commit()


# ---- Sign in ----


@public.post("/api/auth/login", response_model=s.Profile, **api)
def login(body: s.LoginRequest, response: Response, session: Session = Depends(get_session)):
    user = find_user(session, body.email)
    if user is not None and is_locked(user):
        raise HTTPException(
            status_code=429,
            detail=f"Too many tries. Wait {LOCK_MINUTES} minutes, or reset your password from the sign-in page."
        )
    correct = user is not None and verify_password(body.password, user.password_hash)
    if user is not None:
        record_login(user, correct)
    # Same message whether the email or the password is wrong, so it can't be
    # used to find out who has an account.
    if not correct:
        session.commit()
        raise HTTPException(status_code=401, detail="Email or password is incorrect.")
    return signed_in(session, response, user)


def signed_in(session: Session, response: Response, user: m.User) -> s.Profile:
    token = start_session(session, user)
    # Signing in is a good moment to clear out what has expired, so it never piles up.
    now = dt.datetime.now(dt.timezone.utc)
    session.execute(delete(m.UserSession).where(m.UserSession.expires_at < now))
    session.execute(delete(m.EmailToken).where(m.EmailToken.expires_at < now))
    session.commit()
    response.set_cookie(
        COOKIE,
        token,
        max_age=SESSION_DAYS * 24 * 3600,
        httponly=True,
        samesite="lax",
        secure=settings.secure_cookies,
        path="/",
    )
    return profile_schema(user)


@public.post("/api/auth/signup", response_model=s.Profile, **api)
def signup(body: s.SignupRequest, request: Request, response: Response, session: Session = Depends(get_session)):
    """A new organization with its first program, cohort and manager, who is signed in."""
    check_signup_limit(session, request)
    user = signups.create_organization(session, body)
    accounts.send_confirmation(session, user)
    return signed_in(session, response, user)


@public.get("/api/auth/options", response_model=s.AuthOptions)
def auth_options():
    return s.AuthOptions(public_demo=settings.public_demo)


@public.post("/api/auth/demo", response_model=s.Profile, **api)
def explore_demo(response: Response, session: Session = Depends(get_session)):
    """Signs in to the demo organization as its visitor account, an admin, so
    visitors can't invite people, change roles or change settings."""
    if not settings.public_demo:
        raise HTTPException(status_code=404, detail="The demo isn't open here.")
    visitor = session.get(m.User, DEMO_VISITOR_ID)
    if visitor is None:
        demo_user(session)  # there must be a demo organization with a manager
        visitor = m.User(
            id=DEMO_VISITOR_ID, organization_id=m.DEMO_ORG_ID, name="Demo visitor",
            email="visitor@demo.invalid", role="admin",
        )
        session.add(visitor)
        session.flush()
    return signed_in(session, response, visitor)


@public.post("/api/auth/forgot", status_code=204)
def forgot_password(body: s.ForgotPassword, request: Request, session: Session = Depends(get_session)):
    """Emails a reset link. Answers the same whether or not the account exists."""
    check_limit(
        session, f"forgot:{client_key(request)}",
        f"Too many reset emails asked for. Wait {LOCK_MINUTES} minutes and try again.",
    )
    accounts.send_reset(session, body.email)
    session.commit()


@public.post("/api/auth/confirm/{token}", response_model=s.Profile, **api)
def confirm_email(token: str, session: Session = Depends(get_session)):
    user = accounts.confirm(session, token)
    session.commit()
    return profile_schema(user)


@public.post("/api/auth/logout", status_code=204)
def logout(request: Request, response: Response, session: Session = Depends(get_session)):
    end_session(session, request.cookies.get(COOKIE))
    session.commit()
    response.delete_cookie(COOKIE, path="/")


# ---- Invitations (public: the token in the link is the proof) ----


@public.get("/api/invites/{token}", response_model=s.InviteInfo, **api)
def invite_info(token: str, session: Session = Depends(get_session)):
    return team.invite_info(session, token)


@public.post("/api/invites/{token}", response_model=s.Profile, **api)
def accept_invite(token: str, body: s.SetPassword, response: Response, session: Session = Depends(get_session)):
    return signed_in(session, response, team.accept(session, token, body.password))


# ---- Team access (managers only, except seeing who's on it) ----


@admin.get("/api/team", response_model=list[s.TeamMember], **api)
def get_team(session: Session = Depends(get_session), user: m.User = Depends(require_admin)):
    return team.members(session, user.organization_id)


@admin.post("/api/team/invites", response_model=s.InviteLink, **api)
def invite_member(
    body: s.InviteCreate, session: Session = Depends(get_session), manager: m.User = Depends(require_manager)
):
    link = team.invite(session, manager, body)
    bump_organization(session, manager.organization_id)
    session.commit()
    return link


@admin.post("/api/team/{user_id}/link", response_model=s.InviteLink, **api)
def new_member_link(
    user_id: str, session: Session = Depends(get_session), manager: m.User = Depends(require_manager)
):
    link = team.new_link(session, manager, user_id)
    session.commit()
    return link


@admin.patch("/api/team/{user_id}", response_model=list[s.TeamMember], **api)
def change_member_role(
    user_id: str, body: s.RoleChange, session: Session = Depends(get_session),
    manager: m.User = Depends(require_manager),
):
    team.change_role(session, manager, user_id, body.role)
    bump_organization(session, manager.organization_id)
    session.commit()
    return team.members(session, manager.organization_id)


@admin.post("/api/team/handover", response_model=list[s.TeamMember], **api)
def hand_over(body: s.Handover, session: Session = Depends(get_session), manager: m.User = Depends(require_manager)):
    """Makes someone else the manager and you an admin."""
    team.hand_over(session, manager, body.user_id)
    bump_organization(session, manager.organization_id)
    session.commit()
    return team.members(session, manager.organization_id)


@admin.delete("/api/team/{user_id}", response_model=list[s.TeamMember], **api)
def remove_member(user_id: str, session: Session = Depends(get_session), manager: m.User = Depends(require_manager)):
    team.remove(session, manager, user_id)
    bump_organization(session, manager.organization_id)
    session.commit()
    return team.members(session, manager.organization_id)
