#!/bin/bash
set -e

echo "Initializing database..."
python -c "
from app import app, db, init_db
with app.app_context():
    db.create_all()
    init_db()
    print('Database initialized successfully')
"

echo "Starting gunicorn..."
exec gunicorn --bind 0.0.0.0:5001 --workers 4 --threads 2 --timeout 120 app:app
