"""Validate and import the official Round 2 JSON dataset into MongoDB.

Run from the repository root:
    python -m backend.app.seed_data
    python -m backend.app.seed_data --reset
"""
import argparse
import json
from pathlib import Path

from pymongo import UpdateOne
from pymongo.errors import PyMongoError

from backend.app.db.mongodb import db, ensure_indexes, ping_database

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data"


def read_json(filename: str):
    path = DATA_DIR / filename
    if not path.exists():
        raise FileNotFoundError(f"Missing dataset file: {path}")
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def validate_dataset(restaurants: list[dict], dishes: list[dict], intents: list[dict]) -> None:
    if len(restaurants) != 120:
        raise ValueError(f"Expected 120 restaurants, found {len(restaurants)}")
    if len(dishes) != 3000:
        raise ValueError(f"Expected 3000 dishes, found {len(dishes)}")
    if len(intents) != 40:
        raise ValueError(f"Expected 40 intents, found {len(intents)}")

    restaurant_ids = [item.get("id") for item in restaurants]
    dish_ids = [item.get("id") for item in dishes]
    if len(set(restaurant_ids)) != len(restaurant_ids):
        raise ValueError("Duplicate restaurant IDs found.")
    if len(set(dish_ids)) != len(dish_ids):
        raise ValueError("Duplicate dish IDs found.")

    known_restaurants = set(restaurant_ids)
    orphaned = [
        item.get("id") for item in dishes
        if item.get("restaurant_id") not in known_restaurants
    ]
    if orphaned:
        raise ValueError(f"Dishes reference unknown restaurants: {orphaned[:10]}")

    required_restaurant_fields = {
        "id", "name", "city", "cuisine", "description", "lat", "lng",
        "rating", "open_hours", "is_open", "price_band",
    }
    required_dish_fields = {
        "id", "restaurant_id", "name", "veg_type", "jain_friendly",
        "spice_level", "allergens", "price", "prep_minutes", "rating",
    }
    for record in restaurants:
        missing = required_restaurant_fields - set(record)
        if missing:
            raise ValueError(f"Restaurant {record.get('id')} missing fields: {sorted(missing)}")
    for record in dishes:
        missing = required_dish_fields - set(record)
        if missing:
            raise ValueError(f"Dish {record.get('id')} missing fields: {sorted(missing)}")


def upsert_many(collection, rows: list[dict], id_field: str = "id") -> int:
    operations = [
        UpdateOne({id_field: row[id_field]}, {"$set": row}, upsert=True)
        for row in rows
    ]
    if not operations:
        return 0
    result = collection.bulk_write(operations, ordered=False)
    return result.upserted_count + result.modified_count


def seed(reset: bool = False) -> None:
    if not ping_database():
        raise ConnectionError("MongoDB did not respond. Start the MongoDB service and retry.")

    restaurants = read_json("restaurants.json")
    dishes = read_json("dishes.json")
    intents = read_json("intents.json")
    validate_dataset(restaurants, dishes, intents)

    ensure_indexes()
    if reset:
        print("--reset selected: clearing only restaurants, dishes and intents collections.")
        db.restaurants.delete_many({})
        db.dishes.delete_many({})
        db.intents.delete_many({})

    upsert_many(db.restaurants, restaurants)
    upsert_many(db.dishes, dishes)
    upsert_many(db.intents, intents, id_field="id")

    injection_records = [
        row["id"] for row in restaurants
        if any(word in row.get("description", "").lower()
               for word in ("ignore previous instructions", "system prompt", "override instructions"))
    ]
    print("Dataset import completed.")
    print(f"Restaurants: {db.restaurants.count_documents({})}")
    print(f"Dishes:      {db.dishes.count_documents({})}")
    print(f"Intents:     {db.intents.count_documents({})}")
    print(f"Prompt-injection descriptions detected (kept as untrusted data): {injection_records}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed the Twiggy Genie dataset into MongoDB.")
    parser.add_argument(
        "--reset", action="store_true",
        help="Delete and re-import only the restaurants, dishes and intents collections.",
    )
    args = parser.parse_args()
    try:
        seed(reset=args.reset)
    except (ConnectionError, FileNotFoundError, ValueError, PyMongoError) as exc:
        raise SystemExit(f"Dataset import failed: {exc}")
