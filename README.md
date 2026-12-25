# BotStation

A multi-user platform to connect, deploy, host and monitor Telegram bots from one dashboard.

> Status: early development. Currently in Phase 1 (project foundation).

## Planned features

- Connect bots with a Telegram token, a ZIP upload, or a GitHub repository
- Start, stop, restart and monitor bots 24/7
- Live logs, health checks, CPU and memory usage
- Isolated execution with per-bot resource limits
- Multi-user accounts: every user only sees their own bots

## Tech stack

| Layer | Technology |
|---|---|
| Frontend | Next.js, React, TypeScript, Tailwind CSS |
| Backend | Python, FastAPI, SQLAlchemy, Pydantic |
| Data | PostgreSQL, Redis |
| Infrastructure | Docker, Docker Compose, Nginx, Linux VPS |

## Repository layout

```text
backend/    FastAPI application (API and worker manager)
frontend/   Next.js dashboard
infra/      Docker Compose, Nginx and deployment files
docs/       Documentation
```

## Documentation

- [Architecture](docs/architecture.md)