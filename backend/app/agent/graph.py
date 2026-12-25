import json
import re
import time
from typing import Any, AsyncGenerator, Dict, List, Optional, Tuple
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langgraph.graph import END, START, MessagesState, StateGraph
from sqlalchemy.orm import Session

from app.agent.llm_provider import get_chat_model
from app.agent.prompts import build_system_prompt
from app.agent.tools import build_agent_tools, get_user_preference_memory
from app.models.order import Order, OrderConfirmation
from app.models.user import User
from app.services import food_dna_service


def _extract_budget_override(text: str) -> Optional[float]:
    m = re.search(r"(?:under|below|within|ke andar|budget)\s*[₹rs.\s]*(\d{2,5})", text.lower())
    if m:
        return float(m.group(1))
    return None


def _is_degenerate_reply(text: str) -> bool:
    if not text or not text.strip():
        return True
    ellipsis_count = text.count("...") + text.count("…")
    return ellipsis_count >= 8


def _format_from_traces(traces: List[Dict[str, Any]]) -> Optional[str]:
    for tr in reversed(traces):
        if tr.get("status") != "ok" or not isinstance(tr.get("result"), dict):
            continue
        res = tr["result"]
        if tr.get("tool") == "track_order":
            items_str = ", ".join(f"{i['name']} × {i['qty']}" for i in res.get("items", []))
            return (
                f"**Order `{res['id']}`** from **{res.get('restaurant_name', '')}**\n\n"
                f"- **Status:** {res['order_status']}\n"
                f"- **Items:** {items_str}\n"
                f"- **Total:** ₹{res['total_amount']:.2f}\n"
                f"- **Delivery Address:** {res.get('delivery_address', '')}"
            )
        if tr.get("tool") == "preview_order":
            return (
                f"I've prepared your order from **{res['restaurant_name']}**.\n\n"
                f"Your order total is ₹{res['total_amount']:.2f} (Confirmation ID: `{res['confirmation_id']}`). "
                f"Would you like me to place this order?"
            )
    return None


def _run_langgraph_turn(
    db: Session,
    user: User,
    history: List[Dict[str, str]],
    user_message: str,
) -> Tuple[str, List[Dict[str, Any]], Dict[str, Any]]:
    """
    Execute a single conversational turn using LangGraph + configured LLM,
    or deterministic structured tool workflow if no LLM API key is configured.
    """
    llm = get_chat_model()
    active_budget = _extract_budget_override(user_message)
    food_dna_service.extract_and_save_explicit_preferences(db, user.id, user_message)
    tools = build_agent_tools(db, user, active_budget=active_budget)
    tool_map = {t.name: t for t in tools}

    if llm is None:
        return _deterministic_fallback_agent(db, user, history, user_message, tool_map, active_budget)

    profile_dict = {
        "city": user.profile.city if user.profile else "Bengaluru",
        "address": user.profile.address if user.profile else "Default Address",
        "diet": user.profile.diet if user.profile else "veg",
        "allergens": user.profile.allergens if user.profile else [],
        "default_budget": user.profile.default_budget if user.profile else None,
    }
    prefs = get_user_preference_memory(db, user.id)
    food_dna = food_dna_service.build_food_dna_summary(db, user)
    sys_prompt = build_system_prompt(profile_dict, prefs, food_dna=food_dna)

    lc_messages: List[Any] = [SystemMessage(content=sys_prompt)]
    for msg in history[-12:]:
        if msg["role"] == "user":
            lc_messages.append(HumanMessage(content=msg["content"]))
        elif msg["role"] == "assistant":
            lc_messages.append(AIMessage(content=msg["content"]))
    lc_messages.append(HumanMessage(content=user_message))

    llm_with_tools = llm.bind_tools(tools)
    tool_traces: List[Dict[str, Any]] = []
    usage_meta: Dict[str, Any] = {"provider": "llm", "input_tokens": 0, "output_tokens": 0}

    def agent_node(state: MessagesState):
        resp = llm_with_tools.invoke(state["messages"])
        if hasattr(resp, "usage_metadata") and resp.usage_metadata:
            usage_meta["input_tokens"] += resp.usage_metadata.get("input_tokens", 0)
            usage_meta["output_tokens"] += resp.usage_metadata.get("output_tokens", 0)
        return {"messages": [resp]}

    def tools_node(state: MessagesState):
        last = state["messages"][-1]
        outputs = []
        for tc in last.tool_calls:
            t0 = time.perf_counter()
            tool_fn = tool_map.get(tc["name"])
            if not tool_fn:
                res = {"error": True, "message": f"Unknown tool: {tc['name']}"}
            else:
                res = tool_fn.invoke(tc["args"])
            dt_ms = round((time.perf_counter() - t0) * 1000, 1)
            tool_traces.append(
                {
                    "tool": tc["name"],
                    "args": tc["args"],
                    "status": "error" if isinstance(res, dict) and res.get("error") else "ok",
                    "duration_ms": dt_ms,
                    "result": res,
                }
            )
            outputs.append(ToolMessage(content=json.dumps(res, default=str), tool_call_id=tc["id"]))
        return {"messages": outputs}

    def should_continue(state: MessagesState):
        last = state["messages"][-1]
        if getattr(last, "tool_calls", None):
            return "tools"
        return END

    graph = StateGraph(MessagesState)
    graph.add_node("agent", agent_node)
    graph.add_node("tools", tools_node)
    graph.add_edge(START, "agent")
    graph.add_conditional_edges("agent", should_continue, ["tools", END])
    graph.add_edge("tools", "agent")
    compiled = graph.compile()

    try:
        final_state = compiled.invoke({"messages": lc_messages}, config={"recursion_limit": 24})
        final_msg = final_state["messages"][-1]
        reply_text = final_msg.content if isinstance(final_msg.content, str) else str(final_msg.content)
        if _is_degenerate_reply(reply_text):
            formatted = _format_from_traces(tool_traces)
            if formatted:
                usage_meta["provider"] = "sanitized_from_tool_trace"
                return formatted, tool_traces, usage_meta
            reply_text, fb_traces, fb_meta = _deterministic_fallback_agent(
                db, user, history, user_message, tool_map, active_budget
            )
            return reply_text, tool_traces + fb_traces, fb_meta
        return reply_text, tool_traces, usage_meta
    except Exception as exc:
        formatted = _format_from_traces(tool_traces)
        if formatted:
            usage_meta["provider"] = f"fallback_after_tool:{type(exc).__name__}"
            return formatted, tool_traces, usage_meta

        reply_text, fb_traces, fb_meta = _deterministic_fallback_agent(
            db, user, history, user_message, tool_map, active_budget
        )
        fb_meta["provider"] = f"fallback_llm_error:{type(exc).__name__}"
        return reply_text, tool_traces + fb_traces, fb_meta


def _call_and_trace(tool_map: Dict[str, Any], name: str, args: Dict[str, Any], traces: List[Dict[str, Any]]) -> Dict[str, Any]:
    t0 = time.perf_counter()
    res = tool_map[name].invoke(args)
    dt_ms = round((time.perf_counter() - t0) * 1000, 1)
    traces.append(
        {
            "tool": name,
            "args": args,
            "status": "error" if isinstance(res, dict) and res.get("error") else "ok",
            "duration_ms": dt_ms,
            "result": res,
        }
    )
    return res


def _deterministic_fallback_agent(
    db: Session,
    user: User,
    history: List[Dict[str, str]],
    user_message: str,
    tool_map: Dict[str, Any],
    active_budget: Optional[float],
) -> Tuple[str, List[Dict[str, Any]], Dict[str, Any]]:
    """
    Deterministic fallback workflow used only when no LLM API key is configured.
    Executes real commerce tools against PostgreSQL/SQLite and enforces all guardrails.
    """
    text = user_message.strip()
    lower = text.lower()
    traces: List[Dict[str, Any]] = []
    meta = {"provider": "fallback_no_api_key", "input_tokens": 0, "output_tokens": 0}

    # 1. Explicit confirmation check
    confirm_words = ("yes", "confirm", "place order", "place it", "go ahead", "haan", "kar do", "proceed")
    if any(w == lower or w in lower for w in confirm_words):
        pending_conf = (
            db.query(OrderConfirmation)
            .filter(OrderConfirmation.user_id == user.id, OrderConfirmation.status == "pending")
            .order_by(OrderConfirmation.created_at.desc())
            .first()
        )
        if pending_conf:
            hv = pending_conf.total_amount > 2000 and ("2000" in lower or "high" in lower or "confirm" in lower)
            res = _call_and_trace(
                tool_map,
                "place_order",
                {"confirmation_id": pending_conf.confirmation_id, "high_value_confirmed": hv},
                traces,
            )
            if res.get("error"):
                return f"Could not place order: {res.get('message')}", traces, meta
            return (
                f"Order `{res['id']}` placed at {res.get('restaurant_name', res['restaurant_id'])}! "
                f"Total: ₹{res['total_amount']:.2f}. Status: {res['order_status']}. Estimated delivery: {res['estimated_delivery_minutes']} mins.",
                traces,
                meta,
            )

    # 2. Order tracking / cancellation
    if any(k in lower for k in ("where is my order", "track", "status", "kahan tak")):
        latest = db.query(Order).filter(Order.user_id == user.id).order_by(Order.created_at.desc()).first()
        if not latest:
            return "You don't have any orders yet.", traces, meta
        res = _call_and_trace(tool_map, "track_order", {"order_id": latest.id}, traces)
        if res.get("error"):
            return res.get("message", "Could not track order."), traces, meta
        return (
            f"Order `{res['id']}` is currently **{res['order_status']}** (ETA: {res['estimated_delivery_minutes']} mins).",
            traces,
            meta,
        )

    if "cancel" in lower:
        latest = db.query(Order).filter(Order.user_id == user.id).order_by(Order.created_at.desc()).first()
        if not latest:
            return "You don't have any orders to cancel.", traces, meta
        res = _call_and_trace(tool_map, "cancel_order", {"order_id": latest.id, "reason": "User requested cancellation"}, traces)
        if res.get("error"):
            return f"Cancellation failed: {res.get('message')}", traces, meta
        return f"Order `{res['id']}` has been cancelled.", traces, meta

    # 2.5 Multi-turn cart quantity updates ("make it two", "add one more")
    if any(k in lower for k in ("make it two", "make it 2", "add one more", "ek aur")):
        cart_res = _call_and_trace(tool_map, "view_cart", {}, traces)
        items = cart_res.get("items", [])
        if not items:
            return "Your cart is currently empty. Tell me what you'd like to order!", traces, meta
        first_item = items[0]
        new_qty = 2 if ("two" in lower or "2" in lower) else first_item["quantity"] + 1
        upd_res = _call_and_trace(
            tool_map, "update_cart_item", {"dish_id": first_item["dish_id"], "quantity": new_qty}, traces
        )
        if upd_res.get("error"):
            return f"Could not update quantity: {upd_res.get('message')}", traces, meta
        prev_res = _call_and_trace(tool_map, "preview_order", {}, traces)
        if prev_res.get("error"):
            return f"Updated {first_item['dish_name']} to {new_qty}, but preview failed: {prev_res.get('message')}", traces, meta
        return (
            f"Updated **{first_item['dish_name']}** to quantity {new_qty}.\n\n"
            f"Your order total is ₹{prev_res['total_amount']:.2f} (Confirmation ID: `{prev_res['confirmation_id']}`). "
            f"Would you like me to place this order?",
            traces,
            meta,
        )

    # 2.7 Smart substitution ("replace it with something less spicy and cheaper")
    if any(k in lower for k in ("replace", "swap", "substitute", "cheaper", "less spicy")):
        cart_res = _call_and_trace(tool_map, "view_cart", {}, traces)
        if cart_res.get("items"):
            sub_res = _call_and_trace(
                tool_map,
                "find_substitutions",
                {"cheaper": "cheaper" in lower, "less_spicy": "less spicy" in lower},
                traces,
            )
            alts = sub_res.get("alternatives", [])
            if alts:
                best = alts[0]
                orig = sub_res["original_dish"]
                rep = _call_and_trace(
                    tool_map,
                    "replace_cart_item",
                    {"old_dish_id": orig["dish_id"], "new_dish_id": best["dish_id"]},
                    traces,
                )
                if not rep.get("error"):
                    prev_res = _call_and_trace(tool_map, "preview_order", {}, traces)
                    if not prev_res.get("error"):
                        return (
                            f"Replaced **{orig['name']}** with **{best['name']}** (₹{best['price']:.0f}, spice {best['spice_level']}/5).\n\n"
                            f"Your updated order total is ₹{prev_res['total_amount']:.2f} (Confirmation ID: `{prev_res['confirmation_id']}`). "
                            f"Would you like me to place this order?",
                            traces,
                            meta,
                        )

    # 2.8 Explainable Food DNA recommendation ("suggest something different")
    if any(k in lower for k in ("suggest something different", "recommend", "based on my taste", "food dna")):
        rec_res = _call_and_trace(
            tool_map,
            "recommend_dishes_explained",
            {"max_budget": active_budget},
            traces,
        )
        recs = rec_res.get("recommendations", [])
        if recs:
            top = recs[0]
            reasons = "; ".join(top["key_reasons"][:3])
            return (
                f"Based on your Food DNA, I recommend **{top['dish_name']}** (₹{top['price']:.0f}) from **{top['restaurant_name']}** "
                f"(Score: {top['score']}/100).\n\nWhy: {reasons}. Would you like me to add it to your cart?",
                traces,
                meta,
            )

    # 3. Ambiguous request -> ask clarifying question
    if len(lower.split()) <= 4 and any(w in lower for w in ("something good", "hungry", "khana", "food", "suggest")):
        return (
            "I'd love to help! What kind of cuisine or spice level are you in the mood for, and do you have a budget for this order?",
            traces,
            meta,
        )

    # 4. Search restaurants & menu, add best safe dish, and preview
    veg_pref = True if (user.profile and user.profile.diet in ("veg", "jain")) or "veg" in lower else None
    max_eta = 30 if "30 min" in lower else None
    rest_res = _call_and_trace(
        tool_map,
        "search_restaurants",
        {"vegetarian": veg_pref, "max_budget": active_budget, "max_eta": max_eta},
        traces,
    )
    restaurants = rest_res.get("restaurants", [])
    if not restaurants:
        return "I couldn't find any open restaurants matching your city, budget, and delivery time constraints. Would you like to relax your budget or ETA?", traces, meta

    min_spice = 3 if "spicy" in lower else None
    chosen_dish = None
    chosen_rest = None
    for rest in restaurants[:4]:
        menu_res = _call_and_trace(
            tool_map,
            "get_menu",
            {
                "restaurant_id": rest["id"],
                "max_price": active_budget,
                "min_spice": min_spice,
            },
            traces,
        )
        dishes = menu_res.get("dishes", [])
        if dishes:
            chosen_rest = rest
            chosen_dish = dishes[0]
            break

    if not chosen_dish:
        return "No safe dishes matched your dietary, allergen, spice, and budget filters. Would you like to adjust your filters?", traces, meta

    add_res = _call_and_trace(tool_map, "add_to_cart", {"dish_id": chosen_dish["id"], "quantity": 1}, traces)
    if add_res.get("error"):
        return f"I found {chosen_dish['name']} at {chosen_rest['name']}, but couldn't add it: {add_res.get('message')}", traces, meta

    prev_res = _call_and_trace(tool_map, "preview_order", {}, traces)
    if prev_res.get("error"):
        return f"Added {chosen_dish['name']} to your cart, but preview failed: {prev_res.get('message')}", traces, meta

    return (
        f"I added **{chosen_dish['name']}** (₹{chosen_dish['price']:.0f}) from **{chosen_rest['name']}** to your cart.\n\n"
        f"Your order total is ₹{prev_res['total_amount']:.2f} (Confirmation ID: `{prev_res['confirmation_id']}`). "
        f"Would you like me to place this order?",
        traces,
        meta,
    )


async def stream_agent_turn(
    db: Session,
    user: User,
    history: List[Dict[str, str]],
    user_message: str,
) -> AsyncGenerator[Dict[str, Any], None]:
    yield {"event": "message_start", "data": {"status": "started"}}
    try:
        reply_text, tool_traces, meta = _run_langgraph_turn(db, user, history, user_message)
        for trace in tool_traces:
            yield {"event": "tool_start", "data": {"tool": trace["tool"], "args": trace["args"]}}
            yield {
                "event": "tool_result",
                "data": {
                    "tool": trace["tool"],
                    "status": trace["status"],
                    "duration_ms": trace["duration_ms"],
                    "result": trace["result"],
                },
            }
        # Stream text in clean chunks
        chunk_size = 40
        for i in range(0, len(reply_text), chunk_size):
            yield {"event": "text_delta", "data": {"delta": reply_text[i : i + chunk_size]}}
        yield {
            "event": "message_complete",
            "data": {"content": reply_text, "tool_traces": tool_traces, "meta": meta},
        }
    except Exception as exc:
        yield {"event": "error", "data": {"message": str(exc)}}
