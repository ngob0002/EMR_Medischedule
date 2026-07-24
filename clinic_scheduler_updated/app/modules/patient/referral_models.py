from sqlalchemy import Column, Integer, String, Date, DateTime, Boolean
from app.db.session import Base
from datetime import datetime

class ReferringProvider(Base):
    __tablename__ = "referring_providers"
    
    id = Column(Integer, primary_key=True, index=True)
    
    # Provider Details
    first_name = Column(String, nullable=False)
    last_name = Column(String, nullable=False)
    billing_num = Column(String, unique=True, index=True, nullable=True) # OHIP Billing #
    cpso_num = Column(String, nullable=True) # College ID
    
    # Practice Info
    practice_name = Column(String, nullable=True)
    address = Column(String, nullable=True)
    city = Column(String, nullable=True)
    phone = Column(String, nullable=True)
    fax = Column(String, nullable=True)
    email = Column(String, nullable=True)
    
    created_at = Column(DateTime, default=datetime.utcnow)
