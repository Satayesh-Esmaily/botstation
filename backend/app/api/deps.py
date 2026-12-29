"""Dependencies shared by the API routes."""
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    """One database session per request.

    Routes call `await session.commit()` themselves when they change data. If a route fails
    before committing, leaving this block rolls the transaction back.
    """
    async with request.app.state.session_factory() as session:
        yield session


SessionDep = Annotated[AsyncSession, Depends(get_session)]
SettingsDep = Annotated[Settings, Depends(get_settings)]