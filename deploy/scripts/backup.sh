#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────────
# backup.sh — Automated PostgreSQL backup with S3 upload
# Schedule via cron: 0 2 * * * /path/to/deploy/scripts/backup.sh >> /var/log/proagromark/backup.log 2>&1
# ─────────────────────────────────────────────────────────────────────────────

set -euo pipefail

ENV_FILE=".env.prod"
COMPOSE_FILE="docker-compose.prod.yml"
BACKUP_DIR="/var/backups/proagromark"
S3_BUCKET=$(grep AWS_STORAGE_BUCKET_NAME "$ENV_FILE" | cut -d= -f2)
S3_BACKUP_PREFIX="db-backups"
RETENTION_DAYS=30     # Local retention
S3_RETENTION_DAYS=90  # S3 retention (lifecycle policy recommended)

mkdir -p "$BACKUP_DIR"

TIMESTAMP=$(date '+%Y%m%d_%H%M%S')
BACKUP_FILE="$BACKUP_DIR/proagromark_${TIMESTAMP}.sql.gz"

DB_NAME=$(grep DB_NAME "$ENV_FILE" | cut -d= -f2 | tr -d ' ')
DB_USER=$(grep DB_USER "$ENV_FILE" | cut -d= -f2 | tr -d ' ')

echo "[$(date '+%Y-%m-%d %H:%M:%S')] Starting backup: $BACKUP_FILE"

# Dump database
docker compose -f "$COMPOSE_FILE" --env-file "$ENV_FILE" exec -T db \
    pg_dump -U "$DB_USER" "$DB_NAME" \
    | gzip -9 > "$BACKUP_FILE"

SIZE=$(du -sh "$BACKUP_FILE" | cut -f1)
echo "[$(date '+%Y-%m-%d %H:%M:%S')] Backup complete: $SIZE"

# Upload to S3
if command -v aws > /dev/null 2>&1; then
    aws s3 cp "$BACKUP_FILE" "s3://$S3_BUCKET/$S3_BACKUP_PREFIX/$(basename $BACKUP_FILE)" \
        --storage-class STANDARD_IA \
        --metadata "created=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] Uploaded to S3: s3://$S3_BUCKET/$S3_BACKUP_PREFIX/"
fi

# Local retention
find "$BACKUP_DIR" -name "*.sql.gz" -mtime +$RETENTION_DAYS -delete
echo "[$(date '+%Y-%m-%d %H:%M:%S')] Cleaned backups older than $RETENTION_DAYS days."

echo "[$(date '+%Y-%m-%d %H:%M:%S')] Backup finished successfully."
