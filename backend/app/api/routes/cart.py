from fastapi import APIRouter, Depends, HTTPException
from pymongo.errors import PyMongoError

from backend.app.api.deps import get_current_user
from backend.app.db.mongodb import db
from backend.app.schemas.commerce import AddCartItemRequest, UpdateCartItemRequest
from backend.app.services.commerce import add_item, cart_items_for_user, calculate_cart, save_cart, update_item, clear_items

router = APIRouter(prefix="/cart", tags=["Cart"])


@router.get("")
def view_cart(user: dict = Depends(get_current_user)):
    items = cart_items_for_user(user)
    return calculate_cart(user, items)


@router.post("/items")
def add_cart_item(payload: AddCartItemRequest, user: dict = Depends(get_current_user)):
    return add_item(user, payload.dish_id, payload.quantity)


@router.patch("/items/{dish_id}")
def update_cart_item(dish_id: str, payload: UpdateCartItemRequest, user: dict = Depends(get_current_user)):
    return update_item(user, dish_id, payload.quantity)


@router.delete("/items/{dish_id}")
def remove_cart_item(dish_id: str, user: dict = Depends(get_current_user)):
    return update_item(user, dish_id, 0)


@router.delete("")
def clear_cart(user: dict = Depends(get_current_user)):
    return clear_items(user)
