# BotStation architecture

BotStation is a modular monolith: one backend codebase that runs as two processes (the API and the worker manager), plus a separate frontend.

## Components

| Component | Responsibility |
|---|---|
| Nginx | HTTPS entry point. Routes `/` to the dashboard and `/api` and `/ws` to the API |
| Frontend (Next.js) | Dashboard UI |
| API (FastAPI) | Authentication, ownership checks, bot configuration. Enqueues commands. Never runs bot code |
| PostgreSQL | Users, bots, deployments, encrypted secrets, bot state |
| Redis | Command queue, locks, live events (pub/sub) |
| Worker manager | Executes commands, controls the bot lifecycle, runs health checks, restarts crashed bots, collects logs |
| Runners | Run bot code. `ProcessRunner` (trusted code, development) and `DockerRunner` (untrusted code, isolated) |
| Telegram Bot API | External service used to validate and manage bots |

## How the components communicate

1. The browser talks only to Nginx.
2. The API validates the request, checks that the user owns the bot, stores state in PostgreSQL and pushes a command to Redis.
3. The worker manager reads the command, starts, stops or restarts the bot through a runner, and writes the real state back to PostgreSQL.
4. Logs and status changes are published through Redis pub/sub and streamed to the browser over WebSocket.
5. A Redis lock guarantees that only one instance of a bot runs at a time.

## Bot lifecycle

States: `stopped`, `queued`, `starting`, `running`, `stopping`, `failed`.

A bot is `running` only after a health check confirms it, not when the start command is sent.

## Key decisions

- Token-only bots (method 1) are validated and managed through the Telegram Bot API. Running code comes from ZIP or GitHub projects.
- Telegram allows one update consumer per token, so a bot must never run in two places at once.
- Untrusted code never runs in `ProcessRunner`. Until `DockerRunner` exists, only trusted code runs and registration stays closed.
- Docker alone is not a complete sandbox. Stronger isolation will be added before the platform is opened to the public.

## Security principles

- Bot tokens and environment variables are encrypted before storage and never sent to the frontend.
- Every sensitive operation is authorized on the backend.
- No secrets in Git. Configuration comes from environment variables.