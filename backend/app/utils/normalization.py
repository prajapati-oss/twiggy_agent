import math
from typing import Iterable, List, Optional, Tuple

CITY_ALIASES = {
    "bangalore": "Bengaluru",
    "bengaluru": "Bengaluru",
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "delhi": "Delhi",
    "new delhi": "Delhi",
    "hyderabad": "Hyderabad",
    "chennai": "Chennai",
    "madras": "Chennai",
    "pune": "Pune",
    "poona": "Pune",
}

ALLERGEN_ALIASES = {
    "peanut": "peanut",
    "peanuts": "peanut",
    "groundnut": "peanut",
    "groundnuts": "peanut",
    "tree_nut": "tree_nut",
    "tree_nuts": "tree_nut",
    "tree nut": "tree_nut",
    "tree nuts": "tree_nut",
    "treenut": "tree_nut",
    "treenuts": "tree_nut",
    "nuts": "tree_nut",
    "dairy": "dairy",
    "milk": "dairy",
    "lactose": "dairy",
    "gluten": "gluten",
    "wheat": "gluten",
    "soy": "soy",
    "soya": "soy",
    "soybean": "soy",
    "egg": "egg",
    "eggs": "egg",
    "shellfish": "shellfish",
    "crustacean": "shellfish",
    "prawn": "shellfish",
    "shrimp": "shellfish",
}

VALID_DIETS = {"veg", "nonveg", "jain", "eggetarian"}

# City center fallback coordinates when user lat/lng is not provided
CITY_CENTER_COORDS = {
    "Bengaluru": (12.9716, 77.5946),
    "Mumbai": (19.0760, 72.8777),
    "Delhi": (28.6139, 77.2090),
    "Hyderabad": (17.3850, 78.4867),
    "Chennai": (13.0827, 80.2707),
    "Pune": (18.5204, 73.8567),
}


def normalize_city(city: Optional[str]) -> Optional[str]:
    if not city:
        return None
    cleaned = city.strip()
    return CITY_ALIASES.get(cleaned.lower(), cleaned)


def normalize_allergen(allergen: str) -> str:
    cleaned = allergen.strip().lower().replace("-", "_")
    return ALLERGEN_ALIASES.get(cleaned, cleaned)


def normalize_allergens(allergens: Optional[Iterable[str]]) -> List[str]:
    if not allergens:
        return []
    seen = set()
    result: List[str] = []
    for item in allergens:
        if not item or not str(item).strip():
            continue
        norm = normalize_allergen(str(item))
        if norm not in seen:
            seen.add(norm)
            result.append(norm)
    return result


def normalize_diet(diet: str) -> str:
    cleaned = diet.strip().lower()
    aliases = {
        "vegetarian": "veg",
        "veg": "veg",
        "non-veg": "nonveg",
        "non_veg": "nonveg",
        "nonveg": "nonveg",
        "non-vegetarian": "nonveg",
        "jain": "jain",
        "eggetarian": "eggetarian",
        "egg": "eggetarian",
    }
    norm = aliases.get(cleaned, cleaned)
    if norm not in VALID_DIETS:
        raise ValueError(f"Unsupported diet '{diet}'. Must be one of: {sorted(VALID_DIETS)}")
    return norm


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lam = math.radians(lng2 - lng1)
    a = math.sin(d_phi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lam / 2.0) ** 2
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return r * c


def calculate_eta_minutes(
    prep_minutes: int,
    rest_lat: Optional[float],
    rest_lng: float | None,
    user_lat: Optional[float],
    user_lng: Optional[float],
    user_city: Optional[str] = None,
    speed_kmph: float = 24.0,
    overhead_minutes: float = 5.0,
) -> Tuple[int, bool, Optional[float]]:
    """
    Calculate ETA = prep_minutes + travel_time + overhead.
    Returns (eta_minutes, is_location_exact, distance_km).
    If user_lat/user_lng are missing, falls back to city center coordinates and marks is_location_exact=False.
    """
    if rest_lat is None or rest_lng is None:
        return int(round(prep_minutes + 15 + overhead_minutes)), False, None

    exact = True
    target_lat, target_lng = user_lat, user_lng
    if target_lat is None or target_lng is None:
        exact = False
        norm_city = normalize_city(user_city) if user_city else None
        if norm_city and norm_city in CITY_CENTER_COORDS:
            target_lat, target_lng = CITY_CENTER_COORDS[norm_city]
        else:
            # Fallback: 4 km average urban delivery distance
            travel_mins = (4.0 / max(speed_kmph, 1.0)) * 60.0
            return int(math.ceil(prep_minutes + travel_mins + overhead_minutes)), False, None

    dist_km = haversine_km(rest_lat, rest_lng, target_lat, target_lng)
    travel_minutes = (dist_km / max(speed_kmph, 1.0)) * 60.0
    eta = int(math.ceil(prep_minutes + travel_minutes + overhead_minutes))
    return eta, exact, round(dist_km, 2)
