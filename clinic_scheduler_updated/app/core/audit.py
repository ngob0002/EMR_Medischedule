from sqlalchemy.orm import Session
from app.models.auth import AuditLog
from datetime import datetime

def create_audit_log(db: Session, user_id: int, action: str, details: str = None, patient_id: int = None):
    """
    Central function to create immutable audit logs.
    """
    try:
        # Append patient_id to details if provided, to avoid schema change for now
        final_details = details
        if patient_id:
            final_details = f"[Patient:{patient_id}] {details or ''}"
            
        log = AuditLog(
            user_id=user_id,
            action=action,
            details=final_details,
            timestamp=datetime.now(),
            target_resource=f"patient:{patient_id}" if patient_id else "system"
        )
        db.add(log)
        db.commit()
    except Exception as e:
        print(f"CRITICAL: Failed to write audit log! {e}")
        # In production this should raise an alarm
