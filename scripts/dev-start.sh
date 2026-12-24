#!/usr/bin/env bash
set -e

echo "============================================="
echo " AI BI Platform — Dev Startup"
echo "============================================="

# Create .env from example if not present
if [ ! -f .env ]; then
    cp .env.example .env
    echo "  Created .env from .env.example (update passwords before production)"
fi

echo ""
echo "[ 1/3 ] Starting data layer (postgres, redis)..."
docker compose up -d postgres redis

echo "[ 2/3 ] Waiting for health checks..."
docker compose wait postgres redis 2>/dev/null || sleep 8

echo "[ 3/3 ] Starting application + AI layers..."
docker compose up -d backend transformer forecasting frontend

echo ""
echo "============================================="
echo " Services running"
echo "============================================="
echo "  Frontend     → http://localhost:3000"
echo "  Backend API  → http://localhost:8000/docs"
echo "  Transformer  → http://localhost:8001/docs"
echo "  Forecasting  → http://localhost:8002/docs"
echo "  PostgreSQL   → localhost:5432"
echo "  Redis        → localhost:6379"
echo "============================================="
echo ""
echo "To verify GPU:  bash scripts/verify-gpu.sh"
echo "To view logs:   docker compose logs -f"
echo "To stop:        docker compose down"
