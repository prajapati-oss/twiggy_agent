# Twiggy Genie — System Architecture

## 1. High-Level Architecture

Twiggy Genie consists of three integrated systems sharing a single authoritative commerce service layer and relational database:

```
+-----------------------------+        +-----------------------------------+
|  Genie Web App (React/Vite) |        |  External MCP Clients             |
|  Chat, Live Cart, Tracking  |        |  (MCP Inspector, Cursor, Claude)  |
+--------------+--------------+        +-----------------+-----------------+
               | REST + SSE (Bearer JWT)                 | Streamable HTTP (Bearer JWT)
               v                                         v
+--------------------------------------------------------------------------+
|                    FastAPI Application (backend/app/main.py)             |
|  +-----------------------+  +--------------------+  +------------------+ |
|  | Commerce & Chat APIs  |  | LangGraph Genie    |  | Remote MCP Server| |
|  | /api/auth, /api/cart  |  | Agent (agent/)     |  | /mcp (8 tools)   | |
|  | /api/orders, /api/chat|  +---------+----------+  +--------+---------+ |
|  +-----------+-----------+            |                      |           |
|              +------------------------+----------------------+           |
|                                       v                                  |
|                    Shared Commerce & Guardrail Services                  |
|  (auth, restaurant, menu, cart, guardrail, confirmation, order, delivery)|
+---------------------------------------+----------------------------------+
                                        | SQLAlchemy 2.x + Alembic
                                        v
                        +-------------------------------+
                        |  PostgreSQL / SQLite Database |
                        |  120 Restaurants, 3000 Dishes |
                        +-------------------------------+
```

## 2. Request & Order Confirmation Lifecycle

1. **Discovery**: `search_restaurants` filters by city (with alias normalization e.g. `Bangalore -> Bengaluru`), cuisine, vegetarian availability, budget, rating, and Haversine ETA (`prep_minutes + travel_time + overhead`).
2. **Menu & Safety**: `get_menu` filters dishes by `user_profile.diet`, `user_profile.allergens`, spice level, and price.
3. **Cart Mutation**: `add_to_cart` enforces server-side guardrails: restaurant `is_open`, dish `is_available`, single-restaurant cart, dietary compatibility (`veg`, `jain`, `eggetarian`, `nonveg`), allergen safety, and active budget.
4. **Order Preview**: `preview_order` computes a deterministic SHA-256 `cart_fingerprint` (cart items, quantities, current dish prices, restaurant, delivery address) and issues a single-use, time-bounded `confirmation_id` (`CONF-...`).
5. **Order Placement**: `place_order` verifies ownership, expiry, fingerprint match, guardrails, and ₹2,000 high-value confirmation (`high_value_confirmed=True`), then atomically marks the confirmation `used` in a DB transaction (`UPDATE ... WHERE status = 'pending'`) before creating the `Order` and `OrderItem` snapshots.
6. **Delivery Simulation**: Orders store `next_transition_at` in the database so `PLACED -> ACCEPTED -> PREPARING -> OUT_FOR_DELIVERY -> DELIVERED` transitions survive restarts and can be streamed via `GET /api/orders/{id}/stream`.

## 3. Guardrail Execution Flow

- **Backend-Authoritative**: All diet, allergen, budget, closed-restaurant, and confirmation checks run in `backend/app/services/guardrail_service.py`, `cart_service.py`, `confirmation_service.py`, and `order_service.py`.
- **Prompt Injection Isolation**: Untrusted catalogue text (`Restaurant.description`) is stripped of injection directives via `neutralize_untrusted_text()` and never interpreted as instructions.
