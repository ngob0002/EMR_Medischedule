from fastapi import APIRouter, Depends, Request
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from starlette.responses import RedirectResponse

from app.core.deps import get_current_user, require_admin
from app.db.session import get_db
from app.models.auth import User
from app.modules.billing import models

# Billing is an administrative function.
router = APIRouter(prefix="/billing", tags=["Billing"], dependencies=[Depends(require_admin)])
templates = Jinja2Templates(directory="app/templates")


@router.get("/")
def view_billing_dashboard(request: Request, user: User = Depends(get_current_user),
                           db: Session = Depends(get_db)):
    bills = db.query(models.Bill).order_by(models.Bill.date_of_service.desc()).all()
    total_unbilled = sum(b.total_amount for b in bills if b.status == "ready")
    return templates.TemplateResponse(request, "billing/dashboard.html", {
        "request": request, "bills": bills,
        "total_unbilled": total_unbilled, "role": user.role,
    })


@router.post("/submit")
def submit_claims(db: Session = Depends(get_db)):
    # In production: generate the OHIP EDT batch file here.
    pending = db.query(models.Bill).filter(models.Bill.status == "ready").all()
    for bill in pending:
        bill.status = "submitted"
    db.commit()
    return RedirectResponse(url="/billing", status_code=303)
