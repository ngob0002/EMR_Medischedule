from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, Enum
from sqlalchemy.orm import relationship
from app.db.session import Base
from datetime import datetime
import enum

class TriageStatus(str, enum.Enum):
    NEW = "new"
    REVIEWING = "reviewing"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    BOOKED = "booked"

class InboxItemType(str, enum.Enum):
    FAX = "fax"
    LAB = "lab"
    MESSAGE = "message"

class InboxItem(Base):
    __tablename__ = "inbox_items"
    
    id = Column(Integer, primary_key=True, index=True)
    type = Column(String, nullable=False) # fax, lab, etc
    
    # Metadata
    sender = Column(String, nullable=True) # e.g. "Dr. House Fax"
    received_at = Column(DateTime, default=datetime.utcnow)
    
    # Content
    file_path = Column(String, nullable=True) # PDF location
    page_count = Column(Integer, default=1)
    
    # Workflow
    status = Column(String, default=TriageStatus.NEW)
    assigned_to_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    
    # Link to Patient (After Triage)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=True)
    
    # PHIPA: Who last touched it?
    last_updated_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    assigned_user = relationship("User", foreign_keys=[assigned_to_user_id])
