from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, Text
from sqlalchemy.orm import relationship
from app.db.session import Base
from datetime import datetime

class NotificationLog(Base):
    __tablename__ = "notification_logs"

    id = Column(Integer, primary_key=True, index=True)
    patient_id = Column(Integer, ForeignKey("patients.id"))
    appointment_id = Column(Integer, ForeignKey("appointments.id"), nullable=True)
    type = Column(String) # sms, email
    status = Column(String) # queued, sent, delivered, read, failed
    message_sid = Column(String, nullable=True) # Twilio SID or Email ID
    content = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    patient = relationship("Patient")

class SecureMessage(Base):
    __tablename__ = "secure_messages"
    
    id = Column(Integer, primary_key=True, index=True)
    sender_role = Column(String, nullable=False) # 'patient', 'doctor', 'admin'
    sender_id = Column(Integer, nullable=False)
    sender_name = Column(String, nullable=False)
    
    recipient_patient_id = Column(Integer, ForeignKey("patients.id"), nullable=True)
    recipient_staff_role = Column(String, nullable=True)
    
    subject = Column(String, nullable=False)
    body = Column(Text, nullable=False)
    
    is_read = Column(Boolean, default=False)
    thread_id = Column(String, index=True, nullable=True)
    file_path = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    patient = relationship("Patient")
