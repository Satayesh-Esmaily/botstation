"""Database models.

Every model module must be imported here. Alembic only sees tables that are registered on
`Base.metadata`, and a model is registered when its module is imported.
"""
from app.db.models.bot import Bot, BotStatus  # noqa: F401
from app.db.models.user import User, UserRole  # noqa: F401
from app.db.models.user_session import UserSession  # noqa: F401