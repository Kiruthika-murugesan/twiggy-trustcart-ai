from fastapi import APIRouter
from pymongo.errors import PyMongoError

from backend.app.db.mongodb import database_status, db

router = APIRouter(tags=["System"])


@router.get("/health")
def health():
    status_info = database_status()
    return {
        "status": "ok" if status_info["connected"] else "degraded",
        "service": "twiggy-trustcart-api",
        "database": status_info,
    }


@router.get("/meta/dataset")
def dataset_metadata():
    try:
        restaurants = db.restaurants.count_documents({})
        dishes = db.dishes.count_documents({})
        intents = db.intents.count_documents({})
        cities = sorted(db.restaurants.distinct("city"))
        return {
            "seeded": restaurants == 120 and dishes == 3000 and intents == 40,
            "restaurants": restaurants,
            "dishes": dishes,
            "intents": intents,
            "cities": cities,
        }
    except PyMongoError:
        return {
            "seeded": False,
            "restaurants": 0,
            "dishes": 0,
            "intents": 0,
            "cities": [],
        }
