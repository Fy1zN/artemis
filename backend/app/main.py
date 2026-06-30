from dotenv import load_dotenv
load_dotenv()

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from loguru import logger

from app.api.v1.router import api_router
from app.core.config import settings
from app.ml.inference import recovery_engine
import app.db

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info(f"Starting Artemis API — environment: {settings.ENVIRONMENT}")
    logger.info(f"Database: {settings.DATABASE_URL}")

    try:
        recovery_engine.load()
        logger.info("Telemetry recovery model loaded")
    except FileNotFoundError as e:
        logger.warning(f"Recovery model not loaded: {e}")

    yield
    logger.info("Artemis API shut down cleanly.")


app = FastAPI(
    title="Artemis",
    description="Deep-Space Telemetry Recovery Platform",
    version="0.1.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix="/api/v1")


@app.get("/health", tags=["health"])
async def health_check():
    return {"status": "ok", "service": "artemis-api", "version": "0.1.0"}