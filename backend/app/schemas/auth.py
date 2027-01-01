from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator

from app.core.password_policy import MAX_LENGTH
from app.schemas.user import UserPublic


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # Plain str, not EmailStr: login only looks the address up, it does not judge it.
    email: str = Field(max_length=320)
    password: SecretStr

    @field_validator("password")
    @classmethod
    def _not_absurdly_long(cls, value: SecretStr) -> SecretStr:
        # No real password is longer, and hashing a huge string would only waste CPU.
        if len(value.get_secret_value()) > MAX_LENGTH:
            raise ValueError("Password is too long.")
        return value


class SessionResponse(BaseModel):
    """Answer of login and /auth/me. The dashboard keeps csrf_token in memory and sends it back
    in the X-CSRF-Token header on every request that changes something."""

    user: UserPublic
    csrf_token: str