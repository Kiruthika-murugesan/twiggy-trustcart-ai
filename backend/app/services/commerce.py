"""Shared cart and order calculations. All queries are scoped to the authenticated user."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from typing import Any
from uuid import uuid4
from functools import wraps
from threading import RLock

from fastapi import HTTPException
from pymongo import ReturnDocument
from pymongo.errors import PyMongoError

from backend.app.db.mongodb import db
from backend.app.services.delivery import delivery_estimate, restaurant_is_open
from backend.app.services.safety import dish_violations
from backend.app.services.notifications import order_sms_fields
from backend.app.services.web_push import order_push_fields

CONFIRMATION_TTL_MINUTES = 10
HIGH_VALUE_CONFIRMATION_THRESHOLD = 2000

# With one API worker, serialize all cart and order mutations for a given user.
# A fixed set of locks avoids retaining one lock for every evaluation account.
_MUTATION_LOCKS = [RLock() for _ in range(256)]

def user_lock(user_id):
    return _MUTATION_LOCKS[hash(user_id) % len(_MUTATION_LOCKS)]

def user_mutation(fn):
    @wraps(fn)
    def wrapped(user, *args, **kwargs):
        with user_lock(user["user_id"]):
            latest = db.users.find_one({"user_id": user["user_id"]}, {"_id": 0, "password_hash": 0})
            if latest is None:
                raise HTTPException(401, "Authenticated user no longer exists.")
            return fn(latest, *args, **kwargs)
    return wrapped


# A demo wallet is enabled only when the user explicitly adds simulated funds.
# Orders are the debit ledger; a permitted cancellation excludes that debit.
# No separate subtraction/refund write can get lost or double-apply.
MAX_WALLET_CREDIT = 1_000_000_000

def wallet_status(user: dict[str, Any]) -> dict[str, Any]:
    credit = user.get("demo_wallet_credit")
    if credit is None:
        return {"enabled": False, "balance": 0, "credited": 0, "spent": 0}
    rows = db.orders.aggregate([
        {"$match": {"user_id": user["user_id"], "demo_wallet_charged": True,
                    "status": {"$ne": "CANCELLED"}}},
        {"$group": {"_id": None, "spent": {"$sum": "$total"}}},
    ])
    spent = int(next(iter(rows), {}).get("spent", 0))
    return {"enabled": True, "balance": int(credit) - spent,
            "credited": int(credit), "spent": spent}


@user_mutation
def get_wallet(user: dict[str, Any]) -> dict[str, Any]:
    return wallet_status(user)


@user_mutation
def top_up_wallet(user: dict[str, Any], amount: int) -> dict[str, Any]:
    if type(amount) is not int or not 1 <= amount <= 100_000:
        raise HTTPException(422, "Enter a whole demo amount from ₹1 to ₹100,000.")
    if int(user.get("demo_wallet_credit") or 0) + amount > MAX_WALLET_CREDIT:
        raise HTTPException(422, "The demo wallet credit limit has been reached.")
    # The shared user lock serializes top-up and checkout on the deployed
    # single worker. Invalidate old previews before changing the wallet.
    db.confirmations.update_many(
        {"user_id": user["user_id"], "consumed_at": None},
        {"$set": {"consumed_at": utcnow()}},
    )
    updated = db.users.find_one_and_update(
        {"user_id": user["user_id"]},
        {"$inc": {"demo_wallet_credit": amount}},
        projection={"_id": 0, "password_hash": 0},
        return_document=ReturnDocument.AFTER,
    )
    if updated is None:
        raise HTTPException(401, "Authenticated user no longer exists.")
    return wallet_status(updated)


def require_wallet_funds(user: dict[str, Any], total: int) -> bool:
    wallet = wallet_status(user)
    if wallet["enabled"] and total > wallet["balance"]:
        raise HTTPException(409, (
            f"Insufficient demo wallet balance. Order total ₹{total}; "
            f"available ₹{wallet['balance']}; shortfall ₹{total - wallet['balance']}. "
            "Reduce the cart, choose cheaper food, or add demo funds. No order was placed."
        ))
    return wallet["enabled"]


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def get_dish_or_404(dish_id: str) -> dict[str, Any]:
    dish = db.dishes.find_one({"id": dish_id}, {"_id": 0})
    if dish is None:
        raise HTTPException(status_code=404, detail="Dish not found.")
    return dish


def get_restaurant_or_404(restaurant_id: str) -> dict[str, Any]:
    restaurant = db.restaurants.find_one({"id": restaurant_id}, {"_id": 0})
    if restaurant is None:
        raise HTTPException(status_code=404, detail="Restaurant not found.")
    return restaurant


def cart_items_for_user(user: dict[str, Any]) -> list[dict[str, Any]]:
    cart = db.carts.find_one({"user_id": user["user_id"]}, {"_id": 0})
    if not cart:
        return []
    return cart.get("items", [])


def calculate_cart(user: dict[str, Any], items: list[dict[str, Any]]) -> dict[str, Any]:
    profile = user.get("profile", {})
    result_items: list[dict[str, Any]] = []
    subtotal = 0
    total_quantity = 0
    restaurant = None
    for row in items:
        dish = get_dish_or_404(row["dish_id"])
        violations = dish_violations(dish, profile)
        if violations:
            raise HTTPException(status_code=409, detail={"message": "A cart item no longer satisfies the user's food profile.", "dish_id": dish["id"], "violations": violations})
        restaurant = get_restaurant_or_404(dish["restaurant_id"])
        if not restaurant_is_open(restaurant):
            raise HTTPException(status_code=409, detail=f"{restaurant['name']} is closed and cannot accept orders.")
        if profile.get("city") and restaurant.get("city") != profile["city"]:
            raise HTTPException(status_code=409, detail="Restaurant is outside your delivery city.")
        quantity = int(row["quantity"])
        if not 1 <= quantity <= 20:
            raise HTTPException(status_code=422, detail="Quantity must be between 1 and 20.")
        line_total = int(dish["price"]) * quantity
        eta = delivery_estimate(restaurant, profile, int(dish["prep_minutes"]))
        subtotal += line_total
        total_quantity += quantity
        result_items.append({
            "dish_id": dish["id"], "restaurant_id": dish["restaurant_id"],
            "dish_name": dish["name"], "quantity": quantity,
            "unit_price": int(dish["price"]), "line_total": line_total,
            "veg_type": dish["veg_type"], "jain_friendly": dish.get("jain_friendly", False), "spice_level": dish["spice_level"],
            "allergens": dish.get("allergens", []), "eta": eta,
        })
    max_eta = max((item["eta"]["eta_minutes"] for item in result_items), default=0)
    return {
        "user_id": user["user_id"],
        "restaurant": ({"id": restaurant["id"], "name": restaurant["name"], "city": restaurant["city"]} if restaurant else None),
        "items": result_items,
        "item_count": total_quantity,
        "subtotal": subtotal,
        "delivery_fee": 0,
        "total": subtotal,
        "estimated_delivery_minutes": max_eta,
        "within_default_budget": subtotal <= int(profile.get("default_budget", 500)),
        "default_budget": int(profile.get("default_budget", 500)),
    }


def save_cart(user_id: str, items: list[dict[str, Any]]) -> None:
    db.confirmations.update_many({"user_id": user_id, "consumed_at": None}, {"$set": {"consumed_at": utcnow()}})
    db.carts.update_one(
        {"user_id": user_id},
        {"$set": {"items": items, "updated_at": utcnow()}, "$setOnInsert": {"created_at": utcnow()}},
        upsert=True,
    )


@user_mutation
def add_item(user: dict[str, Any], dish_id: str, quantity: int) -> dict[str, Any]:
    if not 1 <= quantity <= 20:
        raise HTTPException(status_code=422, detail="Quantity must be between 1 and 20.")
    dish = get_dish_or_404(dish_id)
    violations = dish_violations(dish, user.get("profile", {}))
    if violations:
        raise HTTPException(status_code=422, detail={"message": "Dish blocked by TrustCart Safety Shield.", "dish_id": dish_id, "violations": violations})
    restaurant = get_restaurant_or_404(dish["restaurant_id"])
    if not restaurant_is_open(restaurant):
        raise HTTPException(status_code=409, detail=f"{restaurant['name']} is closed and cannot accept orders.")

    items = cart_items_for_user(user)
    existing_restaurant_ids = {row.get("restaurant_id") for row in items}
    if existing_restaurant_ids and dish["restaurant_id"] not in existing_restaurant_ids:
        raise HTTPException(status_code=409, detail="A cart can contain dishes from one restaurant only. Clear the cart before choosing another restaurant.")
    existing = next((row for row in items if row["dish_id"] == dish_id), None)
    if existing:
        if existing["quantity"] + quantity > 20:
            raise HTTPException(status_code=422, detail="Maximum quantity per dish is 20.")
        existing["quantity"] += quantity
    else:
        items.append({"dish_id": dish_id, "restaurant_id": dish["restaurant_id"], "quantity": quantity})
    cart = calculate_cart(user, items)
    save_cart(user["user_id"], items)
    return cart


@user_mutation
def update_item(user: dict[str, Any], dish_id: str, quantity: int) -> dict[str, Any]:
    items = cart_items_for_user(user)
    found = False
    updated = []
    for row in items:
        if row["dish_id"] == dish_id:
            found = True
            if quantity > 0:
                updated.append({**row, "quantity": quantity})
        else:
            updated.append(row)
    if not found:
        raise HTTPException(status_code=404, detail="This dish is not in your cart.")
    cart = calculate_cart(user, updated)
    save_cart(user["user_id"], updated)
    return cart

@user_mutation
def clear_items(user: dict[str, Any]) -> dict[str, Any]:
    save_cart(user["user_id"], [])
    return calculate_cart(user, [])

@user_mutation
def replace_single_item(user: dict[str, Any], expected_dish_id: str, dish_id: str,
                        quantity: int, constraints: dict[str, Any]) -> dict[str, Any]:
    """Replace one reviewed line. Validate the proposed cart before persisting."""
    current = cart_items_for_user(user)
    if len(current) != 1 or current[0]["dish_id"] != expected_dish_id:
        raise HTTPException(status_code=409, detail="Cart changed. Review it before attempting a swap.")
    dish = get_dish_or_404(dish_id)
    items = [{"dish_id": dish_id, "restaurant_id": dish["restaurant_id"], "quantity": quantity}]
    cart = calculate_cart(user, items)
    from backend.app.services.genie import Intent, cart_valid
    if not cart_valid(cart, Intent.model_validate(constraints)):
        raise HTTPException(status_code=422, detail="Replacement does not satisfy your requested limits.")
    save_cart(user["user_id"], items)
    return cart


def cart_fingerprint(cart: dict[str, Any]) -> str:
    # Bind the authorization to both quantities and server-calculated prices.
    stable = {
        "restaurant": cart.get("restaurant", {}).get("id") if cart.get("restaurant") else None,
        "items": [
            {
                "dish_id": x["dish_id"],
                "restaurant_id": x["restaurant_id"],
                "quantity": x["quantity"],
                "unit_price": x["unit_price"],
                "line_total": x["line_total"],
            }
            for x in cart["items"]
        ],
        "subtotal": cart["subtotal"],
        "total": cart["total"],
    }
    encoded = json.dumps(stable, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return sha256(encoded).hexdigest()


@user_mutation
def preview_order(user: dict[str, Any]) -> dict[str, Any]:
    items = cart_items_for_user(user)
    if not items:
        raise HTTPException(status_code=409, detail="Your cart is empty.")
    cart = calculate_cart(user, items)
    require_wallet_funds(user, cart["total"])
    now = utcnow()
    confirmation_id = str(uuid4())
    expires_at = now + timedelta(minutes=CONFIRMATION_TTL_MINUTES)
    db.confirmations.insert_one({
        "confirmation_id": confirmation_id,
        "user_id": user["user_id"],
        "cart_fingerprint": cart_fingerprint(cart),
        "cart_snapshot": cart,
        "total": cart["total"],
        "created_at": now,
        "expires_at": expires_at,
        "consumed_at": None,
    })
    return {
        **cart,
        "confirmation_id": confirmation_id,
        "expires_at": expires_at,
        "requires_explicit_confirmation": True,
        "requires_high_value_confirmation": cart["total"] > HIGH_VALUE_CONFIRMATION_THRESHOLD,
        "message": "Review this cart and explicitly confirm before placing the order.",
    }


@user_mutation
def place_order(user: dict[str, Any], confirmation_id: str, high_value_confirmed: bool) -> dict[str, Any]:
    now = utcnow()
    confirmation = db.confirmations.find_one({
        "confirmation_id": confirmation_id,
        "user_id": user["user_id"],
        "consumed_at": None,
        "expires_at": {"$gt": now},
    })
    if confirmation is None:
        raise HTTPException(status_code=409, detail="Confirmation ID is invalid, expired, already used, or belongs to another user. Preview the order again.")

    if int(confirmation["total"]) > HIGH_VALUE_CONFIRMATION_THRESHOLD and not high_value_confirmed:
        raise HTTPException(status_code=428, detail="Orders above ₹2,000 require an additional explicit confirmation. Set high_value_confirmed=true only after the user confirms the higher amount.")

    current_items = cart_items_for_user(user)
    if not current_items:
        raise HTTPException(status_code=409, detail="Your cart is empty. Preview the order again.")
    current_cart = calculate_cart(user, current_items)
    if cart_fingerprint(current_cart) != confirmation["cart_fingerprint"]:
        raise HTTPException(status_code=409, detail="Your cart changed after preview. Generate a new confirmation ID.")

    charge_wallet = require_wallet_funds(user, current_cart["total"])

    consumed = db.confirmations.find_one_and_update(
        {"confirmation_id": confirmation_id, "user_id": user["user_id"], "consumed_at": None, "expires_at": {"$gt": now}},
        {"$set": {"consumed_at": now}},
        return_document=ReturnDocument.BEFORE,
    )
    if consumed is None:
        raise HTTPException(status_code=409, detail="Confirmation ID has already been used or expired.")

    snapshot = confirmation["cart_snapshot"]
    order_id = str(uuid4())
    order = {
        "order_id": order_id,
        "user_id": user["user_id"],
        "restaurant": snapshot["restaurant"],
        "items": snapshot["items"],
        "subtotal": snapshot["subtotal"],
        "delivery_fee": snapshot["delivery_fee"],
        "total": snapshot["total"],
        "estimated_delivery_minutes": snapshot["estimated_delivery_minutes"],
        "status": "PLACED",
        "demo_wallet_charged": charge_wallet,
        **order_sms_fields(user),
        **order_push_fields(user),
        "status_updated_at": now,
        "created_at": now,
        "timeline": [{"status": "PLACED", "at": now}],
    }
    db.orders.insert_one(order)
    save_cart(user["user_id"], [])
    return serialize_order(order)


def serialize_order(order: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in order.items()
            if key not in {"_id", "sms_pending", "sms_recipient_key", "push_pending"}}


@user_mutation
def cancel_owned_order(user: dict[str, Any], order_id: str) -> dict[str, Any]:
    # Share the checkout/top-up lock. Cancellation restores the wallet debit
    # by changing the order status; no separate refund mutation is needed.
    order = db.orders.find_one({"order_id": order_id, "user_id": user["user_id"]})
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found.")
    if order["status"] not in {"PLACED", "ACCEPTED"}:
        raise HTTPException(status_code=409, detail=f"Orders cannot be cancelled once they reach {order['status']}.")
    now = utcnow()
    result = db.orders.update_one(
        {"order_id": order_id, "user_id": user["user_id"], "status": {"$in": ["PLACED", "ACCEPTED"]}},
        {"$set": {"status": "CANCELLED", "status_updated_at": now}, "$push": {"timeline": {"status": "CANCELLED", "at": now}}},
    )
    if result.modified_count != 1:
        raise HTTPException(status_code=409, detail="The order status changed before cancellation. Refresh the order and try again if it is still cancellable.")
    updated = db.orders.find_one({"order_id": order_id, "user_id": user["user_id"]}, {"_id": 0})
    return serialize_order(updated)


@user_mutation
def reorder_previous(user: dict[str, Any], order_id: str) -> dict[str, Any]:
    """Rebuild a past delivered order at current prices, never checkout."""
    order = db.orders.find_one({"order_id": order_id, "user_id": user["user_id"]}, {"_id": 0})
    if order is None:
        raise HTTPException(404, "Order not found.")
    if order["status"] != "DELIVERED":
        raise HTTPException(409, "Only delivered orders can be reordered.")
    if cart_items_for_user(user):
        raise HTTPException(409, "Your cart is not empty. Review or clear it before reordering.")
    items = []
    for old in order.get("items", []):
        dish = get_dish_or_404(old["dish_id"])
        items.append({"dish_id": dish["id"], "restaurant_id": dish["restaurant_id"],
                      "quantity": old["quantity"]})
    if not items or len({item["restaurant_id"] for item in items}) != 1:
        raise HTTPException(409, "Past order is no longer available from one restaurant.")
    # Recalculate with current diet, allergens, city, opening hours, quantity,
    # catalogue prices and ETA. No partial cart is saved on a validation error.
    cart = calculate_cart(user, items)
    save_cart(user["user_id"], items)
    return cart
