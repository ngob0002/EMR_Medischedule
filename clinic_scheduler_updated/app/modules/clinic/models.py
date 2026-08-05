from sqlalchemy import Column, Integer, String

from app.db.session import Base


class Clinic(Base):
    """A participating practice. Staff and patients each belong to one home
    clinic; a patient's record is visible outside that clinic only through an
    active RecordAccessGrant (see app.modules.consent)."""

    __tablename__ = "clinics"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    city = Column(String, nullable=True)
