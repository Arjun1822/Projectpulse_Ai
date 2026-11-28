import os, sys
sys.path.append(os.path.abspath('backend'))
from app.core.config import settings
from app.database.session import SessionLocal
from app.models.rbac import User

def main():
    db = SessionLocal()
    try:
        emails = [
            'owner@projectpulse.local',
            'admin@projectpulse.local',
            'pm@projectpulse.local',
            'member@projectpulse.local',
            'viewer@projectpulse.local',
        ]
        missing = []
        for email in emails:
            user = db.query(User).filter(User.email == email).first()
            if not user:
                missing.append(email)
                print(f"MISSING: {email}")
            else:
                status = 'active' if user.is_active else 'inactive'
                print(f"FOUND: {email} (id={user.id}) status={status}")
        if missing:
            sys.exit(1)
    finally:
        db.close()

if __name__ == '__main__':
    main()
