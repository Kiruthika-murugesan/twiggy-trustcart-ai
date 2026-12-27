"""Opt-in, per-device Web Push using the order timeline as a durable outbox."""
from __future__ import annotations

import asyncio
import base64
import hashlib
import importlib.util
import json
import logging
import re
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from urllib.parse import urlsplit
from uuid import uuid4

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator
from pymongo.errors import DuplicateKeyError

from backend.app.core.config import settings
from backend.app.db.mongodb import db
from backend.app.services.notifications import STATUS_TEXT, TERMINAL

logger = logging.getLogger(__name__)
MAX_DEVICES = 3


def b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def decode_b64(value: str) -> bytes:
    if not re.fullmatch(r"[A-Za-z0-9_-]+", value):
        raise ValueError("Invalid base64url key.")
    raw = base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))
    if b64(raw) != value:
        raise ValueError("Invalid base64url key.")
    return raw


@lru_cache(maxsize=2)
def public_key_for(private: str) -> str:
    key = serialization.load_der_private_key(decode_b64(private), password=None)
    if not isinstance(key, ec.EllipticCurvePrivateKey) or not isinstance(key.curve, ec.SECP256R1):
        raise ValueError("Expected a P-256 VAPID private key.")
    return b64(key.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint))


def public_key() -> str:
    return public_key_for(settings.web_push_private_key.get_secret_value())


def configured() -> bool:
    if not settings.web_push_enabled or not 1 <= settings.web_push_daily_limit <= 1000:
        return False
    try:
        subject = settings.web_push_subject.rstrip("/")
        # RFC 8292 contact URI. Use the public HTTPS app URL by default.
        if not (re.fullmatch(r"mailto:[^\s@]+@[^\s@]+", subject) or
                re.fullmatch(r"https://[A-Za-z0-9-]+\.[A-Za-z0-9.-]+", subject)):
            return False
        return bool(public_key() and importlib.util.find_spec("pywebpush"))
    except (ValueError, TypeError, ImportError):
        return False


def endpoint_id(endpoint: str) -> str:
    return hashlib.sha256(endpoint.encode()).hexdigest()


def key_id() -> str:
    return endpoint_id(public_key())


def validate_endpoint(value: str) -> str:
    # Web Push endpoints are user-controlled URLs: never contact arbitrary hosts.
    if not value or len(value) > 2048 or re.search(r"[\s\\\x00-\x1f\x7f]", value):
        raise ValueError("Invalid push endpoint.")
    try:
        parsed = urlsplit(value)
        host = parsed.hostname or ""
        if (parsed.scheme != "https" or parsed.username is not None or
                parsed.password is not None or parsed.port not in (None, 443)
                or parsed.fragment or not parsed.path.startswith("/")):
            raise ValueError("Invalid push endpoint.")
        allowed = (
            (host == "fcm.googleapis.com" and parsed.path.startswith(("/fcm/send/", "/wp/"))) or
            (host == "updates.push.services.mozilla.com" and parsed.path.startswith("/wpush/")) or
            (host == "web.push.apple.com" or host.endswith(".push.apple.com")) or
            host.endswith(".notify.windows.com")
        )
        if not allowed or parsed.netloc.lower() not in (host, host + ":443"):
            raise ValueError("Unsupported browser push service.")
    except ValueError:
        raise ValueError("Invalid or unsupported browser push endpoint.") from None
    return value


class EndpointInput(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    endpoint: str = Field(min_length=1, max_length=2048)

    @field_validator("endpoint")
    @classmethod
    def safe_endpoint(cls, value):
        return validate_endpoint(value)


class PushKeys(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    p256dh: str = Field(min_length=87, max_length=87)
    auth: str = Field(min_length=22, max_length=22)

    @field_validator("p256dh")
    @classmethod
    def safe_public_key(cls, value):
        raw = decode_b64(value)
        if len(raw) != 65 or raw[0] != 4:
            raise ValueError("Invalid browser public key.")
        ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), raw)
        return value

    @field_validator("auth")
    @classmethod
    def safe_auth(cls, value):
        if len(decode_b64(value)) != 16:
            raise ValueError("Invalid browser authentication key.")
        return value


class SubscriptionInput(EndpointInput):
    keys: PushKeys


def permitted(user: dict) -> bool:
    return user.get("auth_type") != "evaluation"


def require_enabled(user: dict):
    if not permitted(user):
        raise HTTPException(403, "Push is available to registered accounts only.")
    if not configured():
        raise HTTPException(503, "Web Push is not configured on the server.")


def subscribe(user: dict, data: SubscriptionInput, now=None):
    require_enabled(user)
    now = now or datetime.now(timezone.utc)
    owner = user["user_id"]
    uid = endpoint_id(data.endpoint)
    current = db.web_push_subscriptions.find_one({"_id": uid})
    keys = data.keys.model_dump()
    kid = key_id()
    if current:
        if current["user_id"] != owner:
            raise HTTPException(409, "This browser subscription belongs to another account. Disable it locally and enable again.")
        if current["keys"] == keys and current["key_id"] == kid:
            return {"active": True}
        # Do not silently overwrite a subscription. Remove it, then re-enable.
        raise HTTPException(409, "Subscription changed. Disable it and enable again.")
    db.web_push_subscriptions.delete_many({"user_id": owner, "key_id": {"$ne": kid}})
    if db.web_push_subscriptions.count_documents({"user_id": owner}) >= MAX_DEVICES:
        raise HTTPException(409, "Maximum of three devices. Disable push on an old device first.")
    try:
        db.web_push_subscriptions.insert_one({
            "_id": uid, "user_id": owner, "endpoint": data.endpoint, "keys": keys,
            "key_id": kid, "generation": str(uuid4()), "created_at": now,
        })
    except DuplicateKeyError:
        raise HTTPException(409, "This subscription is already registered.") from None
    return {"active": True}


def active_subscription(user: dict, endpoint: str):
    if not permitted(user) or not configured():
        return None
    return db.web_push_subscriptions.find_one({
        "_id": endpoint_id(endpoint), "user_id": user["user_id"], "key_id": key_id(),
    })


def unsubscribe(user: dict, endpoint: str):
    if permitted(user):
        db.web_push_subscriptions.delete_one({"_id": endpoint_id(endpoint), "user_id": user["user_id"]})
    return {"active": False}


def order_push_fields(user: dict) -> dict:
    # No outbound request or extra database round-trip in checkout.
    return {"push_pending": bool(configured() and permitted(user))}


def reserve_attempt(user_id: str, now: datetime) -> bool:
    # Atomic per-owner and global daily caps (including test notifications).
    for identity, limit in (("user:" + user_id, 60), ("global", settings.web_push_daily_limit)):
        try:
            result = db.web_push_limits.update_one(
                {"_id": now.date().isoformat() + ":" + identity, "attempts": {"$lt": limit}},
                {"$inc": {"attempts": 1}, "$set": {"expires_at": now + timedelta(days=2)}},
                upsert=True,
            )
            if not (result.upserted_id or result.modified_count):
                return False
        except DuplicateKeyError:
            return False
    return True


def submit_push(subscription: dict, payload: dict) -> str:
    """Provider submission, not proof that a handset displayed the message."""
    import requests
    from pywebpush import webpush, WebPushException

    class NoRedirectSession(requests.Session):
        def request(self, *args, **kwargs):
            kwargs["allow_redirects"] = False
            return super().request(*args, **kwargs)

    try:
        validate_endpoint(subscription["endpoint"])
        # Use the validated P-256 key, not a filename interpreted by the SDK.
        from py_vapid import Vapid
        vapid = Vapid.from_string(settings.web_push_private_key.get_secret_value())
        with NoRedirectSession() as session:
            # No environment proxy/netrc credentials sent to an endpoint.
            session.trust_env = False
            response = webpush(
                subscription_info={"endpoint": subscription["endpoint"], "keys": subscription["keys"]},
                data=json.dumps(payload, separators=(",", ":")),
                vapid_private_key=vapid, vapid_claims={"sub": settings.web_push_subject.rstrip("/")},
                ttl=3600, timeout=5, requests_session=session,
            )
        if response.status_code in (404, 410):
            return "expired"
        return "submitted" if 200 <= response.status_code < 300 else "failed"
    except WebPushException as exc:
        if exc.response is not None and exc.response.status_code in (404, 410):
            return "expired"
        return "failed"
    except Exception:
        return "failed"


def remove_expired(subscription: dict):
    db.web_push_subscriptions.delete_one({"_id": subscription["_id"], "generation": subscription["generation"]})


def test_notification(user: dict, endpoint: str, now=None):
    require_enabled(user)
    now = now or datetime.now(timezone.utc)
    sub = active_subscription(user, endpoint)
    if not sub:
        raise HTTPException(404, "This device is not subscribed to your account.")
    claimed = db.web_push_subscriptions.update_one(
        {"_id": sub["_id"], "generation": sub["generation"], "user_id": user["user_id"],
         "$or": [{"last_test_at": {"$exists": False}}, {"last_test_at": {"$lte": now - timedelta(seconds=30)}}]},
        {"$set": {"last_test_at": now}},
    )
    if claimed.modified_count != 1:
        raise HTTPException(429, "Wait 30 seconds before sending another test.")
    if not reserve_attempt(user["user_id"], now):
        raise HTTPException(429, "Daily notification limit reached.")
    outcome = submit_push(sub, {"kind": "test"})
    if outcome == "expired":
        remove_expired(sub)
    return {"status": outcome}


def process_push_once(now=None) -> int:
    if not configured():
        return 0
    now = now or datetime.now(timezone.utc)
    cutoff = now - timedelta(hours=24)
    db.orders.update_many({"push_pending": True, "created_at": {"$lt": cutoff}},
                          {"$set": {"push_pending": False}})
    orders = db.orders.find({"push_pending": True, "created_at": {"$gte": cutoff}},
                            {"_id": 0, "order_id": 1, "user_id": 1, "created_at": 1,
                             "timeline": 1, "status": 1}).sort("created_at", 1).limit(20)
    processed = 0
    for order in orders:
        owner = order["user_id"]
        identifier = {"order_id": order["order_id"], "user_id": owner}
        user = db.users.find_one({"user_id": owner}, {"auth_type": 1})
        if not user or not permitted(user):
            db.orders.update_one(identifier, {"$set": {"push_pending": False}})
            continue
        subscriptions = list(db.web_push_subscriptions.find({
            "user_id": owner, "key_id": key_id(), "created_at": {"$lte": order["created_at"]},
        }).limit(MAX_DEVICES))
        for event in order.get("timeline", []):
            status = event.get("status")
            if status not in STATUS_TEXT:
                continue
            for sub in subscriptions:
                attempt = endpoint_id(order["order_id"] + ":" + status + ":" + sub["generation"])
                try:
                    db.web_push_attempts.insert_one({
                        "_id": attempt, "order_id": order["order_id"], "status": status,
                        "outcome": "sending", "expires_at": now + timedelta(days=7),
                    })
                except DuplicateKeyError:
                    continue
                if not db.web_push_subscriptions.find_one({"_id": sub["_id"], "generation": sub["generation"], "user_id": owner}):
                    outcome = "not_sent"
                elif not reserve_attempt(owner, now):
                    outcome = "daily_limit"
                else:
                    # Fixed status and pseudonymous tag only; no identity, meal,
                    # address, price, profile or model-generated text.
                    outcome = submit_push(sub, {"kind": "order", "status": status,
                                               "order_tag": endpoint_id(order["order_id"])[:16]})
                    if outcome == "expired":
                        remove_expired(sub)
                db.web_push_attempts.update_one({"_id": attempt}, {"$set": {"outcome": outcome}})
                processed += 1
                if processed >= 6:
                    return processed
        if order["status"] in TERMINAL or not subscriptions:
            db.orders.update_one(identifier, {"$set": {"push_pending": False}})
    return processed


async def run_push_worker(stop_event: asyncio.Event):
    while not stop_event.is_set():
        try:
            await asyncio.to_thread(process_push_once)
        except Exception as exc:
            logger.warning("Web Push worker interrupted (%s)", type(exc).__name__)
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=3.0)
        except asyncio.TimeoutError:
            continue
