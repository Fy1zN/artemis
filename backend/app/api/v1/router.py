from fastapi import APIRouter
from app.api.v1.routes import health, auth, missions, telemetry, recovery, chat, logs

api_router = APIRouter()
api_router.include_router(health.router,    prefix="/health",    tags=["health"])
api_router.include_router(auth.router,      prefix="/auth",      tags=["auth"])
api_router.include_router(missions.router,  prefix="/missions",  tags=["missions"])
api_router.include_router(telemetry.router, prefix="/telemetry", tags=["telemetry"])
api_router.include_router(recovery.router,  prefix="/recovery",  tags=["recovery"])
api_router.include_router(chat.router,      prefix="/chat",      tags=["chat"])
api_router.include_router(logs.router,      prefix="/logs",      tags=["logs"])