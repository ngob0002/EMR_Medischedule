"""
Telehealth rooms.

Both staff and the patient on the appointment can join, so this can't be a
staff-only route. Access is checked per appointment: staff get in; a patient
gets in only for their own appointment. Anyone else is redirected to sign in.
"""
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.core import security
from app.core.deps import AuthRequired, PATIENT_COOKIE, STAFF_COOKIE
from app.db.session import get_db
from app.models.auth import User
from app.modules.patient.models import Patient
from app.modules.schedule import models as schedule_models

router = APIRouter(prefix="/video", tags=["video"])
templates = Jinja2Templates(directory="app/templates")


def _resolve_participant(request: Request, appt, db: Session):
    """Return (role, display_name) for whoever is allowed into this room, or raise."""
    staff_token = request.cookies.get(STAFF_COOKIE)
    staff_payload = security.read_session_token(staff_token, "staff") if staff_token else None
    if staff_payload:
        user = db.query(User).filter(User.id == staff_payload["sub"]).first()
        if user:
            name = appt.doctor.full_name if appt.doctor else "Clinician"
            return user.role, name

    patient_token = request.cookies.get(PATIENT_COOKIE)
    patient_payload = security.read_session_token(patient_token, "patient") if patient_token else None
    if patient_payload and patient_payload["sub"] == appt.patient_id:
        patient = db.query(Patient).filter(Patient.id == appt.patient_id).first()
        name = f"{patient.first_name} {patient.last_name}" if patient else "Patient"
        return "patient", name

    # Signed in as the wrong patient, or not signed in at all.
    raise AuthRequired(login_url="/portal/login")


@router.get("/{appointment_id}")
def enter_video_room(request: Request, appointment_id: int, db: Session = Depends(get_db)):
    appt = (db.query(schedule_models.Appointment)
            .filter(schedule_models.Appointment.id == appointment_id).first())
    if not appt:
        raise HTTPException(status_code=404, detail="Appointment not found")

    role, display_name = _resolve_participant(request, appt, db)

    if not appt.video_link:
        appt.video_link = f"https://meet.jit.si/MediSchedule-{uuid.uuid4()}"
        db.add(appt)
        db.commit()
        db.refresh(appt)

    room_name = appt.video_link.split("/")[-1]
    return templates.TemplateResponse(request, "video_room.html", {
        "request": request, "room_name": room_name,
        "display_name": display_name, "appointment_id": appointment_id,
    })
