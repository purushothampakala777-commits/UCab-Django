#!/usr/bin/env bash
# Build script for Render (or any Linux host).
# Start command: daphne -b 0.0.0.0 -p $PORT ucab.asgi:application
set -o errexit

pip install -r requirements.txt
python manage.py collectstatic --no-input
python manage.py migrate
if [ -n "$ADMIN_PASSWORD" ]; then
  python manage.py create_admin
fi
