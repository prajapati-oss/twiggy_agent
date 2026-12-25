from typing import List, Optional
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.config.settings import get_settings
from app.models.restaurant import Dish, Restaurant
from app.models.user import UserProfile
from app.schemas.commerce import RestaurantOut
from app.utils.normalization import calculate_eta_minutes, normalize_city


def search_restaurants(
    db: Session,
    user_profile: Optional[UserProfile] = None,
    city: Optional[str] = None,
    cuisine: Optional[str] = None,
    vegetarian: Optional[bool] = None,
    max_budget: Optional[float] = None,
    min_rating: Optional[float] = None,
    max_eta: Optional[int] = None,
    query: Optional[str] = None,
    only_open: Optional[bool] = None,
    limit: int = 20,
) -> List[RestaurantOut]:
    settings = get_settings()
    q = db.query(Restaurant)

    target_city = normalize_city(city) if city else (normalize_city(user_profile.city) if user_profile else None)
    if target_city:
        q = q.filter(func.lower(Restaurant.city) == target_city.lower())

    if cuisine:
        q = q.filter(func.lower(Restaurant.cuisine).contains(cuisine.strip().lower()))

    if min_rating is not None:
        q = q.filter(Restaurant.rating >= min_rating)

    if only_open is True:
        q = q.filter(Restaurant.is_open.is_(True))

    if query:
        term = f"%{query.strip().lower()}%"
        q = q.filter(
            or_(
                func.lower(Restaurant.name).like(term),
                func.lower(Restaurant.cuisine).like(term),
                func.lower(Restaurant.description).like(term),
            )
        )

    if vegetarian is True:
        veg_rest_ids = db.query(Dish.restaurant_id).filter(Dish.veg_type == "veg", Dish.is_available.is_(True)).distinct()
        q = q.filter(Restaurant.id.in_(veg_rest_ids))

    if max_budget is not None:
        budget_rest_ids = (
            db.query(Dish.restaurant_id)
            .filter(Dish.price <= max_budget, Dish.is_available.is_(True))
            .distinct()
        )
        q = q.filter(Restaurant.id.in_(budget_rest_ids))

    restaurants = q.order_by(Restaurant.rating.desc()).all()

    # Precompute min prep_minutes per restaurant for ETA calculation
    prep_rows = (
        db.query(Dish.restaurant_id, func.min(Dish.prep_minutes))
        .group_by(Dish.restaurant_id)
        .all()
    )
    min_prep_map = {rid: (p or 15) for rid, p in prep_rows}

    user_lat = user_profile.latitude if user_profile else None
    user_lng = user_profile.longitude if user_profile else None
    user_city = user_profile.city if user_profile else target_city

    results: List[RestaurantOut] = []
    for r in restaurants:
        prep_mins = min_prep_map.get(r.id, 15)
        eta, is_exact, dist_km = calculate_eta_minutes(
            prep_minutes=prep_mins,
            rest_lat=r.lat,
            rest_lng=r.lng,
            user_lat=user_lat,
            user_lng=user_lng,
            user_city=user_city or r.city,
            speed_kmph=settings.DELIVERY_AVERAGE_SPEED_KMPH,
            overhead_minutes=settings.DELIVERY_FIXED_OVERHEAD_MINUTES,
        )
        if max_eta is not None and eta > max_eta:
            continue

        out = RestaurantOut.model_validate(r)
        out.estimated_eta_minutes = eta
        out.eta_is_exact = is_exact
        out.distance_km = dist_km
        results.append(out)
        if len(results) >= limit:
            break

    return results
