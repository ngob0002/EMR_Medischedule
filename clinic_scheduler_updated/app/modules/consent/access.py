"""Cross-clinic chart access resolution, shared by the chart and consent routers."""
from dataclasses import dataclass
from typing import Optional

from sqlalchemy.orm import Session

from app.models.auth import User
from app.modules.consent.models import GrantStatus, RecordAccessGrant
from app.modules.patient.models import Patient


@dataclass
class ChartAccess:
    allowed: bool
    same_clinic: bool
    grant: Optional[RecordAccessGrant] = None       # the active grant that permitted access
    pending_request: Optional[RecordAccessGrant] = None  # an existing pending request, if any


def resolve_chart_access(db: Session, user: User, patient: Patient) -> ChartAccess:
    same_clinic = user.clinic_id is None or patient.home_clinic_id is None or user.clinic_id == patient.home_clinic_id
    if same_clinic:
        return ChartAccess(allowed=True, same_clinic=True)

    grants = (
        db.query(RecordAccessGrant)
        .filter(
            RecordAccessGrant.patient_id == patient.id,
            RecordAccessGrant.clinic_id == user.clinic_id,
        )
        .order_by(RecordAccessGrant.created_at.desc())
        .all()
    )

    active = next((g for g in grants if g.is_active), None)
    if active:
        return ChartAccess(allowed=True, same_clinic=False, grant=active)

    pending = next((g for g in grants if g.status == GrantStatus.PENDING), None)
    return ChartAccess(allowed=False, same_clinic=False, pending_request=pending)
