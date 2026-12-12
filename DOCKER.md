# Docker Setup and Execution Guide – Rock Starz Platform

This document describes the multi-container Docker setup for the Rock Starz platform, including the backend service, frontend service, PostgreSQL database, persistent volumes, service communication, health checks, and lifecycle management.

---

## 1. Multi-Container Architecture

The platform is organized into three containerized services connected through an isolated Docker bridge network (`rockstarz-network`):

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
                                       | Reverse Proxy               | DB Connection
                                       | /api/ -> backend:8000       | postgresql+psycopg
                                       v                             v
                                  +---------------------------------------+
                                  |              rockstarz-db             |
                                  |         (PostgreSQL 16 Alpine)        |
                                  +---------------------------------------+
                                                     |
                                                     v
                                          [ postgres_data Volume ]
```

### Services Summary

| Service | Container Name | Base Image | Internal Port | Host Port | Purpose |
| --- | --- | --- | --- | --- | --- |
| **db** | `rockstarz-db` | `postgres:16-alpine` | `5432` | `5433` (configurable) | Relational database storage |
| **backend** | `rockstarz-backend` | `python:3.12-slim` | `8000` | `8000` | FastAPI REST API & background tasks |
| **frontend** | `rockstarz-frontend` | `node:20-alpine` (builder)<br>`nginx:alpine` (runner) | `80` | `5173` | React SPA static web server & proxy |

---

## 2. Docker Files Overview

### 2.1 Backend Dockerfile (`backend/Dockerfile`)
- **Base image:** `python:3.12-slim`
- **Security:** Runs as a non-root system user `app` (UID 1000).
- **Dependencies:** Installs curl for healthchecks and dependencies from `requirements.txt`.
- **Automated migrations:** `entrypoint.sh` automatically executes `alembic upgrade head` when starting the server.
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
- Defines `db`, `backend`, and `frontend` services.
- Manages persistent volume `postgres_data` for PostgreSQL data retention.
- Defines health checks and strict dependency ordering (`depends_on: condition: service_healthy`).
- Configures environment variables with fallbacks.

---

## 3. Environment Variables Configuration

Copy `.env.example` to `.env` to customize settings:

```sh
cp .env.example .env
```

| Variable | Default Value | Description |
| --- | --- | --- |
| `POSTGRES_USER` | `rockstarz_app` | PostgreSQL database username |
| `POSTGRES_PASSWORD` | `rockstarz_password` | PostgreSQL database password |
| `POSTGRES_DB` | `rockstarz_dev` | PostgreSQL database name |
| `POSTGRES_PORT` | `5433` | Host port mapped to PostgreSQL (default 5433 avoids conflict with host Postgres) |
| `BACKEND_PORT` | `8000` | Host port for FastAPI API |
| `JWT_SECRET` | *(32+ char secret)* | Secret key for signing session JWT tokens |
| `JWT_EXPIRY_MINUTES`| `60` | JWT token validity in minutes |
| `FRONTEND_PORT` | `5173` | Host port mapped to Nginx web frontend |
| `VITE_API_URL` | `/api/v1` | Backend API base URL baked into frontend build (proxied by Nginx to `backend:8000`) |
| `VITE_USE_MOCK` | `false` | Set to `false` to communicate with the real FastAPI backend |

---

## 4. Health Checks and Dependency Orchestration

Docker Compose enforces healthy startup sequencing:

1. **Database (`db`)**:
   - Check: `pg_isready -U rockstarz_app -d rockstarz_dev`
   - Interval: 5s, Retries: 5, Timeout: 5s
2. **Backend (`backend`)**:
   - Depends on `db` being `service_healthy`.
   - Runs `alembic upgrade head` via `entrypoint.sh` before launching Uvicorn.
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
Start the complete platform in the background:
```sh
docker compose up -d
```

To build and start in one command:
```sh
docker compose up -d --build
```

### 5.4 Check Service Status and Health
Inspect running containers and health status:
```sh
docker compose ps
```
Healthy output displays:
```
NAME                 IMAGE                 COMMAND                  SERVICE    STATUS
rockstarz-db         postgres:16-alpine    "docker-entrypoint.s…"   db         Up (healthy)
rockstarz-backend    se-sep...-backend     "./entrypoint.sh uvi…"   backend    Up (healthy)
rockstarz-frontend   se-sep...-frontend    "nginx -g 'daemon of…"   frontend   Up (healthy)
```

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
| 2. Startup | `docker compose up -d` | All 3 containers start and transition to `healthy` |
| 3. Database Check | `docker compose exec db pg_isready -U rockstarz_app -d rockstarz_dev` | Returns `accepting connections` |
| 4. Backend Health | `curl http://localhost:8000/api/v1/health` | Returns `200 OK` with `{"status":"ok","database":"reachable"}` |
| 5. Swagger Docs | Open `http://localhost:8000/docs` in browser | FastAPI Swagger interactive documentation loads |
| 6. Frontend UI | Open `http://localhost:5173/` in browser | Rock Starz frontend loads; SPA routing functions |
| 7. Admin Creation | `docker compose exec -it backend python -m app.create_admin ...` | Administrator is inserted into PostgreSQL |
| 8. API Verification | `curl -X POST http://localhost:8000/api/v1/auth/login -H "Content-Type: application/json" -d '{"email":"admin@rockstarz.dev","password":"..."}'` | Returns `200 OK` with JWT bearer token |
| 9. Persistent Storage | `docker compose down && docker compose up -d` | Data created before shutdown persists intact |
| 10. Clean Shutdown | `docker compose down` | Containers stop and network is removed cleanly |
