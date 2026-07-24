"""
Authentication & authorization dependencies.

Routes declare what they need — a signed-in staff member, a specific role,
or a signed-in patient — and these resolve it from the session cookie. On
failure they raise AuthRequired / AccessDenied, which main.py turns into a
redirect (for browsers) rather than a raw JSON error.
"""
from typing import List

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.core import security
from app.core.config import settings
from app.db.session import get_db
from app.models.auth import User
from app.modules.patient.models import Patient

STAFF_COOKIE = "session"
PATIENT_COOKIE = "portal_session"


class AuthRequired(Exception):
    """No valid session — send the visitor to the right login page."""

    def __init__(self, login_url: str):
        self.login_url = login_url


class AccessDenied(Exception):
    """Signed in, but not allowed here."""

    def __init__(self, message: str = "You don't have access to this area."):
        self.message = message


# --- Staff ------------------------------------------------------------------

def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    token = request.cookies.get(STAFF_COOKIE)
    payload = security.read_session_token(token, expected_kind="staff") if token else None
    if not payload:
        raise AuthRequired(login_url="/login")
    user = db.query(User).filter(User.id == payload["sub"], User.is_active == True).first()  # noqa: E712
    if not user:
        raise AuthRequired(login_url="/login")
    return user


def require_roles(*roles: str):
    """Dependency factory: allow only the named staff roles."""
    allowed: List[str] = [r for r in roles]

    def _guard(user: User = Depends(get_current_user)) -> User:
        if user.role not in allowed:
            raise AccessDenied(f"This area is limited to: {', '.join(allowed)}.")
        return user

    return _guard


# Convenience guards for router-level use
require_staff = get_current_user
require_admin = require_roles("admin")
require_clinical = require_roles("doctor", "nurse", "admin")
require_provider = require_roles("doctor")


# --- Patient portal ---------------------------------------------------------

def get_current_patient(request: Request, db: Session = Depends(get_db)) -> Patient:
    token = request.cookies.get(PATIENT_COOKIE)
    payload = security.read_session_token(token, expected_kind="patient") if token else None
    if not payload:
        raise AuthRequired(login_url="/portal/login")
    patient = db.query(Patient).filter(Patient.id == payload["sub"]).first()
    if not patient:
        raise AuthRequired(login_url="/portal/login")
    return patient


# --- Cookie helpers ---------------------------------------------------------

def set_session_cookie(response, name: str, token: str):
    response.set_cookie(
        key=name,
        value=token,
        httponly=True,
        samesite="lax",
        secure=settings.COOKIE_SECURE,
        max_age=settings.SESSION_EXPIRE_MINUTES * 60,
        path="/",
    )


def clear_session_cookie(response, name: str):
    response.delete_cookie(key=name, path="/")
