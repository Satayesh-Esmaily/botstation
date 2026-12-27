"""Dependencies shared by the API routes."""
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    """One database session per request.

    Routes call `await session.commit()` themselves when they change data. If a route fails
    before committing, leaving this block rolls the transaction back.
    """
    async with request.app.state.session_factory() as session:
        yield session


SessionDep = Annotated[AsyncSession, Depends(get_session)]