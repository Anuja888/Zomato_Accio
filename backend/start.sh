#!/bin/sh
set -e
echo "=== Tomato Live API Startup ==="
echo "Running schema setup..."
python setup_db.py
echo "Running seed data (safe to run twice)..."
python seed.py || echo "Seed skipped (already seeded)"
echo "Starting server..."
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}" --workers 1
