# Ensure all models are registered with SQLAlchemy's mapper registry
# before any query touches the database. Import order matters less
# here than simply ensuring every model module has been loaded once.

from app.db.base import Base  # noqa: F401
from app.models.user import User              # noqa: F401
from app.models.mission import Mission         # noqa: F401
from app.models.packet import TelemetryPacket  # noqa: F401
from app.models.recovery import RecoveryEvent  # noqa: F401
from app.models.embedding import Embedding     # noqa: F401
from app.models.chat import ChatMessage        # noqa: F401