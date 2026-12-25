import argparse
import csv
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from pydantic import BaseModel, Field, ValidationError, field_validator
from sqlalchemy.orm import Session

from app.database.base import Base
from app.database.session import SessionLocal, engine
from app.models.restaurant import Dish, Restaurant
from app.utils.normalization import normalize_allergens, normalize_city


class RestaurantSeedSchema(BaseModel):
    id: str = Field(..., min_length=1, max_length=32)
    name: str = Field(..., min_length=1, max_length=200)
    city: str = Field(..., min_length=1, max_length=100)
    cuisine: str = Field(..., min_length=1, max_length=100)
    description: str = ""
    lat: float
    lng: float
    rating: float = Field(..., ge=0.0, le=5.0)
    open_hours: str = Field(..., min_length=1, max_length=50)
    is_open: bool = True
    price_band: int = Field(..., ge=1, le=4)

    @field_validator("city")
    @classmethod
    def _norm_city(cls, v: str) -> str:
        return normalize_city(v) or v.strip()


class DishSeedSchema(BaseModel):
    id: str = Field(..., min_length=1, max_length=32)
    restaurant_id: str = Field(..., min_length=1, max_length=32)
    name: str = Field(..., min_length=1, max_length=200)
    veg_type: str = Field(..., pattern="^(veg|egg|nonveg)$")
    jain_friendly: bool = False
    spice_level: int = Field(..., ge=0, le=5)
    allergens: List[str] = Field(default_factory=list)
    price: float = Field(..., gt=0)
    prep_minutes: int = Field(..., ge=1)
    rating: float = Field(..., ge=0.0, le=5.0)

    @field_validator("allergens", mode="before")
    @classmethod
    def _parse_allergens(cls, v: Any) -> List[str]:
        if isinstance(v, str):
            parts = [p.strip() for p in v.split(";") if p.strip()]
            return normalize_allergens(parts)
        if isinstance(v, list):
            return normalize_allergens(v)
        return []


def _load_records(path: Path) -> List[Dict[str, Any]]:
    if path.suffix.lower() == ".json":
        with path.open("r", encoding="utf-8") as f:
            return json.load(f)
    if path.suffix.lower() == ".csv":
        with path.open("r", encoding="utf-8") as f:
            return list(csv.DictReader(f))
    raise ValueError(f"Unsupported file format: {path}")


def import_dataset(db: Session, dataset_dir: Path) -> Dict[str, Any]:
    rest_path = dataset_dir / "restaurants.json"
    dish_path = dataset_dir / "dishes.json"
    if not rest_path.exists():
        rest_path = dataset_dir / "restaurants.csv"
    if not dish_path.exists():
        dish_path = dataset_dir / "dishes.csv"

    if not rest_path.exists() or not dish_path.exists():
        raise FileNotFoundError(f"Dataset files not found in {dataset_dir}")

    rest_records = _load_records(rest_path)
    dish_records = _load_records(dish_path)

    stats: Dict[str, Any] = {
        "restaurants": {"imported": 0, "updated": 0, "skipped_duplicate": 0, "failed": 0},
        "dishes": {"imported": 0, "updated": 0, "skipped_duplicate": 0, "failed": 0},
        "errors": [],
    }

    seen_rest_ids = set()
    for idx, raw in enumerate(rest_records):
        try:
            item = RestaurantSeedSchema.model_validate(raw)
        except ValidationError as exc:
            stats["restaurants"]["failed"] += 1
            stats["errors"].append(f"Restaurant row {idx}: {exc}")
            continue

        if item.id in seen_rest_ids:
            stats["restaurants"]["skipped_duplicate"] += 1
            continue
        seen_rest_ids.add(item.id)

        existing = db.get(Restaurant, item.id)
        if existing:
            for field, val in item.model_dump().items():
                setattr(existing, field, val)
            stats["restaurants"]["updated"] += 1
        else:
            db.add(Restaurant(**item.model_dump()))
            stats["restaurants"]["imported"] += 1

    db.flush()

    seen_dish_ids = set()
    for idx, raw in enumerate(dish_records):
        try:
            item = DishSeedSchema.model_validate(raw)
        except ValidationError as exc:
            stats["dishes"]["failed"] += 1
            stats["errors"].append(f"Dish row {idx}: {exc}")
            continue

        if item.id in seen_dish_ids:
            stats["dishes"]["skipped_duplicate"] += 1
            continue
        seen_dish_ids.add(item.id)

        if item.restaurant_id not in seen_rest_ids and db.get(Restaurant, item.restaurant_id) is None:
            stats["dishes"]["failed"] += 1
            stats["errors"].append(f"Dish {item.id}: missing restaurant {item.restaurant_id}")
            continue

        existing_dish = db.get(Dish, item.id)
        if existing_dish:
            for field, val in item.model_dump().items():
                setattr(existing_dish, field, val)
            stats["dishes"]["updated"] += 1
        else:
            db.add(Dish(**item.model_dump(), is_available=True))
            stats["dishes"]["imported"] += 1

    db.commit()
    return stats


def resolve_default_dataset_dir() -> Path:
    candidates = [
        Path("dataset/twiggy_genie_v1"),
        Path("../dataset/twiggy_genie_v1"),
        Path(__file__).resolve().parents[3] / "dataset" / "twiggy_genie_v1",
    ]
    for c in candidates:
        if c.exists():
            return c
    return candidates[-1]


def main() -> None:
    parser = argparse.ArgumentParser(description="Import Twiggy Genie dataset into database.")
    parser.add_argument("--dataset-dir", type=Path, default=resolve_default_dataset_dir())
    parser.add_argument("--create-tables", action="store_true", help="Create tables if not present")
    args = parser.parse_args()

    if args.create_tables:
        Base.metadata.create_all(bind=engine)

    with SessionLocal() as db:
        report = import_dataset(db, args.dataset_dir)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
