from datetime import datetime, timezone
from typing import Any, Optional
from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import (
    ROLE_ADMINISTRATOR,
    ROLE_TRAFFIC_MANAGER,
    create_access_token,
    get_current_user,
    hash_password,
    record_audit_log,
    require_roles,
    verify_password,
)
from app.db.models import ApplicationSetting, AuditLog, DataSourceConfiguration, Role, User
from app.db.session import get_database_backend_info, get_db

auth_router = APIRouter(prefix="/api/auth", tags=["Authentication & Users"])
settings_router = APIRouter(prefix="/api/settings", tags=["System Settings"])
settings_cfg = get_settings()


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=2, max_length=80)
    password: str = Field(..., min_length=4, max_length=120)


class CreateUserRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=80)
    email: EmailStr
    full_name: str = Field(..., min_length=2, max_length=160)
    password: str = Field(..., min_length=6, max_length=120)
    role_name: str


class UpdateUserRequest(BaseModel):
    full_name: Optional[str] = None
    role_name: Optional[str] = None
    is_active: Optional[bool] = None
    password: Optional[str] = None


class UpdateSettingRequest(BaseModel):
    setting_key: str
    setting_value: dict[str, Any]


@auth_router.post("/login")
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == payload.username).first()
    if not user or not verify_password(payload.password, user.password_hash):
        record_audit_log(db, payload.username, "LOGIN_FAILED", "auth", {"reason": "invalid_credentials"}, request)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid username or password")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User account is disabled")

    user.last_login_at = datetime.now(timezone.utc)
    db.commit()
    role_name = user.role.name if user.role else "OPERATIONS STAFF"
    token = create_access_token(user.username, role_name)
    record_audit_log(db, user.username, "LOGIN_SUCCESS", "auth", {"role": role_name}, request)
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "full_name": user.full_name,
            "role": role_name,
            "permissions": user.role.permissions if user.role else {},
        },
    }


@auth_router.post("/logout")
def logout(request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    record_audit_log(db, user.username, "LOGOUT", "auth", {}, request)
    return {"status": "logged_out", "username": user.username}


@auth_router.get("/me")
def get_profile(user: User = Depends(get_current_user)):
    return {
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role.name if user.role else "",
        "permissions": user.role.permissions if user.role else {},
        "is_active": user.is_active,
        "last_login_at": user.last_login_at.isoformat() if user.last_login_at else None,
    }


@auth_router.get("/roles")
def list_roles(db: Session = Depends(get_db)):
    return [
        {"id": r.id, "name": r.name, "description": r.description, "permissions": r.permissions}
        for r in db.query(Role).order_by(Role.id).all()
    ]


@auth_router.get("/users")
def list_users(
    _: User = Depends(require_roles(ROLE_ADMINISTRATOR, ROLE_TRAFFIC_MANAGER)),
    db: Session = Depends(get_db),
):
    users = db.query(User).order_by(User.id).all()
    return [
        {
            "id": u.id,
            "username": u.username,
            "email": u.email,
            "full_name": u.full_name,
            "role": u.role.name if u.role else "",
            "is_active": u.is_active,
            "last_login_at": u.last_login_at.isoformat() if u.last_login_at else None,
            "created_at": u.created_at.isoformat() if u.created_at else None,
        }
        for u in users
    ]


@auth_router.post("/users", status_code=status.HTTP_201_CREATED)
def create_user(
    payload: CreateUserRequest,
    request: Request,
    admin: User = Depends(require_roles(ROLE_ADMINISTRATOR)),
    db: Session = Depends(get_db),
):
    if db.query(User).filter((User.username == payload.username) | (User.email == payload.email)).first():
        raise HTTPException(status_code=400, detail="Username or email already exists")
    role = db.query(Role).filter(Role.name == payload.role_name).first()
    if not role:
        raise HTTPException(status_code=400, detail=f"Unknown role: {payload.role_name}")

    u = User(
        username=payload.username,
        email=payload.email,
        full_name=payload.full_name,
        password_hash=hash_password(payload.password),
        role_id=role.id,
        is_active=True,
    )
    db.add(u)
    db.commit()
    db.refresh(u)
    record_audit_log(db, admin.username, "CREATE_USER", f"user:{u.username}", {"role": role.name}, request)
    return {"id": u.id, "username": u.username, "email": u.email, "role": role.name, "is_active": u.is_active}


@auth_router.patch("/users/{user_id}")
def update_user(
    user_id: int,
    payload: UpdateUserRequest,
    request: Request,
    admin: User = Depends(require_roles(ROLE_ADMINISTRATOR)),
    db: Session = Depends(get_db),
):
    u = db.query(User).filter(User.id == user_id).first()
    if not u:
        raise HTTPException(status_code=404, detail="User not found")
    if payload.full_name is not None:
        u.full_name = payload.full_name
    if payload.is_active is not None:
        u.is_active = payload.is_active
    if payload.password:
        u.password_hash = hash_password(payload.password)
    if payload.role_name:
        role = db.query(Role).filter(Role.name == payload.role_name).first()
        if not role:
            raise HTTPException(status_code=400, detail="Invalid role name")
        u.role_id = role.id
    db.commit()
    record_audit_log(db, admin.username, "UPDATE_USER", f"user:{u.username}", payload.model_dump(exclude={"password"}), request)
    return {"id": u.id, "username": u.username, "role": u.role.name, "is_active": u.is_active}


@auth_router.get("/audit-logs")
def list_audit_logs(
    limit: int = 100,
    _: User = Depends(require_roles(ROLE_ADMINISTRATOR, ROLE_TRAFFIC_MANAGER)),
    db: Session = Depends(get_db),
):
    logs = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(min(limit, 300)).all()
    return [
        {
            "id": l.id,
            "username": l.username,
            "action": l.action,
            "resource": l.resource,
            "details": l.details,
            "ip_address": l.ip_address,
            "created_at": l.created_at.isoformat() if l.created_at else None,
        }
        for l in logs
    ]


@settings_router.get("")
def get_all_settings(db: Session = Depends(get_db)):
    items = db.query(ApplicationSetting).order_by(ApplicationSetting.category, ApplicationSetting.setting_key).all()
    return {
        "database_health": get_database_backend_info(),
        "timezone": settings_cfg.timezone,
        "settings": [
            {
                "key": i.setting_key,
                "value": i.setting_value,
                "category": i.category,
                "updated_at": i.updated_at.isoformat() if i.updated_at else None,
            }
            for i in items
        ],
    }


@settings_router.put("")
def update_setting(
    payload: UpdateSettingRequest,
    request: Request,
    admin: User = Depends(require_roles(ROLE_ADMINISTRATOR, ROLE_TRAFFIC_MANAGER)),
    db: Session = Depends(get_db),
):
    row = db.query(ApplicationSetting).filter(ApplicationSetting.setting_key == payload.setting_key).first()
    if not row:
        row = ApplicationSetting(setting_key=payload.setting_key, setting_value=payload.setting_value, category="custom")
        db.add(row)
    else:
        # Keep Bengaluru locked as default city unless explicitly overridden in custom metadata
        if payload.setting_key == "city_config":
            payload.setting_value["city"] = "Bengaluru"
            payload.setting_value["state"] = "Karnataka"
            payload.setting_value["country"] = "India"
            payload.setting_value["locked"] = True
        if payload.setting_key == "tomtom_config" and payload.setting_value.get("api_key"):
            key_str = str(payload.setting_value.pop("api_key"))
            settings_cfg.tomtom_api_key = key_str
            payload.setting_value["configured"] = True
            payload.setting_value["api_key_masked"] = f"****{key_str[-4:]}" if len(key_str) >= 4 else "****"
            src = db.query(DataSourceConfiguration).filter(DataSourceConfiguration.source_key == "tomtom_traffic").first()
            if src:
                src.status = "CONNECTED"
                src.status_reason = "TomTom API key configured via System Settings."
        row.setting_value = payload.setting_value

    db.commit()
    record_audit_log(db, admin.username, "UPDATE_SETTING", payload.setting_key, payload.setting_value, request)
    return {"status": "updated", "key": payload.setting_key, "value": row.setting_value}
