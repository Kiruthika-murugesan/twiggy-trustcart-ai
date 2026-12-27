import asyncio
import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.api.routes import auth, system, restaurants, cart, orders, genie, push
from backend.app.mcp.server import mcp_http_app, mcp_server
from backend.app.core.config import settings
from backend.app.db.mongodb import ensure_indexes, ping_database
from backend.app.services.simulator import run_order_simulator
from backend.app.services.notifications import configured as sms_configured, run_sms_worker

from backend.app.services.web_push import configured as push_configured, run_push_worker

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("twiggy")


@asynccontextmanager
async def lifespan(app: FastAPI):
    stop_simulator = asyncio.Event()
    simulator_task = None
    sms_task = None
    push_task = None
    if settings.jwt_secret_key == "development-only-change-me":
        logger.warning("JWT_SECRET_KEY is using the development default; set a private secret in .env.")

    # The MCP app is mounted inside this FastAPI app, so the host lifespan must
    # explicitly run the MCP session manager (the mounted app's lifespan is not run).
    async with mcp_server.session_manager.run():
        try:
            if ping_database():
                ensure_indexes()
                if os.getenv("AUTO_SEED_DATASET", "").lower() == "true":
                    from backend.app.db.mongodb import db
                    if (db.restaurants.count_documents({}) != 120 or
                        db.dishes.count_documents({}) != 3000 or db.intents.count_documents({}) != 40):
                        from backend.app.seed_data import seed
                        await asyncio.to_thread(seed)
                logger.info("MongoDB connected; indexes ensured.")
                simulator_task = asyncio.create_task(run_order_simulator(stop_simulator))
                logger.info("Order status simulator started.")
                if sms_configured():
                    sms_task = asyncio.create_task(run_sms_worker(stop_simulator))
                    logger.info("Optional SMS worker started.")
                if push_configured():
                    push_task = asyncio.create_task(run_push_worker(stop_simulator))
                    logger.info("Web Push worker started.")
                elif settings.web_push_enabled:
                    logger.warning("Web Push is enabled but its configuration or dependency is invalid.")
                logger.info("Twiggy MCP Streamable HTTP endpoint ready at /mcp.")
            else:
                logger.warning("MongoDB is not available. Start MongoDB before using database endpoints.")
            yield
        finally:
            stop_simulator.set()
            if simulator_task is not None:
                await simulator_task
            if sms_task is not None:
                await sms_task
            if push_task is not None:
                await push_task


app = FastAPI(
    title="Twiggy TrustCart AI API",
    version="1.0.0",
    description="Twiggy Genie commerce API: authentication, restaurant search, safe menus, carts and order lifecycle.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=[
        "Authorization", "Content-Type", "Accept", "Last-Event-ID",
        "Mcp-Method", "Mcp-Name", "Mcp-Protocol-Version", "Mcp-Session-Id",
    ],
    expose_headers=["Mcp-Session-Id", "Mcp-Protocol-Version", "WWW-Authenticate"],
)

app.include_router(system.router, prefix="/api")
app.include_router(auth.router, prefix="/api")
app.include_router(restaurants.router, prefix="/api")
app.include_router(cart.router, prefix="/api")
app.include_router(orders.router, prefix="/api")
app.include_router(genie.router, prefix="/api")
app.include_router(push.router, prefix="/api")


@app.get("/")
def root():
    return {
        "name": "Twiggy TrustCart AI",
        "phase": "Final - Genie streaming, safety and MCP",
        "mcp_endpoint": "/mcp",
        "docs": "/docs",
        "health": "/api/health",
    }


# Mount last so FastAPI REST routes and docs remain reachable. The official
# MCP Streamable HTTP app exposes its protocol endpoint at /mcp.
app.mount("/", mcp_http_app)
