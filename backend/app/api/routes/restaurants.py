from typing import Any
import re

from fastapi import APIRouter, Depends, HTTPException, Query
from pymongo.errors import PyMongoError

from backend.app.api.deps import get_current_user
from backend.app.db.mongodb import db
from backend.app.services.delivery import delivery_estimate, restaurant_is_open
from backend.app.services.safety import dish_violations, is_dish_eligible

router = APIRouter(prefix="/restaurants", tags=["Restaurants and menus"])


def _restaurant_summary(restaurant: dict[str, Any], user: dict[str, Any], max_price: int | None, veg_only: bool | None, max_eta: int | None) -> dict[str, Any] | None:
    profile = user.get("profile", {})
    candidate_dishes = list(db.dishes.find({"restaurant_id": restaurant["id"]}, {"_id": 0}))
    eligible = []
    for dish in candidate_dishes:
        if not is_dish_eligible(dish, profile):
            continue
        if veg_only is True and dish.get("veg_type") != "veg":
            continue
        if max_price is not None and int(dish.get("price", 0)) > max_price:
            continue
        eta = delivery_estimate(restaurant, profile, int(dish["prep_minutes"]))
        if max_eta is not None and eta["eta_minutes"] > max_eta:
            continue
        eligible.append((dish, eta))
    if not eligible:
        return None
    eta_min = min(x[1]["eta_minutes"] for x in eligible)
    return {
        "id": restaurant["id"], "name": restaurant["name"], "city": restaurant["city"],
        "cuisine": restaurant["cuisine"], "description": restaurant.get("description", ""),
        "rating": restaurant.get("rating"), "price_band": restaurant.get("price_band"),
        "open_hours": restaurant.get("open_hours"), "is_open": restaurant_is_open(restaurant),
        "matching_dish_count": len(eligible),
        "lowest_dish_price": min(int(x[0]["price"]) for x in eligible),
        "minimum_eta_minutes": eta_min,
        "distance_km": min(x[1]["distance_km"] for x in eligible),
        "distance_source": eligible[0][1]["distance_source"],
    }


@router.get("")
def search_restaurants(
    city: str | None = None,
    cuisine: str | None = None,
    query: str | None = Query(default=None, max_length=100),
    veg: bool | None = None,
    max_price: int | None = Query(default=None, ge=0, le=100000),
    min_rating: float | None = Query(default=None, ge=0, le=5),
    max_eta_minutes: int | None = Query(default=None, ge=1, le=240),
    open_only: bool = True,
    limit: int = Query(default=30, ge=1, le=100),
    user: dict = Depends(get_current_user),
):
    profile = user.get("profile", {})
    chosen_city = (city or profile.get("city") or "").strip().title()
    mongo_filter: dict[str, Any] = {"city": chosen_city} if chosen_city else {}
    if cuisine:
        mongo_filter["cuisine"] = {"$regex": f"^{re.escape(cuisine.strip())}$", "$options": "i"}
    if min_rating is not None:
        mongo_filter["rating"] = {"$gte": min_rating}
    if query:
        mongo_filter["$or"] = [
            {"name": {"$regex": re.escape(query.strip()), "$options": "i"}},
            {"cuisine": {"$regex": re.escape(query.strip()), "$options": "i"}},
            {"description": {"$regex": re.escape(query.strip()), "$options": "i"}},
        ]
    try:
        restaurants = list(db.restaurants.find(mongo_filter, {"_id": 0}).limit(120))
        output = []
        for restaurant in restaurants:
            is_open = restaurant_is_open(restaurant)
            if open_only and not is_open:
                continue
            summary = _restaurant_summary(restaurant, user, max_price, veg, max_eta_minutes)
            if summary:
                output.append(summary)
        output.sort(key=lambda x: (-float(x.get("rating") or 0), x["minimum_eta_minutes"], x["lowest_dish_price"]))
        return {"count": len(output[:limit]), "city": chosen_city, "filters": {
            "cuisine": cuisine, "veg": veg, "max_price": max_price,
            "min_rating": min_rating, "max_eta_minutes": max_eta_minutes, "open_only": open_only,
        }, "restaurants": output[:limit]}
    except PyMongoError:
        raise HTTPException(status_code=503, detail="Restaurant search is temporarily unavailable.")


@router.get("/{restaurant_id}")
def restaurant_detail(restaurant_id: str, user: dict = Depends(get_current_user)):
    restaurant = db.restaurants.find_one({"id": restaurant_id}, {"_id": 0})
    if restaurant is None:
        raise HTTPException(status_code=404, detail="Restaurant not found.")
    return {**restaurant, "currently_open": restaurant_is_open(restaurant)}


@router.get("/{restaurant_id}/menu")
def get_menu(
    restaurant_id: str,
    max_price: int | None = Query(default=None, ge=0, le=100000),
    max_eta_minutes: int | None = Query(default=None, ge=1, le=240),
    include_ineligible: bool = False,
    user: dict = Depends(get_current_user),
):
    restaurant = db.restaurants.find_one({"id": restaurant_id}, {"_id": 0})
    if restaurant is None:
        raise HTTPException(status_code=404, detail="Restaurant not found.")
    dishes = list(db.dishes.find({"restaurant_id": restaurant_id}, {"_id": 0}).sort("rating", -1))
    menu = []
    for dish in dishes:
        violations = dish_violations(dish, user.get("profile", {}))
        eta = delivery_estimate(restaurant, user.get("profile", {}), int(dish["prep_minutes"]))
        if not include_ineligible and violations:
            continue
        if max_price is not None and int(dish["price"]) > max_price:
            continue
        if max_eta_minutes is not None and eta["eta_minutes"] > max_eta_minutes:
            continue
        menu.append({**dish, "eligible": not violations, "safety_violations": violations, "eta": eta})
    return {
        "restaurant": {"id": restaurant["id"], "name": restaurant["name"], "city": restaurant["city"], "cuisine": restaurant["cuisine"]},
        "currently_open": restaurant_is_open(restaurant),
        "orderable": restaurant_is_open(restaurant),
        "count": len(menu), "dishes": menu,
    }
