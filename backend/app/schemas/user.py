import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, SecretStr, ValidationInfo, field_validator

from app.core.password_policy import check_password_policy
from app.db.models.user import UserRole


class RegisterRequest(BaseModel):
    # extra="forbid": a request that sends "role": "admin" is refused instead of silently ignored.
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: SecretStr  # SecretStr keeps the password out of reprs and log messages

    @field_validator("password")
    @classmethod
    def _password_follows_the_policy(cls, value: SecretStr, info: ValidationInfo) -> SecretStr:
        # info.data holds the fields validated so far; email is missing if it was invalid.
        check_password_policy(value.get_secret_value(), email=info.data.get("email"))
        return value


class UserPublic(BaseModel):
    """What the API says about a user. There is no password or hash field, so none can leak."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    role: UserRole
    is_active: bool
    created_at: datetime