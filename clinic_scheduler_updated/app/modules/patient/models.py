from sqlalchemy import Column, Integer, String, Date, DateTime, ForeignKey
from app.db.session import Base
from datetime import datetime

class Patient(Base):
    __tablename__ = "patients"
    
    id = Column(Integer, primary_key=True, index=True)
    
    # Core ID
    ohip_num = Column(String, unique=True, index=True, nullable=True)
    ohip_ver = Column(String, nullable=True)
    chart_number = Column(String, unique=True, index=True, nullable=True)
    
    # Demographics
    first_name = Column(String, nullable=False)
    last_name = Column(String, nullable=False)
    dob = Column(Date, nullable=True)
    gender = Column(String, nullable=True)
    
    # Contact
    phone = Column(String, nullable=True)
    email = Column(String, nullable=True)
    address = Column(String, nullable=True)

    @property
    def formatted_chart_number(self):
        if self.chart_number:
            return self.chart_number
        year = self.created_at.year if self.created_at else 2026
        return f"CH-{year}-{self.id:04d}"

    
    # Care Team
    primary_care_provider = Column(String, nullable=True) # Text name for GP (Legacy)

    # Structured Referral Link
    referring_provider_id = Column(Integer, ForeignKey("referring_providers.id"), nullable=True)

    # The clinic that owns this chart. Null means unscoped/legacy: visible to
    # any clinical user everywhere, same as before multi-clinic support.
    # Other clinics need an active RecordAccessGrant (app.modules.consent) to view it.
    home_clinic_id = Column(Integer, ForeignKey("clinics.id"), nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)
