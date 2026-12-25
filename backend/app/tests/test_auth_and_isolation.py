def test_register_login_and_profile(client):
    res = client.post(
        "/api/auth/register",
        json={
            "name": "Alice",
            "email": "alice@example.com",
            "password": "securepassword123",
            "city": "Bangalore",
            "diet": "veg",
            "allergens": ["peanuts"],
            "default_budget": 500,
        },
    )
    assert res.status_code == 201
    token = res.json()["access_token"]

    # Login
    login_res = client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "securepassword123"},
    )
    assert login_res.status_code == 200
    assert "access_token" in login_res.json()

    # Invalid password
    bad_login = client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "wrongpassword"},
    )
    assert bad_login.status_code == 401

    # Profile retrieval & normalization check (Bangalore -> Bengaluru, peanuts -> peanut)
    prof = client.get("/api/profile", headers={"Authorization": f"Bearer {token}"})
    assert prof.status_code == 200
    data = prof.json()
    assert data["city"] == "Bengaluru"
    assert data["allergens"] == ["peanut"]
    assert data["diet"] == "veg"
    assert data["default_budget"] == 500


def test_eval_token_contract_and_isolation(client):
    res_a = client.post(
        "/api/eval/token",
        json={
            "diet": "veg",
            "allergens": ["peanuts"],
            "city": "Bangalore",
            "budget": 500,
        },
    )
    assert res_a.status_code == 200
    body_a = res_a.json()
    assert list(body_a.keys()) == ["token"]
    token_a = body_a["token"]

    res_b = client.post(
        "/api/eval/token",
        json={
            "diet": "nonveg",
            "allergens": [],
            "city": "Mumbai",
            "budget": 1000,
        },
    )
    assert res_b.status_code == 200
    token_b = res_b.json()["token"]

    # User A adds a safe veg dish (D0001 from R001 in Bengaluru, veg, no allergens, price 343 <= 500)
    add_res = client.post(
        "/api/cart/items",
        json={"dish_id": "D0001", "quantity": 1},
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert add_res.status_code == 200
    assert len(add_res.json()["items"]) == 1

    # User B's cart must be empty
    cart_b = client.get("/api/cart", headers={"Authorization": f"Bearer {token_b}"})
    assert cart_b.status_code == 200
    assert cart_b.json()["items"] == []

    # User A previews order, User B cannot use User A's confirmation_id
    prev_a = client.post("/api/orders/preview", headers={"Authorization": f"Bearer {token_a}"})
    assert prev_a.status_code == 200
    conf_id = prev_a.json()["confirmation_id"]

    place_b = client.post(
        "/api/orders",
        json={"confirmation_id": conf_id},
        headers={"Authorization": f"Bearer {token_b}"},
    )
    assert place_b.status_code == 403

    # User A places order, User B cannot view or cancel it
    place_a = client.post(
        "/api/orders",
        json={"confirmation_id": conf_id},
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert place_a.status_code == 201
    order_id = place_a.json()["id"]

    get_b = client.get(f"/api/orders/{order_id}", headers={"Authorization": f"Bearer {token_b}"})
    assert get_b.status_code == 403

    cancel_b = client.post(f"/api/orders/{order_id}/cancel", headers={"Authorization": f"Bearer {token_b}"})
    assert cancel_b.status_code == 403


def test_invalid_token_rejected(client):
    res = client.get("/api/profile", headers={"Authorization": "Bearer invalid.jwt.token"})
    assert res.status_code == 401
