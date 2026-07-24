from datetime import date

from fastapi import APIRouter, Depends, Request
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, require_admin
from app.db.session import get_db
from app.models.auth import AuditLog, User
from app.modules.patient.models import Patient
from app.modules.schedule.models import DoctorSlot

router = APIRouter(prefix="/admin", tags=["Admin"], dependencies=[Depends(require_admin)])
templates = Jinja2Templates(directory="app/templates")


@router.get("/audit")
def view_audit_logs(request: Request, user: User = Depends(get_current_user),
                    db: Session = Depends(get_db)):
    logs = db.query(AuditLog).order_by(AuditLog.timestamp.desc()).limit(100).all()
    return templates.TemplateResponse(request, "admin/audit.html", {
        "request": request, "logs": logs, "role": user.role,
    })


@router.get("/dashboard")
def admin_dashboard(request: Request, user: User = Depends(get_current_user),
                    db: Session = Depends(get_db)):
    docs = db.query(User).filter(User.role == "doctor").all()
    doc_names = [d.full_name for d in docs] or ["Dr. Smith", "Dr. Jones"]
    return templates.TemplateResponse(request, "admin/dashboard.html", {
        "request": request, "doctors": doc_names, "role": user.role,
    })


@router.get("/calendar/data")
def get_calendar_data(start_date: str, end_date: str, db: Session = Depends(get_db)):
    try:
        start = date.fromisoformat(start_date)
        end = date.fromisoformat(end_date)
    except ValueError:
        return {"error": "Invalid date format"}

    doctors = db.query(User).filter(User.role == "doctor").all()
    patients = db.query(Patient).all()
    slots = db.query(DoctorSlot).filter(DoctorSlot.date >= start, DoctorSlot.date <= end).all()

    docs_json = [{"id": d.id, "email": d.email, "full_name": d.full_name} for d in doctors]
    pats_json = [{"id": p.id, "first_name": p.first_name, "last_name": p.last_name,
                  "ohip_num": p.ohip_num, "ohip_ver": p.ohip_ver} for p in patients]

    slots_json = []
    for s in slots:
        appt_json = None
        if s.is_booked and s.appointment:
            a = s.appointment
            appt_json = {"id": a.id, "reason": a.reason, "status": a.status,
                         "video_link": a.video_link,
                         "patient_name": f"{a.patient.first_name} {a.patient.last_name}" if a.patient else f"Patient #{a.patient_id}",
                         "patient_id": a.patient_id}
        elif s.is_booked:
            appt_json = {"id": None, "reason": "Booked Slot", "status": "scheduled",
                         "patient_name": "Booked", "patient_id": None}
        slots_json.append({"id": s.id, "doctor_id": s.doctor_id, "date": s.date.isoformat(),
                           "start_time": s.start_time.strftime("%H:%M"),
                           "end_time": s.end_time.strftime("%H:%M"),
                           "is_booked": s.is_booked, "appointment": appt_json})

    return {"doctors": docs_json, "patients": pats_json, "slots": slots_json}
