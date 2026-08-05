from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, Enum
from sqlalchemy.orm import relationship
from app.db.session import Base
from datetime import datetime
import enum

class UserRole(str, enum.Enum):
    ADMIN = "admin"      # Clinic Admin (Referrals, Billing)
    DOCTOR = "doctor"    # Provider (Charts, My Box)
    NURSE = "nurse"      # Staff (Vitals, Triage)
    PATIENT = "patient"  # Portal User

class User(Base):
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    full_name = Column(String, nullable=False)
    role = Column(String, default=UserRole.PATIENT)
    is_active = Column(Boolean, default=True)

    # Profile Details
    license_number = Column(String, nullable=True) # For Doctors (CPSO #)
    avatar_url = Column(String, nullable=True)

    # Home clinic. Null means "unscoped" (legacy/demo accounts) and keeps
    # full chart access everywhere, matching pre-multi-clinic behaviour.
    clinic_id = Column(Integer, ForeignKey("clinics.id"), nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)

class AuditLog(Base):
    """
    PHIPA Requirement: Track WHO accessed WHAT and WHEN.
    """
    __tablename__ = "audit_logs"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    action = Column(String, nullable=False) # VIEW_CHART, EDIT_NOTE, EXPORT_DATA
    target_resource = Column(String, nullable=False) # e.g., "Patient: 123"
    details = Column(String, nullable=True)
    ip_address = Column(String, nullable=True)
    timestamp = Column(DateTime, default=datetime.utcnow)
    
    user = relationship("User")
