
import os
import json
import hmac
import base64
import hashlib
import secrets

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from database import SessionLocal
from db_models import User
from activity_service import record_activity


router = APIRouter(prefix="/auth", tags=["Authentication"])
security = HTTPBearer()


# DATABASE CONNECTION
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# SECRET KEY
def get_secret():
    secret = os.getenv("AUTH_SECRET_KEY")

    if not secret or len(secret) < 32:
        raise RuntimeError(
            "AUTH_SECRET_KEY must contain at least 32 characters."
        )

    return secret.encode("utf-8")


# PASSWORD HASHING
def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    iterations = 600000

    hashed = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        iterations
    )

    return (
        f"pbkdf2_sha256${iterations}$"
        f"{base64.urlsafe_b64encode(salt).decode()}$"
        f"{base64.urlsafe_b64encode(hashed).decode()}"
    )


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        algorithm, iterations, salt_text, hash_text = stored_hash.split("$")

        if algorithm != "pbkdf2_sha256":
            return False

        salt = base64.urlsafe_b64decode(salt_text)
        expected = base64.urlsafe_b64decode(hash_text)

        actual = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt,
            int(iterations)
        )

        return hmac.compare_digest(actual, expected)

    except (ValueError, TypeError):
        return False


# TOKEN ENCODING
def b64encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def b64decode(data: str) -> bytes:
    return base64.urlsafe_b64decode(
        data + "=" * (-len(data) % 4)
    )


# CREATE LOGIN TOKEN
def create_token(user: User) -> str:

    now = datetime.now(timezone.utc)

    payload = {
        "sub": user.id,
        "username": user.username,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(hours=8)).timestamp())
    }

    body = b64encode(json.dumps(payload).encode())

    signature = hmac.new(
        get_secret(),
        body.encode(),
        hashlib.sha256
    ).digest()

    return body + "." + b64encode(signature)


# AUTHENTICATE CURRENT USER
def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):

    try:
        body, supplied_signature = credentials.credentials.split(".")

        expected_signature = hmac.new(
            get_secret(),
            body.encode(),
            hashlib.sha256
        ).digest()

        if not hmac.compare_digest(
            expected_signature,
            b64decode(supplied_signature)
        ):
            raise ValueError("Invalid signature")

        payload = json.loads(b64decode(body))

        if int(payload["exp"]) < int(
            datetime.now(timezone.utc).timestamp()
        ):
            raise ValueError("Token expired")

        user = db.query(User).filter(
            User.id == int(payload["sub"])
        ).first()

        if not user or not user.is_active:
            raise ValueError("User unavailable")

        return user

    except Exception:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired login session"
        )


# ADMIN AUTHORIZATION
def require_admin(user: User = Depends(get_current_user)):

    if user.role.upper() != "ADMIN":
        raise HTTPException(
            status_code=403,
            detail="Admin access required"
        )

    return user


# REQUEST MODELS
class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=1, max_length=200)


class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=100)
    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=8, max_length=200)
    role: str = "DEVELOPER"


class UserUpdate(BaseModel):
    role: str | None = None
    is_active: bool | None = None


# USER RESPONSE
def user_response(user: User):

    return {
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "role": user.role,
        "is_active": user.is_active,
        "created_at": (
            user.created_at.isoformat()
            if user.created_at else None
        )
    }


# LOGIN API
@router.post("/login")
def login(
    data: LoginRequest,
    db: Session = Depends(get_db)
):

    user = db.query(User).filter(
        User.username == data.username
    ).first()

    if (
        not user
        or not user.is_active
        or not verify_password(
            data.password,
            user.password_hash
        )
    ):
        raise HTTPException(
            status_code=401,
            detail="Incorrect username or password"
        )

    # RECORD SUCCESSFUL LOGIN
    record_activity(
        db=db,
        action="LOGIN",
        description=f"{user.role} logged in successfully",
        user=user
    )

    access_token = create_token(user)

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": user_response(user)
    }


# CURRENT USER PROFILE
@router.get("/me")
def my_profile(
    user: User = Depends(get_current_user)
):
    return user_response(user)


# LIST ALL USERS - ADMIN ONLY
@router.get("/users")
def list_users(
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin)
):

    users = db.query(User).order_by(
        User.id.asc()
    ).all()

    return {
        "users": [
            user_response(user)
            for user in users
        ]
    }


# CREATE USER - ADMIN ONLY
@router.post("/users", status_code=201)
def create_user(
    data: UserCreate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin)
):

    role = data.role.strip().upper()

    if role not in {"ADMIN", "DEVELOPER"}:
        raise HTTPException(
            status_code=400,
            detail="Role must be ADMIN or DEVELOPER"
        )

    existing = db.query(User).filter(
        (User.username == data.username)
        | (User.email == data.email)
    ).first()

    if existing:
        raise HTTPException(
            status_code=409,
            detail="Username or email already exists"
        )

    user = User(
        username=data.username.strip(),
        email=data.email.strip().lower(),
        password_hash=hash_password(data.password),
        role=role,
        is_active=True
    )

    db.add(user)
    db.commit()
    db.refresh(user)

    # RECORD USER CREATION
    record_activity(
        db=db,
        action="USER_CREATED",
        description=f"Created {role} account: {user.username}",
        user=admin
    )

    return user_response(user)


# UPDATE USER - ADMIN ONLY
@router.patch("/users/{user_id}")
def update_user(
    user_id: int,
    data: UserUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin)
):

    user = db.query(User).filter(
        User.id == user_id
    ).first()

    if not user:
        raise HTTPException(
            status_code=404,
            detail="User not found"
        )

    changes = data.model_dump(exclude_unset=True)

    if not changes:
        raise HTTPException(
            status_code=400,
            detail="No update fields provided"
        )

    if "role" in changes:

        role = str(changes["role"]).strip().upper()

        if role not in {"ADMIN", "DEVELOPER"}:
            raise HTTPException(
                status_code=400,
                detail="Role must be ADMIN or DEVELOPER"
            )

        changes["role"] = role

    if user.id == admin.id and changes.get("is_active") is False:
        raise HTTPException(
            status_code=400,
            detail="You cannot deactivate your own account"
        )

    old_role = user.role
    old_status = user.is_active

    if old_role == "ADMIN" and (
        changes.get("role") == "DEVELOPER"
        or changes.get("is_active") is False
    ):

        active_admins = db.query(User).filter(
            User.role == "ADMIN",
            User.is_active.is_(True)
        ).count()

        if active_admins <= 1:
            raise HTTPException(
                status_code=400,
                detail="Cannot remove or deactivate the last active Admin"
            )

    for field, value in changes.items():
        setattr(user, field, value)

    db.commit()
    db.refresh(user)

    # RECORD ACTIVATION / DEACTIVATION
    if (
        "is_active" in changes
        and old_status != user.is_active
    ):

        record_activity(
            db=db,
            action=(
                "USER_ACTIVATED"
                if user.is_active
                else "USER_DEACTIVATED"
            ),
            description=(
                f"Admin changed account status for {user.username}"
            ),
            user=admin
        )

    # RECORD ROLE CHANGE
    if (
        "role" in changes
        and old_role != user.role
    ):

        record_activity(
            db=db,
            action="ROLE_CHANGED",
            description=(
                f"Changed {user.username} role "
                f"from {old_role} to {user.role}"
            ),
            user=admin
        )

    return user_response(user)


# VIEW ACTIVITY LOGS - ADMIN ONLY
@router.get("/activity-logs")
def get_activity_logs(
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin)
):
    from db_models import ActivityLog

    logs = (
        db.query(ActivityLog)
        .order_by(ActivityLog.created_at.desc())
        .limit(500)
        .all()
    )

    return {
        "total": len(logs),
        "activities": [
            {
                "id": log.id,
                "user_id": log.user_id,
                "username": log.username,
                "action": log.action,
                "description": log.description,
                "ip_address": log.ip_address,
                "created_at": (
                    log.created_at.isoformat()
                    if log.created_at else None
                )
            }
            for log in logs
        ]
    }

