# Deployment & CI/CD Documentation (M4.3–M4.5)

Deployment architecture, Docker containerization, GitHub Actions CI/CD workflows, and Milestone 4.5 AWS readiness guide for **Rock Starz** (`SE-SEP2026-Team-046`).

---

## 1. Reference Guides

- [Root Docker Guide](../../DOCKER.md): Container architecture, multi-stage Dockerfiles, health checks, and Compose commands.
- [Root CI/CD Guide](../../CI_CD.md): Branch protection checks, GitHub Secrets/Variables matrix, and failure reproduction steps.
- [M4.7 & M4.8 Review & Submission Record](m4-7-and-m4-8-review-and-submission.md): Technical sign-off checklist (`#34`) and consolidated Milestone 4 submission index (`#35`).
- [Workflow Definition — CI Pipeline](../../.github/workflows/ci.yml)
- [Workflow Definition — Weekly Migration & Security Hygiene](../../.github/workflows/nightly-maintenance.yml)
- [Dependabot Schedule](../../.github/dependabot.yml)

---

## 2. Container Architecture Summary (M4.3)

| Service | Container | Key Configuration |
|---|---|---|
| **Database** | `rockstarz-db` (`postgres:16-alpine`, `local-db` profile) | Optional local dev container (`--profile local-db`). Health-checked via `pg_isready`, persisted in `postgres_data` volume. Omitted in EC2/RDS runs where `DATABASE_URL` targets AWS RDS. |
| **Backend** | `rockstarz-backend` (`python:3.12-slim`) | Non-root user (`app`), waits for active DB (`DATABASE_URL` or `FALLBACK_DATABASE_URL`) and runs `alembic upgrade head` via `entrypoint.sh`, passes SMTP, `FRONTEND_URL`, `EMAIL_VERIFICATION_REQUIRED`, `AUTO_BOOTSTRAP`, and dual default admin env vars. |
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
- **Production / M4.5 AWS Additions:** Amazon RDS `DATABASE_URL`, Amazon SES SMTP credentials (`MAIL_ENABLED=true`), deployed `FRONTEND_URL`, and ACM/ALB or Nginx HTTPS termination.

---

## 5. AWS EC2 (Ubuntu) + AWS RDS Deployment Guide

> **Security Group Prerequisites:**
> - **EC2 Security Group:** Allow inbound **SSH (22)**, **HTTP (80)**, and optionally **HTTPS (443)** (keep ports `8000` and `5173` closed publicly; host Nginx proxies to `127.0.0.1`).
> - **AWS RDS Security Group:** Allow inbound **PostgreSQL (5432)** from the EC2 instance's security group (or private/public IP as applicable).

### 5.1 Update OS & Install Git, Docker, Compose, and Nginx

```bash
sudo apt-get update && sudo apt-get upgrade -y
sudo apt-get install -y git curl ca-certificates gnupg nginx

# Install Docker Engine & Docker Compose plugin (official Docker repo)
sudo install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg | sudo gpg --dearmor -o /etc/apt/keyrings/docker.gpg
sudo chmod a+r /etc/apt/keyrings/docker.gpg

echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "$VERSION_CODENAME") stable" | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null

sudo apt-get update
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin

# Allow current user to run docker without sudo
sudo usermod -aG docker $USER
newgrp docker
```

### 5.2 Clone the Repository

```bash
cd ~
git clone https://github.com/shrigulhane100/SE-SEP2026-Team-046.git
cd SE-SEP2026-Team-046
```

### 5.3 Configure Root `.env` for AWS RDS

Generate a strong `JWT_SECRET`:

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(48))"
```

Create `.env` in the repository root (URL-encode any special characters in the RDS password, e.g. `#` → `%23`, `@` → `%40`, and leave `FALLBACK_DATABASE_URL` and `COMPOSE_PROFILES` unset so no local PostgreSQL container is created):

```bash
cat <<'EOF' > .env
# AWS RDS PostgreSQL connection (no local postgres container will be created)
DATABASE_URL=postgresql+psycopg://rockstarz_app:CHANGE_THIS_RDS_PASSWORD@YOUR_RDS_ENDPOINT.rds.amazonaws.com:5432/rockstarz_dev?sslmode=require
FALLBACK_DATABASE_URL=
DB_CONNECT_TIMEOUT=15

BACKEND_PORT=8000
FRONTEND_PORT=5173

JWT_SECRET=PASTE_GENERATED_SECRET_HERE
JWT_EXPIRY_MINUTES=60

# Replace with your EC2 public IP or domain (http:// or https://)
FRONTEND_URL=http://YOUR_EC2_PUBLIC_IP_OR_DOMAIN
CORS_ORIGINS=["http://YOUR_EC2_PUBLIC_IP_OR_DOMAIN"]
CONTACT_EMAIL=contact@rockstarz.dev
MEETING_BASE_URL=https://meet.jit.si
CALENDAR_UID_DOMAIN=rockstarz.dev

AUTO_BOOTSTRAP=true
DEFAULT_ADMIN_NAME=Programme Admin
DEFAULT_ADMIN_EMAIL=admin1@example.com
DEFAULT_ADMIN_PASSWORD=CHANGE_THIS_ADMIN_PASSWORD
DEFAULT_ADMIN_STAFF_TYPE=PROGRAMME_ADMIN

SECONDARY_ADMIN_NAME=Programme Coordinator
SECONDARY_ADMIN_EMAIL=admin2@example.com
SECONDARY_ADMIN_PASSWORD=CHANGE_THIS_ADMIN2_PASSWORD
SECONDARY_ADMIN_STAFF_TYPE=PROGRAMME_COORDINATOR

# Set MAIL_ENABLED=true + configure SMTP for production OTP/calendar emails
EMAIL_VERIFICATION_REQUIRED=true
MAIL_ENABLED=false
SMTP_HOST=
SMTP_PORT=587
SMTP_USERNAME=
SMTP_PASSWORD=
SMTP_FROM=no-reply@rockstarz.dev
SMTP_USE_TLS=true

VITE_API_URL=/api/v1
VITE_FALLBACK_API_URL=
EOF
```

### 5.4 Build & Start Containers (Backend + Frontend Only)

`docker compose up -d --build` starts only `rockstarz-backend` and `rockstarz-frontend` (skipping `rockstarz-db`). `backend/entrypoint.sh` waits for RDS reachability, runs `alembic upgrade head`, and `AUTO_BOOTSTRAP=true` seeds guidance areas and configured admins:

```bash
docker compose up -d --build
docker compose ps
```

*(Optional)* If you did not set `DEFAULT_ADMIN_*` in `.env`, create an administrator interactively:

```bash
docker compose exec -it backend python -m app.create_admin --name "Programme Admin" --email admin1@example.com
```

### 5.5 Configure Host Nginx as Reverse Proxy

```bash
sudo tee /etc/nginx/sites-available/rockstarz > /dev/null <<'EOF'
server {
    listen 80;
    server_name YOUR_EC2_PUBLIC_IP_OR_DOMAIN;

    client_max_body_size 10m;

    # Backend API reverse proxy
    location /api/ {
        proxy_pass http://127.0.0.1:8000/api/;
        proxy_http_version 1.1;
        proxy_buffering off;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    # Frontend SPA reverse proxy
    location / {
        proxy_pass http://127.0.0.1:5173;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
EOF

sudo ln -sf /etc/nginx/sites-available/rockstarz /etc/nginx/sites-enabled/rockstarz
sudo rm -f /etc/nginx/sites-enabled/default
sudo nginx -t
sudo systemctl enable --now nginx
sudo systemctl reload nginx
```

Verify the deployment:

```bash
curl -fsS http://127.0.0.1:8000/api/v1/health
curl -fsS http://YOUR_EC2_PUBLIC_IP_OR_DOMAIN/api/v1/health
```
