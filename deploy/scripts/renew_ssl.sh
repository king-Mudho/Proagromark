#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────────
# renew_ssl.sh — Let's Encrypt certificate renewal
# Schedule: 0 3 1 * * /path/to/deploy/scripts/renew_ssl.sh
# ─────────────────────────────────────────────────────────────────────────────

set -euo pipefail

DOMAIN="proagromark.com"
EMAIL="devops@proagromark.com"
SSL_DIR="./deploy/ssl"
COMPOSE_FILE="docker-compose.prod.yml"
ENV_FILE=".env.prod"

echo "[$(date)] Renewing SSL for $DOMAIN…"

# Stop nginx temporarily for standalone renewal
docker compose -f "$COMPOSE_FILE" --env-file "$ENV_FILE" stop nginx

# Renew with certbot standalone
certbot certonly \
    --standalone \
    --non-interactive \
    --agree-tos \
    --email "$EMAIL" \
    --domain "$DOMAIN" \
    --domain "www.$DOMAIN" \
    --preferred-challenges http

# Copy certs to our SSL directory
cp /etc/letsencrypt/live/$DOMAIN/fullchain.pem "$SSL_DIR/fullchain.pem"
cp /etc/letsencrypt/live/$DOMAIN/privkey.pem   "$SSL_DIR/privkey.pem"
chmod 600 "$SSL_DIR/"*.pem

# Restart nginx
docker compose -f "$COMPOSE_FILE" --env-file "$ENV_FILE" start nginx

echo "[$(date)] SSL renewal complete."
