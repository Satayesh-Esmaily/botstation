import enum
import uuid
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, Enum, ForeignKey, String, UniqueConstraint, Uuid, text
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates

from app.db.base import Base
from app.db.mixins import TimestampMixin

if TYPE_CHECKING:
    from app.db.models.user import User


class BotStatus(enum.StrEnum):
    """Where a bot is in its life. Only the worker manager changes this (phase 5).

    The status describes what is really happening: "running" is set after a health check
    confirms it, not when the start command is sent.
    """

    STOPPED = "stopped"
    QUEUED = "queued"
    STARTING = "starting"
    RUNNING = "running"
    STOPPING = "stopping"
    FAILED = "failed"


class Bot(TimestampMixin, Base):
    __tablename__ = "bots"
    __table_args__ = (
        # A user cannot have two bots with the same name. This also indexes bots by owner,
        # so "all bots of this user" needs no separate index.
        UniqueConstraint("owner_id", "name"),
        CheckConstraint("length(btrim(name)) > 0", name="name_not_empty"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid, primary_key=True, server_default=text("gen_random_uuid()")
    )
    # Every bot belongs to exactly one user. If the user row is deleted, the database deletes
    # the user's bots too. (Running bot processes must be stopped first: see docs/decisions.md.)
    owner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(100))
    status: Mapped[BotStatus] = mapped_column(
        Enum(
            BotStatus,
            native_enum=False,
            length=20,
            create_constraint=True,
            name="status_valid",
            values_callable=lambda statuses: [status.value for status in statuses],
        ),
        default=BotStatus.STOPPED,
        server_default=BotStatus.STOPPED.value,
    )

    # lazy="raise": reading bot.owner without loading it first is an error, not a hidden query.
    owner: Mapped["User"] = relationship(back_populates="bots", lazy="raise")

    @validates("name")
    def _clean_name(self, _key: str, value: str) -> str:
        return value.strip()

    def __repr__(self) -> str:
        return f"Bot(id={self.id!r}, name={self.name!r}, status={self.status!r})"