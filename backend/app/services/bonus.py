"""Small deterministic helpers for optional Hinglish and meal-time discovery.

These helpers never place orders, set approvals or bypass profile/cart validation.
"""
from datetime import datetime
from zoneinfo import ZoneInfo
import re

TIME_REQUESTS = {
    "suggest food for this time of day", "what should i eat now",
    "what should i eat right now", "suggest food for now", "recommend food for now",
    "abhi kya khaun", "abhi kya khau", "abhi kya khana chahiye",
}

MEAL_TERMS = {
    "breakfast": ("idli", "dosa", "upma", "vada", "paratha"),
    "lunch": ("thali", "biryani", "rice", "khichdi", "dal", "curry", "bowl"),
    "evening snack": ("chaat", "puri", "pav", "dabeli", "roll", "salad", "vada"),
    "dinner": ("thali", "biryani", "rice", "khichdi", "dal", "noodles", "curry", "bowl"),
    "late-night meal": ("idli", "upma", "khichdi", "dosa", "salad", "rice"),
}


def meal_period(now=None):
    """All supported delivery cities use Indian Standard Time."""
    zone = ZoneInfo("Asia/Kolkata")
    now = datetime.now(zone) if now is None else now.astimezone(zone)
    h = now.hour
    if 5 <= h < 11: return "breakfast"
    if 11 <= h < 16: return "lunch"
    if 16 <= h < 19: return "evening snack"
    if 19 <= h < 23: return "dinner"
    return "late-night meal"


def meal_match(name, period):
    words = set(re.findall(r"[a-z]+", str(name).lower()))
    return bool(words.intersection(MEAL_TERMS.get(period, ())))


# Keep these specific substitutions separate from the model. They are only
# backstops for commonly used Roman Hindi / English constraint expressions.
# Never translate "haan", "yes", or other approval-like speech into commands.
_AMOUNT = r"(\d[\d,]*)"
_BUDGET = re.compile(r"(?<![\w,])(?:₹\s*|(?:rs\.?|inr)\s+)?" + _AMOUNT +
                     r"\s*(?:rupees?|rs\.?|rupay|rupaye|inr)?\s*(?:ke\s+andar|se\s+kam|tak)(?!\w)", re.I)
_ETA = re.compile(r"(?<!\w)(\d{1,3})\s*(?:minutes?|mins?|minute|min)\s+(?:ke\s+andar|mein|me|se\s+kam|tak)(?!\w)", re.I)
_INGREDIENTS = {
    "moongfali": "peanut", "mungfali": "peanut", "moongphali": "peanut", "mungphali": "peanut",
    "peanuts": "peanut", "peanut": "peanut", "groundnut": "peanut",
    "badam": "almond", "kaju": "cashew", "akhrot": "walnut",
    "doodh": "milk", "dudh": "milk", "anda": "egg", "ande": "egg",
    "gehun": "wheat", "gehu": "wheat", "maida": "maida", "soya": "soy",
    "paneer": "paneer", "ghee": "ghee", "fish": "fish", "prawn": "prawn",
}


def hinglish_backstop(message):
    """Return English limits embedded alongside the original message.

    Only explicit, bounded forms are normalized. The planner sees the original
    text; the output here is used for constraint validation, never approval.
    """
    s = str(message).lower()
    limits = []
    for m in _BUDGET.finditer(s):
        n = int(m.group(1).replace(",", ""))
        if 1 <= n <= 100000: limits.append(f"under ₹{n}")
    for m in _ETA.finditer(s):
        n = int(m.group(1))
        if 1 <= n <= 240: limits.append(f"within {n} minutes")
    for alias, ingredient in _INGREDIENTS.items():
        a = re.escape(alias)
        if re.search(rf"\b(?:bina|without|no)\s+{a}\b|\b{a}\s+(?:ke\s+bina|nahi|nahin|mat\s+(?:dalna|daalna)|se\s+allergy)\b", s):
            limits.append(f"without {ingredient}")
    if re.search(r"\b(?:shakahari|shakaahari|sirf\s+veg|non[- ]?veg\s+(?:nahi|nahin))\b", s):
        limits.append("vegetarian")
        # Remove only the explicitly negated non-veg phrase to prevent the
        # existing English limit reader from mistaking it for a non-veg request.
        s = re.sub(r"\bnon[- ]?veg\s+(?:nahi|nahin)\b", "vegetarian", s)
    if re.search(r"\b(?:kam\s+(?:teekha|tikha|mirch|spicy)|(?:teekha|tikha|spicy)\s+(?:nahi|nahin))\b",s):
        limits.append("mild")
        s = re.sub(r"\bspicy\s+(?:nahi|nahin)\b", "mild", s)
    elif re.search(r"\b(?:teekha|tikha)\b",s):
        limits.append("spicy")
    return s + ("; " + "; ".join(limits) if limits else "")
