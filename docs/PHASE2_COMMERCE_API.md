# Phase 2 — Commerce API

## Implemented endpoints

All commerce endpoints require `Authorization: Bearer <access_token>`.

### Restaurants and menus
- `GET /api/restaurants?city=Chennai&cuisine=South%20Indian&veg=true&max_price=300&min_rating=4&max_eta_minutes=30&open_only=true`
- `GET /api/restaurants/{restaurant_id}`
- `GET /api/restaurants/{restaurant_id}/menu`
- Menu filters: `max_price`, `max_eta_minutes`, `include_ineligible`.

Restaurant search applies the authenticated user's stored diet and allergen profile. The optional `veg=true` filter can narrow the result further but cannot loosen a user's saved restrictions.

### Cart
- `GET /api/cart`
- `POST /api/cart/items` body: `{"dish_id":"D0001","quantity":1}`
- `PATCH /api/cart/items/{dish_id}` body: `{"quantity":2}` (`0` removes the line)
- `DELETE /api/cart/items/{dish_id}`
- `DELETE /api/cart`

Each user has a separate cart. A cart is restricted to one restaurant at a time. Items are reloaded from the canonical dataset before calculations and every add is checked against the user's diet, allergens and restaurant availability.

### Orders and tracking
- `POST /api/orders/preview` creates a user-bound, ten-minute confirmation ID.
- `POST /api/orders` body: `{"confirmation_id":"...","high_value_confirmed":false}`
- `GET /api/orders`
- `GET /api/orders/{order_id}`
- `GET /api/orders/{order_id}/track`
- `POST /api/orders/{order_id}/cancel`

A confirmation is bound to the user and a fingerprint of the cart. It is single-use and rejected if expired, used by another user, or if the cart changes. Orders above ₹2,000 require `high_value_confirmed=true` in addition to the normal confirmation.

### Order simulator
A FastAPI lifespan task advances orders in this sequence:
`PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED`.
The demo timing is 8, 8, 12 and 15 seconds respectively. Cancellation is allowed only while the order is `PLACED` or `ACCEPTED`.

## Safety implementation

- `backend/app/services/safety.py`: diet and allergen enforcement.
- `backend/app/services/delivery.py`: Haversine distance, estimated travel time and opening-hour checks.
- `backend/app/services/commerce.py`: user-scoped carts, recalculation, confirmation IDs and order creation.

If a profile does not include latitude/longitude, ETA uses the configured city-centre coordinates as an estimate. To get address-level ETA later, store verified user delivery coordinates in the profile.

## Test

From the repository root with the virtual environment active:

```cmd
python -m pytest backend/tests -q
```
