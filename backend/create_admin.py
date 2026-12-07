import os
from dotenv import load_dotenv

load_dotenv()

from database import init_db, SessionLocal
from db_models import User
from auth import hash_password

init_db()

db = SessionLocal()

try:
    username = os.getenv("ADMIN_USERNAME")
    email = os.getenv("ADMIN_EMAIL")
    password = os.getenv("ADMIN_PASSWORD")

    if not username or not email or not password:
        raise ValueError(
            "Please configure ADMIN_USERNAME, ADMIN_EMAIL "
            "and ADMIN_PASSWORD in your .env file."
        )

    if len(password) < 12:
        raise ValueError("Admin password must be at least 12 characters.")

    existing = db.query(User).filter(
        (User.username == username) | (User.email == email)
    ).first()

    if existing:
        print("Admin account already exists.")
    else:
        admin = User(
            username=username,
            email=email,
            password_hash=hash_password(password),
            role="ADMIN",
            is_active=True
        )

        db.add(admin)
        db.commit()

        print("Admin account created successfully.")

finally:
    db.close()