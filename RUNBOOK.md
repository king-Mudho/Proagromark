# 📋 Proagromark Operations Runbook

A step-by-step reference for all common operational tasks.

---

## 🚀 Initial Server Setup

### Requirements
- Ubuntu 22.04 LTS
- 4+ vCPU, 8GB+ RAM (recommended: 16GB for production)
- 100GB SSD
- Docker Engine 24+ + Docker Compose Plugin

```bash
# Install Docker
curl -fsSL https://get.docker.com | sh
sudo usermod -aG docker $USER

# Clone repo
git clone git@github.com:your-org/proagromark.git /opt/proagromark
cd /opt/proagromark

# Set up environment
cp .env.prod.example .env.prod
nano .env.prod   # Fill all values

# Generate DH params (one-time)
openssl dhparam -out deploy/nginx/dhparam.pem 2048

# Place SSL certs
mkdir -p deploy/ssl
cp /etc/letsencrypt/live/proagromark.com/fullchain.pem deploy/ssl/
cp /etc/letsencrypt/live/proagromark.com/privkey.pem   deploy/ssl/

# Place Firebase credentials
cp /secure/firebase-credentials.json ./

# Deploy
chmod +x deploy/scripts/*.sh
./deploy/scripts/deploy.sh v1.0.0
```

---

## 🔄 Deployment

### Standard deploy
```bash
cd /opt/proagromark
git pull origin main
./deploy/scripts/deploy.sh v1.2.0
```

### Hotfix deploy (emergency)
```bash
git checkout main
git pull
./deploy/scripts/deploy.sh hotfix-$(date +%Y%m%d)
```

### Rollback
```bash
# Roll back to a specific tag
export IMAGE_TAG=v1.1.0
docker compose -f docker-compose.prod.yml --env-file .env.prod \
  up -d --force-recreate api web celery_worker celery_beat
```

---

## 🗄️ Database

### Manual backup
```bash
./deploy/scripts/backup.sh
```

### Restore from backup
```bash
BACKUP_FILE="backups/proagromark_20240101_020000.sql.gz"
docker compose -f docker-compose.prod.yml --env-file .env.prod exec -T db \
  psql -U $DB_USER $DB_NAME < <(zcat $BACKUP_FILE)
```

### Run migrations manually
```bash
docker compose -f docker-compose.prod.yml --env-file .env.prod \
  run --rm api python manage.py migrate
```

### Create superuser
```bash
docker compose -f docker-compose.prod.yml --env-file .env.prod \
  run --rm api python manage.py createsuperuser
```

### Shell access
```bash
docker compose -f docker-compose.prod.yml --env-file .env.prod \
  run --rm api python manage.py shell_plus
```

---

## 🐛 Debugging

### View service logs
```bash
# All services
docker compose -f docker-compose.prod.yml logs -f --tail=100

# Single service
docker compose -f docker-compose.prod.yml logs -f api
docker compose -f docker-compose.prod.yml logs -f celery_worker
docker compose -f docker-compose.prod.yml logs -f nginx
```

### Check health status
```bash
curl -s https://proagromark.com/api/health/ | python3 -m json.tool
```

### Check container health
```bash
docker ps --format "table {{.Name}}\t{{.Status}}\t{{.Health}}"
```

### Django management commands
```bash
docker compose -f docker-compose.prod.yml --env-file .env.prod \
  run --rm api python manage.py <command>

# Examples:
# python manage.py check
# python manage.py clearsessions
# python manage.py shell
```

---

## ⚙️ Celery

### Check workers
```bash
docker compose -f docker-compose.prod.yml --env-file .env.prod \
  run --rm api celery -A config inspect active
```

### Purge queue
```bash
docker compose -f docker-compose.prod.yml --env-file .env.prod \
  run --rm api celery -A config purge -Q notifications
```

### Trigger manual task
```bash
docker compose -f docker-compose.prod.yml --env-file .env.prod run --rm api \
  python manage.py shell -c "
from apps.admin_panel.tasks import take_daily_snapshot
take_daily_snapshot.delay()
"
```

### Seed initial data
```bash
docker compose -f docker-compose.prod.yml --env-file .env.prod run --rm api \
  python manage.py shell -c "
from apps.advisory.tasks import seed_default_tips
from apps.admin_panel.tasks import seed_platform_config
seed_default_tips()
seed_platform_config()
"
```

---

## 🔐 SSL

### Renew certificates
```bash
./deploy/scripts/renew_ssl.sh
```

### Check certificate expiry
```bash
echo | openssl s_client -servername proagromark.com -connect proagromark.com:443 2>/dev/null \
  | openssl x509 -noout -dates
```

---

## 📊 Monitoring

| Service  | URL                                    | Credentials |
|----------|----------------------------------------|-------------|
| Grafana  | https://proagromark.com/grafana/       | .env.prod → GRAFANA_USER/PASS |
| Flower   | https://proagromark.com/flower/        | .env.prod → FLOWER_USER/PASS  |
| API Docs | https://proagromark.com/api/docs/      | Public      |
| Health   | https://proagromark.com/api/health/    | Public      |

---

## 🚨 Incident Response

### High error rate
1. Check `docker compose logs -f api` for exceptions
2. Check `https://proagromark.com/api/health/` for degraded components
3. Check Grafana → Django dashboard for error rate spike
4. If DB-related: check `docker compose logs db`
5. If Celery-related: check Flower dashboard
6. Rollback if necessary

### Database unresponsive
1. `docker compose restart db`
2. Wait 30s, check health: `docker compose exec db pg_isready -U $DB_USER`
3. If corrupted: restore from latest backup

### Memory pressure
1. `docker stats` — identify which container is consuming memory
2. `docker compose restart <service>`
3. Tune `deploy.resources.limits.memory` in docker-compose.prod.yml

### High Celery queue depth
1. Check Flower → Queues for backlog
2. Scale workers: increase CELERY_CONCURRENCY in .env.prod
3. `docker compose up -d --scale celery_worker=2`

---

## 📱 Mobile Builds

### Build Android APK (preview)
```bash
cd mobile
eas build --platform android --profile preview
```

### Build production bundle
```bash
cd mobile
eas build --platform all --profile production
```

### Submit to stores
```bash
cd mobile
eas submit --platform ios --profile production
eas submit --platform android --profile production
```

### OTA update (no store review)
```bash
cd mobile
eas update --branch production --message "Fix: payment flow"
```

---

## 🔑 Secret Rotation

When rotating secrets:

1. Update `.env.prod` with new value
2. Run `docker compose up -d --force-recreate <service>`
3. Verify service health
4. Update GitHub Secrets for CI/CD

**JWT_SECRET_KEY rotation:**
All existing tokens are invalidated — users must re-login.
Schedule during low-traffic window (2–4 AM Zimbabwe time).

---

## 📋 Cron Schedule

| Task                  | Schedule     | Script |
|-----------------------|--------------|--------|
| Database backup       | 0 2 * * *    | `./deploy/scripts/backup.sh` |
| SSL renewal           | 0 3 1 * *    | `./deploy/scripts/renew_ssl.sh` |
| Log rotation          | 0 0 * * *    | `logrotate /etc/logrotate.d/proagromark` |

Celery Beat handles application-level periodic tasks automatically.
