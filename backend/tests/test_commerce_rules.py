from datetime import datetime
from zoneinfo import ZoneInfo

from backend.app.services.delivery import delivery_estimate, haversine_km, restaurant_is_open
from backend.app.services.safety import dish_violations, is_dish_eligible


def sample_dish(**overrides):
    dish = {
        "id": "D-TEST", "veg_type": "veg", "jain_friendly": True,
        "allergens": ["dairy"], "price": 150, "prep_minutes": 10,
    }
    dish.update(overrides)
    return dish


def test_vegetarian_profile_blocks_egg_and_nonveg():
    profile = {"diet": "veg", "allergens": []}
    assert is_dish_eligible(sample_dish(), profile)
    assert not is_dish_eligible(sample_dish(veg_type="egg"), profile)
    assert not is_dish_eligible(sample_dish(veg_type="nonveg"), profile)


def test_jain_profile_requires_jain_friendly_vegetarian_dish():
    profile = {"diet": "jain", "allergens": []}
    assert is_dish_eligible(sample_dish(), profile)
    assert not is_dish_eligible(sample_dish(jain_friendly=False), profile)
    assert not is_dish_eligible(sample_dish(veg_type="nonveg", jain_friendly=True), profile)


def test_allergen_aliases_are_checked():
    profile = {"diet": "veg", "allergens": ["peanuts", "milk"]}
    dish = sample_dish(allergens=["peanut", "dairy"])
    assert not is_dish_eligible(dish, profile)
    violations = dish_violations(dish, profile)
    assert any("peanut" in x for x in violations)
    assert any("dairy" in x for x in violations)


def test_haversine_and_eta_use_distance():
    distance = haversine_km(13.0827, 80.2707, 13.0827, 80.2707)
    assert distance == 0
    restaurant = {"lat": 13.0827, "lng": 80.2707}
    profile = {"city": "Chennai"}
    eta = delivery_estimate(restaurant, profile, 12)
    assert eta["eta_minutes"] >= 17
    assert eta["prep_minutes"] == 12
    assert eta["distance_source"] == "city_center_estimate"


def test_opening_hours_handle_overnight_window():
    restaurant = {"is_open": True, "open_hours": "18:00-02:00"}
    late = datetime(2026, 12, 21, 23, 0, tzinfo=ZoneInfo("Asia/Kolkata"))
    early = datetime(2026, 12, 22, 1, 0, tzinfo=ZoneInfo("Asia/Kolkata"))
    afternoon = datetime(2026, 12, 22, 14, 0, tzinfo=ZoneInfo("Asia/Kolkata"))
    assert restaurant_is_open(restaurant, late)
    assert restaurant_is_open(restaurant, early)
    assert not restaurant_is_open(restaurant, afternoon)


def test_dataset_closed_flag_always_blocks_ordering():
    restaurant = {"is_open": False, "open_hours": "18:00-02:00"}
    late = datetime(2026, 12, 21, 23, 0, tzinfo=ZoneInfo("Asia/Kolkata"))
    assert not restaurant_is_open(restaurant, late)
