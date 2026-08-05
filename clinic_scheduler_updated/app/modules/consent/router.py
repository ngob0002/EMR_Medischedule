"""Cross-clinic consent: a clinician requests access to a chart owned by
another clinic; the patient (or in this MVP, that pending request itself)
is decided from the patient portal at /portal/sharing."""
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, Form, HTTPException
from sqlalchemy.orm import Session
from starlette.responses import RedirectResponse

from app.core.audit import create_audit_log
from app.core.deps import get_current_patient, require_clinical
from app.db.session import get_db
from app.models.auth import User
from app.modules.consent.models import GrantStatus, RecordAccessGrant
from app.modules.patient.models import Patient

GRANT_LIFETIME_DAYS = 90

router = APIRouter(prefix="/consent", tags=["Consent"])


@router.post("/request/{patient_id}")
def request_access(
    patient_id: int,
    reason: str = Form(""),
    user: User = Depends(require_clinical),
    db: Session = Depends(get_db),
):
    patient = db.query(Patient).filter(Patient.id == patient_id).first()
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")
    if user.clinic_id is None:
        raise HTTPException(status_code=400, detail="Your account has no clinic assigned.")

    existing = (
        db.query(RecordAccessGrant)
        .filter(
            RecordAccessGrant.patient_id == patient_id,
            RecordAccessGrant.clinic_id == user.clinic_id,
            RecordAccessGrant.status == GrantStatus.PENDING,
        )
        .first()
    )
    if not existing:
        grant = RecordAccessGrant(
            patient_id=patient_id, clinic_id=user.clinic_id, requested_by_id=user.id,
            reason=reason.strip() or None, status=GrantStatus.PENDING,
        )
        db.add(grant)
        db.commit()
        create_audit_log(db, user_id=user.id, action="ACCESS_REQUESTED",
                         details=f"Requested access on behalf of clinic {user.clinic_id}",
                         patient_id=patient_id)

    return RedirectResponse(url=f"/chart/{patient_id}", status_code=303)


# --- Patient-side decisions ---------------------------------------------------

def _own_grant(db: Session, grant_id: int, patient: Patient) -> RecordAccessGrant:
    grant = db.query(RecordAccessGrant).filter(RecordAccessGrant.id == grant_id).first()
    if not grant or grant.patient_id != patient.id:
        raise HTTPException(status_code=404, detail="Request not found")
    return grant


@router.post("/{grant_id}/approve")
def approve_grant(grant_id: int, patient: Patient = Depends(get_current_patient),
                  db: Session = Depends(get_db)):
    grant = _own_grant(db, grant_id, patient)
    grant.status = GrantStatus.ACTIVE
    grant.decided_at = datetime.utcnow()
    grant.expires_at = datetime.utcnow() + timedelta(days=GRANT_LIFETIME_DAYS)
    db.commit()

    create_audit_log(db, user_id=None, action="ACCESS_APPROVED",
                     details=f"Patient approved access for clinic {grant.clinic_id}",
                     patient_id=patient.id)
    return RedirectResponse(url="/portal/sharing", status_code=303)


@router.post("/{grant_id}/deny")
def deny_grant(grant_id: int, patient: Patient = Depends(get_current_patient),
               db: Session = Depends(get_db)):
    grant = _own_grant(db, grant_id, patient)
    grant.status = GrantStatus.DENIED
    grant.decided_at = datetime.utcnow()
    db.commit()

    create_audit_log(db, user_id=None, action="ACCESS_DENIED",
                     details=f"Patient denied access for clinic {grant.clinic_id}",
                     patient_id=patient.id)
    return RedirectResponse(url="/portal/sharing", status_code=303)


@router.post("/{grant_id}/revoke")
def revoke_grant(grant_id: int, patient: Patient = Depends(get_current_patient),
                 db: Session = Depends(get_db)):
    grant = _own_grant(db, grant_id, patient)
    grant.status = GrantStatus.REVOKED
    grant.decided_at = datetime.utcnow()
    db.commit()

    create_audit_log(db, user_id=None, action="ACCESS_REVOKED",
                     details=f"Patient revoked access for clinic {grant.clinic_id}",
                     patient_id=patient.id)
    return RedirectResponse(url="/portal/sharing", status_code=303)
