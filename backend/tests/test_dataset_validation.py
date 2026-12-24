import json
from pathlib import Path

from backend.app.seed_data import DATA_DIR, validate_dataset


def test_official_dataset_has_expected_counts_and_references():
    restaurants = json.loads((DATA_DIR / "restaurants.json").read_text(encoding="utf-8"))
    dishes = json.loads((DATA_DIR / "dishes.json").read_text(encoding="utf-8"))
    intents = json.loads((DATA_DIR / "intents.json").read_text(encoding="utf-8"))
    validate_dataset(restaurants, dishes, intents)
