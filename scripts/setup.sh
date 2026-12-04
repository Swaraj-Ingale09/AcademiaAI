#!/bin/bash
set -e

echo "Setting up AcademiaAI..."

# Check if .env exists at root
if [ ! -f .env ]; then
    echo "Creating .env from .env.example..."
    cp .env.example .env
    echo "Please edit .env with your actual values before continuing."
    exit 1
fi

# Check if backend .env exists
if [ ! -f backend/.env ]; then
    echo "Creating backend .env from .env.example..."
    cp backend/.env.example backend/.env
    echo "Please edit backend/.env with your actual values."
    exit 1
fi

# Start Docker services
echo "Starting Docker services..."
docker compose up -d db redis

echo "Waiting for PostgreSQL to be ready..."
sleep 5

# Run migrations
echo "Running database migrations..."
docker compose run --rm backend python manage.py makemigrations accounts plagiarism documents
docker compose run --rm backend python manage.py migrate

# Create superuser
echo "Creating superuser..."
docker compose run --rm backend python manage.py shell -c "
from django.contrib.auth import get_user_model
User = get_user_model()
if not User.objects.filter(email='admin@academiaai.com').exists():
    import secrets
    password = secrets.token_urlsafe(16)
    User.objects.create_superuser('admin@academiaai.com', password, username='admin', university='Admin', role='advisor')
    print(f'Superuser created: admin@academiaai.com / {password}')
    print('SAVE THIS PASSWORD - it will not be shown again!')
else:
    print('Superuser already exists')
"

# Collect static files
echo "Collecting static files..."
docker compose run --rm backend python manage.py collectstatic --noinput

# Start all services
echo "Starting all services..."
docker compose up -d

echo ""
echo "========================================="
echo "AcademiaAI is ready!"
echo "========================================="
echo "Backend API: http://localhost:8000/api/"
echo "API Docs:    http://localhost:8000/api/docs/"
echo "Admin:       http://localhost:8000/admin/"
echo "Frontend:    http://localhost:3000"
echo ""
echo "Check the output above for admin credentials."
echo "========================================="
