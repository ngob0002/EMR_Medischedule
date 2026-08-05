"""
Patient charts.

Access change: every route now requires an authenticated clinical user
(doctor/nurse/admin). Previously `role` arrived as a query parameter, so
anyone could read any chart by hitting /chart/1 and appending ?role=doctor.
The audit log now records the *real* signed-in user instead of a hardcoded
"user 1", which is the whole point of the PHIPA trail. Signing a note is
limited to providers.
"""
from datetime import datetime

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from starlette.responses import RedirectResponse

from app.core.audit import create_audit_log
from app.core.deps import get_current_user, require_clinical
from app.db.session import get_db
from app.models.auth import User
from app.modules.chart import models
from app.modules.clinic.models import Clinic
from app.modules.consent.access import resolve_chart_access
from app.modules.inbox.models import InboxItem
from app.modules.patient.models import Patient
from app.modules.patient.validator import validate_ohip

router = APIRouter(prefix="/chart", tags=["Chart"], dependencies=[Depends(require_clinical)])
templates = Jinja2Templates(directory="app/templates")


@router.get("/search")
def search_charts(request: Request, query: str = "", user: User = Depends(get_current_user),
                  db: Session = Depends(get_db)):
    # Free-text search is scoped to the user's own clinic (plus unassigned
    # legacy records) so it can't be used to browse other clinics' rosters.
    # A patient registered elsewhere is only found by an exact OHIP number,
    # via the "Look up another clinic's patient" panel below.
    patients_query = db.query(Patient)
    if user.clinic_id is not None:
        patients_query = patients_query.filter(
            (Patient.home_clinic_id == user.clinic_id) | (Patient.home_clinic_id.is_(None))
        )
    if query:
        from sqlalchemy import String, cast
        q = f"%{query}%"
        patients_query = patients_query.filter(
            (Patient.first_name.ilike(q))
            | (Patient.last_name.ilike(q))
            | (Patient.ohip_num.ilike(q))
            | (Patient.chart_number.ilike(q))
            | (Patient.email.ilike(q))
            | (Patient.phone.ilike(q))
            | (cast(Patient.dob, String).ilike(q))
        )
    patients = patients_query.limit(50).all()

    return templates.TemplateResponse(request, "chart/search.html", {
        "request": request, "role": user.role, "query": query, "patients": patients,
    })


@router.get("/lookup-external")
def lookup_external(ohip: str, user: User = Depends(get_current_user),
                    db: Session = Depends(get_db)):
    """Exact-match OHIP lookup across all clinics, for requesting access to a
    chart the user's own clinic doesn't own. Returns identity only, never
    chart contents."""
    patient = db.query(Patient).filter(Patient.ohip_num == ohip.strip().upper()).first()
    if not patient:
        return {"found": False}

    clinic = db.query(Clinic).filter(Clinic.id == patient.home_clinic_id).first() if patient.home_clinic_id else None
    same_clinic = user.clinic_id is None or patient.home_clinic_id is None or user.clinic_id == patient.home_clinic_id
    return {
        "found": True,
        "patient_id": patient.id,
        "name": f"{patient.last_name}, {patient.first_name}",
        "dob": patient.dob.isoformat() if patient.dob else None,
        "home_clinic": clinic.name if clinic else "Unassigned",
        "same_clinic": same_clinic,
    }


@router.get("/{id}")
def view_chart(id: int, request: Request, user: User = Depends(get_current_user),
               db: Session = Depends(get_db)):
    patient = db.query(Patient).filter(Patient.id == id).first()
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")

    access = resolve_chart_access(db, user, patient)
    if not access.allowed:
        home_clinic = db.query(Clinic).filter(Clinic.id == patient.home_clinic_id).first()
        return templates.TemplateResponse(request, "chart/request_access.html", {
            "request": request, "patient": patient, "role": user.role,
            "home_clinic": home_clinic, "pending_request": access.pending_request,
        })

    if access.grant:
        create_audit_log(db, user_id=user.id, action="VIEW_CHART_CROSS_CLINIC",
                         details=f"Opened chart via consent grant {access.grant.id} "
                                 f"[role: {user.role}, clinic: {user.clinic_id}]", patient_id=id)
    else:
        # Audit with the actual user who opened the chart.
        create_audit_log(db, user_id=user.id, action="VIEW_CHART",
                         details=f"Opened chart [role: {user.role}]", patient_id=id)

    referral = (db.query(InboxItem)
                .filter(InboxItem.patient_id == id)
                .order_by(InboxItem.received_at.desc()).first())
    notes = (db.query(models.ClinicalNote)
             .filter(models.ClinicalNote.patient_id == id)
             .order_by(models.ClinicalNote.date.desc()).all())

    ohip_val = (validate_ohip(patient.ohip_num, patient.ohip_ver)
                if patient.ohip_num else {"valid": False, "reason": "No health card number"})

    return templates.TemplateResponse(request, "chart/summary.html", {
        "request": request, "patient": patient, "referral": referral,
        "notes": notes, "ohip_validation": ohip_val, "role": user.role,
        "cross_clinic_grant": access.grant,
    })


@router.post("/{id}/note")
def save_note(
    id: int,
    request: Request,
    subjective: str = Form(""),
    objective: str = Form(""),
    assessment: str = Form(""),
    plan: str = Form(""),
    action: str = Form(...),  # "draft" or "sign"
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    signing = action == "sign"

    # Only providers may sign (and therefore bill). Nurses/admins can draft.
    if signing and user.role != "doctor":
        raise HTTPException(status_code=403, detail="Only providers can sign and bill a note.")

    note = models.ClinicalNote(
        patient_id=id, author_id=user.id,
        subjective=subjective, objective=objective,
        assessment=assessment, plan=plan,
        is_signed=1 if signing else 0, date=datetime.utcnow(),
    )
    db.add(note)
    db.commit()

    create_audit_log(db, user_id=user.id,
                     action="NOTE_SIGNED" if signing else "NOTE_DRAFTED",
                     details=f"Note {note.id}", patient_id=id)

    if signing:
        _auto_bill(db, note, patient_id=id, author_id=user.id)

    return RedirectResponse(url=f"/chart/{id}", status_code=303)


def _auto_bill(db: Session, note, patient_id: int, author_id: int):
    """Generate a default OHIP claim when a note is signed. The code/fee are
    hardcoded here for now — pull these from a fee-schedule table before real use."""
    from app.modules.billing import models as bill_models

    if db.query(bill_models.Bill).filter(bill_models.Bill.note_id == note.id).first():
        return  # already billed

    bill = bill_models.Bill(
        patient_id=patient_id, note_id=note.id, author_id=author_id,
        date_of_service=datetime.utcnow(), status="ready", total_amount=77.20,
    )
    db.add(bill)
    db.commit()
    db.add(bill_models.BillItem(bill_id=bill.id, code="A005", amount=77.20))
    db.commit()


@router.get("/print/{note_id}")
def print_note(note_id: int, request: Request, user: User = Depends(get_current_user),
               db: Session = Depends(get_db)):
    note = db.query(models.ClinicalNote).filter(models.ClinicalNote.id == note_id).first()
    if not note:
        raise HTTPException(status_code=404, detail="Note not found")

    create_audit_log(db, user_id=user.id, action="PRINT_NOTE",
                     details=f"Note {note_id}", patient_id=note.patient_id)

    return templates.TemplateResponse(request, "chart/print_note.html", {
        "request": request, "note": note, "patient": note.patient, "author": note.author,
    })


@router.post("/fax")
def send_fax(note_id: int = Form(...), recipient: str = Form("Referring Doctor"),
             user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    note = db.query(models.ClinicalNote).filter(models.ClinicalNote.id == note_id).first()
    if not note:
        raise HTTPException(status_code=404, detail="Note not found")

    # In production: render the note to PDF and hand off to a fax API
    # (SRFax / RingCentral) as a background task — never block the request.
    create_audit_log(db, user_id=user.id, action="FAX_SENT",
                     details=f"Faxed note {note_id} to {recipient}", patient_id=note.patient_id)

    return {"status": "sent", "recipient": recipient, "timestamp": datetime.utcnow().isoformat()}
