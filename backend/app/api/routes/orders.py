from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pymongo.errors import PyMongoError

from backend.app.api.deps import get_current_user
from backend.app.db.mongodb import db
from backend.app.schemas.commerce import PlaceOrderRequest
from backend.app.services.commerce import place_order as create_order_from_confirmation, preview_order, serialize_order, cancel_owned_order, reorder_previous
from backend.app.services.feedback import DishRatingInput, rate_dish, customer_ratings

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
    return {"count": len(orders), "orders": [serialize_order(order) for order in orders]}


@router.get("/customer-ratings")
def list_customer_ratings(restaurant_id: str = Query(min_length=2, max_length=40), user: dict = Depends(get_current_user)):
    return customer_ratings(restaurant_id)


@router.post("/{order_id}/ratings", status_code=201)
def save_dish_rating(order_id: str, payload: DishRatingInput, user: dict = Depends(get_current_user)):
    return rate_dish(user, order_id, payload)


@router.post("/{order_id}/reorder")
def reorder(order_id: str, user: dict = Depends(get_current_user)):
    return reorder_previous(user, order_id)


@router.get("/{order_id}")
def get_order(order_id: str, user: dict = Depends(get_current_user)):
    order = db.orders.find_one({"order_id": order_id, "user_id": user["user_id"]}, {"_id": 0})
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found.")
    return serialize_order(order)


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
    return cancel_owned_order(user, order_id)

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
