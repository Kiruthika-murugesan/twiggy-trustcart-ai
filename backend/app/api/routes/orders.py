from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pymongo.errors import PyMongoError

from backend.app.api.deps import get_current_user
from backend.app.db.mongodb import db
from backend.app.schemas.commerce import PlaceOrderRequest
from backend.app.services.commerce import place_order as create_order_from_confirmation, preview_order, serialize_order

router = APIRouter(prefix="/orders", tags=["Orders and tracking"])


@router.post("/preview")
def order_preview(user: dict = Depends(get_current_user)):
    return preview_order(user)


@router.post("")
def create_order(payload: PlaceOrderRequest, user: dict = Depends(get_current_user)):
    return create_order_from_confirmation(user, payload.confirmation_id, payload.high_value_confirmed)


@router.get("")
def list_orders(limit: int = Query(default=20, ge=1, le=100), user: dict = Depends(get_current_user)):
    orders = list(db.orders.find({"user_id": user["user_id"]}, {"_id": 0}).sort("created_at", -1).limit(limit))
    return {"count": len(orders), "orders": orders}


@router.get("/{order_id}")
def get_order(order_id: str, user: dict = Depends(get_current_user)):
    order = db.orders.find_one({"order_id": order_id, "user_id": user["user_id"]}, {"_id": 0})
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found.")
    return order


@router.get("/{order_id}/track")
def track_order(order_id: str, user: dict = Depends(get_current_user)):
    order = db.orders.find_one({"order_id": order_id, "user_id": user["user_id"]}, {"_id": 0})
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found.")
    return {
        "order_id": order["order_id"], "status": order["status"],
        "estimated_delivery_minutes": order.get("estimated_delivery_minutes"),
        "timeline": order.get("timeline", []),
    }


@router.post("/{order_id}/cancel")
def cancel_order(order_id: str, user: dict = Depends(get_current_user)):
    order = db.orders.find_one({"order_id": order_id, "user_id": user["user_id"]})
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found.")
    if order["status"] not in {"PLACED", "ACCEPTED"}:
        raise HTTPException(status_code=409, detail=f"Orders cannot be cancelled once they reach {order['status']}.")
    from datetime import datetime, timezone
    now = datetime.now(timezone.utc)
    result = db.orders.update_one(
        {"order_id": order_id, "user_id": user["user_id"], "status": {"$in": ["PLACED", "ACCEPTED"]}},
        {"$set": {"status": "CANCELLED", "status_updated_at": now}, "$push": {"timeline": {"status": "CANCELLED", "at": now}}},
    )
    if result.modified_count != 1:
        raise HTTPException(status_code=409, detail="The order status changed before cancellation. Refresh the order and try again if it is still cancellable.")
    updated = db.orders.find_one({"order_id": order_id, "user_id": user["user_id"]}, {"_id": 0})
    return updated

@router.get("/{order_id}/events")
async def order_events(order_id: str, request: Request, user: dict = Depends(get_current_user)):
    """Push the authenticated user's simulated status changes until a terminal state."""
    import asyncio
    import json
    from fastapi.encoders import jsonable_encoder
    from fastapi.responses import StreamingResponse
    first=await asyncio.to_thread(track_order,order_id,user)
    async def generate():
        current=first
        previous=None
        # Close a long-lived connection after 2 minutes; client may reconnect.
        for _ in range(60):
            if await request.is_disconnected(): break
            if current["status"]!=previous:
                yield "data: "+json.dumps(jsonable_encoder(current))+"\n\n"
                previous=current["status"]
            else:
                yield ": keepalive\n\n"
            if previous in {"DELIVERED","CANCELLED"}: break
            await asyncio.sleep(2)
            current=await asyncio.to_thread(track_order,order_id,user)
    return StreamingResponse(generate(),media_type="text/event-stream",
                             headers={"Cache-Control":"no-cache","X-Accel-Buffering":"no"})
