"""Verified simulated-order ratings; no review text enters the LLM or MCP tools."""
from datetime import datetime, timezone

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

from backend.app.db.mongodb import db


class DishRatingInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    dish_id: str = Field(min_length=2, max_length=40)
    stars: int = Field(strict=True, ge=1, le=5)
    comment: str = Field(default="", max_length=400)


def rate_dish(user: dict, order_id: str, payload: DishRatingInput) -> dict:
    owner = {"order_id": order_id, "user_id": user["user_id"]}
    order = db.orders.find_one(owner, {"_id": 0, "status": 1, "items": 1})
    if order is None:
        raise HTTPException(404, "Order not found.")
    if order["status"] != "DELIVERED":
        raise HTTPException(409, "You can rate dishes only after delivery.")
    if not any(item["dish_id"] == payload.dish_id for item in order.get("items", [])):
        raise HTTPException(422, "This dish was not in your order.")
    review = {"dish_id": payload.dish_id, "stars": payload.stars,
              "comment": payload.comment.strip(), "created_at": datetime.now(timezone.utc)}
    result = db.orders.update_one(
        {**owner, "status": "DELIVERED", "items.dish_id": payload.dish_id,
         "dish_ratings": {"$not": {"$elemMatch": {"dish_id": payload.dish_id}}}},
        {"$push": {"dish_ratings": review}},
    )
    if result.modified_count != 1:
        raise HTTPException(409, "This dish has already been rated in this order.")
    return review


def customer_ratings(restaurant_id: str) -> dict:
    # Only counts and means, never names, phone numbers, account IDs or comments.
    rows = db.orders.aggregate([
        {"$match": {"status": "DELIVERED", "restaurant.id": restaurant_id, "dish_ratings.0": {"$exists": True}}},
        {"$unwind": "$dish_ratings"},
        {"$group": {"_id": "$dish_ratings.dish_id", "average": {"$avg": "$dish_ratings.stars"},
                    "count": {"$sum": 1}}},
    ])
    return {"ratings": [{"dish_id": row["_id"], "average": round(row["average"], 1),
                         "count": row["count"]} for row in rows]}
