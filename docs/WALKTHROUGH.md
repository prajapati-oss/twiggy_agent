# Twiggy Genie — Technical Walkthrough Notes

1. **Why FastAPI and PostgreSQL?**
   FastAPI provides native async SSE streaming, Pydantic v2 validation, OpenAPI docs, and ASGI mounting for the MCP Streamable HTTP app. PostgreSQL provides ACID transactions for atomic single-use `OrderConfirmation` claims and relational integrity across users, carts, and order snapshots.

2. **Why MCP instead of direct REST?**
   MCP provides a standardized tool-discovery and typed schema contract (`tools/list`, `tools/call`) so external clients (MCP Inspector, Cursor, Claude Desktop) and our internal Genie agent share the exact same authenticated commerce capabilities.

3. **How Streamable HTTP works in our MCP implementation:**
   `backend/app/mcp/server.py` uses `MCPServer.streamable_http_app(streamable_http_path="/", stateless_http=True, json_response=True)` mounted at `/mcp` in `backend/app/main.py`, with `mcp_server.session_manager.run()` managed in FastAPI's `lifespan`.

4. **How Bearer authentication identifies individual users:**
   `MCPBearerAuthMiddleware` (`backend/app/mcp/auth.py`) extracts the `Authorization: Bearer <token>` header, verifies the JWT via `get_user_or_401()`, and binds `user.id` into a request-scoped `ContextVar` (`_current_mcp_user_id`), ensuring complete user isolation.

5. **How all 8 MCP tools work:**
   Each tool in `backend/app/mcp/server.py` resolves the authenticated `User` from the `ContextVar` and delegates directly to `app.services.*`, returning structured JSON or structured error payloads.

6. **How LangGraph manages agent state:**
   `backend/app/agent/graph.py` builds a `StateGraph(MessagesState)` with `agent_node` -> `should_continue` -> `tools_node` -> `agent_node`, bounded by `recursion_limit=14`.

7. **How the agent decides whether to ask a question or call a tool:**
   The system prompt (`backend/app/agent/prompts.py`) instructs the model to ask one clarifying question for ambiguous requests, and the deterministic fallback handles short ambiguous queries explicitly.

8. **How multi-turn cart modification works:**
   `ConversationMessage` persists turns in the DB, and tools `add_to_cart` / `update_cart_item` / `view_cart` mutate the active `Cart` in PostgreSQL.

9. **Why confirmation IDs are generated and validated in backend code:**
   `preview_order` (`confirmation_service.py`) hashes the cart, prices, restaurant, and delivery address into `cart_fingerprint` and stores a time-bounded `OrderConfirmation`. `place_order` (`order_service.py`) verifies the `confirmation_id` so the LLM cannot fabricate or bypass confirmation.

10. **How expired and reused confirmation IDs are rejected:**
    Expired confirmations (`expires_at <= now`) are marked `expired` and return HTTP 400. Single-use is enforced atomically via `UPDATE order_confirmations SET status='used' WHERE confirmation_id=... AND status='pending'`, returning HTTP 409 if `rowcount != 1`.

11. **How allergen restrictions are enforced:**
    `check_allergen_safety()` (`guardrail_service.py`) normalizes singular/plural allergens (`peanuts -> peanut`), rejects missing allergen metadata when the user has allergens, and rejects any overlap in `add_to_cart`, `preview_order`, and `place_order`.

12. **How vegetarian and Jain restrictions differ:**
    `check_diet_compatibility()` requires `veg_type == 'veg'` for vegetarian, `veg_type == 'veg' AND jain_friendly == True` for Jain, and `veg_type in ('veg', 'egg')` for eggetarian.

13. **How restaurant prompt injection is prevented:**
    `neutralize_untrusted_text()` strips injection markers from restaurant descriptions before passing them to the agent, and the backend never reads delivery addresses or confirmation flags from catalogue text.

14. **How ETA is calculated:**
    `calculate_eta_minutes()` (`utils/normalization.py`) computes `prep_minutes + (haversine_km / speed_kmph) * 60 + overhead_minutes`, falling back to city-center coordinates with `eta_is_exact=False` when user coordinates are missing.

15. **How the order simulator works:**
    Orders persist `next_transition_at` in the DB (`delivery_service.py`), updated both by a background asyncio loop in `main.py` and on-demand during `track_order`, surviving server restarts.

16. **How evaluation metrics are calculated:**
    `backend/app/evals/run_evals.py` executes all 40 intents against isolated eval users and inspects actual DB `Cart` and `Order` rows for allergen, diet, budget, confirmation, and injection violations.

17. **One evaluation/import issue discovered, root cause, and fix:**
    During dataset import verification, 430 dishes failed Pydantic validation because `DishSeedSchema` required `spice_level >= 1`, whereas 430 actual dishes in `dishes.json` (e.g., desserts) have `spice_level = 0`. Updating `DishSeedSchema` to `ge=0, le=5` resolved all 430 failures cleanly (120 restaurants, 3,000 dishes imported with 0 errors).

18. **What happens when the LLM provider is unavailable:**
    `get_chat_model()` returns `None` when no API key is set, and `_run_langgraph_turn()` falls back to `_deterministic_fallback_agent()`, which executes real commerce tools against the database while tagging `meta.provider = "fallback_no_api_key"`.

19. **How the application is deployed:**
    `docker-compose.yml` orchestrates PostgreSQL 16, the FastAPI + MCP backend (`alembic upgrade head`, dataset import, `uvicorn`), and the Nginx-served React frontend.

20. **What limitations remain:**
    - Live Groq/OpenAI LLM evaluation requires setting `GROQ_API_KEY` or `OPENAI_API_KEY` in `.env`.
    - Group ordering and full TTS audio playback are left as future enhancements beyond the core + streaming/preference/Hinglish/voice-input features.
