"""Authentication endpoints: login, logout, me, change/accept password.

Sessions are cookie-based (see ``auth/sessions.py``). Login is rate-limited per
account: after ``login_max_attempts`` failures the user is locked for
``login_lockout_minutes``. Failure responses are deliberately generic to avoid
leaking which emails exist.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from motor.motor_asyncio import AsyncIOMotorDatabase
from pydantic import BaseModel, Field

from ..config import Settings, get_settings
from ..db import get_db
from ..auth import audit, passwords, roles, sessions
from ..auth.audit import AuditAction
from ..auth.dependencies import Principal, client_ip, current_principal

router = APIRouter(prefix="/api/auth", tags=["auth"])

_GENERIC_LOGIN_ERROR = "Invalid email or password"


class LoginBody(BaseModel):
    email: str
    password: str


class ChangePasswordBody(BaseModel):
    current_password: str
    new_password: str = Field(min_length=passwords.MIN_PASSWORD_LENGTH)


class AcceptInviteBody(BaseModel):
    token: str
    name: str = Field(min_length=1)
    password: str = Field(min_length=passwords.MIN_PASSWORD_LENGTH)


class MeResponse(BaseModel):
    user_id: str
    email: str
    name: str
    role: str
    role_name: str
    role_rank: int
    brand_ids: list[str] | None
    permissions: list[str]
    must_change_password: bool
    impersonated_by: str | None = None


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _set_session_cookie(
    response: Response, settings: Settings, token: str
) -> None:
    response.set_cookie(
        key=sessions.COOKIE_NAME,
        value=token,
        max_age=settings.session_ttl_days * 24 * 3600,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/",
    )


def _clear_session_cookie(response: Response, settings: Settings) -> None:
    response.delete_cookie(
        key=sessions.COOKIE_NAME,
        path="/",
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
    )


async def _me_from_user(user: dict) -> MeResponse:
    role = user["role"]
    role_def = roles.get(role)
    return MeResponse(
        user_id=str(user["_id"]),
        email=user["email"],
        name=user.get("name", ""),
        role=role,
        role_name=role_def.name if role_def else role,
        role_rank=role_def.rank if role_def else 0,
        brand_ids=None if roles.sees_all_brands(role) else user.get("brand_ids", []),
        permissions=sorted(roles.permissions_for(role)),
        must_change_password=bool(user.get("must_change_password")),
    )


@router.post("/login")
async def login(
    body: LoginBody,
    request: Request,
    response: Response,
    db: AsyncIOMotorDatabase = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> MeResponse:
    email = body.email.strip().lower()
    ip = client_ip(request)
    ua = request.headers.get("user-agent")
    user = await db.users.find_one({"email": email})

    # Lockout check (generic error so we never reveal lock state to attackers).
    if user and user.get("locked_until"):
        locked_until = user["locked_until"]
        if locked_until.tzinfo is None:
            locked_until = locked_until.replace(tzinfo=timezone.utc)
        if locked_until > _now():
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, _GENERIC_LOGIN_ERROR)

    password_hash = user.get("password_hash") if user else None
    ok = passwords.verify_password(body.password, password_hash)

    if not ok or user is None or user.get("status") == "disabled":
        if user is not None:
            attempts = int(user.get("failed_attempts", 0)) + 1
            update: dict = {"failed_attempts": attempts}
            if attempts >= settings.login_max_attempts:
                update["locked_until"] = _now() + timedelta(
                    minutes=settings.login_lockout_minutes
                )
                update["failed_attempts"] = 0
            await db.users.update_one({"_id": user["_id"]}, {"$set": update})
            await audit.record(
                db, action=AuditAction.LOGIN_FAILED, actor_user_id=str(user["_id"]),
                actor_email=email, actor_role=user.get("role"), ip=ip, user_agent=ua,
            )
        else:
            await audit.record(
                db, action=AuditAction.LOGIN_FAILED, actor_user_id=None,
                actor_email=email, actor_role=None, ip=ip, user_agent=ua,
            )
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, _GENERIC_LOGIN_ERROR)

    # Success: reset counters, stamp login, mint a fresh session.
    await db.users.update_one(
        {"_id": user["_id"]},
        {"$set": {"failed_attempts": 0, "locked_until": None, "last_login_at": _now()}},
    )
    token = await sessions.create(
        db, settings, str(user["_id"]), ip=ip, user_agent=ua
    )
    _set_session_cookie(response, settings, token)
    await audit.record(
        db, action=AuditAction.LOGIN, actor_user_id=str(user["_id"]),
        actor_email=email, actor_role=user["role"], ip=ip, user_agent=ua,
    )
    return await _me_from_user(user)


@router.post("/logout")
async def logout(
    response: Response,
    db: AsyncIOMotorDatabase = Depends(get_db),
    settings: Settings = Depends(get_settings),
    principal: Principal = Depends(current_principal),
) -> dict:
    if principal.session_token:
        await sessions.revoke(db, principal.session_token)
    _clear_session_cookie(response, settings)
    await audit.record(
        db, action=AuditAction.LOGOUT, actor_user_id=principal.user_id,
        actor_email=principal.email, actor_role=principal.role,
    )
    return {"status": "logged_out"}


@router.get("/me")
async def me(
    db: AsyncIOMotorDatabase = Depends(get_db),
    principal: Principal = Depends(current_principal),
) -> MeResponse:
    user = await db.users.find_one({"_id": ObjectId(principal.user_id)})
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Account unavailable")
    out = await _me_from_user(user)
    out.impersonated_by = principal.impersonated_by
    return out


@router.post("/change-password")
async def change_password(
    body: ChangePasswordBody,
    request: Request,
    response: Response,
    db: AsyncIOMotorDatabase = Depends(get_db),
    settings: Settings = Depends(get_settings),
    principal: Principal = Depends(current_principal),
) -> MeResponse:
    user = await db.users.find_one({"_id": ObjectId(principal.user_id)})
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Account unavailable")
    if not passwords.verify_password(body.current_password, user.get("password_hash")):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Current password is incorrect")
    try:
        new_hash = passwords.hash_password(body.new_password)
    except passwords.WeakPasswordError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc

    await db.users.update_one(
        {"_id": user["_id"]},
        {"$set": {
            "password_hash": new_hash,
            "must_change_password": False,
            "updated_at": _now(),
        }},
    )
    # Invalidate every existing session, then mint a fresh one for this client.
    await sessions.revoke_all_for_user(db, principal.user_id)
    token = await sessions.create(
        db, settings, principal.user_id,
        ip=client_ip(request), user_agent=request.headers.get("user-agent"),
    )
    _set_session_cookie(response, settings, token)
    await audit.record(
        db, action=AuditAction.PASSWORD_CHANGED, actor_user_id=principal.user_id,
        actor_email=principal.email, actor_role=principal.role, ip=client_ip(request),
    )
    refreshed = await db.users.find_one({"_id": user["_id"]})
    return await _me_from_user(refreshed)


@router.post("/accept-invite")
async def accept_invite(
    body: AcceptInviteBody,
    request: Request,
    response: Response,
    db: AsyncIOMotorDatabase = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> MeResponse:
    from ..auth import tokens

    invite = await db.invitations.find_one({"token_hash": tokens.hash_token(body.token)})
    if invite is None or invite.get("accepted_at") is not None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Invalid or used invitation")
    expires_at = invite.get("expires_at")
    if expires_at and expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at and expires_at <= _now():
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Invitation has expired")

    email = invite["email"].strip().lower()
    if await db.users.find_one({"email": email}):
        raise HTTPException(status.HTTP_409_CONFLICT, "An account already exists for this email")

    try:
        password_hash = passwords.hash_password(body.password)
    except passwords.WeakPasswordError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc

    now = _now()
    role = invite["role"]
    result = await db.users.insert_one(
        {
            "email": email,
            "name": body.name.strip(),
            "password_hash": password_hash,
            "role": role,
            "brand_ids": None if roles.sees_all_brands(role) else invite.get("brand_ids", []),
            "status": "active",
            "must_change_password": False,
            "last_login_at": now,
            "failed_attempts": 0,
            "locked_until": None,
            "created_at": now,
            "created_by": invite.get("created_by"),
            "updated_at": now,
        }
    )
    user_id = str(result.inserted_id)
    await db.invitations.update_one(
        {"_id": invite["_id"]},
        {"$set": {"accepted_at": now, "accepted_user_id": user_id}},
    )
    token = await sessions.create(
        db, settings, user_id,
        ip=client_ip(request), user_agent=request.headers.get("user-agent"),
    )
    _set_session_cookie(response, settings, token)
    await audit.record(
        db, action=AuditAction.INVITE_ACCEPTED, actor_user_id=user_id,
        actor_email=email, actor_role=role, target_type="invitation",
        target_id=str(invite["_id"]), ip=client_ip(request),
    )
    user = await db.users.find_one({"_id": result.inserted_id})
    return await _me_from_user(user)
