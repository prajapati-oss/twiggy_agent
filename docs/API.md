# Twiggy Genie — REST API Specification

Interactive OpenAPI / Swagger UI is available at `http://localhost:8000/docs` when the backend is running.

## Health
- `GET /health` — Service health check.

## Authentication & Evaluation
- `POST /api/auth/register` — Register a user + dietary profile, returns `access_token`.
- `POST /api/auth/login` — Authenticate with email/password, returns `access_token`.
- `GET /api/auth/me` — Get authenticated user and profile (`Bearer` required).
- `POST /api/eval/token` — Create isolated evaluation user + profile, returns `{"token": "..."}`.

## User Profile
- `GET /api/profile` — Retrieve dietary, allergen, address, and budget profile.
- `PUT /api/profile` / `PATCH /api/profile` — Update profile fields.

## Restaurants & Menus
- `GET /api/restaurants` — Search restaurants (`city`, `cuisine`, `vegetarian`, `max_budget`, `min_rating`, `max_eta`, `query`, `only_open`).
- `GET /api/restaurants/{id}` — Get restaurant details.
- `GET /api/restaurants/{id}/menu` — Get restaurant dishes (`query`, `veg_only`, `jain_only`, `max_price`, `min_spice`, `max_spice`, `safe_only`).

## Cart
- `GET /api/cart` — View active cart.
- `POST /api/cart/items` — Add dish (`dish_id`, `quantity`, optional `active_budget`).
- `PUT /api/cart/items/{dish_id}` — Update quantity (`0` removes item).
- `DELETE /api/cart/items/{dish_id}` — Remove item.
- `DELETE /api/cart` — Clear cart.

## Orders & Live Tracking
- `POST /api/orders/preview` — Generate `confirmation_id` and order preview.
- `POST /api/orders` — Place order with `confirmation_id` (and `high_value_confirmed=true` if total > ₹2,000).
- `GET /api/orders` — List user's orders.
- `GET /api/orders/{id}` — Get order status and delivery events.
- `POST /api/orders/{id}/cancel` — Cancel order (`PLACED` or `ACCEPTED`).
- `GET /api/orders/{id}/stream` — SSE stream of order status transitions.

## Genie AI Chat
- `GET /api/chat/conversations` — List conversations.
- `POST /api/chat/conversations` — Create conversation.
- `GET /api/chat/conversations/{id}` — Get conversation messages.
- `POST /api/chat/conversations/{id}/messages` — Send message (JSON response).
- `POST /api/chat/conversations/{id}/stream` — Send message (SSE streaming: `message_start`, `tool_start`, `tool_result`, `text_delta`, `message_complete`, `error`).
- `POST /api/chat/conversations/{id}/confirm` — Confirm & place order from chat UI.

## Remote MCP Server
- `POST /mcp/` (and `GET /mcp/`) — Streamable HTTP MCP endpoint requiring `Authorization: Bearer <token>`.
