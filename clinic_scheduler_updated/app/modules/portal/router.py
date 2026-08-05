"""
Patient portal.

Auth change: the session is now a *signed* token (portal_session cookie),
not a raw patient id. Previously the cookie held the patient's primary key
in plaintext, so editing it to any integer impersonated that patient. The
signed token can't be forged without SECRET_KEY.

Note on the login factor: OHIP number + DOB is a weak credential (both sit
on documents the patient carries). Treat this as a starting point and add a
second factor (email/SMS one-time code) before this faces real patients.
"""
from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, Form, Request
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from starlette.responses import RedirectResponse

from app.core import security
from app.core.audit import create_audit_log
from app.core.deps import (PATIENT_COOKIE, clear_session_cookie,
                           get_current_patient, set_session_cookie)
from app.db.session import get_db
from app.modules.clinic.models import Clinic
from app.modules.consent.models import GrantStatus, RecordAccessGrant
from app.modules.patient.models import Patient

router = APIRouter(prefix="/portal", tags=["Patient Portal"])
templates = Jinja2Templates(directory="app/templates")


@router.get("/login")
def login_page(request: Request):
    return templates.TemplateResponse(request, "portal/login.html", {"request": request})


@router.post("/login")
def login_action(
    request: Request,
    ohip: str = Form(...),
    dob: str = Form(...),
    db: Session = Depends(get_db),
):
    ohip_clean = ohip.strip().upper()
    try:
        dob_date = datetime.strptime(dob, "%Y-%m-%d").date()
    except ValueError:
        return templates.TemplateResponse(
            request, "portal/login.html",
            {"request": request, "error": "Enter your date of birth as YYYY-MM-DD."},
        )

    patient = db.query(Patient).filter(
        Patient.ohip_num == ohip_clean,
        Patient.dob == dob_date,
    ).first()

    if not patient:
        return templates.TemplateResponse(
            request, "portal/login.html",
            {"request": request, "error": "We couldn't match those details."},
            status_code=401,
        )

    token = security.create_session_token(patient.id, role="patient", kind="patient")
    response = RedirectResponse(url="/portal/dashboard", status_code=303)
    set_session_cookie(response, PATIENT_COOKIE, token)

    create_audit_log(db, user_id=None, action="PATIENT_LOGIN",
                     details="Patient portal access", patient_id=patient.id)
    return response


@router.get("/dashboard")
def view_dashboard(request: Request, patient: Patient = Depends(get_current_patient),
                   db: Session = Depends(get_db)):
    from app.modules.schedule.models import Appointment
    appointments = db.query(Appointment).filter(
        Appointment.patient_id == patient.id,
        Appointment.status != "cancelled",
    ).order_by(Appointment.start_time).all()

    return templates.TemplateResponse(request, "portal/dashboard.html", {
        "request": request,
        "patient": patient,
        "appointments": appointments,
        "role": "patient",
    })


@router.get("/book")
def view_booking(request: Request, patient: Patient = Depends(get_current_patient),
                 db: Session = Depends(get_db)):
    from app.modules.schedule.models import DoctorSlot

    today = date.today()
    end_date = today + timedelta(days=7)

    # Filter on the date column (a real Date). The old code compared the Time
    # column start_time against a datetime, which never matched correctly.
    slots = db.query(DoctorSlot).filter(
        DoctorSlot.is_booked == False,  # noqa: E712
        DoctorSlot.date >= today,
        DoctorSlot.date <= end_date,
    ).order_by(DoctorSlot.date, DoctorSlot.start_time).all()

    grid = {}
    for slot in slots:
        grid.setdefault(slot.doctor_id, []).append(slot)

    return templates.TemplateResponse(request, "portal/book.html", {
        "request": request,
        "grid": grid,
        "role": "patient",
    })


@router.post("/book")
def process_booking(slot_id: int = Form(...), patient: Patient = Depends(get_current_patient),
                    db: Session = Depends(get_db)):
    from app.modules.schedule.models import Appointment, DoctorSlot

    slot = db.query(DoctorSlot).filter(DoctorSlot.id == slot_id).first()
    if not slot or slot.is_booked:
        return templates.TemplateResponse(
            None, "portal/book.html",
            {"request": None, "grid": {}, "role": "patient",
             "error": "That time was just taken. Please pick another."},
        )

    slot.is_booked = True
    # Build full datetimes from the slot's date + times (the appointment stores
    # datetimes, the slot stores a date and two times).
    appt = Appointment(
        doctor_id=slot.doctor_id,
        patient_id=patient.id,
        slot_id=slot_id,
        start_time=datetime.combine(slot.date, slot.start_time),
        end_time=datetime.combine(slot.date, slot.end_time),
        reason="Online booking",
        status="scheduled",
    )
    db.add(appt)
    db.commit()

    create_audit_log(db, user_id=None, action="PATIENT_BOOKED",
                     details=f"Booked slot {slot_id}", patient_id=patient.id)
    return RedirectResponse(url="/portal/dashboard", status_code=303)


@router.get("/sharing")
def view_sharing(request: Request, patient: Patient = Depends(get_current_patient),
                 db: Session = Depends(get_db)):
    grants = (db.query(RecordAccessGrant)
              .filter(RecordAccessGrant.patient_id == patient.id)
              .order_by(RecordAccessGrant.created_at.desc()).all())

    clinics = {c.id: c for c in db.query(Clinic).all()}
    home_clinic = clinics.get(patient.home_clinic_id)

    pending = [g for g in grants if g.status == GrantStatus.PENDING]
    active = [g for g in grants if g.is_active]
    history = [g for g in grants if g not in pending and g not in active]

    return templates.TemplateResponse(request, "portal/sharing.html", {
        "request": request, "patient": patient, "role": "patient",
        "home_clinic": home_clinic, "clinics": clinics,
        "pending": pending, "active": active, "history": history,
    })


@router.get("/logout")
def logout():
    response = RedirectResponse(url="/portal/login", status_code=303)
    clear_session_cookie(response, PATIENT_COOKIE)
    return response


@router.get("/verify-hcn")
def verify_hcn_eligibility(hcn: str, ver: str = None):
    from app.modules.patient.validator import validate_ohip
    return validate_ohip(hcn, ver)
