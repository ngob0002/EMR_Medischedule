from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from app.db.session import Base


class GrantStatus:
    PENDING = "pending"
    ACTIVE = "active"
    DENIED = "denied"
    REVOKED = "revoked"


class RecordAccessGrant(Base):
    """Cross-clinic consent: lets clinic_id view a patient's chart from
    another clinic. Created as PENDING by a clinician's access request, then
    decided by the patient (ACTIVE/DENIED) through the portal, or later
    REVOKED by the patient. A patient's own home clinic never needs one."""

    __tablename__ = "record_access_grants"

    id = Column(Integer, primary_key=True, index=True)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=False)
    clinic_id = Column(Integer, ForeignKey("clinics.id"), nullable=False)
    requested_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)

    status = Column(String, default=GrantStatus.PENDING, nullable=False)
    reason = Column(Text, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)
    decided_at = Column(DateTime, nullable=True)
    expires_at = Column(DateTime, nullable=True)

    patient = relationship("Patient")
    clinic = relationship("Clinic")
    requested_by = relationship("User")

    @property
    def is_active(self) -> bool:
        if self.status != GrantStatus.ACTIVE:
            return False
        return self.expires_at is None or self.expires_at > datetime.utcnow()
