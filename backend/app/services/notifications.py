"""Optional outbound SMS plus status metadata. No network calls in checkout.

The order timeline is the durable source of truth. A separate worker claims one
attempt per status before sending. It never retries ambiguous network failures,
so a restart cannot knowingly send the same event twice.
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import logging
import re

import httpx
from pymongo.errors import DuplicateKeyError

from backend.app.core.config import settings
from backend.app.db.mongodb import db
from backend.app.schemas.auth import normalize_mobile

logger = logging.getLogger(__name__)
STATUS_TEXT = {
    "PLACED": "Order placed",
    "ACCEPTED": "Order accepted",
    "PREPARING": "Food is preparing",
    "OUT_FOR_DELIVERY": "Order out for delivery",
    "DELIVERED": "Order delivered",
    "CANCELLED": "Order cancelled",
}
TERMINAL = {"DELIVERED", "CANCELLED"}


def configured() -> bool:
    return bool(
        settings.sms_enabled
        and re.fullmatch(r"AC[0-9a-fA-F]{32}", settings.twilio_account_sid)
        and settings.twilio_auth_token
        and re.fullmatch(r"\+[1-9][0-9]{7,14}", settings.twilio_from_number)
        and settings.sms_allowed_numbers
        and 1 <= settings.sms_daily_limit <= 100
    )


def allowed_number(user: dict) -> str | None:
    if not configured() or user.get("auth_type") == "evaluation":
        return None
    profile = user.get("profile") or {}
    if profile.get("sms_opt_in") is not True:
        return None
    try:
        number = normalize_mobile(profile.get("mobile_number"))
    except (ValueError, AttributeError):
        return None
    if not number or number not in settings.sms_allowed_numbers:
        return None
    return number


def recipient_key(number: str) -> str:
    # Store a keyed fingerprint in orders, not the phone number itself.
    return hmac.new(settings.jwt_secret_key.encode(), number.encode(), hashlib.sha256).hexdigest()


def sms_availability(user: dict) -> str:
    if not configured():
        return "in_app_only"
    if not (user.get("profile") or {}).get("sms_opt_in"):
        return "not_opted_in"
    return "ready" if allowed_number(user) else "not_authorized"


def order_sms_fields(user: dict) -> dict:
    number = allowed_number(user)
    return {
        "sms_requested": bool(number),
        "sms_pending": bool(number),
        "sms_recipient_key": recipient_key(number) if number else None,
        "sms_status": {},
    }


def reserve_daily_attempt(now: datetime) -> bool:
    # A UTC-day cap limits costs even if someone repeatedly orders using an
    # allowlisted demo number. MongoDB's unique _id makes this an atomic cap.
    try:
        result = db.sms_daily_limits.update_one(
            {"_id": now.date().isoformat(), "attempts": {"$lt": settings.sms_daily_limit}},
            {"$inc": {"attempts": 1}},
            upsert=True,
        )
        return bool(result.modified_count or result.upserted_id)
    except DuplicateKeyError:
        return False


def submit_sms(number: str, order_id: str, status: str) -> str:
    # Fixed application-authored messages only. Do not include name, address,
    # food profile, raw menu descriptions, or arbitrary user/model text.
    short_id = re.sub(r"[^a-zA-Z0-9]", "", order_id)[:8]
    body = f"Twiggy demo: {STATUS_TEXT[status]}. Order {short_id}. Simulated order only."
    try:
        response = httpx.post(
            f"https://api.twilio.com/2010-04-01/Accounts/{settings.twilio_account_sid}/Messages.json",
            auth=(settings.twilio_account_sid, settings.twilio_auth_token),
            data={"To": number, "From": settings.twilio_from_number, "Body": body},
            timeout=5.0,
        )
        response.raise_for_status()
        result = response.json()
        if not result.get("sid") or result.get("status") in {"failed", "undelivered", "canceled"}:
            return "failed"
        # An API acceptance is not a handset delivery receipt.
        return "submitted"
    except (httpx.HTTPError, ValueError, AttributeError):
        # Never log provider body, credentials, or recipient.
        return "failed"


def process_sms_once(now: datetime | None = None) -> int:
    if not configured():
        return 0
    now = now or datetime.now(timezone.utc)
    cutoff = now - timedelta(hours=24)
    # No historical backfill after a long outage. Cap the work per pass.
    db.orders.update_many(
        {"sms_pending": True, "created_at": {"$lt": cutoff}},
        {"$set": {"sms_pending": False}},
    )
    orders = db.orders.find(
        {"sms_pending": True, "created_at": {"$gte": cutoff}},
        {"_id": 0, "order_id": 1, "user_id": 1, "status": 1, "timeline": 1,
         "sms_recipient_key": 1, "sms_status": 1},
    ).sort("created_at", 1).limit(20)
    processed = 0
    for order in orders:
        identifier = {"order_id": order["order_id"], "user_id": order["user_id"]}
        for event in order.get("timeline", []):
            status = event.get("status")
            if status not in STATUS_TEXT or status in order.get("sms_status", {}):
                continue
            field = f"sms_status.{status}"
            # Durable atomic claim. A crash/timeout remains ambiguous rather than
            # retrying and potentially sending a duplicate.
            claimed = db.orders.update_one(
                {**identifier, "sms_pending": True, field: {"$exists": False}},
                {"$set": {field: "sending"}},
            )
            if claimed.modified_count != 1:
                continue
            user = db.users.find_one({"user_id": order["user_id"]}, {"_id": 0, "profile": 1, "auth_type": 1}) or {}
            number = allowed_number(user)
            if not number or recipient_key(number) != order.get("sms_recipient_key"):
                outcome = "not_sent"
            elif not reserve_daily_attempt(now):
                outcome = "daily_limit"
            else:
                outcome = submit_sms(number, order["order_id"], status)
            db.orders.update_one(identifier, {"$set": {field: outcome}})
            processed += 1
            # Bound shutdown latency and leave remaining events for the next pass.
            if processed >= 6:
                return processed
        if order["status"] in TERMINAL:
            db.orders.update_one(identifier, {"$set": {"sms_pending": False}})
    return processed


async def run_sms_worker(stop_event: asyncio.Event) -> None:
    while not stop_event.is_set():
        try:
            await asyncio.to_thread(process_sms_once)
        except Exception as exc:
            logger.warning("SMS worker interrupted (%s)", type(exc).__name__)
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=3.0)
        except asyncio.TimeoutError:
            continue
