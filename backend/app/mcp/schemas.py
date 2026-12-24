"""Typed MCP tool output contracts.

Input schemas are generated from each tool's typed function parameters. These
Pydantic models define the corresponding structured output schemas.
"""
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class MCPOutputModel(BaseModel):
    model_config = ConfigDict(extra="ignore")


class DeliveryEstimateOutput(MCPOutputModel):
    distance_km: float
    prep_minutes: int
    travel_minutes: int
    eta_minutes: int
    distance_source: str


class RestaurantSummaryOutput(MCPOutputModel):
    id: str
    name: str
    city: str
    cuisine: str
    rating: float | None = None
    price_band: int | None = None
    open_hours: str | None = None
    is_open: bool
    matching_dish_count: int
    lowest_dish_price: int
    minimum_eta_minutes: int
    distance_km: float
    distance_source: str


class SearchRestaurantsOutput(MCPOutputModel):
    count: int
    city: str
    filters: dict[str, Any]
    restaurants: list[RestaurantSummaryOutput]


class RestaurantMenuHeaderOutput(MCPOutputModel):
    id: str
    name: str
    city: str
    cuisine: str


class MenuDishOutput(MCPOutputModel):
    id: str
    restaurant_id: str
    name: str
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: list[str]
    price: int
    prep_minutes: int
    rating: float
    eligible: bool
    safety_violations: list[str] = Field(default_factory=list)
    eta: DeliveryEstimateOutput


class GetMenuOutput(MCPOutputModel):
    restaurant: RestaurantMenuHeaderOutput
    currently_open: bool
    orderable: bool
    count: int
    dishes: list[MenuDishOutput]


class CartRestaurantOutput(MCPOutputModel):
    id: str
    name: str
    city: str


class CartItemOutput(MCPOutputModel):
    dish_id: str
    restaurant_id: str
    dish_name: str
    quantity: int
    unit_price: int
    line_total: int
    veg_type: str
    jain_friendly: bool = False
    spice_level: int
    allergens: list[str]
    eta: DeliveryEstimateOutput


class CartOutput(MCPOutputModel):
    user_id: str
    restaurant: CartRestaurantOutput | None = None
    items: list[CartItemOutput]
    item_count: int
    subtotal: int
    delivery_fee: int
    total: int
    estimated_delivery_minutes: int
    within_default_budget: bool
    default_budget: int


class PreviewOrderOutput(CartOutput):
    confirmation_id: str
    expires_at: datetime
    requires_explicit_confirmation: bool
    requires_high_value_confirmation: bool
    message: str


class OrderTimelineEventOutput(MCPOutputModel):
    status: str
    at: datetime


class OrderOutput(MCPOutputModel):
    order_id: str
    user_id: str
    restaurant: CartRestaurantOutput
    items: list[CartItemOutput]
    subtotal: int
    delivery_fee: int
    total: int
    estimated_delivery_minutes: int
    status: str
    status_updated_at: datetime
    created_at: datetime
    timeline: list[OrderTimelineEventOutput]


class TrackOrderOutput(MCPOutputModel):
    order_id: str
    status: str
    estimated_delivery_minutes: int | None = None
    timeline: list[OrderTimelineEventOutput]
