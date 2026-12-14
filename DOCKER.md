# Docker Setup and Execution Guide – Rock Starz Platform

This document describes the multi-container Docker setup for the Rock Starz platform, including the backend service, frontend service, PostgreSQL database, persistent volumes, service communication, health checks, and lifecycle management.

---

## 1. Multi-Container Architecture

The platform is organized into containerized services connected through an isolated Docker bridge network (`rockstarz-network`).

By default, `docker compose up -d --build` starts **`backend`** and **`frontend`** and connects to the PostgreSQL database configured via `DATABASE_URL` in root `.env` (for example, **AWS RDS PostgreSQL** in production) **without** creating a local PostgreSQL container. For local development without an external database, the optional **`db`** service (`postgres:16-alpine`) is enabled via the `local-db` Docker Compose profile (`docker compose --profile local-db up -d --build`).

```
                                  +---------------------------------------+
                                  |            Host Browser               |
                                  +---------------------------------------+
                                       |                             |
                       Port 5173       |                             | Port 8000
                       (Web UI)        v                             v (API & Swagger)
                         +--------------------------+  +--------------------------+
                         |    rockstarz-frontend    |  |    rockstarz-backend     |
                         |   (Nginx 1.27 + React)   |  |   (FastAPI / Python 3.12)|
                         +--------------------------+  +--------------------------+
                                       |                             |
                                       | Reverse Proxy               | DB Connection (postgresql+psycopg)
                                       | /api/ -> backend:8000       | DATABASE_URL (AWS RDS / external)
                                       v                             | or FALLBACK_DATABASE_URL
                                                                     v
                                  +------------------------------------------------+
                                  |   AWS RDS PostgreSQL (default in production)   |
                                  |   OR rockstarz-db (optional --profile local-db)|
                                  +------------------------------------------------+
                                                     |
                                                     v
                                    [ postgres_data Volume (local-db only) ]
```

### Services Summary

| Service | Container Name | Profile | Base Image | Internal Port | Host Port | Purpose |
| --- | --- | --- | --- | --- | --- | --- |
| **db** | `rockstarz-db` | `local-db` *(optional)* | `postgres:16-alpine` | `5432` | `5433` (configurable) | Optional local PostgreSQL container for local dev |
| **backend** | `rockstarz-backend` | *(default)* | `python:3.12-slim` | `8000` | `8000` | FastAPI REST API & background tasks |
| **frontend** | `rockstarz-frontend` | *(default)* | `node:20-alpine` (builder)<br>`nginx:alpine` (runner) | `80` | `5173` | React SPA static web server & proxy |

---

## 2. Docker Files Overview

### 2.1 Backend Dockerfile (`backend/Dockerfile`)
- **Base image:** `python:3.12-slim`
- **Security:** Runs as a non-root system user `app` (UID 1000).
- **Dependencies:** Installs curl for healthchecks and dependencies from `requirements.txt`.
- **Automated migrations:** `entrypoint.sh` waits for the active database (`DATABASE_URL` or `FALLBACK_DATABASE_URL`) to accept connections and automatically executes `alembic upgrade head` before starting the server.
- **Server command:** `uvicorn app.main:create_app --factory --host 0.0.0.0 --port 8000`.

### 2.2 Frontend Dockerfile (`frontend/Dockerfile`)
- **Multi-stage build:**
  - **Stage 1 (builder):** `node:20-alpine`, runs `npm ci` and `npm run build` with Vite environment variables.
  - **Stage 2 (runner):** `nginx:alpine`, copies compiled assets into `/usr/share/nginx/html`.
- **Nginx configuration (`frontend/nginx.conf`):**
  - Handles client-side SPA routing (`try_files $uri $uri/ /index.html`).
  - Gzip compression for JS/CSS/HTML assets.
  - Reverse proxy route `/api/` forwarding to `http://backend:8000/api/`.

### 2.3 Docker Compose (`docker-compose.yml`)
- Defines `backend` and `frontend` as default services, plus `db` under `profiles: ["local-db"]`.
- Running `docker compose up -d --build` (without `local-db`) omits the local PostgreSQL container and connects `backend` directly to `DATABASE_URL` (e.g. AWS RDS).
- Running `docker compose --profile local-db up -d --build` (or setting `COMPOSE_PROFILES=local-db` in `.env`) starts `rockstarz-db` with persistent volume `postgres_data`.
- Defines health checks (`backend` -> `frontend` dependency ordering) and `extra_hosts` (`host.docker.internal`) so containerized backends can optionally reach a host-installed local PostgreSQL instance.

---

## 3. Environment Variables Configuration

Copy `.env.example` to `.env` to customize settings:

```sh
cp .env.example .env
```

| Variable | Default Value | Description |
| --- | --- | --- |
| `COMPOSE_PROFILES` | *(unset)* | Set to `local-db` locally to start `rockstarz-db` with `docker compose up`; leave unset in EC2/RDS deployments |
| `DATABASE_URL` | `postgresql+psycopg://...@db:5432/...` | Primary PostgreSQL URL (set to AWS RDS endpoint with `?sslmode=require` in EC2/production) |
| `FALLBACK_DATABASE_URL` | *(empty)* | Optional fallback PostgreSQL URL used if primary `DATABASE_URL` is unreachable (leave empty on EC2) |
| `DB_CONNECT_TIMEOUT` | `10` | PostgreSQL connection probe timeout in seconds (`15` recommended for cross-region RDS) |
| `POSTGRES_USER` | `rockstarz_app` | PostgreSQL database username (used with `--profile local-db` or default local URL) |
| `POSTGRES_PASSWORD` | `rockstarz_password` | PostgreSQL database password (used with `--profile local-db` or default local URL) |
| `POSTGRES_DB` | `rockstarz_dev` | PostgreSQL database name (used with `--profile local-db` or default local URL) |
| `POSTGRES_PORT` | `5433` | Host port mapped to containerized PostgreSQL when `--profile local-db` is active |
| `BACKEND_PORT` | `8000` | Host port for FastAPI API |
| `JWT_SECRET` | *(32+ char secret)* | Secret key for signing session JWT tokens |
| `JWT_EXPIRY_MINUTES`| `60` | JWT token validity in minutes |
| `FRONTEND_PORT` | `5173` | Host port mapped to Nginx web frontend |
| `VITE_API_URL` | `/api/v1` | Backend API base URL baked into frontend build (proxied by Nginx to `backend:8000`) |
| `VITE_FALLBACK_API_URL` | *(empty)* | Optional fallback API base URL baked into frontend build |
| `VITE_USE_MOCK` | `false` | Set to `false` to communicate with the real FastAPI backend |

---

## 4. Health Checks and Dependency Orchestration

Docker Compose enforces healthy startup sequencing:

1. **Database (`db`, optional `--profile local-db`)**:
   - Started only when `--profile local-db` or `COMPOSE_PROFILES=local-db` is set.
   - Check: `pg_isready -U rockstarz_app -d rockstarz_dev`
   - Interval: 5s, Retries: 5, Timeout: 5s
2. **Backend (`backend`)**:
   - Waits up to 30s for the active database (`DATABASE_URL` or `FALLBACK_DATABASE_URL`) and runs `alembic upgrade head` via `entrypoint.sh` before launching Uvicorn.
   - Check: `curl -f http://localhost:8000/api/v1/health` (executes `SELECT 1` in PostgreSQL).
   - Interval: 10s, Retries: 5, Timeout: 5s
3. **Frontend (`frontend`)**:
   - Depends on `backend` being `service_healthy`.
   - Check: `wget --no-verbose --tries=1 --spider http://localhost:80/`
   - Interval: 10s, Retries: 3, Timeout: 5s

---

## 5. Execution Commands

### 5.1 Prerequisites
Ensure Docker and Docker Compose are installed and your user has permission to access the Docker daemon:

```sh
# Verify Docker version
docker --version
docker compose version

# If on Linux and receiving permission denied on docker.sock:
sudo usermod -aG docker $USER
newgrp docker
# (or temporarily: sudo chmod 666 /var/run/docker.sock)
```

### 5.2 Build Images
Build or rebuild all container images:
```sh
docker compose build
```

Or build a specific service:
```sh
docker compose build backend
docker compose build frontend
```

### 5.3 Start Containers
Start the platform against an external PostgreSQL database (such as **AWS RDS** configured via `DATABASE_URL` in `.env`, **without** creating a local Postgres container):
```sh
docker compose up -d --build
```

For **local development** with a containerized PostgreSQL instance (`rockstarz-db`), enable the `local-db` profile:
```sh
docker compose --profile local-db up -d --build
```

### 5.4 Check Service Status and Health
Inspect running containers and health status:
```sh
docker compose ps
```
With an external DB / AWS RDS (default), healthy output displays `backend` and `frontend`:
```
NAME                 IMAGE                 COMMAND                  SERVICE    STATUS
rockstarz-backend    se-sep...-backend     "./entrypoint.sh uvi…"   backend    Up (healthy)
rockstarz-frontend   se-sep...-frontend    "nginx -g 'daemon of…"   frontend   Up (healthy)
```
When `--profile local-db` is enabled locally, `rockstarz-db` (`postgres:16-alpine`) also appears as `Up (healthy)`.

### 5.5 View Logs
View logs for all services:
```sh
docker compose logs -f
```

View logs for an individual service:
```sh
docker compose logs -f backend
docker compose logs -f db
docker compose logs -f frontend
```

### 5.6 Create an Initial Administrator Account
Create an administrator interactively inside the running backend container:
```sh
docker compose exec -it backend python -m app.create_admin --name "Admin User" --email admin@rockstarz.dev
```

### 5.7 Run Database Migrations Manually
Alembic migrations are applied automatically at container startup, but can also be triggered manually:
```sh
docker compose exec backend alembic upgrade head
```

### 5.8 Run Backend Tests in Container
Run the automated pytest test suite within the backend container environment:
```sh
docker compose exec backend pytest
```

### 5.9 Stop and Shutdown Containers
Stop all services gracefully (preserving database volume data):
```sh
docker compose down
```

Stop and completely reset the database (wipes persistent volume):
```sh
docker compose down -v
```

---

## 6. Verification and Testing Checklist

| Step | Action | Expected Result |
| --- | --- | --- |
| 1. Config Validation | `docker compose config` | Validates YAML syntax and environment variables |
| 2. Startup | `docker compose up -d --build` (or `--profile local-db` locally) | Configured services (`backend`, `frontend`, plus `db` if `local-db`) start and transition to `healthy` |
| 3. Database Check *(local-db only)* | `docker compose --profile local-db exec db pg_isready -U rockstarz_app -d rockstarz_dev` | Returns `accepting connections` |
| 4. Backend Health | `curl http://localhost:8000/api/v1/health` | Returns `200 OK` with `{"status":"ok","database":"reachable"}` |
| 5. Swagger Docs | Open `http://localhost:8000/docs` in browser | FastAPI Swagger interactive documentation loads |
| 6. Frontend UI | Open `http://localhost:5173/` in browser | Rock Starz frontend loads; SPA routing functions |
| 7. Admin Creation | `docker compose exec -it backend python -m app.create_admin ...` | Administrator is inserted into PostgreSQL |
| 8. API Verification | `curl -X POST http://localhost:8000/api/v1/auth/login -H "Content-Type: application/json" -d '{"email":"admin@rockstarz.dev","password":"..."}'` | Returns `200 OK` with JWT bearer token |
| 9. Persistent Storage | `docker compose down && docker compose up -d` | Data created before shutdown persists intact |
| 10. Clean Shutdown | `docker compose down` | Containers stop and network is removed cleanly |
