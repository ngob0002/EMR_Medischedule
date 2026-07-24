from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, Date, Time
from sqlalchemy.orm import relationship
from app.db.session import Base
from datetime import datetime

class DoctorSlot(Base):
    __tablename__ = "doctor_slots"
    
    id = Column(Integer, primary_key=True, index=True)
    doctor_id = Column(Integer, ForeignKey("users.id")) # Which doctor
    
    date = Column(Date, nullable=False, index=True)
    start_time = Column(Time, nullable=False)
    end_time = Column(Time, nullable=False)
    
    is_booked = Column(Boolean, default=False)
    
    # Relationships
    doctor = relationship("User")
    appointment = relationship("Appointment", back_populates="slot", uselist=False)

class Appointment(Base):
    __tablename__ = "appointments"
    
    id = Column(Integer, primary_key=True, index=True)
    
    # Denormalized Time/Doc (So we don't lose it if Slot is deleted)
    doctor_id = Column(Integer, ForeignKey("users.id"))
    start_time = Column(DateTime) # Full datetime
    end_time = Column(DateTime)
    
    slot_id = Column(Integer, ForeignKey("doctor_slots.id"), nullable=True)
    patient_id = Column(Integer, ForeignKey("patients.id"))
    
    # Why are we seeing them?
    reason = Column(String, nullable=True)
    type = Column(String, default="Consult") # Consult, Follow-up, Procedure
    
    # Link to the Referral (Inbox Item) that caused this visit
    referral_id = Column(Integer, ForeignKey("inbox_items.id"), nullable=True)
    
    status = Column(String, default="scheduled") # scheduled, arrived, completed, no-show
    video_link = Column(String, nullable=True)
    
    # Relationships
    doctor = relationship("User")
    slot = relationship("DoctorSlot", back_populates="appointment")
    patient = relationship("Patient")
