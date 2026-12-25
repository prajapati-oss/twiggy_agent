import asyncio
import logging
import uuid
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import auth, cart, chat, concierge, evaluation, food_dna, missions, orders, profiles, restaurants
from app.config.settings import get_settings
from app.database.base import Base
from app.database.session import SessionLocal, engine
from app.mcp.server import create_mcp_asgi_app, mcp_server
from app.services.delivery_service import advance_all_due_orders

logger = logging.getLogger("twiggy")


async def _delivery_simulator_loop() -> None:
    while True:
        try:
            with SessionLocal() as db:
                advance_all_due_orders(db)
        except Exception as exc:
            logger.warning("Delivery simulator tick error: %s", exc)
        await asyncio.sleep(5)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    logging.basicConfig(level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO))
    Base.metadata.create_all(bind=engine)
    sim_task = asyncio.create_task(_delivery_simulator_loop())
    try:
        async with mcp_server.session_manager.run():
            yield
    finally:
        sim_task.cancel()
        try:
            await sim_task
        except asyncio.CancelledError:
            pass


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="Twiggy Genie Commerce & AI Agent API",
        version="1.0.0",
        description="Production-ready AI food ordering ecosystem with Commerce REST API, Remote MCP Server, and LangGraph Genie Agent.",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def correlation_id_middleware(request: Request, call_next):
        request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        request.state.request_id = request_id
        try:
            response = await call_next(request)
            response.headers["X-Request-ID"] = request_id
            return response
        except Exception as exc:
            logger.exception("Unhandled exception [request_id=%s]: %s", request_id, exc)
            return JSONResponse(
                status_code=500,
                content={"detail": "Internal server error.", "request_id": request_id},
                headers={"X-Request-ID": request_id},
            )

    @app.get("/health", tags=["Health"])
    def health_check():
        return {"status": "ok", "service": "twiggy-genie"}

    app.include_router(auth.router)
    app.include_router(profiles.router)
    app.include_router(evaluation.router)
    app.include_router(restaurants.router)
    app.include_router(cart.router)
    app.include_router(orders.router)
    app.include_router(chat.router)
    app.include_router(food_dna.router)
    app.include_router(concierge.router)
    app.include_router(missions.router)

    app.mount("/mcp", create_mcp_asgi_app())

    return app


app = create_app()
