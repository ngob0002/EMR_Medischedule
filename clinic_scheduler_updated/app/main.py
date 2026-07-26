from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.responses import RedirectResponse

from app.core.deps import AccessDenied, AuthRequired
from app.db.session import Base, engine

# Import all models so create_all sees them
from app.models import auth  # noqa: F401
from app.modules.billing import models as bill_models  # noqa: F401
from app.modules.chart import models as chart_models  # noqa: F401
from app.modules.clinic import models as clinic_models  # noqa: F401
from app.modules.communication import models as communication_models  # noqa: F401
from app.modules.consent import models as consent_models  # noqa: F401
from app.modules.inbox import models as inbox_models  # noqa: F401
from app.modules.patient import models as patient_models  # noqa: F401
from app.modules.patient import referral_models  # noqa: F401
from app.modules.schedule import models as schedule_models  # noqa: F401

# Routers
from app.modules.admin import router as admin_router
from app.modules.auth import router as auth_router
from app.modules.billing import router as billing_router
from app.modules.chart import router as chart_router
from app.modules.communication import router as communication_router
from app.modules.consent import router as consent_router
from app.modules.inbox import router as inbox_router
from app.modules.portal import router as portal_router
from app.modules.schedule import router as schedule_router
from app.modules.video import router as video_router

# Dev-mode table creation. Replace with Alembic migrations before production.
Base.metadata.create_all(bind=engine)

app = FastAPI(title="MediSchedule Clinical Suite")

app.mount("/static", StaticFiles(directory="app/static"), name="static")
templates = Jinja2Templates(directory="app/templates")

app.include_router(auth_router.router)
app.include_router(inbox_router.router)
app.include_router(schedule_router.router)
app.include_router(chart_router.router)
app.include_router(billing_router.router)
app.include_router(admin_router.router)
app.include_router(portal_router.router)
app.include_router(communication_router.router)
app.include_router(video_router.router)
app.include_router(consent_router.router)


# --- Auth failure handling --------------------------------------------------
# Dependencies raise these; browsers get a redirect/friendly page rather than
# a raw JSON error.

@app.exception_handler(AuthRequired)
async def auth_required_handler(request: Request, exc: AuthRequired):
    return RedirectResponse(url=exc.login_url, status_code=303)


@app.exception_handler(AccessDenied)
async def access_denied_handler(request: Request, exc: AccessDenied):
    return HTMLResponse(
        content=(
            "<div style='font-family:system-ui;max-width:32rem;margin:16vh auto;"
            "text-align:center;color:#12243b'>"
            "<h1 style='font-size:1.25rem'>No access</h1>"
            f"<p style='color:#5b6b7d'>{exc.message}</p>"
            "<p><a href='/' style='color:#2b6a86'>Back to start</a></p></div>"
        ),
        status_code=403,
    )


@app.get("/")
def landing_page(request: Request):
    return templates.TemplateResponse(request, "landing.html", {"request": request})


@app.get("/health")
def health_check():
    return {"status": "Clinical Suite V2 Online", "compliance_mode": "active"}
