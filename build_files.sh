#!/bin/bash
set -e

echo "=== Installing Python dependencies ==="
pip install -r requirements.txt

echo "=== Collecting static files ==="
python backend/manage.py collectstatic --noinput --clear

echo "=== Running database migrations ==="
python backend/manage.py migrate --noinput

echo "=== Build complete ==="
