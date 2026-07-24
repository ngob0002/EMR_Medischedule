"""Staff authentication: sign in, sign out. Patient auth lives in the portal module."""
from fastapi import APIRouter, Depends, Form, Request
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from starlette.responses import RedirectResponse

from app.core import security
from app.core.audit import create_audit_log
from app.core.deps import STAFF_COOKIE, clear_session_cookie, set_session_cookie
from app.db.session import get_db
from app.models.auth import User

router = APIRouter(tags=["Auth"])
templates = Jinja2Templates(directory="app/templates")

# Where each role lands after signing in.
_LANDING = {"admin": "/admin/dashboard", "doctor": "/schedule", "nurse": "/schedule"}


@router.get("/login")
def login_page(request: Request):
    return templates.TemplateResponse(request, "auth/login.html", {"request": request})


@router.post("/login")
def login_action(
    request: Request,
    email: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.email == email.strip().lower()).first()

    # Verify against the stored hash. Same generic message whether the email
    # is unknown or the password is wrong, so we don't leak which accounts exist.
    if not user or not user.is_active or not security.verify_password(password, user.hashed_password):
        return templates.TemplateResponse(
            request,
            "auth/login.html",
            {"request": request, "error": "Those credentials didn't match. Check and try again."},
            status_code=401,
        )

    token = security.create_session_token(user.id, user.role, kind="staff")
    response = RedirectResponse(url=_LANDING.get(user.role, "/schedule"), status_code=303)
    set_session_cookie(response, STAFF_COOKIE, token)

    create_audit_log(db, user_id=user.id, action="STAFF_LOGIN", details=f"Signed in as {user.role}")
    return response


@router.get("/logout")
def logout(request: Request, db: Session = Depends(get_db)):
    # Best-effort audit of who signed out, before we drop the cookie.
    token = request.cookies.get(STAFF_COOKIE)
    payload = security.read_session_token(token, "staff") if token else None
    if payload:
        create_audit_log(db, user_id=payload["sub"], action="STAFF_LOGOUT", details="Signed out")

    response = RedirectResponse(url="/login", status_code=303)
    clear_session_cookie(response, STAFF_COOKIE)
    return response
