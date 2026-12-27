from pymongo import ASCENDING, MongoClient
from pymongo.errors import PyMongoError

from backend.app.core.config import settings


client = MongoClient(
    settings.mongodb_uri,
    serverSelectionTimeoutMS=3000,
    connectTimeoutMS=3000,
    tz_aware=True,
)
db = client[settings.mongodb_db]


def ping_database() -> bool:
    """Return True if MongoDB responds to a ping."""
    try:
        client.admin.command("ping")
        return True
    except PyMongoError:
        return False


def ensure_indexes() -> None:
    """Create the indexes used by Phase 1 and later commerce features."""
    db.users.create_index([("user_id", ASCENDING)], unique=True)
    db.users.create_index([("email", ASCENDING)], unique=True)
    db.restaurants.create_index([("id", ASCENDING)], unique=True)
    db.restaurants.create_index([("city", ASCENDING), ("is_open", ASCENDING)])
    db.dishes.create_index([("id", ASCENDING)], unique=True)
    db.dishes.create_index([("restaurant_id", ASCENDING)])
    db.dishes.create_index([("veg_type", ASCENDING), ("price", ASCENDING)])
    db.dishes.create_index([("allergens", ASCENDING)])
    db.carts.create_index([("user_id", ASCENDING)], unique=True)
    db.orders.create_index([("order_id", ASCENDING)], unique=True)
    db.orders.create_index([("user_id", ASCENDING), ("created_at", -1)])
    db.orders.create_index([("push_pending", ASCENDING), ("created_at", ASCENDING)])
    db.web_push_subscriptions.create_index([("user_id", ASCENDING), ("key_id", ASCENDING), ("created_at", ASCENDING)])
    db.web_push_attempts.create_index("expires_at", expireAfterSeconds=0)
    db.web_push_limits.create_index("expires_at", expireAfterSeconds=0)
    db.orders.create_index([("sms_pending", ASCENDING), ("created_at", ASCENDING)])
    db.orders.create_index([("restaurant.id", ASCENDING), ("status", ASCENDING)])
    db.confirmations.create_index([("confirmation_id", ASCENDING)], unique=True)
    db.confirmations.create_index([("user_id", ASCENDING), ("expires_at", ASCENDING)])


def database_status() -> dict:
    try:
        client.admin.command("ping")
        return {
            "connected": True,
            "database": settings.mongodb_db,
            "restaurants": db.restaurants.count_documents({}),
            "dishes": db.dishes.count_documents({}),
            "users": db.users.count_documents({}),
        }
    except PyMongoError as exc:
        return {
            "connected": False,
            "database": settings.mongodb_db,
            "error": "MongoDB connection failed. Check the configured URI and service status.",
        }
