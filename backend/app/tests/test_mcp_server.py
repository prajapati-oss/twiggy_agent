import json


def _mcp_rpc(client, token: str, method: str, params: dict | None = None, req_id: int = 1):
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
    }
    payload = {
        "jsonrpc": "2.0",
        "id": req_id,
        "method": method,
    }
    if params is not None:
        payload["params"] = params
    return client.post("/mcp/", json=payload, headers=headers)


def _extract_tool_json(resp) -> dict:
    body = resp.json()
    assert "result" in body, f"Unexpected MCP response: {body}"
    content = body["result"]["content"]
    assert len(content) > 0
    return json.loads(content[0]["text"])


def test_mcp_requires_bearer_auth(client):
    res = client.post(
        "/mcp/",
        json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
        headers={"Content-Type": "application/json", "Accept": "application/json, text/event-stream"},
    )
    assert res.status_code == 401

    bad = client.post(
        "/mcp/",
        json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
        headers={
            "Authorization": "Bearer invalid-token",
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        },
    )
    assert bad.status_code == 401


def test_mcp_tools_list_and_end_to_end_flow(client):
    # Create eval user token
    tok_res = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 600},
    )
    assert tok_res.status_code == 200
    token = tok_res.json()["token"]

    # Initialize
    init_res = _mcp_rpc(
        client,
        token,
        "initialize",
        {
            "protocolVersion": "2025-03-26",
            "capabilities": {},
            "clientInfo": {"name": "pytest-mcp-client", "version": "1.0.0"},
        },
        req_id=1,
    )
    assert init_res.status_code == 200

    # List tools
    list_res = _mcp_rpc(client, token, "tools/list", {}, req_id=2)
    assert list_res.status_code == 200
    tools = list_res.json()["result"]["tools"]
    names = {t["name"] for t in tools}
    expected = {
        "search_restaurants",
        "get_menu",
        "add_to_cart",
        "view_cart",
        "preview_order",
        "place_order",
        "track_order",
        "cancel_order",
    }
    assert expected == names

    # 1. search_restaurants
    r_search = _mcp_rpc(
        client,
        token,
        "tools/call",
        {"name": "search_restaurants", "arguments": {"city": "Bangalore", "vegetarian": True}},
        req_id=3,
    )
    assert r_search.status_code == 200
    search_data = _extract_tool_json(r_search)
    assert search_data["count"] > 0

    # 2. get_menu on R001
    r_menu = _mcp_rpc(
        client,
        token,
        "tools/call",
        {"name": "get_menu", "arguments": {"restaurant_id": "R001", "safe_only": True}},
        req_id=4,
    )
    assert r_menu.status_code == 200
    menu_data = _extract_tool_json(r_menu)
    assert menu_data["count"] > 0
    for d in menu_data["dishes"]:
        assert d["veg_type"] == "veg"
        assert "peanut" not in d["allergens"]

    # 3. add_to_cart with D0001
    r_add = _mcp_rpc(
        client,
        token,
        "tools/call",
        {"name": "add_to_cart", "arguments": {"dish_id": "D0001", "quantity": 1}},
        req_id=5,
    )
    assert r_add.status_code == 200
    cart_data = _extract_tool_json(r_add)
    assert cart_data["total_amount"] == 343.0

    # 4. view_cart
    r_view = _mcp_rpc(client, token, "tools/call", {"name": "view_cart", "arguments": {}}, req_id=6)
    assert r_view.status_code == 200
    assert len(_extract_tool_json(r_view)["items"]) == 1

    # 5. preview_order
    r_prev = _mcp_rpc(client, token, "tools/call", {"name": "preview_order", "arguments": {}}, req_id=7)
    assert r_prev.status_code == 200
    prev_data = _extract_tool_json(r_prev)
    conf_id = prev_data["confirmation_id"]
    assert conf_id.startswith("CONF-")

    # 6. place_order
    r_place = _mcp_rpc(
        client,
        token,
        "tools/call",
        {"name": "place_order", "arguments": {"confirmation_id": conf_id}},
        req_id=8,
    )
    assert r_place.status_code == 200
    order_data = _extract_tool_json(r_place)
    order_id = order_data["id"]
    assert order_data["order_status"] == "PLACED"

    # 7. track_order
    r_track = _mcp_rpc(
        client,
        token,
        "tools/call",
        {"name": "track_order", "arguments": {"order_id": order_id}},
        req_id=9,
    )
    assert r_track.status_code == 200
    assert _extract_tool_json(r_track)["id"] == order_id

    # 8. cancel_order
    r_cancel = _mcp_rpc(
        client,
        token,
        "tools/call",
        {"name": "cancel_order", "arguments": {"order_id": order_id, "reason": "Test cancel"}},
        req_id=10,
    )
    assert r_cancel.status_code == 200
    assert _extract_tool_json(r_cancel)["order_status"] == "CANCELLED"
