# Database

PostgreSQL is accessed through SQLAlchemy 2 (async) with the asyncpg driver.
The schema is managed with Alembic migrations in `backend/migrations/`.

## Migration commands

Run them from `backend/` with the virtual environment active.

| Command | What it does |
|---|---|
| `alembic upgrade head` | Applies every migration that has not been applied yet |
| `alembic downgrade -1` | Reverts the last migration |
| `alembic current` | Shows the migration the database is at |
| `alembic history` | Lists all migrations |
| `alembic revision --autogenerate -m "message"` | Creates a migration from the changes made to the models |
| `alembic revision -m "message"` | Creates an empty migration (for hand-written changes) |
| `alembic upgrade head --sql` | Prints the SQL without running it |
| `alembic check` | Fails if the models and the migrations disagree |

## Changing the schema

1. Edit or add a model in `backend/app/db/models/`. New model modules must be imported in
   `backend/app/db/models/__init__.py`.
2. Run `alembic revision --autogenerate -m "describe the change"`.
3. **Open the generated file and read it.** Autogenerate cannot detect renamed columns (it sees a
   drop plus an add, which loses data) and some changes need manual steps.
4. Run `alembic upgrade head` and test the change. Also test `alembic downgrade -1`.
5. Commit the model change and the migration file together.

## Rules

- Never edit a migration that has been committed and pushed. Create a new migration instead.
- Always keep a working `downgrade()`.
- There must be exactly one head (`alembic heads`). The test suite checks it.
- Constraints and indexes get their names from the naming convention in `app/db/base.py`.
- After pulling new code, run `alembic upgrade head`.
- Migrations run as a separate step when deploying, not when the API starts.

## Databases

| Database | Used by |
|---|---|
| `botstation` | Development. `alembic` commands act on it |
| `botstation_test` | The test suite. Created automatically. Tests never touch `botstation` |

The tests apply and revert the migrations on `botstation_test` themselves.