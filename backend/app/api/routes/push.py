"""Authenticated subscription management. No endpoint or keys returned to clients."""
from fastapi import APIRouter, Depends
from backend.app.api.deps import get_current_user
from backend.app.services.commerce import user_lock
from backend.app.services import web_push as push

router = APIRouter(prefix="/push", tags=["Web Push"])


@router.get("/config")
def config(user=Depends(get_current_user)):
    enabled = push.permitted(user) and push.configured()
    return {"enabled": enabled, "public_key": push.public_key() if enabled else None}


@router.post("/subscribe")
def subscribe(data: push.SubscriptionInput, user=Depends(get_current_user)):
    with user_lock(user["user_id"]):
        return push.subscribe(user, data)


@router.post("/status")
def status(data: push.EndpointInput, user=Depends(get_current_user)):
    return {"active": bool(push.active_subscription(user, data.endpoint))}


@router.post("/unsubscribe")
def unsubscribe(data: push.EndpointInput, user=Depends(get_current_user)):
    with user_lock(user["user_id"]):
        return push.unsubscribe(user, data.endpoint)


@router.post("/test")
def test(data: push.EndpointInput, user=Depends(get_current_user)):
    return push.test_notification(user, data.endpoint)
