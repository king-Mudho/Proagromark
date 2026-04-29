# ─────────────────────────────────────────────────────────────────────────────
# Proagromark — Developer Makefile
# Usage: make <target>
# ─────────────────────────────────────────────────────────────────────────────

.PHONY: help dev dev-backend dev-web dev-mobile \
        test test-backend test-web \
        migrate seed build-prod deploy \
        lint format typecheck \
        logs shell db-shell redis-cli \
        clean

# ─── Colours ─────────────────────────────────────────────────────────────────
GREEN  := \033[0;32m
YELLOW := \033[0;33m
NC     := \033[0m

help: ## Show this help
	@echo ""
	@echo "$(GREEN)Proagromark Developer Commands$(NC)"
	@echo "────────────────────────────────────"
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) \
		| awk 'BEGIN {FS = ":.*?## "}; {printf "  $(YELLOW)%-20s$(NC) %s\n", $$1, $$2}'
	@echo ""

# ─── Development ──────────────────────────────────────────────────────────────

dev: ## Start full dev stack (Docker)
	docker compose up --build

dev-d: ## Start full dev stack in background
	docker compose up -d

dev-backend: ## Start backend only (local, no Docker)
	cd backend && python manage.py runserver 0.0.0.0:8000

dev-web: ## Start Next.js dev server
	cd web && npm run dev

dev-mobile: ## Start Expo dev server
	cd mobile && npx expo start

# ─── Testing ──────────────────────────────────────────────────────────────────

test: ## Run all tests
	$(MAKE) test-backend
	$(MAKE) test-web

test-backend: ## Run Django test suite with coverage
	cd backend && pytest --tb=short -q

test-backend-v: ## Run Django tests verbose
	cd backend && pytest -v

test-web: ## Run Next.js tests
	cd web && npm test -- --passWithNoTests

test-unit: ## Run unit tests only (skip slow integration)
	cd backend && pytest -m "not slow" --tb=short -q

# ─── Database ─────────────────────────────────────────────────────────────────

migrate: ## Run Django migrations
	cd backend && python manage.py migrate

makemigrations: ## Create new Django migrations
	cd backend && python manage.py makemigrations

seed: ## Seed advisory tips + platform config (runs Celery tasks eagerly)
	cd backend && python manage.py shell -c "\
from apps.advisory.tasks import seed_default_tips; \
from apps.admin_panel.tasks import seed_platform_config; \
seed_default_tips(); \
seed_platform_config(); \
print('Seeded.')"

create-admin: ## Create a Django superuser
	cd backend && python manage.py createsuperuser

# ─── Code Quality ─────────────────────────────────────────────────────────────

lint: ## Run all linters
	cd backend && flake8 apps/ config/
	cd web && npm run lint
	cd mobile && npx expo-lint 2>/dev/null || true

format: ## Auto-format all code
	cd backend && black apps/ config/ && isort apps/ config/
	cd web && npx prettier --write "src/**/*.{ts,tsx}"
	cd mobile && npx prettier --write "src/**/*.{ts,tsx}"

typecheck: ## TypeScript type checking
	cd web && npx tsc --noEmit
	cd mobile && npx tsc --noEmit

# ─── Debugging ────────────────────────────────────────────────────────────────

logs: ## Tail all Docker service logs
	docker compose logs -f --tail=100

logs-api: ## Tail API logs only
	docker compose logs -f api --tail=100

logs-worker: ## Tail Celery worker logs
	docker compose logs -f celery_worker --tail=100

shell: ## Django shell (shell_plus)
	cd backend && python manage.py shell_plus 2>/dev/null || python manage.py shell

db-shell: ## PostgreSQL psql shell
	docker compose exec db psql -U $${DB_USER:-proagromark} $${DB_NAME:-proagromark_dev}

redis-cli: ## Redis CLI
	docker compose exec redis redis-cli

check: ## Django system check
	cd backend && python manage.py check

# ─── Production ───────────────────────────────────────────────────────────────

build-prod: ## Build all production Docker images
	IMAGE_TAG=$$(git describe --tags --always) \
	docker compose -f docker-compose.prod.yml build

deploy: ## Deploy to production (requires .env.prod)
	@echo "$(YELLOW)Starting production deployment...$(NC)"
	./deploy/scripts/deploy.sh $$(git describe --tags --always)

backup: ## Run database backup
	./deploy/scripts/backup.sh

ssl-renew: ## Renew SSL certificate
	./deploy/scripts/renew_ssl.sh

health: ## Check production health endpoint
	@curl -s https://proagromark.com/api/health/ | python3 -m json.tool 2>/dev/null \
		|| echo "Health check failed — is the server reachable?"

# ─── Cleanup ──────────────────────────────────────────────────────────────────

clean: ## Remove Python cache files
	find backend -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find backend -name "*.pyc" -delete
	find backend -name ".coverage" -delete
	rm -rf backend/htmlcov
	cd web && rm -rf .next out
	cd mobile && rm -rf .expo dist

clean-docker: ## Remove all project Docker containers and volumes
	docker compose down -v --remove-orphans
	docker image prune -f
