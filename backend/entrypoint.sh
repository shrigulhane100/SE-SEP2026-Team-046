#!/bin/sh
set -e

# Automatically run database migrations if starting uvicorn and DATABASE_URL is set
if [ "$1" = "uvicorn" ] && [ -n "$DATABASE_URL" ]; then
    echo "Running database migrations via Alembic..."
    alembic upgrade head
    echo "Database migrations applied successfully."
fi

exec "$@"
