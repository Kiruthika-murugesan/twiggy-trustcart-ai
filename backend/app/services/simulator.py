"""Small order-status simulator used for local demos and the live evaluation app."""
from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone

from backend.app.db.mongodb import db

# Time spent in each state before the simulator advances it.
TRANSITIONS = {
    "PLACED": ("ACCEPTED", 8),
    "ACCEPTED": ("PREPARING", 8),
    "PREPARING": ("OUT_FOR_DELIVERY", 12),
    "OUT_FOR_DELIVERY": ("DELIVERED", 15),
}


def advance_orders_once(now: datetime | None = None) -> int:
    current = now or datetime.now(timezone.utc)
    changed = 0
    for old_status, (new_status, wait_seconds) in TRANSITIONS.items():
        cutoff = current - timedelta(seconds=wait_seconds)
        candidates = list(db.orders.find({
            "status": old_status,
            "status_updated_at": {"$lte": cutoff},
        }, {"_id": 0, "order_id": 1}))
        for candidate in candidates:
            result = db.orders.update_one(
                {"order_id": candidate["order_id"], "status": old_status, "status_updated_at": {"$lte": cutoff}},
                {"$set": {"status": new_status, "status_updated_at": current}, "$push": {"timeline": {"status": new_status, "at": current}}},
            )
            changed += result.modified_count
    return changed


async def run_order_simulator(stop_event: asyncio.Event, interval_seconds: float = 3.0) -> None:
    while not stop_event.is_set():
        try:
            await asyncio.to_thread(advance_orders_once)
        except Exception:
            # A temporary DB issue must not crash the API process.
            pass
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=interval_seconds)
        except asyncio.TimeoutError:
            continue
