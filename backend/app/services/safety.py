"""Backend-enforced food eligibility checks. Never trust the AI/client for these rules."""
from __future__ import annotations

from typing import Any
import re

ALLERGEN_ALIASES = {
    "peanuts": "peanut", "groundnut": "peanut", "groundnuts": "peanut",
    "milk": "dairy", "milk products": "dairy", "nuts": "tree_nut",
    "tree nuts": "tree_nut", "treenut": "tree_nut", "soya": "soy",
    "eggs": "egg", "shellfishes": "shellfish", "wheat": "gluten",
    "cashew": "tree_nut", "cashews": "tree_nut", "almond": "tree_nut",
    "almonds": "tree_nut", "walnut": "tree_nut", "walnuts": "tree_nut",
    "prawn": "shellfish", "prawns": "shellfish", "shrimp": "shellfish",
    "crab": "shellfish", "lobster": "shellfish", "paneer": "dairy",
    "cheese": "dairy", "butter": "dairy", "ghee": "dairy", "cream": "dairy",
    "curd": "dairy", "yogurt": "dairy", "tofu": "soy", "maida": "gluten",

}


def normalize_allergen(value: str) -> str:
    cleaned = "_".join(value.strip().lower().replace("-", " ").split())
    return ALLERGEN_ALIASES.get(value.strip().lower(), ALLERGEN_ALIASES.get(cleaned, cleaned))


def dish_violations(dish: dict[str, Any], profile: dict[str, Any]) -> list[str]:
    """Return all profile constraints violated by a dish."""
    diet = str(profile.get("diet", "veg")).lower()
    veg_type = str(dish.get("veg_type", "")).lower()
    violations: list[str] = []

    if veg_type not in {"veg", "egg", "nonveg"}:
        violations.append("diet: unknown dietary classification")
    if diet == "veg" and veg_type != "veg":
        violations.append("diet: vegetarian profile only allows vegetarian dishes")
    elif diet == "eggetarian" and veg_type == "nonveg":
        violations.append("diet: eggetarian profile does not allow non-vegetarian dishes")
    elif diet == "jain":
        if veg_type != "veg" or not bool(dish.get("jain_friendly", False)):
            violations.append("diet: Jain profile requires a Jain-friendly vegetarian dish")
    elif diet not in {"veg", "eggetarian", "nonveg", "jain"}:
        violations.append("diet: unsupported dietary profile")

    prohibited = {normalize_allergen(x) for x in profile.get("allergens", []) if str(x).strip()}
    raw_allergens = dish.get("allergens")
    if not isinstance(raw_allergens, list):
        if prohibited:
            violations.append("allergen: ingredient information is unavailable")
        raw_allergens = []
    present = {normalize_allergen(x) for x in raw_allergens if str(x).strip()}
    # A named ingredient also counts; do not trust a missing label over the dish name.
    name = " " + re.sub(r"[^a-z0-9]+", " ", str(dish.get("name", dish.get("dish_name", ""))).lower()).strip() + " "
    for alias, canonical in {**ALLERGEN_ALIASES, **{x:x for x in prohibited}}.items():
        if " " + alias.replace("_", " ") + " " in name:
            present.add(canonical)
    if veg_type == "egg":
        present.add("egg")
    conflicts = sorted(prohibited.intersection(present))
    if conflicts:
        violations.append("allergen: contains " + ", ".join(conflicts))
    return violations


def is_dish_eligible(dish: dict[str, Any], profile: dict[str, Any]) -> bool:
    return not dish_violations(dish, profile)
