from datetime import date, datetime, time, timedelta

from fastapi import APIRouter, Depends, Form, Request
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from starlette.responses import RedirectResponse

from app.core.audit import create_audit_log
from app.core.deps import get_current_user, require_clinical
from app.db.session import get_db
from app.models.auth import User, UserRole
from app.modules.inbox.models import InboxItem, TriageStatus
from app.modules.schedule import models

# Front desk, nurses and providers all touch the schedule.
router = APIRouter(prefix="/schedule", tags=["Schedule"], dependencies=[Depends(require_clinical)])
templates = Jinja2Templates(directory="app/templates")


@router.get("/")
def view_day_schedule(request: Request, user: User = Depends(get_current_user),
                      db: Session = Depends(get_db)):
    today = date.today()
    slots = (db.query(models.DoctorSlot)
             .filter(models.DoctorSlot.date == today)
             .order_by(models.DoctorSlot.start_time).all())
    doctors = db.query(User).filter(User.role == UserRole.DOCTOR.value).all()

    grid = {d.id: [] for d in doctors}
    for s in slots:
        if s.doctor_id in grid:
            grid[s.doctor_id].append(s)

    return templates.TemplateResponse(request, "schedule/day_view.html", {
        "request": request, "grid": grid, "doctors": doctors,
        "today": datetime.now(), "role": user.role,
    })


@router.post("/generate")
def generate_slots(db: Session = Depends(get_db)):
    from app.core.security import hash_password

    doctors = db.query(User).filter(User.role == UserRole.DOCTOR.value).all()
    if not doctors:
        doc = User(email="dr@clinic.com", full_name="Dr. House",
                   role=UserRole.DOCTOR.value, hashed_password=hash_password("changeme"))
        db.add(doc)
        db.commit()
        doctors = [doc]

    for doc in doctors:
        current_dt = datetime.combine(date.today(), time(9, 0))
        end_dt = datetime.combine(date.today(), time(17, 0))
        while current_dt < end_dt:
            db.add(models.DoctorSlot(
                doctor_id=doc.id, date=date.today(),
                start_time=current_dt.time(),
                end_time=(current_dt + timedelta(minutes=30)).time(),
            ))
            current_dt += timedelta(minutes=30)

    db.commit()
    return RedirectResponse(url="/schedule", status_code=303)


@router.post("/book")
def book_slot(slot_id: int = Form(...), patient_id: int = Form(...),
              reason: str = Form("Initial Consult"), referral_id: str = Form(None),
              user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    slot = db.query(models.DoctorSlot).filter(models.DoctorSlot.id == slot_id).first()
    if not slot:
        return {"error": "Slot not found"}
    if slot.is_booked:
        return {"error": "Already booked"}

    slot.is_booked = True
    ref_id = None
    if referral_id and referral_id.strip():
        try:
            ref_id = int(referral_id)
        except ValueError:
            pass

    appt = models.Appointment(
        slot_id=slot_id, patient_id=patient_id, doctor_id=slot.doctor_id,
        start_time=datetime.combine(slot.date, slot.start_time),
        end_time=datetime.combine(slot.date, slot.end_time),
        reason=reason, referral_id=ref_id, status="scheduled",
    )
    db.add(appt)
    if ref_id:
        ref = db.query(InboxItem).filter(InboxItem.id == ref_id).first()
        if ref:
            ref.status = TriageStatus.BOOKED.value
    db.commit()

    create_audit_log(db, user_id=user.id, action="APPT_BOOKED",
                     details=f"Slot {slot_id}", patient_id=patient_id)
    return RedirectResponse(url="/schedule", status_code=303)


@router.post("/status/{appointment_id}")
def update_status(appointment_id: int, status: str = Form(...),
                  user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    appt = db.query(models.Appointment).filter(models.Appointment.id == appointment_id).first()
    if not appt:
        return {"error": "Appointment not found"}

    old_status = appt.status
    appt.status = status
    db.commit()

    create_audit_log(db, user_id=user.id, action="UPDATE_APPT_STATUS",
                     details=f"{old_status} -> {status}", patient_id=appt.patient_id)
    return {"status": "success", "appointment_id": appointment_id, "new_status": status}


@router.post("/reminders/run")
def run_manual_reminders(db: Session = Depends(get_db)):
    from app.modules.schedule.reminders import process_reminders
    results = process_reminders(db)
    return {"status": "success", "processed": len(results), "details": results}
