from fastapi import APIRouter, HTTPException, status

from app.api.deps import SessionDep, SettingsDep
from app.schemas.user import RegisterRequest, UserPublic
from app.services.users import EmailAlreadyRegistered, create_user

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/register",
    response_model=UserPublic,
    status_code=status.HTTP_201_CREATED,
    responses={
        403: {"description": "Registration is closed"},
        409: {"description": "An account with this email already exists"},
    },
    summary="Create an account",
)
async def register(payload: RegisterRequest, session: SessionDep, settings: SettingsDep):
    if not settings.registration_open:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Registration is closed.")

    try:
        user = await create_user(
            session, email=payload.email, password=payload.password.get_secret_value()
        )
    except EmailAlreadyRegistered:
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists.")
    return user