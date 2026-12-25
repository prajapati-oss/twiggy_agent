import json
from datetime import datetime
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sse_starlette.sse import EventSourceResponse

from app.agent.graph import _run_langgraph_turn, stream_agent_turn
from app.agent.tools import get_user_preference_memory
from app.api.deps import get_current_user
from app.database.session import SessionLocal, get_db
from app.models.conversation import Conversation, ConversationMessage
from app.models.order import Order
from app.models.user import User
from app.services.order_service import place_order

router = APIRouter(prefix="/api/chat", tags=["Genie AI Chat"])


class ConversationOut(BaseModel):
    id: str
    title: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class MessageOut(BaseModel):
    id: str
    role: str
    content: str
    tool_calls: Optional[Any] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class ConversationDetailOut(ConversationOut):
    messages: List[MessageOut] = Field(default_factory=list)


class CreateConversationRequest(BaseModel):
    title: str = Field(default="New Chat", max_length=200)


class SendMessageRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000)


class ConfirmOrderChatRequest(BaseModel):
    confirmation_id: str = Field(..., min_length=1, max_length=64)
    high_value_confirmed: bool = False


def _get_user_conversation(db: Session, user_id: str, conversation_id: str) -> Conversation:
    conv = db.get(Conversation, conversation_id)
    if not conv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
    if conv.user_id != user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to access this conversation.")
    return conv


@router.get("/suggestions")
def get_chat_suggestions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    hour = datetime.now().hour
    if 5 <= hour < 11:
        meal_period = "Breakfast"
        time_prompt = "Suggest light, fresh breakfast options under ₹250."
    elif 11 <= hour < 16:
        meal_period = "Lunch"
        time_prompt = "Find a fulfilling lunch meal under ₹350 arriving within 30 minutes."
    elif 16 <= hour < 19:
        meal_period = "Evening Snacks"
        time_prompt = "Show me tasty evening snacks or chaat under ₹200."
    else:
        meal_period = "Dinner"
        time_prompt = "Recommend a delicious dinner under ₹400 arriving fast."

    prefs = get_user_preference_memory(db, current_user.id)
    last_order = (
        db.query(Order)
        .filter(Order.user_id == current_user.id, Order.order_status != "CANCELLED")
        .order_by(Order.created_at.desc())
        .first()
    )
    last_order_summary = None
    if last_order and last_order.items:
        first_item = last_order.items[0]
        last_order_summary = {
            "order_id": last_order.id,
            "restaurant_name": last_order.restaurant.name if last_order.restaurant else last_order.restaurant_id,
            "dish_id": first_item.dish_id,
            "dish_name": first_item.dish_name_snapshot,
            "total_amount": last_order.total_amount,
        }

    return {
        "meal_period": meal_period,
        "time_prompt": time_prompt,
        "favorite_restaurants": prefs["favorite_restaurants"],
        "favorite_dishes": prefs["favorite_dishes"],
        "last_order": last_order_summary,
    }


@router.get("/conversations", response_model=List[ConversationOut])
def list_conversations(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[ConversationOut]:
    rows = (
        db.query(Conversation)
        .filter(Conversation.user_id == current_user.id)
        .order_by(Conversation.updated_at.desc())
        .all()
    )
    return [ConversationOut.model_validate(r) for r in rows]


@router.post("/conversations", response_model=ConversationOut, status_code=status.HTTP_201_CREATED)
def create_conversation(
    payload: CreateConversationRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ConversationOut:
    conv = Conversation(user_id=current_user.id, title=payload.title)
    db.add(conv)
    db.commit()
    db.refresh(conv)
    return ConversationOut.model_validate(conv)


@router.get("/conversations/{conversation_id}", response_model=ConversationDetailOut)
def get_conversation(
    conversation_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ConversationDetailOut:
    conv = _get_user_conversation(db, current_user.id, conversation_id)
    return ConversationDetailOut.model_validate(conv)


@router.post("/conversations/{conversation_id}/messages")
def send_message(
    conversation_id: str,
    payload: SendMessageRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    conv = _get_user_conversation(db, current_user.id, conversation_id)
    history = [{"role": m.role, "content": m.content} for m in conv.messages]

    user_msg = ConversationMessage(
        conversation_id=conv.id,
        role="user",
        content=payload.message,
    )
    db.add(user_msg)
    if conv.title == "New Chat":
        conv.title = payload.message[:60]
    db.commit()

    reply_text, tool_traces, meta = _run_langgraph_turn(db, current_user, history, payload.message)
    assistant_msg = ConversationMessage(
        conversation_id=conv.id,
        role="assistant",
        content=reply_text,
        tool_calls=tool_traces,
    )
    db.add(assistant_msg)
    db.commit()
    db.refresh(assistant_msg)

    return {
        "conversation_id": conv.id,
        "message": MessageOut.model_validate(assistant_msg).model_dump(mode="json"),
        "tool_traces": tool_traces,
        "meta": meta,
    }


@router.post("/conversations/{conversation_id}/stream")
async def stream_message(
    conversation_id: str,
    payload: SendMessageRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> EventSourceResponse:
    conv = _get_user_conversation(db, current_user.id, conversation_id)
    history = [{"role": m.role, "content": m.content} for m in conv.messages]

    user_msg = ConversationMessage(
        conversation_id=conv.id,
        role="user",
        content=payload.message,
    )
    db.add(user_msg)
    if conv.title == "New Chat":
        conv.title = payload.message[:60]
    db.commit()

    user_id = current_user.id
    conv_id = conv.id
    user_text = payload.message

    async def event_generator():
        with SessionLocal() as stream_db:
            user_obj = stream_db.get(User, user_id)
            async for ev in stream_agent_turn(stream_db, user_obj, history, user_text):
                if ev["event"] == "message_complete":
                    data = ev["data"]
                    assistant_msg = ConversationMessage(
                        conversation_id=conv_id,
                        role="assistant",
                        content=data["content"],
                        tool_calls=data["tool_traces"],
                    )
                    stream_db.add(assistant_msg)
                    stream_db.commit()
                yield {
                    "event": ev["event"],
                    "data": json.dumps(ev["data"], default=str),
                }

    return EventSourceResponse(event_generator())


@router.post("/conversations/{conversation_id}/confirm")
def confirm_order_in_chat(
    conversation_id: str,
    payload: ConfirmOrderChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    conv = _get_user_conversation(db, current_user.id, conversation_id)
    order = place_order(
        db=db,
        user=current_user,
        confirmation_id=payload.confirmation_id,
        high_value_confirmed=payload.high_value_confirmed,
    )
    reply = (
        f"Order `{order.id}` placed at **{order.restaurant_name or order.restaurant_id}**! "
        f"Total: ₹{order.total_amount:.2f}. Status: **{order.order_status}**. "
        f"Estimated delivery: {order.estimated_delivery_minutes} mins."
    )
    assistant_msg = ConversationMessage(
        conversation_id=conv.id,
        role="assistant",
        content=reply,
        tool_calls=[{"tool": "place_order", "status": "ok", "result": order.model_dump(mode="json")}],
    )
    db.add(assistant_msg)
    db.commit()
    return {"order": order.model_dump(mode="json"), "message": reply}
