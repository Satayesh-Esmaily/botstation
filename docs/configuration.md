# Configuration

BotStation is configured with environment variables. In development they are read from `.env` files. In production the same variables are passed to the containers by Docker Compose.

## Files

| File | Used by | Contains |
|---|---|---|
| `infra/.env` | Docker Compose **and** the backend | PostgreSQL and Redis credentials and ports |
| `backend/.env` | Backend | Application secrets and backend-only settings |
| `frontend/.env.local` | Dashboard | Optional. Normally not needed |

Real `.env` files are ignored by Git. Each folder has a committed `.env.example` that documents the variables.

## Precedence (backend)

Later sources win:

1. defaults in `backend/app/core/config.py`
2. `infra/.env`
3. `backend/.env`
4. real environment variables

## Backend variables

| Variable | Required | Default | Description |
|---|---|---|---|
| `BOTSTATION_ENVIRONMENT` | no | `development` | `development`, `test` or `production`. Production hides the API docs |
| `BOTSTATION_SECRET_KEY` | yes | | Signs CSRF tokens. At least 32 characters |
| `BOTSTATION_ENCRYPTION_KEY` | yes | | Encrypts bot tokens and variables. URL-safe base64 of 32 bytes |
| `BOTSTATION_CORS_ORIGINS` | no | `localhost:3000` and `127.0.0.1:3000` | JSON list of browser origins allowed to call the API |
| `POSTGRES_HOST` | no | `127.0.0.1` | |
| `POSTGRES_PORT` | no | `5432` | |
| `POSTGRES_USER` | no | `botstation` | |
| `POSTGRES_PASSWORD` | yes | | Also read by Docker Compose |
| `POSTGRES_DB` | no | `botstation` | |
| `REDIS_HOST` | no | `127.0.0.1` | |
| `REDIS_PORT` | no | `6379` | |
| `REDIS_PASSWORD` | yes | | Also read by Docker Compose |
| `BOTSTATION_REGISTRATION_OPEN` | no | `false` | `true` allows anyone to register through the API |
| `BOTSTATION_SESSION_IDLE_TIMEOUT_HOURS` | no | `24` | A login session ends after this many hours without activity |
| `BOTSTATION_SESSION_LIFETIME_DAYS` | no | `14` | A login session ends after this many days, whatever the activity |

The `POSTGRES_*` and `REDIS_*` variables also work with the `BOTSTATION_` prefix.

## Frontend variables

| Variable | Required | Description |
|---|---|---|
| `NEXT_PUBLIC_API_URL` | no | API base URL as the browser sees it. Defaults to `http://127.0.0.1:8000` in development and to the same origin in production |

Every `NEXT_PUBLIC_` variable is public. Never put secrets in one.

## Generating secrets

```bash
# BOTSTATION_SECRET_KEY
python -c "import secrets; print(secrets.token_urlsafe(48))"

# BOTSTATION_ENCRYPTION_KEY
python -c "import secrets, base64; print(base64.urlsafe_b64encode(secrets.token_bytes(32)).decode())"

# database and Redis passwords (letters, digits, - and _ only)
python -c "import secrets; print(secrets.token_urlsafe(24))"
```

## Rules

- Never commit a real `.env` file.
- Back up `BOTSTATION_ENCRYPTION_KEY`. Without it, every encrypted value in the database is lost.
- Changing `BOTSTATION_SECRET_KEY` invalidates every CSRF token. Nobody is logged out: the dashboard gets a new token from `/auth/me`.
- PostgreSQL only reads `POSTGRES_PASSWORD` when its data folder is first created. Changing it later in `infra/.env` does not change the database password.
- The backend refuses to start if a secret is missing, too weak, or still set to the `change-me` placeholder.

## Troubleshooting

| Message | Fix |
|---|---|
| `BOTSTATION_SECRET_KEY: Field required` | Create `backend/.env` from `backend/.env.example` |
| `... still has the placeholder value` | Replace `change-me` in the file named in the message |
| `... must be at least 32 characters long` | Generate a new key with the command above |
| `BOTSTATION_ENCRYPTION_KEY must be a URL-safe base64 string of 32 bytes` | Generate it with the command above, with no spaces or quotes |