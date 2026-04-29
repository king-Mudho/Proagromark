#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────────
# deploy.sh — Proagromark Production Deployment Script
#
# Usage:
#   ./deploy/scripts/deploy.sh [IMAGE_TAG]
#   ./deploy/scripts/deploy.sh v1.2.0
#
# Requirements:
#   - Docker + Docker Compose installed
#   - .env.prod present in project root
#   - SSH access to server (if deploying remotely)
#   - firebase-credentials.json in project root
# ─────────────────────────────────────────────────────────────────────────────

set -euo pipefail

# ── Config ───────────────────────────────────────────────────────────────────
COMPOSE_FILE="docker-compose.prod.yml"
ENV_FILE=".env.prod"
IMAGE_TAG="${1:-latest}"
REGISTRY="proagromark"
MAX_HEALTH_WAIT=120   # seconds to wait for health checks
BACKUP_BEFORE_DEPLOY=true
SLACK_WEBHOOK="${SLACK_WEBHOOK_URL:-}"

# ── Colours ──────────────────────────────────────────────────────────────────
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

log()     { echo -e "${BLUE}[$(date '+%H:%M:%S')]${NC} $1"; }
success() { echo -e "${GREEN}✓${NC} $1"; }
warn()    { echo -e "${YELLOW}⚠${NC}  $1"; }
error()   { echo -e "${RED}✗${NC} $1"; exit 1; }

notify_slack() {
    if [ -n "$SLACK_WEBHOOK" ]; then
        curl -s -X POST "$SLACK_WEBHOOK" \
            -H "Content-type: application/json" \
            -d "{\"text\": \"$1\"}" > /dev/null || true
    fi
}

# ── Pre-flight checks ─────────────────────────────────────────────────────────
preflight() {
    log "Running pre-flight checks…"

    [ -f "$ENV_FILE" ]                  || error ".env.prod not found. Copy .env.prod.example and fill all values."
    [ -f "firebase-credentials.json" ]  || error "firebase-credentials.json not found."
    [ -f "deploy/ssl/fullchain.pem" ]   || error "SSL cert (deploy/ssl/fullchain.pem) not found."
    [ -f "deploy/ssl/privkey.pem" ]     || error "SSL key (deploy/ssl/privkey.pem) not found."
    [ -f "deploy/nginx/dhparam.pem" ]   || warn  "dhparam.pem missing — generating (this takes a few minutes)…" && \
        openssl dhparam -out deploy/nginx/dhparam.pem 2048 2>/dev/null || true

    command -v docker          > /dev/null || error "docker not installed."
    command -v docker compose  > /dev/null || error "docker compose not installed."

    # Validate .env.prod has no placeholder values
    if grep -q "REPLACE_WITH" "$ENV_FILE"; then
        error "Found unreplaced placeholder values in $ENV_FILE. Fill all values before deploying."
    fi

    success "Pre-flight checks passed."
}

# ── Database Backup ───────────────────────────────────────────────────────────
backup_database() {
    if [ "$BACKUP_BEFORE_DEPLOY" = "true" ]; then
        log "Creating database backup before deploy…"
        BACKUP_NAME="proagromark_$(date '+%Y%m%d_%H%M%S').sql.gz"
        BACKUP_DIR="./backups"
        mkdir -p "$BACKUP_DIR"

        docker compose -f "$COMPOSE_FILE" --env-file "$ENV_FILE" exec -T db \
            pg_dump -U "$(grep DB_USER "$ENV_FILE" | cut -d= -f2)" \
                    "$(grep DB_NAME "$ENV_FILE" | cut -d= -f2)" \
            | gzip > "$BACKUP_DIR/$BACKUP_NAME" \
            && success "Backup saved: $BACKUP_DIR/$BACKUP_NAME" \
            || warn "Backup failed — continuing deploy anyway."
    fi
}

# ── Build images ──────────────────────────────────────────────────────────────
build_images() {
    log "Building Docker images (tag: $IMAGE_TAG)…"

    docker build \
        --target production \
        --tag "$REGISTRY/api:$IMAGE_TAG" \
        --tag "$REGISTRY/api:latest" \
        --cache-from "$REGISTRY/api:latest" \
        --build-arg BUILDKIT_INLINE_CACHE=1 \
        ./backend

    docker build \
        --target production \
        --tag "$REGISTRY/web:$IMAGE_TAG" \
        --tag "$REGISTRY/web:latest" \
        --cache-from "$REGISTRY/web:latest" \
        --build-arg BUILDKIT_INLINE_CACHE=1 \
        ./web

    success "Images built."
}

# ── Run migrations ────────────────────────────────────────────────────────────
run_migrations() {
    log "Running database migrations…"
    docker compose -f "$COMPOSE_FILE" --env-file "$ENV_FILE" \
        run --rm --no-deps \
        -e IMAGE_TAG="$IMAGE_TAG" \
        api python manage.py migrate --noinput
    success "Migrations complete."
}

# ── Deploy services ───────────────────────────────────────────────────────────
deploy_services() {
    log "Deploying services (zero-downtime rolling update)…"

    export IMAGE_TAG="$IMAGE_TAG"

    # Update infrastructure first (db, redis) — usually no-op
    docker compose -f "$COMPOSE_FILE" --env-file "$ENV_FILE" \
        up -d --no-recreate db redis

    # Deploy API with rolling restart
    docker compose -f "$COMPOSE_FILE" --env-file "$ENV_FILE" \
        up -d --force-recreate --no-deps api

    # Wait for API health
    wait_healthy "proagromark_api_prod" $MAX_HEALTH_WAIT

    # Deploy workers
    docker compose -f "$COMPOSE_FILE" --env-file "$ENV_FILE" \
        up -d --force-recreate --no-deps celery_worker celery_beat

    # Deploy web
    docker compose -f "$COMPOSE_FILE" --env-file "$ENV_FILE" \
        up -d --force-recreate --no-deps web

    wait_healthy "proagromark_web_prod" $MAX_HEALTH_WAIT

    # Reload nginx (not recreate — zero downtime)
    docker compose -f "$COMPOSE_FILE" --env-file "$ENV_FILE" \
        exec nginx nginx -s reload 2>/dev/null || \
    docker compose -f "$COMPOSE_FILE" --env-file "$ENV_FILE" \
        up -d --force-recreate --no-deps nginx

    # Deploy monitoring stack
    docker compose -f "$COMPOSE_FILE" --env-file "$ENV_FILE" \
        up -d --no-recreate prometheus grafana flower

    success "All services deployed."
}

# ── Health check ──────────────────────────────────────────────────────────────
wait_healthy() {
    local container="$1"
    local timeout="$2"
    local elapsed=0

    log "Waiting for $container to become healthy (max ${timeout}s)…"

    while [ $elapsed -lt $timeout ]; do
        STATUS=$(docker inspect --format='{{.State.Health.Status}}' "$container" 2>/dev/null || echo "unknown")
        case "$STATUS" in
            healthy)
                success "$container is healthy."
                return 0 ;;
            unhealthy)
                error "$container is UNHEALTHY. Check: docker logs $container"
                return 1 ;;
        esac
        sleep 5
        elapsed=$((elapsed + 5))
        echo -n "."
    done
    echo ""
    error "$container did not become healthy within ${timeout}s."
}

# ── Smoke tests ───────────────────────────────────────────────────────────────
smoke_test() {
    log "Running smoke tests…"

    DOMAIN=$(grep NEXT_PUBLIC_APP_URL "$ENV_FILE" | cut -d= -f2 | tr -d ' ')

    endpoints=(
        "$DOMAIN/api/v1/products/categories/"
        "$DOMAIN/api/schema/"
        "$DOMAIN/"
    )

    for url in "${endpoints[@]}"; do
        HTTP_CODE=$(curl -sSL -o /dev/null -w "%{http_code}" "$url" --max-time 10 || echo "000")
        if [[ "$HTTP_CODE" =~ ^[23] ]]; then
            success "$url → HTTP $HTTP_CODE"
        else
            warn "$url → HTTP $HTTP_CODE (non-2xx/3xx)"
        fi
    done
}

# ── Rollback ──────────────────────────────────────────────────────────────────
rollback() {
    warn "Rolling back to previous image (latest)…"
    export IMAGE_TAG="latest"
    docker compose -f "$COMPOSE_FILE" --env-file "$ENV_FILE" \
        up -d --force-recreate api web celery_worker celery_beat
    notify_slack "🔴 Proagromark ROLLBACK executed after failed deployment of $IMAGE_TAG"
    error "Rollback complete. Investigate before next deploy."
}

# ── Cleanup ───────────────────────────────────────────────────────────────────
cleanup() {
    log "Removing dangling images…"
    docker image prune -f --filter "label!=keep" > /dev/null 2>&1 || true
    success "Cleanup done."
}

# ── Main ──────────────────────────────────────────────────────────────────────
main() {
    echo ""
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    echo "  🚀  PROAGROMARK DEPLOYMENT — tag: $IMAGE_TAG"
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    echo ""

    notify_slack "🚀 Proagromark deployment started: tag=$IMAGE_TAG"

    # Trap errors → rollback
    trap rollback ERR

    preflight
    backup_database
    build_images
    run_migrations
    deploy_services
    smoke_test
    cleanup

    # Remove trap on success
    trap - ERR

    echo ""
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    success "DEPLOYMENT COMPLETE 🎉 — tag: $IMAGE_TAG"
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    echo ""

    notify_slack "✅ Proagromark deployment successful: tag=$IMAGE_TAG"
}

main "$@"
