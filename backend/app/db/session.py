"""Database engine and session factory.

The engine is created once per application, when it starts (see app/main.py), and stored on
`app.state`. Nothing here connects to the database until the first query is made.
"""
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine

# asyncpg waits 60 seconds by default when the database is unreachable. A dashboard
# that hangs for a minute is worse than one that fails fast.
CONNECT_TIMEOUT_SECONDS = 5


def create_engine(database_url: str, *, echo: bool = False) -> AsyncEngine:
    return create_async_engine(
        database_url,
        echo=echo,
        pool_pre_ping=True,  # drop dead connections (database restarted) instead of failing a request
        connect_args={"timeout": CONNECT_TIMEOUT_SECONDS},
    )


def create_session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    # expire_on_commit=False keeps objects readable after commit(). With async sessions the
    # default would trigger a hidden query on attribute access, which is not allowed in async code.
    return async_sessionmaker(engine, expire_on_commit=False)