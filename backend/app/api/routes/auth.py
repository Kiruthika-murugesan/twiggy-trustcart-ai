from datetime import datetime, timezone
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from pymongo.errors import DuplicateKeyError, PyMongoError

from backend.app.api.deps import get_current_user
from backend.app.core.security import create_access_token, hash_password, verify_password
from backend.app.db.mongodb import db
from backend.app.services.commerce import user_lock, utcnow
from backend.app.schemas.auth import (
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
            db.users.update_one(
                {"user_id": user["user_id"]},
                {"$set": {"profile": profile.model_dump(), "updated_at": utcnow()}},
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
