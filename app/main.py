import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from app.config.settings import settings
from app.db.session import init_db
from app.telegram.webhook import router as telegram_router

logging.basicConfig(
    level=settings.LOG_LEVEL,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("supermarket_ops")

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Initializing Supermarket Ops Agent database...")
    init_db()
    logger.info("Database initialized successfully.")
    yield
    logger.info("Shutting down Supermarket Ops Agent...")

app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    lifespan=lifespan
)

app.include_router(telegram_router)

@app.get("/")
def root():
    return {
        "app": settings.APP_NAME,
        "status": "online",
        "interface": "Telegram Chat Bot",
        "shop": settings.SHOP_NAME
    }

@app.get("/health")
def health_check():
    return {"status": "healthy"}
