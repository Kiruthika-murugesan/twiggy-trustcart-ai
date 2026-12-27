from datetime import datetime, timezone
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from pymongo.errors import DuplicateKeyError, PyMongoError

from backend.app.api.deps import get_current_user
from backend.app.core.security import create_access_token, hash_password, verify_password
from backend.app.db.mongodb import db
from backend.app.services.commerce import user_lock, utcnow, get_wallet, top_up_wallet
from backend.app.services.notifications import sms_availability
from backend.app.schemas.auth import (
    DemoWalletTopUp,
    EvalTokenProfile,
    EvalTokenResponse,
    LoginRequest,
    ProfileInput,
    SignupRequest,
    TokenResponse,
)

router = APIRouter(tags=["Authentication and profile"])


def public_user(user: dict) -> dict:
    return {
        "user_id": user["user_id"],
        "email": user.get("email"),
        "profile": user.get("profile", {}),
        "created_at": user.get("created_at"),
        "sms_availability": sms_availability(user),
    }


@router.post("/auth/signup", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def signup(payload: SignupRequest):
    email = str(payload.email).strip().lower()
    user_id = str(uuid4())
    user = {
        "user_id": user_id,
        "email": email,
        "password_hash": hash_password(payload.password),
        "profile": payload.profile.model_dump(),
        "auth_type": "password",
        "created_at": datetime.now(timezone.utc),
    }
    try:
        db.users.insert_one(user)
    except DuplicateKeyError:
        raise HTTPException(status_code=409, detail="An account with this email already exists.")
    except PyMongoError as exc:
        raise HTTPException(status_code=503, detail="Database unavailable. Check the MongoDB service and connection settings.")
    return {"access_token": create_access_token(user_id), "token_type": "bearer"}


@router.post("/auth/login", response_model=TokenResponse)
def login(payload: LoginRequest):
    try:
        user = db.users.find_one({"email": str(payload.email).strip().lower()})
    except PyMongoError:
        raise HTTPException(status_code=503, detail="Database unavailable. Check the MongoDB service and connection settings.")
    if not user or not user.get("password_hash") or not verify_password(
        payload.password, user["password_hash"]
    ):
        raise HTTPException(status_code=401, detail="Incorrect email or password.")
    return {"access_token": create_access_token(user["user_id"]), "token_type": "bearer"}


@router.get("/auth/me")
def read_current_user(user: dict = Depends(get_current_user)):
    return public_user(user)


@router.put("/profile")
def update_profile(
    profile: ProfileInput,
    user: dict = Depends(get_current_user),
):
    try:
        with user_lock(user["user_id"]):
            db.confirmations.update_many(
                {"user_id": user["user_id"], "consumed_at": None},
                {"$set": {"consumed_at": utcnow()}},
            )
            # Older API clients omit these fields; do not erase a saved number.
            current = db.users.find_one({"user_id": user["user_id"]}, {"profile": 1}) or {}
            old = current.get("profile", {})
            saved = profile.model_dump()
            for key in ("mobile_number", "sms_opt_in"):
                if key not in profile.model_fields_set:
                    saved[key] = old.get(key, None if key == "mobile_number" else False)
            if not saved.get("mobile_number"):
                saved["sms_opt_in"] = False
            if saved.get("mobile_number") != old.get("mobile_number") and "sms_opt_in" not in profile.model_fields_set:
                saved["sms_opt_in"] = False
            db.users.update_one(
                {"user_id": user["user_id"]},
                {"$set": {"profile": saved, "updated_at": utcnow()}},
            )
            updated = db.users.find_one(
                {"user_id": user["user_id"]}, {"_id": 0, "password_hash": 0}
            )
    except PyMongoError:
        raise HTTPException(status_code=503, detail="Database unavailable. Check the MongoDB service and connection settings.")
    return public_user(updated)


@router.post("/eval/token", response_model=EvalTokenResponse)
def create_eval_token(profile_data: EvalTokenProfile):
    """Competition contract: create a fresh user and return its MCP bearer token."""
    user_id = str(uuid4())
    synthetic_email = f"eval-{user_id}@twiggy.local"
    user = {
        "user_id": user_id,
        "email": synthetic_email,
        "password_hash": None,
        "profile": {
            "full_name": "Evaluation User",
            "address": "",
            "city": profile_data.city,
            "diet": profile_data.diet,
            "allergens": profile_data.allergens,
            "default_budget": profile_data.budget,
            "latitude": None,
            "longitude": None,
        },
        "auth_type": "evaluation",
        "created_at": datetime.now(timezone.utc),
    }
    try:
        db.users.insert_one(user)
    except PyMongoError as exc:
        raise HTTPException(status_code=503, detail="Database unavailable. Check the MongoDB service and connection settings.")
    return {"token": create_access_token(user_id)}


@router.get("/wallet")
def read_demo_wallet(user: dict = Depends(get_current_user)):
    """Read the authenticated user's simulated, non-redeemable balance."""
    return get_wallet(user)


@router.post("/wallet/top-up")
def add_demo_funds(payload: DemoWalletTopUp, user: dict = Depends(get_current_user)):
    """Add only fictional INR credits; never collect payment information."""
    return top_up_wallet(user, payload.amount)
