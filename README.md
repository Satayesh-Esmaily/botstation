<div align="center">

# BotStation

<p>A multi-user platform to connect, deploy, host and monitor Telegram bots from one dashboard.</p>

<p><strong>Status:</strong> early development. Phase 1 (project foundation) is complete.</p>

</div>

---

## Planned features

- Connect bots with a Telegram token, a ZIP upload, or a GitHub repository
- Start, stop, restart and monitor bots 24/7
- Live logs, health checks, CPU and memory usage
- Isolated execution with per-bot resource limits
- Multi-user accounts: every user only sees their own bots

## Tech stack

| **Layer** | **Technology** |
| :--- | :--- |
| Frontend | Next.js, React, TypeScript, Tailwind CSS |
| Backend | Python, FastAPI, SQLAlchemy, Pydantic |
| Data | PostgreSQL, Redis |
| Infrastructure | Docker, Docker Compose, Nginx, Linux VPS |

---

## Repository layout

```text
backend/   ── FastAPI application (API and worker manager)
frontend/  ── Next.js dashboard
infra/     ── Docker Compose, Nginx and deployment files
docs/      ── Documentation
```

## Getting started (development)

Requirements: Git, Python 3.13, Node.js 20.9 or newer, Docker Desktop.

### 1. Configuration (once)

```bash
copy infra\.env.example infra\.env
copy backend\.env.example backend\.env
```

Fill in the passwords and secrets. See [docs/configuration.md](docs/configuration.md).

### 2. PostgreSQL and Redis

```bash
cd infra
docker compose up -d
docker compose ps
```

### 3. Backend

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt
pytest
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

### 4. Dashboard

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:3000. The status card should show "API online".

---

## Documentation

- [Architecture](docs/architecture.md)
- [Configuration](docs/configuration.md)
