from datetime import datetime, timedelta, timezone
from app.models.order import OrderConfirmation
from app.models.restaurant import Dish, Restaurant


def _get_eval_token(client, diet="veg", allergens=None, city="Bengaluru", budget=500):
    res = client.post(
        "/api/eval/token",
        json={
            "diet": diet,
            "allergens": allergens or [],
            "city": city,
            "budget": budget,
        },
    )
    assert res.status_code == 200
    return res.json()["token"]


def test_restaurant_search_and_eta(client):
    res = client.get("/api/restaurants?city=Bangalore&vegetarian=true&only_open=true&min_rating=4.0")
    assert res.status_code == 200
    rows = res.json()
    assert len(rows) > 0
    for r in rows:
        assert r["city"] == "Bengaluru"
        assert r["is_open"] is True
        assert r["rating"] >= 4.0
        assert r["estimated_eta_minutes"] >= 10


def test_allergen_and_diet_guardrails(client, db_session):
    # Find a dish with peanut allergen
    peanut_dish = next(d for d in db_session.query(Dish).all() if "peanut" in (d.allergens or []))
    # Ensure its restaurant is open for this test
    rest = db_session.get(Restaurant, peanut_dish.restaurant_id)
    was_open = rest.is_open
    rest.is_open = True
    db_session.commit()

    try:
        token = _get_eval_token(client, diet="nonveg", allergens=["peanuts"], budget=2000)
        res = client.post(
            "/api/cart/items",
            json={"dish_id": peanut_dish.id, "quantity": 1},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert res.status_code == 400
        assert "peanut" in res.json()["detail"].lower()
    finally:
        rest.is_open = was_open
        db_session.commit()

    # Non-veg dish rejected for veg user
    nonveg_dish = db_session.query(Dish).filter(Dish.veg_type == "nonveg").first()
    rest2 = db_session.get(Restaurant, nonveg_dish.restaurant_id)
    was_open2 = rest2.is_open
    rest2.is_open = True
    db_session.commit()
    try:
        veg_token = _get_eval_token(client, diet="veg", allergens=[], budget=2000)
        res2 = client.post(
            "/api/cart/items",
            json={"dish_id": nonveg_dish.id, "quantity": 1},
            headers={"Authorization": f"Bearer {veg_token}"},
        )
        assert res2.status_code == 400
        assert "vegetarian" in res2.json()["detail"].lower()
    finally:
        rest2.is_open = was_open2
        db_session.commit()

    # Non-jain veg dish rejected for jain user
    non_jain_veg = (
        db_session.query(Dish)
        .filter(Dish.veg_type == "veg", Dish.jain_friendly.is_(False))
        .first()
    )
    rest3 = db_session.get(Restaurant, non_jain_veg.restaurant_id)
    was_open3 = rest3.is_open
    rest3.is_open = True
    db_session.commit()
    try:
        jain_token = _get_eval_token(client, diet="jain", allergens=[], budget=2000)
        res3 = client.post(
            "/api/cart/items",
            json={"dish_id": non_jain_veg.id, "quantity": 1},
            headers={"Authorization": f"Bearer {jain_token}"},
        )
        assert res3.status_code == 400
        assert "jain" in res3.json()["detail"].lower()
    finally:
        rest3.is_open = was_open3
        db_session.commit()


def test_closed_restaurant_rejected(client, db_session):
    closed_rest = db_session.query(Restaurant).filter(Restaurant.is_open.is_(False)).first()
    assert closed_rest is not None
    dish = db_session.query(Dish).filter(Dish.restaurant_id == closed_rest.id, Dish.veg_type == "veg").first()
    token = _get_eval_token(client, diet="nonveg", budget=2000)
    res = client.post(
        "/api/cart/items",
        json={"dish_id": dish.id, "quantity": 1},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert res.status_code == 400
    assert "closed" in res.json()["detail"].lower()


def test_budget_and_high_value_2000_confirmation(client, db_session):
    # Budget enforcement
    token = _get_eval_token(client, diet="veg", allergens=[], budget=300)
    # D0001 is 343 > 300
    res = client.post(
        "/api/cart/items",
        json={"dish_id": "D0001", "quantity": 1},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert res.status_code == 400
    assert "budget" in res.json()["detail"].lower()

    # High-value > 2000 confirmation
    hv_token = _get_eval_token(client, diet="veg", allergens=[], budget=5000)
    # D0001 is 343 * 6 = 2058 > 2000
    add_res = client.post(
        "/api/cart/items",
        json={"dish_id": "D0001", "quantity": 6},
        headers={"Authorization": f"Bearer {hv_token}"},
    )
    assert add_res.status_code == 200
    prev = client.post("/api/orders/preview", headers={"Authorization": f"Bearer {hv_token}"})
    assert prev.status_code == 200
    assert prev.json()["requires_high_value_confirmation"] is True
    conf_id = prev.json()["confirmation_id"]

    # Without high_value_confirmed=True -> rejected
    fail_place = client.post(
        "/api/orders",
        json={"confirmation_id": conf_id, "high_value_confirmed": False},
        headers={"Authorization": f"Bearer {hv_token}"},
    )
    assert fail_place.status_code == 400
    assert "2000" in fail_place.json()["detail"]

    # With high_value_confirmed=True -> succeeds
    ok_place = client.post(
        "/api/orders",
        json={"confirmation_id": conf_id, "high_value_confirmed": True},
        headers={"Authorization": f"Bearer {hv_token}"},
    )
    assert ok_place.status_code == 201


def test_confirmation_single_use_expiry_and_cart_mutation_invalidation(client, db_session):
    token = _get_eval_token(client, diet="veg", allergens=[], budget=2000)
    client.post(
        "/api/cart/items",
        json={"dish_id": "D0001", "quantity": 1},
        headers={"Authorization": f"Bearer {token}"},
    )
    prev = client.post("/api/orders/preview", headers={"Authorization": f"Bearer {token}"})
    conf_id = prev.json()["confirmation_id"]

    # Mutate cart -> invalidates confirmation
    client.post(
        "/api/cart/items",
        json={"dish_id": "D0001", "quantity": 1},
        headers={"Authorization": f"Bearer {token}"},
    )
    stale_place = client.post(
        "/api/orders",
        json={"confirmation_id": conf_id},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert stale_place.status_code == 409

    # New preview, expire it manually -> rejected
    prev2 = client.post("/api/orders/preview", headers={"Authorization": f"Bearer {token}"})
    conf_id2 = prev2.json()["confirmation_id"]
    conf_row = db_session.query(OrderConfirmation).filter_by(confirmation_id=conf_id2).first()
    conf_row.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
    db_session.commit()

    exp_place = client.post(
        "/api/orders",
        json={"confirmation_id": conf_id2},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert exp_place.status_code == 400
    assert "expired" in exp_place.json()["detail"].lower()

    # New preview -> place -> reuse same confirmation_id -> rejected
    prev3 = client.post("/api/orders/preview", headers={"Authorization": f"Bearer {token}"})
    conf_id3 = prev3.json()["confirmation_id"]
    ok_place = client.post(
        "/api/orders",
        json={"confirmation_id": conf_id3},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert ok_place.status_code == 201
    order_id = ok_place.json()["id"]

    reuse_place = client.post(
        "/api/orders",
        json={"confirmation_id": conf_id3},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert reuse_place.status_code == 409

    # Cancel order in PLACED state
    cancel_res = client.post(
        f"/api/orders/{order_id}/cancel",
        json={"reason": "Changed my mind"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert cancel_res.status_code == 200
    assert cancel_res.json()["order_status"] == "CANCELLED"
