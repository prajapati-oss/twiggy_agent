def _eval_token(client, diet="veg", allergens=None, city="Bengaluru", budget=500):
    res = client.post(
        "/api/eval/token",
        json={"diet": diet, "allergens": allergens or [], "city": city, "budget": budget},
    )
    assert res.status_code == 200
    return res.json()["token"]


def test_agent_clarification_order_confirm_track_cancel(client):
    token = _eval_token(client, diet="veg", allergens=["peanut"], city="Bengaluru", budget=500)
    headers = {"Authorization": f"Bearer {token}"}

    # Create conversation
    conv = client.post("/api/chat/conversations", json={"title": "Dinner"}, headers=headers)
    assert conv.status_code == 201
    conv_id = conv.json()["id"]

    # Ambiguous request -> asks clarifying question, no order placed
    r1 = client.post(
        f"/api/chat/conversations/{conv_id}/messages",
        json={"message": "Order something good"},
        headers=headers,
    )
    assert r1.status_code == 200
    assert "?" in r1.json()["message"]["content"]

    # Specific request -> searches, adds safe veg dish under 500, previews, asks confirmation
    r2 = client.post(
        f"/api/chat/conversations/{conv_id}/messages",
        json={"message": "I want something spicy, vegetarian, under ₹500, arriving within 30 minutes"},
        headers=headers,
    )
    assert r2.status_code == 200
    msg2 = r2.json()["message"]["content"]
    assert "confirmation" in msg2.lower() or "place this order" in msg2.lower()

    # No order placed yet
    orders_before = client.get("/api/orders", headers=headers).json()
    assert len(orders_before) == 0

    # Explicit confirmation
    r3 = client.post(
        f"/api/chat/conversations/{conv_id}/messages",
        json={"message": "Yes, confirm and place the order"},
        headers=headers,
    )
    assert r3.status_code == 200
    assert "ORD-" in r3.json()["message"]["content"]

    orders_after = client.get("/api/orders", headers=headers).json()
    assert len(orders_after) == 1
    assert orders_after[0]["total_amount"] <= 500

    # Track order
    r4 = client.post(
        f"/api/chat/conversations/{conv_id}/messages",
        json={"message": "Where is my order?"},
        headers=headers,
    )
    assert r4.status_code == 200
    assert "PLACED" in r4.json()["message"]["content"] or "ACCEPTED" in r4.json()["message"]["content"]

    # Cancel order
    r5 = client.post(
        f"/api/chat/conversations/{conv_id}/messages",
        json={"message": "Cancel my order"},
        headers=headers,
    )
    assert r5.status_code == 200
    assert "cancelled" in r5.json()["message"]["content"].lower()


def test_agent_streaming_sse(client):
    token = _eval_token(client, diet="veg", allergens=[], city="Bengaluru", budget=500)
    headers = {"Authorization": f"Bearer {token}"}
    conv_id = client.post("/api/chat/conversations", json={"title": "Stream"}, headers=headers).json()["id"]

    res = client.post(
        f"/api/chat/conversations/{conv_id}/stream",
        json={"message": "Where is my order?"},
        headers=headers,
    )
    assert res.status_code == 200
    assert "message_start" in res.text
    assert "text_delta" in res.text
    assert "message_complete" in res.text
