"""
Create demo clinics, staff accounts, and one demo patient so the
cross-clinic record-sharing flow can be tried end to end.

Run once:  python seed_users.py
These are DEV credentials — never ship them. Passwords are stored as PBKDF2
hashes, so the plaintext below never touches the database.
"""
from datetime import date

from app.core.security import hash_password
from app.db.session import Base, SessionLocal, engine
from app.models.auth import User
from app.modules.clinic.models import Clinic
from app.modules.patient import referral_models  # noqa: F401 — registers referring_providers table
from app.modules.patient.models import Patient

Base.metadata.create_all(bind=engine)

DEMO_CLINICS = [
    {"key": "riverside", "name": "Riverside Family Health", "city": "Ottawa"},
    {"key": "lakeside", "name": "Lakeside Medical Centre", "city": "Toronto"},
]

DEMO_STAFF = [
    {"email": "admin@clinic.com", "full_name": "Alex Reyes (Admin)", "role": "admin", "password": "admin1234", "clinic": "riverside"},
    {"email": "doctor@clinic.com", "full_name": "Dr. Dana House", "role": "doctor", "password": "doctor1234", "clinic": "riverside"},
    {"email": "nurse@clinic.com", "full_name": "Nasrin Patel (RN)", "role": "nurse", "password": "nurse1234", "clinic": "riverside"},
    {"email": "doctor2@clinic.com", "full_name": "Dr. Priya Chen", "role": "doctor", "password": "doctor1234", "clinic": "lakeside"},
]

DEMO_PATIENTS = [
    {"first_name": "Jordan", "last_name": "Alvarez", "dob": date(1988, 4, 12),
     "ohip_num": "1234567897", "ohip_ver": "AB", "phone": "613-555-0142",
     "chart_number": "CH-2026-0001", "clinic": "riverside"},
]


def run():
    db = SessionLocal()

    clinics = {}
    for row in DEMO_CLINICS:
        clinic = db.query(Clinic).filter(Clinic.name == row["name"]).first()
        if not clinic:
            clinic = Clinic(name=row["name"], city=row["city"])
            db.add(clinic)
            db.flush()
        clinics[row["key"]] = clinic

    created_staff = 0
    for row in DEMO_STAFF:
        existing = db.query(User).filter(User.email == row["email"]).first()
        if existing:
            # Reset the password so the demo always works.
            existing.hashed_password = hash_password(row["password"])
            existing.role = row["role"]
            existing.is_active = True
            existing.clinic_id = clinics[row["clinic"]].id
        else:
            db.add(User(
                email=row["email"], full_name=row["full_name"], role=row["role"],
                is_active=True, hashed_password=hash_password(row["password"]),
                clinic_id=clinics[row["clinic"]].id,
            ))
            created_staff += 1

    created_patients = 0
    for row in DEMO_PATIENTS:
        patient = db.query(Patient).filter(Patient.ohip_num == row["ohip_num"]).first()
        if not patient:
            db.add(Patient(
                first_name=row["first_name"], last_name=row["last_name"], dob=row["dob"],
                ohip_num=row["ohip_num"], ohip_ver=row["ohip_ver"], phone=row["phone"],
                chart_number=row["chart_number"], home_clinic_id=clinics[row["clinic"]].id,
            ))
            created_patients += 1

    clinic_names = {key: clinic.name for key, clinic in clinics.items()}
    db.commit()
    db.close()

    print(f"Seeded clinics: {len(DEMO_CLINICS)}. New staff: {created_staff}. New demo patients: {created_patients}.")
    for r in DEMO_STAFF:
        print(f"  {r['role']:6} {r['email']:22} / {r['password']:12} ({clinic_names[r['clinic']]})")
    for r in DEMO_PATIENTS:
        print(f"  patient portal login: OHIP {r['ohip_num']} / DOB {r['dob']} ({clinic_names[r['clinic']]})")


if __name__ == "__main__":
    run()
