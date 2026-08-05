from fastapi import APIRouter, Depends, UploadFile, File, Request, Form
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.core.deps import get_current_user, require_roles
from app.models.auth import User
from app.modules.inbox import models
from app.models.auth import AuditLog
from datetime import datetime
import shutil
import os

router = APIRouter(prefix="/inbox", tags=["Inbox"], dependencies=[Depends(require_roles("admin", "nurse"))])
templates = Jinja2Templates(directory="app/templates")

UPLOAD_DIR = "app/static/uploads/faxes"
os.makedirs(UPLOAD_DIR, exist_ok=True)

@router.get("/")
def view_inbox(request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    # 1. Fetch unarchived items
    items = db.query(models.InboxItem).filter(models.InboxItem.status != "booked").all()
    
    # 2. Audit Log (PHIPA)
    # log = AuditLog(action="VIEW_INBOX", details="Viewed Document Queue")
    # db.add(log); db.commit()
    
    return templates.TemplateResponse(request, "inbox/list.html", {"request": request, "items": items, "role": user.role})

@router.post("/upload")
async def receive_fax(file: UploadFile = File(...), sender: str = Form("Dr. Unknown"), db: Session = Depends(get_db)):
    # 1. Save File
    filename = f"{datetime.now().strftime('%Y%m%d%H%M')}_{file.filename}"
    filepath = os.path.join(UPLOAD_DIR, filename)
    
    with open(filepath, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
        
    # 2. Create Record
    item = models.InboxItem(
        type=models.InboxItemType.FAX,
        sender=sender,
        file_path=f"/static/uploads/faxes/{filename}",
        status=models.TriageStatus.NEW
    )
    db.add(item)
    
    # 3. Audit Log
    # log = AuditLog(action="RECEIVE_FAX", details=f"Received fax from {sender}")
    # db.add(log)
    
    db.commit()
    return {"status": "success", "file": filename}

@router.get("/{id}/triage")
def triage_view(id: int, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    item = db.query(models.InboxItem).filter(models.InboxItem.id == id).first()
    if not item: return templates.TemplateResponse(request, "error.html", {"request": request, "error": "Item not found"})
    
    # Audit View
    # log = AuditLog(action="START_TRIAGE", details=f"Opened triage for Fax {id}")
    # db.add(log); db.commit()
    
    return templates.TemplateResponse(request, "inbox/triage.html", {"request": request, "item": item, "role": user.role})

@router.post("/process")
def process_triage(
    item_id: int = Form(...),
    first_name: str = Form(...),
    last_name: str = Form(...),
    phone: str = Form(""),
    ohip: str = Form(""),
    ohip_ver: str = Form(""),
    # New Patient Fields
    address: str = Form(""),
    email: str = Form(""),
    
    # New Referral Fields
    ref_name: str = Form(None),
    ref_billing: str = Form(None),
    ref_fax: str = Form(None),
    ref_phone: str = Form(None),
    
    priority: str = Form(...),
    doctor_id: int = Form(None),
    notes: str = Form(""),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    try:
        # 1. Handle Referring Provider
        ref_provider_id = None
        if ref_name:
            from app.modules.patient.referral_models import ReferringProvider
            
            # Try to find by Billing Num if provided
            provider = None
            if ref_billing:
                provider = db.query(ReferringProvider).filter(ReferringProvider.billing_num == ref_billing).first()
                
            if not provider:
                # Create New
                parts = ref_name.split(",")
                lname = parts[0].strip()
                fname = parts[1].strip() if len(parts) > 1 else "Unknown"
                
                provider = ReferringProvider(
                    first_name=fname,
                    last_name=lname,
                    billing_num=ref_billing,
                    fax=ref_fax,
                    phone=ref_phone,
                    practice_name="External Clinic"
                )
                db.add(provider)
                db.flush() 
                
            ref_provider_id = provider.id
 
        # 2. Update/Create Patient
        from app.modules.patient.models import Patient
        
        patient = None
        if ohip and ohip.strip():
            patient = db.query(Patient).filter(Patient.ohip_num == ohip).first()
            
        if not patient:
            # Let's count existing patients to generate a structured code: CH-YYYY-NNNN
            patient_count = db.query(Patient).count()
            current_year = datetime.utcnow().year
            generated_chart_num = f"CH-{current_year}-{patient_count + 1:04d}"
            
            patient = Patient(
                first_name=first_name,
                last_name=last_name,
                phone=phone,
                ohip_num=ohip,
                ohip_ver=ohip_ver,
                address=address,
                email=email,
                chart_number=generated_chart_num,
                referring_provider_id=ref_provider_id,
                home_clinic_id=user.clinic_id,
            )
            db.add(patient)
            db.flush()
            
        # 3. Update Status
        item = db.query(models.InboxItem).filter(models.InboxItem.id == item_id).first()
        if item:
            item.status = models.TriageStatus.ACCEPTED.value
            item.patient_id = patient.id
        
        db.commit()
        
        # 4. Redirect
        from starlette.responses import RedirectResponse
        return RedirectResponse(
            url=f"/schedule?patient_id={patient.id}&referral_id={item_id}&patient_name={first_name} {last_name}", 
            status_code=303
        )
    except Exception as e:
        db.rollback()
        import traceback
        traceback.print_exc()
        return {"error": str(e), "trace": traceback.format_exc()}
