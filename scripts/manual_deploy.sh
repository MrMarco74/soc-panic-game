#!/bin/bash
set -e

# ==============================================================================
# Configuration
# ==============================================================================
REMOTE_HOST="root@prod.yads-security.com"
PROJECT_NAME="soc-panic"
REMOTE_DEPLOY_DIR="/opt/soc-panic"
DOCKER_COMPOSE_FILE="docker-compose.yml"
IMAGE_ARCHIVE="soc-panic_deploy.tgz"

# Image names (must match image: directives in docker-compose.yml)
BACKEND_IMAGE="soc-panic_digital-backend:latest"
NGINX_IMAGE="soc-panic_digital-nginx:latest"

# ==============================================================================
# Safety Check
# ==============================================================================
echo "=============================================================================="
echo "MANUAL DEPLOYMENT TO PRODUCTION"
echo "=============================================================================="
echo "Remote Host:    $REMOTE_HOST"
echo "Project:        $PROJECT_NAME"
echo "Compose File:   $DOCKER_COMPOSE_FILE"
echo "=============================================================================="
read -p "Are you sure you want to proceed with deployment? (y/N) " -n 1 -r
echo
if [[ ! $REPLY =~ ^[Yy]$ ]]; then
    echo "Deployment aborted."
    exit 1
fi

# ==============================================================================
# 1. Local Build
# ==============================================================================
echo ">> Building Docker images locally via docker compose..."
docker compose -f "$DOCKER_COMPOSE_FILE" build

echo "   Backend image: $BACKEND_IMAGE"
echo "   Nginx image:   $NGINX_IMAGE"

# ==============================================================================
# 2. Image Transfer
# ==============================================================================
echo ">> Compressing Docker images to $IMAGE_ARCHIVE..."
docker save "$BACKEND_IMAGE" "$NGINX_IMAGE" | gzip > "$IMAGE_ARCHIVE"

echo ">> Ensuring remote directory exists..."
ssh "$REMOTE_HOST" "mkdir -p $REMOTE_DEPLOY_DIR"

echo ">> Transferring compressed images to remote host..."
scp "$IMAGE_ARCHIVE" "$REMOTE_HOST:$REMOTE_DEPLOY_DIR/"

echo ">> Loading images on remote host..."
ssh "$REMOTE_HOST" "gunzip -c $REMOTE_DEPLOY_DIR/$IMAGE_ARCHIVE | docker load"

echo ">> Cleaning up local archive..."
rm -f "$IMAGE_ARCHIVE"

# ==============================================================================
# 3. Config Transfer
# ==============================================================================
echo ">> Transferring configuration files..."
scp "$DOCKER_COMPOSE_FILE" "$REMOTE_HOST:$REMOTE_DEPLOY_DIR/"

# Transfer seed data needed by the backend
echo ">> Transferring card seed data..."
ssh "$REMOTE_HOST" "mkdir -p $REMOTE_DEPLOY_DIR/Scripts/soc-panic-script/data"
scp Scripts/soc-panic-script/data/*.json "$REMOTE_HOST:$REMOTE_DEPLOY_DIR/Scripts/soc-panic-script/data/"
scp Scripts/soc-panic-script/cyrem_trainings.json "$REMOTE_HOST:$REMOTE_DEPLOY_DIR/Scripts/soc-panic-script/"

# Transfer mockups for nginx static serving
echo ">> Transferring mockups..."
ssh "$REMOTE_HOST" "mkdir -p $REMOTE_DEPLOY_DIR/mockups"
rsync -az --delete mockups/ "$REMOTE_HOST:$REMOTE_DEPLOY_DIR/mockups/"

# Transfer .env if it exists
if [ -f .env ]; then
    echo ">> Found .env, transferring..."
    scp .env "$REMOTE_HOST:$REMOTE_DEPLOY_DIR/"
fi

# ==============================================================================
# 4. Ensure Remote Directories
# ==============================================================================
echo ">> Creating required directories on remote host..."
ssh "$REMOTE_HOST" "mkdir -p $REMOTE_DEPLOY_DIR/recordings"

# ==============================================================================
# 5. Deployment
# ==============================================================================
echo ">> Deploying containers on remote host..."
ssh "$REMOTE_HOST" "cd $REMOTE_DEPLOY_DIR && docker compose -f $DOCKER_COMPOSE_FILE up -d --wait --remove-orphans"

echo ">> Running database migrations..."
ssh "$REMOTE_HOST" "docker exec soc-panic-backend env PYTHONPATH=/app python /app/scripts/migrate_db.py"

echo ">> Restarting services to ensure fresh volume state..."
ssh "$REMOTE_HOST" "cd $REMOTE_DEPLOY_DIR && docker compose -f $DOCKER_COMPOSE_FILE restart nginx backend"

echo "=============================================================================="
echo "Deployment Complete!"
echo "=============================================================================="
echo "Services running on remote host:"
ssh "$REMOTE_HOST" "cd $REMOTE_DEPLOY_DIR && docker compose -f $DOCKER_COMPOSE_FILE ps"
