import asyncio
from logging.config import fileConfig
from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config
from alembic import context

# Import Base AND all models explicitly here
from app.db.base import Base
from app.models.user import User
from app.models.mission import Mission
from app.models.packet import TelemetryPacket
from app.models.recovery import RecoveryEvent
from app.models.embedding import Embedding
from app.models.chat import ChatMessage
from app.core.config import settings