from fastapi import APIRouter, Depends, HTTPException, Request, Response, status

from app.api.cookies import clear_session_cookie, set_session_cookie
from app.api.deps import (
    CurrentAuthDep,
    SessionDep,
    SettingsDep,
    check_csrf,
    require_trusted_origin,
)
from app.core.csrf import csrf_token_for
from app.schemas.auth import LoginRequest, SessionResponse
from app.schemas.user import RegisterRequest, UserPublic
from app.services.auth import authenticate_user
from app.services.sessions import (
    SESSION_COOKIE_NAME,
    authenticate,
    create_session,
    revoke_session,
    revoke_session_by_token,
)
from app.services.users import EmailAlreadyRegistered, create_user

router = APIRouter(prefix="/auth", tags=["auth"])

# One message for every kind of failure, so the answer never tells which part was wrong.
INVALID_CREDENTIALS = "Invalid email or password."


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


@router.post(
    "/login",
    response_model=SessionResponse,
    dependencies=[Depends(require_trusted_origin)],
    responses={
        401: {"description": "Wrong email or password, or the account is disabled"},
        403: {"description": "The request comes from an untrusted origin"},
    },
    summary="Log in",
)
async def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: SessionDep,
    settings: SettingsDep,
):
    user = await authenticate_user(db, payload.email, payload.password.get_secret_value())
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, INVALID_CREDENTIALS)

    # A new login replaces whatever session this browser had before.
    previous_token = request.cookies.get(SESSION_COOKIE_NAME)
    if previous_token:
        await revoke_session_by_token(db, previous_token)

    token, session_row = await create_session(db, user, settings)
    set_session_cookie(response, token, settings)
    return SessionResponse(
        user=UserPublic.model_validate(user),
        csrf_token=csrf_token_for(session_row.id, settings.secret_key.get_secret_value()),
    )


@router.get(
    "/me",
    response_model=SessionResponse,
    responses={401: {"description": "Not logged in"}},
    summary="The logged-in user, and the CSRF token of this session",
)
async def me(auth: CurrentAuthDep, settings: SettingsDep):
    return SessionResponse(
        user=UserPublic.model_validate(auth.user),
        csrf_token=csrf_token_for(auth.session.id, settings.secret_key.get_secret_value()),
    )


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={403: {"description": "Invalid or missing CSRF token"}},
    summary="Log out",
)
async def logout(request: Request, db: SessionDep, settings: SettingsDep):
    """Ends the session. Without a valid session there is nothing to end, and the answer is
    still 204 (the browser just gets its cookie cleared)."""
    response = Response(status_code=status.HTTP_204_NO_CONTENT)

    token = request.cookies.get(SESSION_COOKIE_NAME)
    auth = await authenticate(db, token, settings) if token else None
    if auth is not None:
        check_csrf(request, auth.session.id, settings)  # so a stranger cannot log someone out
        await revoke_session(db, auth.session.id)

    clear_session_cookie(response, settings)
    return response