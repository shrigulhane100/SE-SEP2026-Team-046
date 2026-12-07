# Rock Starz Mentoring Platform

Web-based student mentoring and career guidance platform connecting students with alumni and industry mentors.

## Repository Structure

```
.
├── backend/               # FastAPI backend with SQLAlchemy and Alembic
│   ├── app/               # Application logic (auth, mentors, relationships, guidance)
│   ├── alembic/           # Database migration versions
│   ├── tests/             # Pytest test suite
│   ├── Dockerfile         # Python 3.12 non-root container image
│   └── entrypoint.sh      # Automated migration runner & container entrypoint
├── frontend/              # React 18 SPA with Vite and Tailwind CSS
│   ├── src/               # UI components, contexts, pages, and services
│   ├── Dockerfile         # Multi-stage build (Node 20 -> Nginx Alpine)
│   └── nginx.conf         # Nginx SPA router and API reverse proxy
├── docs/                  # Architecture, database design, and scrum planning
├── docker-compose.yml     # Multi-container orchestration (db, backend, frontend)
├── .env.example           # Environment variable template
└── DOCKER.md              # Detailed Docker setup and operations guide
```

## Quick Start with Docker

### 1. Prerequisites
Ensure Docker and Docker Compose are installed. On Linux, ensure your user is in the `docker` group:
```sh
sudo usermod -aG docker $USER
newgrp docker
```

### 2. Configure Environment
```sh
cp .env.example .env
```

### 3. Launch Services
```sh
docker compose up -d --build
```

### 4. Verify Services
- **Web Application:** [http://localhost:5173](http://localhost:5173)
- **FastAPI Documentation:** [http://localhost:8000/docs](http://localhost:8000/docs)
- **API Health Check:** [http://localhost:8000/api/v1/health](http://localhost:8000/api/v1/health)

### 5. Create Platform Administrator
```sh
docker compose exec -it backend python -m app.create_admin --name "Admin User" --email admin@rockstarz.dev
```

### 6. Stop Application
```sh
docker compose down
```

For detailed documentation on health checks, volume persistence, testing, and troubleshooting, see [DOCKER.md](file:///home/shriyash/Documents/SE-SEP2026-Team-046/DOCKER.md).
