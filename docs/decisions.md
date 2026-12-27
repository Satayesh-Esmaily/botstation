# Technical decisions

Short records of decisions that shape the project. Newest at the bottom.

## 1. Modular monolith, with the bot execution kept out of the API

One backend codebase runs as two processes: the API and the worker manager. The API never runs
bot code. It checks ownership, stores state in PostgreSQL and queues commands in Redis.

## 2. A Runner abstraction with two implementations

- `ProcessRunner` runs trusted code (the owner's own bots) as a local process. Development only.
- `DockerRunner` runs untrusted code in isolated containers with CPU and memory limits.

Until `DockerRunner` exists, untrusted code is not executed and registration stays closed.
Docker alone is not a complete sandbox; stronger isolation comes before any public launch.

## 3. SQLAlchemy 2 in async mode

The worker manager and the WebSocket log streaming are asynchronous by nature. Using one style
across the codebase avoids bridging between sync and async code later.
Rules: `expire_on_commit=False`, explicit eager loading instead of lazy loading, routes commit
explicitly.

## 4. asyncpg as the PostgreSQL driver

psycopg 3 in async mode needs the Windows `SelectorEventLoop`, but asyncio subprocesses on
Windows need the `ProactorEventLoop`. The worker manager starts processes, so the two conflict on
a Windows development machine. asyncpg has no such restriction. On Linux both would work.

## 5. Alembic migrations, reviewed by hand

Migrations are generated with `--autogenerate` and always read before they are applied.
Constraint names follow a fixed naming convention so migrations stay predictable.

## 6. Database tests run on a real PostgreSQL

Tests use a separate `botstation_test` database on the same server as development, never the
development database. SQLite behaves differently (UUIDs, enums, constraints, case sensitivity)
and would give false confidence. When PostgreSQL is not running, database tests are skipped.