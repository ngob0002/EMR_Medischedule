from sqlalchemy.orm import Session
from datetime import datetime, timedelta
from app.modules.schedule.models import Appointment
from app.modules.patient.models import Patient

def process_reminders(db: Session):
    # 1. Target Time Window (Strict 24h or "Next Day"?)
    # User said "24h logic". Realistically, clinics run this once a day for "Tomorrow".
    # Let's target: Appointments starting between Now+23h and Now+25h.
    
    now = datetime.now()
    window_start = now + timedelta(hours=23)
    window_end = now + timedelta(hours=25)
    
    # 2. Query
    appointments = db.query(Appointment).filter(
        Appointment.start_time >= window_start,
        Appointment.start_time <= window_end,
        Appointment.status != "cancelled",
        # Appointment.reminder_sent == False # Ideally we'd have this flag
    ).all()
    
    results = []
    
    for appt in appointments:
        patient = appt.patient
        if not patient: continue
        
        # 3. Simulate Send
        msg = f"Hello {patient.first_name}, reminder for your appointment tomorrow at {appt.start_time.strftime('%H:%M')}."
        
        # Mock Send
        channel = "SMS" if patient.phone else "Email"
        target = patient.phone or patient.email or "No Contact Info"
        
        print(f"[REMINDER] Sending {channel} to {target}: {msg}")
        
        results.append({
            "patient": f"{patient.first_name} {patient.last_name}",
            "time": appt.start_time,
            "channel": channel,
            "target": target,
            "status": "Sent"
        })
        
    return results
