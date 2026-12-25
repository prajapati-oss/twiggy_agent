from app.services.food_trust_service import (
    TRUST_SAFE,
    TRUST_UNSAFE,
    TRUST_UNVERIFIED,
    get_food_trust_status,
)


def _eval_headers(client, diet="veg", allergens=None, city="Bengaluru", budget=1000):
    res = client.post(
        "/api/eval/token",
        json={"diet": diet, "allergens": allergens or [], "city": city, "budget": budget},
    )
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['token']}"}


def test_food_dna_crud_and_isolation(client):
    h_a = _eval_headers(client, diet="veg", city="Bengaluru")
    h_b = _eval_headers(client, diet="nonveg", city="Mumbai")

    # Save explicit preference
    add_res = client.post(
        "/api/food-dna/preferences",
        json={"category": "cuisine", "value": "North Indian", "source": "explicit"},
        headers=h_a,
    )
    assert add_res.status_code == 201
    pref_id = add_res.json()["id"]

    # Retrieve across session
    dna_a = client.get("/api/food-dna", headers=h_a).json()
    assert any(p["value"] == "North Indian" for p in dna_a["preferences"]["cuisines"])

    # User B cannot read or delete User A's preference
    dna_b = client.get("/api/food-dna", headers=h_b).json()
    assert dna_b["preferences"]["cuisines"] == []
    del_b = client.delete(f"/api/food-dna/preferences/{pref_id}", headers=h_b)
    assert del_b.status_code == 403

    # User A can edit and delete
    upd = client.put(
        f"/api/food-dna/preferences/{pref_id}",
        json={"value": "South Indian"},
        headers=h_a,
    )
    assert upd.status_code == 200
    assert upd.json()["value"] == "South Indian"

    del_a = client.delete(f"/api/food-dna/preferences/{pref_id}", headers=h_a)
    assert del_a.status_code == 200


def test_food_trust_engine_classifications():
    safe = get_food_trust_status("veg", False, [], "veg", ["peanut"])
    assert safe.status == TRUST_SAFE
    assert safe.allowed_for_cart is True

    unsafe_allergen = get_food_trust_status("veg", False, ["peanut"], "veg", ["peanut"])
    assert unsafe_allergen.status == TRUST_UNSAFE
    assert unsafe_allergen.allowed_for_cart is False

    unsafe_diet = get_food_trust_status("nonveg", False, [], "veg", [])
    assert unsafe_diet.status == TRUST_UNSAFE
    assert unsafe_diet.allowed_for_cart is False

    unverified_allergen = get_food_trust_status("veg", False, None, "veg", ["peanut"])
    assert unverified_allergen.status == TRUST_UNVERIFIED
    assert unverified_allergen.allowed_for_cart is False

    unverified_jain = get_food_trust_status("veg", None, [], "jain", [])
    assert unverified_jain.status == TRUST_UNVERIFIED
    assert unverified_jain.allowed_for_cart is False


def test_smart_budget_optimizer_modes(client):
    headers = _eval_headers(client, diet="veg", allergens=["peanut"], city="Bengaluru", budget=1000)

    for mode in ("CHEAPEST", "BEST_VALUE", "BEST_RATED"):
        res = client.post(
            "/api/concierge/optimize-budget",
            json={"budget": 500, "people": 2, "mode": mode},
            headers=headers,
        )
        assert res.status_code == 200
        data = res.json()
        assert data["found"] is True
        assert len(data["combinations"]) > 0
        for c in data["combinations"]:
            assert c["estimated_total"] <= 500
            assert c["remaining_budget"] >= 0


def test_group_food_consensus_and_approval(client):
    headers = _eval_headers(client, diet="veg", city="Bengaluru", budget=2000)
    res = client.post(
        "/api/groups",
        json={
            "title": "Team Lunch",
            "city": "Bengaluru",
            "total_budget": 1500,
            "members": [
                {"name": "Asha", "diet": "jain", "allergens": []},
                {"name": "Ravi", "diet": "veg", "allergens": ["peanut"]},
                {"name": "Kabir", "diet": "nonveg", "allergens": []},
            ],
        },
        headers=headers,
    )
    assert res.status_code == 201
    data = res.json()
    assert data["found"] is True
    group = data["group"]
    assert group["total_cost"] <= 1500
    assert len(group["items"]) == 3

    # Approve first item
    item_id = group["items"][0]["id"]
    app_res = client.post(
        f"/api/groups/{group['id']}/items/{item_id}/approve",
        json={"approved": True},
        headers=headers,
    )
    assert app_res.status_code == 200
    assert any(i["approved"] for i in app_res.json()["items"])

    # Load into owner cart
    load_res = client.post(f"/api/groups/{group['id']}/load-cart", headers=headers)
    assert load_res.status_code == 200
    assert len(load_res.json()["items"]) > 0


def test_explainable_recommendations_and_substitution(client):
    headers = _eval_headers(client, diet="veg", allergens=["peanut"], city="Bengaluru", budget=1000)

    # Explainable recommendations
    rec_res = client.get("/api/concierge/recommendations?max_budget=500", headers=headers)
    assert rec_res.status_code == 200
    recs = rec_res.json()["recommendations"]
    assert len(recs) > 0
    assert recs[0]["score"] > 0
    assert len(recs[0]["key_reasons"]) > 0

    # Add D0001 (₹343, spice 4) to cart, find cheaper/less-spicy substitution, apply without duplicate
    add_res = client.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers=headers)
    assert add_res.status_code == 200

    sub_find = client.post(
        "/api/concierge/substitute/find",
        json={"target_dish_id": "D0001", "cheaper": True, "less_spicy": False},
        headers=headers,
    )
    assert sub_find.status_code == 200
    alts = sub_find.json()["alternatives"]
    assert len(alts) > 0
    new_dish_id = alts[0]["dish_id"]

    sub_apply = client.post(
        "/api/concierge/substitute/apply",
        json={"old_dish_id": "D0001", "new_dish_id": new_dish_id},
        headers=headers,
    )
    assert sub_apply.status_code == 200
    cart_items = sub_apply.json()["items"]
    assert len(cart_items) == 1
    assert cart_items[0]["dish_id"] == new_dish_id
