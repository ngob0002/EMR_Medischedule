"""
Create demo staff accounts with properly hashed passwords.

Run once:  python seed_users.py
These are DEV credentials — never ship them. Passwords are stored as PBKDF2
hashes, so the plaintext below never touches the database.
"""
from app.core.security import hash_password
from app.db.session import Base, SessionLocal, engine
from app.models.auth import User

Base.metadata.create_all(bind=engine)

DEMO_STAFF = [
    {"email": "admin@clinic.com", "full_name": "Alex Reyes (Admin)", "role": "admin", "password": "admin1234"},
    {"email": "doctor@clinic.com", "full_name": "Dr. Dana House", "role": "doctor", "password": "doctor1234"},
    {"email": "nurse@clinic.com", "full_name": "Nasrin Patel (RN)", "role": "nurse", "password": "nurse1234"},
]


def run():
    db = SessionLocal()
    created = 0
    for row in DEMO_STAFF:
        existing = db.query(User).filter(User.email == row["email"]).first()
        if existing:
            # Reset the password so the demo always works.
            existing.hashed_password = hash_password(row["password"])
            existing.role = row["role"]
            existing.is_active = True
        else:
            db.add(User(
                email=row["email"], full_name=row["full_name"], role=row["role"],
                is_active=True, hashed_password=hash_password(row["password"]),
            ))
            created += 1
    db.commit()
    db.close()
    print(f"Seeded staff. New accounts: {created}. Total demo accounts: {len(DEMO_STAFF)}.")
    for r in DEMO_STAFF:
        print(f"  {r['role']:6} {r['email']:22} / {r['password']}")


if __name__ == "__main__":
    run()
