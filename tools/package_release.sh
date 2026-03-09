#!/bin/bash
# Package script for SOC-PANIC Digital

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VERSION=$(grep -oP 'version\s*=\s*"\K\d+\.\d+\.\d+' "$PROJECT_ROOT/game-backend/app/main.py")

echo "📦 Packaging SOC-PANIC Digital v$VERSION..."

# Build Docker images (simplified)
docker-compose build backend

echo "✅ Packaging complete."
