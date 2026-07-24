from fastapi import APIRouter, Depends, Request, Form, File, UploadFile
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.core.deps import require_clinical
from app.modules.communication import models
from datetime import datetime
import os
import shutil
import uuid

router = APIRouter(
    prefix="/messages",
    tags=["communication"],
    dependencies=[Depends(require_clinical)],
)

templates = Jinja2Templates(directory="app/templates")

UPLOAD_DIR = "app/static/uploads/secure_messages"
os.makedirs(UPLOAD_DIR, exist_ok=True)

def save_uploaded_file(file: UploadFile) -> str:
    filename = f"{datetime.utcnow().strftime('%Y%m%d%H%M%S')}_{file.filename}"
    filepath = os.path.join(UPLOAD_DIR, filename)
    with open(filepath, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    # Return web path
    return f"/static/uploads/secure_messages/{filename}"

@router.get("")
@router.get("/")
def messages_dashboard(request: Request, db: Session = Depends(get_db)):
    # Populate mock messages if empty
    if db.query(models.SecureMessage).count() == 0:
        from app.modules.patient.models import Patient
        joseph = db.query(Patient).filter(Patient.last_name.like("%Webb%")).first()
        alice = db.query(Patient).filter(Patient.last_name.like("%Wonderland%")).first()
        
        joseph_id = joseph.id if joseph else 1
        alice_id = alice.id if alice else 2
        
        msg1 = models.SecureMessage(
            sender_role="patient",
            sender_id=joseph_id,
            sender_name="Joseph Webb",
            recipient_patient_id=joseph_id,
            subject="Appointment Question",
            body="I was wondering if I need to fast before my blood work next Tuesday?",
            thread_id="thread-joseph-1",
            created_at=datetime.utcnow()
        )
        msg2 = models.SecureMessage(
            sender_role="patient",
            sender_id=alice_id,
            sender_name="Alice Wonderland",
            recipient_patient_id=alice_id,
            subject="Prescription Renewal",
            body="I need to renew my prescription for Claritin.",
            thread_id="thread-alice-1",
            created_at=datetime.utcnow()
        )
        db.add(msg1)
        db.add(msg2)
        db.commit()

    return templates.TemplateResponse(request, "messages.html", {"request": request})

@router.get("/threads")
def list_threads(request: Request, db: Session = Depends(get_db)):
    from sqlalchemy import func
    subq = db.query(
        models.SecureMessage.thread_id,
        func.max(models.SecureMessage.id).label("max_id")
    ).group_by(models.SecureMessage.thread_id).subquery()
    
    threads = db.query(models.SecureMessage).join(
        subq, models.SecureMessage.id == subq.c.max_id
    ).order_by(models.SecureMessage.created_at.desc()).all()
    
    data = []
    for t in threads:
        # friendly date calculation
        time_str = t.created_at.strftime("%I:%M %p") if t.created_at.date() == datetime.utcnow().date() else t.created_at.strftime("%b %d")
        data.append({
            "thread_id": t.thread_id,
            "sender_name": t.sender_name,
            "subject": t.subject,
            "body": t.body,
            "file_path": t.file_path,
            "time": time_str,
            "is_read": t.is_read
        })
    return data

@router.get("/thread/{thread_id}")
def load_thread(thread_id: str, db: Session = Depends(get_db)):
    msgs = db.query(models.SecureMessage).filter(models.SecureMessage.thread_id == thread_id).order_by(models.SecureMessage.created_at.asc()).all()
    data = []
    for m in msgs:
        # Mark as read
        if not m.is_read:
            m.is_read = True
            db.add(m)
            
        data.append({
            "id": m.id,
            "sender_name": m.sender_name,
            "sender_role": m.sender_role,
            "body": m.body,
            "file_path": m.file_path,
            "time": m.created_at.strftime("%b %d, %Y %I:%M %p")
        })
    db.commit()
    return data

@router.post("/send")
async def send_message(
    request: Request,
    recipient_patient_id: int = Form(...),
    subject: str = Form(...),
    body: str = Form(...),
    file: UploadFile = File(None),
    db: Session = Depends(get_db)
):
    role = request.query_params.get("role", "admin")
    sender_name = "Clinic Staff"
    if role == "doctor":
        sender_name = "Dr. Admin"
    
    file_path = None
    if file and file.filename:
        file_path = save_uploaded_file(file)

    thread_id = str(uuid.uuid4())
    
    msg = models.SecureMessage(
        sender_role=role,
        sender_id=1,
        sender_name=sender_name,
        recipient_patient_id=recipient_patient_id,
        subject=subject,
        body=body,
        thread_id=thread_id,
        file_path=file_path
    )
    db.add(msg)
    db.commit()
    return {"status": "sent", "thread_id": thread_id}

@router.post("/reply/{thread_id}")
async def reply_message(
    thread_id: str,
    request: Request,
    body: str = Form(...),
    file: UploadFile = File(None),
    db: Session = Depends(get_db)
):
    original = db.query(models.SecureMessage).filter(models.SecureMessage.thread_id == thread_id).first()
    if not original:
        return {"error": "Thread not found"}

    role = request.query_params.get("role", "admin")
    sender_name = "Clinic Staff" if role in ("admin", "doctor") else "Patient"
    
    file_path = None
    if file and file.filename:
        file_path = save_uploaded_file(file)
        
    reply = models.SecureMessage(
        sender_role=role,
        sender_id=1,
        sender_name=sender_name,
        recipient_patient_id=original.recipient_patient_id,
        subject=original.subject if original.subject.startswith("Re:") else f"Re: {original.subject}",
        body=body,
        thread_id=thread_id,
        file_path=file_path
    )
    db.add(reply)
    db.commit()
    return {"status": "reply_sent"}

@router.get("/logs")
def get_logs(db: Session = Depends(get_db)):
    logs = db.query(models.NotificationLog).order_by(models.NotificationLog.created_at.desc()).limit(20).all()
    data = []
    for log in logs:
        diff = datetime.utcnow() - log.created_at
        if diff.days > 0: time_str = f"{diff.days}d ago"
        elif diff.seconds > 3600: time_str = f"{diff.seconds//3600}h ago"
        elif diff.seconds > 60: time_str = f"{diff.seconds//60}m ago"
        else: time_str = "Just now"

        data.append({
            "type": log.type,
            "status": log.status,
            "msg": log.content,
            "time": time_str
        })
    return data
