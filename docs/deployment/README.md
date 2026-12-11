# Deployment & CI/CD Documentation (M4.3–M4.5)

Deployment architecture, Docker containerization, GitHub Actions CI/CD workflows, and Milestone 4.5 AWS readiness guide for **Rock Starz** (`SE-SEP2026-Team-046`).

---

## 1. Reference Guides

- [Root Docker Guide](../../DOCKER.md): Container architecture, multi-stage Dockerfiles, health checks, and Compose commands.
- [Root CI/CD Guide](../../CI_CD.md): Branch protection checks, GitHub Secrets/Variables matrix, and failure reproduction steps.
- [Workflow Definition — CI Pipeline](../../.github/workflows/ci.yml)
- [Workflow Definition — Weekly Migration & Security Hygiene](../../.github/workflows/nightly-maintenance.yml)
- [Dependabot Schedule](../../.github/dependabot.yml)

---

## 2. Container Architecture Summary (M4.3)

| Service | Container | Key Configuration |
|---|---|---|
| **Database** | `rockstarz-db` (`postgres:16-alpine`) | Health-checked via `pg_isready`, persisted in `postgres_data` volume. |
| **Backend** | `rockstarz-backend` (`python:3.12-slim`) | Non-root user (`app`), runs `alembic upgrade head` via `entrypoint.sh`, passes SMTP, `FRONTEND_URL`, `EMAIL_VERIFICATION_REQUIRED`, `AUTO_BOOTSTRAP`, and dual default admin env vars. |
| **Frontend** | `rockstarz-frontend` (`node:20-alpine` → `nginx:alpine`) | Serves compiled Vite bundle, reverse-proxies `/api/` → `backend:8000` with `client_max_body_size 10m;` and streaming CSV `proxy_buffering off;`. |

---

## 3. GitHub Actions Pipelines (M4.4 + M4.2 Automations)

| Workflow | Trigger | Jobs & Automated Checks |
|---|---|---|
| `CI Pipeline` (`ci.yml`) | PR to `main`, push to `main`, `workflow_dispatch` | 1. `Frontend Install & Build` (`npm ci && npm run build`)<br>2. `Backend Unit Tests` (OpenAPI schema check + `pytest -v`, 72 tests)<br>3. `API Functional & Independent Tests` (Single Alembic head check, `alembic upgrade head`, Uvicorn health check, 323 API/E2E tests + downloadable `api-test-reports` artifact)<br>4. `Docker Image Build Validation` (`docker compose config -q`, builds backend & frontend images) |
| `Weekly Migration & Security Hygiene` (`nightly-maintenance.yml`) | Weekly (`Mon 02:00 UTC`) + `workflow_dispatch` | 1. Clean PostgreSQL 16 round-trip check (`upgrade head → downgrade base → upgrade head`)<br>2. Python `pip check` & Node `npm audit --audit-level=high` |
| `Dependabot` (`dependabot.yml`) | Weekly / Monthly | Opens automated update PRs for `pip` (`/backend`), `npm` (`/frontend`), `docker`, and `github-actions`. |

---

## 4. Required GitHub Secrets & Variables

- **Secrets:** `CI_POSTGRES_PASSWORD`, `CI_JWT_SECRET` (min 32 bytes), `CI_ADMIN_PASSWORD`.
- **Variables (with defaults):** `CI_POSTGRES_USER` (`rockstarz_app`), `CI_POSTGRES_DB` (`rockstarz_test`), `CI_ADMIN_EMAIL`, `VITE_API_URL`.
- **Production / M4.5 AWS Additions:** Amazon RDS `DATABASE_URL`, Amazon SES SMTP credentials (`MAIL_ENABLED=true`), deployed `FRONTEND_URL`, and ACM/ALB HTTPS termination (detailed in the separate M4.5 AWS Deployment Guide artifact).
