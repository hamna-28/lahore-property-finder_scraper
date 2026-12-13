import hashlib
import hmac
import os
import re
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.middleware.rate_limiter import limiter
from app.models import (
    PLAN_CATALOG,
    CreditReservation,
    CreditTransaction,
    Subscription,
    User,
    UserSession,
)

router = APIRouter()

SESSION_COOKIE = "lahore_finder_session"
SESSION_DAYS = 7
COOKIE_SECURE = os.environ.get("LAHORE_FINDER_COOKIE_SECURE", "false").strip().casefold() == "true"
FREE_PLAN_ID = "free"
FREE_PLAN_CREDITS = 5
FREE_PLAN_DURATION_DAYS = 30
_DUMMY_SALT = bytes(16)
_DUMMY_PASSWORD_HASH = hashlib.scrypt(
    b"invalid account password",
    salt=_DUMMY_SALT,
    n=2**14,
    r=8,
    p=1,
    dklen=32,
).hex()

PLANS = PLAN_CATALOG


class RegisterPayload(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=8, max_length=128)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Name is required")
        return value

    @field_validator("email")
    @classmethod
    def clean_email(cls, value: str) -> str:
        value = value.strip().casefold()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value):
            raise ValueError("Enter a valid email address")
        return value


class LoginPayload(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def clean_email(cls, value: str) -> str:
        return value.strip().casefold()


class ActivatePlanPayload(BaseModel):
    plan_id: str = Field(min_length=1, max_length=30)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _timestamp(value: datetime) -> str:
    return value.isoformat(timespec="seconds")


def _hash_password(password: str, salt: bytes | None = None) -> tuple[str, str]:
    salt = salt or secrets.token_bytes(16)
    password_hash = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=2**14, r=8, p=1, dklen=32)
    return salt.hex(), password_hash.hex()


def _password_matches(password: str, salt_hex: str, expected_hex: str) -> bool:
    _, actual_hex = _hash_password(password, bytes.fromhex(salt_hex))
    return hmac.compare_digest(actual_hex, expected_hex)


def _new_session(session: Session, user_id: int) -> str:
    token = secrets.token_urlsafe(32)
    session.add(
        UserSession(
            token_hash=hashlib.sha256(token.encode("ascii")).hexdigest(),
            user_id=user_id,
            expires_at=_timestamp(_now() + timedelta(days=SESSION_DAYS)),
            created_at=_timestamp(_now()),
        )
    )
    return token


def _set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=SESSION_DAYS * 24 * 60 * 60,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite="strict",
        path="/",
    )


def get_current_user(request: Request) -> dict:
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        raise HTTPException(status_code=401, detail="Please log in to continue.")
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    with SessionLocal() as session:
        row = session.execute(
            select(User.id, User.name, User.email)
            .join(UserSession, UserSession.user_id == User.id)
            .where(
                UserSession.token_hash == token_hash,
                UserSession.expires_at > _timestamp(_now()),
            )
        ).one_or_none()
    if row is None:
        raise HTTPException(status_code=401, detail="Your session has expired. Please log in again.")
    return {"id": row.id, "name": row.name, "email": row.email}


def create_account(name: str, email: str, password: str) -> tuple[dict, str]:
    salt, password_hash = _hash_password(password)
    now = _timestamp(_now())
    with SessionLocal.begin() as session:
        user_record = User(
            name=name,
            email=email,
            password_salt=salt,
            password_hash=password_hash,
            created_at=now,
        )
        session.add(user_record)
        session.flush()
        user = {"id": user_record.id, "name": user_record.name, "email": user_record.email}
        token = _new_session(session, user["id"])
    return user, token


def authenticate(email: str, password: str) -> tuple[dict, str] | None:
    with SessionLocal() as session:
        user_record = session.scalar(select(User).where(User.email == email))
    if user_record is None:
        _password_matches(password, _DUMMY_SALT.hex(), _DUMMY_PASSWORD_HASH)
        return None
    if not _password_matches(password, user_record.password_salt, user_record.password_hash):
        return None
    user = {"id": user_record.id, "name": user_record.name, "email": user_record.email}
    with SessionLocal.begin() as session:
        token = _new_session(session, user["id"])
    return user, token


def activate_free_plan(user_id: int) -> dict:
    now = _now()
    expiry = now + timedelta(days=FREE_PLAN_DURATION_DAYS)
    with SessionLocal.begin() as session:
        existing = session.scalar(
            select(Subscription.id).where(
                Subscription.user_id == user_id,
                Subscription.status == "active",
                Subscription.expiry_date > _timestamp(now),
            )
        )
        if existing:
            raise HTTPException(status_code=409, detail="You already have an active subscription.")
        subscription = Subscription(
            user_id=user_id,
            plan_id=FREE_PLAN_ID,
            status="active",
            start_date=_timestamp(now),
            expiry_date=_timestamp(expiry),
            total_credits=FREE_PLAN_CREDITS,
            remaining_credits=FREE_PLAN_CREDITS,
            reserved_credits=0,
        )
        session.add(subscription)
        session.flush()
        subscription_id = subscription.id
        session.add(
            CreditTransaction(
                user_id=user_id,
                subscription_id=subscription_id,
                amount=FREE_PLAN_CREDITS,
                transaction_type="plan_grant",
                description="Free plan activated",
                created_at=_timestamp(now),
            )
        )
    return {
        "id": subscription_id,
        "plan_id": FREE_PLAN_ID,
        "status": "active",
        "start_date": _timestamp(now),
        "expiry_date": _timestamp(expiry),
        "total_credits": FREE_PLAN_CREDITS,
        "remaining_credits": FREE_PLAN_CREDITS,
        "reserved_credits": 0,
        "available_credits": FREE_PLAN_CREDITS,
    }


def current_subscription(user_id: int) -> dict | None:
    now = _timestamp(_now())
    with SessionLocal() as session:
        subscription = session.scalar(
            select(Subscription)
            .where(Subscription.user_id == user_id)
            .order_by(Subscription.id.desc())
            .limit(1)
        )
    if subscription is None:
        return None
    result = {
        "id": subscription.id,
        "user_id": subscription.user_id,
        "plan_id": subscription.plan_id,
        "status": subscription.status,
        "start_date": subscription.start_date,
        "expiry_date": subscription.expiry_date,
        "total_credits": subscription.total_credits,
        "remaining_credits": subscription.remaining_credits,
        "reserved_credits": subscription.reserved_credits,
    }
    is_active = result["status"] == "active" and result["expiry_date"] > now
    result["active"] = is_active
    result["available_credits"] = max(0, result["remaining_credits"] - result["reserved_credits"]) if is_active else 0
    return result


def credits_for_user(user_id: int) -> dict:
    subscription = current_subscription(user_id)
    if subscription is None or not subscription["active"]:
        return {
            "active": False,
            "total": 0,
            "used": 0,
            "remaining": 0,
            "reserved": 0,
            "available": 0,
        }
    return {
        "active": True,
        "total": subscription["total_credits"],
        "used": subscription["total_credits"] - subscription["remaining_credits"],
        "remaining": subscription["remaining_credits"],
        "reserved": subscription["reserved_credits"],
        "available": subscription["available_credits"],
    }


def credit_history(user_id: int, limit: int) -> list[dict]:
    with SessionLocal() as session:
        rows = session.scalars(
            select(CreditTransaction)
            .where(CreditTransaction.user_id == user_id)
            .order_by(CreditTransaction.id.desc())
            .limit(limit)
        ).all()
    return [
        {
            "amount": row.amount,
            "transaction_type": row.transaction_type,
            "description": row.description,
            "created_at": row.created_at,
        }
        for row in rows
    ]


def reserve_search_credit(user_id: int) -> str:
    now = _now()
    with SessionLocal.begin() as session:
        subscription = session.scalar(
            select(Subscription)
            .where(
                Subscription.user_id == user_id,
                Subscription.status == "active",
                Subscription.expiry_date > _timestamp(now),
            )
            .order_by(Subscription.id.desc())
            .limit(1)
        )
        if subscription is None:
            raise HTTPException(
                status_code=403,
                detail="Activate a subscription before searching. Choose a plan to continue.",
            )
        reservation_id = secrets.token_urlsafe(24)
        updated = session.execute(
            update(Subscription)
            .where(
                Subscription.id == subscription.id,
                Subscription.remaining_credits - Subscription.reserved_credits >= 1,
            )
            .values(reserved_credits=Subscription.reserved_credits + 1)
        )
        if updated.rowcount != 1:
            raise HTTPException(
                status_code=402,
                detail="You have no search credits remaining. Renew or upgrade your plan.",
            )
        session.add(
            CreditReservation(
                reservation_id=reservation_id,
                user_id=user_id,
                subscription_id=subscription.id,
                created_at=_timestamp(now),
            )
        )
    return reservation_id


def finish_search_credit(reservation_id: str, successful: bool) -> None:
    now = _timestamp(_now())
    with SessionLocal.begin() as session:
        reservation = session.get(CreditReservation, reservation_id)
        if reservation is None:
            raise RuntimeError("Search credit reservation was not found.")
        charged_credit = 1 if successful else 0
        updated = session.execute(
            update(Subscription)
            .where(
                Subscription.id == reservation.subscription_id,
                Subscription.reserved_credits > 0,
                Subscription.remaining_credits >= charged_credit,
            )
            .values(
                reserved_credits=Subscription.reserved_credits - 1,
                remaining_credits=Subscription.remaining_credits - charged_credit,
            )
        )
        if updated.rowcount != 1:
            raise RuntimeError("Search credit reservation could not be finalized.")
        if successful:
            session.add(
                CreditTransaction(
                    user_id=reservation.user_id,
                    subscription_id=reservation.subscription_id,
                    amount=-1,
                    transaction_type="search",
                    description="Property search completed",
                    created_at=now,
                )
            )
        session.delete(reservation)


@router.get("/plans")
def list_plans():
    return {"plans": PLANS}


@router.post("/auth/register", status_code=201)
@limiter.limit("10/minute")
def register(request: Request, payload: RegisterPayload, response: Response):
    try:
        user, token = create_account(payload.name, payload.email, payload.password)
    except IntegrityError as exc:
        if "users.email" in str(exc):
            raise HTTPException(status_code=409, detail="An account with this email already exists.") from exc
        raise
    _set_session_cookie(response, token)
    return {"status": "success", "user": user}


@router.post("/auth/login")
@limiter.limit("10/minute")
def login(request: Request, payload: LoginPayload, response: Response):
    result = authenticate(payload.email, payload.password)
    if result is None:
        raise HTTPException(status_code=401, detail="Email or password is incorrect.")
    user, token = result
    _set_session_cookie(response, token)
    return {"status": "success", "user": user}


@router.post("/auth/logout", dependencies=[Depends(get_current_user)])
def logout(request: Request, response: Response):
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
        with SessionLocal.begin() as session:
            user_session = session.get(UserSession, token_hash)
            if user_session is not None:
                session.delete(user_session)
    response.delete_cookie(
        SESSION_COOKIE,
        path="/",
        httponly=True,
        secure=COOKIE_SECURE,
        samesite="strict",
    )
    return {"status": "success"}


@router.get("/auth/me")
def auth_me(user: dict = Depends(get_current_user)):
    return {"user": user}


@router.post("/subscriptions/activate")
def activate_subscription(
    payload: ActivatePlanPayload,
    user: dict = Depends(get_current_user),
):
    if payload.plan_id != FREE_PLAN_ID:
        plan = next((item for item in PLANS if item["id"] == payload.plan_id), None)
        if plan is None:
            raise HTTPException(status_code=404, detail="Plan not found.")
        raise HTTPException(
            status_code=409,
            detail="Paid plans are not available yet. Payment processing has not been configured.",
        )
    return {"status": "success", "subscription": activate_free_plan(user["id"])}


@router.get("/subscriptions/me")
def subscription_me(user: dict = Depends(get_current_user)):
    subscription = current_subscription(user["id"])
    return {"subscription": subscription, "active": bool(subscription and subscription["active"])}


@router.get("/credits/me")
def credits_me(user: dict = Depends(get_current_user)):
    return credits_for_user(user["id"])


@router.get("/credits/history")
def credits_history(
    limit: int = Query(default=50, ge=1, le=100),
    user: dict = Depends(get_current_user),
):
    return {"transactions": credit_history(user["id"], limit)}
