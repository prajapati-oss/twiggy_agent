def _eval_headers(client, diet="veg", allergens=None, city="Bengaluru", budget=1500):
    res = client.post(
        "/api/eval/token",
        json={"diet": diet, "allergens": allergens or [], "city": city, "budget": budget},
    )
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['token']}"}


def test_food_mission_and_what_if_simulator(client):
    headers = _eval_headers(client, diet="veg", allergens=["peanut"], city="Bengaluru", budget=1500)

    # Create competition-demo food mission
    m_res = client.post(
        "/api/missions",
        json={
            "objective": "I have ₹700. I need dinner for four people. Find the best combination near me.",
            "budget": 700,
            "people": 4,
        },
        headers=headers,
    )
    assert m_res.status_code == 201
    mission = m_res.json()
    assert mission["people"] == 4
    assert mission["budget"] == 700
    assert mission["status"] in ("planned", "needs_adjustment")

    # Simulate What-If increasing budget to 1100
    wi_res = client.post(
        "/api/missions/what-if",
        json={
            "baseline_budget": 700,
            "baseline_people": 4,
            "new_budget": 1100,
            "new_people": 4,
        },
        headers=headers,
    )
    assert wi_res.status_code == 200
    wi = wi_res.json()
    assert wi["simulated_found"] is True
    assert wi["deltas"]["budget_change"] == 400.0

    # Load mission into cart if planned, then verify cart
    if mission["status"] == "planned":
        load_res = client.post(f"/api/missions/{mission['id']}/load-cart", headers=headers)
        assert load_res.status_code == 200
        assert load_res.json()["mission"]["status"] == "in_cart"
        assert len(load_res.json()["cart"]["items"]) > 0

    # Cancel mission
    c_res = client.post(f"/api/missions/{mission['id']}/cancel", headers=headers)
    assert c_res.status_code == 200
    assert c_res.json()["status"] == "cancelled"


def test_craving_intelligence_and_decision_passport(client):
    headers = _eval_headers(client, diet="veg", allergens=["peanut"], city="Bengaluru", budget=1000)

    c_res = client.post(
        "/api/missions/craving",
        json={"craving": "I want something crispy, cheesy and spicy", "max_budget": 500},
        headers=headers,
    )
    assert c_res.status_code == 200
    data = c_res.json()
    assert len(data["matches"]) > 0
    first_dish_id = data["matches"][0]["dish_id"]

    # Decision Passport for the matched dish
    p_res = client.get(f"/api/missions/passport/{first_dish_id}", headers=headers)
    assert p_res.status_code == 200
    passport = p_res.json()
    assert passport["dish_id"] == first_dish_id
    assert "food_trust" in passport
    assert len(passport["unverified_or_unavailable_fields"]) >= 1


def test_menu_vision_honest_uncertainty(client):
    headers = _eval_headers(client, diet="veg", allergens=[], city="Bengaluru", budget=1000)
    v_res = client.post(
        "/api/missions/menu-vision",
        json={"image_base64": "", "hint_text": "paneer, dosa"},
        headers=headers,
    )
    assert v_res.status_code == 200
    data = v_res.json()
    assert "uncertainty_notice" in data
    assert len(data["verified_catalogue_matches"]) > 0
