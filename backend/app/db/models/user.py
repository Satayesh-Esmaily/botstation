import enum
import uuid
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, Enum, String, Uuid, text
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates

from app.db.base import Base
from app.db.mixins import TimestampMixin

if TYPE_CHECKING:
    from app.db.models.bot import Bot


class UserRole(enum.StrEnum):
    USER = "user"
    ADMIN = "admin"


def normalize_email(email: str) -> str:
    """Emails are stored trimmed and lowercase, so "Ann@Example.com" and "ann@example.com" are one account."""
    return email.strip().lower()


class User(TimestampMixin, Base):
    __tablename__ = "users"
    __table_args__ = (
        # Safety net: even raw SQL cannot store a mixed-case email.
        CheckConstraint("email = lower(email)", name="email_lowercase"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid, primary_key=True, server_default=text("gen_random_uuid()")
    )
    email: Mapped[str] = mapped_column(String(320), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    # Plain text plus a CHECK constraint, not a PostgreSQL ENUM type: adding a role later is a
    # simple migration instead of an ALTER TYPE.
    role: Mapped[UserRole] = mapped_column(
        Enum(
            UserRole,
            native_enum=False,
            length=20,
            create_constraint=True,
            name="role_valid",
            values_callable=lambda roles: [role.value for role in roles],
        ),
        default=UserRole.USER,
        server_default=UserRole.USER.value,
    )
    is_active: Mapped[bool] = mapped_column(default=True, server_default=text("true"))

    # lazy="raise": user.bots must be loaded explicitly, for example with selectinload(User.bots).
    # passive_deletes: deleting a user does not load its bots first. The database cascade removes them.
    bots: Mapped[list["Bot"]] = relationship(
        back_populates="owner", cascade="all, delete-orphan", passive_deletes=True, lazy="raise"
    )

    @validates("email")
    def _normalize_email(self, _key: str, value: str) -> str:
        return normalize_email(value)

    def __repr__(self) -> str:
        # Never include password_hash: a repr ends up in logs and error messages.
        return f"User(id={self.id!r}, email={self.email!r}, role={self.role!r})"