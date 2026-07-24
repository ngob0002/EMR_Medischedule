from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey, Date
from sqlalchemy.orm import relationship
from app.db.session import Base
from datetime import datetime

class ServiceCode(Base):
    __tablename__ = "service_codes"
    id = Column(Integer, primary_key=True)
    code = Column(String, unique=True, index=True) # e.g. A005
    description = Column(String)
    price = Column(Float) # OHIP dollar amount

class Bill(Base):
    __tablename__ = "bills"
    
    id = Column(Integer, primary_key=True, index=True)
    patient_id = Column(Integer, ForeignKey("patients.id"))
    note_id = Column(Integer, ForeignKey("clinical_notes.id"), nullable=True)
    author_id = Column(Integer, ForeignKey("users.id"))
    
    date_of_service = Column(Date, default=datetime.utcnow)
    status = Column(String, default="draft") # draft, ready, submitted, paid, rejected
    total_amount = Column(Float, default=0.0)
    
    patient = relationship("Patient")
    note = relationship("ClinicalNote")
    items = relationship("BillItem", back_populates="bill")

class BillItem(Base):
    __tablename__ = "bill_items"
    id = Column(Integer, primary_key=True)
    bill_id = Column(Integer, ForeignKey("bills.id"))
    code = Column(String) # A005
    amount = Column(Float)
    
    bill = relationship("Bill", back_populates="items")
