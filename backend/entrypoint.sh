#!/bin/sh
set -e

# Wait for the configured database (RDS or local fallback) and run migrations before starting uvicorn
if [ "$1" = "uvicorn" ] && [ -n "$DATABASE_URL" ]; then
    echo "Waiting for database to accept connections..."
    python - <<'EOF'
import sys
import time
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from app.config import DatabaseSettings
from app.db import create_db_engine

settings = DatabaseSettings()
engine = create_db_engine(settings)
deadline = time.monotonic() + 30
attempt = 0

try:
    while True:
        attempt += 1
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            break
        except SQLAlchemyError as exc:
            if time.monotonic() >= deadline:
                print(f"Database not ready after {attempt} attempt(s): {exc}", file=sys.stderr)
                sys.exit(1)
            print(f"Database not ready (attempt {attempt}); retrying in 2s...")
            time.sleep(2)
finally:
    engine.dispose()
EOF

    echo "Running database migrations via Alembic..."
    alembic upgrade head
    echo "Database migrations applied successfully."
fi

exec "$@"
